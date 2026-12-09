"""文本 → 向量。只负责"调接口 + 本地缓存"，不碰向量库、不碰检索。"""
from __future__ import annotations

import hashlib
import math
import pickle
from pathlib import Path

from openai import OpenAI

from app.config import settings

CACHE_FILE = Path("rag/.cache/embeddings.pkl")


def _normalize(vec: list[float]) -> list[float]:
    """L2 归一化：让向量的模长变成 1，之后点积就等于余弦。"""
    norm = math.sqrt(sum(x * x for x in vec))
    if norm == 0:
        return vec
    return [x / norm for x in vec]


def _key(text: str) -> str:
    """缓存键 = sha256(模型名 + \\0 + 文本)。模型换了，键全变，旧向量自然失效。"""
    raw = f"{settings.embed_model}\x00{text}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _load_cache() -> dict[str, list[float]]:
    if not CACHE_FILE.exists():
        return {}
    with CACHE_FILE.open("rb") as f:
        return pickle.load(f)


def _save_cache(cache: dict[str, list[float]]) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with CACHE_FILE.open("wb") as f:
        pickle.dump(cache, f)


def embed_texts(texts: list[str], use_cache: bool = True,
                batch_size: int | None = None) -> list[list[float]]:
    """一批文本 → 一批等长向量，顺序与输入严格一一对应。"""
    batch_size = batch_size or settings.embed_batch_size
    cache = _load_cache() if use_cache else {}

    # 去重：同一段文字在一次调用里出现多次，只请求一次
    missing: dict[str, str] = {}
    for t in texts:
        k = _key(t)
        if k not in cache:
            missing.setdefault(k, t)

    keys = list(missing)
    client: OpenAI | None = None
    for i in range(0, len(keys), batch_size):
        batch_keys = keys[i:i + batch_size]
        batch_texts = [missing[k] for k in batch_keys]
        if client is None:
            client = OpenAI(api_key=settings.embed_api_key,
                            base_url=settings.embed_base_url)
        resp = client.embeddings.create(model=settings.embed_model,
                                        input=batch_texts)
        # 按 index 对齐，绝不假设返回顺序
        for item in sorted(resp.data, key=lambda d: d.index):
            cache[batch_keys[item.index]] = _normalize(item.embedding)
        print(f"  批次 {i // batch_size + 1}: 本批 {len(batch_texts)} 条，"
              f"累计 {min(i + batch_size, len(keys))}/{len(keys)}")

    if use_cache and keys:
        _save_cache(cache)
    return [cache[_key(t)] for t in texts]