"""V2 B2 Store/Audit 集成测试：工具路由落库、事务回滚、权限与旧库兼容。"""

from __future__ import annotations

import json
import sqlite3

import pytest

from lab import audit, auth, router
from lab.audit import AuditEvent
from lab.catalog import SAMPLES
from lab.permissions import Actor, NotFound, PermissionDenied
from lab.scenarios import execute as fixed_execute
from lab.store import Store
from lab.tools import ToolTimeout
from rag.config import Settings

PASSWORD = "Passw0rd!2026"
NORMAL = {"城市": "上海", "职级": "普通员工", "逐夜金额": "600,400"}
INVALID = {"城市": "火星", "职级": "普通员工", "逐夜金额": "600,400"}


@pytest.fixture
def store(v2_path):
    return Store(v2_path)


class FakeLocalModel:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = 0

    def __call__(self, messages, settings, model, *, format_json=True):
        self.calls += 1
        item = self.outputs.pop(0)
        if isinstance(item, Exception):
            raise item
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


def _audit_actions(store, admin_actor):
    return [item["action"] for item in store.audit_entries(admin_actor)]


def _events(store, admin_actor, action):
    return [
        item
        for item in store.audit_entries(admin_actor)
        if item["action"] == action
    ]


def test_audit_actions_include_tool_events():
    for action in ("tool.select", "tool.result", "tool.deny"):
        assert action in audit.ACTIONS


def test_tool_route_success_persists_config_steps_output_and_audit(
    store, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")
    fake = FakeLocalModel([_plan()])
    monkeypatch.setattr(router, "call_local_model", fake)
    key = store.run(
        op,
        "expense",
        NORMAL,
        "req-tool-success",
        model="qwen2.5:7b",
        route="tool_route",
    )
    row = store.get(op, key)
    fixed = fixed_execute("expense", NORMAL)
    assert row["mode"] == "local_model"
    assert row["config"]["route"] == "tool_route"
    assert row["config"]["route_version"] == "2"
    assert row["config"]["model"] == "qwen2.5:7b"
    assert row["config"]["temperature"] == 0.2
    assert row["config"]["format_json"] is True
    assert row["config"]["max_steps"] == 3
    assert row["config"]["max_model_calls"] == 2
    assert row["config"]["tool_timeout_ms"] == 3000
    assert row["config"]["max_response_bytes"] == 8192
    assert row["config"]["sources"] == []
    output = row["output"]
    assert output["route"] == "tool_route"
    assert output["route_version"] == "2"
    assert output["fallback_used"] is False
    assert output["fallback_reason"] is None
    assert output["model_calls"] == 1
    assert len(output["tool_calls"]) == 1
    assert output["tool_calls"][0]["status"] == "ok"
    assert len(output["tool_result"]) == 1
    assert output["facts"] == fixed["facts"]
    assert output["draft"] == fixed["draft"]
    assert output["citations"] == fixed["citations"]
    assert output["warnings"] == []
    assert output["trace"][-1]["event"] == "run.finish"
    assert len(output["model_raw"]) == 1
    assert len(row["steps"]) == 1
    step = row["steps"][0]
    assert step["seq"] == 1
    assert step["tool"] == "tool.calculate_reimbursement"
    assert step["args"] == {
        "city": "上海",
        "role": "普通员工",
        "nightly_amounts": [600, 400],
    }
    assert step["result"]["approved"] == "900"
    assert step["result"]["excess"] == "100"
    assert step["result"]["cap"] == 500
    assert isinstance(step["elapsed_ms"], int) and step["elapsed_ms"] >= 0

    entries = [
        item
        for item in store.audit_entries(admin_actor)
        if item["action"] in ("run.start", "tool.select", "tool.result", "run.finish")
    ]
    actions = [item["action"] for item in entries]
    assert actions == ["run.start", "tool.select", "tool.result", "run.finish"]
    start = entries[0]["detail"]
    assert start["route"] == "tool_route"
    assert start["mode"] == "local_model"
    select = entries[1]["detail"]
    assert select["run_id"] == key
    assert select["step"] == 1
    assert select["name"] == "calculate_reimbursement"
    assert select["call_count"] == 1
    assert select["model_calls"] == 1
    assert select["arguments"]["city"] == "上海"
    result = entries[2]["detail"]
    assert result["ok"] is True
    assert result["facts_summary"] == {"cap": 500, "approved": "900", "excess": "100"}
    finish = entries[3]["detail"]
    assert finish["route"] == "tool_route"
    assert finish["fallback_used"] is False
    assert finish["fallback_reason"] is None
    assert finish["tool_call_count"] == 1
    assert finish["model_calls"] == 1
    assert isinstance(finish["elapsed_ms"], int)
    assert store.verify_audit(admin_actor) == {
        "ok": True,
        "first_bad_id": None,
        "reason": "ok",
    }


def test_tool_route_default_model_and_request_idempotency(
    store, make_actor, monkeypatch
):
    op = make_actor("operator")
    monkeypatch.setattr(
        router, "call_local_model", FakeLocalModel([_plan()])
    )
    first = store.run(op, "expense", NORMAL, "req-idem", route="tool_route")
    row = store.get(op, first)
    assert row["config"]["model"] == Settings().chat_model
    again = store.run(op, "expense", NORMAL, "req-idem", route="tool_route")
    assert again == first
    assert len(store.history(op)) == 1
    assert [
        e["action"]
        for e in store.audit_entries(op)
        if e["action"].startswith(("run.", "tool."))
    ] == [
        "run.start",
        "tool.select",
        "tool.result",
        "run.finish",
    ]


def test_invalid_route_and_non_expense_raise_without_writes(
    store, admin_actor
):
    before = len(store.audit_entries(admin_actor))
    with pytest.raises(ValueError):
        store.run(admin_actor, "expense", NORMAL, "req-bad-route", route="other")
    with pytest.raises(ValueError):
        store.run(
            admin_actor,
            "qa",
            SAMPLES["qa"],
            "req-bad-scenario",
            route="tool_route",
        )
    assert len(store.audit_entries(admin_actor)) == before
    assert store.history(admin_actor) == []


def test_plan_validation_fallback_writes_route_plan_and_independent_deny(
    store, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")
    fake = FakeLocalModel(["bad", "still bad"])
    monkeypatch.setattr(router, "call_local_model", fake)
    key = store.run(op, "expense", NORMAL, "req-plan-fail", route="tool_route")
    row = store.get(admin_actor, key)
    fixed = fixed_execute("expense", NORMAL)
    assert row["status"] == "review"
    assert row["output"]["fallback_used"] is True
    assert row["output"]["fallback_reason"] == "non_json"
    assert row["output"]["facts"] == fixed["facts"]
    assert row["output"]["warnings"]
    assert len(row["steps"]) == 1
    step = row["steps"][0]
    assert step["tool"] == "route.plan"
    assert step["args"] == NORMAL
    assert step["result"]["validation_error"]["code"] == "non_json"
    assert step["result"]["fallback_reason"] == "non_json"
    assert step["result"]["warnings"] == row["output"]["warnings"]
    assert all(item["tool"] != "route.trace" for item in row["steps"])
    entries = [
        item
        for item in store.audit_entries(admin_actor)
        if item["action"].startswith(("run.", "tool."))
    ]
    assert [item["action"] for item in entries] == [
        "run.start",
        "tool.deny",
        "run.finish",
    ]
    deny = entries[1]
    assert deny["outcome"] == "deny"
    assert deny["detail"]["error_code"] == "non_json"
    assert deny["detail"]["path"] == "$"
    assert deny["detail"]["call_count"] == 0
    assert deny["detail"]["model_calls"] == 2
    assert deny["detail"]["fallback_reason"] == "non_json"
    assert entries[2]["detail"]["fallback_used"] is True
    assert entries[2]["detail"]["fallback_reason"] == "non_json"
    assert store.verify_audit(admin_actor)["ok"] is True


def test_empty_tool_calls_has_no_tool_deny_audit(
    store, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")
    monkeypatch.setattr(
        router,
        "call_local_model",
        FakeLocalModel([{"tool_calls": []}]),
    )
    key = store.run(op, "expense", NORMAL, "req-empty-plan", route="tool_route")
    row = store.get(admin_actor, key)
    assert row["output"]["fallback_used"] is True
    assert row["output"]["fallback_reason"] == "empty_tool_calls"
    step = row["steps"][0]
    assert step["tool"] == "route.plan"
    assert step["result"]["validation_error"] is None
    assert step["result"]["fallback_reason"] == "empty_tool_calls"
    actions = [
        a
        for a in _audit_actions(store, admin_actor)
        if a.startswith(("run.", "tool."))
    ]
    assert "tool.deny" not in actions
    assert actions == ["run.start", "run.finish"]


def test_input_invalid_needs_input_writes_route_trace_step_and_no_output(
    store, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")
    fake = FakeLocalModel([_plan()])
    monkeypatch.setattr(router, "call_local_model", fake)
    key = store.run(op, "expense", INVALID, "req-input-invalid", route="tool_route")
    assert fake.calls == 0
    row = store.get(admin_actor, key)
    assert row["status"] == "needs_input"
    assert row["output"] is None
    assert row["error"]
    assert len(row["steps"]) == 1
    step = row["steps"][0]
    assert step["tool"] == "route.trace"
    assert step["args"] == INVALID
    payload = step["result"]
    assert payload["route"] == "tool_route"
    assert payload["route_version"] == "2"
    assert payload["status"] == "needs_input"
    assert payload["error"]
    assert payload["fallback_used"] is True
    assert payload["fallback_reason"] == "input_invalid"
    assert payload["warnings"]
    assert payload["validation_error"]["code"] == "input_invalid"
    assert payload["model_calls"] == 0
    assert payload["tool_calls"] == []
    assert payload["tool_result"] == []
    assert payload["model_raw"] == []
    assert payload["trace"][-1]["event"] == "run.finish"
    assert isinstance(payload["elapsed_ms"], int) and payload["elapsed_ms"] >= 0
    entries = [
        item
        for item in store.audit_entries(admin_actor)
        if item["action"].startswith(("run.", "tool."))
    ]
    assert [item["action"] for item in entries] == [
        "run.start",
        "tool.deny",
        "run.finish",
    ]
    assert entries[1]["outcome"] == "deny"
    assert entries[1]["detail"]["error_code"] == "input_invalid"
    assert entries[1]["detail"]["call_count"] == 0
    assert entries[1]["detail"]["model_calls"] == 0
    assert entries[2]["detail"]["fallback_used"] is True
    assert entries[2]["detail"]["fallback_reason"] == "input_invalid"
    assert store.verify_audit(admin_actor)["ok"] is True


def test_tool_timeout_writes_failed_tool_step_and_deny(
    store, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")
    monkeypatch.setattr(
        router, "call_local_model", FakeLocalModel([_plan()])
    )
    monkeypatch.setattr(
        router,
        "execute_tool",
        lambda *args, **kwargs: (_ for _ in ()).throw(ToolTimeout("工具超时")),
    )
    key = store.run(op, "expense", NORMAL, "req-tool-timeout", route="tool_route")
    row = store.get(admin_actor, key)
    assert row["status"] == "review"
    assert row["output"]["fallback_reason"] == "tool_timeout"
    assert len(row["steps"]) == 1
    step = row["steps"][0]
    assert step["tool"] == "tool.calculate_reimbursement"
    assert step["result"]["error_code"] == "tool_timeout"
    assert step["result"]["message"]
    actions = [
        a
        for a in _audit_actions(store, admin_actor)
        if a.startswith(("run.", "tool."))
    ]
    assert actions == ["run.start", "tool.deny", "run.finish"]
    assert "tool.select" not in actions and "tool.result" not in actions
    assert _events(store, admin_actor, "tool.deny")[0]["detail"]["error_code"] == "tool_timeout"
    assert store.verify_audit(admin_actor)["ok"] is True


def test_inconsistent_facts_keeps_success_tool_rows_and_deny(
    store, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")
    monkeypatch.setattr(
        router,
        "call_local_model",
        FakeLocalModel([_plan(amounts=(6000, 400))]),
    )
    key = store.run(op, "expense", NORMAL, "req-inconsistent", route="tool_route")
    row = store.get(admin_actor, key)
    assert row["output"]["fallback_used"] is True
    assert row["output"]["fallback_reason"] == "inconsistent_facts"
    assert row["output"]["facts"] == fixed_execute("expense", NORMAL)["facts"]
    assert row["steps"][0]["tool"] == "tool.calculate_reimbursement"
    actions = [
        a
        for a in _audit_actions(store, admin_actor)
        if a.startswith(("run.", "tool."))
    ]
    assert actions == [
        "run.start",
        "tool.deny",
        "tool.select",
        "tool.result",
        "run.finish",
    ]
    assert _events(store, admin_actor, "tool.deny")[0]["detail"]["error_code"] == "inconsistent_facts"


def test_tool_failure_with_output_none_writes_tool_row_then_route_trace(
    store, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")
    crafted = {
        "route": "tool_route",
        "status": "failed",
        "output": None,
        "error": "fixed failed",
        "fallback_used": True,
        "fallback_reason": "tool_timeout",
        "model_calls": 1,
        "tool_calls": [
            {
                "step": 1,
                "name": "calculate_reimbursement",
                "arguments": {
                    "city": "上海",
                    "role": "普通员工",
                    "nightly_amounts": [600, 400],
                },
                "status": "error",
                "error_code": "tool_timeout",
                "elapsed_ms": 7,
            }
        ],
        "tool_result": [],
        "trace": [
            {"event": "route.start", "scenario": "expense"},
            {
                "event": "tool.error",
                "step": 1,
                "name": "calculate_reimbursement",
                "error_code": "tool_timeout",
                "message": "工具超时",
            },
            {"event": "tool.deny", "error_code": "tool_timeout", "path": "$.tool_calls[0]", "message": "工具超时"},
            {"event": "route.fallback", "reason_code": "tool_timeout", "reason": "工具超时", "to": "fixed_flow"},
        ],
        "model_raw": [],
        "elapsed_ms": 11,
        "deny_info": {
            "error_code": "tool_timeout",
            "path": "$.tool_calls[0]",
            "fallback_reason": "tool_timeout",
        },
    }
    monkeypatch.setattr(router, "route_expense", lambda *args, **kwargs: crafted)
    key = store.run(op, "expense", NORMAL, "req-tool-none", route="tool_route")
    row = store.get(admin_actor, key)
    assert row["status"] == "failed"
    assert row["output"] is None
    assert len(row["steps"]) == 2
    assert row["steps"][0]["tool"] == "tool.calculate_reimbursement"
    assert row["steps"][0]["result"] == {
        "error_code": "tool_timeout",
        "message": "工具超时",
    }
    assert row["steps"][1]["tool"] == "route.trace"
    assert row["steps"][1]["seq"] == 2
    assert row["steps"][1]["args"] == NORMAL
    trace_payload = row["steps"][1]["result"]
    assert trace_payload["status"] == "failed"
    assert trace_payload["tool_calls"][0]["status"] == "error"
    assert trace_payload["trace"][-1]["event"] == "run.finish"
    assert row["steps"][0]["seq"] == 1


def test_route_trace_fields_are_bounded(store, admin_actor, make_actor, monkeypatch):
    op = make_actor("operator")
    crafted = {
        "route": "tool_route",
        "status": "needs_input",
        "output": None,
        "error": "x" * 400,
        "fallback_used": True,
        "fallback_reason": "non_json",
        "model_calls": 2,
        "tool_calls": [{"step": i} for i in range(1, 5)],
        "tool_result": [{"i": i} for i in range(5)],
        "trace": [
            {"event": "model.call", "attempt": 1, "message": "m" * 400}
            for _ in range(25)
        ],
        "model_raw": [
            {"attempt": i, "content": "c" * 8192} for i in range(1, 4)
        ],
        "elapsed_ms": 50,
        "deny_info": {"error_code": "non_json", "path": "$", "fallback_reason": "non_json"},
    }
    monkeypatch.setattr(router, "route_expense", lambda *args, **kwargs: crafted)
    key = store.run(op, "expense", NORMAL, "req-bounded", route="tool_route")
    row = store.get(admin_actor, key)
    payload = row["steps"][-1]["result"]
    assert len(payload["error"]) == 300
    assert len(payload["tool_calls"]) == 3
    assert len(payload["tool_result"]) == 3
    assert len(payload["trace"]) <= 20
    assert payload["trace"][-1]["event"] == "run.finish"
    assert len(payload["model_raw"]) == 2
    assert len(payload["trace"][0]["message"]) == 300
    encoded = json.dumps(payload, ensure_ascii=False)
    assert len(encoded.encode("utf-8")) <= 32768


def test_final_transaction_rollback_success_keeps_only_run_start(
    store, v2_path, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")
    monkeypatch.setattr(
        router, "call_local_model", FakeLocalModel([_plan()])
    )
    real_append = audit.append

    def fail_finish(db, event, clock=None):
        if event.action == "run.finish":
            raise RuntimeError("audit finish fail")
        return real_append(db, event, clock=clock)

    monkeypatch.setattr(audit, "append", fail_finish)
    with pytest.raises(RuntimeError, match="audit finish fail"):
        store.run(op, "expense", NORMAL, "req-final-fail-success", route="tool_route")
    monkeypatch.setattr(audit, "append", real_append)
    history = store.history(admin_actor)
    assert len(history) == 1 and history[0]["status"] == "running"
    run_id = history[0]["id"]
    with store.connection() as db:
        row = db.execute(
            "SELECT status,output_json FROM runs WHERE id=?", (run_id,)
        ).fetchone()
        assert row["status"] == "running" and row["output_json"] is None
        assert (
            db.execute("SELECT count(*) FROM steps WHERE run_id=?", (run_id,)).fetchone()[0]
            == 0
        )
        actions = [
            r[0]
            for r in db.execute(
                "SELECT action FROM audit_log ORDER BY id"
            ).fetchall()
            if r[0].startswith(("run.", "tool."))
        ]
        assert actions == ["run.start"]
    reopened = Store(v2_path)
    recovered = reopened.get(admin_actor, run_id)
    assert recovered["status"] == "interrupted"
    assert recovered["error"] == "上次执行中断"
    assert reopened.verify_audit(admin_actor)["ok"] is True
    assert _audit_actions(reopened, admin_actor)[-1] == "system.recover"


def test_final_transaction_rollback_deny_keeps_independent_tool_deny(
    store, v2_path, admin_actor, make_actor, monkeypatch
):
    op = make_actor("operator")
    real_append = audit.append

    def fail_finish(db, event, clock=None):
        if event.action == "run.finish":
            raise RuntimeError("audit finish fail")
        return real_append(db, event, clock=clock)

    monkeypatch.setattr(audit, "append", fail_finish)
    with pytest.raises(RuntimeError, match="audit finish fail"):
        store.run(op, "expense", INVALID, "req-final-fail-deny", route="tool_route")
    monkeypatch.setattr(audit, "append", real_append)
    history = store.history(admin_actor)
    assert len(history) == 1 and history[0]["status"] == "running"
    run_id = history[0]["id"]
    with store.connection() as db:
        actions = [
            (r[0], r[1])
            for r in db.execute(
                "SELECT action,outcome FROM audit_log ORDER BY id"
            ).fetchall()
            if r[0].startswith(("run.", "tool."))
        ]
        assert actions == [("run.start", "allow"), ("tool.deny", "deny")]
        assert (
            db.execute("SELECT count(*) FROM steps WHERE run_id=?", (run_id,)).fetchone()[0]
            == 0
        )
    reopened = Store(v2_path)
    assert reopened.get(admin_actor, run_id)["status"] == "interrupted"
    assert [
        a
        for a in _audit_actions(reopened, admin_actor)
        if a.startswith(("run.", "tool.", "system."))
    ] == [
        "run.start",
        "tool.deny",
        "system.recover",
    ]
    assert reopened.verify_audit(admin_actor)["ok"] is True


@pytest.mark.parametrize("action", ["tool.select", "tool.result", "tool.deny"])
def test_tool_audit_records_tamper_detection(
    store, v2_path, admin_actor, make_actor, monkeypatch, action
):
    op = make_actor("operator")
    if action == "tool.deny":
        key = store.run(op, "expense", INVALID, f"req-tamper-{action}", route="tool_route")
    else:
        monkeypatch.setattr(
            router, "call_local_model", FakeLocalModel([_plan()])
        )
        key = store.run(op, "expense", NORMAL, f"req-tamper-{action}", route="tool_route")
    assert key
    with store.connection() as db:
        row = db.execute(
            "SELECT id,detail_json FROM audit_log WHERE action=? ORDER BY id LIMIT 1",
            (action,),
        ).fetchone()
        assert row is not None
        target_id = row["id"]
        for statement in (
            "UPDATE audit_log SET detail_json='{\"tampered\":true}' WHERE id=?",
            "DELETE FROM audit_log WHERE id=?",
        ):
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(statement, (target_id,))
        db.execute("DROP TRIGGER audit_no_update")
        db.execute(
            "UPDATE audit_log SET detail_json=? WHERE id=?",
            ('{"tampered":true}', target_id),
        )
        db.commit()
    result = audit.verify_chain(v2_path)
    assert result["ok"] is False
    assert result["first_bad_id"] == target_id
    assert "entry_hash" in result["reason"]


def test_permissions_reviewer_and_operator_isolation_for_tool_route(
    store, admin_actor, make_actor, monkeypatch
):
    reviewer = make_actor("reviewer")
    with pytest.raises(PermissionDenied):
        store.run(
            reviewer, "expense", NORMAL, "req-rev-tool", route="tool_route"
        )
    assert store.history(admin_actor) == []
    denies = [
        e for e in store.audit_entries(admin_actor) if e["action"] == "access.deny"
    ]
    assert denies and denies[-1]["detail"]["reason"] == "forbidden"
    assert denies[-1]["detail"]["attempted_action"] == "run.execute"

    op_a = make_actor("operator")
    op_b = make_actor("operator")
    monkeypatch.setattr(
        router, "call_local_model", FakeLocalModel([_plan(), _plan()])
    )
    run_a = store.run(op_a, "expense", NORMAL, "req-a-tool", route="tool_route")
    with pytest.raises(PermissionDenied):
        store.run(op_b, "expense", NORMAL, "req-a-tool", route="tool_route")
    denies = [
        e
        for e in store.audit_entries(admin_actor)
        if e["action"] == "access.deny"
        and e["detail"].get("reason") == "request_key_conflict"
    ]
    assert denies

    with pytest.raises(NotFound):
        store.get(op_b, run_a)
    with pytest.raises(NotFound):
        store.log_export(op_b, run_a, "json")
    with pytest.raises(NotFound):
        store.revise(op_b, run_a, "edit", "draft", "note")
    with pytest.raises(NotFound):
        store.get(admin_actor, "missing-tool-run")

    assert store.get(admin_actor, run_a)["id"] == run_a
    retried = store.run(
        admin_actor,
        "expense",
        NORMAL,
        "req-admin-retry-tool",
        parent=run_a,
        route="tool_route",
    )
    assert retried != run_a
    assert store.get(admin_actor, retried)["parent_id"] == run_a
    assert store.verify_audit(admin_actor)["ok"] is True


def test_fixed_flow_output_steps_and_audit_unchanged(
    store, admin_actor, make_actor
):
    op = make_actor("operator")
    key = store.run(op, "expense", NORMAL, "req-fixed-unchanged")
    row = store.get(admin_actor, key)
    assert row["mode"] == "rules"
    assert "route" not in row["config"]
    assert "route" not in row["output"]
    assert row["output"] == fixed_execute("expense", NORMAL)
    assert row["steps"][0]["tool"] == "expense"
    entries = [
        item
        for item in store.audit_entries(admin_actor)
        if item["action"] in ("run.start", "run.finish")
    ]
    assert set(entries[0]["detail"]) == {
        "run_id",
        "scenario",
        "parent_id",
        "mode",
    }
    assert set(entries[-1]["detail"]) == {
        "run_id",
        "status",
        "error",
        "citations",
    }
    assert row["output"]["warnings"] == []


def test_old_v2_library_compatibility_and_unknown_version(
    v2_path, admin_actor, make_actor
):
    store = Store(v2_path)
    op = make_actor("operator")
    run_id = store.run(op, "qa", SAMPLES["qa"], "req-old-v2")
    before_audit = store.audit_entries(admin_actor)
    with store.connection() as db:
        runs_before = [
            tuple(r) for r in db.execute("SELECT * FROM runs ORDER BY id")
        ]
        steps_before = [
            tuple(r)
            for r in db.execute("SELECT * FROM steps ORDER BY run_id,seq")
        ]
    reopened = Store(v2_path)
    assert reopened.audit_entries(admin_actor) == before_audit
    with reopened.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        assert [tuple(r) for r in db.execute("SELECT * FROM runs ORDER BY id")] == runs_before
        assert [
            tuple(r)
            for r in db.execute("SELECT * FROM steps ORDER BY run_id,seq")
        ] == steps_before
    assert reopened.verify_audit(admin_actor)["ok"] is True

    with reopened.connection() as db:
        db.execute(
            """INSERT INTO runs
               (id,request_key,parent_id,scenario,mode,input_json,config_json,
                started_at,finished_at,status,output_json,error,owner_id)
               VALUES('legacy-running','req-running',NULL,'qa','rules','{}','{}',
                      '2026-01-01 00:00:00',NULL,'running',NULL,NULL,?)""",
            (admin_actor.id,),
        )
        db.commit()
    recovered = Store(v2_path)
    row = recovered.get(admin_actor, "legacy-running")
    assert row["status"] == "interrupted"
    assert row["error"] == "上次执行中断"
    actions = _audit_actions(recovered, admin_actor)
    assert actions.count("system.recover") == 1
    Store(v2_path)
    assert _audit_actions(recovered, admin_actor).count("system.recover") == 1
    assert recovered.verify_audit(admin_actor)["ok"] is True

    with recovered.connection() as db:
        db.execute("PRAGMA user_version = 99")
        db.commit()
        audit_count = db.execute("SELECT count(*) FROM audit_log").fetchone()[0]
    with pytest.raises(ValueError):
        Store(v2_path)
    with sqlite3.connect(v2_path) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 99
        assert db.execute("SELECT count(*) FROM audit_log").fetchone()[0] == audit_count
