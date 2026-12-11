# rag/answer.py
"""生成段：检索结果 → messages → 调模型 → 答案 + 引用。不碰分块、不碰向量计算。"""
from __future__ import annotations

from app.llm_client import LLMClient
from app.models import ChatMessage
from rag.retrieve import search

# system 是"长期规则"，资料与问题走 user —— 角色分工让约束更硬
SYSTEM_PROMPT = (
    "你是《三体》资料库的问答助手，必须遵守三条规则：\n"
    "1. 只依据用户提供的【资料】回答，不得使用你自己的知识补充或推断。\n"
    "2. 资料中没有答案时，直接回答“资料中未提及”，不要猜测、不要编造。\n"
    "3. 答案末尾用【引用】列出你依据的资料编号和页码，例如：引用：资料1（第137页）。"
)

def build_messages(question: str, hits: list[dict]) -> list[ChatMessage]:
    """把 Top-K 命中块排成带编号的资料，与问题一起装进 user 消息。

    页码与 chunk 序号都写进上下文：模型只能"抄"这些真值，
    所以它一旦写出区间之外的页码，就是编造，当场可查。
    """
    blocks: list[str] = []
    for rank, hit in enumerate(hits, 1):
        blocks.append(
            f"【资料{rank}】第 {hit['page_start']} 页起、第 {hit['page_end']} 页止"
            f"（chunk {hit['chunk_index']}，相似度 {hit['score']:.4f}）\n{hit['text']}"
        )
    context = "\n\n".join(blocks)
    user_content = (
        f"下面是从资料库检索到的 {len(hits)} 段原文。\n\n"
        f"{context}\n\n"
        f"问题：{question}"
    )
    return [
        ChatMessage(role="system", content=SYSTEM_PROMPT),
        ChatMessage(role="user", content=user_content),
    ]

def answer(question: str, top_k: int = 5) -> dict:
    """检索 → 拼 messages → 调模型（非流式）→ 答案 + 命中块 + 用量。

    复用 app/llm_client.LLMClient：超时 / 429 / 其他 HTTP 错误都已被它
    转成自定义异常（LLMTimeoutError / LLMRateLimitError / LLMUpstreamError），
    CLI 层只需按这三个分支给用户友好提示。
    """
    hits = search(question, top_k=top_k)
    messages = build_messages(question, hits)
    response = LLMClient().chat(messages, stream=False)
    return {
        "answer": response.choices[0].message.content or "",
        "hits": hits,
        "usage": response.usage,
        "model": response.model,
    }