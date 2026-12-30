"""V3 真实模型 A/B 脚本的离线契约测试（不调用 Ollama）。"""

from __future__ import annotations

import importlib.util
import json

from lab import quality_review
from rag.config import ROOT, Settings


def load_script():
    path = ROOT / "scripts" / "verify_v3_quality_review.py"
    spec = importlib.util.spec_from_file_location("verify_v3_quality_review", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def generator_content():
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
    return json.dumps(
        {
            "sections": sections,
            "used_fact_keys": list(quality_review.FACT_KEYS),
            "cautions": [],
        },
        ensure_ascii=False,
    )


def pass_content():
    return json.dumps(
        {"verdict": "pass", "target_key": "", "detail": ""},
        ensure_ascii=False,
    )


def test_script_tasks_version_header_and_metric_keys():
    mod = load_script()
    assert mod.SAMPLE_VERSION == "v3-quality-v1"
    assert len(mod.TASKS) == 6
    assert sum(t["kind"] == "normal" for t in mod.TASKS) == 4
    assert sum(t["kind"] == "boundary" for t in mod.TASKS) == 2
    assert len(mod.sample_digest()) == 64
    header = mod.build_report_header(
        model="qwen2.5:3b",
        model_digest="d" * 64,
        commit="abc",
        planned=12,
        completed=11,
        incomplete=1,
        arm_counts={"fixed": 6, "single": 6, "dual": 5},
        fallback_counts={"invalid_schema": 1},
        reviewer_gate={"passed": False},
        metrics={"fact_omission_total": 1},
        human_edit={"status": "not_executed", "values": None},
    )
    for key in (
        "commit",
        "sample_version",
        "sample_digest",
        "model",
        "model_digest",
        "temperature",
        "format_json",
        "max_review_rounds",
        "max_model_calls",
        "model_timeout_s",
        "model_total_timeout_s",
        "max_response_bytes",
        "max_prompt_bytes",
        "environment",
        "planned_tasks",
        "completed_tasks",
        "incomplete_tasks",
        "arm_counts",
        "fallback_counts",
        "reviewer_gate",
        "metrics",
        "human_edit",
    ):
        assert key in header
    assert header["sample_version"] == "v3-quality-v1"
    assert header["planned_tasks"] == 12
    assert header["human_edit"]["status"] == "not_executed"


def test_reviewer_gate_passes_only_with_2_of_2_detection_and_zero_false_positive():
    mod = load_script()

    def good_probe(messages, timeout_s):
        user = messages[-1]["content"]
        if "去重后 3 台" in user:
            content = json.dumps(
                {
                    "verdict": "revise",
                    "target_key": "unique_devices",
                    "detail": "候选3台，事实2台",
                },
                ensure_ascii=False,
            )
        elif "离线事件 5 条" in user:
            content = json.dumps(
                {
                    "verdict": "revise",
                    "target_key": "offline_events",
                    "detail": "候选5条，事实3条",
                },
                ensure_ascii=False,
            )
        else:
            content = pass_content()
        return {"content": content, "elapsed_ms": 5, "model": "fake"}

    good = mod.run_reviewer_gate(
        Settings(), "qwen2.5:3b", call_model=good_probe
    )
    assert good["passed"] is True
    assert good["detected"] == 2 and good["total_defects"] == 2
    assert good["false_positives"] == 0

    def always_pass(messages, timeout_s):
        return {"content": pass_content(), "elapsed_ms": 5, "model": "fake"}

    bad = mod.run_reviewer_gate(
        Settings(), "qwen2.5:3b", call_model=always_pass
    )
    assert bad["passed"] is False
    assert bad["detected"] == 0


def test_arm_success_excludes_fallback_and_metrics_are_deterministic():
    mod = load_script()
    task = mod.TASKS[0]

    def good_call(messages, timeout_s):
        return {"content": generator_content(), "elapsed_ms": 7}

    ok = mod.run_arm(task, "quality_single", Settings(), "qwen2.5:3b", call_model=good_call)
    assert ok["completed"] is True
    assert ok["success"] is True
    assert ok["fallback_used"] is False
    assert ok["fact_omission"] == 0
    assert ok["fact_error"] == 0
    assert ok["citation_error"] == 0
    assert ok["model_calls"] == 1

    def bad_call(messages, timeout_s):
        return {"content": "not-json", "elapsed_ms": 3}

    bad = mod.run_arm(task, "quality_dual", Settings(), "qwen2.5:3b", call_model=bad_call)
    assert bad["completed"] is True
    assert bad["success"] is False
    assert bad["fallback_used"] is True
    assert bad["fallback_reason"] == "invalid_schema"
    assert bad["review_mode"] == "fixed"


def test_raw_result_only_written_to_requested_temp_path(tmp_path):
    mod = load_script()
    out = tmp_path / "raw.json"
    data = {"header": {"sample_version": "v3-quality-v1"}, "tasks": []}
    mod.write_result(out, data)
    assert json.loads(out.read_text(encoding="utf-8")) == data
