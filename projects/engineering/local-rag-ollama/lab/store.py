"""单进程工作台。每次写入单独提交，推理期间不持有数据库锁。"""

import json
import sqlite3
import time
from contextlib import closing, contextmanager
from uuid import uuid4

from rag.config import ROOT, Settings
from rag.qa import answer

from . import audit
from .audit import AuditEvent
from .permissions import (
    NotFound,
    PermissionDenied,
    can_execute,
    can_export_audit,
    can_export_run,
    can_link_upstream,
    can_manage_index,
    can_retry_parent,
    can_revise_run,
    can_verify_audit,
    can_view_run,
    runs_visibility,
    tasks_visibility,
)
from .scenarios import execute

V2_SQL = ROOT / "docs/v2-storage.sql"
INVALID_VERSION_MESSAGE = "无法识别任务数据库版本，停止写入"


def encode(data):
    return json.dumps(data, ensure_ascii=False)


def _actor_name(actor):
    name = getattr(actor, "username", None)
    return name if isinstance(name, str) and name else "anonymous"


def _existing_actor_id(db, actor):
    raw = getattr(actor, "id", None)
    if not isinstance(raw, str) or not raw:
        return None
    row = db.execute("SELECT 1 FROM users WHERE id=?", (raw,)).fetchone()
    return raw if row is not None else None


# V1 → V2 迁移语句：全部在单个 BEGIN IMMEDIATE 事务内逐条执行。
_V1_TO_V2_STATEMENTS = (
    # 1. users、audit_log 与审计保护触发器
    """CREATE TABLE users (
      id TEXT PRIMARY KEY NOT NULL,
      username TEXT NOT NULL COLLATE NOCASE UNIQUE
        CHECK(length(trim(username)) BETWEEN 1 AND 32),
      password_hash TEXT NOT NULL,
      role TEXT NOT NULL CHECK(role IN ('operator','reviewer','admin')),
      active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
      failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK(failed_attempts>=0),
      locked_until TEXT,
      session_version INTEGER NOT NULL DEFAULT 1 CHECK(session_version>0),
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE audit_log (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      created_at TEXT NOT NULL,
      actor_id TEXT REFERENCES users(id),
      actor_name TEXT NOT NULL,
      action TEXT NOT NULL,
      resource_type TEXT NOT NULL,
      resource_id TEXT,
      outcome TEXT NOT NULL CHECK(outcome IN ('allow','deny')),
      detail_json TEXT NOT NULL CHECK(json_valid(detail_json)),
      prev_hash TEXT NOT NULL CHECK(length(prev_hash)=64),
      entry_hash TEXT NOT NULL CHECK(length(entry_hash)=64)
    )""",
    "CREATE INDEX audit_actor_time ON audit_log(actor_id, id DESC)",
    "CREATE INDEX audit_action_time ON audit_log(action, id DESC)",
    """CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_log
    BEGIN
      SELECT RAISE(ABORT,'audit log is append-only');
    END""",
    """CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_log
    BEGIN
      SELECT RAISE(ABORT,'audit log is append-only');
    END""",
    # 2. runs 增加 owner_id，重建触发器与索引
    "ALTER TABLE runs ADD COLUMN owner_id TEXT REFERENCES users(id)",
    "DROP TRIGGER retry_guard",
    "DROP TRIGGER run_update_guard",
    """CREATE TRIGGER retry_guard BEFORE INSERT ON runs
    WHEN NEW.parent_id IS NOT NULL AND NOT EXISTS (
      SELECT 1 FROM runs WHERE id=NEW.parent_id
        AND scenario=NEW.scenario AND status!='running'
    )
    BEGIN
      SELECT RAISE(ABORT,'invalid retry parent');
    END""",
    """CREATE TRIGGER run_owner_guard BEFORE INSERT ON runs
    WHEN NEW.owner_id IS NULL
    BEGIN
      SELECT RAISE(ABORT,'run owner required');
    END""",
    """CREATE TRIGGER run_update_guard BEFORE UPDATE ON runs
    WHEN OLD.status!='running' OR NEW.status='running'
      OR NEW.id!=OLD.id OR NEW.request_key!=OLD.request_key
      OR NEW.parent_id IS NOT OLD.parent_id OR NEW.scenario!=OLD.scenario
      OR NEW.mode!=OLD.mode OR NEW.input_json!=OLD.input_json
      OR NEW.config_json!=OLD.config_json OR NEW.started_at!=OLD.started_at
      OR NEW.owner_id IS NOT OLD.owner_id
    BEGIN
      SELECT RAISE(ABORT,'invalid run transition');
    END""",
    "DROP INDEX run_history",
    "CREATE INDEX run_history ON runs(owner_id, scenario, started_at DESC)",
    "CREATE INDEX run_owner_time ON runs(owner_id, started_at DESC)",
    # 3. revisions 增加 actor_id，重建 revision_guard
    "ALTER TABLE revisions ADD COLUMN actor_id TEXT REFERENCES users(id)",
    "DROP TRIGGER revision_guard",
    """CREATE TRIGGER revision_guard BEFORE INSERT ON revisions
    WHEN NOT EXISTS (SELECT 1 FROM runs WHERE id=NEW.run_id AND status='review')
      OR NEW.version!=(SELECT coalesce(max(version),0)+1 FROM revisions WHERE run_id=NEW.run_id)
      OR (NEW.decision='return' AND length(trim(NEW.note,char(9,10,13,32)))=0)
      OR NEW.actor_id IS NULL
    BEGIN
      SELECT RAISE(ABORT,'invalid review');
    END""",
    # 4. tasks 重建为 owner 维度唯一
    """CREATE TABLE tasks_v2 (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      owner_id TEXT REFERENCES users(id),
      source_type TEXT NOT NULL,
      source_id TEXT NOT NULL,
      action_id TEXT NOT NULL,
      title TEXT NOT NULL,
      due_on TEXT,
      run_id TEXT NOT NULL REFERENCES runs(id)
    )""",
    """INSERT INTO tasks_v2(owner_id,source_type,source_id,action_id,title,due_on,run_id)
       SELECT NULL,source_type,source_id,action_id,title,due_on,run_id FROM tasks""",
    "DROP TABLE tasks",
    "ALTER TABLE tasks_v2 RENAME TO tasks",
    """CREATE UNIQUE INDEX task_identity
      ON tasks(ifnull(owner_id,'~legacy'), source_type, source_id, action_id)""",
    "CREATE INDEX task_owner_due ON tasks(owner_id, due_on)",
    """CREATE TRIGGER task_owner_guard BEFORE INSERT ON tasks
    WHEN NEW.owner_id IS NULL OR NOT EXISTS (
      SELECT 1 FROM runs WHERE id=NEW.run_id AND owner_id=NEW.owner_id
    )
    BEGIN
      SELECT RAISE(ABORT,'task owner mismatch');
    END""",
)


def _migrate_v1(db):
    """在调用方连接上以单事务把 V1 库迁移到 V2；失败整体回滚。"""
    db.execute("BEGIN IMMEDIATE")
    try:
        for statement in _V1_TO_V2_STATEMENTS:
            db.execute(statement)
        audit.append(
            db,
            AuditEvent(
                action=audit.SYSTEM_MIGRATE,
                resource_type="database",
                outcome="allow",
                actor_id=None,
                actor_name="system",
                detail={"from": 1, "to": 2},
            ),
        )
        db.execute("PRAGMA user_version = 2")
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def _recover_running(db):
    """启动恢复：将遗留 running run 标为 interrupted 并同事务写审计。"""
    db.execute("BEGIN IMMEDIATE")
    try:
        count = db.execute(
            """UPDATE runs SET status='interrupted',error='上次执行中断',
               finished_at=CURRENT_TIMESTAMP WHERE status='running'"""
        ).rowcount
        if count:
            audit.append(
                db,
                AuditEvent(
                    action=audit.SYSTEM_RECOVER,
                    resource_type="database",
                    outcome="allow",
                    actor_id=None,
                    actor_name="system",
                    detail={"interrupted": count},
                ),
            )
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


class Store:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                has_objects = (
                    db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
                    is not None
                )
                if has_objects:
                    raise ValueError(INVALID_VERSION_MESSAGE)
                db.executescript(V2_SQL.read_text(encoding="utf8"))
            elif version == 1:
                _migrate_v1(db)
            elif version != 2:
                raise ValueError(INVALID_VERSION_MESSAGE)
            _recover_running(db)

    @contextmanager
    def connection(self):
        with closing(sqlite3.connect(self.path, timeout=3)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA recursive_triggers=ON")
            yield db

    def _record_deny(self, actor, attempted_action, resource_type, resource_id, reason):
        with self.connection() as db:
            return audit.record_independent(
                db,
                AuditEvent(
                    action=audit.ACCESS_DENY,
                    resource_type=resource_type,
                    resource_id=None if resource_id is None else str(resource_id),
                    outcome="deny",
                    actor_id=_existing_actor_id(db, actor),
                    actor_name=_actor_name(actor),
                    detail={
                        "attempted_action": attempted_action,
                        "resource_type": resource_type,
                        "resource_id": resource_id,
                        "reason": reason,
                    },
                ),
            )

    def _session_invalid_reason(self, db, actor):
        actor_id = getattr(actor, "id", None)
        if not isinstance(actor_id, str) or not actor_id:
            return "session_invalid"
        row = db.execute(
            "SELECT role, active, session_version FROM users WHERE id=?",
            (actor_id,),
        ).fetchone()
        if row is None or row[1] != 1:
            return "session_invalid"
        if row[0] != getattr(actor, "role", None):
            return "session_invalid"
        actor_version = getattr(actor, "session_version", None)
        if actor_version is not None and actor_version != row[2]:
            return "session_invalid"
        return None

    def _validate_actor(self, db, actor, attempted_action, resource_type, resource_id):
        reason = self._session_invalid_reason(db, actor)
        if reason is None:
            return
        if db.in_transaction:
            db.execute("ROLLBACK")
        self._record_deny(
            actor, attempted_action, resource_type, resource_id, reason
        )
        raise PermissionDenied()

    def history(self, actor):
        clause, params = runs_visibility(actor)
        with self.connection() as db:
            self._validate_actor(db, actor, "run.history", "run", None)
            return [
                dict(r)
                for r in db.execute(
                    f"""SELECT id,owner_id,scenario,status,started_at
                        FROM runs WHERE {clause}
                        ORDER BY started_at DESC, rowid DESC""",
                    params,
                )
            ]

    def tasks(self, actor):
        clause, params = tasks_visibility(actor)
        with self.connection() as db:
            self._validate_actor(db, actor, "task.list", "task", None)
            return [
                dict(r)
                for r in db.execute(
                    f"""SELECT * FROM tasks WHERE {clause}
                        ORDER BY due_on IS NULL, due_on, id""",
                    params,
                )
            ]

    def get(self, actor, key):
        denied = False
        with self.connection() as db:
            self._validate_actor(db, actor, "run.view", "run", key)
            row = db.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone()
            run = dict(row) if row is not None else None
            if run is None or not can_view_run(actor, run):
                denied = True
            else:
                item = run
                item["revisions"] = [
                    dict(r)
                    for r in db.execute(
                        "SELECT * FROM revisions WHERE run_id=? ORDER BY version",
                        (key,),
                    )
                ]
                item["steps"] = [
                    dict(r)
                    for r in db.execute(
                        "SELECT * FROM steps WHERE run_id=? ORDER BY seq", (key,)
                    )
                ]
        if denied:
            self._record_deny(actor, "run.view", "run", key, "not_found")
            raise NotFound()
        for row in [item, *item["steps"]]:
            for name in list(row):
                if name.endswith("_json"):
                    row[name[:-5]] = json.loads(row.pop(name) or "null")
        return item

    def revise(self, actor, key, decision, draft, note, expected=None):
        failure = None
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_actor(db, actor, "review.revise", "run", key)
                row = db.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone()
                run = dict(row) if row is not None else None
                if run is None or not can_view_run(actor, run):
                    failure = ("not_found", NotFound())
                elif not can_revise_run(actor, run):
                    if run["status"] != "review":
                        failure = (
                            "invalid_state",
                            ValueError("仅可复核有结果的任务"),
                        )
                    else:
                        failure = ("forbidden", PermissionDenied())
                elif not draft.strip() or (
                    decision == "return" and not note.strip()
                ):
                    failure = (
                        "invalid_input",
                        ValueError("草稿不能为空，退回时请填写理由"),
                    )
                elif decision not in ("edit", "accept", "return"):
                    failure = ("invalid_input", ValueError("无效的复核处理"))
                else:
                    version = db.execute(
                        "SELECT count(*) FROM revisions WHERE run_id=?", (key,)
                    ).fetchone()[0]
                    if expected is not None and expected != version:
                        failure = (
                            "version_conflict",
                            ValueError("记录已更新，请重新加载"),
                        )
                    else:
                        db.execute(
                            """INSERT INTO revisions
                               (run_id,version,decision,draft,note,actor_id)
                               VALUES(?,?,?,?,?,?)""",
                            (
                                key,
                                version + 1,
                                decision,
                                draft,
                                note,
                                getattr(actor, "id", None),
                            ),
                        )
                        audit.append(
                            db,
                            AuditEvent(
                                action=audit.REVIEW_REVISE,
                                resource_type="run",
                                resource_id=key,
                                outcome="allow",
                                actor_id=getattr(actor, "id", None),
                                actor_name=_actor_name(actor),
                                detail={
                                    "run_id": key,
                                    "version": version + 1,
                                    "decision": decision,
                                    "note_present": bool(note.strip()),
                                },
                            ),
                        )
                        db.execute("COMMIT")
                        return None
                db.execute("ROLLBACK")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        reason, exc = failure
        self._record_deny(actor, "review.revise", "run", key, reason)
        raise exc

    def run(
        self,
        actor,
        scenario,
        payload,
        request,
        parent=None,
        model=None,
        top_k=4,
        links=(),
    ):
        links = list(links or ())
        key = uuid4().hex
        settings = Settings()
        config = {
            "model": model,
            "top_k": top_k,
            "threshold": settings.max_distance,
            "embedding": settings.embed_model,
            "version": "1.0",
            "dataset": "sample-v1",
            "sources": links,
        }
        failure = None
        prior_id = None
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_actor(db, actor, "run.execute", "run", None)
                if not can_execute(actor):
                    failure = (
                        PermissionDenied(),
                        "run.execute",
                        None,
                        "forbidden",
                    )
                if failure is None and parent is not None:
                    prow_row = db.execute(
                        "SELECT * FROM runs WHERE id=?", (parent,)
                    ).fetchone()
                    prow = dict(prow_row) if prow_row is not None else None
                    if prow is None or not can_view_run(actor, prow):
                        failure = (
                            NotFound(),
                            "run.retry",
                            parent,
                            "parent_not_found",
                        )
                    elif not can_retry_parent(actor, prow):
                        failure = (
                            PermissionDenied(),
                            "run.retry",
                            parent,
                            "parent_forbidden",
                        )
                    elif prow["scenario"] != scenario:
                        failure = (
                            ValueError("重试任务需与父任务同场景"),
                            "run.retry",
                            parent,
                            "parent_scenario_mismatch",
                        )
                    elif prow["status"] == "running":
                        failure = (
                            ValueError("父任务尚未结束，暂不可重试"),
                            "run.retry",
                            parent,
                            "parent_running",
                        )
                if failure is None:
                    for link in links:
                        link_row = db.execute(
                            "SELECT * FROM runs WHERE id=?", (link,)
                        ).fetchone()
                        row = dict(link_row) if link_row is not None else None
                        if row is None or not can_view_run(actor, row):
                            failure = (
                                NotFound(),
                                "run.link",
                                link,
                                "link_not_found",
                            )
                            break
                        if not can_link_upstream(actor, row):
                            failure = (
                                PermissionDenied(),
                                "run.link",
                                link,
                                "link_forbidden",
                            )
                            break
                if failure is None:
                    prior = db.execute(
                        "SELECT id,owner_id FROM runs WHERE request_key=?",
                        (request,),
                    ).fetchone()
                    if prior is not None:
                        owner = prior["owner_id"]
                        actor_id = getattr(actor, "id", None)
                        if (
                            owner is not None
                            and isinstance(actor_id, str)
                            and actor_id
                            and owner == actor_id
                        ):
                            prior_id = prior["id"]
                        else:
                            failure = (
                                PermissionDenied(),
                                "run.execute",
                                request,
                                "request_key_conflict",
                            )
                    else:
                        mode = "local_model" if model else "rules"
                        db.execute(
                            """INSERT INTO runs
                               (id,request_key,parent_id,scenario,mode,input_json,
                                config_json,owner_id)
                               VALUES(?,?,?,?,?,?,?,?)""",
                            (
                                key,
                                request,
                                parent,
                                scenario,
                                mode,
                                encode(payload),
                                encode(config),
                                getattr(actor, "id", None),
                            ),
                        )
                        audit.append(
                            db,
                            AuditEvent(
                                action=audit.RUN_START,
                                resource_type="run",
                                resource_id=key,
                                outcome="allow",
                                actor_id=getattr(actor, "id", None),
                                actor_name=_actor_name(actor),
                                detail={
                                    "run_id": key,
                                    "scenario": scenario,
                                    "parent_id": parent,
                                    "mode": mode,
                                },
                            ),
                        )
                if failure is not None or prior_id is not None:
                    db.execute("ROLLBACK")
                else:
                    db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        if failure is not None:
            exc, action, resource_id, reason = failure
            self._record_deny(actor, action, "run", resource_id, reason)
            raise exc
        if prior_id is not None:
            return prior_id

        start = time.monotonic()
        status = "review"
        error = None
        out = None
        try:
            if model:
                if scenario != "knowledge" or not payload["问题"].strip():
                    raise ValueError("本地模型模式需要知识问答问题")
                res = answer(payload["问题"], settings, model, top_k)
                out = {
                    "draft": res["answer"],
                    "citations": res["sources"],
                    "facts": {
                        "generated": res["generated"],
                        "distances": [h["distance"] for h in res["hits"]],
                    },
                    "warnings": [] if res["sources"] else ["缺少有效依据"],
                }
            else:
                out = execute(scenario, payload)
            if not out["citations"]:
                status = "needs_input"
        except Exception as exc:  # noqa: BLE001 — 持久化任务失败原因
            status = (
                "needs_input" if isinstance(exc, ValueError) and not model else "failed"
            )
            error = str(exc) or type(exc).__name__
        elapsed = round((time.monotonic() - start) * 1000)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if scenario == "personal" and out:
                    for task in out["facts"]["tasks"]:
                        prior = db.execute(
                            """SELECT title,due_on FROM tasks
                               WHERE owner_id=? AND source_type=?
                                 AND source_id=? AND action_id=?""",
                            (getattr(actor, "id", None), *task[:3]),
                        ).fetchone()
                        if prior and list(prior) != task[3:]:
                            error = "相同来源编号的任务内容冲突，请核对原记录"
                            status = "needs_input"
                            break
                    else:
                        db.executemany(
                            """INSERT OR IGNORE INTO tasks
                               (owner_id,source_type,source_id,action_id,title,
                                due_on,run_id)
                               VALUES(?,?,?,?,?,?,?)""",
                            [
                                (getattr(actor, "id", None), *task, key)
                                for task in out["facts"]["tasks"]
                            ],
                        )
                db.execute(
                    """INSERT INTO steps
                       (run_id,seq,tool,args_json,result_json,elapsed_ms)
                       VALUES(?,?,?,?,?,?)""",
                    (
                        key,
                        1,
                        "rag.answer" if model else scenario,
                        encode(payload),
                        encode(out or {"error": error}),
                        elapsed,
                    ),
                )
                db.execute(
                    """UPDATE runs SET finished_at=CURRENT_TIMESTAMP,
                       status=?,output_json=?,error=? WHERE id=?""",
                    (status, encode(out) if out else None, error, key),
                )
                audit.append(
                    db,
                    AuditEvent(
                        action=audit.RUN_FINISH,
                        resource_type="run",
                        resource_id=key,
                        outcome="allow",
                        actor_id=getattr(actor, "id", None),
                        actor_name=_actor_name(actor),
                        detail={
                            "run_id": key,
                            "status": status,
                            "error": error,
                            "citations": (
                                len(out.get("citations", [])) if out else 0
                            ),
                        },
                    ),
                )
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return key

    def log_export(self, actor, key, format):
        with self.connection() as db:
            self._validate_actor(db, actor, "export.run", "run", key)
            if format not in ("json", "markdown"):
                raise ValueError("不支持的导出格式")
            row = db.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone()
            run = dict(row) if row is not None else None
            allowed = run is not None and can_export_run(actor, run)
            detail = {"run_id": key, "format": format}
            if not allowed:
                detail["reason"] = "not_found"
            result = audit.record_independent(
                db,
                AuditEvent(
                    action=audit.EXPORT_RUN,
                    resource_type="run",
                    resource_id=None if key is None else str(key),
                    outcome="allow" if allowed else "deny",
                    actor_id=_existing_actor_id(db, actor),
                    actor_name=_actor_name(actor),
                    detail=detail,
                ),
            )
        if not allowed:
            raise NotFound()
        return result

    def audit_entries(self, actor, filters=None):
        with self.connection() as db:
            self._validate_actor(db, actor, "audit.view", "audit", None)
        return audit.query_entries(self.path, actor, filters)

    def export_audit(self, actor, format="json", filters=None):
        with self.connection() as db:
            self._validate_actor(db, actor, "export.audit", "audit", None)
        if not can_export_audit(actor):
            self._record_deny(actor, "export.audit", "audit", None, "forbidden")
            raise PermissionDenied()
        if format != "json":
            raise ValueError("不支持的审计导出格式")
        payload = audit.export_payload(self.path, actor, filters)
        with self.connection() as db:
            audit.record_independent(
                db,
                AuditEvent(
                    action=audit.EXPORT_AUDIT,
                    resource_type="audit",
                    resource_id=None,
                    outcome="allow",
                    actor_id=_existing_actor_id(db, actor),
                    actor_name=_actor_name(actor),
                    detail={
                        "format": format,
                        "count": payload["count"],
                        "filters": dict(filters or {}),
                    },
                ),
            )
        return payload

    def verify_audit(self, actor):
        with self.connection() as db:
            self._validate_actor(db, actor, "audit.verify", "audit", None)
        if not can_verify_audit(actor):
            self._record_deny(actor, "audit.verify", "audit", None, "forbidden")
            raise PermissionDenied()
        return audit.verify_chain(self.path)

    def record_index(
        self,
        actor,
        action,
        success,
        fragment_count=None,
        error=None,
        detail=None,
    ):
        attempted = (
            action
            if isinstance(action, str) and action.startswith("index.")
            else f"index.{action}"
        )
        with self.connection() as db:
            self._validate_actor(db, actor, attempted, "index", None)
        if not can_manage_index(actor):
            self._record_deny(actor, attempted, "index", None, "forbidden")
            raise PermissionDenied()
        actions = {
            "rebuild": audit.INDEX_REBUILD,
            "index.rebuild": audit.INDEX_REBUILD,
            "rollback": audit.INDEX_ROLLBACK,
            "index.rollback": audit.INDEX_ROLLBACK,
        }
        event_action = actions.get(action)
        if event_action is None:
            raise ValueError("无效的索引操作")
        if isinstance(fragment_count, dict) and detail is None:
            detail = fragment_count
            fragment_count = None
        merged = dict(detail or {})
        merged["success"] = bool(success)
        if fragment_count is not None:
            merged["fragment_count"] = fragment_count
        elif "fragment_count" not in merged:
            merged["fragment_count"] = None
        if error is not None:
            merged["error"] = (
                error if isinstance(error, str) else str(error)
            )
        elif "error" not in merged:
            merged["error"] = None
        with self.connection() as db:
            return audit.record_independent(
                db,
                AuditEvent(
                    action=event_action,
                    resource_type="index",
                    resource_id=None,
                    outcome="allow" if success else "deny",
                    actor_id=_existing_actor_id(db, actor),
                    actor_name=_actor_name(actor),
                    detail=merged,
                ),
            )
