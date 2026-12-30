"""V4 离线批量回放、报告趋势、质量门禁与 CLI 契约测试（不调用模型/网络）。"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from lab import replay
from lab.catalog import TITLES
from rag.config import ROOT

DATASET = ROOT / "datasets" / "v4-replay-v1.json"
SCRIPT = ROOT / "scripts" / "v4_replay.py"
NOW = "2026-01-01T00:00:00Z"
COMMIT = "abc123"
PLATFORM = {"python": "3.13.12", "platform": "test"}


def load():
    return replay.load_dataset(DATASET)


def run(dataset=None):
    return replay.run_replay(
        load() if dataset is None else dataset,
        commit=COMMIT,
        now=NOW,
        platform_info=PLATFORM,
    )


def test_dataset_version_coverage_digest_and_all_cases_pass():
    dataset = load()
    assert dataset["dataset_version"] == "v4-replay-v1"
    assert len(dataset["cases"]) == 18
    scenarios = {}
    for case in dataset["cases"]:
        scenarios.setdefault(case["scenario"], set()).add(case["kind"])
    assert set(scenarios) == set(TITLES)
    for scenario, kinds in scenarios.items():
        assert {"normal", "boundary"} <= kinds, scenario
    digest = replay.dataset_digest(dataset)
    assert len(digest) == 64 and all(c in "0123456789abcdef" for c in digest)

    report = run(dataset)
    assert report["report_schema"] == "v4-replay-report-1"
    h = report["header"]
    assert h["commit"] == COMMIT
    assert h["dataset_version"] == "v4-replay-v1"
    assert h["dataset_digest"] == digest
    assert h["config"] == {"mode": "fixed", "model_calls": 0, "python": "3.13.12", "platform": "test"}
    assert (h["planned_cases"], h["completed_cases"], h["passed_cases"], h["failed_cases"]) == (18, 18, 18, 0)
    assert h["started_at"] == h["finished_at"] == NOW
    assert report["trend"] is None
    assert report["gate"] == {"evaluated": True, "passed": True, "reasons": []}
    assert all(c["pass"] is True and c["failures"] == [] for c in report["cases"])
    assert [c["case_id"] for c in report["cases"]] == [c["id"] for c in dataset["cases"]]
    first = report["cases"][0]
    assert set(first) == {"case_id", "scenario", "kind", "pass", "failures", "trace", "actual"}
    assert set(first["trace"]) == {
        "dataset_version",
        "dataset_digest",
        "input_digest",
        "expected_digest",
        "actual_digest",
    }
    assert set(first["actual"]) == {
        "status",
        "facts",
        "citation_sources",
        "warnings",
        "error",
        "draft_sha256",
        "draft_excerpt",
    }


def test_dataset_validation_rejects_bad_shapes(tmp_path):
    base = load()

    def bad(mutator):
        d = copy.deepcopy(base)
        mutator(d)
        with pytest.raises(ValueError):
            replay.load_dataset(d)

    bad(lambda d: d.update(dataset_version="v0"))
    bad(lambda d: d.update(extra=1))
    bad(lambda d: d["cases"].append(copy.deepcopy(d["cases"][0])))
    bad(lambda d: d["cases"][0].update(scenario="unknown"))
    bad(lambda d: d["cases"][0].update(kind="weird"))
    bad(lambda d: d["cases"][0].pop("input"))
    bad(lambda d: d["cases"][0]["expect"].pop("status"))
    bad(lambda d: d["cases"][0]["expect"].update(unknown="x"))
    bad(lambda d: d["cases"][0].update(expect={"status": "review"}))
    bad(lambda d: d["cases"][1].update(expect={"status": "review", "error_contains": ["x"]}))
    bad(lambda d: d["cases"][1].update(expect={"status": "needs_input", "facts": {}}))
    bad(lambda d: d["cases"][1].update(expect={"status": "needs_input", "error_contains": []}))
    bad(lambda d: d["cases"][0].update(id="bad id"))
    p = tmp_path / "bad.json"
    p.write_text("{not-json", encoding="utf-8")
    with pytest.raises(ValueError):
        replay.load_dataset(p)


def test_run_replay_is_deterministic_and_traceable():
    first = run()
    second = run()
    assert first == second
    by_id = {c["case_id"]: c for c in first["cases"]}
    assert by_id["knowledge_normal_1"]["actual"]["citation_sources"] == ["差旅报销制度.md"]
    assert by_id["qa_boundary_1"]["actual"]["status"] == "needs_input"
    assert by_id["qa_boundary_1"]["actual"]["error"] == "JUnit 格式不完整"
    assert by_id["analytics_normal_1"]["actual"]["facts"] == {"counts": {"A01": 2, "A02": 1}}


def test_expectation_mismatches_fail_and_gate_blocks():
    dataset = load()
    normal = next(c for c in dataset["cases"] if c["id"] == "knowledge_normal_1")
    normal["expect"]["draft_contains"] = ["__missing__"]
    report = run(dataset)
    case = next(c for c in report["cases"] if c["case_id"] == "knowledge_normal_1")
    assert case["pass"] is False
    assert "draft_contains:0" in case["failures"]
    assert report["header"]["failed_cases"] == 1
    assert report["gate"]["passed"] is False
    assert any("failed_cases" in r for r in report["gate"]["reasons"])

    dataset2 = load()
    boundary = next(c for c in dataset2["cases"] if c["id"] == "qa_boundary_1")
    boundary["expect"]["error_contains"] = ["__other__"]
    report2 = run(dataset2)
    case2 = next(c for c in report2["cases"] if c["case_id"] == "qa_boundary_1")
    assert case2["pass"] is False
    assert "error_contains:0" in case2["failures"]

    dataset3 = load()
    exp = next(c for c in dataset3["cases"] if c["id"] == "expense_normal_1")
    exp["expect"]["facts"] = {"cap": 1, "approved": "0", "excess": "0"}
    case3 = next(c for c in run(dataset3)["cases"] if c["case_id"] == "expense_normal_1")
    assert "facts" in case3["failures"]

    dataset4 = load()
    q = next(c for c in dataset4["cases"] if c["id"] == "qa_normal_1")
    q["expect"]["status"] = "needs_input"
    q["expect"] = {"status": "needs_input", "error_contains": ["x"]}
    case4 = next(c for c in run(dataset4)["cases"] if c["case_id"] == "qa_normal_1")
    assert "status" in case4["failures"]


def test_trend_categories_and_gate_regression():
    good = run()
    bad_dataset = load()
    exp = next(c for c in bad_dataset["cases"] if c["id"] == "expense_normal_1")
    exp["expect"]["facts"] = {"cap": 1, "approved": "0", "excess": "0"}
    bad = run(bad_dataset)

    regressed = replay.compare_reports(good, bad)
    assert regressed["regressed"] == ["expense_normal_1"]
    assert regressed["counts"]["regressed"] == 1
    assert regressed["baseline_commit"] == COMMIT
    assert regressed["baseline_dataset_version"] == "v4-replay-v1"

    fixed = replay.compare_reports(bad, good)
    assert fixed["fixed"] == ["expense_normal_1"]
    assert fixed["counts"]["fixed"] == 1

    smaller = load()
    removed_case = smaller["cases"].pop()
    small_report = run(smaller)
    removed = replay.compare_reports(good, small_report)
    assert removed["removed"] == [removed_case["id"]]
    assert removed["counts"]["removed"] == 1
    new = replay.compare_reports(small_report, good)
    assert new["new"] == [removed_case["id"]]
    assert new["counts"]["new"] == 1

    gate = replay.evaluate_gate(bad, good)
    assert gate["passed"] is False
    assert "regressed:expense_normal_1" in gate["reasons"]

    bad_baseline = {"report_schema": "wrong"}
    with pytest.raises(ValueError):
        replay.compare_reports(bad_baseline, good)
    gate_bad_base = replay.evaluate_gate(good, bad_baseline)
    assert gate_bad_base == {
        "evaluated": True,
        "passed": False,
        "reasons": ["invalid_baseline"],
    }


def test_gate_invalid_report_and_write_report(tmp_path):
    report = run()
    assert replay.evaluate_gate(report)["passed"] is True
    broken = copy.deepcopy(report)
    broken["header"]["passed_cases"] = 17
    assert replay.evaluate_gate(broken) == {
        "evaluated": True,
        "passed": False,
        "reasons": ["invalid_report"],
    }
    out = replay.write_report(tmp_path / "nested" / "report.json", report)
    assert out.exists()
    assert json.loads(out.read_text(encoding="utf-8")) == report


def _cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=30,
    )


def test_cli_success_failure_and_dataset_error(tmp_path):
    out = tmp_path / "ok.json"
    ok = _cli("--dataset", str(DATASET), "--out", str(out), "--gate", "--json")
    assert ok.returncode == 0, ok.stderr
    summary = json.loads(ok.stdout)
    assert summary["gate"]["passed"] is True
    assert summary["out"] == str(out)
    assert "draft" not in ok.stdout
    assert out.exists()
    assert json.loads(out.read_text(encoding="utf-8"))["report_schema"] == "v4-replay-report-1"

    bad_dataset = load()
    next(c for c in bad_dataset["cases"] if c["id"] == "expense_normal_1")["expect"]["facts"] = {
        "cap": 1,
        "approved": "0",
        "excess": "0",
    }
    bad_path = tmp_path / "bad-dataset.json"
    bad_path.write_text(json.dumps(bad_dataset, ensure_ascii=False), encoding="utf-8")
    bad_out = tmp_path / "bad-report.json"
    failed = _cli("--dataset", str(bad_path), "--out", str(bad_out), "--gate", "--json")
    assert failed.returncode == 1
    assert bad_out.exists()
    assert json.loads(failed.stdout)["gate"]["passed"] is False

    no_gate = _cli("--dataset", str(bad_path), "--out", str(tmp_path / "nogate.json"), "--json")
    assert no_gate.returncode == 0

    error = _cli("--dataset", str(tmp_path / "missing.json"), "--out", str(tmp_path / "x.json"))
    assert error.returncode == 2


def test_ci_runs_replay_gate_before_demo():
    text = (ROOT.parents[2] / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    gate = "python scripts/v4_replay.py --dataset datasets/v4-replay-v1.json --gate"
    demo = "python scripts/demo.py"
    assert gate in text and demo in text
    assert text.index(gate) < text.index(demo)
