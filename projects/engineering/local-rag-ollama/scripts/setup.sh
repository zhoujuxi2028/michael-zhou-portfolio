#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

PYTHON_BIN="${PYTHON_BIN:-python3.13}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  PYTHON_BIN="python3"
fi

if [ ! -d .venv ]; then
  "$PYTHON_BIN" -m venv .venv
fi
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

if ! command -v ollama >/dev/null 2>&1; then
  echo "未找到 ollama 命令，请先安装 Ollama CLI。" >&2
  exit 1
fi

if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "Ollama 服务未启动，请先在另一个终端运行：ollama serve" >&2
  exit 1
fi

CHAT_MODEL="${OLLAMA_CHAT_MODEL:-qwen2.5:3b}"
EMBED_MODEL="${OLLAMA_EMBED_MODEL:-bge-m3}"
echo "拉取模型：${CHAT_MODEL} / ${EMBED_MODEL}"
ollama pull "$CHAT_MODEL"
ollama pull "$EMBED_MODEL"

echo "写入示例文档：sample_docs/"
.venv/bin/python -m rag.ingest --docs sample_docs --reset
echo "完成。运行 Web 页面：.venv/bin/streamlit run app.py"
