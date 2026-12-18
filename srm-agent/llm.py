import requests
import config


def request_llm(
    messages: list[dict],
    tools: list[dict] | None = None,
    response_schema: dict | None = None
) -> dict:

    # 检查模型配置
    if not config.LLM_API_URL or not config.LLM_MODEL:

        raise RuntimeError("模型服务尚未配置")

    headers = {
        "Content-Type": "application/json"
    }

    if config.LLM_API_KEY:

        headers["Authorization"] = (
            f"Bearer {config.LLM_API_KEY}"
        )

    # 构造请求
    data = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "stream": False,
        "temperature": 0
    }

    # 添加工具定义
    if tools is not None:

        data["tools"] = tools
        data["tool_choice"] = "auto"

    # 保留结构化输出能力
    if response_schema is not None:

        data["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "agent_output",
                "schema": response_schema
            }
        }

    # 发送请求
    response = requests.post(
        config.LLM_API_URL,
        json=data,
        headers=headers,
        timeout=config.LLM_TIMEOUT
    )

    response.raise_for_status()

    result = response.json()

    # 返回完整模型消息
    return result["choices"][0]["message"]


def call_llm(
    messages: list[dict],
    response_schema: dict | None = None
) -> str:

    message = request_llm(
        messages,
        response_schema=response_schema
    )

    answer = message.get("content")

    if not isinstance(answer, str) or not answer.strip():

        raise ValueError("模型回答为空或格式不正确")

    return answer