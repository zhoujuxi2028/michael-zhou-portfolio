"""V3 8D UI：默认固定、可选双角色、轨迹/回退、人工确认记忆与 reviewer 隐藏。"""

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


def generator_content():
    sections = {
        "D1": "负责部门待指定",
        "D2": "批次{{batch}}，离线{{offline_events}}条，去重{{unique_devices}}台，设备{{device_counts}}",
        "D3": "隔离待复验批次",
        "D4": "根因{{root_cause_status}}",
        "D5": "根据复现结果制定措施",
        "D6": "逐台回归",
        "D7": "增加同类回归",
        "D8": "等待人工签字",
    }
    return json.dumps(
        {
            "sections": sections,
            "used_fact_keys": [
                "batch",
                "offline_events",
                "unique_devices",
                "device_counts",
                "root_cause_status",
            ],
            "cautions": [],
        },
        ensure_ascii=False,
    )


def review_content():
    return json.dumps(
        {"verdict": "pass", "target_key": "", "detail": ""},
        ensure_ascii=False,
    )


class FakeV3Model:
    def __init__(self, outputs):
        self.outputs = list(outputs)

    def __call__(self, messages, settings, model, *, format_json=True, timeout_s=240):
        item = self.outputs.pop(0)
        content = item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
        return {
            "model": "fake-v3",
            "content": content,
            "elapsed_ms": 3,
            "eval_count": 2,
            "done_reason": "stop",
            "format_json": format_json,
            "truncated": False,
            "bytes": len(content.encode("utf-8")),
        }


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


def seed_users(tmp_path, specs=()):
    path = tmp_path / "runs.sqlite3"
    store = Store(path)
    admin = auth.bootstrap_admin(store.path, "root_admin", PASSWORD)
    admin_actor = Actor(admin["id"], admin["username"], admin["role"])
    users = {"root_admin": admin}
    actors = {"root_admin": admin_actor}
    for name, role in specs:
        user = auth.create_user(store.path, admin_actor, name, PASSWORD, role)
        users[name] = user
        actors[name] = Actor(user["id"], user["username"], user["role"])
    return store, users, actors


def test_quality_edit_defaults_fixed_and_dual_is_explicit_opt_in(
    tmp_path, monkeypatch
):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    monkeypatch.setattr(
        router, "call_local_model", FakeV3Model([generator_content(), review_content()])
    )
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1")
    click(app, "质量与售后")
    radio = next(r for r in app.radio if r.label == "执行方式")
    assert list(radio.options) == [
        "固定流程",
        "本地模型单角色",
        "本地模型生成 + 独立复核（可选）",
    ]
    assert radio.index == 0
    assert "固定流程 · 本地计算与模板草稿" in all_text(app)
    radio.set_value("本地模型生成 + 独立复核（可选）").run()
    assert not app.exception
    model_input = next(t for t in app.text_input if t.label == "对话模型")
    assert model_input.value == Settings().chat_model
    assert "可选" in all_text(app) and "最多 2 轮" in all_text(app)
    click(app, "执行任务")
    run_id = app.session_state["selected"]
    row = store.get(actors["root_admin"], run_id)
    assert row["config"]["route"] == "quality_dual"
    assert row["output"]["review_mode"] == "dual"
    text = all_text(app)
    assert "程序事实（只读）" in text
    labels = [e.label for e in app.get("expander")]
    assert "复核轨迹" in labels


def test_quality_fallback_warning_and_history_control(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    monkeypatch.setattr(router, "call_local_model", FakeV3Model(["not-json"]))
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1")
    click(app, "质量与售后")
    radio = next(r for r in app.radio if r.label == "执行方式")
    radio.set_value("本地模型单角色").run()
    click(app, "执行任务")
    text = all_text(app)
    assert "已回退固定流程" in text
    assert "invalid_schema" in text
    run_id = app.session_state["selected"]
    row = store.get(actors["root_admin"], run_id)
    assert row["output"]["review_mode"] == "fixed"


def test_memory_confirm_is_explicit_click_and_reviewer_cannot_see(
    tmp_path, monkeypatch
):
    store, users, actors = seed_users(
        tmp_path, [("op1", "operator"), ("rev1", "reviewer")]
    )
    run_id = store.run(
        actors["op1"],
        "quality",
        dict(SAMPLES["quality"]),
        "ui-memory-req",
    )
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1")
    app.session_state["page"] = "record"
    app.session_state["selected"] = run_id
    app.run()
    assert not app.exception
    text = all_text(app)
    assert "人工确认记忆" in text
    assert any(
        t.label.startswith("过期时间（可选 UTC") for t in app.text_input
    )
    assert store.memories(actors["op1"]) == []
    with store.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2

    select = next(s for s in app.selectbox if s.label == "选择确认事实")
    selected_fact = select.value
    app.button(key=f"memory-confirm-{run_id}").click().run()
    assert not app.exception
    with store.connection() as db:
        row = db.execute("SELECT * FROM memories").fetchone()
        assert row is not None
        assert row["owner_id"] == actors["op1"].id
        assert row["fact_key"] == selected_fact
        assert row["source_snapshot_json"]
    assert "已保存记忆" in all_text(app)

    app2 = new_app(tmp_path, monkeypatch)
    login(app2, "rev1")
    app2.session_state["page"] = "record"
    app2.session_state["selected"] = run_id
    app2.run()
    assert not app2.exception
    assert "人工确认记忆" not in all_text(app2)
    click(app2, "个人任务清单")
    assert "我的记忆" not in all_text(app2)


def test_tasks_page_memory_list_and_retry_remembers_route(tmp_path, monkeypatch):
    store, users, actors = seed_users(tmp_path, [("op1", "operator")])
    monkeypatch.setattr(
        router, "call_local_model", FakeV3Model([generator_content(), review_content()])
    )
    app = new_app(tmp_path, monkeypatch)
    login(app, "op1")
    click(app, "质量与售后")
    next(r for r in app.radio if r.label == "执行方式").set_value(
        "本地模型生成 + 独立复核（可选）"
    ).run()
    click(app, "执行任务")
    run_id = app.session_state["selected"]

    # 从父 run 重试时，编辑表单初始路由沿用父 run。
    app.session_state["page"] = "edit"
    app.session_state["kind"] = "quality"
    app.session_state["parent"] = run_id
    app.session_state["request"] = "retry-req"
    app.run()
    assert not app.exception
    assert next(r for r in app.radio if r.label == "执行方式").index == 2

    app.session_state["page"] = "tasks"
    app.run()
    assert not app.exception
    assert "我的记忆" in all_text(app)
    assert "暂无记忆" in all_text(app)
