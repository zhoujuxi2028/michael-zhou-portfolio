from __future__ import annotations

import argparse
import sys

from .config import Settings
from .index import search
from .ollama_client import OllamaError, chat_stream
from .qa import build_messages, resolve
from .safe_errors import public_error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="向本地知识库提问（Ollama + Chroma）")
    parser.add_argument("question", help="要问的问题")
    parser.add_argument(
        "--model", help="Ollama 对话模型，例如 qwen2.5:3b 或 qwen2.5:7b"
    )
    parser.add_argument("--top-k", type=int, default=None, help="检索片段数")
    parser.add_argument(
        "--show-context", action="store_true", help="打印检索到的原始片段"
    )
    args = parser.parse_args(argv)
    settings = Settings()

    print("正在检索本地文档...", file=sys.stderr, flush=True)
    hits = search(args.question, settings, top_k=args.top_k)
    direct, hits = resolve(args.question, hits, settings.max_distance)
    if direct:
        print(direct)
        if hits:
            print(hits[0]["source"])
        if args.show_context:
            _show_context(hits)
        return 0

    print(
        "正在调用本机 Ollama 生成回答（CPU 推理，首次加载可能需要 20–60 秒）...",
        file=sys.stderr,
        flush=True,
    )
    print("\n回答：")
    try:
        for chunk in chat_stream(
            build_messages(args.question, hits), settings, model=args.model
        ):
            print(chunk, end="", flush=True)
    except OllamaError as exc:
        print(
            f"\n{public_error(exc, '本机 Ollama 调用失败，请核对服务与模型状态')}",
            file=sys.stderr,
        )
        return 1
    print("\n\n参考来源：")
    for index, hit in enumerate(hits, start=1):
        page = f" · 第 {hit['page']} 页" if hit.get("page") else ""
        print(f"[{index}] {hit['source']}{page}（distance={hit['distance']:.4f}）")
    if args.show_context:
        _show_context(hits)
    return 0


def _show_context(hits: list[dict]) -> None:
    print("\n检索片段：")
    for index, hit in enumerate(hits, start=1):
        print(
            f"\n--- [{index}] {hit['source']} (distance={hit['distance']:.4f}) ---\n{hit['text']}"
        )


if __name__ == "__main__":
    sys.exit(main())
