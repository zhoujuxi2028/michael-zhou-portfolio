"""V3 8D 模型路由 Store/审计/权限/事务集成。"""

import copy
import json
import sqlite3

import pytest

from lab import audit, quality_review
from lab.catalog import SAMPLES
from lab.permissions import PermissionDenied
from rag.config import ROOT

REQUIRED_KEYS = list(quality_review.FACT_KEYS)
_REAL_QUALITY_ROUTE = quality_review.route_quality


def _gen(missing=None):
    sections = {
        "D1": "负责部门待指定",
        "D2": "批次{{batch}}，离线{{offline_events}}条，去重{{unique_devices}}台，设备{{device_counts}}",
        "D3": "隔离待复验批次",
        "D4": "根因{{root_cause_status}}，日志{{log_text}}",
        "D5": "根据复现结果制定措施",
        "D6": "逐台回归",
        "D7": "增加同类回归",
        "D8": "等待人工签字",
    }
    keys = list(REQUIRED_KEYS)
    if missing:
        keys.remove(missing)
        sections["D2"] = sections["D2"].replace("{{" + missing + "}}", "")
    return json.dumps(
        {"sections": sections, "used_fact_keys": keys, "cautions": []},
        ensure_ascii=False,
    )


def _review(verdict="pass", target="", detail=""):
    return json.dumps(
        {"verdict": verdict, "target_key": target, "detail": detail},
        ensure_ascii=False,
    )


def _fake_route(monkeypatch, responses, calls=None):
    real = _REAL_QUALITY_ROUTE
    queue = list(responses)
    calls = calls if calls is not None else []

    def call(messages, timeout_s):
        calls.append({"messages": messages, "timeout_s": timeout_s})
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        if callable(item):
            return item(messages, timeout_s)
        return {"content": item, "elapsed_ms": 10, "model": "fake"}

    def fake(payload, settings, model, *, route=quality_review.ROUTE_SINGLE, **kwargs):
        return real(
            payload,
            settings,
            model,
            route=route,
            call_model=call,
            clock=lambda: 100,
        )

    monkeypatch.setattr(quality_review, "route_quality", fake)
    return calls


def _quality_run(store, actor, request="req-q", route="quality_single", model="qwen2.5:3b"):
    return store.run(
        actor,
        "quality",
        copy.deepcopy(SAMPLES["quality"]),
        request,
        model=model,
        route=route,
    )


def test_store_quality_single_and_dual_persist_route_steps_and_audit(
    tmp_path, make_actor, monkeypatch
):
    from lab.store import Store

    path = tmp_path / "lab.db"
    store = Store(path)
    actor = make_actor("operator")
    _fake_route(monkeypatch, [_gen()])
    key = _quality_run(store, actor, "single-req", "quality_single")
    row = store.get(actor, key)
    assert row["mode"] == "local_model"
    assert row["config"]["route"] == "quality_single"
    assert row["config"]["route_version"] == "3"
    assert row["config"]["max_review_rounds"] == 0
    assert row["config"]["max_model_calls"] == 1
    assert row["config"]["max_prompt_bytes"] == 20480
    assert row["output"]["review_mode"] == "single"
    assert row["output"]["facts"] == copy.deepcopy(
        row["output"]["facts"]
    )  # 类型/结构存在
    assert len(row["steps"]) == 1
    step = row["steps"][0]
    assert step["tool"] == "quality.model" and step["seq"] == 1
    assert step["args"] == SAMPLES["quality"]
    assert step["result"]["review_mode"] == "single"
    assert step["result"]["model_calls"] == 1
    assert "model_raw" not in step["result"]

    _fake_route(monkeypatch, [_gen(), _review("pass")])
    dual_key = _quality_run(store, actor, "dual-req", "quality_dual")
    dual = store.get(actor, dual_key)
    assert dual["config"]["max_review_rounds"] == 2
    assert dual["config"]["max_model_calls"] == 4
    assert dual["output"]["review_mode"] == "dual"
    assert dual["output"]["review_rounds"] == 1
    assert dual["output"]["model_calls"] == 2
    assert dual["steps"][0]["result"]["review_mode"] == "dual"

    with store.connection() as db:
        starts = [
            json.loads(r[0])
            for r in db.execute(
                "SELECT detail_json FROM audit_log WHERE action='run.start' ORDER BY id"
            )
        ]
        assert [s["route"] for s in starts] == ["quality_single", "quality_dual"]
        finishes = [
            json.loads(r[0])
            for r in db.execute(
                "SELECT detail_json FROM audit_log WHERE action='run.finish' ORDER BY id"
            )
        ]
        assert [f["route"] for f in finishes] == ["quality_single", "quality_dual"]
        assert finishes[1]["review_mode"] == "dual"
        assert finishes[1]["model_calls"] == 2
        assert finishes[1]["review_rounds"] == 1
        assert "model_raw" not in json.dumps(finishes[1])
        assert "draft" not in finishes[1]
    assert audit.verify_chain(path)["ok"] is True


def test_fixed_quality_output_steps_and_audit_unchanged(tmp_path, make_actor):
    from lab.store import Store
    from lab.scenarios import execute

    store = Store(tmp_path / "lab.db")
    actor = make_actor("operator")
    key = store.run(actor, "quality", copy.deepcopy(SAMPLES["quality"]), "fixed-q")
    row = store.get(actor, key)
    assert "route" not in row["config"]
    assert "route" not in row["output"]
    assert row["steps"][0]["tool"] == "quality"
    assert row["output"] == execute("quality", copy.deepcopy(SAMPLES["quality"]))
    with store.connection() as db:
        for action in ("run.start", "run.finish"):
            detail = json.loads(
                db.execute(
                    "SELECT detail_json FROM audit_log WHERE action=?", (action,)
                ).fetchone()[0]
            )
            assert "route" not in detail
    assert audit.verify_chain(tmp_path / "lab.db")["ok"] is True


def test_request_key_idempotent_no_second_model_call_and_cross_user_conflict(
    tmp_path, make_actor, monkeypatch
):
    from lab.store import Store

    store = Store(tmp_path / "lab.db")
    actor = make_actor("operator")
    other = make_actor("operator")
    calls = _fake_route(monkeypatch, [_gen()])
    first = _quality_run(store, actor, "same-req", "quality_single")
    second = _quality_run(store, actor, "same-req", "quality_single")
    assert second == first
    assert len(calls) == 1
    with pytest.raises(PermissionDenied):
        _quality_run(store, other, "same-req", "quality_single")
    with store.connection() as db:
        assert db.execute(
            "SELECT count(*) FROM runs WHERE request_key='same-req'"
        ).fetchone()[0] == 1
        assert db.execute(
            "SELECT count(*) FROM audit_log WHERE action='access.deny'"
        ).fetchone()[0] == 1


def test_quality_route_permissions_and_parameter_validation(
    tmp_path, make_actor, monkeypatch
):
    from lab.store import Store

    store = Store(tmp_path / "lab.db")
    operator = make_actor("operator")
    reviewer = make_actor("reviewer")
    _fake_route(monkeypatch, [])
    with pytest.raises(PermissionDenied):
        _quality_run(store, reviewer, "reviewer-req", "quality_dual")
    with pytest.raises(ValueError):
        store.run(
            operator,
            "expense",
            copy.deepcopy(SAMPLES["expense"]),
            "bad-scenario",
            route="quality_single",
        )
    with pytest.raises(ValueError):
        _quality_run(store, operator, "bad-route", "unknown_route")
    with store.connection() as db:
        assert db.execute("SELECT count(*) FROM runs").fetchone()[0] == 0
        assert db.execute(
            "SELECT count(*) FROM audit_log WHERE action='access.deny'"
        ).fetchone()[0] == 1


def test_final_transaction_failure_rolls_back_step_output_and_recover(
    tmp_path, make_actor, monkeypatch
):
    from lab.store import Store

    path = tmp_path / "lab.db"
    store = Store(path)
    actor = make_actor("operator")
    _fake_route(monkeypatch, [_gen()])
    real_append = audit.append

    def fail_finish(db, event, clock=None):
        if event.action == "run.finish" and event.detail.get("route") == "quality_single":
            raise RuntimeError("injected finish failure")
        return real_append(db, event, clock=clock)

    monkeypatch.setattr(audit, "append", fail_finish)
    with pytest.raises(RuntimeError, match="injected"):
        _quality_run(store, actor, "rollback-req", "quality_single")
    monkeypatch.setattr(audit, "append", real_append)

    reopened = Store(path)
    with reopened.connection() as db:
        row = db.execute("SELECT status,error,output_json FROM runs").fetchone()
        assert row["status"] == "interrupted"
        assert row["error"]
        assert row["output_json"] is None
        assert db.execute("SELECT count(*) FROM steps").fetchone()[0] == 0
        actions = [
            r[0] for r in db.execute("SELECT action FROM audit_log ORDER BY id")
        ]
        assert actions[-2:] == ["run.start", "system.recover"]
        assert "run.finish" not in actions
        assert actions.count("run.start") == 1
    assert audit.verify_chain(path)["ok"] is True


def test_quality_needs_input_no_model_call_with_bounded_step_trace(
    tmp_path, make_actor, monkeypatch
):
    from lab.store import Store

    store = Store(tmp_path / "lab.db")
    actor = make_actor("operator")
    calls = _fake_route(monkeypatch, [])
    key = store.run(
        actor,
        "quality",
        copy.deepcopy(SAMPLES["quality"]) | {"日志": "B16 R17 test_reconnect"},
        "needs-input-q",
        route="quality_single",
        model="qwen2.5:3b",
    )
    row = store.get(actor, key)
    assert row["status"] == "needs_input"
    assert row["output"] is None
    assert calls == []
    assert row["steps"][0]["tool"] == "quality.model"
    assert row["steps"][0]["result"]["model_calls"] == 0
    assert row["steps"][0]["result"]["fallback_reason"] == "input_invalid"
    assert row["steps"][0]["result"]["trace"]


def test_quality_generation_failure_persists_fixed_fallback_metadata(
    tmp_path, make_actor, monkeypatch
):
    from lab.store import Store

    path = tmp_path / "lab.db"
    store = Store(path)
    actor = make_actor("operator")
    _fake_route(monkeypatch, ["not-json"])
    key = _quality_run(store, actor, "fallback-req", "quality_dual")
    row = store.get(actor, key)
    assert row["status"] == "review"
    assert row["output"]["review_mode"] == "fixed"
    assert row["output"]["fallback_used"] is True
    assert row["output"]["fallback_reason"] == "invalid_schema"
    assert row["steps"][0]["result"]["review_mode"] == "fixed"
    assert len(row["output"]["model_raw"]) == 1
    assert audit.verify_chain(path)["ok"] is True


def test_legacy_run_cannot_confirm_memory(tmp_path, clock):
    from lab.auth import bootstrap_admin
    from lab.permissions import Actor
    from lab.store import Store

    path = tmp_path / "legacy.db"
    db = sqlite3.connect(path)
    try:
        db.executescript((ROOT / "docs" / "v1-storage.sql").read_text(encoding="utf-8"))
        db.execute(
            """INSERT INTO runs(id,request_key,scenario,mode,input_json,config_json,
               started_at,finished_at,status,output_json,error)
               VALUES('legacy-q','legacy-req','quality','rules',?,'{}',
               CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,'review',?,NULL)""",
            (
                json.dumps(SAMPLES["quality"], ensure_ascii=False),
                json.dumps(
                    {
                        "draft": "legacy",
                        "facts": {"counts": {"A01": 2, "A02": 1}},
                        "citations": [],
                        "warnings": [],
                    },
                    ensure_ascii=False,
                ),
            ),
        )
        db.commit()
    finally:
        db.close()
    store = Store(path)
    admin = bootstrap_admin(path, "root_admin", "Passw0rd!2026", clock=clock)
    admin_actor = Actor(
        admin["id"], admin["username"], admin["role"], admin["session_version"]
    )
    with pytest.raises(PermissionDenied):
        store.confirm_memory(
            admin_actor, "legacy-q", "unique_devices", 2, clock=clock
        )
    with store.connection() as db:
        denial = json.loads(
            db.execute(
                "SELECT detail_json FROM audit_log WHERE action='memory.deny'"
            ).fetchone()[0]
        )
        assert denial["reason"] == "legacy_forbidden"
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
