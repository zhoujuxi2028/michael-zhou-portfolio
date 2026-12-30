#!/usr/bin/env python3
"""V4 离线固定流程批量回放 CLI：不调用模型/网络/数据库。"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lab import replay  # noqa: E402
from rag.safe_errors import public_error  # noqa: E402

DEFAULT_DATASET = ROOT / "datasets" / "v4-replay-v1.json"
DEFAULT_DIR = ROOT / "temp" / "v4-reports"


def _commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5
        ).strip()
    except Exception:  # noqa: BLE001
        return None


def _default_out():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return DEFAULT_DIR / f"replay-{stamp}.json"


def _load_baseline(path):
    try:
        return replay.load_report(path)
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError("基线报告无法读取或不是合法 JSON") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description="V4 offline replay quality gate")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--out", default=None)
    parser.add_argument("--baseline", default=None)
    parser.add_argument("--gate", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        dataset = replay.load_dataset(args.dataset)
        baseline = _load_baseline(args.baseline) if args.baseline else None
        report = replay.run_replay(dataset, commit=_commit())
        if baseline is not None:
            report["trend"] = replay.compare_reports(baseline, report)
            report["gate"] = replay.evaluate_gate(report, baseline)
        out_path = Path(args.out) if args.out else _default_out()
        replay.write_report(out_path, report)
    except (ValueError, OSError) as exc:
        print(
            f"v4_replay failed: {public_error(exc, '请核对参数与本地文件')}",
            file=sys.stderr,
        )
        return 2
    gate = report["gate"]
    summary = {
        "report_schema": report["report_schema"],
        "dataset_version": report["header"]["dataset_version"],
        "planned_cases": report["header"]["planned_cases"],
        "completed_cases": report["header"]["completed_cases"],
        "passed_cases": report["header"]["passed_cases"],
        "failed_cases": report["header"]["failed_cases"],
        "gate": gate,
        "out": str(out_path),
    }
    if report.get("trend"):
        summary["trend"] = report["trend"]["counts"]
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(
            f"V4 replay: {summary['passed_cases']}/{summary['planned_cases']} passed · "
            f"gate={'PASS' if gate['passed'] else 'FAIL'} · out={out_path}"
        )
        if not gate["passed"]:
            print("reasons: " + ", ".join(gate["reasons"]))
        if report.get("trend"):
            print("trend: " + json.dumps(report["trend"]["counts"], ensure_ascii=False))
    if args.gate and not gate["passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
