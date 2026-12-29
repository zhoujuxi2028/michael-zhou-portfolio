import pytest

from lab import auth
from lab.catalog import SAMPLES
from lab.permissions import Actor, NotFound, PermissionDenied
from lab.scenarios import execute as real_execute
from lab.store import Store

PASSWORD = "Passw0rd!2026"

RUN_OWNER_GUARD_SQL = """CREATE TRIGGER run_owner_guard BEFORE INSERT ON runs
WHEN NEW.owner_id IS NULL
BEGIN
  SELECT RAISE(ABORT,'run owner required');
END"""
TASK_OWNER_GUARD_SQL = """CREATE TRIGGER task_owner_guard BEFORE INSERT ON tasks
WHEN NEW.owner_id IS NULL OR NOT EXISTS (
  SELECT 1 FROM runs WHERE id=NEW.run_id AND owner_id=NEW.owner_id
)
BEGIN
  SELECT RAISE(ABORT,'task owner mismatch');
END"""


@pytest.fixture
def store(v2_path):
    return Store(v2_path)


def _insert_legacy_run(db, rid="legacy-1", scenario="qa"):
    db.execute("DROP TRIGGER IF EXISTS run_owner_guard")
    try:
        db.execute(
            """INSERT INTO runs
               (id,request_key,parent_id,scenario,mode,input_json,config_json,
                started_at,finished_at,status,output_json,error,owner_id)
               VALUES(?,?,NULL,?,'rules','{}','{}',
                      '2026-01-01 00:00:00','2026-01-01 00:00:01',
                      'review','{"draft":"legacy"}',NULL,NULL)""",
            (rid, "req-" + rid, scenario),
        )
    finally:
        db.execute(RUN_OWNER_GUARD_SQL)
    return rid


def _insert_legacy_task(
    db, run_id, source_type="ticket", source_id="L1", action_id="1", title="legacy"
):
    db.execute("DROP TRIGGER IF EXISTS task_owner_guard")
    try:
        db.execute(
            """INSERT INTO tasks
               (owner_id,source_type,source_id,action_id,title,due_on,run_id)
               VALUES(NULL,?,?,?,?,NULL,?)""",
            (source_type, source_id, action_id, title, run_id),
        )
    finally:
        db.execute(TASK_OWNER_GUARD_SQL)


def _denies(store, admin_actor):
    return [
        e
        for e in store.audit_entries(admin_actor)
        if e["action"] == "access.deny"
    ]


def test_operator_isolation_and_request_key_conflict(
    store, admin_actor, make_actor
):
    a = make_actor("operator")
    b = make_actor("operator")
    a_run = store.run(a, "qa", SAMPLES["qa"], "req-a")

    fetched = store.get(a, a_run)
    assert fetched["owner_id"] == a.id
    assert [r["id"] for r in store.history(a)] == [a_run]
    with pytest.raises(NotFound):
        store.get(b, a_run)
    with pytest.raises(NotFound):
        store.revise(b, a_run, "edit", "越权", "x")
    with pytest.raises(NotFound):
        store.log_export(b, a_run, "json")
    with pytest.raises(NotFound):
        store.run(
            b, "quality", SAMPLES["quality"], "req-b-link", links=[a_run]
        )
    with pytest.raises(NotFound):
        store.run(b, "qa", SAMPLES["qa"], "req-b-parent", parent=a_run)
    assert store.history(b) == []

    with pytest.raises(PermissionDenied):
        store.run(b, "qa", SAMPLES["qa"], "req-a")
    with pytest.raises(PermissionDenied):
        store.run(admin_actor, "qa", SAMPLES["qa"], "req-a")
    assert [r["id"] for r in store.history(admin_actor)] == [a_run]

    starts_before = [
        e
        for e in store.audit_entries(admin_actor)
        if e["action"] == "run.start" and e["resource_id"] == a_run
    ]
    assert store.run(a, "qa", SAMPLES["qa"], "req-a") == a_run
    starts_after = [
        e
        for e in store.audit_entries(admin_actor)
        if e["action"] == "run.start" and e["resource_id"] == a_run
    ]
    assert len(starts_after) == len(starts_before) == 1

    denies = _denies(store, admin_actor)
    conflicts = [
        e
        for e in denies
        if e["detail"]["reason"] == "request_key_conflict"
    ]
    assert {e["actor_id"] for e in conflicts} == {b.id, admin_actor.id}
    assert any(
        e["detail"]["attempted_action"] == "run.link" and e["actor_id"] == b.id
        for e in denies
    )
    assert any(
        e["detail"]["attempted_action"] == "run.retry" and e["actor_id"] == b.id
        for e in denies
    )
    assert any(
        e["detail"]["attempted_action"] == "run.view" and e["actor_id"] == b.id
        for e in denies
    )
    assert any(
        e["detail"]["attempted_action"] == "review.revise"
        and e["actor_id"] == b.id
        for e in denies
    )
    export_denies = [
        e
        for e in store.audit_entries(admin_actor)
        if e["action"] == "export.run" and e["outcome"] == "deny"
    ]
    assert any(
        e["actor_id"] == b.id and e["detail"]["run_id"] == a_run
        for e in export_denies
    )
    assert store.verify_audit(admin_actor)["ok"] is True


def test_task_isolation_same_numbers_across_users(store, admin_actor, make_actor):
    a = make_actor("operator")
    b = make_actor("operator")
    a_run = store.run(a, "personal", SAMPLES["personal"], "req-personal-a")
    b_run = store.run(b, "personal", SAMPLES["personal"], "req-personal-b")
    assert store.get(admin_actor, a_run)["status"] == "review"
    assert store.get(admin_actor, b_run)["status"] == "review"
    tasks_a = store.tasks(a)
    tasks_b = store.tasks(b)
    assert len(tasks_a) == 2 and {t["owner_id"] for t in tasks_a} == {a.id}
    assert len(tasks_b) == 2 and {t["owner_id"] for t in tasks_b} == {b.id}
    assert len(store.tasks(admin_actor)) == 4

    conflict = store.run(
        a,
        "personal",
        {"行动项": "会议|M17|1|被篡改内容|2027-01-04"},
        "req-personal-conflict",
    )
    assert store.get(admin_actor, conflict)["status"] == "needs_input"
    assert len(store.tasks(a)) == 2
    assert len(store.tasks(b)) == 2
    assert len(store.tasks(admin_actor)) == 4
    assert store.get(admin_actor, a_run)["status"] == "review"
    assert store.get(admin_actor, b_run)["status"] == "review"


def test_reviewer_matrix_and_legacy_hidden(store, db, admin_actor, make_actor):
    op = make_actor("operator")
    rev = make_actor("reviewer")
    op_run = store.run(op, "qa", SAMPLES["qa"], "req-op")
    assert store.get(rev, op_run)["owner_id"] == op.id
    assert op_run in [r["id"] for r in store.history(rev)]

    assert store.revise(rev, op_run, "edit", "复核稿", "ok", expected=0) is None
    record = store.get(rev, op_run)
    assert record["revisions"][0]["actor_id"] == rev.id

    with pytest.raises(PermissionDenied):
        store.run(rev, "qa", SAMPLES["qa"], "req-rev")
    with pytest.raises(PermissionDenied):
        store.run(rev, "qa", SAMPLES["qa"], "req-rev-parent", parent=op_run)
    with pytest.raises(PermissionDenied):
        store.run(
            rev, "quality", SAMPLES["quality"], "req-rev-link", links=[op_run]
        )
    event = store.log_export(rev, op_run, "markdown")
    assert event["action"] == "export.run" and event["outcome"] == "allow"
    with pytest.raises(PermissionDenied):
        store.export_audit(rev, "json")
    with pytest.raises(PermissionDenied):
        store.verify_audit(rev)
    with pytest.raises(PermissionDenied):
        store.record_index(rev, "rebuild", True, fragment_count=2)

    own_entries = store.audit_entries(rev)
    assert own_entries and all(e["actor_id"] == rev.id for e in own_entries)
    assert any(e["action"] == "review.revise" for e in own_entries)

    store.run(op, "personal", SAMPLES["personal"], "req-op-personal")
    assert len(store.tasks(rev)) == 2
    assert all(t["owner_id"] == op.id for t in store.tasks(rev))

    legacy = _insert_legacy_run(db, "legacy-rev")
    _insert_legacy_task(db, legacy)
    assert legacy not in [r["id"] for r in store.history(rev)]
    assert all(t["owner_id"] is not None for t in store.tasks(rev))
    with pytest.raises(NotFound):
        store.get(rev, legacy)
    with pytest.raises(NotFound):
        store.revise(rev, legacy, "edit", "不能改", "")
    with pytest.raises(NotFound):
        store.log_export(rev, legacy, "json")

    denies = _denies(store, admin_actor)
    assert any(e["actor_id"] == rev.id and e["detail"]["reason"] == "forbidden" for e in denies)
    assert any(
        e["actor_id"] == rev.id and e["resource_id"] == legacy for e in denies
    )
    export_denies = [
        e
        for e in store.audit_entries(admin_actor)
        if e["action"] == "export.run"
        and e["outcome"] == "deny"
        and e["actor_id"] == rev.id
    ]
    assert any(e["detail"]["run_id"] == legacy for e in export_denies)
    assert store.verify_audit(admin_actor)["ok"] is True


def test_admin_legacy_cross_owner_links_and_audit(
    store, db, admin_actor, make_actor
):
    op = make_actor("operator")
    op_parent = store.run(op, "qa", SAMPLES["qa"], "req-op-parent")
    legacy = _insert_legacy_run(db, "legacy-admin")
    _insert_legacy_task(db, legacy)

    assert store.get(admin_actor, legacy)["owner_id"] is None
    history_ids = {r["id"] for r in store.history(admin_actor)}
    assert {op_parent, legacy} <= history_ids
    assert len(store.tasks(admin_actor)) == 1
    assert store.tasks(admin_actor)[0]["owner_id"] is None

    store.revise(admin_actor, legacy, "accept", "legacy", "ok")
    assert store.get(admin_actor, legacy)["revisions"][0]["actor_id"] == admin_actor.id

    child_id = store.run(
        admin_actor, "qa", SAMPLES["qa"], "req-admin-child", parent=op_parent
    )
    child = store.get(admin_actor, child_id)
    assert child["owner_id"] == admin_actor.id
    assert child["parent_id"] == op_parent
    with pytest.raises(NotFound):
        store.get(op, child_id)

    linked_id = store.run(
        admin_actor,
        "quality",
        SAMPLES["quality"],
        "req-admin-link",
        links=[legacy],
    )
    assert store.get(admin_actor, linked_id)["config"]["sources"] == [legacy]

    before = len(store.audit_entries(admin_actor))
    payload = store.export_audit(admin_actor, "json")
    entries = store.audit_entries(admin_actor)
    assert len(entries) == before + 1
    assert payload["count"] == before
    assert len(payload["entries"]) == before
    assert all(e["action"] != "export.audit" for e in payload["entries"])
    assert entries[-1]["action"] == "export.audit"
    assert entries[-1]["outcome"] == "allow"
    assert entries[-1]["detail"]["format"] == "json"
    assert entries[-1]["detail"]["count"] == before
    assert store.verify_audit(admin_actor)["ok"] is True

    indexed = store.record_index(
        admin_actor, "rebuild", True, fragment_count=5, detail={"source": "test"}
    )
    assert indexed["action"] == "index.rebuild"
    assert indexed["outcome"] == "allow"
    assert indexed["detail"] == {
        "source": "test",
        "success": True,
        "fragment_count": 5,
        "error": None,
    }
    rolled_back = store.record_index(
        admin_actor, "rollback", False, fragment_count=0, error="磁盘错误"
    )
    assert rolled_back["action"] == "index.rollback"
    assert rolled_back["outcome"] == "deny"
    assert rolled_back["detail"]["success"] is False
    assert rolled_back["detail"]["error"] == "磁盘错误"
    assert store.verify_audit(admin_actor)["ok"] is True


def test_get_and_revise_missing_raise_not_found_with_audit(
    store, admin_actor, make_actor
):
    op = make_actor("operator")
    rev = make_actor("reviewer")
    for actor in (op, rev):
        with pytest.raises(NotFound):
            store.get(actor, "no-such-id")
        with pytest.raises(NotFound):
            store.revise(actor, "no-such-id", "edit", "草稿", "")
    denies = _denies(store, admin_actor)
    for actor in (op, rev):
        assert any(
            e["actor_id"] == actor.id
            and e["detail"]["attempted_action"] == "run.view"
            and e["resource_id"] == "no-such-id"
            for e in denies
        )
        assert any(
            e["actor_id"] == actor.id
            and e["detail"]["attempted_action"] == "review.revise"
            and e["resource_id"] == "no-such-id"
            for e in denies
        )
    assert store.verify_audit(admin_actor)["ok"] is True


def test_deny_audit_commits_independently_from_rolled_back_business_tx(
    store, admin_actor, make_actor
):
    a = make_actor("operator")
    b = make_actor("operator")
    a_run = store.run(a, "qa", SAMPLES["qa"], "req-a")
    denies_before = len(_denies(store, admin_actor))
    with pytest.raises(NotFound):
        store.revise(b, a_run, "edit", "越权", "")
    assert store.get(admin_actor, a_run)["revisions"] == []
    denies_after = _denies(store, admin_actor)
    assert len(denies_after) == denies_before + 1
    assert denies_after[-1]["actor_id"] == b.id
    assert denies_after[-1]["detail"]["reason"] == "not_found"

    with pytest.raises(ValueError, match="已更新"):
        store.revise(a, a_run, "accept", "稿件", "", expected=9)
    assert store.get(admin_actor, a_run)["revisions"] == []
    denies_after_version = _denies(store, admin_actor)
    assert len(denies_after_version) == denies_before + 2
    assert denies_after_version[-1]["actor_id"] == a.id
    assert denies_after_version[-1]["detail"]["reason"] == "version_conflict"
    assert store.verify_audit(admin_actor)["ok"] is True


def test_business_success_rolls_back_when_audit_append_fails(
    store, v2_path, admin_actor, make_actor, monkeypatch
):
    import lab.audit as audit_module

    op = make_actor("operator")
    real_append = audit_module.append

    def fail_action(action, message):
        def wrapper(db, event, clock=None):
            if event.action == action:
                raise RuntimeError(message)
            return real_append(db, event, clock)

        return wrapper

    monkeypatch.setattr(
        audit_module, "append", fail_action("run.start", "audit start fail")
    )
    with pytest.raises(RuntimeError, match="audit start fail"):
        store.run(op, "qa", SAMPLES["qa"], "req-start-fail")
    assert store.history(admin_actor) == []
    assert store.verify_audit(admin_actor)["ok"] is True

    monkeypatch.setattr(
        audit_module, "append", fail_action("run.finish", "audit finish fail")
    )
    with pytest.raises(RuntimeError, match="audit finish fail"):
        store.run(op, "qa", SAMPLES["qa"], "req-finish-fail")
    history = store.history(admin_actor)
    assert len(history) == 1 and history[0]["status"] == "running"
    failed_run = history[0]["id"]
    with store.connection() as conn:
        assert (
            conn.execute(
                "SELECT count(*) FROM steps WHERE run_id=?", (failed_run,)
            ).fetchone()[0]
            == 0
        )
        assert (
            conn.execute(
                "SELECT count(*) FROM audit_log WHERE action='run.finish'"
            ).fetchone()[0]
            == 0
        )
    assert store.verify_audit(admin_actor)["ok"] is True
    reopened = Store(v2_path)
    assert reopened.get(admin_actor, failed_run)["status"] == "interrupted"
    actions = [e["action"] for e in reopened.audit_entries(admin_actor)]
    assert actions[-1] == "system.recover"

    monkeypatch.setattr(audit_module, "append", real_append)
    review_run = store.run(op, "qa", SAMPLES["qa"], "req-review-atomic")
    monkeypatch.setattr(
        audit_module,
        "append",
        fail_action("review.revise", "audit revise fail"),
    )
    with pytest.raises(RuntimeError, match="audit revise fail"):
        store.revise(op, review_run, "edit", "修订稿", "ok")
    assert store.get(admin_actor, review_run)["revisions"] == []
    actions = [e["action"] for e in store.audit_entries(admin_actor)]
    assert "review.revise" not in actions
    monkeypatch.setattr(audit_module, "append", real_append)
    assert store.verify_audit(admin_actor)["ok"] is True
    assert store.revise(op, review_run, "edit", "修订稿", "ok") is None
    assert len(store.get(admin_actor, review_run)["revisions"]) == 1
    assert store.verify_audit(admin_actor)["ok"] is True


def test_audit_view_scope_and_exports_are_single_not_recursive(
    store, admin_actor, make_actor
):
    a = make_actor("operator")
    b = make_actor("operator")
    rev = make_actor("reviewer")
    a_run = store.run(a, "qa", SAMPLES["qa"], "req-a")
    b_run = store.run(b, "qa", SAMPLES["qa"], "req-b")
    store.revise(a, a_run, "edit", "草稿", "ok")
    store.revise(rev, b_run, "edit", "草稿", "ok")

    entries_a = store.audit_entries(a)
    assert entries_a and all(e["actor_id"] == a.id for e in entries_a)
    assert {e["action"] for e in entries_a} >= {
        "run.start",
        "run.finish",
        "review.revise",
    }
    entries_rev = store.audit_entries(rev)
    assert entries_rev and all(e["actor_id"] == rev.id for e in entries_rev)
    assert any(e["action"] == "review.revise" for e in entries_rev)
    assert store.audit_entries(a, {"actor_id": b.id}) == []
    admin_entries = store.audit_entries(admin_actor)
    assert {a.id, b.id, rev.id, admin_actor.id} <= {
        e["actor_id"] for e in admin_entries
    }
    assert sorted(e["id"] for e in admin_entries) == [
        e["id"] for e in admin_entries
    ]
    assert len(store.audit_entries(admin_actor, {"action": "review.revise"})) == 2

    with pytest.raises(PermissionDenied):
        store.export_audit(a, "json")
    with pytest.raises(PermissionDenied):
        store.export_audit(rev, "json")
    with pytest.raises(PermissionDenied):
        store.verify_audit(a)
    with pytest.raises(PermissionDenied):
        store.verify_audit(rev)

    before = len(store.audit_entries(admin_actor))
    payload = store.export_audit(admin_actor, "json")
    after_export = store.audit_entries(admin_actor)
    assert len(after_export) == before + 1
    assert payload["count"] == before
    assert len(payload["entries"]) == before
    assert all(e["action"] != "export.audit" for e in payload["entries"])
    assert after_export[-1]["action"] == "export.audit"
    assert after_export[-1]["outcome"] == "allow"

    before = len(after_export)
    allow_event = store.log_export(a, a_run, "json")
    assert allow_event["action"] == "export.run"
    assert allow_event["outcome"] == "allow"
    after_allow = store.audit_entries(admin_actor)
    assert len(after_allow) == before + 1
    assert after_allow[-1]["action"] == "export.run"
    assert after_allow[-1]["outcome"] == "allow"
    assert after_allow[-1]["detail"] == {
        "run_id": a_run,
        "format": "json",
    }

    with pytest.raises(NotFound):
        store.log_export(a, b_run, "markdown")
    after_deny = store.audit_entries(admin_actor)
    assert len(after_deny) == before + 2
    assert after_deny[-1]["action"] == "export.run"
    assert after_deny[-1]["outcome"] == "deny"
    assert after_deny[-1]["actor_id"] == a.id
    assert after_deny[-1]["detail"]["reason"] == "not_found"
    assert store.verify_audit(admin_actor)["ok"] is True


def test_long_task_toctou_completes_with_original_owner_and_actor_snapshot(
    store, db, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")

    def changing_execute(scenario, payload):
        db.execute(
            "UPDATE users SET active=0, role='reviewer', updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (op.id,),
        )
        return real_execute(scenario, payload)

    monkeypatch.setattr("lab.store.execute", changing_execute)
    run_id = store.run(op, "qa", SAMPLES["qa"], "req-toctou")
    record = store.get(admin_actor, run_id)
    assert record["owner_id"] == op.id
    assert record["status"] == "review"
    row = db.execute(
        "SELECT active,role FROM users WHERE id=?", (op.id,)
    ).fetchone()
    assert row["active"] == 0 and row["role"] == "reviewer"
    finishes = [
        e
        for e in store.audit_entries(admin_actor)
        if e["action"] == "run.finish" and e["resource_id"] == run_id
    ]
    assert len(finishes) == 1
    assert finishes[0]["actor_id"] == op.id
    assert finishes[0]["actor_name"] == op.username
    assert store.verify_audit(admin_actor)["ok"] is True


def test_legacy_records_tasks_and_denials_only_admin_visible(
    store, db, admin_actor, make_actor
):
    op = make_actor("operator")
    rev = make_actor("reviewer")
    legacy = _insert_legacy_run(db, "legacy-hidden")
    _insert_legacy_task(db, legacy)

    for actor in (op, rev):
        assert legacy not in [r["id"] for r in store.history(actor)]
        assert all(t["owner_id"] is not None for t in store.tasks(actor))
        with pytest.raises(NotFound):
            store.get(actor, legacy)
        with pytest.raises(NotFound):
            store.revise(actor, legacy, "edit", "越权", "")
        with pytest.raises(NotFound):
            store.log_export(actor, legacy, "json")

    assert store.get(admin_actor, legacy)["owner_id"] is None
    assert any(t["owner_id"] is None for t in store.tasks(admin_actor))
    denies = _denies(store, admin_actor)
    for actor in (op, rev):
        assert any(
            e["actor_id"] == actor.id and e["resource_id"] == legacy
            for e in denies
        )
        export_denies = [
            e
            for e in store.audit_entries(admin_actor)
            if e["action"] == "export.run"
            and e["outcome"] == "deny"
            and e["actor_id"] == actor.id
        ]
        assert any(e["detail"]["run_id"] == legacy for e in export_denies)
    assert store.verify_audit(admin_actor)["ok"] is True


def _assert_session_invalid_deny(denies, actor_id, attempted_action):
    return any(
        e["actor_id"] == actor_id
        and e["detail"].get("reason") == "session_invalid"
        and e["detail"].get("attempted_action") == attempted_action
        for e in denies
    )


def test_store_apis_revalidate_disabled_reset_and_reenabled_actor(
    store, db, admin_actor, make_actor, clock
):
    op = make_actor("operator", username="stale_op", password=PASSWORD)
    op_run = store.run(op, "qa", SAMPLES["qa"], "req-stale-op")

    # 停用：旧 Actor 的 session_version 已落后且 active=0。
    auth.disable_user(db, admin_actor, op.id, clock=clock)
    denied_calls = [
        ("run.history", lambda: store.history(op)),
        ("task.list", lambda: store.tasks(op)),
        ("run.view", lambda: store.get(op, op_run)),
        ("review.revise", lambda: store.revise(op, op_run, "edit", "越权", "")),
        (
            "run.execute",
            lambda: store.run(op, "qa", SAMPLES["qa"], "req-after-disable"),
        ),
        ("export.run", lambda: store.log_export(op, op_run, "json")),
        ("audit.view", lambda: store.audit_entries(op)),
        ("export.audit", lambda: store.export_audit(op, "json")),
        ("audit.verify", lambda: store.verify_audit(op)),
        (
            "index.rebuild",
            lambda: store.record_index(op, "rebuild", True, fragment_count=1),
        ),
    ]
    for attempted, call in denied_calls:
        with pytest.raises(PermissionDenied):
            call()
        denies = _denies(store, admin_actor)
        assert _assert_session_invalid_deny(denies, op.id, attempted)
    assert [r["id"] for r in store.history(admin_actor)] == [op_run]
    assert store.get(admin_actor, op_run)["revisions"] == []
    assert (
        db.execute(
            "SELECT count(*) FROM runs WHERE request_key='req-after-disable'"
        ).fetchone()[0]
        == 0
    )

    # 重新启用不恢复旧 session_version，旧 Actor 仍无效。
    auth.enable_user(db, admin_actor, op.id, clock=clock)
    with pytest.raises(PermissionDenied):
        store.history(op)
    assert _assert_session_invalid_deny(
        _denies(store, admin_actor), op.id, "run.history"
    )

    # 重新 resolve_session 后（版本仍为 2）恢复访问。
    assert auth.resolve_session(db, op.id, 1) is None
    fresh = auth.resolve_session(db, op.id, 2)
    assert fresh == Actor(op.id, op.username, "operator", 2)
    assert [r["id"] for r in store.history(fresh)] == [op_run]
    assert store.get(fresh, op_run)["owner_id"] == op.id

    # 重置密码递增 session_version，旧有效 Actor 立即失效。
    reset = auth.reset_password(
        db, admin_actor, op.id, "NewPass!456", clock=clock
    )
    assert reset["session_version"] == 3
    with pytest.raises(PermissionDenied):
        store.get(fresh, op_run)
    assert _assert_session_invalid_deny(
        _denies(store, admin_actor), op.id, "run.view"
    )

    # 重新登录（或 resolve_session 新版本）后有效。
    relogin = auth.authenticate(db, "stale_op", "NewPass!456", clock=clock)
    relogin_actor = Actor(
        relogin["id"],
        relogin["username"],
        relogin["role"],
        relogin["session_version"],
    )
    assert store.get(relogin_actor, op_run)["owner_id"] == op.id
    assert store.verify_audit(admin_actor)["ok"] is True


def test_store_role_change_immediate_and_stale_role_actor_rejected(
    store, db, admin_actor, make_actor, clock
):
    op = make_actor("operator", username="changed_role_op")
    op_run = store.run(op, "qa", SAMPLES["qa"], "req-role-change")
    auth.change_user_role(db, admin_actor, op.id, "reviewer", clock=clock)

    # 旧 Actor 仍声称 operator，与 DB 当前角色不一致 → session_invalid。
    with pytest.raises(PermissionDenied):
        store.history(op)
    assert _assert_session_invalid_deny(
        _denies(store, admin_actor), op.id, "run.history"
    )

    # 新 resolve_session 立即使用新角色 reviewer：可查看非 legacy、不可执行。
    current = auth.resolve_session(db, op.id, 1)
    assert current == Actor(op.id, op.username, "reviewer", 1)
    assert [r["id"] for r in store.history(current)] == [op_run]
    assert store.get(current, op_run)["owner_id"] == op.id
    with pytest.raises(PermissionDenied):
        store.run(current, "qa", SAMPLES["qa"], "req-role-forbidden")
    denies = _denies(store, admin_actor)
    assert any(
        e["actor_id"] == op.id
        and e["detail"].get("reason") == "forbidden"
        and e["detail"].get("attempted_action") == "run.execute"
        for e in denies
    )
    assert (
        db.execute(
            "SELECT count(*) FROM runs WHERE request_key='req-role-forbidden'"
        ).fetchone()[0]
        == 0
    )
    assert store.verify_audit(admin_actor)["ok"] is True


def test_run_start_rejects_disabled_and_role_changed_actor_without_creating_run(
    store, db, admin_actor, make_actor, clock
):
    disabled = make_actor("operator", username="run_disabled")
    auth.disable_user(db, admin_actor, disabled.id, clock=clock)
    with pytest.raises(PermissionDenied):
        store.run(disabled, "qa", SAMPLES["qa"], "req-run-disabled")
    denies = _denies(store, admin_actor)
    assert _assert_session_invalid_deny(denies, disabled.id, "run.execute")

    changed = make_actor("operator", username="run_changed")
    auth.change_user_role(db, admin_actor, changed.id, "reviewer", clock=clock)
    with pytest.raises(PermissionDenied):
        store.run(changed, "qa", SAMPLES["qa"], "req-run-changed")
    denies = _denies(store, admin_actor)
    assert _assert_session_invalid_deny(
        denies, changed.id, "run.execute"
    )
    assert (
        db.execute(
            """SELECT count(*) FROM runs
               WHERE request_key IN ('req-run-disabled','req-run-changed')"""
        ).fetchone()[0]
        == 0
    )
    assert store.history(admin_actor) == []
    # 失败路径已释放写锁，且 deny 审计独立提交、链可验证。
    assert store.verify_audit(admin_actor)["ok"] is True
    assert (
        db.execute(
            "SELECT count(*) FROM audit_log WHERE action='run.start'"
        ).fetchone()[0]
        == 0
    )
