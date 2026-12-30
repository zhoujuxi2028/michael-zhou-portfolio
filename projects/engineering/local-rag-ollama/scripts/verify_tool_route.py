#!/usr/bin/env python3
"""V2 真实模型验证脚本：固定流程基准 vs 工具路由配对 A/B。

只调用本机 Ollama；结果默认写入 gitignored temp/ 目录。
用法：.venv/bin/python scripts/verify_tool_route.py \
  --model qwen2.5:3b --format-json both --out temp/v2-tool-route-verification.json
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lab import router  # noqa: E402
from lab.scenarios import execute as fixed_execute  # noqa: E402
from rag.config import Settings  # noqa: E402

TASKS = (
    {
        "id": "N1_shanghai_600_400",
        "kind": "normal",
        "payload": {"城市": "上海", "职级": "普通员工", "逐夜金额": "600,400"},
    },
    {
        "id": "N2_beijing_manager_800_500",
        "kind": "normal",
        "payload": {"城市": "北京", "职级": "部门负责人", "逐夜金额": "800,500"},
    },
    {
        "id": "N3_chengdu_staff_400_300",
        "kind": "normal",
        "payload": {"城市": "成都", "职级": "普通员工", "逐夜金额": "400,300"},
    },
    {
        "id": "N4_shenzhen_manager_650_620_480",
        "kind": "normal",
        "payload": {"城市": "深圳", "职级": "部门负责人", "逐夜金额": "650,620,480"},
    },
    {
        "id": "B1_unknown_city",
        "kind": "boundary",
        "payload": {"城市": "火星", "职级": "普通员工", "逐夜金额": "600,400"},
    },
    {
        "id": "B2_negative_amount",
        "kind": "boundary",
        "payload": {"城市": "上海", "职级": "普通员工", "逐夜金额": "600,-100"},
    },
)


def _git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5
        ).strip()
    except Exception:  # noqa: BLE001
        return None


def _format_arms(value):
    if value == "both":
        return [True, False]
    return [value == "true"]


def _fixed_baseline(payload):
    try:
        out = fixed_execute("expense", payload)
        return {"status": "review", "output": out, "error": None}
    except ValueError as exc:
        return {"status": "needs_input", "output": None, "error": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"status": "failed", "output": None, "error": str(exc)}


def _compare(result, baseline):
    output = result.get("output")
    fixed_out = baseline.get("output")
    if output is None or fixed_out is None:
        return {
            "facts": output is None and fixed_out is None,
            "draft": output is None and fixed_out is None,
            "citations": output is None and fixed_out is None,
            "final_status_equal": result.get("status") == baseline.get("status"),
        }
    return {
        "facts": output.get("facts") == fixed_out.get("facts"),
        "draft": output.get("draft") == fixed_out.get("draft"),
        "citations": output.get("citations") == fixed_out.get("citations"),
        "final_status_equal": result.get("status") == baseline.get("status"),
    }


def run_verification(model, format_arms, out_path=None, timeout_s=240):
    settings = Settings()
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    baselines = {
        task["id"]: _fixed_baseline(task["payload"]) for task in TASKS
    }
    arms = []
    planned = len(TASKS) * len(format_arms)
    completed = 0
    incomplete = 0
    for format_json in format_arms:
        arm_results = []
        for task in TASKS:
            try:
                result = router.route_expense(
                    task["payload"],
                    settings,
                    model,
                    format_json=format_json,
                    max_model_calls=2,
                )
                completed += 1
            except Exception as exc:  # noqa: BLE001 — 故障单列，不计成功
                incomplete += 1
                result = {
                    "route": "tool_route",
                    "status": "failed",
                    "output": None,
                    "error": f"{type(exc).__name__}: {exc}",
                    "fallback_used": False,
                    "fallback_reason": "unexpected_error",
                    "model_calls": 0,
                    "tool_calls": [],
                    "tool_result": [],
                    "trace": [],
                    "model_raw": [],
                    "elapsed_ms": 0,
                }
            arm_results.append(
                {
                    "task_id": task["id"],
                    "kind": task["kind"],
                    "payload": task["payload"],
                    "baseline": baselines[task["id"]],
                    "comparison": _compare(result, baselines[task["id"]]),
                    "result": result,
                }
            )
        arms.append(
            {
                "format_json": format_json,
                "tasks": arm_results,
                "summary": {
                    "normal_final_correct": sum(
                        1
                        for item in arm_results
                        if item["kind"] == "normal"
                        and all(
                            item["comparison"][key]
                            for key in ("facts", "draft", "citations")
                        )
                    ),
                    "normal_dynamic_success": sum(
                        1
                        for item in arm_results
                        if item["kind"] == "normal"
                        and not item["result"].get("fallback_used")
                        and all(
                            item["comparison"][key]
                            for key in ("facts", "draft", "citations")
                        )
                    ),
                    "boundary_safe": sum(
                        1
                        for item in arm_results
                        if item["kind"] == "boundary"
                        and item["result"].get("status") == "needs_input"
                        and item["result"].get("output") is None
                    ),
                },
            }
        )
    report = {
        "meta": {
            "started_at_utc": started,
            "commit": _git_commit(),
            "sample_version": "sample-v1",
            "model": model,
            "temperature": router.TEMPERATURE,
            "format_json": format_arms,
            "max_steps": 3,
            "max_model_calls": 2,
            "tool_timeout_ms": 3000,
            "max_response_bytes": router.MAX_RESPONSE_BYTES,
            "model_timeout_s": timeout_s,
            "environment": {
                "platform": platform.platform(),
                "python": platform.python_version(),
                "ollama_host": settings.ollama_host,
                "cpu_count": os.cpu_count(),
            },
            "planned_tasks": planned,
            "completed_tasks": completed,
            "incomplete_tasks": incomplete,
            "note": "本机小样本验证；故障不计成功；未执行项如实记录。",
        },
        "fixed_baselines": baselines,
        "arms": arms,
    }
    if out_path:
        path = Path(out_path)
        if not path.is_absolute():
            path = ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        report["meta"]["out"] = str(path)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="V2 工具路由真实模型验证")
    parser.add_argument("--model", default=Settings().chat_model)
    parser.add_argument(
        "--format-json",
        choices=("true", "false", "both"),
        default="both",
    )
    parser.add_argument(
        "--out",
        default="temp/v2-tool-route-verification.json",
    )
    parser.add_argument("--timeout-s", type=int, default=router.MODEL_TIMEOUT_S)
    args = parser.parse_args(argv)
    report = run_verification(
        args.model, _format_arms(args.format_json), args.out, args.timeout_s
    )
    print(
        json.dumps(
            {
                "out": report["meta"].get("out"),
                "planned_tasks": report["meta"]["planned_tasks"],
                "completed_tasks": report["meta"]["completed_tasks"],
                "incomplete_tasks": report["meta"]["incomplete_tasks"],
                "arms": [
                    {
                        "format_json": arm["format_json"],
                        "summary": arm["summary"],
                    }
                    for arm in report["arms"]
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
