#!/usr/bin/env python3
"""check_sensitive.py 单元测试（REQ-REPO-04）。"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_sensitive  # noqa: E402


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class SensitiveScanTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {}, clear=True)
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()
        self.tmp.cleanup()

    def scan(self, words: list[str]):
        return check_sensitive.scan(self.root, words)

    def test_ascii_word_boundary(self) -> None:
        write(self.root, "doc.md", "ACME Corp\nacmefoo\n")
        _, issues = self.scan(["acme"])
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].line, 1)
        self.assertNotIn("acme", str(issues[0]).lower())

    def test_chinese_substring(self) -> None:
        write(self.root, "doc.md", "星河科技\n")
        _, issues = self.scan(["星河"])
        self.assertEqual(len(issues), 1)

    def test_case_insensitive(self) -> None:
        write(self.root, "doc.md", "AcMe\n")
        _, issues = self.scan(["acme"])
        self.assertEqual(len(issues), 1)

    def test_skip_lockfile(self) -> None:
        write(self.root, "package-lock.json", '{"name":"acme"}\n')
        _, issues = self.scan(["acme"])
        self.assertEqual(issues, [])

    def test_skip_excluded_dir(self) -> None:
        write(self.root, "node_modules/pkg/readme.md", "acme\n")
        write(self.root, "build/readme.md", "acme\n")
        _, issues = self.scan(["acme"])
        self.assertEqual(issues, [])

    def test_skip_binary_and_unknown_ext(self) -> None:
        (self.root / "image.png").write_bytes(b"acme\x00")
        write(self.root, "data.bin", "acme\n")
        _, issues = self.scan(["acme"])
        self.assertEqual(issues, [])

    def test_count_multiple_hits_in_line(self) -> None:
        write(self.root, "doc.md", "acme and contoso\n")
        _, issues = self.scan(["acme", "contoso"])
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].hits, 2)

    def test_no_words_configured(self) -> None:
        write(self.root, "doc.md", "acme\n")
        self.assertEqual(check_sensitive.main([str(self.root)]), 0)

    def test_words_file(self) -> None:
        write(self.root, "doc.md", "contoso\n")
        words_file = self.root / "words.txt"
        words_file.write_text("contoso\n", encoding="utf-8")
        words = check_sensitive.load_words(self.root, words_file)
        self.assertEqual(words, ["contoso"])


if __name__ == "__main__":
    unittest.main()
