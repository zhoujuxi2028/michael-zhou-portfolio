#!/usr/bin/env python3
"""gjb-dev-standards-lab 文档检查（REQ-GJB-03 T4）。

阻断项（退出码 1）：
  link       相对链接指向的文件/目录不存在
  anchor     锚点（#xxx）在目标 Markdown 中不存在（按 GitHub 规则生成锚点）
  table      表格行的列数与表头不一致
  vid        practice/verification.md 同一张表内 Vxx 编号重复
  sensitive  命中敏感词清单（报错不回显敏感词本身）
报告项（不阻断）：
  "待核对" 出现次数，按文件统计

敏感词清单来源（合并）：
  环境变量 DOCS_SENSITIVE_WORDS（换行或逗号分隔；CI 中来自仓库 Secret）
  --sensitive-file 指定的文件，默认 <root>/.sensitive-words.txt（已 .gitignore，不提交）
两处都没有时跳过敏感词检查并给出警告。

用法：python3 check_docs.py [root] [--sensitive-file PATH]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from doccheck.markdown import check_links
from doccheck.report import Report
from doccheck.sensitive import (
    DEFAULT_WORDS_FILE,
    ENV_VAR,
    check_sensitive,
    load_sensitive_words,
)
from doccheck.tables import check_tables, check_verification_ids

PENDING_MARK = "待核对"
VERIFICATION_FILE = Path("practice/verification.md")


def check(root: Path, sensitive_file: Path | None = None) -> Report:
    root = Path(root).resolve()
    report = Report()
    words = load_sensitive_words(root, sensitive_file)
    if not words:
        report.warnings.append(
            f"未配置敏感词清单（环境变量 {ENV_VAR} 或 {DEFAULT_WORDS_FILE}），已跳过敏感词检查"
        )
    cache: dict = {}
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        check_links(path, rel, text, cache, report)
        check_tables(rel, text, report)
        if Path(rel) == VERIFICATION_FILE:
            check_verification_ids(rel, text, report)
        if words:
            check_sensitive(rel, text, words, report)
        count = text.count(PENDING_MARK)
        if count:
            report.pending[rel] = count
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="gjb-dev-standards-lab 文档检查")
    parser.add_argument("root", nargs="?", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--sensitive-file", type=Path, default=None)
    args = parser.parse_args(argv)

    report = check(Path(args.root), sensitive_file=args.sensitive_file)
    for w in report.warnings:
        print(f"WARNING: {w}")
    for e in report.errors:
        print(e)
    total = sum(report.pending.values())
    print(f"待核对：{total} 处 / {len(report.pending)} 个文件（只统计，不阻断）")
    for rel, n in sorted(report.pending.items()):
        print(f"  {n:3d}  {rel}")
    if report.errors:
        print(f"FAIL：{len(report.errors)} 个问题")
        return 1
    print("OK：文档检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
