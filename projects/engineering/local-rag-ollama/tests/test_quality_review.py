"""V3 8D 单角色/双角色状态机、事实守卫与回退边界。"""

import copy
import json

import pytest

from lab import quality_review, router
from lab.catalog import SAMPLES
from lab.scenarios import execute as fixed_execute
from rag.config import Settings

FACT_KEYS = [
    "batch",
    "offline_events",
    "unique_devices",
    "device_counts",
    "root_cause_status",
]


def generator_content(missing=None):
    sections = {
        "D1": "负责部门待指定",
        "D2": "批次{{batch}}，离线{{offline_events}}条，去重{{unique_devices}}台，设备{{device_counts}}，现象{{phenomenon}}，日志{{log_text}}",
        "D3": "临时隔离受影响设备",
        "D4": "根因{{root_cause_status}}",
        "D5": "根据复现结果制定措施",
        "D6": "对照升级前后逐台回归",
        "D7": "增加同类回归",
        "D8": "等待人工签字",
    }
    keys = list(FACT_KEYS)
    if missing:
        keys.remove(missing)
        key_map = {
            "unique_devices": "{{unique_devices}}",
            "offline_events": "{{offline_events}}",
            "batch": "{{batch}}",
            "device_counts": "{{device_counts}}",
            "root_cause_status": "{{root_cause_status}}",
        }
        for name in list(sections):
            if missing in ("batch", "offline_events", "unique_devices", "device_counts") and name == "D2":
                sections[name] = sections[name].replace(key_map[missing], "")
            if missing == "root_cause_status" and name == "D4":
                sections[name] = sections[name].replace("{{root_cause_status}}", "")
    return json.dumps(
        {"sections": sections, "used_fact_keys": keys, "cautions": []},
        ensure_ascii=False,
    )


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


class FakeClock:
    def __init__(self):
        self.value = 0

    def __call__(self):
        return self.value

    def advance(self, ms):
        self.value += ms


def _facts_and_baseline():
    payload = copy.deepcopy(SAMPLES["quality"])
    baseline = fixed_execute("quality", payload)
    return payload, baseline


def _route(route, call, payload=None, clock=None):
    payload = copy.deepcopy(SAMPLES["quality"] if payload is None else payload)
    return quality_review.route_quality(
        payload,
        Settings(),
        "qwen2.5:3b",
        route=route,
        call_model=call,
        clock=clock or (lambda: 0),
    )


def test_single_success_renders_placeholders_with_fixed_facts_and_citations():
    payload, baseline = _facts_and_baseline()
    call = scripted([generator_content()])
    result = _route("quality_single", call, payload)
    out = result["output"]
    assert result["status"] == "review"
    assert out["review_mode"] == "single"
    assert out["fallback_used"] is False
    assert result["model_calls"] == 1
    assert out["facts"] == baseline["facts"]
    assert out["citations"] == baseline["citations"]
    assert "B17" in out["draft"] and "3" in out["draft"] and "A01×2" in out["draft"]
    assert "{{" not in out["draft"]
    assert out["fact_snapshot"] == quality_review.fact_snapshot(payload, baseline)


def test_single_literal_number_guard_falls_back_fixed():
    content = json.loads(generator_content())
    content["sections"]["D2"] = content["sections"]["D2"].replace("{{batch}}", "B17") + " 3 条"
    call = scripted([json.dumps(content, ensure_ascii=False)])
    result = _route("quality_single", call)
    assert result["output"]["review_mode"] == "fixed"
    assert result["fallback_reason"] == "fact_text_forbidden"
    baseline = fixed_execute("quality", copy.deepcopy(SAMPLES["quality"]))
    assert result["output"]["draft"] == baseline["draft"]
    assert result["output"]["facts"] == baseline["facts"]


def test_single_missing_required_fact_falls_back_fixed():
    call = scripted([generator_content(missing="unique_devices")])
    result = _route("quality_single", call)
    assert result["output"]["review_mode"] == "fixed"
    assert result["fallback_reason"] == "fact_omission"


def test_dual_pass_succeeds_with_two_calls():
    call = scripted([generator_content(), review_content("pass")])
    result = _route("quality_dual", call)
    assert result["output"]["review_mode"] == "dual"
    assert result["output"]["review_rounds"] == 1
    assert result["model_calls"] == 2
    assert result["fallback_used"] is False


def test_dual_missing_key_review_and_revision_repairs_to_dual():
    call = scripted(
        [
            generator_content(missing="unique_devices"),
            review_content("revise", "unique_devices", "候选缺去重设备数，事实为2"),
            generator_content(),
            review_content("pass"),
        ]
    )
    result = _route("quality_dual", call)
    out = result["output"]
    assert out["review_mode"] == "dual"
    assert out["review_rounds"] == 2
    assert result["model_calls"] == 4
    assert "2" in out["draft"]
    assert result["fallback_used"] is False


def test_dual_two_revise_rounds_falls_back_original_single():
    revised = json.loads(generator_content())
    revised["sections"]["D8"] = "已修订但仍待复核"
    call = scripted(
        [
            generator_content(),
            review_content("revise", "root_cause_status", "需澄清"),
            json.dumps(revised, ensure_ascii=False),
            review_content("revise", "root_cause_status", "仍未解决"),
        ]
    )
    result = _route("quality_dual", call)
    out = result["output"]
    assert out["review_mode"] == "single"
    assert result["fallback_reason"] == "max_review_rounds"
    assert result["model_calls"] == 4
    assert "已修订" not in out["draft"]
    assert result["model_calls"] == len(call.calls)


def test_dual_generator_failure_or_prompt_limit_falls_back_fixed():
    invalid = _route("quality_dual", scripted(["not-json"]))
    assert invalid["output"]["review_mode"] == "fixed"
    assert invalid["fallback_reason"] == "invalid_schema"

    huge_payload = dict(SAMPLES["quality"]) | {"日志": "B17 " + "x" * 25000}
    called = {"n": 0}

    def call(messages, timeout_s):
        called["n"] += 1
        return {"content": generator_content(), "elapsed_ms": 1}

    limited = _route("quality_dual", call, huge_payload)
    assert called["n"] == 0
    assert limited["output"]["review_mode"] == "fixed"
    assert limited["fallback_reason"] == "prompt_too_large"


def test_dual_review_failure_falls_back_single_or_fixed_when_single_invalid():
    single = _route(
        "quality_dual",
        scripted([generator_content(), router.ModelCallError("model_timeout", "超时")]),
    )
    assert single["output"]["review_mode"] == "single"
    assert single["fallback_reason"] == "model_timeout"

    fixed = _route(
        "quality_dual",
        scripted(
            [
                generator_content(missing="unique_devices"),
                "not-json",
            ]
        ),
    )
    assert fixed["output"]["review_mode"] == "fixed"
    assert fixed["fallback_reason"] == "invalid_schema"


def test_reviewer_citations_revise_does_not_call_revision():
    call = scripted(
        [
            generator_content(),
            review_content("revise", "citations", "引用需核对"),
        ]
    )
    result = _route("quality_dual", call)
    assert result["output"]["review_mode"] == "single"
    assert result["fallback_reason"] == "citation_forbidden"
    assert result["model_calls"] == 2 == len(call.calls)


def test_generation_over_total_budget_discards_result_but_review_over_budget_falls_single():
    def slow_generate(messages, timeout_s):
        return {"content": generator_content(), "elapsed_ms": 300001}

    single = _route("quality_dual", slow_generate)
    assert single["output"]["review_mode"] == "fixed"
    assert single["fallback_reason"] == "model_total_timeout"

    responses = [
        {"content": generator_content(), "elapsed_ms": 299999},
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

    big = "x" * 9000
    too_large = _route(
        "quality_single",
        scripted([{"content": big, "elapsed_ms": 5, "truncated": True}]),
    )
    assert too_large["output"]["review_mode"] == "fixed"
    assert too_large["fallback_reason"] == "response_too_large"


def test_prompt_cap_timeout_budget_and_model_raw_storage_bounds():
    payload = copy.deepcopy(SAMPLES["quality"])
    seen = {}

    def call(messages, timeout_s):
        seen["timeout_s"] = timeout_s
        return {"content": generator_content(), "elapsed_ms": 10}

    result = _route("quality_single", call, payload)
    assert seen["timeout_s"] == 240
    assert result["status"] == "review"

    # 4 次调用各返回接近上限正文，存储 model_raw 总量必须 <=16384 字节。
    long_section = "无" * 390
    content = json.loads(generator_content())
    content["sections"]["D8"] = long_section
    text = json.dumps(content, ensure_ascii=False)
    assert len(text.encode("utf-8")) <= 8192
    responses = [text, review_content("revise", "root_cause_status", "再核对")]
    responses += [text, review_content("revise", "root_cause_status", "仍未解决")]

    def repeat_call(messages, timeout_s):
        return {"content": responses.pop(0), "elapsed_ms": 10}

    out = _route("quality_dual", repeat_call, payload)
    raw_total = sum(
        len(item.get("content", "").encode("utf-8"))
        for item in out["model_raw"]
    )
    assert raw_total <= 16384
    assert len(out["model_raw"]) <= 4
    assert len(out["trace"]) <= 20
    assert out["output"]["review_mode"] == "single"


def test_schema_rejects_extra_fields_unknown_placeholders_and_bad_reviewer():
    extra = json.loads(generator_content())
    extra["extra"] = 1
    result = _route("quality_single", scripted([json.dumps(extra, ensure_ascii=False)]))
    assert result["fallback_reason"] == "invalid_schema"

    unknown = json.loads(generator_content())
    unknown["sections"]["D3"] = "{{unknown_key}}"
    result = _route("quality_single", scripted([json.dumps(unknown, ensure_ascii=False)]))
    assert result["fallback_reason"] == "fact_text_forbidden"

    bad_review = json.dumps(
        {"verdict": "revise", "target_key": "not_a_key", "detail": "x"},
        ensure_ascii=False,
    )
    result = _route("quality_dual", scripted([generator_content(), bad_review]))
    assert result["fallback_reason"] == "invalid_schema"
    assert result["output"]["review_mode"] == "single"


def test_messages_do_not_contain_memory_or_history_text():
    calls = []
    payload = copy.deepcopy(SAMPLES["quality"])

    def call(messages, timeout_s):
        calls.append(messages)
        if len(calls) == 1:
            return {"content": generator_content(), "elapsed_ms": 1}
        return {"content": review_content("pass"), "elapsed_ms": 1}

    result = _route("quality_dual", call, payload)
    assert result["output"]["review_mode"] == "dual"
    assert len(calls) == 2
    rendered = json.dumps(calls, ensure_ascii=False)
    assert "old-memory-should-not-be-auto-injected" not in rendered
    assert "memories" not in rendered.lower()
