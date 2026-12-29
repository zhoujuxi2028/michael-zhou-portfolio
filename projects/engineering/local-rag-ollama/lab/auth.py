"""认证、bcrypt 密码策略、登录锁定、用户管理与会话解析。"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import bcrypt

from . import audit
from .audit import (
    AuditEvent,
    clock_datetime,
    format_utc,
    parse_utc,
    utc_now,
)
from .permissions import (
    Actor,
    LabError,
    NotFound,
    PermissionDenied,
    can_manage_users,
)

DEFAULT_BCRYPT_ROUNDS = 12
MIN_BCRYPT_ROUNDS = 4
MAX_BCRYPT_ROUNDS = 15
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_BYTES = 72
MIN_USERNAME_LENGTH = 1
MAX_USERNAME_LENGTH = 32
MAX_FAILED_ATTEMPTS = 5
LOCK_DURATION = timedelta(minutes=15)
ROLES = ("operator", "reviewer", "admin")
LOGIN_FAILED_MESSAGE = "用户名或密码错误，或账号暂不可用"
DEFAULT_TIMEOUT = 10.0

_USER_COLUMNS = (
    "id, username, password_hash, role, active, failed_attempts, "
    "locked_until, session_version, created_at, updated_at"
)
_USER_SELECT = f"SELECT {_USER_COLUMNS} FROM users"


class AuthenticationError(LabError):
    """登录失败统一提示，不泄露用户存在性、锁定或停用细节。"""

    def __init__(self, message: str = LOGIN_FAILED_MESSAGE):
        super().__init__(message)


def bcrypt_rounds() -> int:
    raw = os.getenv("LAB_BCRYPT_ROUNDS")
    if raw is None or not raw.strip():
        return DEFAULT_BCRYPT_ROUNDS
    try:
        rounds = int(raw.strip())
    except ValueError as exc:
        raise ValueError("LAB_BCRYPT_ROUNDS 必须为 4-15 的整数") from exc
    if not MIN_BCRYPT_ROUNDS <= rounds <= MAX_BCRYPT_ROUNDS:
        raise ValueError("LAB_BCRYPT_ROUNDS 必须为 4-15 的整数")
    return rounds


def validate_password(password) -> str:
    if not isinstance(password, str):
        raise ValueError("密码必须为字符串")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError("密码至少需要 8 个字符")
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("密码 UTF-8 字节长度不能超过 72")
    if "\x00" in password:
        raise ValueError("密码包含非法字符")
    return password


def validate_username(username) -> str:
    if not isinstance(username, str):
        raise ValueError("用户名必须为字符串")
    trimmed = username.strip()
    if not MIN_USERNAME_LENGTH <= len(trimmed) <= MAX_USERNAME_LENGTH:
        raise ValueError("用户名长度需为 1-32 个字符")
    return trimmed


def validate_role(role) -> str:
    if role not in ROLES:
        raise ValueError("无效的角色")
    return role


def hash_password(password, rounds=None) -> str:
    validate_password(password)
    selected = bcrypt_rounds() if rounds is None else rounds
    if (
        not isinstance(selected, int)
        or isinstance(selected, bool)
        or not MIN_BCRYPT_ROUNDS <= selected <= MAX_BCRYPT_ROUNDS
    ):
        raise ValueError("bcrypt rounds 必须为 4-15 的整数")
    hashed = bcrypt.hashpw(
        password.encode("utf-8"), bcrypt.gensalt(rounds=selected)
    )
    return hashed.decode("ascii")


def _check_bcrypt(password, hashed) -> bool:
    try:
        if isinstance(password, str):
            raw_password = password.encode("utf-8")
        elif isinstance(password, bytes):
            raw_password = password
        else:
            return False
        if isinstance(hashed, str):
            raw_hash = hashed.encode("utf-8")
        elif isinstance(hashed, bytes):
            raw_hash = hashed
        else:
            return False
        return bool(bcrypt.checkpw(raw_password, raw_hash))
    except (ValueError, TypeError):
        return False


def verify_password(password, hashed) -> bool:
    return _check_bcrypt(password, hashed)


DUMMY_HASH = bcrypt.hashpw(
    b"dummy-password-for-timing-equalization",
    bcrypt.gensalt(rounds=bcrypt_rounds()),
).decode("ascii")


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


@contextmanager
def _write_tx(db: sqlite3.Connection):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    else:
        db.execute("COMMIT")


def _public_user(row) -> dict:
    return {
        "id": row[0],
        "username": row[1],
        "role": row[3],
        "active": row[4],
        "failed_attempts": row[5],
        "locked_until": row[6],
        "session_version": row[7],
        "created_at": row[8],
        "updated_at": row[9],
    }


def _existing_actor_id(db: sqlite3.Connection, actor) -> str | None:
    raw = getattr(actor, "id", None)
    if not isinstance(raw, str) or not raw:
        return None
    row = db.execute("SELECT 1 FROM users WHERE id=?", (raw,)).fetchone()
    return raw if row is not None else None


def _actor_name(actor) -> str:
    name = getattr(actor, "username", None)
    return name if isinstance(name, str) and name else "anonymous"


def _require_admin(db, actor, attempted_action, resource_id=None, clock=None) -> None:
    actor_id = getattr(actor, "id", None)
    row = None
    if isinstance(actor_id, str) and actor_id:
        row = db.execute(
            "SELECT id, username, role, active, session_version FROM users WHERE id=?",
            (actor_id,),
        ).fetchone()
    reason = None
    if row is None:
        reason = "session_invalid"
    else:
        db_role, db_active, db_version = row[2], row[3], row[4]
        actor_role = getattr(actor, "role", None)
        actor_version = getattr(actor, "session_version", None)
        if db_active != 1 or db_role != actor_role:
            reason = "session_invalid"
        elif actor_version is not None and actor_version != db_version:
            reason = "session_invalid"
        elif not can_manage_users(actor) or db_role != "admin":
            reason = "forbidden"
    if reason is None:
        return
    audit.record_independent(
        db,
        AuditEvent(
            action=audit.ACCESS_DENY,
            resource_type="user",
            resource_id=None if resource_id is None else str(resource_id),
            outcome="deny",
            actor_id=_existing_actor_id(db, actor),
            actor_name=_actor_name(actor),
            detail={
                "attempted_action": attempted_action,
                "resource_type": "user",
                "resource_id": resource_id,
                "reason": reason,
            },
            created_at=utc_now(clock),
        ),
    )
    raise PermissionDenied()


def has_users(target) -> bool:
    with _use_connection(target) as db:
        return db.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None


def bootstrap_admin(target, username, password, clock=None) -> dict:
    uname = validate_username(username)
    password_hash = hash_password(password)
    now_str = utc_now(clock)
    uid = uuid4().hex
    with _use_connection(target) as db:
        with _write_tx(db):
            if db.execute("SELECT count(*) FROM users").fetchone()[0]:
                raise ValueError("系统已完成初始化，无法重复创建首个管理员")
            db.execute(
                """INSERT INTO users
                   (id,username,password_hash,role,active,failed_attempts,
                    locked_until,session_version,created_at,updated_at)
                   VALUES(?,?,?,'admin',1,0,NULL,1,?,?)""",
                (uid, uname, password_hash, now_str, now_str),
            )
            audit.append(
                db,
                AuditEvent(
                    action=audit.USER_BOOTSTRAP,
                    resource_type="user",
                    resource_id=uid,
                    outcome="allow",
                    actor_id=uid,
                    actor_name=uname,
                    detail={"username": uname, "role": "admin"},
                    created_at=now_str,
                ),
            )
            row = db.execute(_USER_SELECT + " WHERE id=?", (uid,)).fetchone()
        return _public_user(row)


def authenticate(target, username, password, clock=None) -> dict:
    uname = username.strip() if isinstance(username, str) else ""
    with _use_connection(target) as db:
        row = db.execute(_USER_SELECT + " WHERE username=?", (uname,)).fetchone()
        if row is None:
            _check_bcrypt(password if isinstance(password, str) else "", DUMMY_HASH)
            now_str = utc_now(clock)
            audit.record_independent(
                db,
                AuditEvent(
                    action=audit.AUTH_LOGIN,
                    resource_type="user",
                    resource_id=None,
                    outcome="deny",
                    actor_id=None,
                    actor_name="anonymous",
                    detail={"username": uname, "reason": "unknown"},
                    created_at=now_str,
                ),
            )
            raise AuthenticationError()
        uid, initial_username, initial_hash = row[0], row[1], row[2]
        verified = _check_bcrypt(password, initial_hash)
        now_dt = clock_datetime(clock)
        now_str = format_utc(now_dt)
        result = None
        with _write_tx(db):
            current = db.execute(
                _USER_SELECT + " WHERE id=?", (uid,)
            ).fetchone()
            if current is None:
                audit.append(
                    db,
                    AuditEvent(
                        action=audit.AUTH_LOGIN,
                        resource_type="user",
                        resource_id=None,
                        outcome="deny",
                        actor_id=None,
                        actor_name="anonymous",
                        detail={"username": uname, "reason": "unknown"},
                        created_at=now_str,
                    ),
                )
            else:
                cur_username = current[1]
                cur_hash = current[2]
                cur_role = current[3]
                cur_active = current[4]
                cur_failed = current[5]
                cur_locked = current[6]
                cur_version = current[7]
                locked_dt = None
                if cur_locked:
                    try:
                        locked_dt = parse_utc(cur_locked)
                    except (TypeError, ValueError):
                        locked_dt = None
                if locked_dt is not None and locked_dt > now_dt:
                    audit.append(
                        db,
                        AuditEvent(
                            action=audit.AUTH_LOGIN,
                            resource_type="user",
                            resource_id=uid,
                            outcome="deny",
                            actor_id=uid,
                            actor_name=cur_username,
                            detail={
                                "username": cur_username,
                                "reason": "locked",
                            },
                            created_at=now_str,
                        ),
                    )
                else:
                    expired_lock = (
                        locked_dt is not None and locked_dt <= now_dt
                    )
                    base_failed = 0 if expired_lock else cur_failed
                    password_ok = verified and cur_hash == initial_hash
                    if password_ok and cur_active == 1:
                        db.execute(
                            """UPDATE users
                               SET failed_attempts=0, locked_until=NULL, updated_at=?
                               WHERE id=?""",
                            (now_str, uid),
                        )
                        audit.append(
                            db,
                            AuditEvent(
                                action=audit.AUTH_LOGIN,
                                resource_type="user",
                                resource_id=uid,
                                outcome="allow",
                                actor_id=uid,
                                actor_name=cur_username,
                                detail={
                                    "username": cur_username,
                                    "reason": "ok",
                                },
                                created_at=now_str,
                            ),
                        )
                        result = {
                            "id": uid,
                            "username": cur_username,
                            "role": cur_role,
                            "active": 1,
                            "failed_attempts": 0,
                            "locked_until": None,
                            "session_version": cur_version,
                            "created_at": current[8],
                            "updated_at": now_str,
                        }
                    else:
                        reason = (
                            "disabled" if cur_active != 1 else "bad_password"
                        )
                        attempts = base_failed + 1
                        locked_until = None
                        if attempts >= MAX_FAILED_ATTEMPTS:
                            locked_until = format_utc(now_dt + LOCK_DURATION)
                        db.execute(
                            """UPDATE users
                               SET failed_attempts=?, locked_until=?, updated_at=?
                               WHERE id=?""",
                            (attempts, locked_until, now_str, uid),
                        )
                        audit.append(
                            db,
                            AuditEvent(
                                action=audit.AUTH_LOGIN,
                                resource_type="user",
                                resource_id=uid,
                                outcome="deny",
                                actor_id=uid,
                                actor_name=cur_username,
                                detail={
                                    "username": cur_username,
                                    "reason": reason,
                                },
                                created_at=now_str,
                            ),
                        )
                        if locked_until is not None:
                            audit.append(
                                db,
                                AuditEvent(
                                    action=audit.AUTH_LOCK,
                                    resource_type="user",
                                    resource_id=uid,
                                    outcome="deny",
                                    actor_id=uid,
                                    actor_name=cur_username,
                                    detail={
                                        "username": cur_username,
                                        "locked_until": locked_until,
                                    },
                                    created_at=now_str,
                                ),
                            )
        if result is None:
            raise AuthenticationError()
        return result


def resolve_session(target, user_id, session_version) -> Actor | None:
    if not isinstance(user_id, str) or not user_id:
        return None
    with _use_connection(target) as db:
        row = db.execute(
            """SELECT id, username, role, active, session_version
               FROM users WHERE id=?""",
            (user_id,),
        ).fetchone()
    if row is None:
        return None
    uid, uname, role, active, stored_version = (
        row[0],
        row[1],
        row[2],
        row[3],
        row[4],
    )
    if active != 1:
        return None
    if stored_version != session_version:
        return None
    if role not in ROLES:
        return None
    return Actor(uid, uname, role, stored_version)


def record_logout(target, actor, clock=None) -> dict:
    with _use_connection(target) as db:
        aid = _existing_actor_id(db, actor)
        name = _actor_name(actor)
        return audit.record_independent(
            db,
            AuditEvent(
                action=audit.AUTH_LOGOUT,
                resource_type="user",
                resource_id=aid,
                outcome="allow",
                actor_id=aid,
                actor_name=name,
                detail={},
                created_at=utc_now(clock),
            ),
        )


def list_users(target, actor) -> list[dict]:
    with _use_connection(target) as db:
        _require_admin(db, actor, "user.list", None)
        rows = db.execute(
            _USER_SELECT + " ORDER BY username COLLATE NOCASE, id"
        ).fetchall()
    return [_public_user(row) for row in rows]


def create_user(target, actor, username, password, role, clock=None) -> dict:
    with _use_connection(target) as db:
        _require_admin(db, actor, "user.create", None, clock=clock)
        uname = validate_username(username)
        validate_role(role)
        password_hash = hash_password(password)
        now_str = utc_now(clock)
        uid = uuid4().hex
        with _write_tx(db):
            if db.execute(
                "SELECT 1 FROM users WHERE username=?", (uname,)
            ).fetchone():
                raise ValueError("用户名已存在")
            db.execute(
                """INSERT INTO users
                   (id,username,password_hash,role,active,failed_attempts,
                    locked_until,session_version,created_at,updated_at)
                   VALUES(?,?,?,?,1,0,NULL,1,?,?)""",
                (uid, uname, password_hash, role, now_str, now_str),
            )
            audit.append(
                db,
                AuditEvent(
                    action=audit.USER_CREATE,
                    resource_type="user",
                    resource_id=uid,
                    outcome="allow",
                    actor_id=getattr(actor, "id", None),
                    actor_name=_actor_name(actor),
                    detail={
                        "target_user_id": uid,
                        "username": uname,
                        "role": role,
                    },
                    created_at=now_str,
                ),
            )
            row = db.execute(_USER_SELECT + " WHERE id=?", (uid,)).fetchone()
        return _public_user(row)


def _fetch_target(db, user_id):
    row = db.execute(_USER_SELECT + " WHERE id=?", (user_id,)).fetchone()
    if row is None:
        raise NotFound()
    return row


def disable_user(target, actor, user_id, clock=None) -> dict:
    with _use_connection(target) as db:
        _require_admin(db, actor, "user.disable", user_id, clock=clock)
        now_str = utc_now(clock)
        with _write_tx(db):
            row = _fetch_target(db, user_id)
            uid, uname, role, active, version = (
                row[0],
                row[1],
                row[3],
                row[4],
                row[7],
            )
            if getattr(actor, "id", None) == uid:
                raise ValueError("不能停用当前登录的管理员账号")
            if active == 1 and role == "admin":
                active_admins = db.execute(
                    "SELECT count(*) FROM users WHERE role='admin' AND active=1"
                ).fetchone()[0]
                if active_admins <= 1:
                    raise ValueError("必须保留至少一名启用的管理员")
            new_version = version + 1 if active == 1 else version
            db.execute(
                """UPDATE users SET active=0, session_version=?, updated_at=?
                   WHERE id=?""",
                (new_version, now_str, uid),
            )
            audit.append(
                db,
                AuditEvent(
                    action=audit.USER_DISABLE,
                    resource_type="user",
                    resource_id=uid,
                    outcome="allow",
                    actor_id=getattr(actor, "id", None),
                    actor_name=_actor_name(actor),
                    detail={
                        "target_user_id": uid,
                        "username": uname,
                        "active": 0,
                        "session_version": new_version,
                    },
                    created_at=now_str,
                ),
            )
            updated = _fetch_target(db, uid)
        return _public_user(updated)


def enable_user(target, actor, user_id, clock=None) -> dict:
    with _use_connection(target) as db:
        _require_admin(db, actor, "user.enable", user_id, clock=clock)
        now_str = utc_now(clock)
        with _write_tx(db):
            row = _fetch_target(db, user_id)
            uid, uname = row[0], row[1]
            db.execute(
                "UPDATE users SET active=1, updated_at=? WHERE id=?",
                (now_str, uid),
            )
            audit.append(
                db,
                AuditEvent(
                    action=audit.USER_ENABLE,
                    resource_type="user",
                    resource_id=uid,
                    outcome="allow",
                    actor_id=getattr(actor, "id", None),
                    actor_name=_actor_name(actor),
                    detail={
                        "target_user_id": uid,
                        "username": uname,
                        "active": 1,
                    },
                    created_at=now_str,
                ),
            )
            updated = _fetch_target(db, uid)
        return _public_user(updated)


def change_user_role(target, actor, user_id, new_role, clock=None) -> dict:
    with _use_connection(target) as db:
        _require_admin(db, actor, "user.role_change", user_id, clock=clock)
        validate_role(new_role)
        now_str = utc_now(clock)
        with _write_tx(db):
            row = _fetch_target(db, user_id)
            uid, uname, old_role, active = row[0], row[1], row[3], row[4]
            if getattr(actor, "id", None) == uid and new_role != old_role:
                raise ValueError("不能修改当前登录管理员的角色")
            if (
                old_role == "admin"
                and active == 1
                and new_role != "admin"
            ):
                active_admins = db.execute(
                    "SELECT count(*) FROM users WHERE role='admin' AND active=1"
                ).fetchone()[0]
                if active_admins <= 1:
                    raise ValueError("必须保留至少一名启用的管理员")
            db.execute(
                "UPDATE users SET role=?, updated_at=? WHERE id=?",
                (new_role, now_str, uid),
            )
            audit.append(
                db,
                AuditEvent(
                    action=audit.USER_ROLE_CHANGE,
                    resource_type="user",
                    resource_id=uid,
                    outcome="allow",
                    actor_id=getattr(actor, "id", None),
                    actor_name=_actor_name(actor),
                    detail={
                        "target_user_id": uid,
                        "username": uname,
                        "old_role": old_role,
                        "new_role": new_role,
                    },
                    created_at=now_str,
                ),
            )
            updated = _fetch_target(db, uid)
        return _public_user(updated)


def reset_password(target, actor, user_id, new_password, clock=None) -> dict:
    with _use_connection(target) as db:
        _require_admin(db, actor, "user.password_reset", user_id, clock=clock)
        password_hash = hash_password(new_password)
        now_str = utc_now(clock)
        with _write_tx(db):
            row = _fetch_target(db, user_id)
            uid, uname, version = row[0], row[1], row[7]
            new_version = version + 1
            db.execute(
                """UPDATE users
                   SET password_hash=?, failed_attempts=0, locked_until=NULL,
                       session_version=?, updated_at=?
                   WHERE id=?""",
                (password_hash, new_version, now_str, uid),
            )
            audit.append(
                db,
                AuditEvent(
                    action=audit.USER_PASSWORD_RESET,
                    resource_type="user",
                    resource_id=uid,
                    outcome="allow",
                    actor_id=getattr(actor, "id", None),
                    actor_name=_actor_name(actor),
                    detail={
                        "target_user_id": uid,
                        "username": uname,
                        "session_version": new_version,
                    },
                    created_at=now_str,
                ),
            )
            updated = _fetch_target(db, uid)
        return _public_user(updated)


def unlock_user(target, actor, user_id, clock=None) -> dict:
    with _use_connection(target) as db:
        _require_admin(db, actor, "user.unlock", user_id, clock=clock)
        now_str = utc_now(clock)
        with _write_tx(db):
            row = _fetch_target(db, user_id)
            uid, uname = row[0], row[1]
            db.execute(
                """UPDATE users
                   SET failed_attempts=0, locked_until=NULL, updated_at=?
                   WHERE id=?""",
                (now_str, uid),
            )
            audit.append(
                db,
                AuditEvent(
                    action=audit.USER_UNLOCK,
                    resource_type="user",
                    resource_id=uid,
                    outcome="allow",
                    actor_id=getattr(actor, "id", None),
                    actor_name=_actor_name(actor),
                    detail={
                        "target_user_id": uid,
                        "username": uname,
                    },
                    created_at=now_str,
                ),
            )
            updated = _fetch_target(db, uid)
        return _public_user(updated)
