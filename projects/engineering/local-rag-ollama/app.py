"""Enterprise AI Agent Lab · 本机多用户工作台。"""

import difflib
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4

import streamlit as st

from lab import audit, auth, quality_review
from lab.audit import AuditEvent
from lab.catalog import HINTS, SAMPLES, TITLES
from lab.links import SOURCES, import_rows
from lab.permissions import (
    LabError,
    NOT_FOUND_MESSAGE,
    PERMISSION_DENIED_MESSAGE,
    PermissionDenied,
    NotFound,
    can_execute,
    can_export_audit,
    can_export_run,
    can_manage_index,
    can_manage_users,
    can_retry_parent,
    can_revise_run,
)
from lab.store import Store
from rag.config import ROOT, Settings
from rag.index import collection_stats, ingest_documents, rollback
from rag.safe_errors import public_error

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
ROLE_NAMES = {"operator": "操作员", "reviewer": "复核员", "admin": "管理员"}


@st.cache_resource
def database(path):
    return Store(path)


def go(page, **data):
    state.update(page=page, **data)
    st.rerun()


def new_task(kind, parent=None):
    go("edit", kind=kind, parent=parent, request=uuid4().hex)


def clear_session():
    state.clear()


def _actor_identity(db, user_id):
    actor_id = None
    actor_name = "anonymous"
    if isinstance(user_id, str) and user_id:
        with db.connection() as conn:
            row = conn.execute(
                "SELECT id, username FROM users WHERE id=?", (user_id,)
            ).fetchone()
        if row is not None:
            actor_id, actor_name = row["id"], row["username"]
    return actor_id, actor_name


def record_session_invalid(db, user_id):
    actor_id, actor_name = _actor_identity(db, user_id)
    audit.record_independent(
        db.path,
        AuditEvent(
            action=audit.ACCESS_DENY,
            resource_type="session",
            resource_id=None if user_id is None else str(user_id),
            outcome="deny",
            actor_id=actor_id,
            actor_name=actor_name,
            detail={
                "attempted_action": "session.resolve",
                "resource_type": "session",
                "resource_id": user_id,
                "reason": "session_invalid",
            },
        ),
    )


def record_access_deny(db, actor, attempted_action, resource_type, resource_id=None):
    audit.record_independent(
        db.path,
        AuditEvent(
            action=audit.ACCESS_DENY,
            resource_type=resource_type,
            resource_id=(
                None if resource_id is None else str(resource_id)
            ),
            outcome="deny",
            actor_id=getattr(actor, "id", None),
            actor_name=getattr(actor, "username", None) or "anonymous",
            detail={
                "attempted_action": attempted_action,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "reason": "forbidden",
            },
        ),
    )


def log_export_click(db_path, user_id, session_version, key, format):
    """下载按钮 on_click：重查会话后写单条 export.run 审计。"""
    try:
        store = database(Path(db_path))
        actor = auth.resolve_session(store.path, user_id, session_version)
        if actor is None:
            actor_id, actor_name = _actor_identity(store, user_id)
            audit.record_independent(
                store.path,
                AuditEvent(
                    action=audit.EXPORT_RUN,
                    resource_type="run",
                    resource_id=None if key is None else str(key),
                    outcome="deny",
                    actor_id=actor_id,
                    actor_name=actor_name,
                    detail={
                        "run_id": key,
                        "format": format,
                        "reason": "session_invalid",
                    },
                ),
            )
            st.session_state["export_error"] = "会话已失效，导出未记录"
            return
        store.log_export(actor, key, format)
        st.session_state["export_notice"] = "已记录导出审计"
    except LabError as exc:
        st.session_state["export_error"] = public_error(exc)
    except (ValueError, sqlite3.Error, OSError):
        st.session_state["export_error"] = "导出记录未完成，请稍后重试"


def log_audit_export_click(
    db_path, user_id, session_version, filters, snapshot_count
):
    """审计 JSON 下载 on_click：只写一条 export.audit，不递归。"""
    try:
        store = database(Path(db_path))
        actor = auth.resolve_session(store.path, user_id, session_version)
        if actor is None:
            actor_id, actor_name = _actor_identity(store, user_id)
            audit.record_independent(
                store.path,
                AuditEvent(
                    action=audit.EXPORT_AUDIT,
                    resource_type="audit",
                    resource_id=None,
                    outcome="deny",
                    actor_id=actor_id,
                    actor_name=actor_name,
                    detail={
                        "format": "json",
                        "filters": dict(filters or {}),
                        "reason": "session_invalid",
                    },
                ),
            )
            st.session_state["audit_export_error"] = "会话已失效，导出未记录"
            return
        if not can_export_audit(actor):
            audit.record_independent(
                store.path,
                AuditEvent(
                    action=audit.EXPORT_AUDIT,
                    resource_type="audit",
                    resource_id=None,
                    outcome="deny",
                    actor_id=actor.id,
                    actor_name=actor.username,
                    detail={
                        "format": "json",
                        "filters": dict(filters or {}),
                        "reason": "forbidden",
                    },
                ),
            )
            st.session_state["audit_export_error"] = PERMISSION_DENIED_MESSAGE
            return
        audit.record_independent(
            store.path,
            AuditEvent(
                action=audit.EXPORT_AUDIT,
                resource_type="audit",
                resource_id=None,
                outcome="allow",
                actor_id=actor.id,
                actor_name=actor.username,
                detail={
                    "format": "json",
                    "count": snapshot_count,
                    "filters": dict(filters or {}),
                },
            ),
        )
        st.session_state["audit_export_notice"] = "已记录审计导出"
    except LabError as exc:
        st.session_state["audit_export_error"] = public_error(exc)
    except (ValueError, sqlite3.Error, OSError):
        st.session_state["audit_export_error"] = "导出记录未完成，请稍后重试"


def bootstrap_page(db):
    st.title("Enterprise AI Agent Lab")
    st.subheader("创建首个管理员")
    st.caption("系统尚未初始化。请创建首个管理员账号，密码至少需要 8 个字符。")
    with st.form("bootstrap"):
        username = st.text_input("用户名", key="bootstrap_username")
        password = st.text_input(
            "密码", type="password", key="bootstrap_password"
        )
        confirm = st.text_input(
            "确认密码", type="password", key="bootstrap_confirm"
        )
        if st.form_submit_button("创建首个管理员", type="primary"):
            if password != confirm:
                st.error("两次输入的密码不一致")
            else:
                try:
                    auth.bootstrap_admin(db.path, username, password)
                except ValueError as exc:
                    st.error(public_error(exc))
                else:
                    clear_session()
                    state["flash"] = "首个管理员已创建，请登录"
                    st.rerun()


def login_page(db):
    st.title("Enterprise AI Agent Lab")
    st.subheader("登录")
    flash = state.pop("flash", None)
    if flash:
        st.success(flash)
    with st.form("login"):
        username = st.text_input("用户名", key="login_username")
        password = st.text_input(
            "密码", type="password", key="login_password"
        )
        if st.form_submit_button("登录", type="primary"):
            try:
                user = auth.authenticate(db.path, username, password)
            except auth.AuthenticationError:
                st.error(auth.LOGIN_FAILED_MESSAGE)
            else:
                clear_session()
                state["user_id"] = user["id"]
                state["session_version"] = user["session_version"]
                st.rerun()


def home(actor, history):
    st.title("企业智能体应用实践平台")
    st.caption("选择一项业务任务，从可编辑的虚构样例开始。所有记录仅保存在本机。")
    if can_execute(actor):
        for i, (kind, title) in enumerate(TITLES.items()):
            if i % 3 == 0:
                cols = st.columns(3)
            with cols[i % 3].container(border=True):
                st.caption(f"{i + 1:02}   /   {kind.upper()}")
                if st.button(title, use_container_width=True, key=f"card-{kind}"):
                    new_task(kind)
                st.write(labels[i])
    else:
        st.info(
            "当前角色为复核员（只读）：可查看、复核与导出全部非 legacy 记录，不能新建或重试任务。"
        )
    if history:
        st.subheader("最近运行")
        records(actor, history[:4])


def records(actor, rows):
    if not rows:
        st.info("暂无记录")
    for r in rows:
        a, b = st.columns([4, 1])
        owner = r.get("owner_id")
        if owner is None:
            marker = " · legacy"
        elif owner == actor.id:
            marker = " · 本人"
        else:
            marker = f" · owner {owner[:8]}"
        a.write(
            f"{TITLES[r['scenario']]} · {statuses[r['status']]} · {r['started_at']} UTC · {r['id'][:7]}{marker}"
        )
        if b.button("查看", key=f"view-{r['id']}"):
            go("record", selected=r["id"])


def index_panel(db, actor):
    if can_manage_index(actor):
        directory = st.text_input(
            "文档目录", str(ROOT / "sample_docs"), key="index_directory"
        )
        if st.button("重建本地索引"):
            try:
                with st.spinner("使用本地嵌入模型构建候选索引…"):
                    ingest_documents(Path(directory), settings, reset=True)
            except Exception as exc:  # noqa: BLE001 — 记录索引/模型失败
                message = public_error(exc)
                db.record_index(actor, "rebuild", False, error=message)
                st.error(message)
            else:
                try:
                    count = collection_stats(settings)["count"]
                except Exception:  # noqa: BLE001 — 统计失败不覆盖成功
                    count = None
                db.record_index(
                    actor, "rebuild", True, fragment_count=count
                )
                st.success("已切换到新索引")
        if st.button("回切上一版索引"):
            try:
                rollback(settings)
            except Exception as exc:  # noqa: BLE001 — 记录索引失败
                message = public_error(exc)
                db.record_index(actor, "rollback", False, error=message)
                st.error(message)
            else:
                try:
                    count = collection_stats(settings)["count"]
                except Exception:  # noqa: BLE001 — 统计失败不覆盖成功
                    count = None
                db.record_index(
                    actor, "rollback", True, fragment_count=count
                )
                st.success("已回切上一版索引")
    try:
        stats = collection_stats(settings)
        st.caption(f"活动索引 · {stats['count']} 个片段")
    except Exception as exc:  # noqa: BLE001 — 展示本地索引错误
        st.error(public_error(exc))


def edit(db, actor, history):
    if not can_execute(actor):
        record_access_deny(db, actor, "run.execute", "run", None)
        st.error(PERMISSION_DENIED_MESSAGE)
        return
    kind = state.get("kind")
    if kind not in TITLES:
        record_access_deny(db, actor, "run.execute", "run", None)
        st.error("无效的任务类型")
        return
    parent_id = state.get("parent")
    previous = db.get(actor, parent_id) if parent_id else None
    if parent_id and not can_retry_parent(actor, previous):
        record_access_deny(db, actor, "run.retry", "run", parent_id)
        st.error(PERMISSION_DENIED_MESSAGE)
        return
    request = state.get("request")
    if not request:
        request = uuid4().hex
        state["request"] = request
    st.title(TITLES[kind])
    payload = dict(previous["input"] if previous else SAMPLES[kind])
    links = previous["config"]["sources"] if previous else []
    model = None
    route = "fixed"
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
                    max(
                        1,
                        previous["config"]["top_k"]
                        if previous
                        else settings.top_k,
                    ),
                ),
            )
            if not model.strip():
                st.warning("请输入模型名称")
                return
            st.caption(
                "请在侧栏建立索引。住宿标准由制度规则核对，其他问题按证据调用模型。"
            )
    elif kind == "expense":
        previous_route = bool(
            previous and previous["config"].get("route") == "tool_route"
        )
        execute_mode = st.radio(
            "执行方式",
            ["固定流程", "模型工具路由（本地只读工具）"],
            horizontal=True,
            index=int(previous_route),
        )
        if execute_mode.startswith("模型工具路由"):
            route = "tool_route"
            model = st.text_input(
                "对话模型",
                previous["config"]["model"]
                if previous and previous["config"].get("model")
                else settings.chat_model,
            )
            if not model.strip():
                st.warning("请输入模型名称")
                return
            st.caption("仅本机只读工具，失败自动回退固定流程")
        else:
            st.caption("固定流程 · 本地计算与模板草稿")
    elif kind == "quality":
        previous_route = previous["config"].get("route") if previous else None
        options = ["固定流程", "本地模型单角色", "本地模型生成 + 独立复核（可选）"]
        index = (
            2
            if previous_route == quality_review.ROUTE_DUAL
            else 1
            if previous_route == quality_review.ROUTE_SINGLE
            else 0
        )
        execute_mode = st.radio(
            "执行方式", options, horizontal=True, index=index
        )
        if execute_mode == "本地模型单角色":
            route = quality_review.ROUTE_SINGLE
            model = st.text_input(
                "对话模型",
                previous["config"]["model"]
                if previous and previous["config"].get("model")
                else settings.chat_model,
            )
            if not model.strip():
                st.warning("请输入模型名称")
                return
            st.caption(
                "本地模型单角色 · 仅填写 D3/D5/D7 非事实措辞 · 失败回退固定流程"
            )
        elif execute_mode.startswith("本地模型生成 + 独立复核"):
            route = quality_review.ROUTE_DUAL
            model = st.text_input(
                "对话模型",
                previous["config"]["model"]
                if previous and previous["config"].get("model")
                else settings.chat_model,
            )
            if not model.strip():
                st.warning("请输入模型名称")
                return
            st.caption(
                "可选双角色 · 程序固定 8D + 非事实措辞生成/复核 · 最多 2 轮 · "
                "失败回退单角色/固定流程"
            )
        else:
            st.caption("固定流程 · 本地计算与模板草稿")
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
                    format_func=lambda x, options=options: options.get(
                        x, "不关联"
                    ),
                )
                if selected:
                    choices[source] = selected
        links = list(choices.values())
        if links:
            if kind == "quality":
                payload = {key: "" for key in payload}
                st.info(
                    "关联模式不自动填入缺失样例。请补齐工单、批次、现象与事件，日志可留空。"
                )
            payload.update(
                import_rows(kind, [db.get(actor, x) for x in links])
            )
    tag = request + "".join(links)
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
                    actor,
                    kind,
                    payload,
                    request,
                    parent_id,
                    model,
                    k,
                    links,
                    route=route,
                )
            go("record", selected=run_id)


def memory_panel(db, actor, row):
    key = row["id"]
    out = row["output"]
    st.subheader("人工确认记忆")
    if row["owner_id"] is None:
        st.caption("legacy 记录不可确认或撤销记忆，仅管理员只读查看。")
        return
    snapshot = out.get("fact_snapshot") or quality_review.fact_snapshot(
        row["input"], out
    )
    keys = list(quality_review.FACT_KEYS)
    selected = st.selectbox(
        "选择确认事实",
        keys,
        format_func=lambda k: f"{k} = {snapshot.get(k)}",
        key=f"memory-fact-{key}",
    )
    expires = st.text_input(
        "过期时间（可选 UTC，如 2027-01-01T00:00:00Z）",
        value="",
        key=f"memory-expires-{key}",
    )
    if st.button("确认保存为记忆", key=f"memory-confirm-{key}"):
        try:
            db.confirm_memory(
                actor,
                key,
                selected,
                snapshot[selected],
                expires_at=(expires.strip() or None),
            )
        except Exception as exc:  # noqa: BLE001
            st.error(public_error(exc))
        else:
            st.rerun()
    try:
        items = [
            m
            for m in db.memories(actor, include_inactive=True)
            if m["run_id"] == key
        ]
    except LabError:
        items = []
    for item in items:
        st.caption(
            f"已保存记忆 · {item['fact_key']} = {item['fact_value']} · "
            f"{item['effective_status']} · 确认人 {item['confirmed_by']}"
        )
        st.json(
            {
                "source_snapshot": item["source_snapshot"],
                "source_digest": item["source_digest"],
                "expires_at": item["expires_at"],
                "revoked_at": item["revoked_at"],
            }
        )
        if item["effective_status"] == "active" and item["valid"]:
            if st.button("撤销记忆", key=f"memory-revoke-{item['id']}"):
                try:
                    db.revoke_memory(actor, item["id"])
                except LabError as exc:
                    st.error(public_error(exc))
                else:
                    st.rerun()


def record(db, actor):
    selected = state.get("selected")
    if not selected:
        record_access_deny(db, actor, "run.view", "run", None)
        raise NotFound()
    row = db.get(actor, selected)
    key = row["id"]
    out = row["output"]
    is_tool_route = row["config"].get("route") == "tool_route"
    is_quality_route = row["config"].get("route") in (
        quality_review.ROUTE_SINGLE,
        quality_review.ROUTE_DUAL,
    )
    route_trace_step = next(
        (step for step in row["steps"] if step["tool"] == "route.trace"),
        None,
    )
    route_payload = (
        out
        if out is not None
        else (
            route_trace_step["result"]
            if route_trace_step and isinstance(route_trace_step.get("result"), dict)
            else {}
        )
    )
    notice = state.pop("export_notice", None)
    if notice:
        st.success(notice)
    error_notice = state.pop("export_error", None)
    if error_notice:
        st.error(error_notice)
    st.title(TITLES[row["scenario"]])
    owner_id = row["owner_id"]
    if owner_id is None:
        owner_label = "legacy（迁移前历史）"
    elif owner_id == actor.id:
        owner_label = actor.username
    else:
        owner_label = f"owner {owner_id[:8]}"
    st.caption(
        f"{statuses[row['status']]} · {row['config']['model'] or '固定流程'} · "
        f"{row['started_at']} UTC · {key[:7]} · 所有者：{owner_label}"
    )
    if is_tool_route:
        format_label = "JSON" if row["config"].get("format_json") else "文本"
        route_tool_count = len(route_payload.get("tool_calls") or [])
        st.caption(
            "模型工具路由（local_model）· "
            f"模型 {row['config'].get('model') or '未记录'} · "
            f"格式 {format_label} · "
            f"调用 模型 {route_payload.get('model_calls', 0)} / 工具 {route_tool_count} · "
            f"耗时 {route_payload.get('elapsed_ms', 0)} ms"
        )
    if is_quality_route:
        st.caption(
            f"8D 模型路径（{row['config'].get('route')}）· "
            f"请求 {route_payload.get('requested_mode')} · "
            f"实际 {route_payload.get('review_mode')} · "
            f"复核 {route_payload.get('review_rounds', 0)} 轮 · "
            f"调用 {route_payload.get('model_calls', 0)} 次 · "
            f"耗时 {route_payload.get('model_elapsed_ms', 0)} ms"
        )
    if owner_id is None:
        st.info("legacy 记录：迁移前 V1 历史，仅管理员可见与操作。")
    if row["error"]:
        st.error(public_error(row["error"]))
    if is_tool_route and route_payload.get("fallback_used"):
        st.warning(
            "工具路由失败，已回退固定流程 · "
            f"原因：{route_payload.get('fallback_reason')}"
        )
    if is_quality_route and route_payload.get("fallback_used"):
        st.warning(
            "8D 模型路径失败，已回退固定流程 · "
            f"原因：{route_payload.get('fallback_reason')}"
        )
    if row["parent_id"] and st.button("查看上次执行"):
        go("record", selected=row["parent_id"])
    if (
        row["status"] != "running"
        and can_retry_parent(actor, row)
        and st.button("修改并重试")
    ):
        new_task(row["scenario"], key)
    if out:
        for warning in out["warnings"]:
            st.warning(warning)
        st.subheader("原始结果")
        st.text(out["draft"])
        if is_tool_route:
            st.caption("程序事实（只读）")
            st.json(out["facts"])
        if is_quality_route:
            st.caption("程序事实（只读）")
            st.json(out.get("fact_snapshot") or {})
        if "counts" in out["facts"]:
            counts = out["facts"]["counts"]
            for device, count in sorted(counts.items()):
                st.progress(
                    count / sum(counts.values()),
                    text=f"{device} · {count} 条离线事件",
                )
        for i, cite in enumerate(out["citations"], 1):
            with st.expander(f"[{i}] {cite['source']}"):
                st.text(cite["text"])
    if is_tool_route:
        with st.expander("工具路由轨迹"):
            st.caption("模型原文仅留档，不参与事实")
            st.json(
                {
                    "route": route_payload.get("route", "tool_route"),
                    "route_version": route_payload.get("route_version", "2"),
                    "status": route_payload.get("status", row["status"]),
                    "error": route_payload.get("error", row["error"]),
                    "model": row["config"].get("model"),
                    "format_json": row["config"].get("format_json"),
                    "temperature": row["config"].get("temperature"),
                    "model_calls": route_payload.get("model_calls", 0),
                    "fallback_used": route_payload.get("fallback_used", False),
                    "fallback_reason": route_payload.get("fallback_reason"),
                    "tool_calls": route_payload.get("tool_calls", []),
                    "tool_result": route_payload.get("tool_result", []),
                    "trace": route_payload.get("trace", []),
                    "model_raw": route_payload.get("model_raw", []),
                    "elapsed_ms": route_payload.get("elapsed_ms", 0),
                }
            )
    if is_quality_route:
        with st.expander("复核轨迹"):
            st.caption("模型原文仅留档，不参与事实")
            st.json(
                {
                    "route": route_payload.get("route"),
                    "route_version": route_payload.get("route_version"),
                    "requested_mode": route_payload.get("requested_mode"),
                    "review_mode": route_payload.get("review_mode"),
                    "fallback_used": route_payload.get("fallback_used"),
                    "fallback_reason": route_payload.get("fallback_reason"),
                    "review_rounds": route_payload.get("review_rounds", 0),
                    "model_calls": route_payload.get("model_calls", 0),
                    "model_elapsed_ms": route_payload.get("model_elapsed_ms", 0),
                    "trace": route_payload.get("trace", []),
                    "model_raw": route_payload.get("model_raw", []),
                }
            )
    with st.expander("执行步骤与参数"):
        st.json(row["config"])
        for step in row["steps"]:
            st.write(f"{step['tool']} · {step['elapsed_ms']} ms")
            st.json(step)
    if row["status"] == "review":
        revisions = row["revisions"]
        review_stats = {
            "revision_count": len(revisions),
            "edit_count": sum(1 for r in revisions if r["decision"] == "edit"),
            "accept_count": sum(
                1 for r in revisions if r["decision"] == "accept"
            ),
            "return_count": sum(
                1 for r in revisions if r["decision"] == "return"
            ),
            "note_present_count": sum(
                1 for r in revisions if bool((r.get("note") or "").strip())
            ),
        }
        st.subheader("复核统计")
        st.caption(
            f"修订次数 {review_stats['revision_count']} · "
            f"编辑 {review_stats['edit_count']} · "
            f"接受 {review_stats['accept_count']} · "
            f"退回 {review_stats['return_count']} · "
            f"有意见 {review_stats['note_present_count']}"
        )
        st.json(review_stats)
    if row["status"] == "review" and can_revise_run(actor, row):
        revisions = row["revisions"]
        names = {"edit": "编辑", "accept": "接受", "return": "退回"}
        st.subheader("人工复核")
        versions = [out["draft"]] + [r["draft"] for r in revisions]
        n = st.selectbox(
            "版本",
            range(len(versions)),
            index=len(revisions),
            format_func=lambda i: (
                f"V{i} · "
                + (names[revisions[i - 1]["decision"]] if i else "原稿")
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
                db.revise(actor, key, choice, draft, note, len(revisions))
                st.rerun()
        if can_export_run(actor, row):
            sources = "\n".join(
                f"- {c['source']}" for c in out["citations"]
            )
            st.download_button(
                "下载选定版本 Markdown",
                versions[n] + "\n\n## 来源\n" + sources,
                f"{key}-v{n}.md",
                key=f"download-markdown-{key}-{n}",
                on_click=log_export_click,
                args=(
                    str(db.path),
                    state["user_id"],
                    state["session_version"],
                    key,
                    "markdown",
                ),
            )
    if (
        row["scenario"] == "quality"
        and row["status"] == "review"
        and actor.role != "reviewer"
        and out is not None
    ):
        memory_panel(db, actor, row)
    if can_export_run(actor, row):
        st.download_button(
            "下载完整记录 JSON",
            json.dumps(row, ensure_ascii=False, indent=2),
            key + ".json",
            "application/json",
            key=f"download-json-{key}",
            on_click=log_export_click,
            args=(
                str(db.path),
                state["user_id"],
                state["session_version"],
                key,
                "json",
            ),
        )


def users_page(db, actor):
    if not can_manage_users(actor):
        auth.list_users(db.path, actor)
        return
    st.title("用户管理")
    users = auth.list_users(db.path, actor)

    st.subheader("创建用户")
    with st.form("create-user"):
        username = st.text_input("用户名", key="create_user_username")
        password = st.text_input(
            "密码", type="password", key="create_user_password"
        )
        role = st.selectbox(
            "角色",
            list(auth.ROLES),
            format_func=lambda r: ROLE_NAMES.get(r, r),
            key="create_user_role",
        )
        if st.form_submit_button("创建用户"):
            try:
                auth.create_user(db.path, actor, username, password, role)
            except (ValueError, PermissionDenied, NotFound, LabError) as exc:
                st.error(public_error(exc))
            else:
                st.rerun()

    st.subheader("现有用户")
    for user in users:
        uid = user["id"]
        active = bool(user["active"])
        with st.container(border=True):
            locked = user["locked_until"]
            status_label = "启用" if active else "停用"
            lock_text = f" · 锁定至 {locked}" if locked else ""
            st.write(
                f"{user['username']} · {ROLE_NAMES.get(user['role'], user['role'])} · "
                f"{status_label} · 失败次数 {user['failed_attempts']}{lock_text}"
            )
            toggle_key = f"disable-{uid}" if active else f"enable-{uid}"
            if st.button("停用" if active else "启用", key=toggle_key):
                try:
                    if active:
                        auth.disable_user(db.path, actor, uid)
                    else:
                        auth.enable_user(db.path, actor, uid)
                except (ValueError, PermissionDenied, NotFound, LabError) as exc:
                    st.error(public_error(exc))
                else:
                    st.rerun()
            new_role = st.selectbox(
                "角色",
                list(auth.ROLES),
                index=list(auth.ROLES).index(user["role"]),
                format_func=lambda r: ROLE_NAMES.get(r, r),
                key=f"role-{uid}",
            )
            if st.button("更改角色", key=f"role-btn-{uid}"):
                try:
                    auth.change_user_role(db.path, actor, uid, new_role)
                except (ValueError, PermissionDenied, NotFound, LabError) as exc:
                    st.error(public_error(exc))
                else:
                    st.rerun()
            new_password = st.text_input(
                "新密码", type="password", key=f"new-password-{uid}"
            )
            if st.button("重置密码", key=f"reset-password-{uid}"):
                try:
                    auth.reset_password(db.path, actor, uid, new_password)
                except (ValueError, PermissionDenied, NotFound, LabError) as exc:
                    st.error(public_error(exc))
                else:
                    st.rerun()
            if st.button("解锁", key=f"unlock-{uid}"):
                try:
                    auth.unlock_user(db.path, actor, uid)
                except (ValueError, PermissionDenied, NotFound, LabError) as exc:
                    st.error(public_error(exc))
                else:
                    st.rerun()


def audit_page(db, actor):
    admin_view = can_export_audit(actor)
    st.title("审计日志" if admin_view else "我的审计")
    if admin_view:
        notice = state.pop("audit_export_notice", None)
        if notice:
            st.success(notice)
        error_notice = state.pop("audit_export_error", None)
        if error_notice:
            st.error(error_notice)
        action = st.selectbox(
            "事件类型",
            ["全部", *sorted(audit.ACTIONS)],
            key="audit-action-filter",
        )
        outcome = st.selectbox(
            "结果", ["全部", "allow", "deny"], key="audit-outcome-filter"
        )
        filters = {}
        if action != "全部":
            filters["action"] = action
        if outcome != "全部":
            filters["outcome"] = outcome
        entries = db.audit_entries(actor, filters)
        verification = db.verify_audit(actor)
        if verification["ok"]:
            st.success("哈希链校验通过")
        else:
            st.error(
                "哈希链校验失败 · 首个异常 ID："
                f"{verification['first_bad_id']} · 原因：{verification['reason']}"
            )
        payload = audit.export_payload(db.path, actor, filters)
        snapshot = json.dumps(payload, ensure_ascii=False, indent=2)
        st.download_button(
            "导出审计 JSON",
            snapshot,
            "audit-log.json",
            "application/json",
            key="audit-export",
            on_click=log_audit_export_click,
            args=(
                str(db.path),
                state["user_id"],
                state["session_version"],
                filters,
                payload["count"],
            ),
        )
        st.caption(
            "哈希链仅用于检测常规篡改与误改；拥有本机数据库文件写权限者可重算或截断尾部。"
        )
    else:
        error_notice = state.pop("audit_export_error", None)
        if error_notice:
            st.error(error_notice)
        st.caption("仅显示本人作为操作者的审计记录（只读），不提供导出与校验。")
        entries = db.audit_entries(actor)
    if not entries:
        st.info("暂无审计记录")
    for entry in entries:
        st.markdown(
            f"#{entry['id']} · {entry['created_at']} · {entry['actor_name']} · "
            f"{entry['action']} · {entry['outcome']} · {entry['resource_type']} "
            f"{entry['resource_id'] or ''}"
        )
        with st.expander(f"详情 #{entry['id']}"):
            st.json(entry["detail"])


def tasks_page(db, actor):
    st.title("个人任务清单")
    if actor.role == "reviewer":
        st.info("复核员仅可只读查看全部非 legacy 任务清单。")
    st.dataframe(db.tasks(actor))
    if actor.role != "reviewer":
        st.subheader("我的记忆")
        items = db.memories(actor, include_inactive=True)
        if not items:
            st.caption("暂无记忆")
        for item in items:
            st.write(
                f"{item['fact_key']} = {item['fact_value']} · "
                f"{item['effective_status']} · "
                f"来源 {item['source_snapshot'].get('schema')} · "
                f"确认于 {item['confirmed_at']}"
            )


def history_page(actor, history):
    st.title("执行历史")
    kind = st.selectbox("场景", ["全部", *TITLES.values()])
    status = st.selectbox("状态", ["全部", *statuses.values()])
    records(
        actor,
        [
            r
            for r in history
            if kind in ("全部", TITLES[r["scenario"]])
            and status in ("全部", statuses[r["status"]])
        ],
    )


def authenticated(db, actor):
    history = db.history(actor)
    with st.sidebar:
        st.subheader("Enterprise AI Agent Lab")
        st.write(f"用户：{actor.username}")
        st.caption(f"角色：{ROLE_NAMES.get(actor.role, actor.role)}")
        if st.button("退出"):
            auth.record_logout(db.path, actor)
            clear_session()
            st.rerun()
        if st.button("工作台"):
            go("home")
        if st.button(f"执行历史 · {len(history)}"):
            go("history")
        if st.button("个人任务清单"):
            go("tasks")
        if st.button("知识库管理"):
            go("index")
        if can_manage_users(actor) and st.button("用户管理"):
            go("users")
        if can_export_audit(actor):
            if st.button("审计日志"):
                go("audit")
        elif st.button("我的审计"):
            go("audit")
        st.caption("V1.1 多用户与审计 · 本机单进程")
    page = state.get("page", "home")
    if page == "history":
        history_page(actor, history)
    elif page == "tasks":
        tasks_page(db, actor)
    elif page == "index":
        st.title("知识库管理")
        index_panel(db, actor)
    elif page == "edit":
        edit(db, actor, history)
    elif page == "record":
        record(db, actor)
    elif page == "users":
        users_page(db, actor)
    elif page == "audit":
        audit_page(db, actor)
    else:
        home(actor, history)


def main():
    db_path = Path(os.getenv("LAB_HOME", ROOT / ".lab")) / "runs.sqlite3"
    db = database(db_path)
    if not auth.has_users(db.path):
        bootstrap_page(db)
        return
    user_id = state.get("user_id")
    session_version = state.get("session_version")
    if user_id and session_version is not None:
        actor = auth.resolve_session(db.path, user_id, session_version)
        if actor is None:
            record_session_invalid(db, user_id)
            clear_session()
            state["flash"] = "会话已失效，请重新登录"
            login_page(db)
            return
        authenticated(db, actor)
        return
    login_page(db)


try:
    main()
except PermissionDenied:
    st.error(PERMISSION_DENIED_MESSAGE)
except NotFound:
    st.error(NOT_FOUND_MESSAGE)
except ValueError as exc:
    st.error(public_error(exc))
except LabError as exc:
    st.error(public_error(exc))
except (sqlite3.Error, OSError):
    st.error("操作未完成，请核对输入、数据库版本或磁盘状态。")
