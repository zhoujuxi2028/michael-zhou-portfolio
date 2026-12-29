import pytest

from lab.catalog import SAMPLES
from lab.scenarios import execute


def _store_admin(path):
    from lab.auth import bootstrap_admin
    from lab.permissions import Actor
    from lab.store import Store

    store = Store(path)
    user = bootstrap_admin(path, "test_admin", "Passw0rd!2026")
    return store, Actor(user["id"], user["username"], user["role"])


@pytest.mark.parametrize(
    "key,expected",
    [
        ("knowledge", "500"),
        ("qa", "test_reconnect"),
        ("sales", "待确认"),
        ("support", "SOP-17"),
        ("meeting", "待确认"),
        ("analytics", "2 台"),
        ("expense", "900.00"),
        ("quality", "D8"),
        ("personal", "复验"),
    ],
)
def test_samples(key, expected):
    result = execute(key, SAMPLES[key])
    assert expected in result["draft"]
    assert result["citations"]


@pytest.mark.parametrize(
    "key,patch,expected",
    [
        ("knowledge", {"问题": "健身房年卡报销额度是多少？"}, "未找到依据"),
        ("qa", {"JUnit": "<testsuite/>"}, "未执行任何用例"),
        ("sales", {"需求": "防水等级"}, "需核对规格"),
        ("support", {"现象": "未知现象"}, "无匹配 SOP"),
        ("meeting", {"纪要": "没有任务"}, "未找到待办"),
        ("analytics", {"事件": "batch,device,event\nB17,,offline"}, "缺设备编号"),
        ("expense", {"城市": ""}, "请补充必填项"),
        ("quality", {"日志": ""}, "缺少日志"),
        ("personal", {"行动项": "不完整"}, "五个行动项字段"),
    ],
)
def test_boundary(key, patch, expected):
    payload = SAMPLES[key] | patch
    if key in ("knowledge", "sales", "support", "quality"):
        output = execute(key, payload)
        assert any(expected in warning for warning in output["warnings"])
        if key == "quality":
            assert "根因待确认" in output["draft"]
            assert not output["facts"].get("root_cause")
    else:
        with pytest.raises(ValueError, match=expected):
            execute(key, payload)


def test_sales_states():
    output = execute(
        "sales", {"需求": "Ka 频段\n手机直连卫星\n防水等级\n峰值速率\n速率"}
    )
    assert "Ka 频段 · 满足" in output["draft"]
    assert "手机直连卫星 · 不满足" in output["draft"]
    assert "防水等级 · 待确认" in output["draft"]
    assert "峰值速率 · 待确认" in output["draft"]


@pytest.mark.parametrize("city", ["北京", "上海", "广州", "深圳", "南京"])
@pytest.mark.parametrize(
    "role,base", [("普通员工", 350), ("部门负责人", 500)]
)
def test_expense_matrix(city, role, base):
    cap = (500, 700) if city in ("北京", "上海", "广州", "深圳") else (350, 500)
    cap = cap[role == "部门负责人"]
    output = execute(
        "expense",
        {"城市": city, "职级": role, "逐夜金额": "600,400"},
    )
    assert output["facts"]["cap"] == cap
    assert output["facts"]["approved"] == str(
        min(600, cap) + min(400, cap)
    )
    assert output["facts"]["excess"] == str(1000 - int(output["facts"]["approved"]))


@pytest.mark.parametrize(
    "patch", [{"城市": "火星"}, {"职级": "实习生"}, {"逐夜金额": "-1"}]
)
def test_expense_requires_known_conditions(patch):
    with pytest.raises(ValueError):
        execute("expense", SAMPLES["expense"] | patch)


def test_cross_batch():
    with pytest.raises(ValueError):
        execute("quality", SAMPLES["quality"] | {"批次": "B16"})


def test_store(tmp_path):
    from lab.store import Store

    path = tmp_path / "runs.db"
    db, actor = _store_admin(path)
    a = db.run(actor, "personal", SAMPLES["personal"], "first")
    assert a == db.run(actor, "personal", SAMPLES["personal"], "first")
    db.revise(actor, a, "return", "需要修改", "补充期限")
    b = db.run(actor, "personal", SAMPLES["personal"], "second", parent=a)
    db = Store(path)
    assert len(db.history(actor)) == 2
    assert db.get(actor, a)["revisions"][0]["note"] == "补充期限"
    assert db.get(actor, b)["parent_id"] == a
    assert len(db.tasks(actor)) == 2
    assert db.get(actor, b)["steps"][0]["tool"] == "personal"
    bad = db.run(actor, "qa", SAMPLES["qa"] | {"JUnit": "<testsuite/>"}, "bad")
    assert db.get(actor, bad)["status"] == "needs_input"


def test_model_failure(tmp_path, monkeypatch):
    path = tmp_path / "runs.db"
    db, actor = _store_admin(path)
    monkeypatch.setattr("lab.store.answer", lambda *a, **k: 1 / 0)
    key = db.run(actor, "knowledge", SAMPLES["knowledge"], "failure", model="fixture")
    assert db.get(actor, key)["status"] == "failed"


def test_join(tmp_path):
    from lab.links import import_rows
    from lab.store import Store

    path = tmp_path / "runs.db"
    db, actor = _store_admin(path)
    rows = [
        db.get(actor, db.run(actor, k, SAMPLES[k], k))
        for k in ("qa", "analytics", "support", "knowledge")
    ]
    fields = import_rows("quality", rows)
    assert "test_reconnect" in execute("quality", fields)["draft"]
    rows[0]["input"]["批次"] = "B18"
    with pytest.raises(ValueError):
        import_rows("quality", rows)


def test_changed_input_and_conflicting_tasks(tmp_path):
    from lab.store import Store

    path = tmp_path / "test.db"
    db, actor = _store_admin(path)
    a = db.run(
        actor, "expense", SAMPLES["expense"] | {"逐夜金额": "150.25,501.51"}, "expense"
    )
    assert db.get(actor, a)["output"]["facts"]["excess"] == "1.51"
    db.run(actor, "personal", SAMPLES["personal"], "original")
    b = db.run(
        actor,
        "personal",
        {"行动项": "会议|M17|2|新增|\n会议|M17|1|变更|"},
        "conflict",
    )
    assert db.get(actor, b)["status"] == "needs_input"
    assert len(db.tasks(actor)) == 2


def test_b17_chain_and_retry(tmp_path):
    from lab.links import import_rows
    from lab.store import Store

    path = tmp_path / "runs.db"
    db, actor = _store_admin(path)
    payloads = {
        **SAMPLES,
        "knowledge": {"问题": "设备离线后需要记录什么？"},
    }
    upstream = {
        key: db.run(actor, key, payloads[key], key)
        for key in ("support", "knowledge", "qa", "analytics")
    }
    order = ("support", "knowledge", "qa", "analytics")
    fields = import_rows("quality", [db.get(actor, upstream[key]) for key in order])
    assert fields["批次"] == "B17"
    assert "test_reconnect" in fields["日志"]
    first = db.run(
        actor,
        "quality",
        fields,
        "quality",
        links=[upstream[key] for key in order],
    )
    record = db.get(actor, first)
    assert record["status"] == "review"
    assert record["config"]["sources"] == list(upstream.values())
    assert "test_reconnect" in record["output"]["draft"]
    assert record["output"]["citations"][-1]["source"] == "日志"
    retry = db.run(
        actor, "quality", fields | {"日志": ""}, "quality-no-log", parent=first
    )
    retried = db.get(actor, retry)
    assert retried["status"] == "review"
    assert retried["parent_id"] == first
    assert "缺少日志" in retried["output"]["warnings"]
    assert "根因待确认" in retried["output"]["draft"]
    assert "test_reconnect" not in retried["output"]["draft"]
    assert "test_reconnect" in db.get(actor, first)["output"]["draft"]


def test_restart_recovery_and_revisions(tmp_path):
    from lab.permissions import NotFound
    from lab.store import Store

    path = tmp_path / "runs.db"
    db, actor = _store_admin(path)
    run = db.run(actor, "personal", SAMPLES["personal"], "personal")
    assert db.revise(actor, run, "edit", "修订稿", "") is None
    with pytest.raises(ValueError, match="理由"):
        db.revise(actor, run, "return", "修订稿", " ")
    with pytest.raises(ValueError, match="已更新"):
        db.revise(actor, run, "accept", "版本冲突", "", expected=0)
    with db.connection() as conn:
        conn.execute(
            """INSERT INTO runs
               (id,request_key,scenario,mode,input_json,config_json,owner_id)
               VALUES('running-1','request-running','qa','rules','{}','{}',?)""",
            (actor.id,),
        )
    db = Store(path)
    interrupted = db.get(actor, "running-1")
    assert interrupted["status"] == "interrupted"
    assert interrupted["error"] == "上次执行中断"
    assert db.get(actor, run)["status"] == "review"
    assert len(db.get(actor, run)["revisions"]) == 1
    assert db.get(actor, run)["revisions"][0]["draft"] == "修订稿"
    failed = db.run(actor, "qa", SAMPLES["qa"] | {"JUnit": "<testsuite/>"}, "bad")
    with pytest.raises(ValueError, match="复核"):
        db.revise(actor, failed, "edit", "不能复核", "")
    with pytest.raises(NotFound):
        db.revise(actor, "missing", "edit", "不存在", "")


def test_export_payload_contains_revisions_and_steps(tmp_path):
    import json

    from lab.store import Store

    path = tmp_path / "runs.db"
    db, actor = _store_admin(path)
    run = db.run(actor, "expense", SAMPLES["expense"], "expense")
    db.revise(actor, run, "accept", db.get(actor, run)["output"]["draft"], "金额核对")
    exported = json.loads(json.dumps(db.get(actor, run), ensure_ascii=False))
    assert exported["input"] == SAMPLES["expense"]
    assert exported["config"]["version"] == "1.0"
    assert exported["output"]["facts"]["approved"] == "900"
    assert exported["steps"][0]["tool"] == "expense"
    assert exported["revisions"][0]["decision"] == "accept"
    assert exported["revisions"][0]["note"] == "金额核对"
