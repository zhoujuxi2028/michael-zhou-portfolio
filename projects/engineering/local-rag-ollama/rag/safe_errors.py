"""错误消息脱敏：不向 UI/CLI 回显绝对路径、堆栈或内部异常细节。"""

from __future__ import annotations

DEFAULT_FALLBACK = "操作未完成，请核对输入或本机状态。"
_PATH_MARKERS = (
    "/Users/",
    "/private/",
    "/home/",
    "/tmp/",
    "/var/",
    "C:\\",
    "Traceback",
    "File \"",
)


def public_error(
    exc_or_message,
    fallback: str = DEFAULT_FALLBACK,
    max_chars: int = 200,
) -> str:
    if isinstance(exc_or_message, BaseException):
        if not isinstance(exc_or_message, (ValueError, FileNotFoundError)):
            return fallback
        text = str(exc_or_message).strip()
    else:
        text = str(exc_or_message).strip()
    if not text or len(text) > max_chars:
        return fallback
    if any(marker in text for marker in _PATH_MARKERS):
        return fallback
    return text
