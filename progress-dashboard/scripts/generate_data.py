#!/usr/bin/env python3
"""Build progress-dashboard/data.js from the repository's markdown sources.

Every displayed status, date and conclusion is copied from a source file.
Nothing is inferred; missing values stay as "—".
"""

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parents[1] / "data.js"
HEADER = (
    "// 由 progress-dashboard/scripts/generate_data.py 从仓库文档生成；请勿手工编辑。\n"
    "window.__PROGRESS_DATA__ = "
)


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def strip_md(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return text.replace("**", "").replace("`", "").strip()


def is_separator(cells):
    return all(re.fullmatch(r":?-{2,}:?", (c or "").strip()) for c in cells)


def parse_table_lists(lines):
    header = None
    rows = []
    for ln in lines:
        stripped = ln.strip()
        if not stripped.startswith("|"):
            if header is not None and rows:
                break
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if is_separator(cells):
            continue
        if header is None:
            header = [strip_md(c) for c in cells]
            continue
        if len(cells) < len(header):
            cells += [""] * (len(header) - len(cells))
        rows.append([strip_md(c) for c in cells[: len(header)]])
    return (header or []), rows


def section_between(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


def parse_register():
    text = read("docs/requirements/req-register.md")
    active = section_between(text, "## 3. 活跃需求台账（Active Requirements）", "## 4.")
    deferred = section_between(text, "## 4. 延期需求（Deferred Requirements）", "## 5.")
    closed_sec = section_between(text, "## 5. 已关闭需求历史（Closed Requirements）", "## 6.")
    dropped = section_between(text, "## 6. 已废弃需求（Dropped Requirements）", "## 7.")

    def req_rows(sec):
        return [ln for ln in sec.splitlines() if ln.startswith("| REQ-")]

    closed = []
    for order, ln in enumerate(req_rows(closed_sec)):
        cells = [c.strip() for c in ln.strip("|").split("|")]
        rid, title, scope, rtype, pri, closed_raw, pr = cells[:7]
        m = re.match(r"(\d{4}-\d{2}-\d{2})", closed_raw)
        closed.append(
            {
                "id": rid,
                "title": strip_md(title),
                "scope": scope,
                "type": rtype,
                "priority": pri,
                "closeDateRaw": closed_raw,
                "closeDate": m.group(1) if m else None,
                "pr": strip_md(pr),
                "order": order,
            }
        )

    entry_rows = []
    entry_sec = section_between(text, "## 7. 项目级需求入口", "## 8.")
    for ln in entry_sec.splitlines():
        if ln.startswith("| `"):
            cells = [c.strip() for c in ln.strip("|").split("|")]
            entry_rows.append(
                {
                    "prefix": cells[0].strip("`"),
                    "path": cells[1].strip("`"),
                    "active": cells[2],
                    "recent": cells[3],
                }
            )

    return {
        "closed": closed,
        "entryRows": entry_rows,
        "activeCount": len(req_rows(active)),
        "deferredCount": len(req_rows(deferred)),
        "droppedCount": len(req_rows(dropped)),
    }


def parse_index():
    text = read("docs/REQUIREMENTS-INDEX.md")
    m = re.search(r"最后更新：\s*(\d{4}-\d{2}-\d{2})", text)
    updated = m.group(1) if m else None

    stats = {}
    stats_sec = section_between(text, "## 统计", "\n---")
    for ln in stats_sec.splitlines():
        if ln.startswith("|"):
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if len(cells) == 3 and cells[0] != "项目前缀" and not is_separator(cells):
                stats[strip_md(cells[0])] = (cells[1], strip_md(cells[2]))

    body = "## CMP" + text.split("## CMP", 1)[1].split("## 新增需求登记流程", 1)[0]
    prefix_names = {}
    items = []
    current = None
    cols = None
    order = 0
    for ln in body.splitlines():
        heading = re.match(r"^##\s+([A-Z]{2,4})\s+—\s+(.+)$", ln)
        if heading:
            current = heading.group(1)
            prefix_names[current] = heading.group(2).strip()
            cols = None
            continue
        if current is None:
            continue
        if ln.startswith("|") and "编号" in ln and "描述" in ln and "状态" in ln:
            cells = [c.strip() for c in ln.strip("|").split("|")]
            cols = {name: idx for idx, name in enumerate(cells)}
            continue
        if cols and ln.startswith("|") and "REQ-" in ln:
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if is_separator(cells):
                continue
            id_idx = cols.get("新编号", cols.get("编号", 0))
            m_id = re.search(r"REQ-[A-Z]+-[A-Za-z0-9-]+", cells[id_idx])
            if not m_id:
                continue
            old_raw = cells[cols["旧编号"]].strip("`") if "旧编号" in cols else "—"
            items.append(
                {
                    "id": m_id.group(0),
                    "prefix": current,
                    "indexDescription": strip_md(cells[cols["描述"]]),
                    "oldId": None if old_raw in ("—", "-", "") else old_raw,
                    "status": cells[cols["状态"]].strip(),
                    "indexOrder": order,
                }
            )
            order += 1

    return {
        "updated": updated,
        "stats": stats,
        "prefixNames": prefix_names,
        "items": items,
    }


def build_requirements(register, index):
    index_by_id = {it["id"]: it for it in index["items"]}
    register_ids = {r["id"] for r in register["closed"]}
    merged = []

    for r in register["closed"]:
        idx = index_by_id.get(r["id"])
        item = dict(r)
        item["prefix"] = r["id"].split("-")[1]
        item["inRegister"] = True
        item["inIndex"] = idx is not None
        item["indexDescription"] = idx["indexDescription"] if idx else None
        item["oldId"] = idx["oldId"] if idx else None
        item["status"] = idx["status"] if idx else "—（索引未收录）"
        item["sources"] = (
            ["req-register.md", "REQUIREMENTS-INDEX.md"]
            if idx
            else ["req-register.md"]
        )
        merged.append(item)

    index_only = []
    for idx in index["items"]:
        if idx["id"] in register_ids:
            continue
        index_only.append(idx["id"])
        merged.append(
            {
                "id": idx["id"],
                "prefix": idx["prefix"],
                "title": idx["indexDescription"],
                "scope": index["prefixNames"].get(idx["prefix"], idx["prefix"]),
                "type": "—",
                "priority": "—",
                "closeDateRaw": "—",
                "closeDate": None,
                "pr": "—",
                "order": 1000 + idx["indexOrder"],
                "inRegister": False,
                "inIndex": True,
                "indexDescription": idx["indexDescription"],
                "oldId": idx["oldId"],
                "status": idx["status"],
                "sources": ["REQUIREMENTS-INDEX.md"],
            }
        )

    register_only = sorted(register_ids - {it["id"] for it in index["items"]})
    return merged, index_only, register_only


def build_facets(merged, index):
    project_counts = Counter(it["prefix"] for it in merged)
    projects = []
    for prefix, count in sorted(project_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        label = index["prefixNames"].get(prefix, prefix)
        projects.append({"prefix": prefix, "label": label, "count": count})

    def ordered(counter, preferred=None):
        if preferred:
            keys = [k for k in preferred if k in counter] + sorted(
                k for k in counter if k not in preferred
            )
        else:
            keys = [k for k, _ in counter.most_common()]
        return [{"value": k, "count": counter[k]} for k in keys]

    return {
        "projects": projects,
        "statuses": ordered(Counter(it["status"] for it in merged)),
        "types": ordered(Counter(it["type"] for it in merged)),
        "priorities": ordered(Counter(it["priority"] for it in merged), ["P1", "P2", "P3", "—"]),
    }


def parse_projects(merged):
    text = read("docs/MODULE-MAPS.md")
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith("| 项目 | 模块地图位置"))
    header, rows = parse_table_lists(lines[start:])
    counts = Counter(it["prefix"] for it in merged)
    prefix_map = {
        "adas-log-toolchain-lab": ["ADAS"],
        "android-app": ["AND"],
        "android-testing-demo-compose": ["ANDT"],
        "android-testing-demo-view": ["ANDT"],
        "devops-platform-demo": ["DVP"],
        "dual-agent-dev-review-demo": ["DAR"],
        "edi-reporting-demo": ["EDI"],
        "gjb-dev-standards-lab": ["GJB"],
        "ai-security-evaluation-demo": ["AIES"],
        "local-rag-ollama": ["LRO"],
    }
    projects = []
    for row in rows:
        name, map_link, summary = row[0], row[1], row[2]
        prefixes = prefix_map.get(name, [])
        prefix_info = [{"prefix": p, "count": counts.get(p, 0)} for p in prefixes]
        note = ""
        if len(prefixes) == 1 and prefixes[0] == "ANDT":
            sibling = (
                "android-testing-demo-view"
                if name == "android-testing-demo-compose"
                else "android-testing-demo-compose"
            )
            note = f"与 {sibling} 共用 ANDT 前缀（该前缀共 {counts.get('ANDT', 0)} 条需求）"
        projects.append(
            {
                "name": name,
                "mapLink": map_link,
                "summary": summary,
                "prefixes": prefix_info,
                "note": note,
            }
        )
    assert len(projects) == 10, f"expected 10 subprojects, got {len(projects)}"
    return projects


def parse_roadmap():
    rel = "projects/engineering/local-rag-ollama/docs/roadmap.md"
    text = read(rel)

    head = text.split("## V1.0", 1)[0]
    intro = " ".join(
        strip_md(ln) for ln in head.splitlines() if ln.strip() and not ln.startswith("#")
    )

    batch_lines = text.split("## V1.0 实施顺序", 1)[1].split("\n## ", 1)[0].splitlines()
    batch_cols, batch_rows = parse_table_lists(batch_lines)

    version_lines = text.split("## 后续版本", 1)[1].split("\n## ", 1)[0].splitlines()
    version_cols, version_rows = parse_table_lists(version_lines)

    conclusions = []
    for ln in text.splitlines():
        m = re.match(r"^\*\*(V\d) 实施结论（([^）]+)）\*\*：(.+)$", ln.strip())
        if m:
            conclusions.append(
                {
                    "version": m.group(1),
                    "meta": m.group(2),
                    "text": strip_md(m.group(3)),
                }
            )

    return {
        "title": "local-rag-ollama 版本路线与可行性评估",
        "source": rel,
        "intro": intro,
        "batches": {"columns": batch_cols, "rows": batch_rows},
        "versions": {"columns": version_cols, "rows": version_rows},
        "conclusions": conclusions,
    }


def parse_cisp():
    rel = "docs/cisp/progress.md"
    text = read(rel)
    asof_match = re.search(r"截至\s*(\d{4}-\d{2}-\d{2})", text)
    asof = asof_match.group(1) if asof_match else None

    blocks = [b.strip() for b in text.strip().split("\n\n") if b.strip()]
    intro = ""
    for block in blocks:
        if block.startswith("#") or block.startswith("|"):
            continue
        intro = strip_md(" ".join(block.splitlines()))
        break

    sections = {}
    for part in re.split(r"\n#{2,3} ", text)[1:]:
        title, _, body = part.partition("\n")
        sections[title.strip()] = body.strip()

    def first_paragraph(body):
        for block in body.split("\n\n"):
            stripped = block.strip()
            if stripped and not stripped.startswith("#"):
                return strip_md(" ".join(stripped.splitlines()))
        return ""

    day1 = first_paragraph(sections.get("Day 1 随堂练习（12/19 提前学习）", ""))
    round2_title = next((t for t in sections if t.startswith("第二轮强化练习")), None)
    round2 = first_paragraph(sections.get(round2_title, "")) if round2_title else ""

    daily_rows = [
        ln for ln in text.splitlines() if re.match(r"^\|\s*\d{1,2}/\d{1,2}\s*\|", ln)
    ]

    def daily_cells(ln):
        return [c.strip() for c in ln.strip("|").split("|")]

    unfilled = all(all(c == "" for c in daily_cells(ln)[2:]) for ln in daily_rows)
    first_day = daily_cells(daily_rows[0])[0] if daily_rows else ""
    last_day = daily_cells(daily_rows[-1])[0] if daily_rows else ""
    daily_text = (
        f"每日离线自测表 {len(daily_rows)} 行（{first_day}–{last_day}）："
        "首次得分、最不确定的判断、次日复习、七天后复测各栏均为空"
        if unfilled
        else f"每日离线自测表 {len(daily_rows)} 行（{first_day}–{last_day}）部分已填写"
    )

    return {
        "title": "CISP 第一周学习记录",
        "source": rel,
        "asOf": asof,
        "intro": intro,
        "excerpts": [
            {"label": "Day 1 随堂练习", "text": day1},
            {"label": "第二轮强化练习", "text": round2},
        ],
        "daily": {
            "range": f"{first_day}–{last_day}",
            "days": len(daily_rows),
            "filled": not unfilled,
            "text": daily_text,
        },
    }


def parse_copilot():
    rel = "docs/README.md"
    text = read(rel)
    m = re.search(r"\*\*最后更新\*\*:\s*(\d{4}-\d{2}-\d{2})", text)
    updated = m.group(1) if m else None
    seg = text.split("### 当前进度", 1)[1].split("### Phase 2 支持资源", 1)[0]
    lines = seg.splitlines()
    header, raw_rows = parse_table_lists(lines)
    rows = []
    for cells in raw_rows:
        rows.append(dict(zip(header, cells)))
    last_phase = ""
    for row in rows:
        if row.get("Phase"):
            last_phase = row["Phase"]
        else:
            row["Phase"] = last_phase
    return {
        "title": "Copilot CLI 学习进度",
        "source": rel,
        "asOf": updated,
        "rows": [
            {
                "phase": r.get("Phase", ""),
                "module": r.get("模块", ""),
                "status": r.get("状态", ""),
                "location": r.get("位置", ""),
            }
            for r in rows
        ],
    }


def build_discrepancies(register, index, merged, index_only, register_only, projects, roadmap, cisp, copilot):
    items = []
    total = len(merged)
    register_count = len(register["closed"])
    index_rows = len(index["items"])
    stats_total = index["stats"].get("合计", ("", ""))[1] or "—"
    stats_lro = index["stats"].get("LRO", ("", ""))[1] or "—"
    lro_rows = sum(1 for it in index["items"] if it["prefix"] == "LRO")

    items.append(
        {
            "tag": "数量口径",
            "title": "需求总行数在源文档中不一致",
            "detail": (
                f"合并去重后看板共展示 {total} 条需求：需求台账「已关闭需求历史」{register_count} 条，"
                f"全局需求索引 {index_rows} 行；但索引顶部「统计」表写合计 {stats_total}（其中 LRO 记为 {stats_lro}），"
                f"而索引实际有 {lro_rows} 行 LRO 条目。"
                f"差异来源是 {len(index_only)} 条仅见于索引的条目（{'、'.join(index_only) if index_only else '无'}）。"
                "看板按实际去重条目数展示，并在每条编号下标注来源。"
            ),
            "sources": ["docs/requirements/req-register.md", "docs/REQUIREMENTS-INDEX.md"],
        }
    )

    if index_only:
        items.append(
            {
                "tag": "索引独有",
                "title": f"{'、'.join(index_only)} 仅见于全局需求索引",
                "detail": (
                    "这些条目在 REQUIREMENTS-INDEX.md 有描述与状态，但 req-register.md 的活跃 / 已关闭 / 延期 / 废弃各节均无记录，"
                    "因此其类型、优先级、关闭日期与关联 PR 显示为 “—”，未推断补齐。"
                ),
                "sources": ["docs/REQUIREMENTS-INDEX.md", "docs/requirements/req-register.md"],
            }
        )

    missing_date = [it["id"] for it in register["closed"] if not it["closeDate"]]
    missing_pri = [it["id"] for it in register["closed"] if it["priority"] == "—"]
    dated = register_count - len(missing_date)
    items.append(
        {
            "tag": "字段缺失",
            "title": f"台账 {len(missing_date)} 条无关闭日期、{len(missing_pri)} 条无优先级",
            "detail": (
                f"关闭日期为 “—” 的 {len(missing_date)} 条：{'、'.join(missing_date)}；"
                f"优先级为 “—” 的 {len(missing_pri)} 条：{'、'.join(missing_pri)}。"
                f"看板保留 “—” 不补齐；日期范围筛选仅对有日期的 {dated} 条生效。"
            ),
            "sources": ["docs/requirements/req-register.md"],
        }
    )

    # §7 summary table checks
    entry = {row["prefix"]: row for row in register["entryRows"]}
    max_close = {}
    for it in merged:
        if it["inRegister"] and it["closeDate"]:
            p = it["prefix"]
            if p not in max_close or it["closeDate"] > max_close[p]:
                max_close[p] = it["closeDate"]
    missing_entry = [
        p
        for p in index["prefixNames"]
        if p != "CMP" and p not in entry and any(it["prefix"] == p for it in index["items"])
    ]
    recent_mismatch = []
    for prefix, row in entry.items():
        computed = max_close.get(prefix)
        if computed and row["recent"] not in ("—", computed):
            recent_mismatch.append(
                f"{prefix} 最近关闭写 {row['recent']}，但已关闭明细中最大关闭日期为 {computed}"
            )
    if missing_entry or recent_mismatch:
        parts = []
        if missing_entry:
            parts.append(
                f"§7 表缺少 {'、'.join(missing_entry)} 行（全局索引有 {lro_rows} 条 LRO 需求）"
            )
        if recent_mismatch:
            parts.append("；".join(recent_mismatch))
        items.append(
            {
                "tag": "汇总表",
                "title": "台账 §7「项目级需求入口」与台账明细 / 索引不一致",
                "detail": "；".join(parts) + "。看板以明细为准并保留此差异说明。",
                "sources": ["docs/requirements/req-register.md", "docs/REQUIREMENTS-INDEX.md"],
            }
        )

    # Copilot learning progress vs index
    cc_items = {it["id"]: it["status"] for it in index["items"] if it["prefix"] == "CC"}
    later_cc = [
        rid
        for rid in cc_items
        if re.match(r"^REQ-CC-M(?:8|9|1[0-5])-01$", rid) and cc_items[rid].startswith("✅")
    ]
    m6_row = next((r for r in copilot["rows"] if r["module"].startswith("M6")), None)
    p35_row = next((r for r in copilot["rows"] if "M7" in r["module"]), None)
    if later_cc and (m6_row or p35_row):
        bits = []
        if m6_row:
            bits.append(f"M6 为「{m6_row['status']}」")
        if p35_row:
            bits.append(f"Phase 3-5（{p35_row['module']}）为「{p35_row['status']}」")
        items.append(
            {
                "tag": "学习进度",
                "title": "Copilot CLI 学习进度两处记录不一致",
                "detail": (
                    f"docs/README.md（最后更新 {copilot['asOf'] or '—'}）的当前进度表显示：{'、'.join(bits)}；"
                    f"REQUIREMENTS-INDEX.md（最后更新 {index['updated'] or '—'}）中 "
                    f"{'、'.join(later_cc)} 均为 ✅。两处原文并列展示，未判断哪份为准。"
                ),
                "sources": ["docs/README.md", "docs/REQUIREMENTS-INDEX.md"],
            }
        )

    status_counter = Counter(it["status"] for it in merged)
    status_bits = "、".join(f"{k} ×{v}" for k, v in status_counter.most_common())
    items.append(
        {
            "tag": "状态口径",
            "title": "「状态」列取自全局需求索引原文",
            "detail": (
                f"需求台账只按章节表示关闭（「已关闭需求历史」{register_count} 条；活跃 {register['activeCount']}、"
                f"延期 {register['deferredCount']}、废弃 {register['droppedCount']}），没有逐条状态；"
                f"全局需求索引逐条给出状态（{status_bits}）。看板「状态」列照录索引原文；"
                "仅索引条目的类型、优先级、关闭日期与关联 PR 显示为 “—”。"
            ),
            "sources": ["docs/REQUIREMENTS-INDEX.md", "docs/requirements/req-register.md"],
        }
    )

    if register_only:
        items.append(
            {
                "tag": "台账独有",
                "title": "部分台账条目未见于全局索引",
                "detail": f"{'、'.join(register_only)} 在全局索引未找到对应行，状态显示为索引未收录。",
                "sources": ["docs/requirements/req-register.md"],
            }
        )

    return items


def collect_data():
    register = parse_register()
    index = parse_index()
    merged, index_only, register_only = build_requirements(register, index)
    facets = build_facets(merged, index)
    projects = parse_projects(merged)
    roadmap = parse_roadmap()
    cisp = parse_cisp()
    copilot = parse_copilot()
    discrepancies = build_discrepancies(
        register, index, merged, index_only, register_only, projects, roadmap, cisp, copilot
    )

    missing_date = [it["id"] for it in register["closed"] if not it["closeDate"]]
    missing_pri = [it["id"] for it in register["closed"] if it["priority"] == "—"]
    status_counts = Counter(it["status"] for it in merged)
    type_counts = Counter(it["type"] for it in merged)
    priority_counts = Counter(it["priority"] for it in merged)

    sources = [
        {
            "id": "register",
            "name": "需求台账",
            "path": "docs/requirements/req-register.md",
            "asOf": "源文档未标注更新日期",
            "note": f"已关闭需求 {len(register['closed'])} 条；活跃 {register['activeCount']}、延期 {register['deferredCount']}、废弃 {register['droppedCount']}",
        },
        {
            "id": "index",
            "name": "全局需求索引",
            "path": "docs/REQUIREMENTS-INDEX.md",
            "asOf": f"最后更新 {index['updated']}" if index["updated"] else "源文档未标注更新日期",
            "note": f"逐条索引 {len(index['items'])} 行，含 LRO {sum(1 for it in index['items'] if it['prefix'] == 'LRO')} 行；统计表写合计 {index['stats'].get('合计', ('', '—'))[1]}",
        },
        {
            "id": "module-maps",
            "name": "模块地图索引",
            "path": "docs/MODULE-MAPS.md",
            "asOf": "源文档未标注更新日期",
            "note": f"{len(projects)} 个子项目的入口 / 边界一句话",
        },
        {
            "id": "roadmap",
            "name": "local-rag-ollama 版本路线",
            "path": roadmap["source"],
            "asOf": "结论日期 2026-12-30" if any("2026-12-30" in c["meta"] for c in roadmap["conclusions"]) else "源文档未标注日期",
            "note": f"V1–V5 路线表 + {len(roadmap['conclusions'])} 条实施结论（{'、'.join(c['version'] for c in roadmap['conclusions'])}）",
        },
        {
            "id": "learning",
            "name": "学习记录与进度",
            "path": "docs/cisp/progress.md · docs/README.md",
            "asOf": f"CISP 截至 {cisp['asOf']}；Copilot 进度最后更新 {copilot['asOf']}",
            "note": "CISP 第一周记录；Copilot CLI 当前进度表",
        },
    ]

    data = {
        "generatedAt": date.today().isoformat(),
        "sources": sources,
        "totals": {
            "requirements": len(merged),
            "registerClosed": len(register["closed"]),
            "indexRows": len(index["items"]),
            "indexOnly": len(index_only),
            "indexStatsTotal": index["stats"].get("合计", ("", "—"))[1],
            "indexStatsLro": index["stats"].get("LRO", ("", "—"))[1],
            "active": register["activeCount"],
            "deferred": register["deferredCount"],
            "dropped": register["droppedCount"],
            "dated": len(register["closed"]) - len(missing_date),
            "missingDate": len(missing_date),
            "missingPriority": len(missing_pri),
            "subprojects": len(projects),
            "prefixCount": len(facets["projects"]),
            "statusCounts": dict(status_counts),
            "typeCounts": dict(type_counts),
            "priorityCounts": dict(priority_counts),
        },
        "requirements": merged,
        "facets": facets,
        "projects": projects,
        "roadmap": roadmap,
        "learning": {"cisp": cisp, "copilot": copilot},
        "discrepancies": discrepancies,
    }

    return data


def render_data(data):
    return HEADER + json.dumps(data, ensure_ascii=False, indent=2) + ";\n"


def check_drift(data, existing_path=OUT):
    try:
        existing_text = existing_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False, f"{existing_path} 不存在"
    if not existing_text.startswith(HEADER):
        return False, "data.js 头部格式不符"
    payload = existing_text[len(HEADER):].rstrip()
    if not payload.endswith(";"):
        return False, "data.js 结尾格式不符"
    try:
        current = json.loads(payload[:-1])
    except json.JSONDecodeError as exc:
        return False, f"data.js JSON 无法解析：{exc}"
    expected = dict(data)
    current = dict(current)
    expected.pop("generatedAt", None)
    current.pop("generatedAt", None)
    if expected != current:
        keys = sorted(
            key
            for key in set(expected) | set(current)
            if expected.get(key) != current.get(key)
        )
        return False, "不一致字段：" + "、".join(keys)
    return True, "OK"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="只校验已提交的 data.js 是否与当前源文档一致，不写入文件（忽略 generatedAt）",
    )
    args = parser.parse_args(argv)

    data = collect_data()
    if args.check:
        ok, detail = check_drift(data)
        if not ok:
            print(
                "FAIL: progress-dashboard/data.js 与源文档不一致（"
                + detail
                + "）。请运行：python3 progress-dashboard/scripts/generate_data.py",
                file=sys.stderr,
            )
            return 1
        print("OK: progress-dashboard/data.js 与源文档一致（校验忽略 generatedAt）")
        return 0

    OUT.write_text(render_data(data), encoding="utf-8")
    totals = data["totals"]
    requirements = data["requirements"]
    print(f"wrote {OUT.relative_to(ROOT)}")
    print(
        f"requirements={totals['requirements']} registerClosed={totals['registerClosed']} "
        f"indexOnly={totals['indexOnly']} "
        f"registerOnly={sum(1 for it in requirements if it['inRegister'] and not it['inIndex'])}"
    )
    print(
        f"missingDate={totals['missingDate']} missingPriority={totals['missingPriority']}"
    )
    print("by prefix:", dict(Counter(it["prefix"] for it in requirements)))
    print("statuses:", totals["statusCounts"])
    print("types:", totals["typeCounts"])
    print("priorities:", totals["priorityCounts"])
    print(
        f"projects={totals['subprojects']} conclusions={len(data['roadmap']['conclusions'])} "
        f"discrepancies={len(data['discrepancies'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
