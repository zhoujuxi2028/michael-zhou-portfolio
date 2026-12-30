"""V3 收缩方案一：程序固定 8D + 模型仅填非事实措辞。"""

import copy
import json

from lab import quality_review, router
from lab.catalog import SAMPLES
from lab.scenarios import execute as fixed_execute
from rag.config import Settings


def suggestion_content(d3="隔离待复验批次", d5="根据复现结果制定措施", d7="增加同类回归"):
    return json.dumps({"D3": d3, "D5": d5, "D7": d7}, ensure_ascii=False)


def review_content(verdict="pass", target_key="", detail=""):
    return json.dumps(
        {"verdict": verdict, "target_key": target_key, "detail": detail},
        ensure_ascii=False,
    )


def scripted(responses):
    calls = []
    queue = list(responses)

    def call(messages, timeout_s):
        calls.append({"messages": messages, "timeout_s": timeout_s})
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        if callable(item):
            return item(messages, timeout_s)
        if isinstance(item, dict):
            return item
        return {"content": item, "elapsed_ms": 10, "model": "fake"}

    call.calls = calls
    return call


def _baseline():
    payload = copy.deepcopy(SAMPLES["quality"])
    return payload, fixed_execute("quality", payload)


def _route(route, call, payload=None):
    payload = copy.deepcopy(SAMPLES["quality"] if payload is None else payload)
    return quality_review.route_quality(
        payload,
        Settings(),
        "qwen2.5:3b",
        route=route,
        call_model=call,
        clock=lambda: 0,
    )


def test_single_success_keeps_program_8d_facts_and_replaces_non_fact_wording():
    payload, baseline = _baseline()
    result = _route("quality_single", scripted([suggestion_content()]), payload)
    out = result["output"]
    assert out["review_mode"] == "single"
    assert result["model_calls"] == 1 and result["fallback_used"] is False
    assert out["facts"] == baseline["facts"]
    assert out["citations"] == baseline["citations"]
    assert "D3 隔离待复验批次" in out["draft"]
    assert "D5 根据复现结果制定措施" in out["draft"]
    assert "D7 增加同类回归" in out["draft"]
    assert "D2 问题 · T17 固件升级后设备离线。B17 离线事件 3 条" in out["draft"]
    assert out["fact_snapshot"] == quality_review.fact_snapshot(payload, baseline)


def test_single_rejects_digits_identifiers_unsafe_claims_and_bad_schema():
    cases = [
        suggestion_content(d3="处理3台设备"),
        suggestion_content(d5="已确认根因是固件缺陷"),
        suggestion_content(d7="问题已关闭，无需人工签字"),
        json.dumps(
            {"D3": "a", "D5": "b", "D7": "c", "D2": "d"}, ensure_ascii=False
        ),
        json.dumps({"D3": "a", "D5": "b"}, ensure_ascii=False),
        suggestion_content(d3=""),
    ]
    for content in cases:
        result = _route("quality_single", scripted([content]))
        assert result["output"]["review_mode"] == "fixed"
        assert result["fallback_reason"] in (
            "fact_text_forbidden",
            "invalid_schema",
        )


def test_dual_pass_and_revision_repair():
    payload, baseline = _baseline()
    result = _route(
        "quality_dual",
        scripted([suggestion_content(), review_content("pass")]),
        payload,
    )
    assert result["output"]["review_mode"] == "dual"
    assert result["output"]["review_rounds"] == 1
    assert result["model_calls"] == 2

    result2 = _route(
        "quality_dual",
        scripted(
            [
                suggestion_content(),
                review_content("revise", "D5", "措辞超出证据"),
                suggestion_content(d5="先复现问题再制定修复方案"),
                review_content("pass"),
            ]
        ),
        payload,
    )
    assert result2["output"]["review_mode"] == "dual"
    assert result2["output"]["review_rounds"] == 2
    assert result2["model_calls"] == 4
    assert "D5 先复现问题再制定修复方案" in result2["output"]["draft"]
    assert result2["output"]["facts"] == baseline["facts"]


def test_dual_two_revise_rounds_falls_back_original_single():
    results = [
        suggestion_content(),
        review_content("revise", "D5", "需澄清"),
        suggestion_content(d5="先复现问题再制定修复方案"),
        review_content("revise", "D5", "仍未解决"),
    ]
    result = _route("quality_dual", scripted(results))
    assert result["output"]["review_mode"] == "single"
    assert result["fallback_reason"] == "max_review_rounds"
    assert result["model_calls"] == 4
    assert "先复现问题" not in result["output"]["draft"]


def test_generator_failure_and_prompt_limit_fall_back_fixed():
    invalid = _route("quality_dual", scripted(["not-json"]))
    assert invalid["output"]["review_mode"] == "fixed"
    assert invalid["fallback_reason"] == "invalid_schema"

    huge_payload = dict(SAMPLES["quality"]) | {"日志": "B17 " + "x" * 25000}
    called = {"n": 0}

    def call(messages, timeout_s):
        called["n"] += 1
        return {"content": suggestion_content(), "elapsed_ms": 1}

    limited = _route("quality_dual", call, huge_payload)
    assert called["n"] == 0
    assert limited["output"]["review_mode"] == "fixed"
    assert limited["fallback_reason"] == "prompt_too_large"


def test_review_failure_and_citations_revise_fall_back_single():
    single = _route(
        "quality_dual",
        scripted([suggestion_content(), router.ModelCallError("model_timeout", "超时")]),
    )
    assert single["output"]["review_mode"] == "single"
    assert single["fallback_reason"] == "model_timeout"

    call = scripted(
        [suggestion_content(), review_content("revise", "citations", "引用需核对")]
    )
    result = _route("quality_dual", call)
    assert result["output"]["review_mode"] == "single"
    assert result["fallback_reason"] == "citation_forbidden"
    assert result["model_calls"] == 2 == len(call.calls)


def test_generation_over_total_budget_discards_but_review_over_budget_falls_single():
    def slow_generate(messages, timeout_s):
        return {"content": suggestion_content(), "elapsed_ms": 300001}

    single = _route("quality_dual", slow_generate)
    assert single["output"]["review_mode"] == "fixed"
    assert single["fallback_reason"] == "model_total_timeout"

    responses = [
        {"content": suggestion_content(), "elapsed_ms": 299999},
        {"content": review_content("pass"), "elapsed_ms": 2},
    ]

    def seq(messages, timeout_s):
        return responses.pop(0)

    dual = _route("quality_dual", seq)
    assert dual["output"]["review_mode"] == "single"
    assert dual["fallback_reason"] == "model_total_timeout"
    assert dual["model_calls"] == 2


def test_single_timeout_and_response_too_large_fall_back_fixed():
    timeout = _route(
        "quality_single",
        scripted([router.ModelCallError("model_timeout", "超时")]),
    )
    assert timeout["output"]["review_mode"] == "fixed"
    assert timeout["fallback_reason"] == "model_timeout"

    too_large = _route(
        "quality_single",
        scripted([{"content": "x" * 9000, "elapsed_ms": 5, "truncated": True}]),
    )
    assert too_large["output"]["review_mode"] == "fixed"
    assert too_large["fallback_reason"] == "response_too_large"


def test_timeout_budget_and_storage_bounds():
    seen = {}

    def call(messages, timeout_s):
        seen["timeout_s"] = timeout_s
        return {"content": suggestion_content(), "elapsed_ms": 10}

    result = _route("quality_single", call)
    assert seen["timeout_s"] == 240 and result["status"] == "review"

    long_text = "待" * 120
    content = suggestion_content(d3=long_text, d5=long_text, d7=long_text)
    responses = [content, review_content("revise", "D5", "再核对")]
    responses += [content, review_content("revise", "D5", "仍未解决")]

    def repeat_call(messages, timeout_s):
        return {"content": responses.pop(0), "elapsed_ms": 10}

    out = _route("quality_dual", repeat_call)
    raw_total = sum(
        len(item.get("content", "").encode("utf-8"))
        for item in out["model_raw"]
    )
    assert raw_total <= 16384 and len(out["model_raw"]) <= 4
    assert len(out["trace"]) <= 20
    assert out["output"]["review_mode"] == "single"


def test_messages_do_not_auto_inject_old_memory():
    calls = []

    def call(messages, timeout_s):
        calls.append(messages)
        if len(calls) == 1:
            return {"content": suggestion_content(), "elapsed_ms": 1}
        return {"content": review_content("pass"), "elapsed_ms": 1}

    result = _route("quality_dual", call)
    assert result["output"]["review_mode"] == "dual"
    rendered = json.dumps(calls, ensure_ascii=False)
    assert "old-memory-should-not-be-auto-injected" not in rendered
    assert "memories" not in rendered.lower()
