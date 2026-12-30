from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import ROOT, Settings
from .index import ingest_documents
from .ollama_client import OllamaError
from .safe_errors import public_error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="把文档写入本地 Chroma 向量库（Ollama 本地 Embedding）")
    parser.add_argument("--docs", type=Path, default=ROOT / "sample_docs", help="文档目录")
    parser.add_argument("--reset", action="store_true", help="构建并验证新索引后切换")
    args = parser.parse_args(argv)
    settings = Settings()
    try:
        count = ingest_documents(args.docs, settings, reset=args.reset)
    except OllamaError as exc:
        print(
            f"Embedding 失败：{public_error(exc, '本机 Ollama 调用失败，请核对服务与模型状态')}",
            file=sys.stderr,
        )
        return 1
    except Exception as exc:
        print(
            f"入库失败：{public_error(exc, '入库失败，请核对文档目录、格式或本机状态')}",
            file=sys.stderr,
        )
        return 1
    print(f"索引完成：{count} 个片段 -> {settings.vector_dir}（collection={settings.collection}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
