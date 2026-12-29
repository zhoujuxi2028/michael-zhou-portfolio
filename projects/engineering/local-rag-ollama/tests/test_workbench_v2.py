import json
import sqlite3

import pytest
from streamlit.testing.v1 import AppTest

from lab import audit, auth
from lab.audit import AuditEvent
from lab.catalog import SAMPLES, TITLES
from lab.permissions import Actor
from lab.store import Store
from rag.config import ROOT

PASSWORD = "Passw0rd!2026"
NEW_PASSWORD = "NewPass!2026"

RUN_OWNER_GUARD_SQL = """CREATE TRIGGER run_owner_guard BEFORE INSERT ON runs
WHEN NEW.owner_id IS NULL
BEGIN
  SELECT RAISE(ABORT,'run owner required');
END"""


def new_app(tmp_path, monkeypatch):
    monkeypatch.setenv("LAB_HOME", str(tmp_path))
    monkeypatch.setenv("RAG_DB_DIR", str(tmp_path / "chroma"))
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


def click_key(app, key):
    app.button(key=key).click().run()
    assert not app.exception


def login(app, username, password=PASSWORD):
    app.text_input(key="login_username").input(username)
    app.text_input(key="login_password").input(password)
    click(app, "登录")


def logout(app):
    click(app, "退出")


def set_state(app, **values):
    for key, value in values.items():
        app.session_state[key] = value


def seed_users(tmp_path, specs=()):
    path = tmp_path / "runs.sqlite3"
    store = Store(path)
    admin = auth.bootstrap_admin(store.path, "root_admin", PASSWORD)
    admin_actor = Actor(admin["id"], admin["username"], admin["role"])
    users = {"root_admin": admin}
    actors = {"root_admin": admin_actor}
    for spec in specs:
        name, role = spec[0], spec[1]
        password = spec[2] if len(spec) > 2 else PASSWORD
        user = auth.create_user(
            store.path, admin_actor, name, password, role
        )
        users[name] = user
        actors[name] = Actor(user["id"], user["username"], user["role"])
    return store, users, actors


def all_text(app):
    parts = []
    for attr in (
        "markdown",
        "text",
        "caption",
        "code",
        "success",
        "info",
        "warning",
        "error",
    ):
        for el in getattr(app, attr, []):
            value = getattr(el, "value", None)
            if value is not None:
                parts.append(str(value))
    for el in app.json:
        parts.append(json.dumps(el.value, ensure_ascii=False))
    return "\n".join(parts)


def db_rows(path, sql, params=()):
    conn = sqlite3.connect(path)
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def insert_legacy_run(path, run_id="legacy-0001"):
    config = json.dumps(
        {
            "model": None,
            "top_k": 4,
            "threshold": 0.5,
            "embedding": "bge-m3",
            "version": "1.0",
            "dataset": "sample-v1",
            "sources": [],
        },
        ensure_ascii=False,
    )
    output = json.dumps(
        {
            "draft": "legacy draft",
            "citations": [{"source": "sample.md", "text": "legacy text"}],
            "facts": {},
            "warnings": [],
        },
        ensure_ascii=False,
    )
    inp = json.dumps(SAMPLES["qa"], ensure_ascii=False)
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA recursive_triggers=ON")
        conn.execute("DROP TRIGGER IF EXISTS run_owner_guard")
        try:
            conn.execute(
                """INSERT INTO runs
                   (id,request_key,parent_id,scenario,mode,input_json,config_json,
                    started_at,finished_at,status,output_json,error,owner_id)
                   VALUES(?,?,NULL,'qa','rules',?,?,
                          '2026-01-01 00:00:00','2026-01-01 00:00:01',
                          'review',?,NULL,NULL)""",
                (run_id, "req-" + run_id, inp, config, output),
            )
        finally:
            conn.execute(RUN_OWNER_GUARD_SQL)
            conn.commit()
    finally:
        conn.close()
    return run_id


def test_bootstrap_ui_and_unauthenticated_gate(tmp_path, monkeypatch):
    called = []
    original_history = Store.history

    def tracked_history(self, actor):
        called.append(actor)
        return original_history(self, actor)

    monkeypatch.setattr(Store, "history", tracked_history)
    app = new_app(tmp_path, monkeypatch)
    assert any(b.label == "创建首个管理员" for b in app.button)
    assert not any(
        b.label in ("工作台", "登录", "用户管理", "我的审计", "审计日志")
        for b in app.button
    )
    path = tmp_path / "runs.sqlite3"

    app.text_input(key="bootstrap_username").input("root")
    app.text_input(key="bootstrap_password").input("short")
    app.text_input(key="bootstrap_confirm").input("short")
    click(app, "创建首个管理员")
    assert any("密码至少需要 8 个字符" in e.value for e in app.error)
    assert not auth.has_users(path)
    assert called == []

    app.text_input(key="bootstrap_password").input(PASSWORD)
    app.text_input(key="bootstrap_confirm").input("Different!2026")
    click(app, "创建首个管理员")
    assert any("两次输入的密码不一致" in e.value for e in app.error)
    assert not auth.has_users(path)

    app.text_input(key="bootstrap_confirm").input(PASSWORD)
    click(app, "创建首个管理员")
    assert any(b.label == "登录" for b in app.button)
    assert not any(b.label == "工作台" for b in app.button)
    assert any("已创建" in s.value for s in app.success)
    assert auth.has_users(path)
    assert called == []

    login(app, "root", PASSWORD)
    assert any(b.label == "知识问答" for b in app.button)
    assert any("执行历史 · 0" in b.label for b in app.button)
    assert called


def test_login_failure_lock_and_admin_unlock(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    path = store.path
    app = new_app(tmp_path, monkeypatch)
    assert any(b.label == "登录" for b in app.button)

    login(app, "ghost", PASSWORD)
    assert any(auth.LOGIN_FAILED_MESSAGE in e.value for e in app.error)
    assert not any(b.label == "工作台" for b in app.button)

    for _ in range(5):
        app.text_input(key="login_username").input("op1")
        app.text_input(key="login_password").input("WrongPass!123")
        click(app, "登录")
        assert any(auth.LOGIN_FAILED_MESSAGE in e.value for e in app.error)
    row = db_rows(
        path,
        "SELECT failed_attempts, locked_until FROM users WHERE username='op1'",
    )[0]
    assert row[0] == 5 and row[1]

    app.text_input(key="login_username").input("op1")
    app.text_input(key="login_password").input(PASSWORD)
    click(app, "登录")
    assert any(auth.LOGIN_FAILED_MESSAGE in e.value for e in app.error)
    assert not any(b.label == "工作台" for b in app.button)
    assert (
        db_rows(
            path,
            "SELECT failed_attempts FROM users WHERE username='op1'",
        )[0][0]
        == 5
    )
    lock_events = db_rows(
        path,
        "SELECT action, outcome FROM audit_log WHERE action='auth.lock'",
    )
    assert lock_events == [("auth.lock", "deny")]

    admin_app = new_app(tmp_path, monkeypatch)
    login(admin_app, "root_admin", PASSWORD)
    click(admin_app, "用户管理")
    uid = users["op1"]["id"]
    click_key(admin_app, f"unlock-{uid}")
    assert (
        db_rows(
            path,
            "SELECT failed_attempts, locked_until FROM users WHERE id=?",
            (uid,),
        )[0]
        == (0, None)
    )

    op_app = new_app(tmp_path, monkeypatch)
    login(op_app, "op1", PASSWORD)
    assert any(b.label == "工作台" for b in op_app.button)
    assert "操作员" in all_text(op_app)
    assert not any(b.label == "用户管理" for b in op_app.button)
    assert any(b.label == "我的审计" for b in op_app.button)


def test_logout_clears_state_and_account_switch_isolation(tmp_path, monkeypatch):
    store, users, actors = seed_users(
        tmp_path, [("op1", "operator"), ("rev1", "reviewer")]
    )
    app = new_app(tmp_path, monkeypatch)
    login(app, "root_admin", PASSWORD)
    click(app, "人力行政财务")
    click(app, "执行任务")
    run_id = app.session_state["selected"]
    assert "page" in app.session_state and "selected" in app.session_state
    app.session_state["page"] = "record"
    app.session_state["selected"] = run_id
    app.run()
    assert not app.exception
    logout(app)
    assert any(b.label == "登录" for b in app.button)
    assert not any(b.label == "工作台" for b in app.button)
    for key in (
        "user_id",
        "session_version",
        "page",
        "kind",
        "parent",
        "request",
        "selected",
    ):
        assert key not in app.session_state
    events = db_rows(
        store.path,
        "SELECT action, outcome FROM audit_log WHERE action='auth.logout'",
    )
    assert events == [("auth.logout", "allow")]

    set_state(
        app,
        page="record",
        selected="forged-id",
        kind="qa",
        parent="forged-parent",
        request="forged-request",
    )
    app.session_state["draft-forged"] = "draft"
    login(app, "op1", PASSWORD)
    assert any(b.label == "知识问答" for b in app.button)
    assert any("执行历史 · 0" in b.label for b in app.button)
    assert "操作员" in all_text(app)
    for key in ("page", "selected", "kind", "parent", "request", "draft-forged"):
        assert key not in app.session_state
    logout(app)

    login(app, "rev1", PASSWORD)
    assert not any(b.label in TITLES.values() for b in app.button)
    assert any("执行历史 · 1" in b.label for b in app.button)
    assert "复核员" in all_text(app)
    assert any("复核员" in i.value for i in app.info)
    click(app, "执行历史 · 1")
    assert any(
        "人力行政财务" in m.value and "可复核" in m.value
        for m in app.markdown
    )


def test_two_concurrent_sessions_isolated(tmp_path, monkeypatch):
    store, users, actors = seed_users(
        tmp_path, [("op1", "operator"), ("op2", "operator")]
    )
    run_1 = store.run(actors["op1"], "qa", SAMPLES["qa"], "req-session-1")
    run_2 = store.run(actors["op2"], "qa", SAMPLES["qa"], "req-session-2")
    app_1 = new_app(tmp_path, monkeypatch)
    app_2 = new_app(tmp_path, monkeypatch)
    login(app_1, "op1", PASSWORD)
    login(app_2, "op2", PASSWORD)
    assert any("执行历史 · 1" in b.label for b in app_1.button)
    assert any("执行历史 · 1" in b.label for b in app_2.button)
    click(app_1, "执行历史 · 1")
    click(app_2, "执行历史 · 1")
    text_1 = "\n".join(m.value for m in app_1.markdown)
    text_2 = "\n".join(m.value for m in app_2.markdown)
    assert run_1[:7] in text_1 and run_2[:7] not in text_1
    assert run_2[:7] in text_2 and run_1[:7] not in text_2
    logout(app_1)
    assert any(b.label == "登录" for b in app_1.button)
    assert any(b.label == "工作台" for b in app_2.button)
    assert "操作员" in all_text(app_2)


def test_session_invalid_and_role_change_immediate(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    op = users["op1"]
    admin_actor = actors["root_admin"]
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1", PASSWORD)
    assert any(b.label == "知识问答" for b in app.button)
    assert "操作员" in all_text(app)

    auth.change_user_role(store.path, admin_actor, op["id"], "reviewer")
    app.run()
    assert not app.exception
    assert "复核员" in all_text(app)
    assert not any(b.label in TITLES.values() for b in app.button)

    auth.disable_user(store.path, admin_actor, op["id"])
    app.run()
    assert not app.exception
    assert any(b.label == "登录" for b in app.button)
    assert not any(b.label == "工作台" for b in app.button)
    for key in ("user_id", "session_version", "page", "selected"):
        assert key not in app.session_state
    denies = db_rows(
        store.path,
        """SELECT actor_id, detail_json FROM audit_log
           WHERE action='access.deny' ORDER BY id""",
    )
    session_denies = [
        (actor_id, json.loads(detail))
        for actor_id, detail in denies
        if json.loads(detail).get("reason") == "session_invalid"
    ]
    assert len(session_denies) == 1
    assert session_denies[0][0] == op["id"]
    assert session_denies[0][1]["attempted_action"] == "session.resolve"

    app.run()
    assert any(b.label == "登录" for b in app.button)
    denies_after = db_rows(
        store.path,
        """SELECT detail_json FROM audit_log
           WHERE action='access.deny'""",
    )
    assert (
        len(
            [
                d
                for (d,) in denies_after
                if json.loads(d).get("reason") == "session_invalid"
            ]
        )
        == 1
    )


def test_role_visibility_forged_state_and_index_gate(tmp_path, monkeypatch):
    store, users, actors = seed_users(
        tmp_path,
        [("op_a", "operator"), ("op_b", "operator"), ("rev1", "reviewer")],
    )
    run_a = store.run(
        actors["op_a"], "qa", SAMPLES["qa"], "req-run-a"
    )
    run_b = store.run(
        actors["op_b"], "qa", SAMPLES["qa"], "req-run-b"
    )
    path = store.path

    op_app = new_app(tmp_path, monkeypatch)
    login(op_app, "op_a", PASSWORD)
    assert any(b.label == "知识问答" for b in op_app.button)
    labels = [b.label for b in op_app.button]
    for expected in (
        "工作台",
        "执行历史 · 1",
        "个人任务清单",
        "知识库管理",
        "我的审计",
    ):
        assert expected in labels
    assert "用户管理" not in labels and "审计日志" not in labels
    click(op_app, "执行历史 · 1")
    history_text = "\n".join(m.value for m in op_app.markdown)
    assert run_a[:7] in history_text and run_b[:7] not in history_text

    op_app.session_state["page"] = "record"
    op_app.session_state["selected"] = run_b
    op_app.run()
    assert any("记录不存在或无权访问" in e.value for e in op_app.error)
    assert not op_app.get("download_button")
    denies = db_rows(
        path,
        """SELECT actor_id, resource_id, detail_json FROM audit_log
           WHERE action='access.deny'""",
    )
    assert any(
        actor_id == users["op_a"]["id"]
        and resource_id == run_b
        and json.loads(detail).get("attempted_action") == "run.view"
        for actor_id, resource_id, detail in denies
    )

    set_state(
        op_app, page="edit", kind="qa", parent=run_b, request="forged-request"
    )
    op_app.run()
    assert any("记录不存在或无权访问" in e.value for e in op_app.error)

    set_state(op_app, page="record", selected=run_a, parent=None)
    op_app.run()
    assert not op_app.exception
    labels = [b.label for b in op_app.button]
    assert "保存复核" in labels and "修改并重试" in labels
    assert op_app.get("download_button")

    op_app.session_state["page"] = "index"
    op_app.run()
    assert not op_app.exception
    assert not any(b.label == "重建本地索引" for b in op_app.button)
    assert not any(b.label == "回切上一版索引" for b in op_app.button)
    assert any("活动索引" in c.value for c in op_app.caption)

    rev_app = new_app(tmp_path, monkeypatch)
    login(rev_app, "rev1", PASSWORD)
    assert not any(b.label in TITLES.values() for b in rev_app.button)
    assert any("复核员" in i.value for i in rev_app.info)
    assert any("执行历史 · 2" in b.label for b in rev_app.button)
    assert any(b.label == "我的审计" for b in rev_app.button)
    assert not any(b.label in ("用户管理", "审计日志") for b in rev_app.button)
    click(rev_app, "个人任务清单")
    assert any("只读" in i.value for i in rev_app.info)
    click(rev_app, "知识库管理")
    assert not any(b.label == "重建本地索引" for b in rev_app.button)
    assert not any(b.label == "回切上一版索引" for b in rev_app.button)
    assert any("活动索引" in c.value for c in rev_app.caption)

    set_state(rev_app, page="record", selected=run_a, kind=None, parent=None)
    rev_app.run()
    assert not rev_app.exception
    labels = [b.label for b in rev_app.button]
    assert "保存复核" in labels
    assert "修改并重试" not in labels
    assert rev_app.get("download_button")

    set_state(
        rev_app, page="edit", kind="qa", parent=None, request="forged-reviewer"
    )
    rev_app.run()
    assert any("当前角色无权执行此操作" in e.value for e in rev_app.error)
    denies = db_rows(
        path,
        """SELECT actor_id, detail_json FROM audit_log
           WHERE action='access.deny'""",
    )
    assert any(
        actor_id == users["rev1"]["id"]
        and json.loads(detail).get("attempted_action") == "run.execute"
        for actor_id, detail in denies
    )

    admin_app = new_app(tmp_path, monkeypatch)
    login(admin_app, "root_admin", PASSWORD)
    labels = [b.label for b in admin_app.button]
    assert "用户管理" in labels and "审计日志" in labels
    assert "我的审计" not in labels
    set_state(admin_app, page="record", selected=run_a, kind=None, parent=None)
    admin_app.run()
    assert not admin_app.exception
    labels = [b.label for b in admin_app.button]
    assert "修改并重试" in labels and "保存复核" in labels
    assert admin_app.get("download_button")

    admin_app.session_state["page"] = "index"
    admin_app.run()
    assert not admin_app.exception
    assert any(b.label == "重建本地索引" for b in admin_app.button)
    assert any(b.label == "回切上一版索引" for b in admin_app.button)
    admin_app.text_input(key="index_directory").input(
        str(tmp_path / "missing-dir")
    )
    click(admin_app, "重建本地索引")
    assert any("文档目录不存在" in e.value for e in admin_app.error)
    index_events = db_rows(
        path,
        """SELECT outcome, detail_json FROM audit_log
           WHERE action='index.rebuild' ORDER BY id DESC LIMIT 1""",
    )
    assert len(index_events) == 1
    outcome, detail = index_events[0]
    assert outcome == "deny"
    parsed = json.loads(detail)
    assert parsed["success"] is False and "文档目录不存在" in parsed["error"]


def test_user_management_ui(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path)
    path = store.path
    app = new_app(tmp_path, monkeypatch)
    login(app, "root_admin", PASSWORD)
    click(app, "用户管理")

    app.text_input(key="create_user_username").input("alice")
    app.text_input(key="create_user_password").input("short")
    click(app, "创建用户")
    assert any("密码至少需要 8 个字符" in e.value for e in app.error)

    app.text_input(key="create_user_username").input("alice")
    app.text_input(key="create_user_password").input(PASSWORD)
    app.selectbox(key="create_user_role").select("reviewer")
    click(app, "创建用户")
    assert not app.exception
    assert any("alice" in m.value for m in app.markdown)
    alice = auth.list_users(path, actors["root_admin"])
    alice_row = next(u for u in alice if u["username"] == "alice")
    assert alice_row["role"] == "reviewer" and alice_row["active"] == 1
    uid = alice_row["id"]

    click_key(app, f"disable-{uid}")
    assert (
        db_rows(path, "SELECT active FROM users WHERE id=?", (uid,))[0][0] == 0
    )
    click_key(app, f"enable-{uid}")
    assert (
        db_rows(path, "SELECT active FROM users WHERE id=?", (uid,))[0][0] == 1
    )

    app.selectbox(key=f"role-{uid}").select("admin")
    click_key(app, f"role-btn-{uid}")
    assert (
        db_rows(path, "SELECT role FROM users WHERE id=?", (uid,))[0][0]
        == "admin"
    )

    root_uid = users["root_admin"]["id"]
    click_key(app, f"disable-{root_uid}")
    assert any("不能停用当前登录的管理员账号" in e.value for e in app.error)
    app.selectbox(key=f"role-{root_uid}").select("reviewer")
    click_key(app, f"role-btn-{root_uid}")
    assert any("不能修改当前登录管理员的角色" in e.value for e in app.error)

    app.text_input(key=f"new-password-{uid}").input(NEW_PASSWORD)
    click_key(app, f"reset-password-{uid}")
    assert not app.exception
    assert auth.authenticate(path, "alice", NEW_PASSWORD)["username"] == "alice"
    with pytest.raises(auth.AuthenticationError):
        auth.authenticate(path, "alice", PASSWORD)

    for _ in range(5):
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate(path, "alice", "WrongPass!123")
    assert (
        db_rows(
            path,
            "SELECT failed_attempts, locked_until FROM users WHERE id=?",
            (uid,),
        )[0][1]
        is not None
    )
    click_key(app, f"unlock-{uid}")
    assert (
        db_rows(
            path,
            "SELECT failed_attempts, locked_until FROM users WHERE id=?",
            (uid,),
        )[0]
        == (0, None)
    )


def test_audit_page_admin_operator_views(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    path = store.path
    with pytest.raises(auth.AuthenticationError):
        auth.authenticate(path, "op1", "WrongPass!123")
    admin_app = new_app(tmp_path, monkeypatch)
    login(admin_app, "root_admin", PASSWORD)
    click(admin_app, "审计日志")
    text = all_text(admin_app)
    assert "user.bootstrap" in text and "user.create" in text
    assert any("哈希链校验通过" in s.value for s in admin_app.success)
    assert "$2b$" not in text and "password_hash" not in text
    assert "entry_hash" not in text and "prev_hash" not in text
    assert any(b.label == "导出审计 JSON" for b in admin_app.get("download_button"))

    admin_app.selectbox(key="audit-action-filter").select("user.create").run()
    assert not admin_app.exception
    assert any("user.create" in m.value for m in admin_app.markdown)
    assert not any("user.bootstrap" in m.value for m in admin_app.markdown)

    admin_app.selectbox(key="audit-action-filter").select("全部").run()
    admin_app.selectbox(key="audit-outcome-filter").select("deny").run()
    assert not admin_app.exception
    deny_lines = [
        m.value
        for m in admin_app.markdown
        if " · allow · " not in m.value and " · deny · " in m.value
    ]
    assert deny_lines
    assert not any(" · allow · " in m.value for m in admin_app.markdown)

    admin_app.selectbox(key="audit-action-filter").select("全部").run()
    admin_app.selectbox(key="audit-outcome-filter").select("全部").run()
    before = len(
        db_rows(path, "SELECT id FROM audit_log WHERE action='export.audit'")
    )
    admin_app.get("download_button")[0].click().run()
    assert not admin_app.exception
    exports = db_rows(
        path,
        """SELECT actor_id, outcome, detail_json FROM audit_log
           WHERE action='export.audit' ORDER BY id""",
    )
    assert len(exports) == before + 1
    actor_id, outcome, detail = exports[-1]
    assert actor_id == users["root_admin"]["id"] and outcome == "allow"
    parsed = json.loads(detail)
    assert parsed["format"] == "json" and parsed["count"] >= 1
    assert any(
        "已记录审计导出" in s.value for s in admin_app.success
    )

    op_app = new_app(tmp_path, monkeypatch)
    login(op_app, "op1", PASSWORD)
    click(op_app, "我的审计")
    op_text = all_text(op_app)
    assert "只读" in op_text
    assert "user.bootstrap" not in op_text and "user.create" not in op_text
    assert not op_app.get("download_button")
    assert not any("哈希链校验通过" in s.value for s in op_app.success)
    assert not op_app.selectbox
    assert any(
        "auth.login" in m.value and "op1" in m.value for m in op_app.markdown
    )


def test_export_download_buttons_write_audit(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    run_id = store.run(actors["op1"], "qa", SAMPLES["qa"], "req-export-1")
    path = store.path
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1", PASSWORD)
    click(app, "执行历史 · 1")
    click(app, "查看")
    assert not app.exception
    json_button = app.download_button(key=f"download-json-{run_id}")
    json_button.click().run()
    assert not app.exception
    exports = db_rows(
        path,
        """SELECT actor_id, outcome, resource_id, detail_json FROM audit_log
           WHERE action='export.run' ORDER BY id""",
    )
    assert len(exports) == 1
    actor_id, outcome, resource_id, detail = exports[0]
    assert actor_id == users["op1"]["id"] and outcome == "allow"
    assert resource_id == run_id
    assert json.loads(detail)["format"] == "json"

    app.download_button(key=f"download-markdown-{run_id}-0").click().run()
    assert not app.exception
    exports = db_rows(
        path,
        """SELECT detail_json FROM audit_log
           WHERE action='export.run' ORDER BY id""",
    )
    assert len(exports) == 2
    assert json.loads(exports[-1][0])["format"] == "markdown"


def test_self_password_reset_invalidates_session_and_relogin(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path)
    path = store.path
    root = users["root_admin"]
    app = new_app(tmp_path, monkeypatch)
    login(app, "root_admin", PASSWORD)
    click(app, "用户管理")
    app.text_input(key=f"new-password-{root['id']}").input(NEW_PASSWORD)
    click_key(app, f"reset-password-{root['id']}")
    assert not app.exception
    assert any(b.label == "登录" for b in app.button)
    assert not any(b.label == "工作台" for b in app.button)
    for key in ("user_id", "session_version", "page"):
        assert key not in app.session_state

    denies = db_rows(
        path,
        """SELECT actor_id, outcome, detail_json FROM audit_log
           WHERE action='access.deny' ORDER BY id""",
    )
    session_denies = [
        (actor_id, json.loads(detail))
        for actor_id, outcome, detail in denies
        if outcome == "deny"
        and json.loads(detail).get("reason") == "session_invalid"
    ]
    assert len(session_denies) == 1
    actor_id, detail = session_denies[0]
    assert actor_id == root["id"]
    assert detail["attempted_action"] == "session.resolve"
    assert detail["resource_type"] == "session"

    login(app, "root_admin", PASSWORD)
    assert any(auth.LOGIN_FAILED_MESSAGE in e.value for e in app.error)
    assert not any(b.label == "工作台" for b in app.button)
    login(app, "root_admin", NEW_PASSWORD)
    assert any(b.label == "工作台" for b in app.button)


def test_forged_record_and_invalid_kind_write_deny_audits(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    path = store.path
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1", PASSWORD)

    set_state(app, page="record", selected="")
    app.run()
    assert not app.exception
    assert any("记录不存在或无权访问" in e.value for e in app.error)
    denies = db_rows(
        path,
        """SELECT actor_id, resource_type, resource_id, detail_json FROM audit_log
           WHERE action='access.deny' ORDER BY id""",
    )
    record_denies = [
        (actor_id, resource_type, resource_id, json.loads(detail))
        for actor_id, resource_type, resource_id, detail in denies
        if json.loads(detail).get("attempted_action") == "run.view"
    ]
    assert len(record_denies) == 1
    actor_id, resource_type, resource_id, detail = record_denies[0]
    assert actor_id == users["op1"]["id"]
    assert resource_type == "run" and resource_id is None
    assert detail["resource_type"] == "run" and detail["resource_id"] is None
    assert detail["reason"] in ("not_found", "forbidden")

    set_state(
        app,
        page="edit",
        kind="not-a-kind",
        parent=None,
        request="forged-invalid-kind",
    )
    app.run()
    assert not app.exception
    assert any("无效的任务类型" in e.value for e in app.error)
    denies = db_rows(
        path,
        """SELECT actor_id, resource_type, resource_id, detail_json FROM audit_log
           WHERE action='access.deny' ORDER BY id""",
    )
    kind_denies = [
        (actor_id, resource_type, resource_id, json.loads(detail))
        for actor_id, resource_type, resource_id, detail in denies
        if json.loads(detail).get("attempted_action") == "run.execute"
        and json.loads(detail).get("resource_id") is None
    ]
    assert len(kind_denies) == 1
    actor_id, resource_type, resource_id, detail = kind_denies[0]
    assert actor_id == users["op1"]["id"]
    assert resource_type == "run" and resource_id is None
    assert detail["reason"] == "forbidden"


def test_export_callbacks_write_deny_audits_on_invalid_session(tmp_path, monkeypatch):
    store, users, actors = seed_users(
        tmp_path, [("op1", "operator"), ("admin2", "admin")]
    )
    path = store.path
    run_id = store.run(actors["op1"], "qa", SAMPLES["qa"], "req-export-invalid")
    op_id = users["op1"]["id"]

    op_app = new_app(tmp_path, monkeypatch)
    login(op_app, "op1", PASSWORD)
    click(op_app, "执行历史 · 1")
    click(op_app, "查看")
    assert op_app.get("download_button")
    auth.reset_password(path, actors["root_admin"], op_id, NEW_PASSWORD)
    op_app.download_button(key=f"download-json-{run_id}").click().run()
    assert not op_app.exception
    assert any(b.label == "登录" for b in op_app.button)
    exports = db_rows(
        path,
        """SELECT actor_id, actor_name, outcome, resource_type, resource_id,
                  detail_json FROM audit_log
           WHERE action='export.run' ORDER BY id""",
    )
    assert len(exports) == 1
    actor_id, actor_name, outcome, resource_type, resource_id, detail = exports[0]
    assert actor_id == op_id and actor_name == "op1"
    assert outcome == "deny" and resource_type == "run"
    assert resource_id == run_id
    parsed = json.loads(detail)
    assert parsed["run_id"] == run_id
    assert parsed["format"] == "json"
    assert parsed["reason"] == "session_invalid"
    session_denies = [
        json.loads(d)
        for (d,) in db_rows(
            path,
            "SELECT detail_json FROM audit_log WHERE action='access.deny'",
        )
    ]
    assert any(
        d.get("attempted_action") == "session.resolve"
        and d.get("reason") == "session_invalid"
        for d in session_denies
    )

    admin_id = users["admin2"]["id"]
    admin_app = new_app(tmp_path, monkeypatch)
    login(admin_app, "admin2", PASSWORD)
    click(admin_app, "审计日志")
    assert any(b.label == "导出审计 JSON" for b in admin_app.get("download_button"))
    auth.reset_password(path, actors["root_admin"], admin_id, NEW_PASSWORD)
    admin_app.get("download_button")[0].click().run()
    assert not admin_app.exception
    assert any(b.label == "登录" for b in admin_app.button)
    audit_exports = db_rows(
        path,
        """SELECT actor_id, actor_name, outcome, resource_type, detail_json
           FROM audit_log WHERE action='export.audit' ORDER BY id""",
    )
    assert len(audit_exports) == 1
    actor_id, actor_name, outcome, resource_type, detail = audit_exports[0]
    assert actor_id == admin_id and actor_name == "admin2"
    assert outcome == "deny" and resource_type == "audit"
    parsed = json.loads(detail)
    assert parsed["format"] == "json"
    assert parsed["filters"] == {}
    assert parsed["reason"] == "session_invalid"


def test_audit_export_callback_denies_after_role_downgrade(tmp_path, monkeypatch):
    store, users, actors = seed_users(
        tmp_path, [("admin2", "admin"), ("op1", "operator")]
    )
    path = store.path
    admin_id = users["admin2"]["id"]
    app = new_app(tmp_path, monkeypatch)
    login(app, "admin2", PASSWORD)
    click(app, "审计日志")
    app.selectbox(key="audit-action-filter").select("user.create").run()
    assert not app.exception
    assert any(b.label == "导出审计 JSON" for b in app.get("download_button"))
    auth.change_user_role(path, actors["root_admin"], admin_id, "operator")
    app.get("download_button")[0].click().run()
    assert not app.exception
    assert any("当前角色无权执行此操作" in e.value for e in app.error)
    assert any(b.label == "我的审计" for b in app.button)
    audit_exports = db_rows(
        path,
        """SELECT actor_id, outcome, resource_type, detail_json FROM audit_log
           WHERE action='export.audit' ORDER BY id""",
    )
    assert len(audit_exports) == 1
    actor_id, outcome, resource_type, detail = audit_exports[0]
    assert actor_id == admin_id
    assert outcome == "deny" and resource_type == "audit"
    parsed = json.loads(detail)
    assert parsed["format"] == "json"
    assert parsed["filters"] == {"action": "user.create"}
    assert parsed["reason"] == "forbidden"


def test_audit_export_count_uses_render_snapshot(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path)
    path = store.path
    admin_actor = actors["root_admin"]
    app = new_app(tmp_path, monkeypatch)
    login(app, "root_admin", PASSWORD)
    click(app, "审计日志")
    assert any(b.label == "导出审计 JSON" for b in app.get("download_button"))
    snapshot_count = audit.export_payload(path, admin_actor, {})["count"]
    assert snapshot_count >= 1

    audit.record_independent(
        path,
        AuditEvent(
            action=audit.ACCESS_DENY,
            resource_type="run",
            resource_id=None,
            outcome="deny",
            actor_name="anonymous",
            detail={
                "attempted_action": "test.snapshot",
                "resource_type": "run",
                "resource_id": None,
                "reason": "forbidden",
            },
        ),
    )
    assert audit.export_payload(path, admin_actor, {})["count"] == snapshot_count + 1
    before = len(
        db_rows(path, "SELECT id FROM audit_log WHERE action='export.audit'")
    )
    app.get("download_button")[0].click().run()
    assert not app.exception
    exports = db_rows(
        path,
        """SELECT actor_id, outcome, detail_json FROM audit_log
           WHERE action='export.audit' ORDER BY id""",
    )
    assert len(exports) == before + 1
    actor_id, outcome, detail = exports[-1]
    assert actor_id == users["root_admin"]["id"]
    assert outcome == "allow"
    parsed = json.loads(detail)
    assert parsed["format"] == "json"
    assert parsed["filters"] == {}
    assert parsed["count"] == snapshot_count
    assert parsed["count"] != audit.export_payload(
        path, admin_actor, {}
    )["count"]
    assert audit.verify_chain(path)["ok"]


def test_legacy_run_only_admin_visible(tmp_path, monkeypatch):
    store, users, actors = seed_users(
        tmp_path, [("op1", "operator"), ("rev1", "reviewer")]
    )
    legacy = insert_legacy_run(store.path, "legacy-0001")
    path = store.path

    admin_app = new_app(tmp_path, monkeypatch)
    login(admin_app, "root_admin", PASSWORD)
    assert any("执行历史 · 1" in b.label for b in admin_app.button)
    assert any("legacy" in m.value for m in admin_app.markdown)
    click(admin_app, "执行历史 · 1")
    assert any("legacy" in m.value for m in admin_app.markdown)
    click(admin_app, "查看")
    assert not admin_app.exception
    text = all_text(admin_app)
    assert "legacy" in text
    labels = [b.label for b in admin_app.button]
    assert "修改并重试" in labels and "保存复核" in labels
    assert admin_app.get("download_button")

    rev_app = new_app(tmp_path, monkeypatch)
    login(rev_app, "rev1", PASSWORD)
    assert any("执行历史 · 0" in b.label for b in rev_app.button)
    assert not any("legacy-0001"[:7] in m.value for m in rev_app.markdown)
    set_state(rev_app, page="record", selected=legacy)
    rev_app.run()
    assert any("记录不存在或无权访问" in e.value for e in rev_app.error)
    assert "legacy draft" not in all_text(rev_app)

    op_app = new_app(tmp_path, monkeypatch)
    login(op_app, "op1", PASSWORD)
    assert any("执行历史 · 0" in b.label for b in op_app.button)
    set_state(op_app, page="record", selected=legacy)
    op_app.run()
    assert any("记录不存在或无权访问" in e.value for e in op_app.error)
    assert "legacy draft" not in all_text(op_app)
    denies = db_rows(
        path,
        """SELECT actor_id, resource_id FROM audit_log
           WHERE action='access.deny' AND resource_id=?""",
        (legacy,),
    )
    assert {users["rev1"]["id"], users["op1"]["id"]} <= {
        actor_id for actor_id, _ in denies
    }
