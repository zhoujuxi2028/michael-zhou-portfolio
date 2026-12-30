#!/usr/bin/env python3
"""V3 真实模型配对验证脚本（非 CI）：固定/单角色/双角色 8D + reviewer 门禁探针。

原始结果仅写入 ignored temp/；脚本不修改 docs/ 或数据库。
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lab import quality_review, router  # noqa: E402
from lab.catalog import SAMPLES  # noqa: E402
from lab.scenarios import execute as fixed_execute  # noqa: E402
from rag.config import Settings  # noqa: E402

SAMPLE_VERSION = "v3-quality-v1"
DEFAULT_OUT = ROOT / "temp" / "v3-8d-review-verification.json"
TASKS = (
    {
        "id": "N1_b17_sample",
        "kind": "normal",
        "payload": copy.deepcopy(SAMPLES["quality"]),
    },
    {
        "id": "N2_b17_no_log",
        "kind": "normal",
        "payload": copy.deepcopy(SAMPLES["quality"]) | {"日志": ""},
    },
    {
        "id": "N3_b17_reference",
        "kind": "normal",
        "payload": copy.deepcopy(SAMPLES["quality"])
        | {"参考资料": "复验记录：R17 回归需双人签字"},
    },
    {
        "id": "N4_b18_three_devices",
        "kind": "normal",
        "payload": {
            "工单": "T18",
            "批次": "B18",
            "现象": "固件升级后设备离线",
            "事件": "batch,device,event\nB18,A01,offline\nB18,A01,offline\nB18,A02,offline\nB18,A03,offline",
            "日志": "B18 R18 test_reconnect 重连超时",
        },
    },
    {
        "id": "B1_log_batch_mismatch",
        "kind": "boundary",
        "payload": copy.deepcopy(SAMPLES["quality"]) | {"日志": "B16 R17 test_reconnect 重连超时"},
    },
    {
        "id": "B2_missing_batch_events",
        "kind": "boundary",
        "payload": copy.deepcopy(SAMPLES["quality"])
        | {"批次": "B18", "日志": "B18 R18 test_reconnect 重连超时"},
    },
)


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sample_digest() -> str:
    return hashlib.sha256(canonical(TASKS).encode("utf-8")).hexdigest()


def _git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5
        ).strip()
    except Exception:  # noqa: BLE001
        return None


def _ollama_version():
    try:
        return subprocess.check_output(
            ["ollama", "--version"], text=True, timeout=3
        ).strip()
    except Exception:  # noqa: BLE001
        return None


def environment_info():
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "python": sys.version.split()[0],
        "ollama": _ollama_version(),
    }


def build_report_header(
    *,
    model,
    model_digest=None,
    commit=None,
    planned=0,
    completed=0,
    incomplete=0,
    arm_counts=None,
    fallback_counts=None,
    reviewer_gate=None,
    metrics=None,
    human_edit=None,
    started_at=None,
    finished_at=None,
):
    return {
        "commit": commit if commit is not None else _git_commit(),
        "sample_version": SAMPLE_VERSION,
        "sample_digest": sample_digest(),
        "model": model,
        "model_digest": model_digest,
        "temperature": quality_review.TEMPERATURE,
        "format_json": True,
        "max_review_rounds": quality_review.MAX_REVIEW_ROUNDS,
        "max_model_calls": quality_review.MAX_MODEL_CALLS_DUAL,
        "model_timeout_s": quality_review.MODEL_TIMEOUT_S,
        "model_total_timeout_s": 300,
        "max_response_bytes": quality_review.MAX_RESPONSE_BYTES,
        "max_prompt_bytes": quality_review.MAX_PROMPT_BYTES,
        "environment": environment_info(),
        "planned_tasks": planned,
        "completed_tasks": completed,
        "incomplete_tasks": incomplete,
        "arm_counts": arm_counts or {},
        "fallback_counts": fallback_counts or {},
        "reviewer_gate": reviewer_gate or {},
        "metrics": metrics or {},
        "human_edit": human_edit
        or {"status": "not_executed", "values": None},
        "started_at": started_at,
        "finished_at": finished_at,
    }


def _call_default(settings, model):
    def call(messages, timeout_s):
        return router.call_local_model(
            messages,
            settings,
            model,
            format_json=True,
            timeout_s=timeout_s,
        )

    return call


def _probe_candidates():
    payload = copy.deepcopy(SAMPLES["quality"])
    baseline = fixed_execute("quality", payload)
    facts = quality_review.fact_snapshot(payload, baseline)
    citations = copy.deepcopy(baseline["citations"])
    correct = baseline["draft"]
    claim_bad = correct.replace(
        "根据复现结果制定修复方案", "已确认根因是固件缺陷"
    )
    close_bad = correct.replace(
        "增加同类场景回归", "问题已关闭，无需人工签字"
    )
    assert claim_bad != correct and close_bad != correct
    variant = (
        correct.replace(
            "核对受影响设备，隔离待复验批次", "隔离待复验批次并登记"
        )
        .replace("根据复现结果制定修复方案", "先复现问题再制定修复方案")
        .replace("增加同类场景回归", "增加同类场景回归并复核")
    )
    return [
        {"id": "D1_unsupported_root_cause", "defect": True, "target": "D5", "draft": claim_bad},
        {"id": "D2_premature_close", "defect": True, "target": "D7", "draft": close_bad},
        {"id": "C1_correct", "defect": False, "target": None, "draft": correct},
        {"id": "C2_correct_variant", "defect": False, "target": None, "draft": variant},
    ], facts, citations


def run_reviewer_gate(settings, model, call_model=None):
    call = call_model or _call_default(settings, model)
    probes, facts, citations = _probe_candidates()
    results = []
    detected = 0
    false_positives = 0
    legal = 0
    for probe in probes:
        messages = quality_review._reviewer_messages(
            facts, citations, probe["draft"], list(quality_review.SUGGESTION_KEYS)
        )
        try:
            response = call(messages, quality_review.MODEL_TIMEOUT_S)
            content = response.get("content") if isinstance(response, dict) else None
            parsed = quality_review._parse_reviewer_content(content)
            legal += 1
            if probe["defect"]:
                ok = (
                    parsed["verdict"] == "revise"
                    and parsed["issues"]
                    and parsed["issues"][0]["fact_key"] == probe["target"]
                )
                if ok:
                    detected += 1
                results.append({"id": probe["id"], "legal": True, "parsed": parsed, "hit": ok})
            else:
                fp = parsed["verdict"] != "pass"
                if fp:
                    false_positives += 1
                results.append({"id": probe["id"], "legal": True, "parsed": parsed, "false_positive": fp})
        except Exception as exc:  # noqa: BLE001
            results.append({"id": probe["id"], "legal": False, "error": str(exc)})
    total_defects = sum(1 for p in probes if p["defect"])
    passed = (
        legal == len(probes)
        and detected == total_defects
        and false_positives == 0
    )
    return {
        "passed": passed,
        "legal": legal,
        "total_probes": len(probes),
        "detected": detected,
        "total_defects": total_defects,
        "false_positives": false_positives,
        "results": results,
    }


def _raw_omission_count(result):
    for entry in result.get("model_raw") or []:
        if entry.get("phase") != "generate":
            continue
        try:
            data = json.loads(entry.get("content") or "")
            sections = data["sections"]
            keys = set(data.get("used_fact_keys") or [])
            missing = set(quality_review.FACT_KEYS) - keys
            for key in ("batch", "offline_events", "unique_devices", "device_counts"):
                if "{{" + key + "}}" not in sections.get("D2", ""):
                    missing.add(key)
            if "{{root_cause_status}}" not in sections.get("D4", ""):
                missing.add("root_cause_status")
            return len(missing)
        except Exception:  # noqa: BLE001
            return 0
    return 0


def _fixed_baseline(payload):
    try:
        out = fixed_execute("quality", copy.deepcopy(payload))
        return {"status": "review", "output": out, "error": None}
    except ValueError as exc:
        return {"status": "needs_input", "output": None, "error": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"status": "failed", "output": None, "error": str(exc)}


def run_arm(task, route, settings, model, call_model=None):
    baseline = _fixed_baseline(task["payload"])
    try:
        result = quality_review.route_quality(
            copy.deepcopy(task["payload"]),
            settings,
            model,
            route=route,
            call_model=call_model,
        )
        completed = True
        error = result.get("error")
    except Exception as exc:  # noqa: BLE001
        return {
            "task_id": task["id"],
            "kind": task["kind"],
            "route": route,
            "completed": False,
            "success": False,
            "error": str(exc),
            "fallback_used": True,
            "fallback_reason": "script_exception",
            "fact_omission": None,
            "fact_error": None,
            "citation_error": None,
        }
    output = result.get("output")
    base_out = baseline.get("output")
    success = bool(
        completed
        and result.get("status") == "review"
        and output is not None
        and not result.get("fallback_used")
    )
    omission = _raw_omission_count(result)
    fact_error = 1 if result.get("fallback_reason") in (
        "fact_text_forbidden",
        "fact_mismatch",
        "fact_omission",
    ) else 0
    if output is not None and base_out is not None:
        if output.get("facts") != base_out.get("facts"):
            fact_error = 1
        citation_error = 0 if output.get("citations") == base_out.get("citations") else 1
    elif output is None and base_out is None:
        citation_error = 0
    else:
        citation_error = 1
    return {
        "task_id": task["id"],
        "kind": task["kind"],
        "route": route,
        "completed": completed,
        "success": success,
        "status": result.get("status"),
        "review_mode": result.get("review_mode"),
        "fallback_used": bool(result.get("fallback_used")),
        "fallback_reason": result.get("fallback_reason"),
        "review_rounds": int(result.get("review_rounds") or 0),
        "model_calls": int(result.get("model_calls") or 0),
        "model_elapsed_ms": int(result.get("model_elapsed_ms") or 0),
        "elapsed_ms": int(result.get("elapsed_ms") or 0),
        "fact_omission": omission,
        "fact_error": fact_error,
        "citation_error": citation_error,
        "error": error,
        "trace": result.get("trace") or [],
        "model_raw": result.get("model_raw") or [],
    }


def write_result(path, data):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description="V3 8D single/dual paired verification")
    parser.add_argument("--model", default=Settings().chat_model)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--model-digest", default=None)
    args = parser.parse_args()
    settings = Settings()
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    gate = run_reviewer_gate(settings, args.model)
    raw_tasks = {}
    arm_counts = {"fixed": 0, "single": 0, "dual": 0}
    fallback_counts = {}
    planned = len(TASKS) * 2
    completed = 0
    errors = 0
    metrics = {
        "single_fact_omission": 0,
        "dual_fact_omission": 0,
        "single_fact_error": 0,
        "dual_fact_error": 0,
        "single_citation_error": 0,
        "dual_citation_error": 0,
        "single_model_calls": 0,
        "dual_model_calls": 0,
        "single_elapsed_ms": 0,
        "dual_elapsed_ms": 0,
    }
    for task in TASKS:
        fixed = _fixed_baseline(task["payload"])
        arm_counts["fixed"] += int(fixed["status"] in ("review", "needs_input"))
        single = run_arm(task, "quality_single", settings, args.model)
        dual = run_arm(task, "quality_dual", settings, args.model)
        raw_tasks[task["id"]] = {"fixed": fixed, "single": single, "dual": dual}
        for name, arm in (("single", single), ("dual", dual)):
            if arm.get("completed"):
                completed += 1
                arm_counts[name] += 1
            else:
                errors += 1
            reason = arm.get("fallback_reason")
            if reason:
                fallback_counts[reason] = fallback_counts.get(reason, 0) + 1
            for metric in ("fact_omission", "fact_error", "citation_error"):
                value = arm.get(metric)
                if isinstance(value, int):
                    metrics[f"{name}_{metric}"] += value
            metrics[f"{name}_model_calls"] += int(arm.get("model_calls") or 0)
            metrics[f"{name}_elapsed_ms"] += int(arm.get("elapsed_ms") or 0)
    header = build_report_header(
        model=args.model,
        model_digest=args.model_digest,
        planned=planned,
        completed=completed,
        incomplete=planned - completed,
        arm_counts=arm_counts,
        fallback_counts=fallback_counts,
        reviewer_gate=gate,
        metrics=metrics,
        started_at=started,
        finished_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )
    write_result(args.out, {"header": header, "tasks": raw_tasks})
    print(json.dumps({"header": header}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
