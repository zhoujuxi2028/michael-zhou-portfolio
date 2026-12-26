from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Settings:
    """Runtime configuration. All values can be overridden by environment variables."""

    ollama_host: str = field(default_factory=lambda: os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"))
    chat_model: str = field(default_factory=lambda: os.getenv("OLLAMA_CHAT_MODEL", "qwen2.5:3b"))
    embed_model: str = field(default_factory=lambda: os.getenv("OLLAMA_EMBED_MODEL", "bge-m3"))
    vector_dir: Path = field(default_factory=lambda: Path(os.getenv("RAG_DB_DIR", str(ROOT / ".chroma"))))
    collection: str = field(default_factory=lambda: os.getenv("RAG_COLLECTION", "local_docs"))
    chunk_size: int = field(default_factory=lambda: int(os.getenv("RAG_CHUNK_SIZE", "600")))
    chunk_overlap: int = field(default_factory=lambda: int(os.getenv("RAG_CHUNK_OVERLAP", "100")))
    top_k: int = field(default_factory=lambda: int(os.getenv("RAG_TOP_K", "4")))
    max_distance: float = field(default_factory=lambda: float(os.getenv("RAG_MAX_DISTANCE", "0.5")))
