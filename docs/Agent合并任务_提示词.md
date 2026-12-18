# 任务：合并两套 Agent 实现（LLM 版 + 规则版）

## 背景

本仓库（FastAPI 后端，标准物质台账系统，`app/` 主体）里目前存在两套 Agent 实现：

1. **`app/services/agent.py` + `app/routers/agent.py`** — 嵌入数据后端（方案A，与业务接口同端口 8002）。
   已实现：
   - `run_agent()` 主入口：先尝试 `_llm_chat()`（OpenAI 兼容 function-calling），未配置/失败则走 `RuleEngine`
   - `AgentExecutor`：把工具调用翻译成本服务 REST 接口的内部 HTTP 调用，透传调用方 Authorization（权限不越权）
   - `TOOL_ROUTES`：24 个业务工具 → `/api/*` 路由映射（库存/批次/预警/采购/设备/项目/追溯等）
   - 写操作确认流：`stock_out` 被拦截返回 `confirm` 对象，由前端确认后执行（Agent 不直接写库）
   - LLM 配置已是 OpenAI URL 格式：`STD_AGENT_LLM_BASE_URL` / `STD_AGENT_LLM_API_KEY` / `STD_AGENT_LLM_MODEL` / `STD_AGENT_LLM_TIMEOUT`（见 `app/config.py`、`.env.example`），调用 `{base}/chat/completions`，工具 schema 在 `docs/Agent工具定义.json`
2. **`srm-agent/`** — 队友交付的独立服务（FastAPI :8003，Ollama `qwen3:8b` + `bge-m3`）。
   有的而我们没有：Agent loop 细节（上限 3 次工具调用、保留最近 12 条历史）、
   RAG 文档检索（`knowledge.py`：`search_documents` 关键词+向量混合检索，`documents/` 目录）、
   embedding 调用封装（`embeddings.py`，目前硬编码 Ollama `/api/embed`）。

## 目标

在 `app/` 内合并成**一个** Agent，对外契约不变：

- `POST /api/agent/chat`，请求 `{messages:[{role,content}], user_text}`，
  响应 `{text, tools:[{name,args,ok,result}], confirm}` —— 前后端都不能改契约。
- 保留规则引擎作为兜底：LLM 未配置或不可达时仍可用（`scripts/test_chat.py` 全绿）。
- `stock_out` 确认流、`WRITE_TOOLS` 写保护、Authorization 透传保持不变。

## 具体要求

1. **两个模型的接入都做成"开放 URL 格式 + API key"**，即 OpenAI 兼容端点风格，
   全部走 `.env` 配置，不写死任何服务商：
   - 对话模型（已有，核对并补齐）：`STD_AGENT_LLM_BASE_URL`（如 `https://api.deepseek.com/v1`
     或 `http://127.0.0.1:11434/v1`）、`STD_AGENT_LLM_API_KEY`、`STD_AGENT_LLM_MODEL`。
   - **向量模型（新增同规格）**：`STD_AGENT_EMB_BASE_URL`、`STD_AGENT_EMB_API_KEY`、
     `STD_AGENT_EMB_MODEL`，调用 `{base}/embeddings`（OpenAI 格式 `{model, input}` →
     `data[0].embedding`；注意 Ollama 兼容端是 `/v1/embeddings`，与原生 `/api/embed`
     响应结构不同，按 OpenAI 格式实现）。`.env.example`、`app/config.py` 同步补齐并注释。
2. **把 `srm-agent` 的 RAG 文档检索合进来**成为一个业务工具（如 `search_documents`）：
   - 移植 `knowledge.py`/`embeddings.py` 的检索逻辑到 `app/services/`（拆分为模块或并进 agent.py，遵循现有代码风格）；
   - 未配置 embedding 端点时降级为纯关键词检索，不可让接口报错；
   - 文档目录放 `data/documents/`（沿用 `srm-agent/documents/` 的两个示例文件起步）；
   - 工具定义补进 `docs/Agent工具定义.json`，路由映射补进 `TOOL_ROUTES`（它是内部实现，不走 HTTP 也行，
     可直接在 `AgentExecutor` 加本地分支，保持简单）。
3. **合并 agent loop 策略**：历史窗口 12 条、单轮工具调用上限（取 3~6 之间的合理值，
   参考两处实现）、system prompt 里补一段"文档检索工具的使用时机"。
4. **收尾**：合并完成后 `srm-agent/` 目录整体删除（它已入库留档，git 历史可查），
   `docs/后端接口.md` 若涉及 agent 部分同步更新一句话即可。

## 约束

- 不改对外契约、不改数据库、不动其他业务路由；不引入重型依赖（httpx/requests 已有，
  向量计算自己写余弦相似度即可，别拉 numpy/sentence-transformers）。
- `.env` 里不放真实密钥，`.env.example` 只放占位注释。
- 代码风格跟随现有文件（中文注释、紧凑、`STD_*` 环境变量约定）。

## 验收

1. `.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8002` 起服务。
2. `.venv\Scripts\python.exe scripts\test_chat.py` —— 10 个用例全 200（规则引擎路径）。
3. 配一个真实 LLM 端点（`.env` 填 `STD_AGENT_LLM_*`）后，8 个演示问题同样能答对
   且 `tools` 记录里有真实工具调用；领用问题返回 `confirm`。
4. `search_documents` 工具：配了 `STD_AGENT_EMB_*` 走向量+关键词混合检索，
   不配走纯关键词检索，两种都不报错。
5. `git status` 干净，提交信息说明合并内容。
