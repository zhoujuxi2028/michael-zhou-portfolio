from __future__ import annotations

from pathlib import Path

import streamlit as st

from rag.config import Settings
from rag.index import collection_stats, ingest_documents
from rag.ollama_client import OllamaError
from rag.qa import answer

ROOT = Path(__file__).resolve().parent
settings = Settings()

st.set_page_config(page_title="本地知识库问答", page_icon="📚", layout="wide")
st.title("📚 本地知识库问答")
st.caption("Ollama + 本地 Embedding + Chroma 向量库 · 资料只在本机处理")

with st.sidebar:
    st.header("设置")
    model = st.selectbox(
        "对话模型",
        ["qwen2.5:3b", "qwen2.5:7b"],
        index=0 if settings.chat_model != "qwen2.5:7b" else 1,
    )
    top_k = st.slider("检索片段数", min_value=1, max_value=8, value=settings.top_k)
    docs_dir = st.text_input("文档目录", value=str(ROOT / "sample_docs"))
    if st.button("重建本地索引", type="primary"):
        try:
            with st.spinner("正在解析文档、生成 Embedding 并写入向量库..."):
                count = ingest_documents(Path(docs_dir), settings, reset=True)
            st.success(f"索引完成：{count} 个片段")
        except Exception as exc:
            st.error(f"索引失败：{exc}")
    try:
        stats = collection_stats(settings)
        st.info(f"向量库：{stats['count']} 个片段\n\n{stats['path']}")
    except Exception as exc:
        st.warning(f"读取向量库失败：{exc}")

question = st.text_input("请输入关于制度或产品文档的问题", placeholder="例如：出差住宿标准是多少？")
if st.button("提问") and question.strip():
    try:
        with st.spinner("正在检索并让本地模型回答..."):
            result = answer(question.strip(), settings, model=model, top_k=top_k)
        st.subheader("回答")
        st.markdown(result["answer"])
        if result["sources"]:
            st.subheader("参考来源")
            for index, hit in enumerate(result["sources"], start=1):
                page = f" · 第 {hit['page']} 页" if hit.get("page") else ""
                with st.expander(f"[{index}] {hit['source']}{page}（distance={hit['distance']:.4f}）"):
                    st.write(hit["text"])
    except OllamaError as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"发生错误：{exc}")
