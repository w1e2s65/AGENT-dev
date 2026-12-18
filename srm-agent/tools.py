from knowledge import search_documents


# 提供给大模型的工具定义
TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": (
                "根据关键词查询普通文档，"
                "返回匹配的文档内容及来源。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": (
                            "从用户实际问题中提取的"
                            "文档名称或查询关键词"
                        )
                    }
                },
                "required": ["keyword"],
                "additionalProperties": False
            }
        }
    }
]


# 实际的文档检索函数
def search_document_tool(keyword: str) -> dict:

    results = search_documents(keyword)

    return {
        "keyword": keyword,
        "found": len(results) > 0,
        "count": len(results),
        "documents": results
    }


# 工具执行入口
def execute_tool(
    name: str,
    arguments: dict
) -> dict:

    # 只允许执行已定义的普通文档工具
    if name != "search_documents":

        raise ValueError("不支持的工具名称")

    keyword = arguments.get("keyword")

    if not isinstance(keyword, str) or not keyword.strip():

        raise ValueError("查询关键词无效")

    return search_document_tool(keyword)