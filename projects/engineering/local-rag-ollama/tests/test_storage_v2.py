import json
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
V1_SQL = ROOT / "docs" / "v1-storage.sql"
V2_SQL = ROOT / "docs" / "v2-storage.sql"


def _connect(path):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA recursive_triggers=ON")
    return db


def _build_v1(tmp_path, name="v1.db"):
    path = tmp_path / name
    db = sqlite3.connect(path)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(V1_SQL.read_text(encoding="utf-8"))
        db.execute(
            """INSERT INTO runs
               (id,request_key,parent_id,scenario,mode,input_json,config_json,started_at)
               VALUES('legacy-run','legacy-req',NULL,'qa','rules',
                      '{"需求":"旧样例"}','{"version":"1.0"}','2026-01-01 00:00:00')"""
        )
        db.execute(
            """UPDATE runs SET status='review',output_json='{"draft":"legacy"}',
               finished_at='2026-01-01 00:00:01' WHERE id='legacy-run'"""
        )
        db.execute(
            "INSERT INTO steps VALUES('legacy-run',1,'qa','{}','{}',5)"
        )
        db.execute(
            """INSERT INTO revisions(run_id,version,decision,draft,note)
               VALUES('legacy-run',1,'accept','legacy','ok')"""
        )
        db.execute(
            """INSERT INTO tasks(source_type,source_id,action_id,title,due_on,run_id)
               VALUES('ticket','T1','1','legacy task',NULL,'legacy-run')"""
        )
        db.commit()
    finally:
        db.close()
    return path


def test_new_store_creates_v2_contract(tmp_path):
    from lab.store import Store

    path = tmp_path / "new.db"
    store = Store(path)
    with store.connection() as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA recursive_triggers").fetchone()[0] == 1
    db = _connect(path)
    try:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        tables = {
            r[0]
            for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {
            "users",
            "runs",
            "steps",
            "revisions",
            "tasks",
            "audit_log",
        } <= tables
        names = {
            r[0]
            for r in db.execute("SELECT name FROM sqlite_master")
        }
        assert {
            "retry_guard",
            "run_owner_guard",
            "run_update_guard",
            "task_owner_guard",
            "revision_guard",
            "revision_no_update",
            "revision_no_delete",
            "audit_no_update",
            "audit_no_delete",
            "run_history",
            "run_owner_time",
            "task_identity",
            "task_owner_due",
            "audit_actor_time",
            "audit_action_time",
        } <= names
        assert db.execute("SELECT count(*) FROM audit_log").fetchone()[0] == 0
    finally:
        db.close()


def test_owner_guard_and_owner_immutable(tmp_path, db, admin_actor, make_actor):
    op = make_actor("operator")
    with pytest.raises(sqlite3.IntegrityError, match="run owner required"):
        db.execute(
            """INSERT INTO runs
               (id,request_key,scenario,mode,input_json,config_json,owner_id)
               VALUES('r-null','req-null','qa','rules','{}','{}',NULL)"""
        )
    db.execute(
        """INSERT INTO runs
           (id,request_key,scenario,mode,input_json,config_json,owner_id)
           VALUES('r1','req1','qa','rules','{}','{}',?)""",
        (admin_actor.id,),
    )
    with pytest.raises(sqlite3.IntegrityError, match="invalid run transition"):
        db.execute("UPDATE runs SET owner_id=? WHERE id='r1'", (op.id,))
    with pytest.raises(sqlite3.IntegrityError, match="invalid run transition"):
        db.execute("UPDATE runs SET owner_id=NULL WHERE id='r1'")


def test_audit_log_append_only_including_replace(db, admin_user):
    before = db.execute("SELECT count(*) FROM audit_log").fetchone()[0]
    assert before == 1
    with pytest.raises(sqlite3.IntegrityError, match="audit log is append-only"):
        db.execute("UPDATE audit_log SET actor_name='tampered' WHERE id=1")
    with pytest.raises(sqlite3.IntegrityError, match="audit log is append-only"):
        db.execute("DELETE FROM audit_log WHERE id=1")
    row = db.execute("SELECT * FROM audit_log WHERE id=1").fetchone()
    with pytest.raises(sqlite3.IntegrityError, match="audit log is append-only"):
        db.execute(
            """INSERT OR REPLACE INTO audit_log
               (id,created_at,actor_id,actor_name,action,resource_type,
                resource_id,outcome,detail_json,prev_hash,entry_hash)
               VALUES(1,?,?,?,?,?,?,?,?,?,?)""",
            (
                row["created_at"],
                row["actor_id"],
                row["actor_name"],
                row["action"],
                row["resource_type"],
                row["resource_id"],
                row["outcome"],
                row["detail_json"],
                row["prev_hash"],
                row["entry_hash"],
            ),
        )
    assert db.execute("SELECT count(*) FROM audit_log").fetchone()[0] == before


def test_revision_guard_requires_actor(db, admin_actor):
    db.execute(
        """INSERT INTO runs
           (id,request_key,scenario,mode,input_json,config_json,owner_id)
           VALUES('rv','req-rv','personal','rules','{}','{}',?)""",
        (admin_actor.id,),
    )
    db.execute(
        """UPDATE runs SET status='review',output_json='{}',
           finished_at=CURRENT_TIMESTAMP WHERE id='rv'"""
    )
    with pytest.raises(sqlite3.IntegrityError, match="invalid review"):
        db.execute(
            """INSERT INTO revisions
               (run_id,version,decision,draft,note,actor_id)
               VALUES('rv',1,'edit','draft','note',NULL)"""
        )
    db.execute(
        """INSERT INTO revisions
           (run_id,version,decision,draft,note,actor_id)
           VALUES('rv',1,'edit','draft','note',?)""",
        (admin_actor.id,),
    )
    with pytest.raises(sqlite3.IntegrityError, match="append revisions only"):
        db.execute("UPDATE revisions SET note='x' WHERE run_id='rv'")
    with pytest.raises(sqlite3.IntegrityError, match="append revisions only"):
        db.execute("DELETE FROM revisions WHERE run_id='rv'")


def test_task_owner_guard_and_owner_dimension_uniqueness(
    db, admin_actor, make_actor
):
    a = make_actor("operator")
    b = make_actor("operator")
    for rid, owner in (("ta", a.id), ("tb", b.id), ("tc", admin_actor.id)):
        db.execute(
            """INSERT INTO runs
               (id,request_key,scenario,mode,input_json,config_json,owner_id)
               VALUES(?,?,'personal','rules','{}','{}',?)""",
            (rid, "req-" + rid, owner),
        )
    insert = """INSERT INTO tasks
                (owner_id,source_type,source_id,action_id,title,due_on,run_id)
                VALUES(?,?,?,?,?,?,?)"""
    db.execute(insert, (a.id, "ticket", "T1", "1", "同编号任务", None, "ta"))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(insert, (a.id, "ticket", "T1", "1", "重复", None, "ta"))
    db.execute(insert, (b.id, "ticket", "T1", "1", "另一用户任务", None, "tb"))
    db.execute(
        insert,
        (admin_actor.id, "ticket", "T1", "1", "管理员任务", None, "tc"),
    )
    with pytest.raises(sqlite3.IntegrityError, match="task owner mismatch"):
        db.execute(insert, (b.id, "ticket", "T2", "1", "错挂", None, "ta"))
    with pytest.raises(sqlite3.IntegrityError, match="task owner mismatch"):
        db.execute(insert, (None, "ticket", "T3", "1", "无主", None, "ta"))
    assert db.execute("SELECT count(*) FROM tasks").fetchone()[0] == 3


def test_v1_migration_preserves_data_and_only_adds_migrate_audit(tmp_path):
    from lab.audit import verify_chain
    from lab.store import Store

    path = _build_v1(tmp_path)
    Store(path)
    db = _connect(path)
    try:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        tables = {
            r[0]
            for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert "tasks_v2" not in tables
        assert {"users", "runs", "steps", "revisions", "tasks", "audit_log"} <= tables
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
        assert {
            "run_owner_guard",
            "run_update_guard",
            "retry_guard",
            "task_owner_guard",
            "task_identity",
            "task_owner_due",
            "run_owner_time",
            "audit_no_update",
            "audit_no_delete",
        } <= names

        run = db.execute("SELECT * FROM runs WHERE id='legacy-run'").fetchone()
        assert run["owner_id"] is None
        assert run["status"] == "review"
        assert json.loads(run["input_json"]) == {"需求": "旧样例"}
        assert json.loads(run["output_json"]) == {"draft": "legacy"}
        step = db.execute("SELECT * FROM steps").fetchone()
        assert step["run_id"] == "legacy-run" and step["seq"] == 1
        revision = db.execute("SELECT * FROM revisions").fetchone()
        assert revision["actor_id"] is None
        assert revision["draft"] == "legacy" and revision["note"] == "ok"
        task = db.execute("SELECT * FROM tasks").fetchone()
        assert task["owner_id"] is None
        assert (task["source_type"], task["source_id"], task["action_id"]) == (
            "ticket",
            "T1",
            "1",
        )
        assert task["title"] == "legacy task"
        assert task["run_id"] == "legacy-run"

        rows = db.execute("SELECT * FROM audit_log ORDER BY id").fetchall()
        assert len(rows) == 1
        entry = rows[0]
        assert entry["action"] == "system.migrate"
        assert entry["outcome"] == "allow"
        assert entry["actor_id"] is None
        assert entry["actor_name"] == "system"
        assert entry["resource_type"] == "database"
        assert entry["resource_id"] is None
        assert json.loads(entry["detail_json"]) == {"from": 1, "to": 2}
        assert entry["prev_hash"] == "0" * 64
        assert verify_chain(path)["ok"] is True
    finally:
        db.close()


def test_v1_migration_failure_rolls_back_whole_transaction(tmp_path, monkeypatch):
    import lab.audit as audit_module
    from lab.store import Store

    path = _build_v1(tmp_path, "v1-fail.db")
    real_append = audit_module.append

    def boom(*args, **kwargs):
        raise RuntimeError("injected migration failure")

    monkeypatch.setattr(audit_module, "append", boom)
    with pytest.raises(RuntimeError, match="injected"):
        Store(path)
    db = _connect(path)
    try:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        tables = {
            r[0]
            for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert tables == {"runs", "steps", "revisions", "tasks"}
        assert db.execute("SELECT count(*) FROM runs").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM revisions").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM tasks").fetchone()[0] == 1
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
        assert "run_owner_guard" not in names
        assert "audit_log" not in names
        columns = [r[1] for r in db.execute("PRAGMA table_info(runs)")]
        assert "owner_id" not in columns
        columns = [r[1] for r in db.execute("PRAGMA table_info(revisions)")]
        assert "actor_id" not in columns
    finally:
        db.close()
    monkeypatch.setattr(audit_module, "append", real_append)
    Store(path)
    db = _connect(path)
    try:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        rows = db.execute("SELECT action FROM audit_log").fetchall()
        assert [r[0] for r in rows] == ["system.migrate"]
    finally:
        db.close()


def test_unknown_installed_version_rejected_without_any_write(tmp_path):
    from lab.store import Store

    path = tmp_path / "future.db"
    db = sqlite3.connect(path)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(V2_SQL.read_text(encoding="utf-8"))
        db.execute(
            """INSERT INTO users
               (id,username,password_hash,role,active,failed_attempts,
                locked_until,session_version)
               VALUES('u1','admin','hash','admin',1,0,NULL,1)"""
        )
        db.execute(
            """INSERT INTO runs
               (id,request_key,scenario,mode,input_json,config_json,owner_id)
               VALUES('run-1','req-1','qa','rules','{}','{}','u1')"""
        )
        db.execute("PRAGMA user_version=3")
        db.commit()
    finally:
        db.close()

    with pytest.raises(ValueError, match="无法识别任务数据库版本"):
        Store(path)

    db = _connect(path)
    try:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
        run = db.execute("SELECT status,error FROM runs WHERE id='run-1'").fetchone()
        assert run["status"] == "running" and run["error"] is None
        assert db.execute("SELECT count(*) FROM audit_log").fetchone()[0] == 0
    finally:
        db.close()


def test_zero_with_existing_objects_rejected_without_write(tmp_path):
    from lab.store import Store

    path = tmp_path / "dirty.db"
    db = sqlite3.connect(path)
    try:
        db.execute("CREATE TABLE junk (v INTEGER)")
        db.execute("INSERT INTO junk VALUES (7)")
        db.commit()
    finally:
        db.close()
    with pytest.raises(ValueError, match="无法识别任务数据库版本"):
        Store(path)
    db = _connect(path)
    try:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 0
        tables = {
            r[0]
            for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert tables == {"junk"}
        assert db.execute("SELECT v FROM junk").fetchone()[0] == 7
    finally:
        db.close()


def test_startup_recovery_marks_interrupted_and_audits_once(tmp_path):
    from lab.audit import verify_chain
    from lab.auth import bootstrap_admin
    from lab.store import Store

    path = tmp_path / "recover.db"
    store = Store(path)
    user = bootstrap_admin(path, "admin", "Passw0rd!2026")
    with store.connection() as conn:
        conn.execute(
            """INSERT INTO runs
               (id,request_key,scenario,mode,input_json,config_json,owner_id)
               VALUES('running-1','req-running','qa','rules','{}','{}',?)""",
            (user["id"],),
        )
    store = Store(path)
    with store.connection() as conn:
        run = conn.execute(
            "SELECT status,error,finished_at FROM runs WHERE id='running-1'"
        ).fetchone()
        assert run["status"] == "interrupted"
        assert run["error"] == "上次执行中断"
        assert run["finished_at"] is not None
        rows = conn.execute(
            "SELECT actor_id,actor_name,action,resource_type,detail_json "
            "FROM audit_log ORDER BY id"
        ).fetchall()
        recover = [r for r in rows if r["action"] == "system.recover"]
        assert len(recover) == 1
        assert recover[0]["actor_id"] is None
        assert recover[0]["actor_name"] == "system"
        assert recover[0]["resource_type"] == "database"
        assert json.loads(recover[0]["detail_json"]) == {"interrupted": 1}
        before = conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]
    Store(path)
    with store.connection() as conn:
        assert conn.execute("SELECT count(*) FROM audit_log").fetchone()[0] == before
    assert verify_chain(path)["ok"] is True


def test_v1_running_run_migrates_then_recovers(tmp_path):
    from lab.audit import verify_chain
    from lab.store import Store

    path = _build_v1(tmp_path, "v1-running.db")
    db = sqlite3.connect(path)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute(
            """INSERT INTO runs
               (id,request_key,scenario,mode,input_json,config_json)
               VALUES('v1-running','req-v1-running','qa','rules','{}','{}')"""
        )
        db.commit()
    finally:
        db.close()
    Store(path)
    db = _connect(path)
    try:
        actions = [r[0] for r in db.execute("SELECT action FROM audit_log ORDER BY id")]
        assert actions == ["system.migrate", "system.recover"]
        run = db.execute("SELECT status,error FROM runs WHERE id='v1-running'").fetchone()
        assert run["status"] == "interrupted"
        assert run["error"] == "上次执行中断"
    finally:
        db.close()
    assert verify_chain(path)["ok"] is True


def test_legacy_task_sentinel_is_independent_from_users(tmp_path):
    from lab.auth import bootstrap_admin
    from lab.store import Store

    path = _build_v1(tmp_path, "v1-legacy-task.db")
    store = Store(path)
    admin = bootstrap_admin(path, "admin", "Passw0rd!2026")
    with store.connection() as conn:
        conn.execute(
            """INSERT INTO runs
               (id,request_key,scenario,mode,input_json,config_json,owner_id)
               VALUES('u-run','req-u','personal','rules','{}','{}',?)""",
            (admin["id"],),
        )
        conn.execute(
            """INSERT INTO tasks
               (owner_id,source_type,source_id,action_id,title,due_on,run_id)
               VALUES(?,?,?,?,?,?,?)""",
            (admin["id"], "ticket", "T1", "1", "用户任务", None, "u-run"),
        )
        conn.execute("DROP TRIGGER task_owner_guard")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """INSERT INTO tasks
                   (owner_id,source_type,source_id,action_id,title,due_on,run_id)
                   VALUES(NULL,'ticket','T1','1','重复 legacy',NULL,'legacy-run')"""
            )
        assert (
            conn.execute("SELECT count(*) FROM tasks WHERE owner_id IS NULL").fetchone()[0]
            == 1
        )
        assert (
            conn.execute("SELECT count(*) FROM tasks WHERE owner_id=?", (admin["id"],)).fetchone()[0]
            == 1
        )


def test_migrated_v1_run_update_guard_rejects_owner_change(tmp_path):
    from lab.auth import bootstrap_admin
    from lab.store import Store

    path = _build_v1(tmp_path, "v1-owner-guard.db")
    Store(path)
    admin = bootstrap_admin(path, "admin", "Passw0rd!2026")
    db = _connect(path)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="invalid run transition"):
            db.execute(
                "UPDATE runs SET owner_id=? WHERE id='legacy-run'",
                (admin["id"],),
            )
        with pytest.raises(sqlite3.IntegrityError, match="invalid run transition"):
            db.execute("UPDATE runs SET owner_id=NULL WHERE id='legacy-run'")
        row = db.execute(
            "SELECT owner_id FROM runs WHERE id='legacy-run'"
        ).fetchone()
        assert row["owner_id"] is None
    finally:
        db.close()


def test_migrated_v1_revision_actor_required_and_task_guards(tmp_path):
    from lab.audit import verify_chain
    from lab.auth import bootstrap_admin, create_user
    from lab.permissions import Actor
    from lab.store import Store

    path = _build_v1(tmp_path, "v1-guards.db")
    Store(path)
    admin = bootstrap_admin(path, "admin", "Passw0rd!2026")
    admin_actor = Actor(
        admin["id"], admin["username"], admin["role"], admin["session_version"]
    )
    other = create_user(path, admin_actor, "other_user", "Passw0rd!2026", "operator")
    db = _connect(path)
    try:
        # 迁移后的 legacy run 新增修订必须带非空且合法的 actor_id。
        with pytest.raises(sqlite3.IntegrityError, match="invalid review"):
            db.execute(
                """INSERT INTO revisions
                   (run_id,version,decision,draft,note,actor_id)
                   VALUES('legacy-run',2,'edit','missing actor','ok',NULL)"""
            )
        db.execute(
            """INSERT INTO revisions
               (run_id,version,decision,draft,note,actor_id)
               VALUES('legacy-run',2,'edit','legacy edit','ok',?)""",
            (admin["id"],),
        )
        revision = db.execute(
            """SELECT * FROM revisions
               WHERE run_id='legacy-run' AND version=2"""
        ).fetchone()
        assert revision["actor_id"] == admin["id"]
        assert revision["draft"] == "legacy edit"

        # legacy 任务与新建用户同 source 编号可共存（哨兵隔离）。
        db.execute(
            """INSERT INTO runs
               (id,request_key,scenario,mode,input_json,config_json,owner_id)
               VALUES('u-run','req-u','personal','rules','{}','{}',?)""",
            (admin["id"],),
        )
        insert_task = """INSERT INTO tasks
            (owner_id,source_type,source_id,action_id,title,due_on,run_id)
            VALUES(?,?,?,?,?,?,?)"""
        db.execute(
            insert_task,
            (admin["id"], "ticket", "T1", "1", "用户任务", None, "u-run"),
        )
        same = db.execute(
            """SELECT owner_id FROM tasks
               WHERE source_type='ticket' AND source_id='T1' AND action_id='1'
               ORDER BY owner_id IS NOT NULL, id"""
        ).fetchall()
        assert [r["owner_id"] for r in same] == [None, admin["id"]]
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                insert_task,
                (admin["id"], "ticket", "T1", "1", "重复用户任务", None, "u-run"),
            )
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                insert_task,
                (None, "ticket", "T1", "1", "重复 legacy", None, "legacy-run"),
            )

        # task_owner_guard 拒绝错误 owner 或缺失 owner。
        with pytest.raises(sqlite3.IntegrityError, match="task owner mismatch"):
            db.execute(
                insert_task,
                (admin["id"], "ticket", "T2", "1", "错挂 legacy", None, "legacy-run"),
            )
        with pytest.raises(sqlite3.IntegrityError, match="task owner mismatch"):
            db.execute(
                insert_task,
                (other["id"], "ticket", "T3", "1", "错挂他人", None, "u-run"),
            )
        with pytest.raises(sqlite3.IntegrityError, match="task owner mismatch"):
            db.execute(
                insert_task,
                (None, "ticket", "T4", "1", "无主任务", None, "u-run"),
            )
        assert verify_chain(db)["ok"] is True
    finally:
        db.close()
