"""Markdown 预处理与相对链接 / 锚点检查。"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from pathlib import Path

from .report import Issue, Report

LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SKIP_SCHEMES = ("http://", "https://", "mailto:", "tel:", "ftp://")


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
