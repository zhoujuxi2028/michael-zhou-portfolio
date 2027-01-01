"""progress-dashboard 生成器、漂移校验与 dist 同步回归测试。"""

import copy
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "progress-dashboard" / "scripts"


def load_script(filename):
    name = "progress_dashboard_" + filename.removesuffix(".py")
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


generate_data = load_script("generate_data.py")
sync_dist = load_script("sync_dist.py")


class HelperTest(unittest.TestCase):
    def test_strip_md_removes_links_and_inline_markup(self):
        self.assertEqual(
            generate_data.strip_md("**粗体** `code` [链接](https://example.invalid)"),
            "粗体 code 链接",
        )

    def test_parse_table_lists_reads_until_non_table_line(self):
        header, rows = generate_data.parse_table_lists(
            [
                "| 编号 | 描述 |",
                "|------|------|",
                "| **REQ-X-01** | `说明` |",
                "",
                "| 忽略 | 之后 |",
            ]
        )
        self.assertEqual(header, ["编号", "描述"])
        self.assertEqual(rows, [["REQ-X-01", "说明"]])

    def test_build_requirements_merges_by_id_and_marks_sources(self):
        register = {
            "closed": [
                {
                    "id": "REQ-XX-01",
                    "title": "已登记",
                    "scope": "示例范围",
                    "type": "FR",
                    "priority": "P1",
                    "closeDateRaw": "2026-01-02",
                    "closeDate": "2026-01-02",
                    "pr": "#1",
                    "order": 0,
                }
            ],
            "entryRows": [],
            "activeCount": 0,
            "deferredCount": 0,
            "droppedCount": 0,
        }
        index = {
            "items": [
                {
                    "id": "REQ-XX-01",
                    "prefix": "XX",
                    "indexDescription": "索引描述一",
                    "oldId": "OLD-1",
                    "status": "✅",
                    "indexOrder": 0,
                },
                {
                    "id": "REQ-XX-02",
                    "prefix": "XX",
                    "indexDescription": "索引描述二",
                    "oldId": None,
                    "status": "✅ Verified",
                    "indexOrder": 1,
                },
            ],
            "prefixNames": {"XX": "示例项目"},
        }

        merged, index_only, register_only = generate_data.build_requirements(
            register, index
        )

        self.assertEqual([item["id"] for item in merged], ["REQ-XX-01", "REQ-XX-02"])
        self.assertEqual(index_only, ["REQ-XX-02"])
        self.assertEqual(register_only, [])
        self.assertEqual(
            merged[0]["sources"], ["req-register.md", "REQUIREMENTS-INDEX.md"]
        )
        self.assertEqual(merged[0]["oldId"], "OLD-1")
        self.assertEqual(merged[1]["sources"], ["REQUIREMENTS-INDEX.md"])
        self.assertEqual(merged[1]["type"], "—")
        self.assertEqual(merged[1]["priority"], "—")
        self.assertIsNone(merged[1]["closeDate"])
        self.assertEqual(merged[1]["status"], "✅ Verified")


class RepositoryDatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = generate_data.collect_data()
        cls.requirements = cls.data["requirements"]

    def test_totals_match_merged_requirements(self):
        totals = self.data["totals"]
        self.assertEqual(totals["requirements"], 53)
        self.assertEqual(totals["registerClosed"], 50)
        self.assertEqual(totals["indexRows"], 53)
        self.assertEqual(totals["indexOnly"], 3)
        self.assertEqual(totals["indexStatsTotal"], "51")
        self.assertEqual(totals["indexStatsLro"], "1")
        self.assertEqual(totals["dated"], 35)
        self.assertEqual(totals["missingDate"], 15)
        self.assertEqual(totals["missingPriority"], 2)
        self.assertEqual(totals["subprojects"], 10)
        self.assertEqual(totals["prefixCount"], 12)
        self.assertEqual(len(self.requirements), totals["requirements"])
        self.assertEqual(
            len({item["id"] for item in self.requirements}), len(self.requirements)
        )

    def test_status_distribution_matches_source_index(self):
        expected = {
            "✅": 49,
            "✅ Verified": 1,
            "✅ Stage 5 已合并 PR #208": 1,
            "✅ Stage 5 已合并 PR #210": 1,
            "✅ Stage 5 已合并 PR #215": 1,
        }
        self.assertEqual(self.data["totals"]["statusCounts"], expected)
        self.assertEqual(
            Counter(item["status"] for item in self.requirements), Counter(expected)
        )
        self.assertEqual(sum(expected.values()), 53)

    def test_index_only_items_are_marked_and_not_filled(self):
        index_only = [item for item in self.requirements if not item["inRegister"]]
        self.assertEqual(
            sorted(item["id"] for item in index_only),
            ["REQ-LRO-01", "REQ-LRO-02", "REQ-LRO-03"],
        )
        for item in index_only:
            with self.subTest(item=item["id"]):
                self.assertEqual(item["sources"], ["REQUIREMENTS-INDEX.md"])
                self.assertTrue(item["inIndex"])
                self.assertEqual(item["type"], "—")
                self.assertEqual(item["priority"], "—")
                self.assertEqual(item["closeDateRaw"], "—")
                self.assertEqual(item["pr"], "—")

    def test_every_requirement_records_its_sources(self):
        for item in self.requirements:
            with self.subTest(item=item["id"]):
                self.assertTrue(item["sources"])
                if item["inRegister"] and item["inIndex"]:
                    self.assertEqual(
                        item["sources"],
                        ["req-register.md", "REQUIREMENTS-INDEX.md"],
                    )

    def test_missing_fields_stay_dash_in_register_items(self):
        register_items = [item for item in self.requirements if item["inRegister"]]
        self.assertEqual(len(register_items), 50)
        missing_date = [item for item in register_items if item["closeDate"] is None]
        self.assertEqual(len(missing_date), 15)
        self.assertTrue(all(item["closeDateRaw"] == "—" for item in missing_date))
        missing_priority = [item for item in register_items if item["priority"] == "—"]
        self.assertEqual(
            [item["id"] for item in missing_priority], ["REQ-ANDT-001", "REQ-ANDT-002"]
        )

    def test_registered_dashboard_requirement_is_rendered(self):
        item = next(
            item for item in self.requirements if item["id"] == "REQ-REPO-05"
        )
        self.assertEqual(item["prefix"], "REPO")
        self.assertEqual(item["type"], "DEMO")
        self.assertEqual(item["priority"], "P2")
        self.assertEqual(item["closeDate"], "2027-01-01")
        self.assertEqual(item["pr"], "#217")
        self.assertEqual(item["status"], "✅")
        self.assertEqual(
            item["sources"], ["req-register.md", "REQUIREMENTS-INDEX.md"]
        )

    def test_discrepancies_are_reported_without_inference(self):
        self.assertEqual(
            [item["tag"] for item in self.data["discrepancies"]],
            ["数量口径", "索引独有", "字段缺失", "汇总表", "学习进度", "状态口径"],
        )
        self.assertEqual(len(self.data["discrepancies"]), 6)
        for item in self.data["discrepancies"]:
            with self.subTest(tag=item["tag"]):
                self.assertTrue(item["detail"])
                self.assertTrue(item["sources"])

    def test_generated_at_is_iso_date(self):
        self.assertRegex(self.data["generatedAt"], r"^\d{4}-\d{2}-\d{2}$")

    def test_committed_data_matches_repository_sources(self):
        ok, detail = generate_data.check_drift(self.data)
        self.assertTrue(ok, detail)


class DriftCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = generate_data.collect_data()

    def test_check_drift_detects_changed_content(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data.js"
            path.write_text(generate_data.render_data(self.data), encoding="utf-8")
            ok, detail = generate_data.check_drift(self.data, path)
            self.assertTrue(ok, detail)

            changed = copy.deepcopy(self.data)
            changed["totals"]["requirements"] += 1
            path.write_text(generate_data.render_data(changed), encoding="utf-8")
            ok, detail = generate_data.check_drift(self.data, path)
            self.assertFalse(ok)
            self.assertIn("totals", detail)

    def test_check_drift_ignores_generated_at(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data.js"
            changed = copy.deepcopy(self.data)
            changed["generatedAt"] = "1999-01-01"
            path.write_text(generate_data.render_data(changed), encoding="utf-8")
            ok, detail = generate_data.check_drift(self.data, path)
            self.assertTrue(ok, detail)

    def test_check_drift_rejects_bad_header_or_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data.js"
            path.write_text("window.__PROGRESS_DATA__ = {};", encoding="utf-8")
            ok, detail = generate_data.check_drift(self.data, path)
            self.assertFalse(ok)
            self.assertIn("头部", detail)

            path.write_text(generate_data.HEADER + "{broken};", encoding="utf-8")
            ok, detail = generate_data.check_drift(self.data, path)
            self.assertFalse(ok)
            self.assertIn("JSON", detail)

    def test_cli_check_mode_succeeds_on_repository_data(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "generate_data.py"), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK", result.stdout)


class SyncDistTest(unittest.TestCase):
    def test_sync_copies_published_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "dist"
            written = sync_dist.sync(dest)
            self.assertEqual(
                sorted(path.name for path in written), sorted(sync_dist.FILES)
            )
            for name in sync_dist.FILES:
                with self.subTest(name=name):
                    self.assertEqual(
                        (dest / name).read_bytes(),
                        (ROOT / "progress-dashboard" / name).read_bytes(),
                    )


if __name__ == "__main__":
    unittest.main()
