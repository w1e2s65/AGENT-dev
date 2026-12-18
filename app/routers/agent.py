# -*- coding: utf-8 -*-
"""智能助手对话接口（Agent 组对接前端聊天页）

POST /api/agent/chat
- 请求：{messages:[{role,content}], user_text}，Bearer token 与数据后端共用；
- 响应：{text, tools:[{name,args,ok,result}], confirm:{action,...}|None}；
- 约定见 docs/agent/前端交接/00_交接总览.md、01_写操作确认流与幂等.md。

部署方式：方案 A——与数据后端同服务同端口，前端零配置即可对接。
"""
from typing import Any, Optional

from fastapi import APIRouter, Request
from pydantic import BaseModel

from ..services.agent import run_agent

router = APIRouter(prefix="/api/agent", tags=["智能助手"])


class ChatMessage(BaseModel):
    role: str
    content: str = ""


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = []
    user_text: str = ""


class ToolRecord(BaseModel):
    name: str
    args: Any = None
    ok: bool = True
    result: Any = None


class ChatResponse(BaseModel):
    text: str
    tools: list[ToolRecord] = []
    confirm: Optional[dict] = None


@router.post("/chat", summary="智能助手对话（Function Calling 风格）",
             response_model=ChatResponse)
async def chat(body: ChatRequest, request: Request):
    # 内部工具调用走本服务 REST 接口：地址取当前请求的 base_url，与部署端口无关；
    # Authorization 原样透传，权限由后端自身拦截逻辑保证。
    base_url = str(request.base_url).rstrip("/")
    auth = request.headers.get("Authorization", "")
    messages = [{"role": m.role, "content": m.content} for m in body.messages]
    return await run_agent(messages, body.user_text, base_url, auth)
