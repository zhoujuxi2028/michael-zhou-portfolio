"""V2 B1 工具注册表、严格计划校验、超时执行与事实渲染单测。"""

from __future__ import annotations

import json
import time
from decimal import Decimal

import pytest

from lab import scenarios
from lab.tools import (
    MAX_RESPONSE_BYTES,
    SCHEMAS,
    TOOL_FUNCS,
    ToolError,
    ToolTimeout,
    ToolValidationError,
    calculate_reimbursement,
    execute_tool,
    parse_plan,
    render_expense,
    validate_value,
)


def _plan(*calls):
    return json.dumps({"tool_calls": list(calls)}, ensure_ascii=False)


def _call(city="上海", role="普通员工", amounts=(600, 400), **extra):
    arguments = {"city": city, "role": role, "nightly_amounts": list(amounts)}
    arguments.update(extra)
    return {"name": "calculate_reimbursement", "arguments": arguments}


def _assert_code(raw, code, **kwargs):
    with pytest.raises(ToolValidationError) as exc:
        parse_plan(raw, **kwargs)
    assert exc.value.code == code
    assert exc.value.path.startswith("$")
    return exc.value


def test_schema_has_description_and_valid_plan_parses():
    assert "description" in SCHEMAS["calculate_reimbursement"]
    calls = parse_plan(_plan(_call()))
    assert calls == [
        {
            "name": "calculate_reimbursement",
            "arguments": {
                "city": "上海",
                "role": "普通员工",
                "nightly_amounts": [600, 400],
            },
        }
    ]


def test_parse_plan_strips_single_code_fence():
    raw = "```json\n" + _plan(_call()) + "\n```"
    assert len(parse_plan(raw)) == 1


@pytest.mark.parametrize(
    "raw",
    [
        "好的，我来帮您查询上海住宿标准。",
        "",
        "   ",
        '{"tool_calls":[{"name":"calculate_reimbursement","arguments":{"city":"上海","role":"普通员工","nightly_amounts":[NaN]}}]}',
        '{"tool_calls":[{"name":"calculate_reimbursement","arguments":{"city":"上海","role":"普通员工","nightly_amounts":[Infinity]}}]}',
        '{"tool_calls":[{"name":"calculate_reimbursement","arguments":{"city":"上海","role":"普通员工","nightly_amounts":[-Infinity]}}]}',
    ],
)
def test_non_json_and_non_finite_constants(raw):
    _assert_code(raw, "non_json")


@pytest.mark.parametrize(
    "raw",
    [
        "[]",
        '{"tool_calls":[],"extra":1}',
        '{"calls":[]}',
        '{"tool_calls":{}}',
        '{"tool_calls":["not-object"]}',
        '{"tool_calls":[{"name":"calculate_reimbursement","arguments":{},"extra":1}]}',
        '{"tool_calls":[{"name":"calculate_reimbursement"}]}',
    ],
)
def test_invalid_format(raw):
    _assert_code(raw, "invalid_format")


def test_unknown_tool_including_lookup_travel_policy():
    _assert_code(_plan({"name": "delete_records", "arguments": {}}), "unknown_tool")
    exc = _assert_code(
        _plan({"name": "lookup_travel_policy", "arguments": {"city": "上海", "role": "普通员工"}}),
        "unknown_tool",
    )
    assert "$.tool_calls[0]" == exc.path


def test_missing_and_extra_and_type_arguments():
    missing = {"name": "calculate_reimbursement", "arguments": {"city": "上海", "role": "普通员工"}}
    exc = _assert_code(_plan(missing), "missing_argument")
    assert exc.path.endswith("nightly_amounts")

    _assert_code(_plan(_call(admin=True)), "extra_argument")
    _assert_code(
        _plan({"name": "calculate_reimbursement", "arguments": {"city": "上海", "role": "普通员工", "nightly_amounts": "600,400"}}),
        "invalid_type",
    )
    _assert_code(_plan(_call(amounts=(True,))), "invalid_type")
    _assert_code(_plan(_call(city=123)), "invalid_type")
    _assert_code(_plan({"name": "calculate_reimbursement", "arguments": []}), "invalid_type")


def test_enum_range_decimal_length_failures():
    _assert_code(_plan(_call(city="火星")), "enum_violation")
    _assert_code(_plan(_call(amounts=(-1,))), "range_violation")
    _assert_code(_plan(_call(amounts=(1000000,))), "range_violation")
    _assert_code(_plan(_call(amounts=(150.256,))), "decimal_places")
    _assert_code(_plan(_call(amounts=())), "length_violation")
    _assert_code(_plan(_call(amounts=[100] * 31)), "length_violation")
    with pytest.raises(ToolValidationError) as exc:
        validate_value(float("inf"), {"type": "number", "minimum": 0, "maximum": 10})
    assert exc.value.code == "range_violation"
    with pytest.raises(ToolValidationError) as exc:
        validate_value(float("nan"), {"type": "number", "minimum": 0, "maximum": 10})
    assert exc.value.code == "range_violation"


def test_empty_max_steps_loop_repeated_and_response_size():
    _assert_code(_plan(), "empty_tool_calls")
    four = [_call(amounts=(i,)) for i in range(1, 5)]
    _assert_code(_plan(*four), "max_steps_exceeded")
    _assert_code(_plan(_call(), _call()), "loop_detected")
    _assert_code(_plan(_call(amounts=(600, 400)), _call(amounts=(500, 400))), "repeated_tool")
    oversized = "a" * (MAX_RESPONSE_BYTES + 1)
    _assert_code(oversized, "response_too_large")
    _assert_code(oversized.encode("utf-8"), "response_too_large")
    multibyte = "你" * (MAX_RESPONSE_BYTES // 3 + 2)
    _assert_code(multibyte, "response_too_large")


def test_tool_registry_immutable_and_whitelist_cannot_expand():
    with pytest.raises(TypeError):
        TOOL_FUNCS["evil"] = lambda **kwargs: {}
    with pytest.raises(ToolValidationError) as exc:
        execute_tool("evil", {}, funcs={"evil": lambda **kwargs: {"ok": True}})
    assert exc.value.code == "unknown_tool"
    with pytest.raises(ToolValidationError) as exc:
        execute_tool("lookup_travel_policy", {"city": "上海", "role": "普通员工"})
    assert exc.value.code == "unknown_tool"


def test_execute_tool_normal_and_injected_funcs():
    executed = execute_tool("calculate_reimbursement", {"city": "上海", "role": "普通员工", "nightly_amounts": [600, 400]})
    assert executed["name"] == "calculate_reimbursement"
    assert executed["result"]["approved"] == "900"
    assert isinstance(executed["elapsed_ms"], int) and executed["elapsed_ms"] >= 0
    fake = execute_tool(
        "calculate_reimbursement",
        {"city": "上海", "role": "普通员工", "nightly_amounts": [600, 400]},
        funcs={"calculate_reimbursement": lambda **kwargs: {"fake": True}},
    )
    assert fake["result"] == {"fake": True}


def test_execute_tool_timeout_is_non_blocking_and_error_wrapped():
    def slow(**kwargs):
        time.sleep(5)
        return {"ok": True}

    started = time.monotonic()
    with pytest.raises(ToolTimeout):
        execute_tool(
            "calculate_reimbursement",
            {"city": "上海", "role": "普通员工", "nightly_amounts": [600, 400]},
            timeout_ms=50,
            funcs={"calculate_reimbursement": slow},
        )
    assert time.monotonic() - started < 0.5

    def broken(**kwargs):
        raise ValueError("制度条款已变动或不完整，请复核")

    with pytest.raises(ToolError) as exc:
        execute_tool(
            "calculate_reimbursement",
            {"city": "上海", "role": "普通员工", "nightly_amounts": [600, 400]},
            funcs={"calculate_reimbursement": broken},
        )
    assert "制度条款" in str(exc.value)


def test_decimal_normalization_and_precision_difference():
    first = calculate_reimbursement("上海", "普通员工", [600, 400])
    second = calculate_reimbursement("上海", "普通员工", [600.0, 400.0])
    assert first["approved"] == second["approved"] == "900"
    assert first["excess"] == second["excess"] == "100"
    assert first["total"] == second["total"] == "1000"
    exact = calculate_reimbursement("上海", "普通员工", [150.25])
    assert exact["approved"] == "150.25"
    assert exact["excess"] == "0"
    assert exact["total"] == "150.25"
    fixed = scenarios.execute("expense", {"城市": "上海", "职级": "普通员工", "逐夜金额": "600,400"})
    rendered = render_expense([{"name": "calculate_reimbursement", "result": first}])
    assert rendered["facts"] == fixed["facts"]
    assert rendered["draft"] == fixed["draft"]
    assert rendered["citations"] == fixed["citations"]
    trailing = calculate_reimbursement("上海", "普通员工", [Decimal("600.00"), Decimal("400.00")])
    assert trailing["approved"] == "900"
    fixed_trailing = scenarios.execute("expense", {"城市": "上海", "职级": "普通员工", "逐夜金额": "600.00,400.00"})
    rendered_trailing = render_expense([{"name": "calculate_reimbursement", "result": trailing}])
    assert rendered_trailing["facts"] != fixed_trailing["facts"]
    assert rendered_trailing["draft"] == fixed_trailing["draft"]


def test_render_expense_missing_or_incomplete_returns_none():
    assert render_expense([]) is None
    assert render_expense([{"name": "lookup_travel_policy", "result": {"cap": 500}}]) is None
    assert render_expense([{"name": "calculate_reimbursement", "result": {}}]) is None
    assert render_expense([{"name": "calculate_reimbursement", "result": {"cap": 500, "approved": "900"}}]) is None
