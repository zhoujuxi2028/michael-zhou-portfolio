from __future__ import annotations

from pathlib import Path

from rag.documents import build_chunks, chunk_text, load_document_parts
from rag.qa import build_messages, format_contexts


def test_chunk_text_respects_size_and_overlap():
    text = "\n\n".join(["段落一" * 80, "段落二" * 80, "段落三" * 80])
    chunks = chunk_text(text, chunk_size=200, overlap=30)
    assert len(chunks) >= 2
    assert all(len(chunk) <= 220 for chunk in chunks)
    assert "段落一" in chunks[0]
    assert "段落三" in chunks[-1]


def test_chunk_text_empty():
    assert chunk_text("   ") == []


def test_load_markdown_and_build_chunks(tmp_path: Path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "policy.md").write_text("# 制度\n\n年假需要提前三天申请。", encoding="utf-8")
    parts = load_document_parts(docs / "policy.md")
    assert len(parts) == 1
    assert "年假" in parts[0].text
    chunks = build_chunks(docs, chunk_size=100, overlap=10)
    assert len(chunks) == 1
    assert chunks[0]["metadata"]["source"] == "policy.md"


def test_build_messages_contains_context_and_citation():
    hits = [
        {"source": "差旅制度.md", "page": 0, "text": "住宿标准为每晚 500 元。"},
        {"source": "员工手册.pdf", "page": 3, "text": "年假需提前三天申请。"},
    ]
    context = format_contexts(hits)
    assert "[1]" in context and "差旅制度.md" in context
    assert "[2]" in context and "第 3 页" in context
    messages = build_messages("住宿标准是多少？", hits)
    assert messages[0]["role"] == "system"
    assert "未找到依据" in messages[0]["content"]
    assert "住宿标准是多少" in messages[1]["content"]


def test_chroma_ingest_and_search_roundtrip(tmp_path: Path, monkeypatch):
    from rag.config import Settings
    from rag.index import ingest_documents, search

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "policy.md").write_text("# 休假\n\n年假需要提前三天申请。", encoding="utf-8")
    (docs / "product.md").write_text("# 产品\n\nXM100 支持 Ka 频段。", encoding="utf-8")

    def fake_embed_texts(texts, settings):
        return [[1.0, 0.0] if "年假" in text else [0.0, 1.0] for text in texts]

    def fake_embed_query(text, settings):
        return [1.0, 0.0] if "年假" in text else [0.0, 1.0]

    monkeypatch.setattr("rag.index.embed_texts", fake_embed_texts)
    monkeypatch.setattr("rag.index.embed_query", fake_embed_query)
    settings = Settings(vector_dir=tmp_path / "chroma", collection="test_collection")
    count = ingest_documents(docs, settings, reset=True)
    assert count == 2
    hits = search("年假怎么申请？", settings, top_k=1)
    assert hits and hits[0]["source"] == "policy.md"


def test_answer_refuses_when_no_evidence(monkeypatch):
    from rag.config import Settings
    from rag.qa import answer

    monkeypatch.setattr("rag.qa.search", lambda *args, **kwargs: [])
    result = answer("火星的出差标准是多少？", Settings())
    assert "未找到依据" in result["answer"]
    assert result["sources"] == []
