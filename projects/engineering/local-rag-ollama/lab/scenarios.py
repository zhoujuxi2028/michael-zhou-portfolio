"""确定性业务步骤，模型无法改写计算事实。"""

import csv
import io
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date
from decimal import Decimal

from rag.config import ROOT
from rag.policy import POLICY, limit
from rag.qa import resolve

from .catalog import TITLES

DOCS = ROOT / "sample_docs"


def result(draft, source, excerpt, warnings=(), **facts):
    return {
        "draft": draft,
        "citations": [{"source": source, "text": excerpt}],
        "warnings": list(warnings),
        "facts": facts,
    }


def knowledge(p):
    question = p["问题"]
    hits = [
        {"source": f.name, "text": f.read_text(encoding="utf8"), "distance": 0}
        for f in sorted(DOCS.glob("*.md"))
    ]
    direct, sources = resolve(question, hits, 0)
    if direct is None:
        pairs = {question[i : i + 2] for i in range(len(question) - 1)}
        lines = [
            (sum(pair in line for pair in pairs), line, h["source"])
            for h in sources
            for line in h["text"].splitlines()
            if line.strip()
        ]
        score, line, source = max(lines, default=(0, "", ""))
        if score:
            return result(line, source, line)
        direct = "未找到依据"
    return {
        "draft": direct,
        "citations": sources,
        "warnings": [] if sources else [direct],
        "facts": {},
    }


def qa(p):
    try:
        root = ET.fromstring(p["JUnit"])
    except ET.ParseError as exc:
        raise ValueError("JUnit 格式不完整") from exc
    cases = list(root.iter("testcase"))
    ran = [t for t in cases if t.find("skipped") is None]
    if not ran:
        raise ValueError("未执行任何用例，不能判为通过")
    failures = []
    for case in ran:
        for err in case:
            if err.tag in ("failure", "error"):
                failures.append(
                    f"{case.get('name', '未知用例')} {err.get('message', '')} {err.text or ''}"
                )
    evidence = "；".join(failures) or "无失败记录"
    draft = f"{p['需求编号']} · {p['批次']} 执行 {len(ran)} 项，{evidence}"
    if failures:
        draft += "\n1. 使用对应版本与原始输入重现以上失败。\n2. 修复后逐项重跑并核对断言。\n3. 保留新旧报告并执行关联回归。"
    return result(draft, "JUnit", p["JUnit"], failed=failures, executed=len(ran))


def sales(p):
    file = DOCS / "产品规格书-XM100.md"
    lines = file.read_text(encoding="utf8").splitlines()
    rows = []
    warnings = []
    for need in p["需求"].splitlines():
        if not need.strip():
            continue

        def norm(s):
            return "".join(s.lower().split())

        matches = [line for line in lines if norm(need) in norm(line)]
        found = next(
            (line for line in matches if line.startswith("- ")),
            matches[0] if matches else None,
        )
        status = "待确认"
        if found and len(norm(need)) >= 2:
            if "不支持" in found and norm(need) in ("手机直连", "手机直连卫星"):
                status = "不满足"
            elif (
                found.startswith("- ") and "峰值" not in found and "不支持" not in found
            ):
                status = "满足"
        if status == "待确认":
            warnings.append(need + " 需核对规格")
        rows.append(f"{need} · {status} · {found or '未记载'}")
    return result("\n".join(rows), file.name, "\n".join(rows), warnings)


def support(p):
    file = DOCS / "设备离线SOP.md"
    if "离线" not in p["现象"]:
        return result(
            p["工单"] + " 转人工，请提供设备编号、版本和现象记录",
            p["工单"],
            p["现象"],
            ["无匹配 SOP"],
        )
    text = file.read_text(encoding="utf8")
    return result(
        f"{p['工单']} · 设备离线 · SOP-17\n您好，已收到反馈。{text.splitlines()[-1]}",
        file.name,
        text,
        category="设备离线",
    )


def due(value):
    if not value:
        return None
    return date.fromisoformat(value).isoformat()


def actions(p):
    meeting = "纪要" in p
    raw = p["纪要" if meeting else "行动项"]
    tasks = {}
    for i, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        parts = [s.strip() for s in line.replace("｜", "|").split("|")]
        if meeting:
            if not line.startswith("待办："):
                continue
            if len(parts) > 3:
                raise ValueError("待办字段过多")
            title, owner, day = (parts + ["", ""])[:3]
            title = title.removeprefix("待办：").strip() + " · " + (owner or "待确认")
            key = ("会议", p["会议编号"], str(i))
        else:
            if len(parts) != 5:
                raise ValueError("请填写五个行动项字段")
            key = tuple(parts[:3])
            title, day = parts[3:]
        if not all(key) or not title or title.startswith(" ·"):
            raise ValueError("缺少任务或编号")
        item = [*key, title, due(day)]
        if key in tasks and tasks[key] != item:
            raise ValueError("同编号行动项内容冲突")
        tasks[key] = item
    if not tasks:
        raise ValueError("未找到待办")
    ordered = sorted(tasks.values(), key=lambda x: x[-1] or "9999-12-31")
    return result(
        "\n".join(f"{a} {b}-{c} · {t} · {d or '待确认'}" for a, b, c, t, d in ordered),
        p.get("会议编号", "行动项"),
        raw,
        tasks=ordered,
    )


def offline(p):
    counts = Counter()
    for row in csv.DictReader(io.StringIO(p["事件"])):
        if row.get("batch") == p["批次"] and row.get("event") == "offline":
            device = (row.get("device") or "").strip()
            if not device:
                raise ValueError("离线记录缺设备编号")
            counts[device] += 1
    if not counts:
        raise ValueError("未找到该批次的离线记录")
    return result(
        f"{p['批次']} 离线事件 {sum(counts.values())} 条，按设备编号去重后 {len(counts)} 台",
        p["批次"],
        p["事件"],
        counts=dict(counts),
    )


def expense(p):
    cap, clause = limit(p["城市"], p["职级"])
    values = re.split("[,，]", p["逐夜金额"])
    if not all(
        re.fullmatch(r"[0-9]{1,9}(?:[.][0-9]{1,2})?", x.strip()) for x in values
    ):
        raise ValueError("每晚金额需为非负数，最多两位小数")
    amounts = list(map(Decimal, values))
    total = sum(min(a, Decimal(cap)) for a in amounts)
    return result(
        f"每晚上限 {cap} 元，限额内 {total:.2f} 元，超额 {sum(amounts) - total:.2f} 元。特殊情况需审批。",
        POLICY,
        clause,
        cap=cap,
        approved=str(total),
        excess=str(sum(amounts) - total),
    )


def quality(p):
    stats = offline(p)
    log = p["日志"].strip()
    if any(line.split()[0] != p["批次"] for line in log.splitlines() if line.strip()):
        raise ValueError("日志批次不一致")
    draft = f"""D1 组建团队 · 负责人待指定
D2 问题 · {p["工单"]} {p["现象"]}。{stats["draft"]}
D3 临时措施 · 核对受影响设备，隔离待复验批次
D4 根因待确认 · {log or "缺少日志"}。需验证故障能否复现
D5 候选措施 · 根据复现结果制定修复方案
D6 验证 · 对照升级前后记录并逐台回归
D7 预防 · 增加同类场景回归
D8 关闭 · 等待复验与人工签字"""
    out = result(
        draft, p["工单"], p["现象"], [] if log else ["缺少日志"], **stats["facts"]
    )
    out["citations"] += stats["citations"]
    if p.get("参考资料"):
        out["citations"].append({"source": "参考资料", "text": p["参考资料"]})
        out["draft"] += "\n参考资料 · " + p["参考资料"]
    if log:
        out["citations"].append({"source": "日志", "text": log})
    return out


HANDLERS = {
    "knowledge": knowledge,
    "qa": qa,
    "sales": sales,
    "support": support,
    "meeting": actions,
    "analytics": offline,
    "expense": expense,
    "quality": quality,
    "personal": actions,
}


def execute(key, p):
    if key not in TITLES or any(not v.strip() for k, v in p.items() if k != "日志"):
        raise ValueError("请补充必填项")
    return HANDLERS[key](p)
