# SRM Agent

## 1. 项目简介

面向普通档案文档查询、整理及问答的本地智能体模块。

采用 FastAPI、Ollama、Qwen3 和 BGE-M3，实现本地模型调用、
原生工具调用、Agent 执行循环、文档知识检索及多轮对话。

当前版本使用模拟的普通文档进行功能验证。

## 2. 核心技术

- Python
- FastAPI
- Pydantic
- Ollama
- Qwen3-8B
- BGE-M3 Embedding
- Prompt Engineering
- Structured Output
- Function Calling
- Agent Loop
- Agentic RAG
- Hybrid Retrieval
- Context Management
- Unittest

## 3. 项目结构

| 文件 | 功能 |
|---|---|
| main.py | FastAPI 服务入口 |
| schemas.py | Pydantic 数据模型 |
| config.py | 模型配置 |
| llm.py | 大模型 API 调用 |
| prompts.py | 系统提示词管理 |
| agent.py | Agent 核心执行逻辑 |
| tools.py | 工具定义及工具执行 |
| knowledge.py | 文档关键词检索与语义检索 |
| embeddings.py | 文本向量化与相似度计算 |
| documents/ | 模拟普通文档目录 |
| test_agent.py | API 接口集成测试 |
| test_agent_unit.py | Agent 逻辑单元测试 |
| requirements.txt | Python 依赖清单 |

## 4. 环境要求

- Windows 11（当前测试环境）
- Python 3.14.4（当前测试版本）
- Ollama
- 建议使用支持 GPU 加速的设备

## 5. 环境部署

### 5.1 安装 Python 依赖

```bash
python -m pip install -r requirements.txt
```

### 5.2 下载模型

```bash
ollama pull qwen3:8b
ollama pull bge-m3
```

### 5.3 启动 Ollama

确保 Ollama 服务正在运行。

如尚未运行：

```bash
ollama serve
```

默认服务地址：

http://127.0.0.1:11434

### 5.4 启动 Agent 服务

在项目根目录下执行：

```bash
python -m uvicorn main:app --port 8003
```

服务地址：

http://127.0.0.1:8003

Swagger 接口文档：

http://127.0.0.1:8003/docs

## 6. 模型配置

在 config.py 中配置：

| 配置项 | 默认值 |
|---|---|
| LLM_API_URL | http://127.0.0.1:11434/v1/chat/completions |
| LLM_MODEL | qwen3:8b |
| LLM_API_KEY | 空 |
| LLM_TIMEOUT | 120 秒 |

Embedding 模型配置位于 embeddings.py。

## 7. 接口说明

### 健康检查

GET /health

响应示例：

```json
{
    "status": "running",
    "service": "srm-agent"
}
```

### Agent 对话

POST /api/agent/chat

请求示例：

```json
{
    "messages": [
        {
            "role": "user",
            "content": "你好"
        }
    ],
    "user_text": "你好"
}
```

响应示例：

```json
{
    "text": "您好，请问需要查询什么文档？",
    "tools": [],
    "confirm": null
}
```

### 状态码

| 状态码 | 含义 |
|---|---|
| 200 | 请求成功 |
| 400 | 请求内容不符合要求 |
| 422 | 请求数据格式错误 |
| 500 | 文档读取等内部异常 |
| 502 | 模型请求或响应异常 |
| 503 | 模型服务不可用 |
| 504 | 模型请求超时 |

## 8. 功能测试

### 单元测试

```bash
python test_agent_unit.py
```

### 集成测试

确保 Ollama 和 FastAPI 已启动：

```bash
python test_agent.py
```

## 9. 当前版本测试结果

测试日期：2026-12-18

| 测试类型 | 测试数量 | 通过数量 |
|---|---:|---:|
| 接口集成测试 | 9 | 9 |
| 核心逻辑单元测试 | 3 | 3 |

当前回归测试通过率：100%

测试设备：

- Intel Core i7-13650HX
- NVIDIA GeForce RTX 5070 Laptop GPU
- 8 GB 显存
- 32 GB 内存

平均模型请求响应时间：8.78 秒

最长测试响应时间：14.86 秒

## 10. 当前版本限制

- 仅使用明确指定的普通模拟文档进行检索。
- 向量检索基于内存缓存，未使用持久化向量数据库。
- 默认保留最近 12 条历史消息。
- 每次请求最多允许 3 次工具调用。
- 当前未进行大规模文档检索准确率评测。
- 尚未进行生产环境高并发及权限安全测试。
- 不包含实际物资操作及采购执行功能。