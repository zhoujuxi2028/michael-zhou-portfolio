from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import requests

from .config import Settings
from .net_guard import local_session, validate_local_ollama_base


class OllamaError(RuntimeError):
    """Raised when the local Ollama service is unavailable or returns an error."""


def _url(settings: Settings, path: str) -> str:
    host = settings.ollama_host.strip()
    if not host.startswith(("http://", "https://")):
        host = f"http://{host}"
    try:
        base = validate_local_ollama_base(host)
    except ValueError as exc:
        raise OllamaError("仅允许访问本机 Ollama") from exc
    return base + path


def _post(settings: Settings, path: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    url = _url(settings, path)
    session = local_session()
    response = None
    try:
        try:
            response = session.post(
                url, json=payload, timeout=timeout, allow_redirects=False
            )
        except requests.RequestException as exc:
            raise OllamaError("无法连接本机 Ollama，请确认服务已启动并已拉取模型。") from exc
        status_code = getattr(response, "status_code", 200)
        if 300 <= status_code < 400:
            raise OllamaError("本机 Ollama 不允许重定向")
        if not (200 <= status_code < 300):
            raise OllamaError(f"本机 Ollama 返回 HTTP {status_code}")
        try:
            data = response.json()
        except (TypeError, ValueError) as exc:
            raise OllamaError("本机 Ollama 响应不是合法 JSON") from exc
        if not isinstance(data, dict):
            raise OllamaError("本机 Ollama 响应格式非法")
        return data
    finally:
        if response is not None and hasattr(response, "close"):
            try:
                response.close()
            except Exception:  # noqa: BLE001 — 关闭响应失败不影响主流程
                pass
        session.close()


def embed_texts(texts: list[str], settings: Settings) -> list[list[float]]:
    """Call Ollama /api/embed; fall back to /api/embeddings for older servers."""
    if not texts:
        return []
    try:
        data = _post(settings, "/api/embed", {"model": settings.embed_model, "input": texts}, 120)
        embeddings = data.get("embeddings")
        if embeddings and len(embeddings) == len(texts):
            return embeddings
    except OllamaError as exc:
        if str(exc) == "仅允许访问本机 Ollama":
            raise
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
    session = local_session()
    try:
        try:
            with session.post(
                url,
                json=payload,
                timeout=(10, 300),
                stream=True,
                allow_redirects=False,
            ) as response:
                status_code = getattr(response, "status_code", 200)
                if 300 <= status_code < 400:
                    raise OllamaError("本机 Ollama 不允许重定向")
                if not (200 <= status_code < 300):
                    raise OllamaError(f"本机 Ollama 返回 HTTP {status_code}")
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
            raise OllamaError("无法连接本机 Ollama，请确认服务已启动并已拉取模型。") from exc
    finally:
        session.close()


def check_ollama(settings: Settings) -> bool:
    try:
        url = _url(settings, "/api/tags")
        session = local_session()
        try:
            response = session.get(url, timeout=5, allow_redirects=False)
            status_code = getattr(response, "status_code", 200)
            if 300 <= status_code < 400:
                return False
            return 200 <= status_code < 300
        finally:
            session.close()
    except (requests.RequestException, OllamaError, ValueError):
        return False
