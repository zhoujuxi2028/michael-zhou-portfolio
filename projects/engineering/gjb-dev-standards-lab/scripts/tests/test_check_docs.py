"""check_docs.py 的单元测试（标准库 unittest，无第三方依赖）。

运行：python3 -m unittest discover -s projects/engineering/gjb-dev-standards-lab/scripts/tests -v
"""

import os
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_docs  # noqa: E402


class DocsTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._env = os.environ.pop(check_docs.ENV_VAR, None)

    def tearDown(self):
        if self._env is not None:
            os.environ[check_docs.ENV_VAR] = self._env
        else:
            os.environ.pop(check_docs.ENV_VAR, None)
        self._tmp.cleanup()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
        return path

    def run_check(self, sensitive_file=None):
        return check_docs.check(self.root, sensitive_file=sensitive_file)

    def rules(self, report):
        return sorted({e.rule for e in report.errors})


class TestLinks(DocsTestCase):
    def test_clean_docs_pass(self):
        self.write("a.md", """
            # 标题

            见 [b](b.md) 和 [本节](#标题)。
            """)
        self.write("b.md", "# B\n")
        report = self.run_check()
        self.assertEqual(report.errors, [])

    def test_broken_file_link_fails(self):
        self.write("a.md", "见 [缺失](missing.md)\n")
        report = self.run_check()
        self.assertEqual(self.rules(report), ["link"])
        self.assertEqual(report.errors[0].line, 1)

    def test_broken_anchor_fails(self):
        self.write("a.md", "[x](b.md#不存在)\n")
        self.write("b.md", "# 存在\n")
        self.assertEqual(self.rules(self.run_check()), ["anchor"])

    def test_cjk_heading_with_fullwidth_parens_anchor(self):
        # GitHub 生成锚点时去掉全角括号等标点，保留中文
        self.write("a.md", """
            ## 负向验证（门禁能抓什么）

            [跳转](#负向验证门禁能抓什么)
            """)
        self.assertEqual(self.run_check().errors, [])

    def test_heading_with_code_and_dots(self):
        self.write("a.md", """
            ### 5.4 门禁也要自测 `test-gate.sh`

            [x](#54-门禁也要自测-test-gatesh)
            """)
        self.assertEqual(self.run_check().errors, [])

    def test_duplicate_heading_gets_suffix(self):
        self.write("a.md", """
            ## 要点
            ## 要点

            [x](#要点-1)
            """)
        self.assertEqual(self.run_check().errors, [])

    def test_link_to_directory_ok(self):
        (self.root / "practice").mkdir()
        self.write("a.md", "[p](practice/)\n")
        self.assertEqual(self.run_check().errors, [])

    def test_external_and_mailto_ignored(self):
        self.write("a.md", "[x](https://example.com/no) [m](mailto:a@b.c) <https://x.y>\n")
        self.assertEqual(self.run_check().errors, [])

    def test_links_in_code_ignored(self):
        self.write("a.md", """
            `[x](missing.md)`

            ```
            [y](missing.md)
            ```
            """)
        self.assertEqual(self.run_check().errors, [])


class TestTables(DocsTestCase):
    def test_column_mismatch_fails(self):
        self.write("a.md", """
            | A | B |
            |---|---|
            | 1 | 2 | 3 |
            """)
        report = self.run_check()
        self.assertEqual(self.rules(report), ["table"])
        self.assertEqual(report.errors[0].line, 3)

    def test_escaped_pipe_not_counted(self):
        self.write("a.md", r"""
            | A | B |
            |---|---|
            | a \| b | 2 |
            """)
        self.assertEqual(self.run_check().errors, [])

    def test_table_in_code_fence_ignored(self):
        self.write("a.md", """
            ```text
            | A | B |
            |---|---|
            | 1 |
            ```
            """)
        self.assertEqual(self.run_check().errors, [])


class TestVerificationIds(DocsTestCase):
    def test_duplicate_v_id_fails(self):
        self.write("practice/verification.md", """
            | ID | 结论 |
            |----|------|
            | V01 | a |
            | V01 | b |
            """)
        report = self.run_check()
        self.assertEqual(self.rules(report), ["vid"])
        self.assertEqual(report.errors[0].line, 4)

    def test_duplicate_v_id_across_tables_fails(self):
        # 回归：#152 把门禁规则编号写成 V21，与 §1 已有的 V21 重号（不同表）
        self.write("practice/verification.md", """
            ## 1. GJB 438

            | ID | 结论 |
            |----|------|
            | V21 | 438C 重点修改文档 |

            ## 3. GJB 8114

            | ID | 结论 |
            |----|------|
            | V21 | 门禁规则编号 |
            """)
        report = self.run_check()
        self.assertEqual(self.rules(report), ["vid"])
        self.assertEqual(report.errors[0].line, 11)

    def test_v_id_reused_in_pending_section_ok(self):
        # 未决项表按 ID 引用已有条目（表头第二列不是"结论"），不算重复
        self.write("practice/verification.md", """
            ## 1. 结论

            | ID | 结论 |
            |----|------|
            | V01 | a |

            ## 4. 未决项

            | ID | 未决问题 |
            |----|----------|
            | V01 | 核对 |
            """)
        self.assertEqual(self.run_check().errors, [])

    def test_pending_reference_to_unknown_v_id_fails(self):
        self.write("practice/verification.md", """
            | ID | 结论 |
            |----|------|
            | V01 | a |

            | ID | 未决问题 |
            |----|----------|
            | V09 | 核对 |
            """)
        report = self.run_check()
        self.assertEqual(self.rules(report), ["vid"])
        self.assertEqual(report.errors[0].line, 7)


class TestSensitiveWords(DocsTestCase):
    def test_env_words_fail(self):
        os.environ[check_docs.ENV_VAR] = "示例公司\nACME"
        self.write("a.md", "这里提到 acme 的岗位\n")
        report = self.run_check()
        self.assertEqual(self.rules(report), ["sensitive"])
        # 报错信息不回显敏感词本身，避免在公开 CI 日志里泄露
        self.assertNotIn("acme", report.errors[0].message.lower())

    def test_file_words_fail(self):
        words = self.write("words.txt", "# 注释行\n示例公司\n")
        self.write("a.md", "示例公司的 JD\n")
        report = self.run_check(sensitive_file=words)
        self.assertEqual(self.rules(report), ["sensitive"])

    def test_no_word_list_skips_with_warning(self):
        self.write("a.md", "任何内容\n")
        report = self.run_check(sensitive_file=self.root / "absent.txt")
        self.assertEqual(report.errors, [])
        self.assertTrue(any("敏感词" in w for w in report.warnings))


class TestPendingCount(DocsTestCase):
    def test_pending_counted_not_failing(self):
        self.write("a.md", "结论 A（待核对）\n结论 B（待核对）\n")
        self.write("b.md", "结论 C 待核对\n")
        report = self.run_check()
        self.assertEqual(report.errors, [])
        self.assertEqual(report.pending, {"a.md": 2, "b.md": 1})


class TestCli(DocsTestCase):
    def test_exit_codes(self):
        self.write("a.md", "# ok\n")
        self.assertEqual(check_docs.main([str(self.root)]), 0)
        self.write("b.md", "[x](missing.md)\n")
        self.assertEqual(check_docs.main([str(self.root)]), 1)


if __name__ == "__main__":
    unittest.main()
