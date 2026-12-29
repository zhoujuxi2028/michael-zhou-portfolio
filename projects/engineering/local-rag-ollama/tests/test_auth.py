import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import bcrypt
import pytest

from lab import audit, auth
from lab.audit import format_utc, verify_chain
from lab.permissions import Actor, PermissionDenied, NotFound, can_execute

PASSWORD = "RightPass!1"
WRONG = "WrongPass!1"


def test_password_policy_and_hash():
    with pytest.raises(ValueError):
        auth.hash_password("short7!")
    with pytest.raises(ValueError):
        auth.hash_password("密" * 25)
    with pytest.raises(ValueError):
        auth.hash_password("")
    hashed = auth.hash_password("a" * 72)
    assert hashed != "a" * 72
    assert hashed.startswith("$2b$")
    assert len(hashed) == 60
    assert auth.verify_password("a" * 72, hashed) is True
    assert auth.verify_password("a" * 71 + "b", hashed) is False
    assert auth.verify_password("x", "not-a-bcrypt-hash") is False
    unicode_password = "密码密码密码密码"
    assert len(unicode_password) == 8
    assert auth.verify_password(
        unicode_password, auth.hash_password(unicode_password)
    )


def test_bcrypt_rounds_env_and_boundaries(monkeypatch):
    monkeypatch.delenv("LAB_BCRYPT_ROUNDS", raising=False)
    assert auth.bcrypt_rounds() == 12
    for bad in ("abc", "3", "16", "-1", "0", "4.5"):
        monkeypatch.setenv("LAB_BCRYPT_ROUNDS", bad)
        with pytest.raises(ValueError):
            auth.bcrypt_rounds()
    monkeypatch.setenv("LAB_BCRYPT_ROUNDS", "5")
    assert auth.bcrypt_rounds() == 5
    hashed = auth.hash_password(PASSWORD)
    assert hashed.split("$")[2] == "05"
    assert auth.verify_password(PASSWORD, hashed)
    hashed6 = auth.hash_password(PASSWORD, rounds=6)
    assert hashed6.split("$")[2] == "06"
    with pytest.raises(ValueError):
        auth.hash_password(PASSWORD, rounds=3)
    assert len(auth.DUMMY_HASH) == 60
    assert auth.DUMMY_HASH.startswith("$2b$")


def test_bootstrap_admin_once_and_audit(db, clock):
    user = auth.bootstrap_admin(db, "  FirstAdmin ", "AdminPass!1", clock=clock)
    assert user["username"] == "FirstAdmin"
    assert user["role"] == "admin"
    assert user["active"] == 1
    assert user["session_version"] == 1
    assert "password_hash" not in user
    assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 1
    stored = db.execute(
        "SELECT password_hash FROM users WHERE id=?", (user["id"],)
    ).fetchone()[0]
    assert stored != "AdminPass!1"
    assert stored.startswith("$2b$")
    with pytest.raises(ValueError):
        auth.bootstrap_admin(db, "second", "AdminPass!1", clock=clock)
    assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 1
    event = db.execute(
        """SELECT actor_id, actor_name, action, outcome, detail_json
           FROM audit_log WHERE action='user.bootstrap'"""
    ).fetchone()
    assert event["actor_id"] == user["id"]
    assert event["outcome"] == "allow"
    assert json.loads(event["detail_json"]) == {
        "role": "admin",
        "username": "FirstAdmin",
    }
    assert verify_chain(db)["ok"] is True


def test_concurrent_bootstrap_only_one_admin(v2_path, connect_v2):
    barrier = threading.Barrier(2)

    def attempt(idx):
        barrier.wait(timeout=5)
        try:
            return auth.bootstrap_admin(
                v2_path, f"admin{idx}", "AdminPass!1"
            )
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))
    assert sum(result is not None for result in results) == 1
    db = connect_v2()
    assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 1
    assert (
        db.execute(
            "SELECT count(*) FROM audit_log WHERE action='user.bootstrap'"
        ).fetchone()[0]
        == 1
    )
    assert verify_chain(db)["ok"] is True


def test_username_and_role_validation(db, admin_actor):
    with pytest.raises(ValueError):
        auth.create_user(db, admin_actor, "   ", PASSWORD, "operator")
    with pytest.raises(ValueError):
        auth.create_user(db, admin_actor, "x" * 33, PASSWORD, "operator")
    with pytest.raises(ValueError):
        auth.create_user(db, admin_actor, "valid", PASSWORD, "superuser")
    user = auth.create_user(db, admin_actor, "  Alice  ", PASSWORD, "operator")
    assert user["username"] == "Alice"
    assert "password_hash" not in user
    with pytest.raises(ValueError):
        auth.create_user(db, admin_actor, "alice", PASSWORD, "operator")
    with pytest.raises(ValueError):
        auth.create_user(db, admin_actor, "bob", "short", "operator")


def test_unknown_user_uses_dummy_bcrypt(db, make_actor, monkeypatch):
    make_actor("operator", username="op_dummy", password=PASSWORD)
    calls = []
    real = bcrypt.checkpw

    def spy(pw, hashed):
        calls.append((pw, hashed))
        return real(pw, hashed)

    monkeypatch.setattr(auth.bcrypt, "checkpw", spy)
    with pytest.raises(auth.AuthenticationError) as unknown:
        auth.authenticate(db, "nobody_here", "some-password")
    assert str(unknown.value) == auth.LOGIN_FAILED_MESSAGE
    assert len(calls) == 1
    assert calls[0][0] == b"some-password"
    assert calls[0][1] == auth.DUMMY_HASH.encode("utf-8")

    calls.clear()
    with pytest.raises(auth.AuthenticationError) as bad:
        auth.authenticate(db, "op_dummy", WRONG)
    assert str(bad.value) == str(unknown.value)
    assert len(calls) == 1
    assert calls[0][1] != auth.DUMMY_HASH.encode("utf-8")

    rows = db.execute(
        """SELECT actor_id, actor_name, action, outcome, detail_json
           FROM audit_log WHERE action='auth.login' ORDER BY id"""
    ).fetchall()
    unknown_row = [r for r in rows if "nobody_here" in r["detail_json"]][-1]
    assert unknown_row["actor_id"] is None
    assert unknown_row["outcome"] == "deny"
    detail = json.loads(unknown_row["detail_json"])
    assert detail["reason"] == "unknown"
    assert detail["username"] == "nobody_here"
    assert verify_chain(db)["ok"] is True


def test_lockout_after_five_failures_and_exact_expiry(db, make_actor, clock):
    actor = make_actor("operator", username="lockee", password=PASSWORD)
    for attempt in range(1, 5):
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate(db, "lockee", WRONG, clock=clock)
        row = db.execute(
            "SELECT failed_attempts, locked_until FROM users WHERE id=?",
            (actor.id,),
        ).fetchone()
        assert row["failed_attempts"] == attempt
        assert row["locked_until"] is None

    with pytest.raises(auth.AuthenticationError):
        auth.authenticate(db, "lockee", WRONG, clock=clock)
    row = db.execute(
        "SELECT failed_attempts, locked_until FROM users WHERE id=?",
        (actor.id,),
    ).fetchone()
    assert row["failed_attempts"] == 5
    expected_until = format_utc(clock.current + timedelta(minutes=15))
    assert row["locked_until"] == expected_until
    assert (
        db.execute(
            """SELECT count(*) FROM audit_log
               WHERE action='auth.login' AND outcome='deny' AND actor_id=?""",
            (actor.id,),
        ).fetchone()[0]
        == 5
    )
    assert (
        db.execute(
            """SELECT count(*) FROM audit_log
               WHERE action='auth.lock' AND outcome='deny' AND actor_id=?""",
            (actor.id,),
        ).fetchone()[0]
        == 1
    )

    with pytest.raises(auth.AuthenticationError) as locked:
        auth.authenticate(db, "lockee", PASSWORD, clock=clock)
    assert str(locked.value) == auth.LOGIN_FAILED_MESSAGE
    unchanged = db.execute(
        "SELECT failed_attempts, locked_until FROM users WHERE id=?",
        (actor.id,),
    ).fetchone()
    assert unchanged["failed_attempts"] == 5
    assert unchanged["locked_until"] == expected_until
    last_login = db.execute(
        """SELECT detail_json FROM audit_log
           WHERE action='auth.login' AND actor_id=? ORDER BY id DESC LIMIT 1""",
        (actor.id,),
    ).fetchone()
    assert json.loads(last_login["detail_json"])["reason"] == "locked"

    clock.advance(minutes=15)
    user = auth.authenticate(db, "lockee", PASSWORD, clock=clock)
    assert user["id"] == actor.id
    assert user["role"] == "operator"
    cleared = db.execute(
        "SELECT failed_attempts, locked_until FROM users WHERE id=?",
        (actor.id,),
    ).fetchone()
    assert cleared["failed_attempts"] == 0
    assert cleared["locked_until"] is None
    assert verify_chain(db)["ok"] is True


def test_expired_lock_resets_counter_then_attempt_counts(db, make_actor, clock):
    actor = make_actor("operator", username="expired", password=PASSWORD)
    for _ in range(5):
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate(db, "expired", WRONG, clock=clock)
    clock.advance(minutes=15)
    with pytest.raises(auth.AuthenticationError):
        auth.authenticate(db, "expired", WRONG, clock=clock)
    row = db.execute(
        "SELECT failed_attempts, locked_until FROM users WHERE id=?",
        (actor.id,),
    ).fetchone()
    assert row["failed_attempts"] == 1
    assert row["locked_until"] is None


def test_success_clears_failures(db, make_actor, clock):
    actor = make_actor("operator", username="clearer", password=PASSWORD)
    for _ in range(3):
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate(db, "clearer", WRONG, clock=clock)
    user = auth.authenticate(db, "clearer", PASSWORD, clock=clock)
    assert user["id"] == actor.id
    assert user["session_version"] == 1
    row = db.execute(
        "SELECT failed_attempts, locked_until FROM users WHERE id=?",
        (actor.id,),
    ).fetchone()
    assert row["failed_attempts"] == 0
    assert row["locked_until"] is None
    for attempt in range(1, 5):
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate(db, "clearer", WRONG, clock=clock)
        row = db.execute(
            "SELECT failed_attempts, locked_until FROM users WHERE id=?",
            (actor.id,),
        ).fetchone()
        assert row["failed_attempts"] == attempt
    assert row["locked_until"] is None


def test_disabled_account_rejected_with_generic_message(
    db, admin_actor, make_actor, clock
):
    actor = make_actor("operator", username="disabled_user", password=PASSWORD)
    auth.disable_user(db, admin_actor, actor.id, clock=clock)
    with pytest.raises(auth.AuthenticationError) as exc:
        auth.authenticate(db, "disabled_user", PASSWORD, clock=clock)
    assert str(exc.value) == auth.LOGIN_FAILED_MESSAGE
    row = db.execute(
        "SELECT active, failed_attempts FROM users WHERE id=?", (actor.id,)
    ).fetchone()
    assert row["active"] == 0
    assert row["failed_attempts"] == 1
    last = db.execute(
        "SELECT detail_json FROM audit_log WHERE action='auth.login' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert json.loads(last["detail_json"])["reason"] == "disabled"


def test_admin_unlock_and_reset_password(db, admin_actor, make_actor, clock):
    actor = make_actor("operator", username="managed", password="OldPass!123")
    for _ in range(5):
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate(db, "managed", "WrongPass!1", clock=clock)
    locked = db.execute(
        "SELECT failed_attempts, locked_until, session_version FROM users WHERE id=?",
        (actor.id,),
    ).fetchone()
    assert locked["failed_attempts"] == 5
    assert locked["locked_until"] is not None
    before_hash = db.execute(
        "SELECT password_hash FROM users WHERE id=?", (actor.id,)
    ).fetchone()[0]

    unlocked = auth.unlock_user(db, admin_actor, actor.id, clock=clock)
    assert unlocked["failed_attempts"] == 0
    assert unlocked["locked_until"] is None
    assert unlocked["session_version"] == locked["session_version"]
    assert auth.resolve_session(db, actor.id, unlocked["session_version"]) is not None

    for _ in range(5):
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate(db, "managed", "WrongPass!1", clock=clock)
    reset = auth.reset_password(
        db, admin_actor, actor.id, "NewPass!456", clock=clock
    )
    assert reset["failed_attempts"] == 0
    assert reset["locked_until"] is None
    assert reset["session_version"] == locked["session_version"] + 1
    after_hash = db.execute(
        "SELECT password_hash FROM users WHERE id=?", (actor.id,)
    ).fetchone()[0]
    assert after_hash != before_hash
    assert not auth.verify_password("OldPass!123", after_hash)
    assert auth.verify_password("NewPass!456", after_hash)

    with pytest.raises(auth.AuthenticationError):
        auth.authenticate(db, "managed", "OldPass!123", clock=clock)
    user = auth.authenticate(db, "managed", "NewPass!456", clock=clock)
    assert user["id"] == actor.id

    actions = {
        r[0]
        for r in db.execute(
            "SELECT action FROM audit_log WHERE actor_id=? AND resource_id=?",
            (admin_actor.id, actor.id),
        )
    }
    assert {"user.unlock", "user.password_reset"} <= actions
    details = "\n".join(r[0] for r in db.execute("SELECT detail_json FROM audit_log"))
    for secret in ("OldPass!123", "NewPass!456", "password_hash", "$2b$"):
        assert secret not in details
    assert verify_chain(db)["ok"] is True


def test_disable_enable_and_reset_session_version(db, admin_actor, make_actor, clock):
    actor = make_actor("operator", username="sess_user", password=PASSWORD)
    assert auth.resolve_session(db, actor.id, 1) == Actor(
        actor.id, actor.username, "operator", 1
    )
    disabled = auth.disable_user(db, admin_actor, actor.id, clock=clock)
    assert disabled["active"] == 0
    assert disabled["session_version"] == 2
    assert auth.resolve_session(db, actor.id, 1) is None
    assert auth.resolve_session(db, actor.id, 2) is None

    enabled = auth.enable_user(db, admin_actor, actor.id, clock=clock)
    assert enabled["active"] == 1
    assert enabled["session_version"] == 2
    assert auth.resolve_session(db, actor.id, 1) is None
    assert auth.resolve_session(db, actor.id, 2) == Actor(
        actor.id, actor.username, "operator", 2
    )

    reset = auth.reset_password(
        db, admin_actor, actor.id, "NewPass!456", clock=clock
    )
    assert reset["session_version"] == 3
    assert auth.resolve_session(db, actor.id, 2) is None
    assert auth.resolve_session(db, actor.id, 3) == Actor(
        actor.id, actor.username, "operator", 3
    )
    assert auth.resolve_session(db, "missing-id", 1) is None
    assert auth.resolve_session(db, actor.id, None) is None


def test_role_change_immediate_without_session_version_bump(
    db, admin_actor, make_actor, clock
):
    actor = make_actor("operator", username="role_user", password=PASSWORD)
    assert auth.resolve_session(db, actor.id, 1).role == "operator"
    changed = auth.change_user_role(
        db, admin_actor, actor.id, "reviewer", clock=clock
    )
    assert changed["role"] == "reviewer"
    assert changed["session_version"] == 1
    current = auth.resolve_session(db, actor.id, 1)
    assert current is not None
    assert current.role == "reviewer"
    assert current.session_version == 1
    assert can_execute(current) is False
    event = db.execute(
        """SELECT actor_id, resource_id, detail_json FROM audit_log
           WHERE action='user.role_change' ORDER BY id DESC LIMIT 1"""
    ).fetchone()
    assert event["actor_id"] == admin_actor.id
    assert event["resource_id"] == actor.id
    detail = json.loads(event["detail_json"])
    assert detail["old_role"] == "operator"
    assert detail["new_role"] == "reviewer"


def test_last_admin_and_self_protection(db, admin_actor, make_actor, clock):
    with pytest.raises(ValueError):
        auth.disable_user(db, admin_actor, admin_actor.id, clock=clock)
    with pytest.raises(ValueError):
        auth.change_user_role(db, admin_actor, admin_actor.id, "operator", clock=clock)
    row = db.execute(
        "SELECT role, active FROM users WHERE id=?", (admin_actor.id,)
    ).fetchone()
    assert row["role"] == "admin"
    assert row["active"] == 1

    second = make_actor("admin", username="second_admin")
    updated = auth.disable_user(db, second, admin_actor.id, clock=clock)
    assert updated["active"] == 0
    # 被停用的旧管理员会话不再能执行管理操作（Minor-1 会话重查）。
    with pytest.raises(PermissionDenied):
        auth.change_user_role(db, admin_actor, second.id, "operator", clock=clock)
    with pytest.raises(PermissionDenied):
        auth.disable_user(db, admin_actor, second.id, clock=clock)
    # 最后一名启用管理员仍受自我保护约束（ValueError 而非权限拒绝）。
    with pytest.raises(ValueError):
        auth.change_user_role(db, second, second.id, "operator", clock=clock)
    with pytest.raises(ValueError):
        auth.disable_user(db, second, second.id, clock=clock)
    still = db.execute(
        "SELECT role, active FROM users WHERE id=?", (second.id,)
    ).fetchone()
    assert still["role"] == "admin"
    assert still["active"] == 1


def test_self_password_reset_allowed_but_invalidates_session(
    db, admin_actor, admin_user, clock
):
    reset = auth.reset_password(
        db, admin_actor, admin_actor.id, "NewAdmin!234", clock=clock
    )
    assert reset["session_version"] == admin_user["session_version"] + 1
    assert auth.resolve_session(db, admin_actor.id, admin_user["session_version"]) is None
    assert auth.resolve_session(db, admin_actor.id, reset["session_version"]) is not None


def test_concurrent_failed_logins_serialize_count(
    v2_path, db, make_actor, clock
):
    actor = make_actor("operator", username="race_user", password=PASSWORD)
    threads = 5
    barrier = threading.Barrier(threads)

    def attempt(_):
        barrier.wait(timeout=5)
        try:
            auth.authenticate(v2_path, "race_user", WRONG, clock=clock)
            return "success"
        except auth.AuthenticationError as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=threads) as pool:
        results = list(pool.map(attempt, range(threads)))
    assert results == [auth.LOGIN_FAILED_MESSAGE] * threads
    row = db.execute(
        "SELECT failed_attempts, locked_until FROM users WHERE id=?",
        (actor.id,),
    ).fetchone()
    assert row["failed_attempts"] == 5
    assert row["locked_until"] is not None
    assert (
        db.execute(
            "SELECT count(*) FROM audit_log WHERE action='auth.lock' AND actor_id=?",
            (actor.id,),
        ).fetchone()[0]
        == 1
    )
    assert (
        db.execute(
            """SELECT count(*) FROM audit_log
               WHERE action='auth.login' AND outcome='deny' AND actor_id=?""",
            (actor.id,),
        ).fetchone()[0]
        == 5
    )
    assert verify_chain(db)["ok"] is True


def test_non_admin_user_management_denied_and_audited(db, make_actor, clock):
    operator = make_actor("operator", username="not_admin")
    with pytest.raises(PermissionDenied):
        auth.create_user(db, operator, "sneaky", PASSWORD, "admin", clock=clock)
    assert (
        db.execute("SELECT count(*) FROM users WHERE username='sneaky'").fetchone()[0]
        == 0
    )
    event = db.execute(
        """SELECT actor_id, action, outcome, detail_json FROM audit_log
           WHERE action='access.deny' ORDER BY id DESC LIMIT 1"""
    ).fetchone()
    assert event["actor_id"] == operator.id
    assert event["outcome"] == "deny"
    detail = json.loads(event["detail_json"])
    assert detail["attempted_action"] == "user.create"
    assert detail["reason"] == "forbidden"
    for fn in (
        lambda: auth.disable_user(db, operator, operator.id, clock=clock),
        lambda: auth.change_user_role(db, operator, operator.id, "admin", clock=clock),
        lambda: auth.reset_password(db, operator, operator.id, "OtherPass!1", clock=clock),
        lambda: auth.unlock_user(db, operator, operator.id, clock=clock),
        lambda: auth.list_users(db, operator),
    ):
        with pytest.raises(PermissionDenied):
            fn()
    assert verify_chain(db)["ok"] is True


def test_management_missing_user_raises_not_found(db, admin_actor, clock):
    with pytest.raises(NotFound):
        auth.disable_user(db, admin_actor, "missing", clock=clock)
    with pytest.raises(NotFound):
        auth.change_user_role(db, admin_actor, "missing", "operator", clock=clock)
    with pytest.raises(NotFound):
        auth.unlock_user(db, admin_actor, "missing", clock=clock)
    with pytest.raises(NotFound):
        auth.reset_password(db, admin_actor, "missing", PASSWORD, clock=clock)


def test_record_logout_writes_audit(db, make_actor, clock):
    actor = make_actor("operator", username="leaver")
    rec = auth.record_logout(db, actor, clock=clock)
    row = db.execute(
        "SELECT action, outcome, actor_id, actor_name FROM audit_log WHERE id=?",
        (rec["id"],),
    ).fetchone()
    assert row["action"] == "auth.logout"
    assert row["outcome"] == "allow"
    assert row["actor_id"] == actor.id
    assert verify_chain(db)["ok"] is True


def _last_deny(db):
    row = db.execute(
        """SELECT actor_id, detail_json FROM audit_log
           WHERE action='access.deny' ORDER BY id DESC LIMIT 1"""
    ).fetchone()
    return row["actor_id"], json.loads(row["detail_json"])


def test_management_rechecks_db_state_for_reset_demoted_and_disabled_admin(
    db, admin_actor, make_actor, clock
):
    # 重置密码：旧 session_version 的管理员 Actor 立即失效。
    reset_admin = make_actor("admin", username="reset_admin", password=PASSWORD)
    reset = auth.reset_password(
        db, admin_actor, reset_admin.id, "NewPass!456", clock=clock
    )
    assert reset["session_version"] == reset_admin.session_version + 1
    with pytest.raises(PermissionDenied):
        auth.create_user(
            db, reset_admin, "sneaky_reset", PASSWORD, "operator", clock=clock
        )
    actor_id, detail = _last_deny(db)
    assert actor_id == reset_admin.id
    assert detail["attempted_action"] == "user.create"
    assert detail["reason"] == "session_invalid"
    assert (
        db.execute(
            "SELECT count(*) FROM users WHERE username='sneaky_reset'"
        ).fetchone()[0]
        == 0
    )
    fresh_reset = auth.resolve_session(db, reset_admin.id, 2)
    assert fresh_reset == Actor(
        reset_admin.id, reset_admin.username, "admin", 2
    )
    assert any(
        u["id"] == reset_admin.id for u in auth.list_users(db, fresh_reset)
    )

    # 角色降级：旧 admin Actor 角色不匹配 → session_invalid；
    # 新 resolve_session 立即以 reviewer 身份被拒绝（forbidden）。
    demoted = make_actor("admin", username="demoted_admin")
    auth.change_user_role(db, admin_actor, demoted.id, "reviewer", clock=clock)
    with pytest.raises(PermissionDenied):
        auth.list_users(db, demoted)
    actor_id, detail = _last_deny(db)
    assert actor_id == demoted.id
    assert detail["attempted_action"] == "user.list"
    assert detail["reason"] == "session_invalid"
    current = auth.resolve_session(db, demoted.id, 1)
    assert current == Actor(demoted.id, demoted.username, "reviewer", 1)
    with pytest.raises(PermissionDenied):
        auth.list_users(db, current)
    actor_id, detail = _last_deny(db)
    assert actor_id == demoted.id
    assert detail["reason"] == "forbidden"

    # 停用：旧 admin Actor 被拒绝；重新启用后旧版本仍无效，新版本有效。
    disabled = make_actor("admin", username="disabled_admin")
    auth.disable_user(db, admin_actor, disabled.id, clock=clock)
    with pytest.raises(PermissionDenied):
        auth.unlock_user(db, disabled, admin_actor.id, clock=clock)
    actor_id, detail = _last_deny(db)
    assert actor_id == disabled.id
    assert detail["attempted_action"] == "user.unlock"
    assert detail["reason"] == "session_invalid"
    auth.enable_user(db, admin_actor, disabled.id, clock=clock)
    with pytest.raises(PermissionDenied):
        auth.list_users(db, disabled)
    actor_id, detail = _last_deny(db)
    assert actor_id == disabled.id
    assert detail["reason"] == "session_invalid"
    resolved = auth.resolve_session(db, disabled.id, 2)
    assert resolved == Actor(disabled.id, disabled.username, "admin", 2)
    assert any(u["id"] == disabled.id for u in auth.list_users(db, resolved))
    assert verify_chain(db)["ok"] is True
