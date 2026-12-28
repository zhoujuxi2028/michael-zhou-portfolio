from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf", ".docx"}


@dataclass
class DocumentPart:
    text: str
    page: int | None = None


def read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore").strip()


def load_document_parts(path: Path) -> list[DocumentPart]:
    """Load one file into text parts; PDF keeps page numbers, others use one part."""
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt"}:
        text = read_text_file(path)
        return [DocumentPart(text=text, page=None)] if text else []
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        parts: list[DocumentPart] = []
        for index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                parts.append(DocumentPart(text=text, page=index))
        return parts
    if suffix == ".docx":
        from docx import Document

        document = Document(str(path))
        text = "\n".join(p.text.strip() for p in document.paragraphs if p.text.strip())
        return [DocumentPart(text=text, page=None)] if text else []
    return []


def chunk_text(text: str, chunk_size: int = 600, overlap: int = 100) -> list[str]:
    """Split text into overlapping chunks, preferring paragraph boundaries."""
    text = text.strip()
    if not text:
        return []
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    overlap = max(0, min(overlap, chunk_size - 1))

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    def split_long(block: str) -> str:
        """Flush chunks from an oversized block and return its tail."""
        while len(block) > chunk_size:
            chunks.append(block[:chunk_size])
            block = block[chunk_size - overlap:]
        return block

    for paragraph in paragraphs:
        if not current:
            current = paragraph if len(paragraph) <= chunk_size else split_long(paragraph)
            continue
        candidate = f"{current}\n\n{paragraph}"
        if len(candidate) <= chunk_size:
            current = candidate
            continue
        chunks.append(current)
        tail = current[-overlap:] if overlap else ""
        joined = f"{tail}\n\n{paragraph}".strip() if tail else paragraph
        current = joined if len(joined) <= chunk_size else split_long(joined)

    if current:
        chunks.append(current)
    return chunks


def build_chunks(docs_dir: Path, chunk_size: int, overlap: int) -> list[dict]:
    """Yield {id, text, metadata} for every supported file in docs_dir."""
    chunks: list[dict] = []
    for path in sorted(docs_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        source = str(path.relative_to(docs_dir))
        for part_index, part in enumerate(load_document_parts(path)):
            for chunk_index, text in enumerate(chunk_text(part.text, chunk_size, overlap)):
                page = part.page if part.page is not None else 0
                chunk_id = f"{source}::p{page}::c{part_index}-{chunk_index}"
                metadata = {
                    "source": source,
                    "page": page,
                    "chunk_index": chunk_index,
                }
                chunks.append({"id": chunk_id, "text": text, "metadata": metadata})
    return chunks
