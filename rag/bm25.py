# ai-chat/rag/bm25.py
"""BM25 检索段：零依赖实现（不引 rank_bm25、不引 jieba）。
中文没有空格：分词 = 汉字/字母/数字的「单字 + 相邻二元组」。
"""
from __future__ import annotations

import math
import re

from rag.retrieve import load_index   # 复用 W5 的索引（texts / pages / indices）

_WORD = re.compile(r"[0-9a-zA-Z\u4e00-\u9fff]+")   # 连续的文字段
K1 = 1.2   # 词频饱和系数：越大越奖励重复出现
B = 0.75   # 文档长度归一化：0=不归一，1=完全按长度惩罚


def tokenize(text: str) -> list[str]:
    """把文本切成 token：先按非文字字符断开，每段产出单字 + 二元组。"""
    tokens: list[str] = []
    for seg in _WORD.findall(text.lower()):
        if len(seg) == 1:
            tokens.append(seg)
            continue
        tokens.extend(seg)                                        # 单字：三 / 体 / 问 / 题
        tokens.extend(seg[i:i + 2] for i in range(len(seg) - 1))  # 二元组：三体 / 体问 / 问题
    return tokens


def build_bm25(texts: list[str]) -> dict:
    """一次性统计：每块词频 tf、每词文档频率 df、平均块长 avgdl。"""
    docs = [tokenize(t) for t in texts]
    n = len(docs)
    avgdl = sum(len(d) for d in docs) / n if n else 0.0
    df: dict[str, int] = {}
    for tokens in docs:
        for term in set(tokens):          # 同一块里重复只算 1 次文档频率
            df[term] = df.get(term, 0) + 1
    # idf 变体：加 1 再取对数，保证任何词的权重都 > 0（原文公式可能为负，会让分数失真）
    idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
    tf = []
    for tokens in docs:
        counter: dict[str, int] = {}
        for t in tokens:
            counter[t] = counter.get(t, 0) + 1
        tf.append(counter)
    return {"n": n, "avgdl": avgdl, "idf": idf, "tf": tf, "lens": [len(d) for d in docs]}


_CACHE: tuple[dict, dict] | None = None


def _default() -> tuple[dict, dict]:
    """进程内缓存：第一次读索引 + 建统计，之后复用（否则每条命令都要重算 2~4 秒）。"""
    global _CACHE
    if _CACHE is None:
        ix = load_index()
        _CACHE = (build_bm25(ix["texts"]), ix)
    return _CACHE


def bm25_search(query: str, top_k: int = 5, index: dict | None = None) -> list[dict]:
    """返回形状与 rag.retrieve.search 完全一致：score / text / page_start / page_end / chunk_index。"""
    bm, ix = _default()
    if index is not None:              # 允许测试时注入自建统计（与 retrieve.search 同形）
        bm = index
    q_terms = set(tokenize(query))

    scored: list[tuple[float, int]] = []
    for i, counter in enumerate(bm["tf"]):
        norm = K1 * (1 - B + B * bm["lens"][i] / bm["avgdl"])   # 长度归一化项
        score = 0.0
        for term in q_terms:
            f = counter.get(term, 0)
            if not f:
                continue
            score += bm["idf"].get(term, 0.0) * f * (K1 + 1) / (f + norm)
        scored.append((score, i))
    scored.sort(reverse=True)

    hits = []
    for score, i in scored[:top_k]:
        page_start, page_end = ix["pages"][i]
        hits.append({"score": score, "text": ix["texts"][i],
                     "page_start": page_start, "page_end": page_end,
                     "chunk_index": ix["indices"][i]})
    return hits