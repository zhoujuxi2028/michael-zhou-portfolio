#!/usr/bin/env python3
"""离线演示：九类固定流程 + B17 跨场景关联。仅使用临时数据库和虚构样例。"""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lab.auth import bootstrap_admin  # noqa: E402
from lab.catalog import SAMPLES, TITLES  # noqa: E402
from lab.links import import_rows  # noqa: E402
from lab.permissions import Actor  # noqa: E402
from lab.scenarios import execute  # noqa: E402
from lab.store import Store  # noqa: E402


def show(label, output):
    sources = ", ".join(c["source"] for c in output["citations"])
    warnings = "；".join(output["warnings"]) or "无"
    print(f"\n[{label}]")
    print(output["draft"])
    print(f"来源: {sources} · 提示: {warnings}")


def main():
    print("Enterprise AI Agent Lab 离线演示（规则模式，不调用模型）")
    for key, title in TITLES.items():
        show(title, execute(key, SAMPLES[key]))

    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "runs.sqlite3"
        db = Store(path)
        admin = bootstrap_admin(path, "demo_admin", "DemoPassw0rd!")
        actor = Actor(admin["id"], admin["username"], admin["role"])
        order = ("support", "knowledge", "qa", "analytics")
        payloads = {**SAMPLES, "knowledge": {"问题": "设备离线后需要记录什么？"}}
        links = [db.run(actor, key, payloads[key], key) for key in order]
        fields = import_rows("quality", [db.get(actor, key) for key in links])
        first = db.run(actor, "quality", fields, "quality", links=links)
        retry = db.run(
            actor, "quality", fields | {"日志": ""}, "quality-no-log", parent=first
        )
        print("\n[B17 跨场景关联与移除日志重试]")
        print(f"上游记录: {', '.join(link[:7] for link in links)}")
        print(f"首次质量任务: {first[:7]} · 状态 {db.get(actor, first)['status']}")
        print(db.get(actor, first)["output"]["draft"])
        print(f"\n移除日志后重试: {retry[:7]} · 关联 {db.get(actor, retry)['parent_id'][:7]}")
        print(db.get(actor, retry)["output"]["draft"])
        print("提示:", "；".join(db.get(actor, retry)["output"]["warnings"]))


if __name__ == "__main__":
    main()
