#!/usr/bin/env python3
"""仓库级敏感标识检查（REQ-REPO-04）。

扫描全仓库文本文件，命中公司名 / 平台名 / 团队标识时退出 1。
清单来源：环境变量 DOCS_SENSITIVE_WORDS（CI Secret）或根目录 .sensitive-words.txt（忽略提交）。
报错不回显具体词，只给出文件、行号和命中数量。

用法：
    python3 scripts/check_sensitive.py [root]
    python3 scripts/check_sensitive.py . --words-file /tmp/words.txt

匹配规则：
- ASCII 词条按词边界匹配，避免短词命中更长的单词；
- 中文/混合词条按子串匹配；
- 跳过 lockfile、构建产物、二进制与常见生成目录。
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ENV_VAR = "DOCS_SENSITIVE_WORDS"
DEFAULT_WORDS_FILE = ".sensitive-words.txt"

SKIP_DIRS = {
    ".git", ".gradle", ".idea", ".next", ".venv", ".claude",
    "__pycache__", "build", "coverage", "dist", "node_modules", "target", "venv",
}
SKIP_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "composer.lock",
    "Cargo.lock", "poetry.lock", "go.sum", "Pipfile.lock",
}
TEXT_EXTENSIONS = {
    ".bash", ".c", ".conf", ".cpp", ".cs", ".css", ".go", ".gradle", ".h",
    ".hcl", ".hpp", ".html", ".ini", ".java", ".js", ".json", ".jsx", ".kt",
    ".kts", ".md", ".properties", ".py", ".rb", ".rs", ".scss", ".sh", ".sql",
    ".tf", ".tfvars", ".toml", ".ts", ".tsx", ".txt", ".vue", ".xml", ".yaml",
    ".yml",
}
ASCII_TERM_RE = re.compile(r"^[a-z0-9][a-z0-9 ._+@/-]*$")


@dataclass
class Issue:
    path: str
    line: int
    hits: int

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: 命中 {self.hits} 个敏感词（清单不公开）"


def load_words(root: Path, words_file: Path | None = None) -> list[str]:
    raw = re.split(r"[\n,]", os.environ.get(ENV_VAR, ""))
    path = words_file if words_file is not None else root / DEFAULT_WORDS_FILE
    if path.is_file():
        raw.extend(
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if not line.lstrip().startswith("#")
        )
    return sorted({w.strip().lower() for w in raw if w.strip()})


def build_matchers(words: list[str]) -> tuple[list[re.Pattern[str]], list[str]]:
    regexes: list[re.Pattern[str]] = []
    substrings: list[str] = []
    for word in words:
        if ASCII_TERM_RE.fullmatch(word):
            regexes.append(
                re.compile(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])")
            )
        else:
            substrings.append(word)
    return regexes, substrings


def iter_text_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            path = Path(dirpath) / name
            if name in SKIP_FILES or name == DEFAULT_WORDS_FILE:
                continue
            if name.endswith((".min.js", ".map")):
                continue
            if path.suffix.lower() not in TEXT_EXTENSIONS:
                continue
            yield path


def scan(root: Path, words: list[str]) -> tuple[int, list[Issue]]:
    regexes, substrings = build_matchers(words)
    if not words:
        return 0, []

    scanned = 0
    issues: list[Issue] = []
    for path in iter_text_files(root):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "\x00" in text:
            continue
        scanned += 1
        rel = path.relative_to(root).as_posix()
        for no, line in enumerate(text.splitlines(), start=1):
            low = line.lower()
            hits = sum(1 for pattern in regexes if pattern.search(low))
            hits += sum(1 for word in substrings if word in low)
            if hits:
                issues.append(Issue(rel, no, hits))
    return scanned, issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="仓库级敏感标识检查")
    parser.add_argument("root", nargs="?", default=".", help="仓库根目录（默认 .）")
    parser.add_argument("--words-file", type=Path, default=None)
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    words = load_words(root, args.words_file)
    if not words:
        print(
            f"WARNING: 未配置敏感词清单（环境变量 {ENV_VAR} 或 {DEFAULT_WORDS_FILE}），已跳过扫描",
            file=sys.stderr,
        )
        return 0

    scanned, issues = scan(root, words)
    for issue in issues:
        print(issue)
    if issues:
        print(f"FAIL：{len(issues)} 处命中（扫描 {scanned} 个文件）")
        return 1
    print(f"OK：敏感标识检查通过（扫描 {scanned} 个文件，词条 {len(words)} 个）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
