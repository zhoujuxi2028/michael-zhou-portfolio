import pytest

from rag import index, qa
from rag.config import ROOT, Settings


def test_rebuild(tmp_path, monkeypatch):
    s = Settings(vector_dir=tmp_path / "index")
    docs = tmp_path / "docs"
    docs.mkdir()
    file = docs / "a.md"
    file.write_text("旧版")
    monkeypatch.setattr(
        index, "embed_texts", lambda texts, s: [[1.0, 0.0] for _ in texts]
    )
    index.ingest_documents(docs, s, True)
    file.write_text("新版")
    with monkeypatch.context() as m:
        m.setattr(index, "embed_texts", lambda *_: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            index.ingest_documents(docs, s, True)
    assert index.get_collection(s).get()["documents"] == ["旧版"]
    index.ingest_documents(docs, s, True)
    assert index.get_collection(s).get()["documents"] == ["新版"]
    index.rollback(s)
    assert index.get_collection(s).get()["documents"] == ["旧版"]
    file.unlink()
    with pytest.raises(ValueError):
        index.ingest_documents(docs, s, True)
    assert index.get_collection(s).count() == 1


@pytest.mark.parametrize("city", ["北京", "上海", "深圳", "广州", "南京"])
@pytest.mark.parametrize("role", ["普通员工", "部门负责人"])
def test_rule(monkeypatch, city, role):
    f = ROOT / "sample_docs/差旅报销制度.md"
    hit = {"source": f.name, "text": f.read_text(), "distance": 0.3}
    monkeypatch.setattr(qa, "search", lambda *a, **kw: [hit, dict(hit, distance=0.9)])
    monkeypatch.setattr(qa, "chat", lambda *a, **kw: pytest.fail("规则问题不能猜测"))
    result = qa.answer(f"{role}在{city}住宿标准是多少？", Settings())
    expected = (350, 500) if city == "南京" else (500, 700)
    assert str(expected[role == "部门负责人"]) in result["answer"]
    assert result["sources"] == [hit]
    for question in (
        "健身房年卡报销额度是多少？",
        "B17批次设备离线根因是什么？",
        "普通员工火星住宿限额",
    ):
        assert not qa.answer(question, Settings())["sources"]


def test_generation_keeps_only_grounded_hits(monkeypatch):
    good = {"source": "产品.md", "text": "XM100 支持卫星通信", "distance": 0.3}
    far = dict(good, source="远距离.md", distance=0.8)
    other = dict(good, source="无关.md", text="员工休假")
    monkeypatch.setattr(qa, "search", lambda *a, **kw: [good, far, other])

    def model(messages, *args, **kwargs):
        assert "远距离.md" not in messages[1]["content"]
        assert "无关.md" not in messages[1]["content"]
        return "支持卫星通信 [1]"

    monkeypatch.setattr(qa, "chat", model)
    assert qa.answer("XM100 支持卫星通信吗？", Settings())["sources"] == [good]
    monkeypatch.setattr(qa, "chat", lambda *a, **kw: "无效引用 [2]")
    assert qa.answer("XM100 支持卫星通信吗？", Settings())["sources"] == []
