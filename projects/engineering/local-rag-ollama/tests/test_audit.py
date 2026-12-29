import hashlib
import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from lab import audit
from lab.audit import (
    GENESIS_HASH,
    AuditEvent,
    append,
    canonical,
    export_payload,
    query_entries,
    record_independent,
    verify_chain,
)
from lab.permissions import Actor, PermissionDenied


def sys_event(action="system.migrate", detail=None, created_at=None):
    return AuditEvent(
        action=action,
        resource_type="database",
        resource_id="db",
        outcome="allow",
        actor_id=None,
        actor_name="system",
        detail=detail if detail is not None else {"from": 1, "to": 2},
        created_at=created_at,
    )


def insert_user(db, uid, username, role="operator"):
    db.execute(
        "INSERT INTO users(id,username,password_hash,role) VALUES(?,?,?,?)",
        (uid, username, "fixture-hash", role),
    )


def test_canonical_json_normalizes():
    data = {"b": 1, "a": {"y": "中文", "x": 2}}
    assert canonical(data) == '{"a":{"x":2,"y":"中文"},"b":1}'


def test_v2_schema_version_and_core_guards(db, admin_user):
    assert db.execute("PRAGMA user_version").fetchone()[0] == 2
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert db.execute("PRAGMA recursive_triggers").fetchone()[0] == 1

    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """INSERT INTO runs(id,request_key,scenario,mode,input_json,config_json)
               VALUES('r1','k1','qa','rules','{}','{}')"""
        )
    db.execute(
        """INSERT INTO runs(id,request_key,scenario,mode,input_json,config_json,owner_id)
           VALUES('r1','k1','qa','rules','{}','{}',?)""",
        (admin_user["id"],),
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE runs SET owner_id=NULL WHERE id='r1'")
    db.execute(
        """UPDATE runs SET status='review',output_json='{}',
           finished_at=CURRENT_TIMESTAMP WHERE id='r1'"""
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """INSERT INTO revisions(run_id,version,decision,draft,note,actor_id)
               VALUES('r1',1,'accept','d','',NULL)"""
        )
    db.execute(
        """INSERT INTO revisions(run_id,version,decision,draft,note,actor_id)
           VALUES('r1',1,'accept','d','',?)""",
        (admin_user["id"],),
    )

    insert_user(db, "u2", "other_user")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """INSERT INTO tasks(owner_id,source_type,source_id,action_id,title,due_on,run_id)
               VALUES(NULL,'t','T1','1','跟进',NULL,'r1')"""
        )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """INSERT INTO tasks(owner_id,source_type,source_id,action_id,title,due_on,run_id)
               VALUES('u2','t','T1','1','跟进',NULL,'r1')"""
        )
    db.execute(
        """INSERT INTO tasks(owner_id,source_type,source_id,action_id,title,due_on,run_id)
           VALUES(?,'t','T1','1','跟进',NULL,'r1')""",
        (admin_user["id"],),
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """INSERT INTO tasks(owner_id,source_type,source_id,action_id,title,due_on,run_id)
               VALUES(?,'t','T1','1','跟进',NULL,'r1')""",
            (admin_user["id"],),
        )


def test_genesis_hash_and_canonical_payload_recompute(db):
    created = "2026-01-01T00:00:00Z"
    record_independent(
        db,
        AuditEvent(
            action="system.migrate",
            resource_type="database",
            resource_id="db",
            outcome="allow",
            actor_id=None,
            actor_name="system",
            detail={"to": 2, "from": 1},
            created_at=created,
        ),
    )
    row = db.execute("SELECT * FROM audit_log ORDER BY id LIMIT 1").fetchone()
    assert row["id"] == 1
    assert row["prev_hash"] == "0" * 64 == GENESIS_HASH
    assert row["detail_json"] == canonical({"from": 1, "to": 2})
    assert row["created_at"] == created
    payload = {
        "created_at": row["created_at"],
        "actor_id": row["actor_id"],
        "actor_name": row["actor_name"],
        "action": row["action"],
        "resource_type": row["resource_type"],
        "resource_id": row["resource_id"],
        "outcome": row["outcome"],
        "detail": json.loads(row["detail_json"]),
    }
    expected = hashlib.sha256(
        (GENESIS_HASH + canonical(payload)).encode("utf-8")
    ).hexdigest()
    assert row["entry_hash"] == expected

    db.execute("BEGIN IMMEDIATE")
    second = append(db, sys_event("system.recover", {"interrupted": 2}, created))
    db.execute("COMMIT")
    assert second["prev_hash"] == row["entry_hash"]
    assert second["id"] == 2

    with pytest.raises(sqlite3.OperationalError):
        append(db, sys_event("system.recover", {"interrupted": 0}, created))


def test_verify_chain_ok_and_does_not_modify(db):
    for i in range(4):
        record_independent(
            db,
            sys_event(
                "test.event",
                {"i": i},
                f"2026-01-01T00:00:0{i}Z",
            ),
        )
    before = [tuple(r) for r in db.execute("SELECT * FROM audit_log ORDER BY id")]
    result = verify_chain(db)
    assert result == {"ok": True, "first_bad_id": None, "reason": "ok"}
    after = [tuple(r) for r in db.execute("SELECT * FROM audit_log ORDER BY id")]
    assert before == after


def test_verify_chain_detects_field_tamper(db):
    for i in range(4):
        record_independent(db, sys_event("test.event", {"i": i}))
    db.execute("DROP TRIGGER audit_no_update")
    db.execute("UPDATE audit_log SET actor_name='tampered' WHERE id=2")
    result = verify_chain(db)
    assert result["ok"] is False
    assert result["first_bad_id"] == 2
    assert "entry_hash" in result["reason"]


def test_verify_chain_detects_prev_hash_and_genesis_tamper(db):
    for i in range(3):
        record_independent(db, sys_event("test.event", {"i": i}))
    db.execute("DROP TRIGGER audit_no_update")
    db.execute("UPDATE audit_log SET prev_hash=? WHERE id=3", ("f" * 64,))
    result = verify_chain(db)
    assert result["ok"] is False
    assert result["first_bad_id"] == 3
    assert "prev_hash" in result["reason"]

    db.execute("UPDATE audit_log SET prev_hash=? WHERE id=1", ("1" * 64,))
    result = verify_chain(db)
    assert result["ok"] is False
    assert result["first_bad_id"] == 1
    assert "genesis" in result["reason"]


def test_audit_log_rejects_update_delete_and_replace(db):
    record_independent(db, sys_event())
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE audit_log SET actor_name='changed'")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM audit_log")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """INSERT OR REPLACE INTO audit_log
               (id,created_at,actor_id,actor_name,action,resource_type,
                resource_id,outcome,detail_json,prev_hash,entry_hash)
               SELECT id,created_at,actor_id,'replaced',action,resource_type,
                      resource_id,outcome,detail_json,prev_hash,entry_hash
               FROM audit_log WHERE id=1"""
        )
    assert db.execute("SELECT count(*) FROM audit_log").fetchone()[0] == 1
    assert verify_chain(db)["ok"] is True


def test_detail_canonical_and_sensitive_fields_removed(db):
    event = AuditEvent(
        action="test.event",
        resource_type="test",
        outcome="allow",
        actor_id=None,
        actor_name="system",
        detail={
            "z": 1,
            "a": {"y": "中文", "x": 2},
            "password": "secret-value",
            "password_hash": "$2b$04$abcdefghijklmnopqrstuv",
            "draft": "完整草稿内容",
            "note": "private note",
            "nested": {"token": "tok-123", "ok": True},
        },
        created_at="2026-01-01T00:00:00Z",
    )
    rec = record_independent(db, event)
    expected = {"z": 1, "a": {"x": 2, "y": "中文"}, "nested": {"ok": True}}
    assert rec["detail"] == expected
    row = db.execute(
        "SELECT detail_json FROM audit_log WHERE id=?", (rec["id"],)
    ).fetchone()
    assert row["detail_json"] == canonical(expected)
    for leaked in (
        "secret-value",
        "$2b$",
        "完整草稿内容",
        "private note",
        "tok-123",
    ):
        assert leaked not in row["detail_json"]
    assert verify_chain(db)["ok"] is True


def test_concurrent_appends_serialize_into_complete_chain(db, v2_path):
    threads = 6
    per_thread = 5
    total = threads * per_thread
    barrier = threading.Barrier(threads)

    def worker(tid):
        barrier.wait(timeout=5)
        for i in range(per_thread):
            record_independent(
                v2_path,
                AuditEvent(
                    action="test.event",
                    resource_type="test",
                    resource_id=f"{tid}-{i}",
                    outcome="allow",
                    actor_id=None,
                    actor_name="system",
                    detail={"thread": tid, "i": i},
                    created_at="2026-01-01T00:00:00Z",
                ),
            )

    with ThreadPoolExecutor(max_workers=threads) as pool:
        futures = [pool.submit(worker, t) for t in range(threads)]
        for future in futures:
            future.result()

    rows = db.execute(
        "SELECT id, prev_hash, entry_hash, detail_json FROM audit_log ORDER BY id"
    ).fetchall()
    assert len(rows) == total
    assert [r["id"] for r in rows] == list(range(1, total + 1))
    assert rows[0]["prev_hash"] == GENESIS_HASH
    for previous, current in zip(rows, rows[1:]):
        assert current["prev_hash"] == previous["entry_hash"]
    seen = set()
    for row in rows:
        detail = json.loads(row["detail_json"])
        seen.add((detail["thread"], detail["i"]))
    assert seen == {(t, i) for t in range(threads) for i in range(per_thread)}
    assert verify_chain(db)["ok"] is True


def test_query_and_export_helpers_respect_visibility(db):
    insert_user(db, "op-1", "op", "operator")
    insert_user(db, "rev-1", "rev", "reviewer")
    insert_user(db, "adm-1", "adm", "admin")
    record_independent(db, sys_event("system.migrate"))
    for action, actor_id, name in (
        ("auth.login", "op-1", "op"),
        ("run.start", "op-1", "op"),
        ("run.start", "rev-1", "rev"),
    ):
        record_independent(
            db,
            AuditEvent(
                action=action,
                resource_type="run" if action == "run.start" else "user",
                resource_id="r1",
                outcome="allow",
                actor_id=actor_id,
                actor_name=name,
                detail={"ok": True},
                created_at="2026-01-01T00:00:00Z",
            ),
        )
    op = Actor("op-1", "op", "operator")
    rev = Actor("rev-1", "rev", "reviewer")
    adm = Actor("adm-1", "adm", "admin")
    unknown = Actor("x", "x", "guest")

    op_entries = query_entries(db, op)
    assert [e["action"] for e in op_entries] == ["auth.login", "run.start"]
    assert all(e["actor_id"] == "op-1" for e in op_entries)
    assert op_entries[0]["detail"] == {"ok": True}
    assert [e["action"] for e in query_entries(db, rev)] == ["run.start"]
    assert all(e["actor_id"] == "rev-1" for e in query_entries(db, rev))
    all_entries = query_entries(db, adm)
    assert len(all_entries) == 4
    assert [e["id"] for e in all_entries] == sorted(e["id"] for e in all_entries)
    assert query_entries(db, unknown) == []
    filtered = query_entries(db, adm, {"action": "run.start"})
    assert len(filtered) == 2
    assert query_entries(db, op, {"action": "run.start"})[0]["actor_id"] == "op-1"

    payload = export_payload(db, adm, {"action": "run.start"})
    assert payload["count"] == 2
    assert [e["action"] for e in payload["entries"]] == ["run.start", "run.start"]
    with pytest.raises(PermissionDenied):
        export_payload(db, op)
    with pytest.raises(PermissionDenied):
        export_payload(db, rev)
    with pytest.raises(PermissionDenied):
        export_payload(db, unknown)


def test_verify_chain_detects_middle_delete(db):
    for i in range(4):
        record_independent(db, sys_event("test.event", {"i": i}))
    assert [
        r[0] for r in db.execute("SELECT id FROM audit_log ORDER BY id")
    ] == [1, 2, 3, 4]
    db.execute("DROP TRIGGER audit_no_delete")
    db.execute("DELETE FROM audit_log WHERE id=2")
    result = verify_chain(db)
    assert result["ok"] is False
    # 删除中间行后，其后的第一行 prev_hash 与前一有效行的 entry_hash 断链。
    assert result["first_bad_id"] == 3
    assert "prev_hash" in result["reason"]


def test_verify_chain_detects_forged_middle_insert(db):
    for i in range(4):
        record_independent(db, sys_event("test.event", {"i": i}))
    db.execute("DROP TRIGGER audit_no_delete")
    db.execute("DELETE FROM audit_log WHERE id=3")
    prev_hash = db.execute(
        "SELECT entry_hash FROM audit_log WHERE id=2"
    ).fetchone()[0]
    db.execute(
        """INSERT INTO audit_log
           (id,created_at,actor_id,actor_name,action,resource_type,
            resource_id,outcome,detail_json,prev_hash,entry_hash)
           VALUES(3,?,?,?,?,?,?,?,?,?,?)""",
        (
            "2026-01-01T00:00:09Z",
            None,
            "system",
            "test.event",
            "database",
            "db",
            "allow",
            canonical({"forged": True}),
            prev_hash,
            "f" * 64,
        ),
    )
    rows = db.execute("SELECT id FROM audit_log ORDER BY id").fetchall()
    assert [r[0] for r in rows] == [1, 2, 3, 4]
    result = verify_chain(db)
    assert result["ok"] is False
    assert result["first_bad_id"] == 3
    assert "entry_hash" in result["reason"]


def test_event_action_constants_cover_design():
    expected = {
        "SYSTEM_MIGRATE",
        "SYSTEM_RECOVER",
        "USER_BOOTSTRAP",
        "USER_CREATE",
        "USER_DISABLE",
        "USER_ENABLE",
        "USER_ROLE_CHANGE",
        "USER_PASSWORD_RESET",
        "USER_UNLOCK",
        "AUTH_LOGIN",
        "AUTH_LOCK",
        "AUTH_LOGOUT",
        "RUN_START",
        "RUN_FINISH",
        "REVIEW_REVISE",
        "EXPORT_RUN",
        "EXPORT_AUDIT",
        "INDEX_REBUILD",
        "INDEX_ROLLBACK",
        "ACCESS_DENY",
    }
    for name in expected:
        assert isinstance(getattr(audit, name), str)
