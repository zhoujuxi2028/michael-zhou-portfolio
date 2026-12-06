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
import os
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ENV_VAR = "DOCS_SENSITIVE_WORDS"
DEFAULT_WORDS_FILE = ".sensitive-words.txt"
PENDING_MARK = "待核对"
VERIFICATION_FILE = Path("practice/verification.md")

LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
SKIP_SCHEMES = ("http://", "https://", "mailto:", "tel:", "ftp://")


@dataclass
class Issue:
    path: str
    line: int
    rule: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: [{self.rule}] {self.message}"


@dataclass
class Report:
    errors: list[Issue] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    pending: dict[str, int] = field(default_factory=dict)


# ---------- Markdown 预处理 ----------

def content_lines(text: str):
    """逐行产出 (行号, 原文)；跳过围栏代码块。"""
    in_fence = False
    for no, line in enumerate(text.splitlines(), start=1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        yield no, line


def strip_inline_code(line: str) -> str:
    return INLINE_CODE_RE.sub("", line)


def github_slug(heading: str) -> str:
    """近似 github-slugger：小写；只保留字母/数字/中文、空格、连字符、下划线；空格转连字符。"""
    text = INLINE_CODE_RE.sub(lambda m: m.group(2), heading)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # 链接只留文字
    text = re.sub(r"(\*\*|__|\*|~~)(.+?)\1", r"\2", text)  # 粗体/斜体/删除线
    out = []
    for ch in text.lower():
        if ch in "-_ " or unicodedata.category(ch)[0] in ("L", "N", "M"):
            out.append(ch)
    return "".join(out).replace(" ", "-")


def anchors_of(text: str) -> set[str]:
    seen: Counter[str] = Counter()
    result = set()
    for _, line in content_lines(text):
        m = HEADING_RE.match(line)
        if not m:
            continue
        slug = github_slug(m.group(2))
        result.add(slug if seen[slug] == 0 else f"{slug}-{seen[slug]}")
        seen[slug] += 1
    return result


# ---------- 各项检查 ----------

def check_links(path: Path, rel: str, text: str, cache: dict, report: Report) -> None:
    for no, line in content_lines(text):
        for target in LINK_RE.findall(strip_inline_code(line)):
            if target.startswith(SKIP_SCHEMES):
                continue
            file_part, _, anchor = target.partition("#")
            dest = (path.parent / file_part).resolve() if file_part else path
            if file_part and not dest.exists():
                report.errors.append(Issue(rel, no, "link", f"链接目标不存在：{target}"))
                continue
            if anchor and dest.is_file() and dest.suffix == ".md":
                if dest not in cache:
                    cache[dest] = anchors_of(dest.read_text(encoding="utf-8"))
                if anchor.lower() not in cache[dest]:
                    report.errors.append(Issue(rel, no, "anchor", f"锚点不存在：{target}"))


def split_row(line: str) -> list[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return re.split(r"(?<!\\)\|", body)


def iter_tables(text: str):
    """产出每张表：[(行号, 单元格列表), ...]，首项是表头（不含分隔行）。"""
    lines = list(content_lines(text))
    i = 0
    while i < len(lines) - 1:
        no, line = lines[i]
        nxt_no, nxt = lines[i + 1]
        if "|" in line and nxt_no == no + 1 and TABLE_SEP_RE.match(nxt):
            table = [(no, split_row(line))]
            j = i + 2
            while (
                j < len(lines)
                and lines[j][0] == lines[j - 1][0] + 1
                and "|" in lines[j][1]
            ):
                table.append((lines[j][0], split_row(lines[j][1])))
                j += 1
            yield table
            i = j
        else:
            i += 1


def check_tables(rel: str, text: str, report: Report) -> None:
    for table in iter_tables(text):
        width = len(table[0][1])
        for no, cells in table[1:]:
            if len(cells) != width:
                report.errors.append(
                    Issue(rel, no, "table", f"列数 {len(cells)} 与表头 {width} 不一致")
                )


def check_verification_ids(rel: str, text: str, report: Report) -> None:
    """定义表（表头第二列为"结论"）中的 Vxx 全文件唯一；其他表的 Vxx 视为引用，必须已定义。"""
    defined: dict[str, int] = {}
    references: list[tuple[int, str]] = []
    for table in iter_tables(text):
        header = [c.strip() for c in table[0][1]]
        is_definition = len(header) > 1 and header[1] == "结论"
        for no, cells in table[1:]:
            vid = cells[0].strip() if cells else ""
            if not re.fullmatch(r"V\d+", vid):
                continue
            if not is_definition:
                references.append((no, vid))
            elif vid in defined:
                report.errors.append(
                    Issue(rel, no, "vid", f"编号 {vid} 重复（首次定义在第 {defined[vid]} 行）")
                )
            else:
                defined[vid] = no
    for no, vid in references:
        if vid not in defined:
            report.errors.append(Issue(rel, no, "vid", f"引用的编号 {vid} 未定义"))


def load_sensitive_words(root: Path, sensitive_file: Path | None) -> list[str]:
    words = re.split(r"[\n,]", os.environ.get(ENV_VAR, ""))
    path = sensitive_file if sensitive_file is not None else root / DEFAULT_WORDS_FILE
    if path.is_file():
        words += [
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if not line.lstrip().startswith("#")
        ]
    return sorted({w.strip().lower() for w in words if w.strip()})


def check_sensitive(rel: str, text: str, words: list[str], report: Report) -> None:
    for no, line in enumerate(text.splitlines(), start=1):
        low = line.lower()
        hits = sum(1 for w in words if w in low)
        if hits:
            report.errors.append(
                Issue(rel, no, "sensitive", f"命中 {hits} 个敏感词（清单不公开，请本地运行查看）")
            )


# ---------- 入口 ----------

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
