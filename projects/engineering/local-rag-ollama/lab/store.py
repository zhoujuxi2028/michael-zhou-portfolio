"""单进程工作台。每次写入单独提交，推理期间不持有数据库锁。"""

import json
import re
import sqlite3
import time
from contextlib import closing, contextmanager
from uuid import uuid4

from rag.config import ROOT, Settings
from rag.qa import answer

from . import audit, quality_review, router
from .audit import AuditEvent
from .permissions import (
    NotFound,
    PermissionDenied,
    can_execute,
    can_export_audit,
    can_export_run,
    can_link_upstream,
    can_manage_index,
    can_retry_parent,
    can_revise_run,
    can_verify_audit,
    can_view_run,
    runs_visibility,
    tasks_visibility,
)
from .scenarios import execute
from .tools import MAX_RESPONSE_BYTES, MAX_STEPS, TOOL_TIMEOUT_MS

V2_SQL = ROOT / "docs/v2-storage.sql"
V3_SQL = ROOT / "docs/v3-storage.sql"
INVALID_VERSION_MESSAGE = "无法识别任务数据库版本，停止写入"
_V2_TO_V3_STATEMENTS = (
    """CREATE TABLE memories (
      id TEXT PRIMARY KEY NOT NULL,
      owner_id TEXT NOT NULL REFERENCES users(id),
      run_id TEXT NOT NULL REFERENCES runs(id),
      fact_key TEXT NOT NULL CHECK(length(trim(fact_key)) BETWEEN 1 AND 64),
      fact_value_json TEXT NOT NULL CHECK(json_valid(fact_value_json)),
      source_snapshot_json TEXT NOT NULL CHECK(json_valid(source_snapshot_json)),
      source_hash TEXT NOT NULL CHECK(length(source_hash)=64),
      confirmed_by TEXT NOT NULL REFERENCES users(id),
      confirmed_at TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'active'
        CHECK(status IN ('active','revoked','expired')),
      expires_at TEXT,
      revoked_at TEXT,
      revoked_by TEXT REFERENCES users(id),
      CHECK((status='revoked')=(revoked_at IS NOT NULL)),
      CHECK(status!='revoked' OR revoked_by IS NOT NULL),
      CHECK(status='revoked' OR (revoked_at IS NULL AND revoked_by IS NULL)),
      CHECK(status!='expired' OR expires_at IS NOT NULL)
    )""",
    """CREATE UNIQUE INDEX memory_active_identity
      ON memories(owner_id,run_id,fact_key) WHERE status='active'""",
    """CREATE INDEX memory_owner_status
      ON memories(owner_id,status,confirmed_at DESC)""",
    """CREATE TRIGGER memory_owner_guard BEFORE INSERT ON memories
    WHEN NOT EXISTS (
      SELECT 1 FROM runs WHERE id=NEW.run_id AND owner_id=NEW.owner_id
        AND owner_id IS NOT NULL AND scenario='quality' AND status='review'
    )
    BEGIN
      SELECT RAISE(ABORT,'memory owner mismatch');
    END""",
    """CREATE TRIGGER memory_update_guard BEFORE UPDATE ON memories
    WHEN OLD.status!='active'
      OR NEW.status NOT IN ('revoked','expired')
      OR NEW.id!=OLD.id
      OR NEW.owner_id IS NOT OLD.owner_id
      OR NEW.run_id!=OLD.run_id
      OR NEW.fact_key!=OLD.fact_key
      OR NEW.fact_value_json!=OLD.fact_value_json
      OR NEW.source_snapshot_json!=OLD.source_snapshot_json
      OR NEW.source_hash!=OLD.source_hash
      OR NEW.confirmed_by IS NOT OLD.confirmed_by
      OR NEW.confirmed_at!=OLD.confirmed_at
      OR (NEW.expires_at IS NOT OLD.expires_at AND NOT (
           NEW.status='expired' AND OLD.expires_at IS NULL
           AND NEW.expires_at IS NOT NULL))
      OR (NEW.revoked_at IS NOT OLD.revoked_at AND NOT NEW.status='revoked')
      OR (NEW.revoked_by IS NOT OLD.revoked_by AND NOT NEW.status='revoked')
      OR (NEW.status='revoked' AND (NEW.revoked_at IS NULL OR NEW.revoked_by IS NULL))
      OR (NEW.status='expired' AND NEW.expires_at IS NULL)
      OR (NEW.status='expired' AND (
           NEW.revoked_at IS NOT NULL OR NEW.revoked_by IS NOT NULL))
    BEGIN
      SELECT RAISE(ABORT,'invalid memory transition');
    END""",
    """CREATE TRIGGER memory_no_delete BEFORE DELETE ON memories
    BEGIN
      SELECT RAISE(ABORT,'memories are append/invalidate only');
    END""",
)
_V3_REQUIRED_OBJECTS = {
    "table": {"memories"},
    "index": {"memory_active_identity", "memory_owner_status"},
    "trigger": {
        "memory_owner_guard",
        "memory_update_guard",
        "memory_no_delete",
    },
}
_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
TRACE_EVENT_FIELDS = frozenset(
    {
        "event",
        "scenario",
        "model",
        "format_json",
        "max_steps",
        "attempt",
        "elapsed_ms",
        "eval_count",
        "done_reason",
        "truncated",
        "response_model",
        "code",
        "error_code",
        "message",
        "path",
        "reason_code",
        "reason",
        "to",
        "step",
        "name",
        "arguments",
        "result",
        "tool_calls",
        "status",
        "fallback_used",
        "fallback_reason",
        "model_calls",
        "tool_call_count",
    }
)


def encode(data):
    return json.dumps(data, ensure_ascii=False)


def _actor_name(actor):
    name = getattr(actor, "username", None)
    return name if isinstance(name, str) and name else "anonymous"


def _existing_actor_id(db, actor):
    raw = getattr(actor, "id", None)
    if not isinstance(raw, str) or not raw:
        return None
    row = db.execute("SELECT 1 FROM users WHERE id=?", (raw,)).fetchone()
    return raw if row is not None else None


# V1 → V2 迁移语句：全部在单个 BEGIN IMMEDIATE 事务内逐条执行。
_V1_TO_V2_STATEMENTS = (
    # 1. users、audit_log 与审计保护触发器
    """CREATE TABLE users (
      id TEXT PRIMARY KEY NOT NULL,
      username TEXT NOT NULL COLLATE NOCASE UNIQUE
        CHECK(length(trim(username)) BETWEEN 1 AND 32),
      password_hash TEXT NOT NULL,
      role TEXT NOT NULL CHECK(role IN ('operator','reviewer','admin')),
      active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
      failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK(failed_attempts>=0),
      locked_until TEXT,
      session_version INTEGER NOT NULL DEFAULT 1 CHECK(session_version>0),
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE audit_log (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      created_at TEXT NOT NULL,
      actor_id TEXT REFERENCES users(id),
      actor_name TEXT NOT NULL,
      action TEXT NOT NULL,
      resource_type TEXT NOT NULL,
      resource_id TEXT,
      outcome TEXT NOT NULL CHECK(outcome IN ('allow','deny')),
      detail_json TEXT NOT NULL CHECK(json_valid(detail_json)),
      prev_hash TEXT NOT NULL CHECK(length(prev_hash)=64),
      entry_hash TEXT NOT NULL CHECK(length(entry_hash)=64)
    )""",
    "CREATE INDEX audit_actor_time ON audit_log(actor_id, id DESC)",
    "CREATE INDEX audit_action_time ON audit_log(action, id DESC)",
    """CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_log
    BEGIN
      SELECT RAISE(ABORT,'audit log is append-only');
    END""",
    """CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_log
    BEGIN
      SELECT RAISE(ABORT,'audit log is append-only');
    END""",
    # 2. runs 增加 owner_id，重建触发器与索引
    "ALTER TABLE runs ADD COLUMN owner_id TEXT REFERENCES users(id)",
    "DROP TRIGGER retry_guard",
    "DROP TRIGGER run_update_guard",
    """CREATE TRIGGER retry_guard BEFORE INSERT ON runs
    WHEN NEW.parent_id IS NOT NULL AND NOT EXISTS (
      SELECT 1 FROM runs WHERE id=NEW.parent_id
        AND scenario=NEW.scenario AND status!='running'
    )
    BEGIN
      SELECT RAISE(ABORT,'invalid retry parent');
    END""",
    """CREATE TRIGGER run_owner_guard BEFORE INSERT ON runs
    WHEN NEW.owner_id IS NULL
    BEGIN
      SELECT RAISE(ABORT,'run owner required');
    END""",
    """CREATE TRIGGER run_update_guard BEFORE UPDATE ON runs
    WHEN OLD.status!='running' OR NEW.status='running'
      OR NEW.id!=OLD.id OR NEW.request_key!=OLD.request_key
      OR NEW.parent_id IS NOT OLD.parent_id OR NEW.scenario!=OLD.scenario
      OR NEW.mode!=OLD.mode OR NEW.input_json!=OLD.input_json
      OR NEW.config_json!=OLD.config_json OR NEW.started_at!=OLD.started_at
      OR NEW.owner_id IS NOT OLD.owner_id
    BEGIN
      SELECT RAISE(ABORT,'invalid run transition');
    END""",
    "DROP INDEX run_history",
    "CREATE INDEX run_history ON runs(owner_id, scenario, started_at DESC)",
    "CREATE INDEX run_owner_time ON runs(owner_id, started_at DESC)",
    # 3. revisions 增加 actor_id，重建 revision_guard
    "ALTER TABLE revisions ADD COLUMN actor_id TEXT REFERENCES users(id)",
    "DROP TRIGGER revision_guard",
    """CREATE TRIGGER revision_guard BEFORE INSERT ON revisions
    WHEN NOT EXISTS (SELECT 1 FROM runs WHERE id=NEW.run_id AND status='review')
      OR NEW.version!=(SELECT coalesce(max(version),0)+1 FROM revisions WHERE run_id=NEW.run_id)
      OR (NEW.decision='return' AND length(trim(NEW.note,char(9,10,13,32)))=0)
      OR NEW.actor_id IS NULL
    BEGIN
      SELECT RAISE(ABORT,'invalid review');
    END""",
    # 4. tasks 重建为 owner 维度唯一
    """CREATE TABLE tasks_v2 (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      owner_id TEXT REFERENCES users(id),
      source_type TEXT NOT NULL,
      source_id TEXT NOT NULL,
      action_id TEXT NOT NULL,
      title TEXT NOT NULL,
      due_on TEXT,
      run_id TEXT NOT NULL REFERENCES runs(id)
    )""",
    """INSERT INTO tasks_v2(owner_id,source_type,source_id,action_id,title,due_on,run_id)
       SELECT NULL,source_type,source_id,action_id,title,due_on,run_id FROM tasks""",
    "DROP TABLE tasks",
    "ALTER TABLE tasks_v2 RENAME TO tasks",
    """CREATE UNIQUE INDEX task_identity
      ON tasks(ifnull(owner_id,'~legacy'), source_type, source_id, action_id)""",
    "CREATE INDEX task_owner_due ON tasks(owner_id, due_on)",
    """CREATE TRIGGER task_owner_guard BEFORE INSERT ON tasks
    WHEN NEW.owner_id IS NULL OR NOT EXISTS (
      SELECT 1 FROM runs WHERE id=NEW.run_id AND owner_id=NEW.owner_id
    )
    BEGIN
      SELECT RAISE(ABORT,'task owner mismatch');
    END""",
)


def _migrate_v1(db):
    """在调用方连接上以单事务把 V1 库迁移到 V2；失败整体回滚。"""
    db.execute("BEGIN IMMEDIATE")
    try:
        for statement in _V1_TO_V2_STATEMENTS:
            db.execute(statement)
        audit.append(
            db,
            AuditEvent(
                action=audit.SYSTEM_MIGRATE,
                resource_type="database",
                outcome="allow",
                actor_id=None,
                actor_name="system",
                detail={"from": 1, "to": 2},
            ),
        )
        db.execute("PRAGMA user_version = 2")
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def _recover_running(db):
    """启动恢复：将遗留 running run 标为 interrupted 并同事务写审计。"""
    db.execute("BEGIN IMMEDIATE")
    try:
        count = db.execute(
            """UPDATE runs SET status='interrupted',error='上次执行中断',
               finished_at=CURRENT_TIMESTAMP WHERE status='running'"""
        ).rowcount
        if count:
            audit.append(
                db,
                AuditEvent(
                    action=audit.SYSTEM_RECOVER,
                    resource_type="database",
                    outcome="allow",
                    actor_id=None,
                    actor_name="system",
                    detail={"interrupted": count},
                ),
            )
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def _v3_schema_valid(db) -> bool:
    for kind, required in _V3_REQUIRED_OBJECTS.items():
        names = {
            row[0]
            for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type=?", (kind,)
            )
        }
        if not required <= names:
            return False
    return True


def _ensure_v3_schema(db):
    for statement in _V2_TO_V3_STATEMENTS:
        db.execute(statement)


def _backup_before_v3(path):
    backup = f"{path}.pre-v3.bak"
    src = sqlite3.connect(path, timeout=5)
    try:
        dst = sqlite3.connect(backup)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    return backup


def _quality_baseline(payload):
    return execute("quality", payload)


def _memory_source_for(run_id, fact_key, payload, baseline):
    snapshot = quality_review.source_snapshot(run_id, fact_key, payload, baseline)
    return snapshot, quality_review.source_digest(snapshot)


def _parse_memory_expiry(value):
    if value is None:
        return None
    if not isinstance(value, str) or not _UTC_RE.fullmatch(value):
        raise ValueError("过期时间需为 UTC Z 格式")
    return audit.parse_utc(value)


def _memory_effective(row, now, payload, baseline):
    if row["status"] != "active":
        return row["status"], False
    try:
        expires = (
            audit.parse_utc(row["expires_at"])
            if row["expires_at"] is not None
            else None
        )
    except (TypeError, ValueError):
        return "expired", False
    if expires is not None and expires <= now:
        return "expired", False
    try:
        stored = json.loads(row["source_snapshot_json"])
        expected, digest = _memory_source_for(
            row["run_id"], row["fact_key"], payload, baseline
        )
    except Exception:  # noqa: BLE001 — 来源异常视为失效
        return "expired", False
    if (
        row["source_hash"] != digest
        or quality_review.canonical_json(stored)
        != quality_review.canonical_json(expected)
    ):
        return "expired", False
    return "active", True


def _truncate_text(value, limit):
    if value is None:
        return None
    text = str(value)
    return text if len(text) <= limit else text[:limit]


def _route_warnings(result):
    output = result.get("output")
    if output is not None:
        return list(output.get("warnings", []))
    for event in reversed(result.get("trace") or []):
        if event.get("event") == "route.fallback":
            code = event.get("reason_code") or result.get("fallback_reason") or "route_error"
            reason = event.get("reason") or ""
            return [f"动态路由失败（{code}）：{reason}；已回退固定流程"]
    return []


def _bounded_warnings(result):
    return [_truncate_text(item, 500) for item in _route_warnings(result)[:5]]


def _validation_error(result):
    for event in result.get("trace") or []:
        if event.get("event") == "tool.deny":
            return {
                "code": event.get("error_code") or "",
                "message": _truncate_text(event.get("message") or "", 300),
                "path": _truncate_text(event.get("path") or "$", 128),
            }
    return None


def _bounded_trace_event(event):
    item = {}
    for key, value in event.items():
        if key not in TRACE_EVENT_FIELDS:
            continue
        if key in ("message", "reason"):
            value = _truncate_text(value, 300)
        elif key in ("path", "code", "error_code", "reason_code", "to"):
            value = _truncate_text(value, 128)
        elif isinstance(value, str):
            value = _truncate_text(value, 500)
        item[key] = value
    return item


def _bounded_trace(events, finish_event):
    items = list(events or [])
    if finish_event is not None:
        items = items[:19] + [finish_event]
    else:
        items = items[:20]
    return [_bounded_trace_event(item) for item in items]


def _route_trace_payload(result, finish_event):
    return {
        "route": "tool_route",
        "route_version": router.ROUTE_VERSION,
        "status": result.get("status"),
        "error": _truncate_text(result.get("error"), 300)
        if result.get("error") is not None
        else None,
        "fallback_used": bool(result.get("fallback_used")),
        "fallback_reason": result.get("fallback_reason"),
        "warnings": _bounded_warnings(result),
        "validation_error": _validation_error(result),
        "model_calls": int(result.get("model_calls") or 0),
        "tool_calls": list(result.get("tool_calls") or [])[:3],
        "tool_result": list(result.get("tool_result") or [])[:3],
        "trace": _bounded_trace(result.get("trace") or [], finish_event),
        "model_raw": list(result.get("model_raw") or [])[:2],
        "elapsed_ms": max(0, int(result.get("elapsed_ms") or 0)),
    }


def _route_steps(result, payload, finish_event):
    steps = []
    calls = list(result.get("tool_calls") or [])
    results = iter(list(result.get("tool_result") or []))
    trace = result.get("trace") or []
    for call in calls:
        step_no = call.get("step") or (len(steps) + 1)
        name = call.get("name") or ""
        arguments = call.get("arguments") or {}
        if call.get("status") == "ok":
            executed = next(results, {})
            result_json = executed.get("result", {}) if isinstance(executed, dict) else {}
        else:
            error_code = call.get("error_code") or "tool_error"
            message = next(
                (
                    event.get("message")
                    for event in trace
                    if event.get("event") == "tool.error" and event.get("step") == step_no
                ),
                error_code,
            )
            result_json = {
                "error_code": error_code,
                "message": _truncate_text(message or error_code, 300),
            }
        elapsed = max(0, int(call.get("elapsed_ms") or 0))
        steps.append(
            (len(steps) + 1, f"tool.{name}", arguments, result_json, elapsed)
        )
    if result.get("output") is None:
        route_payload = _route_trace_payload(result, finish_event)
        steps.append(
            (
                len(steps) + 1,
                "route.trace",
                payload,
                route_payload,
                max(0, int(result.get("elapsed_ms") or 0)),
            )
        )
    elif not calls:
        plan_payload = {
            "validation_error": _validation_error(result),
            "fallback_reason": result.get("fallback_reason"),
            "warnings": _bounded_warnings(result),
        }
        steps.append(
            (
                1,
                "route.plan",
                payload,
                plan_payload,
                max(0, int(result.get("elapsed_ms") or 0)),
            )
        )
    return steps


def _tool_facts_summary(result_json):
    if not isinstance(result_json, dict):
        return {}
    return {
        key: result_json.get(key)
        for key in ("cap", "approved", "excess")
        if key in result_json
    }


class Store:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                has_objects = (
                    db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
                    is not None
                )
                if has_objects:
                    raise ValueError(INVALID_VERSION_MESSAGE)
                db.executescript(V2_SQL.read_text(encoding="utf8"))
            elif version == 1:
                _migrate_v1(db)
            elif version == 2:
                pass
            elif version == 3:
                if not _v3_schema_valid(db):
                    raise ValueError(INVALID_VERSION_MESSAGE)
            else:
                raise ValueError(INVALID_VERSION_MESSAGE)
            _recover_running(db)

    @contextmanager
    def connection(self):
        with closing(sqlite3.connect(self.path, timeout=3)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA recursive_triggers=ON")
            yield db

    def _record_deny(self, actor, attempted_action, resource_type, resource_id, reason):
        with self.connection() as db:
            return audit.record_independent(
                db,
                AuditEvent(
                    action=audit.ACCESS_DENY,
                    resource_type=resource_type,
                    resource_id=None if resource_id is None else str(resource_id),
                    outcome="deny",
                    actor_id=_existing_actor_id(db, actor),
                    actor_name=_actor_name(actor),
                    detail={
                        "attempted_action": attempted_action,
                        "resource_type": resource_type,
                        "resource_id": resource_id,
                        "reason": reason,
                    },
                ),
            )

    def _session_invalid_reason(self, db, actor):
        actor_id = getattr(actor, "id", None)
        if not isinstance(actor_id, str) or not actor_id:
            return "session_invalid"
        row = db.execute(
            "SELECT role, active, session_version FROM users WHERE id=?",
            (actor_id,),
        ).fetchone()
        if row is None or row[1] != 1:
            return "session_invalid"
        if row[0] != getattr(actor, "role", None):
            return "session_invalid"
        actor_version = getattr(actor, "session_version", None)
        if actor_version is not None and actor_version != row[2]:
            return "session_invalid"
        return None

    def _validate_actor(self, db, actor, attempted_action, resource_type, resource_id):
        reason = self._session_invalid_reason(db, actor)
        if reason is None:
            return
        if db.in_transaction:
            db.execute("ROLLBACK")
        self._record_deny(
            actor, attempted_action, resource_type, resource_id, reason
        )
        raise PermissionDenied()

    def _record_memory_deny(
        self,
        actor,
        attempted_action,
        resource_type,
        resource_id,
        reason,
        clock=None,
    ):
        with self.connection() as db:
            return audit.record_independent(
                db,
                AuditEvent(
                    action=audit.MEMORY_DENY,
                    resource_type=resource_type,
                    resource_id=None if resource_id is None else str(resource_id),
                    outcome="deny",
                    actor_id=_existing_actor_id(db, actor),
                    actor_name=_actor_name(actor),
                    detail={
                        "attempted_action": attempted_action,
                        "resource_type": resource_type,
                        "resource_id": None
                        if resource_id is None
                        else str(resource_id),
                        "reason": reason,
                    },
                ),
                clock=clock,
            )

    @staticmethod
    def _memory_permission_reason(actor, run):
        role = getattr(actor, "role", None)
        if role == "reviewer":
            return "forbidden"
        if role == "admin":
            return None
        if role == "operator":
            if run is None or run.get("owner_id") != getattr(actor, "id", None):
                return "not_found"
            return None
        return "not_found"

    def confirm_memory(
        self,
        actor,
        run_key,
        fact_key,
        expected_fact_value,
        expires_at=None,
        clock=None,
    ):
        if fact_key not in quality_review.FACT_KEYS:
            raise ValueError("无效的事实键")
        now = audit.clock_datetime(clock)
        now_text = audit.format_utc(now)
        expires_dt = _parse_memory_expiry(expires_at)
        if expires_dt is not None and expires_dt <= now:
            raise ValueError("过期时间需晚于当前时间")
        expires_text = audit.format_utc(expires_dt) if expires_dt else None

        with self.connection() as db:
            self._validate_actor(db, actor, "memory.confirm", "run", run_key)
            row = db.execute("SELECT * FROM runs WHERE id=?", (run_key,)).fetchone()
            run = dict(row) if row is not None else None
        reason = self._memory_permission_reason(actor, run)
        if reason:
            self._record_memory_deny(
                actor, "memory.confirm", "run", run_key, reason
            )
            if reason == "not_found":
                raise NotFound()
            raise PermissionDenied()
        if run.get("owner_id") is None:
            self._record_memory_deny(
                actor, "memory.confirm", "run", run_key, "legacy_forbidden"
            )
            raise PermissionDenied()
        if run["scenario"] != "quality" or run["status"] != "review":
            raise ValueError("仅可确认可复核的 8D 运行事实")
        payload = json.loads(run["input_json"])
        try:
            baseline = _quality_baseline(payload)
        except Exception as exc:  # noqa: BLE001
            raise ValueError("来源运行无法重算确定性基准") from exc
        snapshot = quality_review.fact_snapshot(payload, baseline)
        actual_value = snapshot[fact_key]
        if quality_review.canonical_json(
            expected_fact_value
        ) != quality_review.canonical_json(actual_value):
            raise ValueError("确认值与当前确定性事实不一致")

        with self.connection() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (2, 3):
            raise ValueError(INVALID_VERSION_MESSAGE)
        if version == 2:
            _backup_before_v3(self.path)

        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_actor(db, actor, "memory.confirm", "run", run_key)
                row = db.execute(
                    "SELECT * FROM runs WHERE id=?", (run_key,)
                ).fetchone()
                run = dict(row) if row is not None else None
                reason = self._memory_permission_reason(actor, run)
                if reason or run is None or run.get("owner_id") is None:
                    raise PermissionDenied()
                current_version = db.execute("PRAGMA user_version").fetchone()[0]
                if current_version == 2:
                    _ensure_v3_schema(db)
                    audit.append(
                        db,
                        AuditEvent(
                            action=audit.SYSTEM_MIGRATE,
                            resource_type="database",
                            outcome="allow",
                            actor_id=None,
                            actor_name="system",
                            detail={"from": 2, "to": 3, "backup": True},
                        ),
                        clock=clock,
                    )
                    db.execute("PRAGMA user_version = 3")
                elif current_version != 3:
                    raise ValueError(INVALID_VERSION_MESSAGE)

                existing = None
                old_rows = db.execute(
                    """SELECT * FROM memories
                       WHERE owner_id=? AND run_id=? AND fact_key=?
                         AND status='active'""",
                    (run["owner_id"], run_key, fact_key),
                ).fetchall()
                for old in old_rows:
                    effective, valid = _memory_effective(
                        old, now, payload, baseline
                    )
                    if effective == "active" and valid:
                        existing = old
                        break
                    db.execute(
                        """UPDATE memories SET status='expired', expires_at=?
                           WHERE id=?""",
                        (old["expires_at"] or now_text, old["id"]),
                    )
                    audit.append(
                        db,
                        AuditEvent(
                            action=audit.MEMORY_REVOKE,
                            resource_type="memory",
                            resource_id=old["id"],
                            outcome="allow",
                            actor_id=getattr(actor, "id", None),
                            actor_name=_actor_name(actor),
                            detail={
                                "memory_id": old["id"],
                                "fact_key": old["fact_key"],
                                "owner_id": old["owner_id"],
                                "reason": "expired",
                            },
                        ),
                        clock=clock,
                    )
                if existing is not None:
                    db.execute("COMMIT")
                    return existing["id"]

                source_snapshot, digest = _memory_source_for(
                    run_key, fact_key, payload, baseline
                )
                memory_id = uuid4().hex
                db.execute(
                    """INSERT INTO memories
                       (id,owner_id,run_id,fact_key,fact_value_json,
                        source_snapshot_json,source_hash,confirmed_by,
                        confirmed_at,status,expires_at)
                       VALUES(?,?,?,?,?,?,?,?,?,'active',?)""",
                    (
                        memory_id,
                        run["owner_id"],
                        run_key,
                        fact_key,
                        encode(actual_value),
                        encode(source_snapshot),
                        digest,
                        getattr(actor, "id", None),
                        now_text,
                        expires_text,
                    ),
                )
                audit.append(
                    db,
                    AuditEvent(
                        action=audit.MEMORY_CONFIRM,
                        resource_type="memory",
                        resource_id=memory_id,
                        outcome="allow",
                        actor_id=getattr(actor, "id", None),
                        actor_name=_actor_name(actor),
                        detail={
                            "memory_id": memory_id,
                            "run_id": run_key,
                            "fact_key": fact_key,
                            "source_digest": digest,
                            "owner_id": run["owner_id"],
                        },
                    ),
                    clock=clock,
                )
                db.execute("COMMIT")
                return memory_id
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def revoke_memory(self, actor, memory_id, clock=None):
        with self.connection() as db:
            self._validate_actor(db, actor, "memory.revoke", "memory", memory_id)
            row = db.execute(
                "SELECT * FROM memories WHERE id=?", (memory_id,)
            ).fetchone()
        memory = dict(row) if row is not None else None
        role = getattr(actor, "role", None)
        if role == "reviewer":
            self._record_memory_deny(
                actor, "memory.revoke", "memory", memory_id, "forbidden"
            )
            raise PermissionDenied()
        if memory is None:
            self._record_memory_deny(
                actor, "memory.revoke", "memory", memory_id, "not_found"
            )
            raise NotFound()
        if role != "admin" and memory["owner_id"] != getattr(actor, "id", None):
            self._record_memory_deny(
                actor, "memory.revoke", "memory", memory_id, "not_found"
            )
            raise NotFound()
        if memory["status"] != "active":
            return None
        now = audit.clock_datetime(clock)
        now_text = audit.format_utc(now)
        reason = "manual"
        if memory["expires_at"] is not None:
            try:
                if audit.parse_utc(memory["expires_at"]) <= now:
                    reason = "expired"
            except (TypeError, ValueError):
                reason = "expired"
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                current = db.execute(
                    "SELECT status FROM memories WHERE id=?", (memory_id,)
                ).fetchone()
                if current is None:
                    raise NotFound()
                if current["status"] == "active":
                    db.execute(
                        """UPDATE memories
                           SET status='revoked', revoked_at=?, revoked_by=?
                           WHERE id=? AND status='active'""",
                        (now_text, getattr(actor, "id", None), memory_id),
                    )
                    audit.append(
                        db,
                        AuditEvent(
                            action=audit.MEMORY_REVOKE,
                            resource_type="memory",
                            resource_id=memory_id,
                            outcome="allow",
                            actor_id=getattr(actor, "id", None),
                            actor_name=_actor_name(actor),
                            detail={
                                "memory_id": memory_id,
                                "fact_key": memory["fact_key"],
                                "owner_id": memory["owner_id"],
                                "reason": reason,
                            },
                        ),
                        clock=clock,
                    )
                db.execute("COMMIT")
                return None
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def memories(self, actor, include_inactive=False, clock=None):
        now = audit.clock_datetime(clock)
        role = getattr(actor, "role", None)
        denied = None
        with self.connection() as db:
            self._validate_actor(db, actor, "memory.list", "memory", None)
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if role == "reviewer":
                denied = "forbidden"
                rows = []
            elif version != 3:
                rows = []
            elif role == "admin":
                rows = db.execute(
                    "SELECT * FROM memories ORDER BY confirmed_at DESC, id"
                ).fetchall()
            elif role == "operator":
                rows = db.execute(
                    """SELECT * FROM memories WHERE owner_id=?
                       ORDER BY confirmed_at DESC, id""",
                    (getattr(actor, "id", None),),
                ).fetchall()
            else:
                rows = []
        if denied:
            self._record_memory_deny(
                actor, "memory.list", "memory", None, denied
            )
            raise PermissionDenied()
        by_run = {}
        items = []
        for row in rows:
            record = dict(row)
            run_id = record["run_id"]
            if run_id not in by_run:
                with self.connection() as db:
                    run_row = db.execute(
                        "SELECT input_json FROM runs WHERE id=?", (run_id,)
                    ).fetchone()
                try:
                    payload = (
                        json.loads(run_row["input_json"])
                        if run_row is not None
                        else None
                    )
                    baseline = _quality_baseline(payload) if payload else None
                except Exception:  # noqa: BLE001
                    payload, baseline = None, None
                by_run[run_id] = (payload, baseline)
            payload, baseline = by_run[run_id]
            if baseline is None:
                effective, valid = "expired", False
            else:
                effective, valid = _memory_effective(
                    record, now, payload, baseline
                )
            if not include_inactive and not (effective == "active" and valid):
                continue
            items.append(
                {
                    "id": record["id"],
                    "owner_id": record["owner_id"],
                    "run_id": run_id,
                    "fact_key": record["fact_key"],
                    "fact_value": json.loads(record["fact_value_json"]),
                    "source_snapshot": json.loads(record["source_snapshot_json"]),
                    "source_digest": record["source_hash"],
                    "confirmed_by": record["confirmed_by"],
                    "confirmed_at": record["confirmed_at"],
                    "status": record["status"],
                    "effective_status": effective,
                    "valid": valid,
                    "expires_at": record["expires_at"],
                    "revoked_at": record["revoked_at"],
                    "revoked_by": record["revoked_by"],
                }
            )
        return items

    def history(self, actor):
        clause, params = runs_visibility(actor)
        with self.connection() as db:
            self._validate_actor(db, actor, "run.history", "run", None)
            return [
                dict(r)
                for r in db.execute(
                    f"""SELECT id,owner_id,scenario,status,started_at
                        FROM runs WHERE {clause}
                        ORDER BY started_at DESC, rowid DESC""",
                    params,
                )
            ]

    def tasks(self, actor):
        clause, params = tasks_visibility(actor)
        with self.connection() as db:
            self._validate_actor(db, actor, "task.list", "task", None)
            return [
                dict(r)
                for r in db.execute(
                    f"""SELECT * FROM tasks WHERE {clause}
                        ORDER BY due_on IS NULL, due_on, id""",
                    params,
                )
            ]

    def get(self, actor, key):
        denied = False
        with self.connection() as db:
            self._validate_actor(db, actor, "run.view", "run", key)
            row = db.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone()
            run = dict(row) if row is not None else None
            if run is None or not can_view_run(actor, run):
                denied = True
            else:
                item = run
                item["revisions"] = [
                    dict(r)
                    for r in db.execute(
                        "SELECT * FROM revisions WHERE run_id=? ORDER BY version",
                        (key,),
                    )
                ]
                item["steps"] = [
                    dict(r)
                    for r in db.execute(
                        "SELECT * FROM steps WHERE run_id=? ORDER BY seq", (key,)
                    )
                ]
        if denied:
            self._record_deny(actor, "run.view", "run", key, "not_found")
            raise NotFound()
        for row in [item, *item["steps"]]:
            for name in list(row):
                if name.endswith("_json"):
                    row[name[:-5]] = json.loads(row.pop(name) or "null")
        return item

    def revise(self, actor, key, decision, draft, note, expected=None):
        failure = None
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_actor(db, actor, "review.revise", "run", key)
                row = db.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone()
                run = dict(row) if row is not None else None
                if run is None or not can_view_run(actor, run):
                    failure = ("not_found", NotFound())
                elif not can_revise_run(actor, run):
                    if run["status"] != "review":
                        failure = (
                            "invalid_state",
                            ValueError("仅可复核有结果的任务"),
                        )
                    else:
                        failure = ("forbidden", PermissionDenied())
                elif not draft.strip() or (
                    decision == "return" and not note.strip()
                ):
                    failure = (
                        "invalid_input",
                        ValueError("草稿不能为空，退回时请填写理由"),
                    )
                elif decision not in ("edit", "accept", "return"):
                    failure = ("invalid_input", ValueError("无效的复核处理"))
                else:
                    version = db.execute(
                        "SELECT count(*) FROM revisions WHERE run_id=?", (key,)
                    ).fetchone()[0]
                    if expected is not None and expected != version:
                        failure = (
                            "version_conflict",
                            ValueError("记录已更新，请重新加载"),
                        )
                    else:
                        db.execute(
                            """INSERT INTO revisions
                               (run_id,version,decision,draft,note,actor_id)
                               VALUES(?,?,?,?,?,?)""",
                            (
                                key,
                                version + 1,
                                decision,
                                draft,
                                note,
                                getattr(actor, "id", None),
                            ),
                        )
                        audit.append(
                            db,
                            AuditEvent(
                                action=audit.REVIEW_REVISE,
                                resource_type="run",
                                resource_id=key,
                                outcome="allow",
                                actor_id=getattr(actor, "id", None),
                                actor_name=_actor_name(actor),
                                detail={
                                    "run_id": key,
                                    "version": version + 1,
                                    "decision": decision,
                                    "note_present": bool(note.strip()),
                                },
                            ),
                        )
                        db.execute("COMMIT")
                        return None
                db.execute("ROLLBACK")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        reason, exc = failure
        self._record_deny(actor, "review.revise", "run", key, reason)
        raise exc

    def run(
        self,
        actor,
        scenario,
        payload,
        request,
        parent=None,
        model=None,
        top_k=4,
        links=(),
        route="fixed",
    ):
        if route not in (
            "fixed",
            "tool_route",
            quality_review.ROUTE_SINGLE,
            quality_review.ROUTE_DUAL,
        ) or (
            route == "tool_route" and scenario != "expense"
        ) or (
            route in (quality_review.ROUTE_SINGLE, quality_review.ROUTE_DUAL)
            and scenario != "quality"
        ):
            raise ValueError("无效的工具路由参数")
        links = list(links or ())
        key = uuid4().hex
        settings = Settings()
        if route == "tool_route":
            model = (
                model.strip()
                if isinstance(model, str) and model.strip()
                else settings.chat_model
            )
            config = {
                "version": "1.0",
                "dataset": "sample-v1",
                "route": "tool_route",
                "route_version": router.ROUTE_VERSION,
                "model": model,
                "top_k": top_k,
                "threshold": settings.max_distance,
                "embedding": settings.embed_model,
                "temperature": router.TEMPERATURE,
                "format_json": True,
                "max_steps": MAX_STEPS,
                "max_model_calls": 2,
                "tool_timeout_ms": TOOL_TIMEOUT_MS,
                "max_response_bytes": MAX_RESPONSE_BYTES,
                "sources": links,
            }
        elif route in (quality_review.ROUTE_SINGLE, quality_review.ROUTE_DUAL):
            model = (
                model.strip()
                if isinstance(model, str) and model.strip()
                else settings.chat_model
            )
            dual = route == quality_review.ROUTE_DUAL
            config = {
                "version": "1.0",
                "dataset": "sample-v1",
                "route": route,
                "route_version": quality_review.ROUTE_VERSION,
                "model": model,
                "top_k": top_k,
                "threshold": settings.max_distance,
                "embedding": settings.embed_model,
                "temperature": quality_review.TEMPERATURE,
                "format_json": True,
                "max_review_rounds": (
                    quality_review.MAX_REVIEW_ROUNDS if dual else 0
                ),
                "max_model_calls": (
                    quality_review.MAX_MODEL_CALLS_DUAL
                    if dual
                    else quality_review.MAX_MODEL_CALLS_SINGLE
                ),
                "model_timeout_s": quality_review.MODEL_TIMEOUT_S,
                "model_total_timeout_s": 300,
                "max_response_bytes": quality_review.MAX_RESPONSE_BYTES,
                "max_prompt_bytes": quality_review.MAX_PROMPT_BYTES,
                "sources": links,
            }
        else:
            config = {
                "model": model,
                "top_k": top_k,
                "threshold": settings.max_distance,
                "embedding": settings.embed_model,
                "version": "1.0",
                "dataset": "sample-v1",
                "sources": links,
            }
        failure = None
        prior_id = None
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_actor(db, actor, "run.execute", "run", None)
                if not can_execute(actor):
                    failure = (
                        PermissionDenied(),
                        "run.execute",
                        None,
                        "forbidden",
                    )
                if failure is None and parent is not None:
                    prow_row = db.execute(
                        "SELECT * FROM runs WHERE id=?", (parent,)
                    ).fetchone()
                    prow = dict(prow_row) if prow_row is not None else None
                    if prow is None or not can_view_run(actor, prow):
                        failure = (
                            NotFound(),
                            "run.retry",
                            parent,
                            "parent_not_found",
                        )
                    elif not can_retry_parent(actor, prow):
                        failure = (
                            PermissionDenied(),
                            "run.retry",
                            parent,
                            "parent_forbidden",
                        )
                    elif prow["scenario"] != scenario:
                        failure = (
                            ValueError("重试任务需与父任务同场景"),
                            "run.retry",
                            parent,
                            "parent_scenario_mismatch",
                        )
                    elif prow["status"] == "running":
                        failure = (
                            ValueError("父任务尚未结束，暂不可重试"),
                            "run.retry",
                            parent,
                            "parent_running",
                        )
                if failure is None:
                    for link in links:
                        link_row = db.execute(
                            "SELECT * FROM runs WHERE id=?", (link,)
                        ).fetchone()
                        row = dict(link_row) if link_row is not None else None
                        if row is None or not can_view_run(actor, row):
                            failure = (
                                NotFound(),
                                "run.link",
                                link,
                                "link_not_found",
                            )
                            break
                        if not can_link_upstream(actor, row):
                            failure = (
                                PermissionDenied(),
                                "run.link",
                                link,
                                "link_forbidden",
                            )
                            break
                if failure is None:
                    prior = db.execute(
                        "SELECT id,owner_id FROM runs WHERE request_key=?",
                        (request,),
                    ).fetchone()
                    if prior is not None:
                        owner = prior["owner_id"]
                        actor_id = getattr(actor, "id", None)
                        if (
                            owner is not None
                            and isinstance(actor_id, str)
                            and actor_id
                            and owner == actor_id
                        ):
                            prior_id = prior["id"]
                        else:
                            failure = (
                                PermissionDenied(),
                                "run.execute",
                                request,
                                "request_key_conflict",
                            )
                    else:
                        mode = (
                            "local_model"
                            if route in (
                                "tool_route",
                                quality_review.ROUTE_SINGLE,
                                quality_review.ROUTE_DUAL,
                            )
                            or model
                            else "rules"
                        )
                        db.execute(
                            """INSERT INTO runs
                               (id,request_key,parent_id,scenario,mode,input_json,
                                config_json,owner_id)
                               VALUES(?,?,?,?,?,?,?,?)""",
                            (
                                key,
                                request,
                                parent,
                                scenario,
                                mode,
                                encode(payload),
                                encode(config),
                                getattr(actor, "id", None),
                            ),
                        )
                        start_detail = {
                            "run_id": key,
                            "scenario": scenario,
                            "parent_id": parent,
                            "mode": mode,
                        }
                        if route != "fixed":
                            start_detail["route"] = route
                        audit.append(
                            db,
                            AuditEvent(
                                action=audit.RUN_START,
                                resource_type="run",
                                resource_id=key,
                                outcome="allow",
                                actor_id=getattr(actor, "id", None),
                                actor_name=_actor_name(actor),
                                detail=start_detail,
                            ),
                        )
                if failure is not None or prior_id is not None:
                    db.execute("ROLLBACK")
                else:
                    db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        if failure is not None:
            exc, action, resource_id, reason = failure
            self._record_deny(actor, action, "run", resource_id, reason)
            raise exc
        if prior_id is not None:
            return prior_id

        if route == "tool_route":
            result = router.route_expense(payload, settings, model)
            deny_info = result.get("deny_info")
            if deny_info:
                path_text = _truncate_text(deny_info.get("path") or "$", 128)
                with self.connection() as db:
                    audit.record_independent(
                        db,
                        AuditEvent(
                            action=audit.TOOL_DENY,
                            resource_type="run",
                            resource_id=key,
                            outcome="deny",
                            actor_id=getattr(actor, "id", None),
                            actor_name=_actor_name(actor),
                            detail={
                                "run_id": key,
                                "error_code": deny_info.get("error_code"),
                                "path": path_text,
                                "call_count": len(result.get("tool_calls") or []),
                                "model_calls": int(result.get("model_calls") or 0),
                                "fallback_reason": deny_info.get(
                                    "fallback_reason"
                                )
                                or deny_info.get("error_code"),
                            },
                        ),
                    )
            status = result.get("status")
            error = result.get("error")
            out = result.get("output")
            calls = list(result.get("tool_calls") or [])
            finish_event = {
                "event": "run.finish",
                "status": status,
                "fallback_used": bool(result.get("fallback_used")),
                "fallback_reason": result.get("fallback_reason"),
                "model_calls": int(result.get("model_calls") or 0),
                "tool_call_count": len(calls),
            }
            steps = _route_steps(result, payload, finish_event)
            with self.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                try:
                    for seq, tool_name, args, result_json, step_elapsed in steps:
                        db.execute(
                            """INSERT INTO steps
                               (run_id,seq,tool,args_json,result_json,elapsed_ms)
                               VALUES(?,?,?,?,?,?)""",
                            (
                                key,
                                seq,
                                tool_name,
                                encode(args),
                                encode(result_json),
                                step_elapsed,
                            ),
                        )
                    stored_out = None
                    if out is not None:
                        stored_out = dict(out)
                        stored_out.update(
                            {
                                "route": "tool_route",
                                "route_version": router.ROUTE_VERSION,
                                "fallback_used": bool(result.get("fallback_used")),
                                "fallback_reason": result.get("fallback_reason"),
                                "model_calls": int(result.get("model_calls") or 0),
                                "tool_calls": calls,
                                "tool_result": list(
                                    result.get("tool_result") or []
                                ),
                                "trace": list(result.get("trace") or [])
                                + [finish_event],
                                "model_raw": list(
                                    result.get("model_raw") or []
                                ),
                                "elapsed_ms": max(
                                    0, int(result.get("elapsed_ms") or 0)
                                ),
                            }
                        )
                    db.execute(
                        """UPDATE runs SET finished_at=CURRENT_TIMESTAMP,
                           status=?,output_json=?,error=? WHERE id=?""",
                        (
                            status,
                            encode(stored_out) if stored_out else None,
                            error,
                            key,
                        ),
                    )
                    tool_results = iter(list(result.get("tool_result") or []))
                    for index, call in enumerate(calls, start=1):
                        if call.get("status") != "ok":
                            continue
                        executed = next(tool_results, {})
                        step_no = call.get("step") or index
                        name = call.get("name") or ""
                        audit.append(
                            db,
                            AuditEvent(
                                action=audit.TOOL_SELECT,
                                resource_type="run",
                                resource_id=key,
                                outcome="allow",
                                actor_id=getattr(actor, "id", None),
                                actor_name=_actor_name(actor),
                                detail={
                                    "run_id": key,
                                    "step": step_no,
                                    "name": name,
                                    "arguments": call.get("arguments") or {},
                                    "call_count": step_no,
                                    "model_calls": int(
                                        result.get("model_calls") or 0
                                    ),
                                },
                            ),
                        )
                        result_json = (
                            executed.get("result", {})
                            if isinstance(executed, dict)
                            else {}
                        )
                        audit.append(
                            db,
                            AuditEvent(
                                action=audit.TOOL_RESULT,
                                resource_type="run",
                                resource_id=key,
                                outcome="allow",
                                actor_id=getattr(actor, "id", None),
                                actor_name=_actor_name(actor),
                                detail={
                                    "run_id": key,
                                    "step": step_no,
                                    "name": name,
                                    "ok": True,
                                    "elapsed_ms": max(
                                        0, int(call.get("elapsed_ms") or 0)
                                    ),
                                    "facts_summary": _tool_facts_summary(
                                        result_json
                                    ),
                                },
                            ),
                        )
                    audit.append(
                        db,
                        AuditEvent(
                            action=audit.RUN_FINISH,
                            resource_type="run",
                            resource_id=key,
                            outcome="allow",
                            actor_id=getattr(actor, "id", None),
                            actor_name=_actor_name(actor),
                            detail={
                                "run_id": key,
                                "status": status,
                                "error": error,
                                "citations": (
                                    len(out.get("citations", [])) if out else 0
                                ),
                                "route": "tool_route",
                                "fallback_used": bool(
                                    result.get("fallback_used")
                                ),
                                "fallback_reason": result.get(
                                    "fallback_reason"
                                ),
                                "tool_call_count": len(calls),
                                "model_calls": int(
                                    result.get("model_calls") or 0
                                ),
                                "elapsed_ms": max(
                                    0, int(result.get("elapsed_ms") or 0)
                                ),
                            },
                        ),
                    )
                    db.execute("COMMIT")
                except BaseException:
                    if db.in_transaction:
                        db.execute("ROLLBACK")
                    raise
            return key

        if route in (quality_review.ROUTE_SINGLE, quality_review.ROUTE_DUAL):
            result = quality_review.route_quality(
                payload, settings, model, route=route
            )
            status = result.get("status")
            error = result.get("error")
            out = result.get("output")
            summary = {
                "route": route,
                "route_version": quality_review.ROUTE_VERSION,
                "requested_mode": result.get("requested_mode"),
                "review_mode": result.get("review_mode"),
                "status": status,
                "fallback_used": bool(result.get("fallback_used")),
                "fallback_reason": result.get("fallback_reason"),
                "review_rounds": int(result.get("review_rounds") or 0),
                "model_calls": int(result.get("model_calls") or 0),
                "model_elapsed_ms": int(result.get("model_elapsed_ms") or 0),
                "elapsed_ms": max(0, int(result.get("elapsed_ms") or 0)),
                "error": error,
            }
            step_result = dict(summary)
            if out is None:
                step_result["trace"] = list(result.get("trace") or [])
                step_result["model_raw"] = list(result.get("model_raw") or [])
            with self.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                try:
                    db.execute(
                        """INSERT INTO steps
                           (run_id,seq,tool,args_json,result_json,elapsed_ms)
                           VALUES(?,?,?,?,?,?)""",
                        (
                            key,
                            1,
                            "quality.model",
                            encode(payload),
                            encode(step_result),
                            max(0, int(result.get("elapsed_ms") or 0)),
                        ),
                    )
                    stored_out = None
                    if out is not None:
                        stored_out = dict(out)
                        stored_out.update(
                            {
                                "route": route,
                                "route_version": quality_review.ROUTE_VERSION,
                                "requested_mode": result.get("requested_mode"),
                                "review_mode": result.get("review_mode"),
                                "fallback_used": bool(
                                    result.get("fallback_used")
                                ),
                                "fallback_reason": result.get(
                                    "fallback_reason"
                                ),
                                "review_rounds": int(
                                    result.get("review_rounds") or 0
                                ),
                                "model_calls": int(
                                    result.get("model_calls") or 0
                                ),
                                "model_elapsed_ms": int(
                                    result.get("model_elapsed_ms") or 0
                                ),
                                "elapsed_ms": max(
                                    0, int(result.get("elapsed_ms") or 0)
                                ),
                                "trace": list(result.get("trace") or []),
                                "model_raw": list(
                                    result.get("model_raw") or []
                                ),
                            }
                        )
                    db.execute(
                        """UPDATE runs SET finished_at=CURRENT_TIMESTAMP,
                           status=?,output_json=?,error=? WHERE id=?""",
                        (
                            status,
                            encode(stored_out) if stored_out else None,
                            error,
                            key,
                        ),
                    )
                    audit.append(
                        db,
                        AuditEvent(
                            action=audit.RUN_FINISH,
                            resource_type="run",
                            resource_id=key,
                            outcome="allow",
                            actor_id=getattr(actor, "id", None),
                            actor_name=_actor_name(actor),
                            detail={
                                "run_id": key,
                                "status": status,
                                "error": error,
                                "citations": (
                                    len(out.get("citations", [])) if out else 0
                                ),
                                "route": route,
                                "requested_mode": result.get(
                                    "requested_mode"
                                ),
                                "review_mode": result.get("review_mode"),
                                "fallback_used": bool(
                                    result.get("fallback_used")
                                ),
                                "fallback_reason": result.get(
                                    "fallback_reason"
                                ),
                                "review_rounds": int(
                                    result.get("review_rounds") or 0
                                ),
                                "model_calls": int(
                                    result.get("model_calls") or 0
                                ),
                                "model_elapsed_ms": int(
                                    result.get("model_elapsed_ms") or 0
                                ),
                                "elapsed_ms": max(
                                    0, int(result.get("elapsed_ms") or 0)
                                ),
                            },
                        ),
                    )
                    db.execute("COMMIT")
                except BaseException:
                    if db.in_transaction:
                        db.execute("ROLLBACK")
                    raise
            return key

        start = time.monotonic()
        status = "review"
        error = None
        out = None
        try:
            if model:
                if scenario != "knowledge" or not payload["问题"].strip():
                    raise ValueError("本地模型模式需要知识问答问题")
                res = answer(payload["问题"], settings, model, top_k)
                out = {
                    "draft": res["answer"],
                    "citations": res["sources"],
                    "facts": {
                        "generated": res["generated"],
                        "distances": [h["distance"] for h in res["hits"]],
                    },
                    "warnings": [] if res["sources"] else ["缺少有效依据"],
                }
            else:
                out = execute(scenario, payload)
            if not out["citations"]:
                status = "needs_input"
        except Exception as exc:  # noqa: BLE001 — 持久化任务失败原因
            status = (
                "needs_input" if isinstance(exc, ValueError) and not model else "failed"
            )
            error = str(exc) or type(exc).__name__
        elapsed = round((time.monotonic() - start) * 1000)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if scenario == "personal" and out:
                    for task in out["facts"]["tasks"]:
                        prior = db.execute(
                            """SELECT title,due_on FROM tasks
                               WHERE owner_id=? AND source_type=?
                                 AND source_id=? AND action_id=?""",
                            (getattr(actor, "id", None), *task[:3]),
                        ).fetchone()
                        if prior and list(prior) != task[3:]:
                            error = "相同来源编号的任务内容冲突，请核对原记录"
                            status = "needs_input"
                            break
                    else:
                        db.executemany(
                            """INSERT OR IGNORE INTO tasks
                               (owner_id,source_type,source_id,action_id,title,
                                due_on,run_id)
                               VALUES(?,?,?,?,?,?,?)""",
                            [
                                (getattr(actor, "id", None), *task, key)
                                for task in out["facts"]["tasks"]
                            ],
                        )
                db.execute(
                    """INSERT INTO steps
                       (run_id,seq,tool,args_json,result_json,elapsed_ms)
                       VALUES(?,?,?,?,?,?)""",
                    (
                        key,
                        1,
                        "rag.answer" if model else scenario,
                        encode(payload),
                        encode(out or {"error": error}),
                        elapsed,
                    ),
                )
                db.execute(
                    """UPDATE runs SET finished_at=CURRENT_TIMESTAMP,
                       status=?,output_json=?,error=? WHERE id=?""",
                    (status, encode(out) if out else None, error, key),
                )
                audit.append(
                    db,
                    AuditEvent(
                        action=audit.RUN_FINISH,
                        resource_type="run",
                        resource_id=key,
                        outcome="allow",
                        actor_id=getattr(actor, "id", None),
                        actor_name=_actor_name(actor),
                        detail={
                            "run_id": key,
                            "status": status,
                            "error": error,
                            "citations": (
                                len(out.get("citations", [])) if out else 0
                            ),
                        },
                    ),
                )
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return key

    def log_export(self, actor, key, format):
        with self.connection() as db:
            self._validate_actor(db, actor, "export.run", "run", key)
            if format not in ("json", "markdown"):
                raise ValueError("不支持的导出格式")
            row = db.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone()
            run = dict(row) if row is not None else None
            allowed = run is not None and can_export_run(actor, run)
            detail = {"run_id": key, "format": format}
            if not allowed:
                detail["reason"] = "not_found"
            result = audit.record_independent(
                db,
                AuditEvent(
                    action=audit.EXPORT_RUN,
                    resource_type="run",
                    resource_id=None if key is None else str(key),
                    outcome="allow" if allowed else "deny",
                    actor_id=_existing_actor_id(db, actor),
                    actor_name=_actor_name(actor),
                    detail=detail,
                ),
            )
        if not allowed:
            raise NotFound()
        return result

    def audit_entries(self, actor, filters=None):
        with self.connection() as db:
            self._validate_actor(db, actor, "audit.view", "audit", None)
        return audit.query_entries(self.path, actor, filters)

    def export_audit(self, actor, format="json", filters=None):
        with self.connection() as db:
            self._validate_actor(db, actor, "export.audit", "audit", None)
        if not can_export_audit(actor):
            self._record_deny(actor, "export.audit", "audit", None, "forbidden")
            raise PermissionDenied()
        if format != "json":
            raise ValueError("不支持的审计导出格式")
        payload = audit.export_payload(self.path, actor, filters)
        with self.connection() as db:
            audit.record_independent(
                db,
                AuditEvent(
                    action=audit.EXPORT_AUDIT,
                    resource_type="audit",
                    resource_id=None,
                    outcome="allow",
                    actor_id=_existing_actor_id(db, actor),
                    actor_name=_actor_name(actor),
                    detail={
                        "format": format,
                        "count": payload["count"],
                        "filters": dict(filters or {}),
                    },
                ),
            )
        return payload

    def verify_audit(self, actor):
        with self.connection() as db:
            self._validate_actor(db, actor, "audit.verify", "audit", None)
        if not can_verify_audit(actor):
            self._record_deny(actor, "audit.verify", "audit", None, "forbidden")
            raise PermissionDenied()
        return audit.verify_chain(self.path)

    def record_index(
        self,
        actor,
        action,
        success,
        fragment_count=None,
        error=None,
        detail=None,
    ):
        attempted = (
            action
            if isinstance(action, str) and action.startswith("index.")
            else f"index.{action}"
        )
        with self.connection() as db:
            self._validate_actor(db, actor, attempted, "index", None)
        if not can_manage_index(actor):
            self._record_deny(actor, attempted, "index", None, "forbidden")
            raise PermissionDenied()
        actions = {
            "rebuild": audit.INDEX_REBUILD,
            "index.rebuild": audit.INDEX_REBUILD,
            "rollback": audit.INDEX_ROLLBACK,
            "index.rollback": audit.INDEX_ROLLBACK,
        }
        event_action = actions.get(action)
        if event_action is None:
            raise ValueError("无效的索引操作")
        if isinstance(fragment_count, dict) and detail is None:
            detail = fragment_count
            fragment_count = None
        merged = dict(detail or {})
        merged["success"] = bool(success)
        if fragment_count is not None:
            merged["fragment_count"] = fragment_count
        elif "fragment_count" not in merged:
            merged["fragment_count"] = None
        if error is not None:
            merged["error"] = (
                error if isinstance(error, str) else str(error)
            )
        elif "error" not in merged:
            merged["error"] = None
        with self.connection() as db:
            return audit.record_independent(
                db,
                AuditEvent(
                    action=event_action,
                    resource_type="index",
                    resource_id=None,
                    outcome="allow" if success else "deny",
                    actor_id=_existing_actor_id(db, actor),
                    actor_name=_actor_name(actor),
                    detail=merged,
                ),
            )
