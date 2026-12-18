import requests

from fastapi import FastAPI, HTTPException
from schemas import ChatRequest, ChatResponse
from agent import run_agent


app = FastAPI(title="SRM Agent Service")


# 健康检查接口
@app.get("/health")
def health():

    return {
        "status": "running",
        "service": "srm-agent"
    }


# Agent 对话接口
@app.post(
    "/api/agent/chat",
    response_model=ChatResponse
)
def chat(request: ChatRequest):

    # 1. 检查对话历史
    if not request.messages:

        raise HTTPException(
            status_code=400,
            detail="对话历史不能为空"
        )

    # 2. 获取最后一条消息
    last_message = request.messages[-1]

    # 3. 检查当前问题
    if (
        last_message.role != "user"
        or last_message.content != request.user_text
    ):

        raise HTTPException(
            status_code=400,
            detail="当前问题与对话历史不一致"
        )

    # 4. 转换消息格式
    messages = [
        message.model_dump()
        for message in request.messages
    ]

    # 5. 调用 Agent
    try:

        result = run_agent(messages)

    except requests.exceptions.Timeout:

        raise HTTPException(
            status_code=504,
            detail="模型请求超时"
        )

    except requests.exceptions.ConnectionError:

        raise HTTPException(
            status_code=503,
            detail="无法连接模型服务"
        )

    except requests.exceptions.RequestException:

        raise HTTPException(
            status_code=502,
            detail="模型服务请求失败"
        )

    except RuntimeError:

        raise HTTPException(
            status_code=503,
            detail="模型服务尚未配置"
        )

    except (ValueError, KeyError, IndexError, TypeError):

        raise HTTPException(
            status_code=502,
            detail="模型响应格式异常"
        )

    except OSError:

        raise HTTPException(
            status_code=500,
            detail="文档读取失败"
        )

    # 6. 返回 Agent 结果
    return result