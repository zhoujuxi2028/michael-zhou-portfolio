"""V4 离线批量回放、报告契约、趋势与质量门禁（纯确定性，不调用模型/网络/数据库）。"""

from __future__ import annotations

import copy
import hashlib
import json
import platform
import re
from datetime import datetime, timezone
from pathlib import Path

from .catalog import TITLES
from .scenarios import execute

DATASET_VERSION = "v4-replay-v1"
REPORT_SCHEMA = "v4-replay-report-1"
MAX_DATASET_BYTES = 1 * 1024 * 1024
MAX_REPORT_BYTES = 5 * 1024 * 1024
MAX_CASES = 500
MAX_JSON_DEPTH = 20
_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_TOP_KEYS = {"dataset_version", "description", "cases"}
_CASE_KEYS = {"id", "scenario", "kind", "input", "expect"}
_REVIEW_EXPECT_KEYS = {"status", "facts", "citations", "warnings", "draft_contains"}
_NEEDS_INPUT_EXPECT_KEYS = {"status", "error_contains"}


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest_json(obj) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def digest_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dataset_digest(dataset: dict) -> str:
    return digest_json(dataset)


def _json_depth(value) -> int:
    if isinstance(value, dict):
        return 1 + max((_json_depth(v) for v in value.values()), default=0)
    if isinstance(value, list):
        return 1 + max((_json_depth(v) for v in value), default=0)
    return 0


def _check_json_depth(value, label: str) -> None:
    if _json_depth(value) > MAX_JSON_DEPTH:
        raise ValueError(f"{label} JSON 嵌套超过上限")


def _nonempty_str_list(value, name):
    if (
        not isinstance(value, list)
        or not value
        or any(not isinstance(item, str) or not item for item in value)
    ):
        raise ValueError(f"数据集 {name} 非法")


def _validate_dataset(dataset):
    if not isinstance(dataset, dict):
        raise ValueError("数据集顶层必须为对象")
    unknown = set(dataset) - _TOP_KEYS
    if unknown or "cases" not in dataset or "dataset_version" not in dataset:
        raise ValueError("数据集顶层字段非法")
    if dataset["dataset_version"] != DATASET_VERSION:
        raise ValueError("不支持的数据集版本")
    if "description" in dataset and not isinstance(dataset["description"], str):
        raise ValueError("数据集 description 非法")
    cases = dataset["cases"]
    if not isinstance(cases, list) or not cases:
        raise ValueError("数据集 cases 必须为非空列表")
    if len(cases) > MAX_CASES:
        raise ValueError("数据集用例数超过上限")
    seen = set()
    for case in cases:
        if not isinstance(case, dict) or set(case) != _CASE_KEYS:
            raise ValueError("用例字段非法")
        cid = case["id"]
        if not isinstance(cid, str) or not _ID_RE.fullmatch(cid) or cid in seen:
            raise ValueError("用例 id 非法或重复")
        seen.add(cid)
        if case["scenario"] not in TITLES:
            raise ValueError("用例 scenario 非法")
        if case["kind"] not in ("normal", "boundary"):
            raise ValueError("用例 kind 非法")
        if not isinstance(case["input"], dict) or not case["input"]:
            raise ValueError("用例 input 非法")
        expect = case["expect"]
        if not isinstance(expect, dict) or expect.get("status") not in (
            "review",
            "needs_input",
        ):
            raise ValueError("用例 expect 非法")
        if expect["status"] == "review":
            if not set(expect) <= _REVIEW_EXPECT_KEYS:
                raise ValueError("review expect 字段非法")
            if not (set(expect) & {"facts", "citations", "warnings", "draft_contains"}):
                raise ValueError("review expect 缺少比较字段")
            if "facts" in expect and not isinstance(expect["facts"], dict):
                raise ValueError("expect facts 非法")
            if "citations" in expect:
                citations = expect["citations"]
                if not isinstance(citations, list) or any(
                    not isinstance(c, dict)
                    or not {"source", "text"} <= set(c)
                    or not set(c) <= {"source", "text", "distance"}
                    or not isinstance(c["source"], str)
                    or not isinstance(c["text"], str)
                    for c in citations
                ):
                    raise ValueError("expect citations 非法")
            if "warnings" in expect:
                warnings = expect["warnings"]
                if not isinstance(warnings, list) or any(
                    not isinstance(w, str) for w in warnings
                ):
                    raise ValueError("expect warnings 非法")
            if "draft_contains" in expect:
                _nonempty_str_list(expect["draft_contains"], "draft_contains")
        else:
            if not set(expect) <= _NEEDS_INPUT_EXPECT_KEYS:
                raise ValueError("needs_input expect 字段非法")
            if "error_contains" not in expect:
                raise ValueError("needs_input expect 缺少 error_contains")
            _nonempty_str_list(expect["error_contains"], "error_contains")


def _read_json_file(source, max_bytes: int, label: str):
    path = Path(source)
    try:
        if path.stat().st_size > max_bytes:
            raise ValueError(f"{label}文件超过大小上限")
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise
    except (OSError, TypeError) as exc:
        raise ValueError(f"{label}无法读取或不是合法 JSON") from exc


def load_dataset(source) -> dict:
    if isinstance(source, (str, Path)):
        try:
            dataset = _read_json_file(source, MAX_DATASET_BYTES, "数据集")
        except ValueError as exc:
            if "超过大小上限" in str(exc):
                raise
            raise ValueError("数据集无法读取或不是合法 JSON") from exc
    elif isinstance(source, dict):
        dataset = copy.deepcopy(source)
    else:
        raise ValueError("数据集来源非法")
    _check_json_depth(dataset, "数据集")
    _validate_dataset(dataset)
    return dataset


def load_report(source) -> dict:
    if isinstance(source, (str, Path)):
        try:
            report = _read_json_file(source, MAX_REPORT_BYTES, "报告")
        except ValueError as exc:
            if "超过大小上限" in str(exc):
                raise
            raise ValueError("报告无法读取或不是合法 JSON") from exc
    elif isinstance(source, dict):
        report = copy.deepcopy(source)
    else:
        raise ValueError("报告来源非法")
    _check_json_depth(report, "报告")
    _validate_report(report)
    return report


def _iso_now(now):
    if isinstance(now, str):
        return now
    if callable(now):
        now = now()
    if now is None:
        now = datetime.now(timezone.utc)
    if isinstance(now, datetime):
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        return now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    raise ValueError("now 注入值非法")


def _actual_payload(output, error):
    if output is None:
        return {
            "status": "needs_input",
            "facts": {},
            "citation_sources": [],
            "warnings": [],
            "error": error,
            "draft_sha256": None,
            "draft_excerpt": None,
        }
    draft = str(output.get("draft") or "")
    return {
        "status": "review",
        "facts": copy.deepcopy(output.get("facts") or {}),
        "citation_sources": [c.get("source") for c in output.get("citations") or []],
        "warnings": list(output.get("warnings") or []),
        "error": None,
        "draft_sha256": digest_text(draft),
        "draft_excerpt": draft[:200],
    }


def _compare_case(case, output, actual, error):
    expect = case["expect"]
    failures = []
    if actual["status"] == "error":
        return ["unexpected_error"]
    if actual["status"] != expect["status"]:
        failures.append("status")
        return failures
    if actual["status"] == "review":
        if "facts" in expect and actual["facts"] != expect["facts"]:
            failures.append("facts")
        if "citations" in expect and list(output.get("citations") or []) != expect["citations"]:
            failures.append("citations")
        if "warnings" in expect and list(output.get("warnings") or []) != expect["warnings"]:
            failures.append("warnings")
        if "draft_contains" in expect:
            draft = str(output.get("draft") or "")
            for index, needle in enumerate(expect["draft_contains"]):
                if needle not in draft:
                    failures.append(f"draft_contains:{index}")
    else:
        if "error_contains" in expect:
            for index, needle in enumerate(expect["error_contains"]):
                if not error or needle not in error:
                    failures.append(f"error_contains:{index}")
    return failures


def run_replay(dataset, *, commit=None, now=None, platform_info=None) -> dict:
    _validate_dataset(dataset)
    stamp = _iso_now(now)
    info = {
        "python": platform.python_version(),
        "platform": platform.platform(),
    }
    if platform_info is not None:
        info = {
            "python": str(platform_info.get("python", info["python"])),
            "platform": str(platform_info.get("platform", info["platform"])),
        }
    dataset_digest_value = dataset_digest(dataset)
    case_results = []
    for case in dataset["cases"]:
        output = None
        error = None
        unexpected = None
        try:
            output = execute(case["scenario"], copy.deepcopy(case["input"]))
            actual = _actual_payload(output, None)
        except ValueError as exc:
            error = str(exc) or "输入校验失败"
            actual = _actual_payload(None, error[:300])
        except Exception as exc:  # noqa: BLE001
            unexpected = str(exc) or type(exc).__name__
            error = unexpected
            actual = _actual_payload(None, error[:300])
            actual["status"] = "error"
        if unexpected is not None:
            failures = ["unexpected_error"]
        else:
            failures = _compare_case(case, output, actual, error)
        actual_digest = digest_json(actual)
        case_results.append(
            {
                "case_id": case["id"],
                "scenario": case["scenario"],
                "kind": case["kind"],
                "pass": not failures,
                "failures": failures,
                "trace": {
                    "dataset_version": dataset["dataset_version"],
                    "dataset_digest": dataset_digest_value,
                    "input_digest": digest_json(case["input"]),
                    "expected_digest": digest_json(case["expect"]),
                    "actual_digest": actual_digest,
                },
                "actual": actual,
            }
        )
    passed = sum(1 for case in case_results if case["pass"])
    failed = len(case_results) - passed
    report = {
        "report_schema": REPORT_SCHEMA,
        "header": {
            "commit": commit,
            "dataset_version": dataset["dataset_version"],
            "dataset_digest": dataset_digest_value,
            "config": {
                "mode": "fixed",
                "model_calls": 0,
                "python": info["python"],
                "platform": info["platform"],
            },
            "started_at": stamp,
            "finished_at": stamp,
            "planned_cases": len(dataset["cases"]),
            "completed_cases": len(case_results),
            "passed_cases": passed,
            "failed_cases": failed,
        },
        "cases": case_results,
        "trend": None,
        "gate": {"evaluated": True, "passed": False, "reasons": []},
    }
    report["gate"] = evaluate_gate(report)
    return report


def _validate_report(report):
    if not isinstance(report, dict) or report.get("report_schema") != REPORT_SCHEMA:
        raise ValueError("报告 schema 非法")
    if not {"header", "cases", "trend", "gate"} <= set(report):
        raise ValueError("报告缺少字段")
    header = report["header"]
    cases = report["cases"]
    if not isinstance(header, dict) or not isinstance(cases, list):
        raise ValueError("报告 header/cases 非法")
    for key in (
        "commit",
        "dataset_version",
        "dataset_digest",
        "config",
        "started_at",
        "finished_at",
        "planned_cases",
        "completed_cases",
        "passed_cases",
        "failed_cases",
    ):
        if key not in header:
            raise ValueError(f"报告 header 缺少 {key}")
    planned = header["planned_cases"]
    completed = header["completed_cases"]
    passed = header["passed_cases"]
    failed = header["failed_cases"]
    if not all(isinstance(x, int) and x >= 0 for x in (planned, completed, passed, failed)):
        raise ValueError("报告计数非法")
    if planned < completed or completed != len(cases) or failed != completed - passed:
        raise ValueError("报告计数不自洽")
    ids = set()
    actual_passed = 0
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("报告用例非法")
        for key in ("case_id", "scenario", "kind", "pass", "failures", "trace", "actual"):
            if key not in case:
                raise ValueError("报告用例缺少字段")
        if not isinstance(case["case_id"], str) or case["case_id"] in ids:
            raise ValueError("报告 case_id 非法或重复")
        ids.add(case["case_id"])
        if not isinstance(case["pass"], bool) or not isinstance(case["failures"], list):
            raise ValueError("报告用例结果非法")
        if not isinstance(case["trace"], dict) or not isinstance(case["actual"], dict):
            raise ValueError("报告用例 trace/actual 非法")
        if case["pass"]:
            actual_passed += 1
    if actual_passed != passed:
        raise ValueError("报告 passed 计数与用例不一致")
    config = header["config"]
    if not isinstance(config, dict) or config.get("mode") != "fixed" or config.get("model_calls") != 0:
        raise ValueError("报告配置不是离线固定模式")


def compare_reports(baseline, current) -> dict:
    _validate_report(baseline)
    _validate_report(current)
    base_map = {c["case_id"]: c for c in baseline["cases"]}
    cur_map = {c["case_id"]: c for c in current["cases"]}
    fixed = sorted(
        cid
        for cid in base_map.keys() & cur_map.keys()
        if not base_map[cid]["pass"] and cur_map[cid]["pass"]
    )
    regressed = sorted(
        cid
        for cid in base_map.keys() & cur_map.keys()
        if base_map[cid]["pass"] and not cur_map[cid]["pass"]
    )
    unchanged_pass = sorted(
        cid
        for cid in base_map.keys() & cur_map.keys()
        if base_map[cid]["pass"] and cur_map[cid]["pass"]
    )
    unchanged_fail = sorted(
        cid
        for cid in base_map.keys() & cur_map.keys()
        if not base_map[cid]["pass"] and not cur_map[cid]["pass"]
    )
    new = sorted(cur_map.keys() - base_map.keys())
    removed = sorted(base_map.keys() - cur_map.keys())
    return {
        "baseline_dataset_version": baseline["header"]["dataset_version"],
        "current_dataset_version": current["header"]["dataset_version"],
        "baseline_commit": baseline["header"]["commit"],
        "current_commit": current["header"]["commit"],
        "counts": {
            "fixed": len(fixed),
            "regressed": len(regressed),
            "unchanged_pass": len(unchanged_pass),
            "unchanged_fail": len(unchanged_fail),
            "new": len(new),
            "removed": len(removed),
        },
        "fixed": fixed,
        "regressed": regressed,
        "unchanged_pass": unchanged_pass,
        "unchanged_fail": unchanged_fail,
        "new": new,
        "removed": removed,
    }


def evaluate_gate(report, baseline_report=None) -> dict:
    try:
        _validate_report(report)
    except ValueError:
        return {"evaluated": True, "passed": False, "reasons": ["invalid_report"]}
    reasons = []
    header = report["header"]
    if header["planned_cases"] != header["completed_cases"]:
        reasons.append("incomplete_cases")
    if header["failed_cases"] or any(not c["pass"] for c in report["cases"]):
        reasons.append("failed_cases")
    if baseline_report is not None:
        try:
            trend = compare_reports(baseline_report, report)
        except ValueError:
            reasons.append("invalid_baseline")
        else:
            for case_id in trend["regressed"]:
                reasons.append(f"regressed:{case_id}")
    return {"evaluated": True, "passed": not reasons, "reasons": reasons}


def write_report(path, report) -> Path:
    data = json.dumps(report, ensure_ascii=False, indent=2)
    if len(data.encode("utf-8")) > MAX_REPORT_BYTES:
        raise ValueError("报告超过大小上限")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(data, encoding="utf-8")
    return target
