import json

from prompts import SYSTEM_PROMPT

from llm import request_llm

from schemas import ChatResponse, ToolRecord

from tools import TOOL_DEFINITIONS, execute_tool


# 最大工具调用次数
MAX_TOOL_CALLS = 3

# 最大保留历史消息数量
MAX_HISTORY_MESSAGES = 12


# 截取对话历史
def trim_history(messages: list[dict]) -> list[dict]:

    history = messages[-MAX_HISTORY_MESSAGES:]

    # 避免历史消息从 assistant 开始
    while history and history[0]["role"] == "assistant":

        history = history[1:]

    return history


# 检查关键词是否符合当前对话
def validate_keyword(
    keyword: str,
    history: list[dict]
) -> str:

    current_question = history[-1]["content"]

    if not isinstance(keyword, str) or not keyword.strip():

        return current_question.strip()

    keyword = keyword.strip()

    # 优先匹配当前问题
    if keyword in current_question:

        return keyword

    # 常见的上下文指代词
    reference_words = [
        "刚才",
        "那份",
        "这份",
        "上一份",
        "前面",
        "上述",
        "该文档",
        "继续"
    ]

    # 判断是否为上下文引用
    is_followup = any(
        word in current_question
        for word in reference_words
    )

    # 允许明确的追问使用历史关键词
    if is_followup:

        for message in history[:-1]:

            if message["role"] == "user":

                if keyword in message["content"]:

                    return keyword

    # 无法确认关键词时，使用当前问题检索
    return current_question.strip()


def run_agent(messages: list[dict]) -> ChatResponse:

    tool_records = []

    tool_count = 0

    # 当前请求的工具结果缓存
    tool_cache = {}

    # 1. 管理对话历史
    history = trim_history(messages)

    agent_messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

    agent_messages.extend(history)

    # 2. Agent 执行循环
    while True:

        message = request_llm(
            agent_messages,
            tools=TOOL_DEFINITIONS
        )

        tool_calls = message.get("tool_calls") or []

        # 3. 返回最终回答
        if not tool_calls:

            answer = message.get("content")

            if not isinstance(answer, str) or not answer.strip():

                raise ValueError("模型没有返回有效回答")

            return ChatResponse(
                text=answer,
                tools=tool_records,
                confirm=None
            )

        # 4. 检查工具调用上限
        if tool_count + len(tool_calls) > MAX_TOOL_CALLS:

            return ChatResponse(
                text="已达到工具调用次数上限，请尝试简化问题。",
                tools=tool_records,
                confirm=None
            )

        # 记录模型工具调用消息
        agent_messages.append({
            "role": "assistant",
            "content": message.get("content") or "",
            "tool_calls": tool_calls
        })

        # 5. 遍历工具调用
        for tool_call in tool_calls:

            function = tool_call["function"]

            tool_name = function["name"]

            arguments = function["arguments"]

            # 解析工具参数
            if isinstance(arguments, str):

                arguments = json.loads(arguments)

            if not isinstance(arguments, dict):

                raise ValueError("工具参数格式错误")

            # 6. 校验文档检索关键词
            if tool_name == "search_documents":

                arguments["keyword"] = validate_keyword(
                    arguments.get("keyword"),
                    history
                )

            # 生成工具调用缓存键
            cache_key = (
                tool_name,
                json.dumps(
                    arguments,
                    ensure_ascii=False,
                    sort_keys=True
                )
            )

            # 7. 判断是否重复调用
            if cache_key in tool_cache:

                print("Reuse tool result:", tool_name)

                tool_result = tool_cache[cache_key]

            else:

                print("Tool name:", tool_name)
                print("Tool arguments:", arguments)

                # 执行工具
                tool_result = execute_tool(
                    tool_name,
                    arguments
                )

                # 缓存本次工具结果
                tool_cache[cache_key] = tool_result

                # 记录实际执行的工具
                tool_records.append(
                    ToolRecord(
                        name=tool_name,
                        args=arguments,
                        ok=True,
                        result=tool_result
                    )
                )

            tool_count += 1

            # 8. 将工具结果交给模型
            agent_messages.append({
                "role": "tool",
                "tool_call_id": tool_call["id"],
                "content": json.dumps(
                    tool_result,
                    ensure_ascii=False
                )
            })