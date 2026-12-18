# -*- coding: utf-8 -*-
"""Agent 文档检索（RAG）：data/documents/ 下普通文档的关键词 + 向量混合召回。

- 关键词优先：命中标题或正文直接返回；
- 未命中且已配置向量端点（STD_AGENT_EMB_*）时，按 OpenAI 兼容 {base}/embeddings
  取向量做余弦相似度语义召回；
- 未配置向量端点或调用失败时退化为纯关键词检索，绝不向接口抛错。
"""
import math
from pathlib import Path
from typing import Optional

import httpx

from ..config import settings

DOCUMENT_DIR = Path(__file__).resolve().parents[2] / "data" / "documents"

TOP_K = 3                    # 最大返回文档数
SIMILARITY_THRESHOLD = 0.58  # 语义召回相似度阈值
_CONTENT_LIMIT = 1500        # 单篇返回给模型的正文上限

# 文档向量缓存 {(文件名, mtime): 向量}，进程内有效
_vec_cache: dict = {}


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """纯 Python 余弦相似度，不引 numpy。"""
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


async def embed_text(text: str) -> Optional[list[float]]:
    """OpenAI 兼容向量接口；未配置或调用失败返回 None。"""
    base, model = settings.agent_emb_base_url, settings.agent_emb_model
    if not (base and model):
        return None
    headers = {}
    if settings.agent_emb_api_key:
        headers["Authorization"] = f"Bearer {settings.agent_emb_api_key}"
    try:
        async with httpx.AsyncClient(timeout=settings.agent_emb_timeout) as client:
            r = await client.post(f"{base}/embeddings", headers=headers,
                                  json={"model": model, "input": text})
        if r.status_code != 200:
            return None
        return r.json()["data"][0]["embedding"]
    except Exception:
        return None


def load_documents() -> list[dict]:
    """加载 data/documents/ 下全部 .txt 文档（文件名即标题）。"""
    docs = []
    if not DOCUMENT_DIR.is_dir():
        return docs
    for p in sorted(DOCUMENT_DIR.glob("*.txt")):
        try:
            docs.append({"title": p.stem, "source": p.name,
                         "content": p.read_text(encoding="utf-8"),
                         "mtime": p.stat().st_mtime})
        except OSError:
            continue
    return docs


async def _doc_vector(doc: dict) -> Optional[list[float]]:
    """文档向量（按文件名+修改时间缓存）。"""
    key = (doc["source"], doc["mtime"])
    if key not in _vec_cache:
        if len(_vec_cache) > 64:
            _vec_cache.clear()
        _vec_cache[key] = await embed_text(doc["title"] + "\n" + doc["content"])
    return _vec_cache[key]


def _public(doc: dict, match_type: str, score: Optional[float] = None) -> dict:
    r = {"title": doc["title"], "source": doc["source"],
         "content": doc["content"][:_CONTENT_LIMIT], "match_type": match_type}
    if score is not None:
        r["score"] = round(score, 4)
    return r


async def search_documents(keyword: str) -> list[dict]:
    """检索入口：关键词优先，未命中再走语义召回（未配向量端点时返回空）。"""
    keyword = (keyword or "").strip()
    if not keyword:
        return []
    docs = load_documents()
    if not docs:
        return []

    hits = [d for d in docs
            if keyword in d["title"] or keyword in d["content"]]
    if hits:
        return [_public(d, "keyword") for d in hits[:TOP_K]]

    qv = await embed_text(keyword)
    if qv is None:
        return []
    scored = []
    for d in docs:
        dv = await _doc_vector(d)
        if dv is not None:
            score = cosine_similarity(qv, dv)
            if score >= SIMILARITY_THRESHOLD:
                scored.append((score, d))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [_public(d, "semantic", s) for s, d in scored[:TOP_K]]
