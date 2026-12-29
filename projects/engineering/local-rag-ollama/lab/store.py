"""单进程工作台。每次写入单独提交，推理期间不持有数据库锁。"""

import json
import sqlite3
import time
from contextlib import closing, contextmanager
from uuid import uuid4

from rag.config import ROOT, Settings
from rag.qa import answer

from .scenarios import execute


def encode(data):
    return json.dumps(data, ensure_ascii=False)


class Store:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if (
                not version
                and not db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
            ):
                db.executescript(
                    (ROOT / "docs/v1-storage.sql").read_text(encoding="utf8")
                )
            elif version != 1:
                raise ValueError("无法识别任务数据库版本，停止写入")
            db.execute("""UPDATE runs SET status='interrupted',error='上次执行中断',
                       finished_at=CURRENT_TIMESTAMP WHERE status='running'""")

    @contextmanager
    def connection(self):
        with closing(sqlite3.connect(self.path, timeout=3)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            yield db

    def history(self):
        with self.connection() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT id,scenario,status,started_at FROM runs ORDER BY rowid DESC"
                )
            ]

    def tasks(self):
        with self.connection() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM tasks ORDER BY due_on IS NULL,due_on"
                )
            ]

    def get(self, key):
        with self.connection() as db:
            item = dict(db.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone())
            item["revisions"] = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM revisions WHERE run_id=? ORDER BY version", (key,)
                )
            ]
            item["steps"] = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM steps WHERE run_id=? ORDER BY seq", (key,)
                )
            ]
        for row in [item, *item["steps"]]:
            for k in list(row):
                if k.endswith("_json"):
                    row[k[:-5]] = json.loads(row.pop(k) or "null")
        return item

    def revise(self, key, decision, draft, note, expected=None):
        if not draft.strip() or (decision == "return" and not note.strip()):
            raise ValueError("草稿不能为空，退回时请填写理由")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            run = db.execute("SELECT status FROM runs WHERE id=?", (key,)).fetchone()
            if not run or run["status"] != "review":
                raise ValueError("仅可复核有结果的任务")
            version = db.execute(
                "SELECT count(*) FROM revisions WHERE run_id=?", (key,)
            ).fetchone()[0]
            if expected is not None and expected != version:
                raise ValueError("记录已更新，请重新加载")
            db.execute(
                "INSERT INTO revisions(run_id,version,decision,draft,note) VALUES(?,?,?,?,?)",
                (key, version + 1, decision, draft, note),
            )

    def run(
        self, scenario, payload, request, parent=None, model=None, top_k=4, links=()
    ):
        key = uuid4().hex
        settings = Settings()
        config = {
            "model": model,
            "top_k": top_k,
            "threshold": settings.max_distance,
            "embedding": settings.embed_model,
            "version": "1.0",
            "dataset": "sample-v1",
            "sources": list(links),
        }
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute(
                "SELECT id FROM runs WHERE request_key=?", (request,)
            ).fetchone()
            if prior:
                return prior[0]
            db.execute(
                """INSERT INTO runs(id,request_key,parent_id,scenario,mode,input_json,config_json)
                       VALUES(?,?,?,?,?,?,?)""",
                (
                    key,
                    request,
                    parent,
                    scenario,
                    "local_model" if model else "rules",
                    encode(payload),
                    encode(config),
                ),
            )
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
            if scenario == "personal" and out:
                for task in out["facts"]["tasks"]:
                    prior = db.execute(
                        "SELECT title,due_on FROM tasks WHERE source_type=? AND source_id=? AND action_id=?",
                        task[:3],
                    ).fetchone()
                    if prior and list(prior) != task[3:]:
                        error = "相同来源编号的任务内容冲突，请核对原记录"
                        status = "needs_input"
                        break
                else:
                    db.executemany(
                        "INSERT OR IGNORE INTO tasks VALUES(?,?,?,?,?,?)",
                        [(*task, key) for task in out["facts"]["tasks"]],
                    )
            db.execute(
                "INSERT INTO steps VALUES(?,?,?,?,?,?)",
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
                "UPDATE runs SET finished_at=CURRENT_TIMESTAMP,status=?,output_json=?,error=? WHERE id=?",
                (status, encode(out) if out else None, error, key),
            )
        return key
