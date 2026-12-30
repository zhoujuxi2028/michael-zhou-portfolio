from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf", ".docx"}
MAX_DOC_FILE_BYTES = 5 * 1024 * 1024
MAX_DOC_FILES = 200
MAX_DOC_TOTAL_BYTES = 50 * 1024 * 1024
MAX_DOC_TEXT_CHARS = 1_000_000


@dataclass
class DocumentPart:
    text: str
    page: int | None = None


def _check_file_size(path: Path, max_bytes: int) -> None:
    if path.is_symlink():
        raise ValueError("文档路径不允许符号链接")
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ValueError("文档无法读取") from exc
    if size > max_bytes:
        raise ValueError("文档大小超过上限")


def read_text_file(path: Path, max_chars: int = MAX_DOC_TEXT_CHARS) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore").strip()
    if len(text) > max_chars:
        raise ValueError("文档内容超过上限")
    return text


def load_document_parts(
    path: Path,
    *,
    max_bytes: int = MAX_DOC_FILE_BYTES,
    max_chars: int = MAX_DOC_TEXT_CHARS,
) -> list[DocumentPart]:
    """Load one file into text parts; PDF keeps page numbers, others use one part."""
    _check_file_size(path, max_bytes)
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt"}:
        text = read_text_file(path, max_chars=max_chars)
        return [DocumentPart(text=text, page=None)] if text else []
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        parts: list[DocumentPart] = []
        total_chars = 0
        for index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                total_chars += len(text)
                if total_chars > max_chars:
                    raise ValueError("文档内容超过上限")
                parts.append(DocumentPart(text=text, page=index))
        return parts
    if suffix == ".docx":
        from docx import Document

        document = Document(str(path))
        text = "\n".join(p.text.strip() for p in document.paragraphs if p.text.strip())
        if len(text) > max_chars:
            raise ValueError("文档内容超过上限")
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


def build_chunks(
    docs_dir: Path,
    chunk_size: int,
    overlap: int,
    *,
    max_file_bytes: int = MAX_DOC_FILE_BYTES,
    max_files: int = MAX_DOC_FILES,
    max_total_bytes: int = MAX_DOC_TOTAL_BYTES,
    max_text_chars: int = MAX_DOC_TEXT_CHARS,
) -> list[dict]:
    """Yield {id, text, metadata} for every supported file in docs_dir."""
    if docs_dir.is_symlink() or not docs_dir.is_dir():
        raise ValueError("文档目录不存在或非法")
    root = docs_dir.resolve()
    files: list[Path] = []
    total_bytes = 0
    for path in sorted(docs_dir.rglob("*")):
        if path.is_symlink():
            raise ValueError("文档路径不允许符号链接")
        if path.is_dir():
            continue
        if not path.is_file():
            continue
        try:
            resolved = path.resolve()
        except OSError as exc:
            raise ValueError("文档路径不合法") from exc
        if not resolved.is_relative_to(root):
            raise ValueError("文档路径不合法")
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        files.append(path)
        if len(files) > max_files:
            raise ValueError("文档数量超过上限")
        try:
            size = path.stat().st_size
        except OSError as exc:
            raise ValueError("文档无法读取") from exc
        if size > max_file_bytes:
            raise ValueError("文档大小超过上限")
        total_bytes += size
        if total_bytes > max_total_bytes:
            raise ValueError("文档总大小超过上限")

    chunks: list[dict] = []
    for path in files:
        source = str(path.relative_to(docs_dir))
        for part_index, part in enumerate(
            load_document_parts(
                path,
                max_bytes=max_file_bytes,
                max_chars=max_text_chars,
            )
        ):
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
