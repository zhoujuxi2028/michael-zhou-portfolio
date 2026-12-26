from __future__ import annotations

from pathlib import Path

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


def get_collection(settings: Settings):
    client = _chroma_client(settings)
    return client.get_or_create_collection(
        name=settings.collection,
        metadata={"hnsw:space": "cosine"},
    )


def ingest_documents(docs_dir: Path, settings: Settings, reset: bool = False) -> int:
    """Build (or rebuild) the local vector index from docs_dir and return chunk count."""
    docs_dir = docs_dir.resolve()
    if not docs_dir.exists():
        raise FileNotFoundError(f"文档目录不存在：{docs_dir}")
    if reset:
        client = _chroma_client(settings)
        try:
            client.delete_collection(settings.collection)
        except Exception:
            pass

    collection = get_collection(settings)
    chunks = build_chunks(docs_dir, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        return 0
    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]
        texts = [item["text"] for item in batch]
        vectors = embed_texts(texts, settings)
        collection.upsert(
            ids=[item["id"] for item in batch],
            documents=texts,
            metadatas=[item["metadata"] for item in batch],
            embeddings=vectors,
        )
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
        hits.append({
            "id": ids[index] if index < len(ids) else "",
            "text": text,
            "source": (metadata or {}).get("source", ""),
            "page": (metadata or {}).get("page", 0),
            "chunk_index": (metadata or {}).get("chunk_index", 0),
            "distance": float(distances[index]) if index < len(distances) else 1.0,
        })
    return hits


def collection_stats(settings: Settings) -> dict:
    collection = get_collection(settings)
    return {"count": collection.count(), "collection": settings.collection, "path": str(settings.vector_dir)}
