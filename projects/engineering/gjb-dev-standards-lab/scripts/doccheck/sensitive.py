"""敏感词清单加载与行级匹配检查。"""

from __future__ import annotations

import os
import re
from pathlib import Path

from .report import Issue, Report

ENV_VAR = "DOCS_SENSITIVE_WORDS"
DEFAULT_WORDS_FILE = ".sensitive-words.txt"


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
