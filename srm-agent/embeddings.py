import math
import requests


EMBEDDING_API_URL = "http://127.0.0.1:11434/api/embed"

EMBEDDING_MODEL = "bge-m3"


# 文本向量化
def embed_text(text: str) -> list[float]:

    data = {
        "model": EMBEDDING_MODEL,
        "input": text
    }

    response = requests.post(
        EMBEDDING_API_URL,
        json=data,
        timeout=120
    )

    response.raise_for_status()

    result = response.json()

    return result["embeddings"][0]


# 计算余弦相似度
def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float]
) -> float:

    if len(vector_a) != len(vector_b):

        raise ValueError("向量维度不一致")

    dot_product = sum(
        a * b
        for a, b in zip(vector_a, vector_b)
    )

    norm_a = math.sqrt(
        sum(a * a for a in vector_a)
    )

    norm_b = math.sqrt(
        sum(b * b for b in vector_b)
    )

    if norm_a == 0 or norm_b == 0:

        return 0.0

    return dot_product / (norm_a * norm_b)