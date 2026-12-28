"""表格列数检查与 verification 编号检查。"""

from __future__ import annotations

import re

from .markdown import content_lines
from .report import Issue, Report

TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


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
                    Issue(rel, no, "table", f"列数 {len(cells)} 与表头 {width}  不一致")
                )


def check_verification_ids(rel: str, text: str, report: Report) -> None:
    """定义表（表头第二列为"结论"）中的 Vxx 全文件唯一；其他表的 Vxx 视为引用， 必须已定义。"""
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
