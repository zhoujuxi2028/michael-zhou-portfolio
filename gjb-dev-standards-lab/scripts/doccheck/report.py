"""Issue / Report 数据结构。"""

from __future__ import annotations

from dataclasses import dataclass, field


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
