import pytest

from lab.catalog import SAMPLES
from lab.scenarios import execute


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
    "key,patch",
    [
        ("knowledge", {"问题": "健身房年卡报销额度是多少？"}),
        ("qa", {"JUnit": "<testsuite/>"}),
        ("sales", {"需求": "防水等级"}),
        ("support", {"现象": "未知现象"}),
        ("meeting", {"纪要": "没有任务"}),
        ("analytics", {"事件": "batch,device,event\nB17,,offline"}),
        ("expense", {"城市": ""}),
        ("quality", {"日志": ""}),
        ("personal", {"行动项": "不完整"}),
    ],
)
def test_boundary(key, patch):
    try:
        output = execute(key, SAMPLES[key] | patch)
    except ValueError as exc:
        assert str(exc)
    else:
        assert output["warnings"]
        if key == "quality":
            assert "根因待确认" in output["draft"]


def test_cross_batch():
    with pytest.raises(ValueError):
        execute("quality", SAMPLES["quality"] | {"批次": "B16"})


def test_store(tmp_path):
    from lab.store import Store

    path = tmp_path / "runs.db"
    db = Store(path)
    a = db.run("personal", SAMPLES["personal"], "first")
    assert a == db.run("personal", SAMPLES["personal"], "first")
    db.revise(a, "return", "需要修改", "补充期限")
    b = db.run("personal", SAMPLES["personal"], "second", parent=a)
    db = Store(path)
    assert len(db.history()) == 2
    assert db.get(a)["revisions"][0]["note"] == "补充期限"
    assert db.get(b)["parent_id"] == a
    assert len(db.tasks()) == 2
    assert db.get(b)["steps"][0]["tool"] == "personal"
    bad = db.run("qa", SAMPLES["qa"] | {"JUnit": "<testsuite/>"}, "bad")
    assert db.get(bad)["status"] == "needs_input"


def test_model_failure(tmp_path, monkeypatch):
    from lab.store import Store

    db = Store(tmp_path / "runs.db")
    monkeypatch.setattr("lab.store.answer", lambda *a, **k: 1 / 0)
    key = db.run("knowledge", SAMPLES["knowledge"], "failure", model="fixture")
    assert db.get(key)["status"] == "failed"


def test_join(tmp_path):
    from lab.links import import_rows
    from lab.store import Store

    db = Store(tmp_path / "runs.db")
    rows = [
        db.get(db.run(k, SAMPLES[k], k))
        for k in ("qa", "analytics", "support", "knowledge")
    ]
    fields = import_rows("quality", rows)
    assert "test_reconnect" in execute("quality", fields)["draft"]
    rows[0]["input"]["批次"] = "B18"
    with pytest.raises(ValueError):
        import_rows("quality", rows)


def test_changed_input_and_conflicting_tasks(tmp_path):
    from lab.store import Store

    db = Store(tmp_path / "test.db")
    a = db.run("expense", SAMPLES["expense"] | {"逐夜金额": "150.25,501.51"}, "expense")
    assert db.get(a)["output"]["facts"]["excess"] == "1.51"
    db.run("personal", SAMPLES["personal"], "original")
    b = db.run("personal", {"行动项": "会议|M17|2|新增|\n会议|M17|1|变更|"}, "conflict")
    assert db.get(b)["status"] == "needs_input"
    assert len(db.tasks()) == 2
