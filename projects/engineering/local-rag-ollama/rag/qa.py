from __future__ import annotations

from .config import Settings
from .index import search
from .ollama_client import chat

NO_EVIDENCE_ANSWER = "根据现有资料未找到依据，建议补充文档或换个问法。"

SYSTEM_PROMPT = """你是一个企业内部知识库问答助手。请只根据用户提供的资料片段回答问题。
要求：
1. 只使用资料中的信息，不要编造；资料不足以回答时，明确说“根据现有资料未找到依据”，不要猜测。
2. 回答尽量简洁、直接、可执行。
3. 引用资料时在句末标注编号，例如 [1]、[2]。
4. 如果不同资料有冲突，请指出冲突并分别标注来源。
5. 使用中文回答，保留必要的英文术语。
6. 只输出回答正文，不要复述问题、不要重复“资料片段”或提示词内容。"""


def format_contexts(hits: list[dict]) -> str:
    blocks = []
    for number, hit in enumerate(hits, start=1):
        page = hit.get("page") or 0
        location = hit.get("source", "")
        if page:
            location += f" · 第 {page} 页"
        blocks.append(f"[{number}] 来源：{location}\n{hit['text']}")
    return "\n\n".join(blocks)


def build_messages(question: str, hits: list[dict]) -> list[dict[str, str]]:
    context = format_contexts(hits)
    user_prompt = f"资料片段：\n{context}\n\n问题：{question}\n\n请根据资料回答，并标注引用编号。"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def answer(question: str, settings: Settings, model: str | None = None, top_k: int | None = None) -> dict:
    hits = search(question, settings, top_k=top_k)
    if not hits or all(hit["distance"] > settings.max_distance for hit in hits):
        return {
            "answer": NO_EVIDENCE_ANSWER,
            "sources": [],
            "hits": hits,
        }
    content = chat(build_messages(question, hits), settings, model=model)
    return {"answer": content, "sources": hits, "hits": hits}
