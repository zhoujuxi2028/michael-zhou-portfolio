"""只追加审计日志、规范化 JSON 与哈希链。"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .permissions import PermissionDenied, audit_visibility, can_export_audit

GENESIS_HASH = "0" * 64
DEFAULT_TIMEOUT = 10.0
PAYLOAD_FIELDS = (
    "created_at",
    "actor_id",
    "actor_name",
    "action",
    "resource_type",
    "resource_id",
    "outcome",
    "detail",
)

SYSTEM_MIGRATE = "system.migrate"
SYSTEM_RECOVER = "system.recover"
USER_BOOTSTRAP = "user.bootstrap"
USER_CREATE = "user.create"
USER_DISABLE = "user.disable"
USER_ENABLE = "user.enable"
USER_ROLE_CHANGE = "user.role_change"
USER_PASSWORD_RESET = "user.password_reset"
USER_UNLOCK = "user.unlock"
AUTH_LOGIN = "auth.login"
AUTH_LOCK = "auth.lock"
AUTH_LOGOUT = "auth.logout"
RUN_START = "run.start"
RUN_FINISH = "run.finish"
TOOL_SELECT = "tool.select"
TOOL_RESULT = "tool.result"
TOOL_DENY = "tool.deny"
MEMORY_CONFIRM = "memory.confirm"
MEMORY_REVOKE = "memory.revoke"
MEMORY_DENY = "memory.deny"
REVIEW_REVISE = "review.revise"
EXPORT_RUN = "export.run"
EXPORT_AUDIT = "export.audit"
INDEX_REBUILD = "index.rebuild"
INDEX_ROLLBACK = "index.rollback"
ACCESS_DENY = "access.deny"

ACTIONS = frozenset(
    {
        SYSTEM_MIGRATE,
        SYSTEM_RECOVER,
        USER_BOOTSTRAP,
        USER_CREATE,
        USER_DISABLE,
        USER_ENABLE,
        USER_ROLE_CHANGE,
        USER_PASSWORD_RESET,
        USER_UNLOCK,
        AUTH_LOGIN,
        AUTH_LOCK,
        AUTH_LOGOUT,
        RUN_START,
        RUN_FINISH,
        TOOL_SELECT,
        TOOL_RESULT,
        TOOL_DENY,
        MEMORY_CONFIRM,
        MEMORY_REVOKE,
        MEMORY_DENY,
        REVIEW_REVISE,
        EXPORT_RUN,
        EXPORT_AUDIT,
        INDEX_REBUILD,
        INDEX_ROLLBACK,
        ACCESS_DENY,
    }
)

_FORBIDDEN_EXACT = {"draft", "note", "secret", "token", "api_key", "apikey", "hash"}
_AUDIT_COLUMNS = (
    "id, created_at, actor_id, actor_name, action, resource_type, "
    "resource_id, outcome, detail_json, prev_hash, entry_hash"
)


@dataclass(frozen=True)
class AuditEvent:
    action: str
    resource_type: str
    outcome: str = "allow"
    resource_id: str | None = None
    actor_id: str | None = None
    actor_name: str = "system"
    detail: dict = field(default_factory=dict)
    created_at: str | None = None


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def parse_utc(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("UTC 时间必须为字符串")
    text = value.strip()
    if text.endswith("Z") or text.endswith("z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clock_datetime(clock=None) -> datetime:
    if clock is None:
        value = datetime.now(timezone.utc)
    elif callable(clock):
        value = clock()
    elif hasattr(clock, "now"):
        candidate = clock.now
        value = candidate() if callable(candidate) else candidate
    else:
        value = clock
    if isinstance(value, str):
        return parse_utc(value)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc)
    if not isinstance(value, datetime):
        raise ValueError("无法解析注入时钟返回值")
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def utc_now(clock=None) -> str:
    return format_utc(clock_datetime(clock))


def _forbidden_key(key) -> bool:
    if not isinstance(key, str):
        return False
    lowered = key.lower()
    if (
        "password" in lowered
        or "passwd" in lowered
        or "secret" in lowered
        or "token" in lowered
    ):
        return True
    return lowered in _FORBIDDEN_EXACT or lowered.endswith("_hash")


def _sanitize(value):
    if isinstance(value, Mapping):
        result = {}
        for key, item in value.items():
            if _forbidden_key(key):
                continue
            result[key] = _sanitize(item)
        return result
    if isinstance(value, (list, tuple)):
        return [_sanitize(item) for item in value]
    return value


def sanitize_detail(detail) -> dict:
    if detail is None:
        return {}
    if not isinstance(detail, Mapping):
        raise ValueError("audit detail 必须为 JSON 对象")
    return _sanitize(dict(detail))


def hash_entry(prev_hash: str, payload: Mapping) -> str:
    body = prev_hash + canonical(payload)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _normalize_event(event: AuditEvent, clock=None) -> dict:
    if not isinstance(event, AuditEvent):
        raise TypeError("event 必须为 AuditEvent")
    action = event.action
    resource_type = event.resource_type
    actor_name = event.actor_name
    outcome = event.outcome
    if not isinstance(action, str) or not action.strip():
        raise ValueError("audit action 不能为空")
    if not isinstance(resource_type, str) or not resource_type.strip():
        raise ValueError("audit resource_type 不能为空")
    if outcome not in ("allow", "deny"):
        raise ValueError("audit outcome 必须为 allow 或 deny")
    if actor_name is None:
        actor_name = "anonymous"
    if not isinstance(actor_name, str):
        raise ValueError("audit actor_name 必须为字符串")
    actor_id = event.actor_id
    if actor_id is not None and not isinstance(actor_id, str):
        actor_id = str(actor_id)
    resource_id = event.resource_id
    if resource_id is not None and not isinstance(resource_id, str):
        resource_id = str(resource_id)
    created_at = event.created_at
    if created_at is None:
        created_at = utc_now(clock)
    elif not isinstance(created_at, str):
        raise ValueError("audit created_at 必须为字符串")
    detail = sanitize_detail(event.detail)
    return {
        "created_at": created_at,
        "actor_id": actor_id,
        "actor_name": actor_name,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "outcome": outcome,
        "detail": detail,
    }


def append(db: sqlite3.Connection, event: AuditEvent, clock=None) -> dict:
    """在调用方已开启的 BEGIN IMMEDIATE 事务内追加一条审计。"""
    if not isinstance(db, sqlite3.Connection):
        raise TypeError("append 需要 sqlite3.Connection")
    if not db.in_transaction:
        raise sqlite3.OperationalError(
            "append requires an active BEGIN IMMEDIATE transaction"
        )
    fields = _normalize_event(event, clock)
    detail_json = canonical(fields["detail"])
    tail = db.execute(
        "SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1"
    ).fetchone()
    prev_hash = tail[0] if tail is not None else GENESIS_HASH
    payload = {name: fields[name] for name in PAYLOAD_FIELDS}
    entry_hash = hash_entry(prev_hash, payload)
    cursor = db.execute(
        """INSERT INTO audit_log
           (created_at,actor_id,actor_name,action,resource_type,resource_id,
            outcome,detail_json,prev_hash,entry_hash)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (
            fields["created_at"],
            fields["actor_id"],
            fields["actor_name"],
            fields["action"],
            fields["resource_type"],
            fields["resource_id"],
            fields["outcome"],
            detail_json,
            prev_hash,
            entry_hash,
        ),
    )
    return {
        "id": cursor.lastrowid,
        **fields,
        "detail_json": detail_json,
        "prev_hash": prev_hash,
        "entry_hash": entry_hash,
    }


def record_independent(target, event: AuditEvent, clock=None) -> dict:
    """独立短事务追加：target 为数据库路径或当前无事务的连接。"""
    if isinstance(target, sqlite3.Connection):
        if target.in_transaction:
            raise sqlite3.OperationalError(
                "record_independent requires no active transaction"
            )
        target.execute("BEGIN IMMEDIATE")
        try:
            result = append(target, event, clock=clock)
        except BaseException:
            if target.in_transaction:
                target.execute("ROLLBACK")
            raise
        else:
            target.execute("COMMIT")
            return result
    path = Path(target)
    db = sqlite3.connect(path, timeout=DEFAULT_TIMEOUT)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA recursive_triggers=ON")
        return record_independent(db, event, clock=clock)
    finally:
        db.close()


def record(target, event: AuditEvent, clock=None) -> dict:
    """有活动事务时并入当前事务，否则使用独立短事务。"""
    if isinstance(target, sqlite3.Connection) and target.in_transaction:
        return append(target, event, clock=clock)
    return record_independent(target, event, clock=clock)


@contextmanager
def _use_connection(target):
    if isinstance(target, sqlite3.Connection):
        yield target
    else:
        db = sqlite3.connect(Path(target), timeout=DEFAULT_TIMEOUT)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA recursive_triggers=ON")
            yield db
        finally:
            db.close()


def verify_chain(target) -> dict:
    with _use_connection(target) as db:
        cursor = db.execute(
            f"SELECT {_AUDIT_COLUMNS} FROM audit_log ORDER BY id ASC"
        )
        rows = cursor.fetchall()
    expected_prev = GENESIS_HASH
    for row in rows:
        (
            row_id,
            created_at,
            actor_id,
            actor_name,
            action,
            resource_type,
            resource_id,
            outcome,
            detail_json,
            prev_hash,
            entry_hash,
        ) = tuple(row)
        if prev_hash != expected_prev:
            reason = (
                "genesis prev_hash mismatch"
                if expected_prev == GENESIS_HASH
                else "prev_hash mismatch"
            )
            return {"ok": False, "first_bad_id": row_id, "reason": reason}
        try:
            detail = json.loads(detail_json)
        except (TypeError, ValueError):
            return {
                "ok": False,
                "first_bad_id": row_id,
                "reason": "detail_json invalid",
            }
        payload = {
            "created_at": created_at,
            "actor_id": actor_id,
            "actor_name": actor_name,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "outcome": outcome,
            "detail": detail,
        }
        recomputed = hash_entry(prev_hash, payload)
        if recomputed != entry_hash:
            return {
                "ok": False,
                "first_bad_id": row_id,
                "reason": "entry_hash mismatch",
            }
        expected_prev = entry_hash
    return {"ok": True, "first_bad_id": None, "reason": "ok"}


_FILTER_FIELDS = ("action", "outcome", "resource_type", "resource_id", "actor_id")


def query_entries(target, actor, filters=None, limit=None, offset=0) -> list[dict]:
    filters = filters or {}
    clause, params = audit_visibility(actor)
    clauses = [clause]
    values = list(params)
    for name in _FILTER_FIELDS:
        value = filters.get(name) if isinstance(filters, Mapping) else None
        if value is not None:
            clauses.append(f"{name} = ?")
            values.append(value)
    sql = f"SELECT {_AUDIT_COLUMNS} FROM audit_log WHERE " + " AND ".join(clauses)
    sql += " ORDER BY id ASC"
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        values.extend([int(limit), int(offset)])
    with _use_connection(target) as db:
        cursor = db.execute(sql, values)
        columns = [item[0] for item in cursor.description]
        rows = cursor.fetchall()
    result = []
    for row in rows:
        item = dict(zip(columns, tuple(row)))
        item["detail"] = json.loads(item.pop("detail_json"))
        result.append(item)
    return result


def export_payload(target, actor, filters=None, clock=None) -> dict:
    if not can_export_audit(actor):
        raise PermissionDenied()
    entries = query_entries(target, actor, filters)
    return {
        "exported_at": utc_now(clock),
        "actor": {
            "id": getattr(actor, "id", None),
            "username": getattr(actor, "username", None),
            "role": getattr(actor, "role", None),
        },
        "filters": dict(filters or {}),
        "count": len(entries),
        "entries": entries,
    }
