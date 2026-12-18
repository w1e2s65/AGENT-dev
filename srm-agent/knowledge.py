from pathlib import Path
from functools import lru_cache

from embeddings import embed_text, cosine_similarity


BASE_DIR = Path(__file__).resolve().parent

DOCUMENT_DIR = BASE_DIR / "documents"


# 允许检索的普通文档
DOCUMENTS = {
    "会议纪要": "meeting_notes.txt",
    "办公通知": "office_notice.txt"
}


# 相似度阈值
SIMILARITY_THRESHOLD = 0.58


# 最大返回文档数量
TOP_K = 3


# 缓存文档向量
@lru_cache(maxsize=32)
def get_document_vector(text: str) -> list[float]:

    return embed_text(text)


# 加载文档
def load_documents() -> list[dict]:

    documents = []

    for title, filename in DOCUMENTS.items():

        file_path = DOCUMENT_DIR / filename

        if not file_path.is_file():

            continue

        content = file_path.read_text(
            encoding="utf-8"
        )

        documents.append({
            "title": title,
            "source": filename,
            "content": content
        })

    return documents


# 检索文档
def search_documents(keyword: str) -> list[dict]:

    keyword = keyword.strip()

    if not keyword:

        return []

    documents = load_documents()

    if not documents:

        return []

    # 1. 优先进行关键词检索
    keyword_results = []

    for document in documents:

        if (
            keyword in document["title"]
            or keyword in document["content"]
        ):

            keyword_results.append({
                **document,
                "match_type": "keyword"
            })

    if keyword_results:

        return keyword_results[:TOP_K]

    # 2. 关键词未命中时进行语义检索
    query_vector = embed_text(keyword)

    semantic_results = []

    for document in documents:

        document_text = (
            document["title"]
            + "\n"
            + document["content"]
        )

        document_vector = get_document_vector(
            document_text
        )

        score = cosine_similarity(
            query_vector,
            document_vector
        )

        print(
            "Document:",
            document["title"],
            "Similarity:",
            round(score, 4)
        )

        if score >= SIMILARITY_THRESHOLD:

            semantic_results.append({
                **document,
                "match_type": "semantic",
                "score": round(score, 4)
            })

    # 3. 按相似度排序
    semantic_results.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return semantic_results[:TOP_K]