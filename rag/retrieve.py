"""检索段：建索引（落盘）+ 暴力余弦 Top-K。不碰 prompt、不碰大模型。"""
from __future__ import annotations

import pickle
import time
from pathlib import Path

from app.config import settings
from rag.chunking import Chunk
from rag.embed import embed_texts

INDEX_FILE = Path("rag/.cache/index.pkl")


def build_index(chunks: list[Chunk]) -> dict:
    """块 → 向量 → 落盘的索引字典。

    向量化直接复用 embed_texts：昨天跑全量时已把向量写进 embeddings.pkl，
    所以今天建索引**几乎不花钱**——缓存的价值在这里第二次显形。
    """
    vectors = embed_texts([c.text for c in chunks])
    index = {
        # ---- 身份证（守卫用：这三样一变，旧索引立刻作废）----
        "embed_model": settings.embed_model,
        "dim": len(vectors[0]),
        "chunk_size": 500,
        "overlap": 100,
        # ---- 内容 ----
        "texts": [c.text for c in chunks],
        "pages": [(c.page_start, c.page_end) for c in chunks],
        "indices": [c.index for c in chunks],
        "vectors": vectors,
    }
    INDEX_FILE.parent.mkdir(parents=True, exist_ok=True)
    with INDEX_FILE.open("wb") as f:
        pickle.dump(index, f)
    return index


def load_index() -> dict:
    """加载索引；身份证对不上就拒绝服务，绝不给"看起来正常"的错误结果。"""
    if not INDEX_FILE.exists():
        raise FileNotFoundError(
            "索引不存在：先跑 `uv run python -m rag.cli index rag/samples/threeBody.pdf`"
        )
    with INDEX_FILE.open("rb") as f:
        index = pickle.load(f)

    # 守卫一：模型变了 → 坐标系变了，旧向量毫无意义
    if index["embed_model"] != settings.embed_model:
        raise ValueError(
            f"索引由 {index['embed_model']} 生成，当前配置是 {settings.embed_model}："
            "换模型必须重建索引（先删 rag/.cache/index.pkl 再跑 index）"
        )
    return index


def search(query: str, top_k: int = 5, index: dict | None = None) -> list[dict]:
    """查询 → Top-K 命中，按分数降序。

    返回 [{'score', 'text', 'page_start', 'page_end', 'chunk_index'}, ...]
    """
    index = index or load_index()
    query_vec = embed_texts([query])[0]      # 查询也走同一个 embedding，才会在同一个坐标系

    # 守卫二：维度不一致 → 直接拒绝。必须写在点积之前，否则 zip 会静默截断
    if len(query_vec) != index["dim"]:
        raise ValueError(
            f"查询向量 {len(query_vec)} 维 ≠ 索引 {index['dim']} 维：换模型必须重建索引"
        )

    start = time.perf_counter()
    scored: list[tuple[float, int]] = []
    for i, vec in enumerate(index["vectors"]):
        # 向量已 L2 归一化，点积即余弦
        score = sum(a * b for a, b in zip(query_vec, vec))
        scored.append((score, i))
    scored.sort(reverse=True)
    elapsed = time.perf_counter() - start

    hits = []
    for score, i in scored[:top_k]:
        page_start, page_end = index["pages"][i]
        hits.append({
            "score": score,
            "text": index["texts"][i],
            "page_start": page_start,
            "page_end": page_end,
            "chunk_index": index["indices"][i],
            "elapsed": elapsed,
        })
    return hits