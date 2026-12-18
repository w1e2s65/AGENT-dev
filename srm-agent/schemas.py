from typing import Literal, Any
from pydantic import BaseModel, Field


# 单条对话消息
class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


# 前端请求结构
class ChatRequest(BaseModel):
    messages: list[Message]
    user_text: str


# 工具调用记录
class ToolRecord(BaseModel):
    name: str
    args: dict[str, Any]
    ok: bool
    result: Any = None


# 返回前端的响应结构
class ChatResponse(BaseModel):
    text: str
    tools: list[ToolRecord] = Field(default_factory=list)
    confirm: None = None


# Agent 内部结构化输出
class AgentOutput(BaseModel):
    status: Literal[
        "answered",
        "needs_information"
    ]

    text: str = Field(min_length=1)