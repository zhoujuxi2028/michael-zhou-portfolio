from __future__ import annotations

import json
from contextlib import suppress
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from .config import Settings
from .documents import build_chunks
from .ollama_client import embed_query, embed_texts

BATCH_SIZE = 16


def _chroma_client(settings: Settings):
    import chromadb
    from chromadb.config import Settings as ChromaSettings

    return chromadb.PersistentClient(
        path=str(settings.vector_dir),
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def _pointer(settings):
    key = sha256(settings.collection.encode()).hexdigest()
    return settings.vector_dir / f"{key}.json"


def _names(settings):
    path = _pointer(settings)
    return (
        json.loads(path.read_text()) if path.exists() else [settings.collection, None]
    )


def _switch(settings, active, previous):
    path = _pointer(settings)
    temp = path.with_suffix(f".{uuid4().hex}.tmp")
    temp.write_text(json.dumps([active, previous]))
    temp.replace(path)


def rollback(settings):
    current, old = _names(settings)
    if not old or not _chroma_client(settings).get_collection(old).count():
        raise ValueError("没有可恢复的上一版索引")
    _switch(settings, old, current)


def get_collection(settings: Settings):
    client = _chroma_client(settings)
    name, _ = _names(settings)
    if _pointer(settings).exists():
        return client.get_collection(name)
    return client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})


def ingest_documents(docs_dir: Path, settings: Settings, reset: bool = False) -> int:
    if not docs_dir.is_dir():
        raise FileNotFoundError(f"文档目录不存在：{docs_dir}")
    chunks = build_chunks(
        docs_dir.resolve(), settings.chunk_size, settings.chunk_overlap
    )
    if not chunks:
        raise ValueError("没有有效文档，保留当前索引")
    client = _chroma_client(settings)
    original = get_collection(settings)
    collection = (
        client.create_collection(
            name="build-" + uuid4().hex, metadata={"hnsw:space": "cosine"}
        )
        if reset
        else original
    )
    try:
        dimension = None
        for start in range(0, len(chunks), BATCH_SIZE):
            batch = chunks[start : start + BATCH_SIZE]
            texts = [item["text"] for item in batch]
            vectors = embed_texts(texts, settings)
            if not vectors or len(vectors) != len(batch):
                raise ValueError("向量数量错误")
            dimension = dimension or len(vectors[0])
            if not dimension or any(len(v) != dimension for v in vectors):
                raise ValueError("向量维度不一致")
            collection.upsert(
                ids=[item["id"] for item in batch],
                documents=texts,
                metadatas=[item["metadata"] for item in batch],
                embeddings=vectors,
            )
        if reset:
            probe = collection.query(query_embeddings=[vectors[0]], n_results=1)
            if collection.count() != len(chunks) or not probe["ids"][0]:
                raise ValueError("候选索引校验失败")
            _, obsolete = _names(settings)
            _switch(
                settings, collection.name, original.name if original.count() else None
            )
            if obsolete and obsolete.startswith("build-") and obsolete != original.name:
                with suppress(Exception):
                    client.delete_collection(obsolete)
    except Exception:
        if reset:
            with suppress(Exception):
                client.delete_collection(collection.name)
        raise
    return len(chunks)


def search(query: str, settings: Settings, top_k: int | None = None) -> list[dict]:
    collection = get_collection(settings)
    count = collection.count()
    if count == 0:
        return []
    k = min(top_k or settings.top_k, count)
    vector = embed_query(query, settings)
    result = collection.query(
        query_embeddings=[vector],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )
    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]
    ids = (result.get("ids") or [[]])[0]
    hits: list[dict] = []
    for index, text in enumerate(documents):
        metadata = metadatas[index] if index < len(metadatas) else {}
        hits.append(
            {
                "id": ids[index] if index < len(ids) else "",
                "text": text,
                "source": (metadata or {}).get("source", ""),
                "page": (metadata or {}).get("page", 0),
                "chunk_index": (metadata or {}).get("chunk_index", 0),
                "distance": float(distances[index]) if index < len(distances) else 1.0,
            }
        )
    return hits


def collection_stats(settings: Settings) -> dict:
    collection = get_collection(settings)
    return {
        "count": collection.count(),
        "collection": collection.name,
        "path": str(settings.vector_dir),
    }
