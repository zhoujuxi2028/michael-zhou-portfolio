"""本机 Ollama 网络守卫：仅允许回环地址，禁用环境代理。"""

from __future__ import annotations

from urllib.parse import urlsplit

import requests

LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def validate_local_ollama_base(host: str) -> str:
    if not isinstance(host, str) or not host.strip():
        raise ValueError("Ollama 地址为空")
    raw = host.strip()
    try:
        parsed = urlsplit(raw)
        hostname = parsed.hostname
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("Ollama 地址非法") from exc
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Ollama 地址仅支持 http/https")
    if (
        parsed.username is not None
        or parsed.password is not None
        or "@" in parsed.netloc
    ):
        raise ValueError("Ollama 地址不允许包含用户信息")
    if hostname is None or hostname.lower() not in LOCAL_HOSTS:
        raise ValueError("仅允许访问本机 Ollama")
    if parsed.path != "" or parsed.query != "" or parsed.fragment != "":
        raise ValueError("Ollama 地址不允许包含路径、查询或片段")
    return f"{parsed.scheme}://{parsed.netloc}"


def local_session() -> requests.Session:
    session = requests.Session()
    session.trust_env = False
    session.proxies = {}
    return session
