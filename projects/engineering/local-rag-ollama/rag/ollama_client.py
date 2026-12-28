from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import requests

from .config import Settings


class OllamaError(RuntimeError):
    """Raised when the local Ollama service is unavailable or returns an error."""


def _url(settings: Settings, path: str) -> str:
    host = settings.ollama_host.strip()
    if not host.startswith(("http://", "https://")):
        host = f"http://{host}"
    return host.rstrip("/") + path


def _post(settings: Settings, path: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    url = _url(settings, path)
    try:
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise OllamaError(
            f"无法连接本机 Ollama（{url}）。请先运行 `ollama serve`，并确认已执行模型拉取。"
        ) from exc
    return response.json()


def embed_texts(texts: list[str], settings: Settings) -> list[list[float]]:
    """Call Ollama /api/embed; fall back to /api/embeddings for older servers."""
    if not texts:
        return []
    try:
        data = _post(settings, "/api/embed", {"model": settings.embed_model, "input": texts}, 120)
        embeddings = data.get("embeddings")
        if embeddings and len(embeddings) == len(texts):
            return embeddings
    except OllamaError:
        # 兼容旧版 Ollama 的单个输入接口
        pass
    vectors: list[list[float]] = []
    for text in texts:
        data = _post(settings, "/api/embeddings", {"model": settings.embed_model, "prompt": text}, 120)
        vector = data.get("embedding")
        if not vector:
            raise OllamaError(f"Embedding 模型 {settings.embed_model} 没有返回向量，请检查模型是否已拉取。")
        vectors.append(vector)
    return vectors


def embed_query(text: str, settings: Settings) -> list[float]:
    return embed_texts([text], settings)[0]


def chat(messages: list[dict[str, str]], settings: Settings, model: str | None = None) -> str:
    payload = {
        "model": model or settings.chat_model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0.2},
    }
    data = _post(settings, "/api/chat", payload, 300)
    content = (data.get("message") or {}).get("content", "")
    return content.strip()


def chat_stream(
    messages: list[dict[str, str]],
    settings: Settings,
    model: str | None = None,
) -> Iterator[str]:
    """Yield answer tokens as they arrive so slow CPU inference shows progress."""
    url = _url(settings, "/api/chat")
    payload = {
        "model": model or settings.chat_model,
        "messages": messages,
        "stream": True,
        "options": {"temperature": 0.2},
    }
    try:
        with requests.post(url, json=payload, timeout=(10, 300), stream=True) as response:
            response.raise_for_status()
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                content = (data.get("message") or {}).get("content", "")
                if content:
                    yield content
                if data.get("done"):
                    break
    except requests.RequestException as exc:
        raise OllamaError(
            f"无法连接本机 Ollama（{url}）。请先运行 `ollama serve`，并确认已执行模型拉取。"
        ) from exc


def check_ollama(settings: Settings) -> bool:
    try:
        response = requests.get(_url(settings, "/api/tags"), timeout=5)
        response.raise_for_status()
        return True
    except requests.RequestException:
        return False
