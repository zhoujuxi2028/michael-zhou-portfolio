"""V2 B3 Streamlit 工作台工具路由 UI 测试。"""

from __future__ import annotations

import json
import sqlite3

from streamlit.testing.v1 import AppTest

from lab import auth, router
from lab.catalog import SAMPLES
from lab.permissions import Actor
from lab.store import Store
from rag.config import ROOT, Settings

PASSWORD = "Passw0rd!2026"
NORMAL = {"城市": "上海", "职级": "普通员工", "逐夜金额": "600,400"}
INVALID = {"城市": "火星", "职级": "普通员工", "逐夜金额": "600,400"}


def new_app(tmp_path, monkeypatch):
    monkeypatch.setenv("LAB_HOME", str(tmp_path))
    monkeypatch.setenv("RAG_DB_DIR", str(tmp_path / "chroma"))
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


def login(app, username, password=PASSWORD):
    app.text_input(key="login_username").input(username)
    app.text_input(key="login_password").input(password)
    click(app, "登录")


def seed_users(tmp_path, specs=()):
    path = tmp_path / "runs.sqlite3"
    store = Store(path)
    admin = auth.bootstrap_admin(store.path, "root_admin", PASSWORD)
    admin_actor = Actor(admin["id"], admin["username"], admin["role"])
    users = {"root_admin": admin}
    actors = {"root_admin": admin_actor}
    for spec in specs:
        name, role = spec[0], spec[1]
        user = auth.create_user(store.path, admin_actor, name, PASSWORD, role)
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
        "subheader",
    ):
        for el in getattr(app, attr, []):
            value = getattr(el, "value", None)
            if value is not None:
                parts.append(str(value))
    for el in app.json:
        parts.append(json.dumps(el.value, ensure_ascii=False))
    return "\n".join(parts)


class FakeLocalModel:
    def __init__(self, outputs):
        self.outputs = list(outputs)

    def __call__(self, messages, settings, model, *, format_json=True):
        item = self.outputs.pop(0)
        content = item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
        return {
            "model": "fake-return",
            "content": content,
            "elapsed_ms": 2,
            "eval_count": 3,
            "done_reason": "stop",
            "format_json": format_json,
            "truncated": False,
            "bytes": len(content.encode("utf-8")),
        }


def _plan(city="上海", role="普通员工", amounts=(600, 400)):
    return {
        "tool_calls": [
            {
                "name": "calculate_reimbursement",
                "arguments": {
                    "city": city,
                    "role": role,
                    "nightly_amounts": list(amounts),
                },
            }
        ]
    }


def _db_rows(path, sql, params=()):
    conn = sqlite3.connect(path)
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def test_expense_edit_route_controls_and_tool_route_record_display(
    tmp_path, monkeypatch
):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    monkeypatch.setattr(router, "call_local_model", FakeLocalModel([_plan()]))
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1", PASSWORD)
    click(app, "人力行政财务")
    radio = next(r for r in app.radio if r.label == "执行方式")
    assert list(radio.options) == ["固定流程", "模型工具路由（本地只读工具）"]
    assert radio.index == 0
    assert "固定流程 · 本地计算与模板草稿" in all_text(app)
    assert any(b.label == "执行任务" for b in app.button)

    radio.set_value("模型工具路由（本地只读工具）").run()
    assert not app.exception
    model_input = next(t for t in app.text_input if t.label == "对话模型")
    assert model_input.value == Settings().chat_model
    assert "仅本机只读工具，失败自动回退固定流程" in all_text(app)
    model_input.input("qwen2.5:7b")
    click(app, "执行任务")
    run_id = app.session_state["selected"]
    row = store.get(actors["root_admin"], run_id)
    assert row["config"]["route"] == "tool_route"
    assert row["config"]["model"] == "qwen2.5:7b"
    assert row["output"]["fallback_used"] is False
    assert row["output"]["facts"]["approved"] == "900"

    text = all_text(app)
    assert "模型工具路由（local_model）" in text
    assert "模型 qwen2.5:7b" in text
    assert "格式 JSON" in text
    assert "调用 模型 1 / 工具 1" in text
    assert "程序事实（只读）" in text
    assert "calculate_reimbursement" in text
    assert "仅留档，不参与事实" in text
    assert "人工复核" in text
    assert "原始结果" in text
    assert "复核统计" in text
    assert "修订次数 0" in text
    assert any(b.label == "修改并重试" for b in app.button)
    assert any(b.label == "下载完整记录 JSON" for b in app.get("download_button"))
    labels = [e.label for e in app.get("expander")]
    assert any("工具路由轨迹" in label for label in labels)
    assert any("执行步骤与参数" in label for label in labels)


def test_fixed_expense_record_has_no_route_panel_or_facts_json(
    tmp_path, monkeypatch
):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    run_id = store.run(actors["op1"], "expense", NORMAL, "req-fixed-ui")
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1", PASSWORD)
    click(app, "执行历史 · 1")
    click(app, "查看")
    assert app.session_state["selected"] == run_id
    text = all_text(app)
    assert "模型工具路由" not in text
    assert "程序事实（只读）" not in text
    labels = [e.label for e in app.get("expander")]
    assert not any("工具路由轨迹" in label for label in labels)
    assert "固定流程" in text
    assert "原始结果" in text


def test_tool_route_fallback_and_fixed_needs_input_display(
    tmp_path, monkeypatch
):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    monkeypatch.setattr(
        router,
        "call_local_model",
        FakeLocalModel(["bad", "still bad"]),
    )
    fallback_id = store.run(
        actors["op1"], "expense", NORMAL, "req-ui-fallback", route="tool_route"
    )
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1", PASSWORD)
    app.session_state["page"] = "record"
    app.session_state["selected"] = fallback_id
    app.run()
    text = all_text(app)
    assert "工具路由失败，已回退固定流程" in text
    assert "non_json" in text
    assert "500" in text and "900" in text
    assert "动态路由失败（non_json）" in text

    fixed_invalid_id = store.run(
        actors["op1"], "expense", INVALID, "req-ui-fixed-invalid"
    )
    app.session_state["page"] = "record"
    app.session_state["selected"] = fixed_invalid_id
    app.run()
    fixed_text = all_text(app)
    assert any("请确认城市和职级" in e.value for e in app.error)
    assert "模型工具路由" not in fixed_text

    tool_invalid_id = store.run(
        actors["op1"], "expense", INVALID, "req-ui-tool-invalid", route="tool_route"
    )
    app.session_state["page"] = "record"
    app.session_state["selected"] = tool_invalid_id
    app.run()
    tool_text = all_text(app)
    assert "模型工具路由（local_model）" in tool_text
    assert "工具路由失败，已回退固定流程" in tool_text
    assert "input_invalid" in tool_text
    assert any(
        "请确认城市和职级" in e.value for e in app.error
    )
    assert "程序事实（只读）" not in tool_text


def test_review_stats_counts_and_history_has_no_route_marker(
    tmp_path, monkeypatch
):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    monkeypatch.setattr(router, "call_local_model", FakeLocalModel([_plan()]))
    tool_id = store.run(
        actors["op1"], "expense", NORMAL, "req-ui-stats", route="tool_route"
    )
    fixed_id = store.run(actors["op1"], "expense", NORMAL, "req-ui-fixed-stats")
    op = actors["op1"]
    store.revise(op, tool_id, "edit", "草稿A", "编辑意见")
    store.revise(op, tool_id, "accept", "草稿A", "")
    store.revise(op, tool_id, "return", "草稿A", "退回理由")
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1", PASSWORD)
    app.session_state["page"] = "record"
    app.session_state["selected"] = tool_id
    app.run()
    text = all_text(app)
    assert "修订次数 3 · 编辑 1 · 接受 1 · 退回 1 · 有意见 2" in text
    stats = []
    for el in app.json:
        try:
            value = json.loads(el.value)
        except (TypeError, ValueError):
            continue
        if isinstance(value, dict) and "revision_count" in value:
            stats.append(value)
    assert stats and stats[0] == {
        "revision_count": 3,
        "edit_count": 1,
        "accept_count": 1,
        "return_count": 1,
        "note_present_count": 2,
    }

    app.session_state["page"] = "history"
    app.run()
    history_text = all_text(app)
    assert "模型工具路由" not in history_text
    assert fixed_id[:7] in history_text and tool_id[:7] in history_text


def test_reviewer_cannot_execute_tool_route_and_forged_state_denied(
    tmp_path, monkeypatch
):
    store, users, actors = seed_users(
        tmp_path, [("rev1", "reviewer"), ("op1", "operator")]
    )
    app = new_app(tmp_path, monkeypatch)
    login(app, "rev1", PASSWORD)
    assert not any(
        b.label in ("人力行政财务", "知识问答", "执行任务") for b in app.button
    )
    app.session_state["page"] = "edit"
    app.session_state["kind"] = "expense"
    app.session_state["request"] = "forged-reviewer-tool"
    app.run()
    assert not app.exception
    assert any("无权" in e.value or "权限" in e.value for e in app.error)
    path = store.path
    assert _db_rows(path, "SELECT count(*) FROM runs")[0][0] == 0
    denies = _db_rows(
        path,
        "SELECT detail_json FROM audit_log WHERE action='access.deny'",
    )
    assert any(
        json.loads(detail).get("attempted_action") == "run.execute"
        and json.loads(detail).get("reason") == "forbidden"
        for (detail,) in denies
    )
