"""V3 记忆表、懒迁移、人工确认/撤销/过期与审计契约。"""

import json
import sqlite3

import pytest

from lab import audit
from lab.catalog import SAMPLES
from lab.permissions import NotFound, PermissionDenied


def _connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA recursive_triggers=ON")
    return db


def _quality_run(store, actor, request="quality-req", payload=None):
    data = dict(SAMPLES["quality"] if payload is None else payload)
    return store.run(actor, "quality", data, request)


def test_confirm_memory_lazy_migrates_with_backup_source_and_audit(
    tmp_path, make_actor, clock
):
    from lab.store import Store

    store = Store(tmp_path / "lab.db")
    actor = make_actor("operator")
    key = _quality_run(store, actor)
    with store.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2

    memory_id = store.confirm_memory(
        actor, key, "unique_devices", 2, clock=clock
    )

    with store.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
        row = db.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
        assert row["owner_id"] == actor.id
        assert row["run_id"] == key
        assert row["fact_key"] == "unique_devices"
        assert json.loads(row["fact_value_json"]) == 2
        snapshot = json.loads(row["source_snapshot_json"])
        assert snapshot["schema"] == "v3-memory-source-1"
        assert snapshot["fact_key"] == "unique_devices"
        assert snapshot["basis"][0]["source"] == "B17"
        assert len(row["source_hash"]) == 64
        actions = [
            (r["action"], json.loads(r["detail_json"]))
            for r in db.execute("SELECT action,detail_json FROM audit_log ORDER BY id")
        ]
        assert [a for a, _ in actions].count("system.migrate") == 1
        migrate = next(d for a, d in actions if a == "system.migrate")
        assert migrate == {"from": 2, "to": 3, "backup": True}
        confirm = next(d for a, d in actions if a == "memory.confirm")
        assert confirm["memory_id"] == memory_id
        assert confirm["fact_key"] == "unique_devices"
        assert len(confirm["source_digest"]) == 64
        assert "source_hash" not in confirm
        assert audit.verify_chain(tmp_path / "lab.db")["ok"] is True
    assert (tmp_path / "lab.db.pre-v3.bak").exists()

    active = store.memories(actor, clock=clock)
    assert len(active) == 1
    assert active[0]["id"] == memory_id
    assert active[0]["effective_status"] == "active"
    assert active[0]["source_snapshot"]["basis"][0]["source"] == "B17"
    assert active[0]["source_digest"] == row["source_hash"]


def test_confirm_idempotent_then_revoke_and_reconfirm_new_id(
    tmp_path, make_actor, clock
):
    from lab.store import Store

    path = tmp_path / "lab.db"
    store = Store(path)
    actor = make_actor("operator")
    key = _quality_run(store, actor)
    first = store.confirm_memory(actor, key, "offline_events", 3, clock=clock)
    again = store.confirm_memory(actor, key, "offline_events", 3, clock=clock)
    assert again == first
    with store.connection() as db:
        assert db.execute(
            "SELECT count(*) FROM audit_log WHERE action='memory.confirm'"
        ).fetchone()[0] == 1

    assert store.revoke_memory(actor, first, clock=clock) is None
    assert store.revoke_memory(actor, first, clock=clock) is None
    assert store.memories(actor, clock=clock) == []
    history = store.memories(actor, include_inactive=True, clock=clock)
    assert history[0]["effective_status"] == "revoked"
    assert history[0]["valid"] is False

    second = store.confirm_memory(actor, key, "offline_events", 3, clock=clock)
    assert second != first
    active = store.memories(actor, clock=clock)
    assert [m["id"] for m in active] == [second]
    with store.connection() as db:
        actions = [
            r[0]
            for r in db.execute("SELECT action FROM audit_log ORDER BY id")
        ]
        assert actions.count("memory.confirm") == 2
        assert actions.count("memory.revoke") == 1
    assert audit.verify_chain(path)["ok"] is True


def test_expiry_and_source_hash_invalid_allow_reconfirm(
    tmp_path, make_actor, clock
):
    from lab.store import Store

    store = Store(tmp_path / "lab.db")
    actor = make_actor("operator")
    key = _quality_run(store, actor)
    first = store.confirm_memory(
        actor,
        key,
        "unique_devices",
        2,
        expires_at="2026-01-03T00:00:00Z",
        clock=clock,
    )
    clock.advance(days=2)
    assert store.memories(actor, clock=clock) == []
    expired = store.memories(actor, include_inactive=True, clock=clock)[0]
    assert expired["id"] == first and expired["effective_status"] == "expired"

    second = store.confirm_memory(actor, key, "unique_devices", 2, clock=clock)
    assert second != first
    with store.connection() as db:
        old = db.execute("SELECT status FROM memories WHERE id=?", (first,)).fetchone()
        assert old["status"] == "expired"

    # 手工插入一个 active 但来源快照与 run 权威来源不一致的行，确认应使其失效后新建。
    with store.connection() as db:
        db.execute(
            """INSERT INTO memories
               (id,owner_id,run_id,fact_key,fact_value_json,source_snapshot_json,
                source_hash,confirmed_by,confirmed_at,status)
               VALUES(?,?,?,?,?,?,?,?,?,'active')""",
            (
                "bad-source",
                actor.id,
                key,
                "batch",
                json.dumps("B17"),
                json.dumps({"schema": "v3-memory-source-1", "fact_key": "batch"}),
                "0" * 64,
                actor.id,
                "2026-01-02T03:04:05Z",
            ),
        )
    third = store.confirm_memory(actor, key, "batch", "B17", clock=clock)
    assert third != "bad-source"
    with store.connection() as db:
        assert db.execute(
            "SELECT status FROM memories WHERE id='bad-source'"
        ).fetchone()[0] == "expired"
    assert audit.verify_chain(tmp_path / "lab.db")["ok"] is True


def test_source_binding_root_cause_warning_and_wrong_client_value(
    tmp_path, make_actor, clock
):
    from lab.store import Store

    store = Store(tmp_path / "lab.db")
    actor = make_actor("operator")
    key = _quality_run(store, actor, payload=SAMPLES["quality"] | {"日志": ""})
    memory_id = store.confirm_memory(
        actor, key, "root_cause_status", "待确认", clock=clock
    )
    active = store.memories(actor, clock=clock)
    assert active[0]["id"] == memory_id
    snapshot = active[0]["source_snapshot"]
    assert snapshot["basis"] == []
    assert snapshot["warnings"] == ["缺少日志"]

    with pytest.raises(ValueError):
        store.confirm_memory(actor, key, "unique_devices", "2", clock=clock)
    with pytest.raises(ValueError):
        store.confirm_memory(actor, key, "old_info", 1, clock=clock)
    with pytest.raises(ValueError):
        store.confirm_memory(
            actor,
            key,
            "unique_devices",
            2,
            expires_at="2025-01-01T00:00:00Z",
            clock=clock,
        )
    with store.connection() as db:
        assert db.execute(
            "SELECT count(*) FROM audit_log WHERE action='memory.deny'"
        ).fetchone()[0] == 0


def test_owner_isolation_reviewer_and_admin(tmp_path, make_actor, clock):
    from lab.store import Store

    store = Store(tmp_path / "lab.db")
    owner = make_actor("operator")
    other = make_actor("operator")
    reviewer = make_actor("reviewer")
    admin = make_actor("admin")
    key = _quality_run(store, owner)
    memory_id = store.confirm_memory(owner, key, "unique_devices", 2, clock=clock)

    with pytest.raises(NotFound):
        store.revoke_memory(other, memory_id, clock=clock)
    with pytest.raises(PermissionDenied):
        store.memories(reviewer, clock=clock)
    with pytest.raises(PermissionDenied):
        store.confirm_memory(reviewer, key, "batch", "B17", clock=clock)
    assert store.memories(other, clock=clock) == []
    assert len(store.memories(admin, clock=clock)) == 1
    assert store.revoke_memory(admin, memory_id, clock=clock) is None
    with store.connection() as db:
        row = db.execute("SELECT owner_id,status FROM memories WHERE id=?", (memory_id,)).fetchone()
        assert row["owner_id"] == owner.id and row["status"] == "revoked"
        denies = [
            json.loads(r[0])
            for r in db.execute(
                "SELECT detail_json FROM audit_log WHERE action='memory.deny'"
            )
        ]
        reasons = {d["reason"] for d in denies}
        assert {"not_found", "forbidden"} <= reasons


def test_memory_triggers_and_audit_tamper(tmp_path, make_actor, clock):
    from lab.store import Store

    path = tmp_path / "lab.db"
    store = Store(path)
    actor = make_actor("operator")
    key = _quality_run(store, actor)
    memory_id = store.confirm_memory(actor, key, "unique_devices", 2, clock=clock)
    with store.connection() as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE memories SET fact_value_json='9' WHERE id=?", (memory_id,))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM memories WHERE id=?", (memory_id,))
        db.execute("DROP TRIGGER audit_no_update")
        db.execute("UPDATE audit_log SET action='tampered' WHERE id=1")
    assert audit.verify_chain(path)["ok"] is False


def test_migration_failure_rolls_back_and_retry_succeeds(
    tmp_path, make_actor, clock, monkeypatch
):
    from lab.store import Store
    import lab.audit as audit_module

    path = tmp_path / "lab.db"
    store = Store(path)
    actor = make_actor("operator")
    key = _quality_run(store, actor)
    real_append = audit_module.append
    state = {"failed": False}

    def fail_migrate(db, event, clock=None):
        if event.action == "system.migrate" and not state["failed"]:
            state["failed"] = True
            raise RuntimeError("injected migrate failure")
        return real_append(db, event, clock=clock)

    monkeypatch.setattr(audit_module, "append", fail_migrate)
    with pytest.raises(RuntimeError, match="injected"):
        store.confirm_memory(actor, key, "unique_devices", 2, clock=clock)
    with store.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        tables = {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "memories" not in tables
        assert db.execute(
            "SELECT count(*) FROM audit_log WHERE action='memory.confirm'"
        ).fetchone()[0] == 0

    monkeypatch.setattr(audit_module, "append", real_append)
    memory_id = store.confirm_memory(actor, key, "unique_devices", 2, clock=clock)
    assert memory_id
    with store.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
    assert audit.verify_chain(path)["ok"] is True


def test_v3_missing_required_object_rejected_without_write(tmp_path):
    from lab.store import Store

    path = tmp_path / "lab.db"
    store = Store(path)
    # 手动升到 3 但缺触发器，应拒绝且不恢复 running / 不写审计。
    with store.connection() as db:
        db.executescript(
            """
            CREATE TABLE memories (
              id TEXT PRIMARY KEY NOT NULL,
              owner_id TEXT NOT NULL,
              run_id TEXT NOT NULL,
              fact_key TEXT NOT NULL,
              fact_value_json TEXT NOT NULL,
              source_snapshot_json TEXT NOT NULL,
              source_hash TEXT NOT NULL,
              confirmed_by TEXT NOT NULL,
              confirmed_at TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'active',
              expires_at TEXT,
              revoked_at TEXT,
              revoked_by TEXT
            );
            PRAGMA user_version=3;
            """
        )
    with pytest.raises(ValueError, match="无法识别任务数据库版本"):
        Store(path)
    with store.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
        assert db.execute("SELECT count(*) FROM audit_log").fetchone()[0] == 0
