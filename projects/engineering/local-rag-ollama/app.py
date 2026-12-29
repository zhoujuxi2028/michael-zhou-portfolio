"""Enterprise AI Agent Lab · 单机工作台。"""

import difflib
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4

import streamlit as st

from lab.catalog import HINTS, SAMPLES, TITLES
from lab.links import SOURCES, import_rows
from lab.store import Store
from rag.config import ROOT, Settings
from rag.index import collection_stats, ingest_documents, rollback

st.set_page_config(page_title="Enterprise AI Agent Lab", layout="wide")
state = st.session_state
settings = Settings()
labels = [
    "制度条款与来源",
    "JUnit 失败定位与回归步骤",
    "XM100 产品规格匹配",
    "工单分流与回复草稿",
    "会议待办与负责人",
    "离线事件去重与统计",
    "差旅住宿逐夜核算",
    "B17 证据关联与 8D 草稿",
    "合并会议与工单待办",
]
statuses = {
    "review": "可复核",
    "needs_input": "需补充",
    "failed": "执行失败",
    "interrupted": "执行中断",
    "running": "运行中",
}


@st.cache_resource
def database(path):
    return Store(path)


def go(page, **data):
    state.update(page=page, **data)
    st.rerun()


def new_task(kind, parent=None):
    go("edit", kind=kind, parent=parent, request=uuid4().hex)


def home():
    st.title("企业智能体应用实践平台")
    st.caption("选择一项业务任务，从可编辑的虚构样例开始。所有记录仅保存在本机。")
    for i, (kind, title) in enumerate(TITLES.items()):
        if i % 3 == 0:
            cols = st.columns(3)
        with cols[i % 3].container(border=True):
            st.caption(f"{i + 1:02}   /   {kind.upper()}")
            if st.button(title, use_container_width=True):
                new_task(kind)
            st.write(labels[i])
    if history:
        st.subheader("最近运行")
        records(history[:4])


def records(rows):
    if not rows:
        st.info("暂无记录")
    for r in rows:
        a, b = st.columns([4, 1])
        a.write(
            f"{TITLES[r['scenario']]} · {statuses[r['status']]} · {r['started_at']} UTC · {r['id'][:7]}"
        )
        if b.button("查看", key=r["id"]):
            go("record", selected=r["id"])


def index_panel():
    directory = st.text_input("文档目录", str(ROOT / "sample_docs"))
    try:
        if st.button("重建本地索引"):
            with st.spinner("使用本地嵌入模型构建候选索引…"):
                ingest_documents(Path(directory), settings, reset=True)
            st.success("已切换到新索引")
        if st.button("回切上一版索引"):
            rollback(settings)
        st.caption(f"活动索引 · {collection_stats(settings)['count']} 个片段")
    except Exception as exc:  # noqa: BLE001 — 向用户展示索引库或模型错误
        st.error(str(exc))


def edit():
    kind = state.kind
    st.title(TITLES[kind])
    previous = db.get(state.parent) if state.parent else None
    payload = dict(previous["input"] if previous else SAMPLES[kind])
    links = previous["config"]["sources"] if previous else []
    model = None
    k = settings.top_k
    if kind == "knowledge":
        mode = st.radio(
            "回答方式",
            ["样例规则与原文摘录", "本地向量检索 + Ollama"],
            horizontal=True,
            index=int(bool(previous and previous["config"]["model"])),
        )
        if mode.startswith("本地"):
            model = st.text_input(
                "对话模型",
                previous["config"]["model"]
                if previous and previous["config"]["model"]
                else settings.chat_model,
            )
            k = st.slider(
                "Top-K",
                1,
                12,
                min(
                    12,
                    max(1, previous["config"]["top_k"] if previous else settings.top_k),
                ),
            )
            if not model.strip():
                st.warning("请输入模型名称")
                return
            st.caption(
                "请在侧栏建立索引。住宿标准由制度规则核对，其他问题按证据调用模型。"
            )
    else:
        st.caption("固定流程 · 本地计算与模板草稿")
    if kind in SOURCES and not previous:
        choices = {}
        for source in SOURCES[kind]:
            options = {
                r["id"]: r["started_at"] + " · " + r["id"][:7]
                for r in history
                if r["scenario"] == source and r["status"] == "review"
            }
            if options:
                selected = st.selectbox(
                    "关联" + TITLES[source],
                    [None, *options],
                    format_func=lambda x, options=options: options.get(x, "不关联"),
                )
                if selected:
                    choices[source] = selected
        links = list(choices.values())
        if links:
            if kind == "quality":
                payload = {k: "" for k in payload}
                st.info(
                    "关联模式不自动填入缺失样例。请补齐工单、批次、现象与事件，日志可留空。"
                )
            payload.update(import_rows(kind, [db.get(x) for x in links]))
    tag = state.request + "".join(links)
    with st.form("task-" + tag):
        for key, value in payload.items():
            fn = (
                st.text_area
                if key in HINTS or key in ("日志", "参考资料")
                else st.text_input
            )
            payload[key] = fn(key, value=value, help=HINTS.get(key), key=tag + key)
        if st.form_submit_button("执行任务", type="primary"):
            with st.spinner("正在执行并保存本机记录…"):
                run_id = db.run(
                    kind, payload, state.request, state.parent, model, k, links
                )
            go("record", selected=run_id)


def record():
    row = db.get(state.selected)
    key = row["id"]
    out = row["output"]
    st.title(TITLES[row["scenario"]])
    st.caption(
        f"{statuses[row['status']]} · {row['config']['model'] or '固定流程'} · {row['started_at']} UTC · {key[:7]}"
    )
    if row["error"]:
        st.error(row["error"])
    if row["parent_id"] and st.button("查看上次执行"):
        go("record", selected=row["parent_id"])
    if row["status"] != "running" and st.button("修改并重试"):
        new_task(row["scenario"], key)
    if out:
        for warning in out["warnings"]:
            st.warning(warning)
        st.subheader("原始结果")
        st.text(out["draft"])
        if "counts" in out["facts"]:
            counts = out["facts"]["counts"]
            for device, count in sorted(counts.items()):
                st.progress(
                    count / sum(counts.values()), text=f"{device} · {count} 条离线事件"
                )
        for i, cite in enumerate(out["citations"], 1):
            with st.expander(f"[{i}] {cite['source']}"):
                st.text(cite["text"])
    with st.expander("执行步骤与参数"):
        st.json(row["config"])
        for step in row["steps"]:
            st.write(f"{step['tool']} · {step['elapsed_ms']} ms")
            st.json(step)
    if row["status"] == "review":
        revisions = row["revisions"]
        names = {"edit": "编辑", "accept": "接受", "return": "退回"}
        st.subheader("人工复核")
        versions = [out["draft"]] + [r["draft"] for r in revisions]
        n = st.selectbox(
            "版本",
            range(len(versions)),
            index=len(revisions),
            format_func=lambda i: (
                f"V{i} · " + (names[revisions[i - 1]["decision"]] if i else "原稿")
            ),
            key=key + str(len(revisions)),
        )
        if n:
            st.write(revisions[n - 1]["note"])
            st.code(
                "\n".join(
                    difflib.ndiff(
                        versions[n - 1].splitlines(), versions[n].splitlines()
                    )
                ),
                language="diff",
            )
        with st.form("review" + key + str(n)):
            draft = st.text_area(
                "草稿", versions[n], height=180, key=f"draft-{key}-{n}"
            )
            choice = st.radio(
                "处理", list(names), format_func=names.get, horizontal=True
            )
            note = st.text_input("复核意见")
            if st.form_submit_button("保存复核"):
                db.revise(key, choice, draft, note, len(revisions))
                st.rerun()
        sources = "\n".join(f"- {c['source']}" for c in out["citations"])
        st.download_button(
            "下载选定版本 Markdown",
            versions[n] + "\n\n## 来源\n" + sources,
            f"{key}-v{n}.md",
        )
    st.download_button(
        "下载完整记录 JSON",
        json.dumps(row, ensure_ascii=False, indent=2),
        key + ".json",
        "application/json",
    )


try:
    db = database(Path(os.getenv("LAB_HOME", ROOT / ".lab")) / "runs.sqlite3")
    history = db.history()
    with st.sidebar:
        st.subheader("Enterprise AI Agent Lab")
        if st.button("工作台"):
            go("home")
        if st.button(f"执行历史 · {len(history)}"):
            go("history")
        if st.button("个人任务清单"):
            go("tasks")
        if st.button("知识库管理"):
            go("index")
        st.caption("本机单用户 · V1.0 开发版")
    page = state.get("page", "home")
    if page == "history":
        st.title("执行历史")
        kind = st.selectbox("场景", ["全部", *TITLES.values()])
        status = st.selectbox("状态", ["全部", *statuses.values()])
        records(
            [
                r
                for r in history
                if kind in ("全部", TITLES[r["scenario"]])
                and status in ("全部", statuses[r["status"]])
            ]
        )
    elif page == "tasks":
        st.title("个人任务清单")
        st.dataframe(db.tasks())
    elif page == "index":
        st.title("知识库管理")
        index_panel()
    elif page == "edit":
        edit()
    elif page == "record":
        record()
    else:
        home()
except (ValueError, sqlite3.Error, OSError) as exc:
    st.error(f"操作未完成，请核对输入、数据库版本或磁盘状态。{exc}")
