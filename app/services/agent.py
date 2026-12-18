# -*- coding: utf-8 -*-
"""智能助手 Agent 引擎：POST /api/agent/chat 的核心实现。

对接前端聊天页（frontend/src/views/AgentView.vue）：
- 请求 {messages:[{role,content}], user_text}，Authorization 与数据后端共用同一 token；
- 响应 {text, tools:[{name,args,ok,result}], confirm:{action,...}|None}；
- 写操作不直接执行：返回 confirm 对象，前端在用户确认后自行调写接口（幂等键由前端管理）。

两种引擎：
- LLM 引擎：配置 STD_AGENT_LLM_BASE_URL / STD_AGENT_LLM_API_KEY / STD_AGENT_LLM_MODEL
  后启用，OpenAI 兼容 Function Calling，工具清单 = docs/agent/Agent工具定义.json；
  命中写工具时拦截为 confirm，不真正执行。对话历史只保留最近 12 条，
  单轮工具调用不超过 MAX_TOOL_CALLS 次。
- 规则引擎：无 LLM 配置时的兜底，与前端 localAnswer 同口径，覆盖演示用例。

工具执行统一走本服务 REST 接口的内部调用（透传调用方 Authorization），
权限、幂等与错误转述语义与《Agent工具定义.json》完全一致。
例外：search_documents 是本地文档检索工具（见 knowledge.py），不走 HTTP。
"""
import json
import re
from pathlib import Path
from typing import Any, Optional

import httpx

from ..config import settings
from .knowledge import search_documents

TOOLS_JSON_PATH = Path(__file__).resolve().parents[2] / "docs" / "Agent工具定义.json"

# Agent loop 策略（合并自 srm-agent）：历史窗口与单轮工具调用上限
MAX_HISTORY_MESSAGES = 12
MAX_TOOL_CALLS = 6

# 工具名 → (方法, 路径模板, 允许的查询参数)。路径中的 {x} 从 args 提取。
# 与 docs/agent/Agent工具定义.json 的「后端接口」声明一一对应。
TOOL_ROUTES = {
    "search_materials": ("GET", "/api/materials", ["keyword", "status"]),
    "get_material_detail": ("GET", "/api/materials/{material_id}", []),
    "get_batches": ("GET", "/api/batches", ["material_id", "keyword"]),
    "get_stock": ("GET", "/api/stock", ["keyword"]),
    "get_containers": ("GET", "/api/containers", ["batch_id", "status", "keyword"]),
    "get_project_task_brief": ("GET", "/api/projects/{project_id}/task-brief",
                             ["planned_date", "task_quantity"]),
    "get_device_task_brief": ("GET", "/api/devices/{device_id}/task-brief",
                            ["planned_date", "task_quantity"]),
    "get_expiry_alerts": ("GET", "/api/alerts/expiry", ["days"]),
    "get_low_stock_alerts": ("GET", "/api/alerts/stock", []),
    "get_purchase_suggestions": ("GET", "/api/purchase/suggestions",
                               ["material_id", "window_days", "lead_days", "safety_days"]),
    "get_consumption_stats": ("GET", "/api/stats/consumption", ["material_id", "months"]),
    "get_material_trace": ("GET", "/api/materials/{material_id}/trace", []),
    "get_certificates": ("GET", "/api/certificates", ["batch_id", "keyword", "verification_status"]),
    "get_device_status": ("GET", "/api/devices/{device_id}", []),
    "get_alert_summary": ("GET", "/api/alerts/overview", []),
    "get_material_components": ("GET", "/api/materials/{material_id}/components", []),
    "get_material_traceability": ("GET", "/api/materials/{material_id}/traceability", []),
    "get_batch_traceability": ("GET", "/api/batches/{batch_id}/traceability", []),
    "get_certificate_integrity": ("GET", "/api/certificates/{certificate_id}/integrity", []),
    "get_data_quality_summary": ("GET", "/api/data-quality/summary", []),
    # 写工具：不直接执行（见下）
    "stock_in": ("POST", "/api/stock/in", []),
    "stock_out": ("POST", "/api/stock/out", []),
    "stock_consume": ("POST", "/api/stock/consume", []),
    "submit_certificate_extraction": ("POST", "/api/certificates/{certificate_id}/extraction", []),
    "confirm_certificate": ("POST", "/api/certificates/{certificate_id}/confirm", []),
}

# 聊天页只实现了 stock_out 的确认流（见 docs/agent/前端交接/01_写操作确认流与幂等.md）；
# 其余写操作被调用时只记录并转述，不执行。
WRITE_TOOLS = {"stock_in", "stock_out", "stock_consume",
               "confirm_certificate", "submit_certificate_extraction"}

GENERIC_WORDS = ["标准物质", "标准", "物质", "溶液", "混合", "双组分"]


def _num(v) -> str:
    """Decimal/数字串转干净文本：'1.000000000000'→'1'，'10.3'→'10.3'。"""
    try:
        f = float(v)
        return str(int(f)) if f == int(f) else str(f)
    except (TypeError, ValueError):
        return str(v or "")

SYSTEM_PROMPT = """你是「标准物质智能台账系统」的智能助手。规则：
1. 只根据工具返回的真实数据回答，禁止编造库存、效期、批次、浓度、设备状态。
2. 批次推荐遵循 FEFO（先到期先出，以 days_to_expiry 最小或后端 recommended_batch_id 为准），不要自己发明排序。
3. 绝不直接执行写操作：用户要领用/出库时，调用 stock_out 工具表达意图（给出 batch_id 与 quantity），系统会把它转为前端确认流程，由用户确认后才真正出库。不要在回答里声称"已出库"。
4. 推荐领用时必须复述物质、批次号、数量，并提示用户回复「确认」执行。
5. 后端返回的中文错误原因（detail）直接转述给用户，不要改写。
6. 查询员（guest）无写权限是预期行为，直接说明。
7. 用中文回答，简洁、要点分行（\\n），不确定就明说。
8. 制度、通知、会议纪要等普通文档类问题（与库存业务无关的文本资料），调用
   search_documents 用关键词检索文档库；检索无结果时如实告知，不要编造文档内容。
"""


def _load_tools() -> list:
    try:
        return json.loads(TOOLS_JSON_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


class AgentExecutor:
    """工具执行器：把工具调用翻译成对本服務 REST 接口的内部 HTTP 调用。

    透传调用方的 Authorization：谁登录聊天页，工具就以谁的身份执行，
    查询员调写接口自然被后端 403 拦截，Agent 无法越权。
    """

    def __init__(self, base_url: str, auth_header: str):
        self.base_url = base_url.rstrip("/")
        self.headers = {"Authorization": auth_header} if auth_header else {}

    async def call(self, name: str, args: dict) -> tuple[bool, Any]:
        # 本地文档检索：不走 HTTP，权限天然等于当前登录人（只读、无越权面）
        if name == "search_documents":
            keyword = (args or {}).get("keyword", "")
            try:
                hits = await search_documents(keyword)
                return True, {"keyword": keyword, "found": bool(hits),
                              "count": len(hits), "documents": hits}
            except Exception as e:
                return False, {"error": str(e)[:200]}
        route = TOOL_ROUTES.get(name)
        if not route:
            return False, {"error": f"未知工具 {name}"}
        method, path_tpl, query_keys = route
        args = dict(args or {})
        try:
            path = path_tpl.format(**{k: args.pop(k) for k in
                                      re.findall(r"\{(\w+)\}", path_tpl)})
        except KeyError as e:
            return False, {"error": f"缺少路径参数 {e}"}
        params = {k: v for k, v in args.items() if k in query_keys and v is not None}
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                if method == "GET":
                    r = await client.get(f"{self.base_url}{path}", params=params,
                                         headers=self.headers)
                else:
                    r = await client.post(f"{self.base_url}{path}", json=args,
                                          headers=self.headers)
            if r.status_code in (200, 201):
                return True, r.json()
            detail = ""
            try:
                detail = r.json().get("detail", "")
            except Exception:
                detail = r.text[:200]
            return False, {"status": r.status_code, "detail": detail}
        except Exception as e:
            return False, {"error": str(e)[:200]}


# ------------------------------------------------------------ 规则引擎
class RuleEngine:
    """无 LLM 时的兜底：意图路由 + 真实接口调用，口径与前端 localAnswer 一致。"""

    def __init__(self, ex: AgentExecutor):
        self.ex = ex
        self.tools: list[dict] = []

    async def _api(self, tool_name: str, path: str, params: Optional[dict] = None,
                   record_args: Optional[dict] = None):
        """内部 GET；record_args 非 None 时把这次调用记录为工具卡片。"""
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(f"{self.ex.base_url}{path}", params=params or {},
                                     headers=self.ex.headers)
            ok = r.status_code == 200
            res = r.json() if ok else {"status": r.status_code,
                                       "detail": r.json().get("detail", r.text[:200])}
        except Exception as e:
            ok, res = False, {"error": str(e)[:200]}
        if record_args is not None:
            self.tools.append({"name": tool_name, "args": record_args,
                               "ok": ok, "result": res})
        return ok, res

    async def _materials(self) -> list:
        ok, res = await self._api("", "/api/materials")
        return res if ok and isinstance(res, list) else []

    @staticmethod
    def _pick_material(all_m: list, t: str):
        """与前端 pickMaterial 同口径：编号→全名→名称分片→唯一 3 字滑窗。"""
        m = re.search(r"GBW\(E\)\s*\d+", t)
        if m:
            code = re.sub(r"\s+", " ", m.group(0))
            hit = next((x for x in all_m if x.get("code") == code), None)
            if hit:
                return hit
        num = re.search(r"(?<![\d.])(\d{6})(?![\d.])", t)
        if num:
            hit = next((x for x in all_m if num.group(1) in (x.get("code") or "")), None)
            if hit:
                return hit
        hit = next((x for x in all_m if x.get("name") and x["name"] in t), None)
        if hit:
            return hit
        hit = next((x for x in all_m if any(
            seg.strip() and len(seg.strip()) >= 3 and seg.strip() in t
            for seg in re.split(r"[（）(/、,，]", x.get("name") or ""))), None)
        if hit:
            return hit
        cands = [x for x in all_m if any(
            len(w := (x.get("name") or "")[i:i + 3]) == 3 and w in t
            and not any(w in g for g in GENERIC_WORDS)
            for i in range(0, max(0, len(x.get("name") or "") - 2)))]
        return cands[0] if len(cands) == 1 else None

    async def answer(self, t: str) -> dict:
        self.tools = []

        # 1) 任务可行性
        if re.search(r"气相|液相|能不能|能否|可不可以|任务", t) and \
           re.search(r"能不能|能否|可不可|明天|今天|开展|做", t + "能不能"):
            ok, projects = await self._api("", "/api/projects")
            if ok and isinstance(projects, list) and projects:
                p = (next((x for x in projects if "液相" in (x.get("name") or "")), None)
                     if "液相" in t else
                     next((x for x in projects if "气相" in (x.get("name") or "")),
                          projects[0]))
                ok, brief = await self._api(
                    "get_project_task_brief",
                    f"/api/projects/{p['id']}/task-brief",
                    {"task_quantity": 1},
                    record_args={"project_id": p["id"], "task_quantity": 1})
                if ok:
                    if brief.get("task_ready"):
                        return {"text": f"「{p['name']}」任务核查：✅ 可以开展。\n" +
                                "\n".join("· " + r for r in brief.get("ready_reasons", [])),
                                "tools": self.tools}
                    return {"text": f"「{p['name']}」任务核查：❌ 暂不可开展。\n阻断原因：\n" +
                            "\n".join("· " + r for r in brief.get("block_reasons", [])),
                            "tools": self.tools}

        OUT_RE = re.compile(r"领用|领一瓶|领\s*\d+|出库|拿一瓶|拿\s*\d+")

        # 2) 库存不足
        if re.search(r"库存不足|缺货|不够|不足", t):
            _, alerts = await self._api("get_low_stock_alerts", "/api/alerts/stock",
                                        record_args={})
            alerts = alerts if isinstance(alerts, list) else []
            _, suggestions = await self._api("", "/api/purchase/suggestions")
            short = [r for r in (suggestions if isinstance(suggestions, list) else [])
                     if r.get("shortage") and r.get("risk_level") not in ("none", "low")]
            lines = [f"· {s.get('material_name')}（批 {s.get('batch_no')}）："
                     f"库存 {s.get('quantity')} ≤ 下限 {s.get('min_quantity')}"
                     for s in alerts]
            text = f"低库存预警 {len(alerts)} 条：\n" + ("\n".join(lines) or "无")
            if short:
                text += "\n\n可用库存为 0：\n" + "\n".join(
                    f"· {r.get('material_name')}：可用库存 0" for r in short)
            return {"text": text, "tools": self.tools}

        # 3) 采购建议
        if re.search(r"采购|补货|买", t):
            _, rows = await self._api("get_purchase_suggestions",
                                      "/api/purchase/suggestions", record_args={})
            rows = rows if isinstance(rows, list) else []
            to_buy = [r for r in rows if float(r.get("suggested_qty") or 0) > 0]
            if not to_buy:
                return {"text": "当前没有需要采购的物质（可用库存均满足消耗预测）。",
                        "tools": self.tools}
            return {"text": "建议采购：\n" + "\n".join(
                f"· {r.get('material_name')}：{_num(r.get('suggested_qty'))} 瓶"
                f"（风险 {r.get('risk_level')}，建议 {r.get('suggested_date') or '尽快'} 下单）"
                for r in to_buy), "tools": self.tools}

        # 4) 临期
        if re.search(r"过期|临期|快到期|要到期", t):
            m = re.search(r"(\d+)\s*天", t)
            days = int(m.group(1)) if m else 30
            _, alerts = await self._api("get_expiry_alerts", "/api/alerts/expiry",
                                        {"days": days}, record_args={"days": days})
            alerts = alerts if isinstance(alerts, list) else []
            if not alerts:
                return {"text": f"{days} 天内没有需要关注的临期批次。", "tools": self.tools}
            return {"text": f"{days} 天内到期：\n" + "\n".join(
                f"· {a.get('material_name')}（批 {a.get('batch_no')}）："
                f"{a.get('days_to_expiry')} 天后到期，库存 {a.get('quantity')} 瓶"
                for a in alerts), "tools": self.tools}

        # 5) 消耗历史/追溯
        if re.search(r"消耗|使用记录|历史|追溯", t):
            m = self._pick_material(await self._materials(), t)
            if not m:
                return {"text": "没有找到对应物质，请说明物质名称或编号。", "tools": self.tools}
            _, trace = await self._api("get_material_trace",
                                       f"/api/materials/{m['id']}/trace",
                                       record_args={"material_id": m["id"]})
            if not isinstance(trace, dict):
                return {"text": "追溯查询失败。", "tools": self.tools}
            logs = (trace.get("stock_logs") or [])[:6]
            return {"text": f"「{m['name']}」追溯摘要：\n"
                    f"· {len(trace.get('batches') or [])} 个批次，"
                    f"{len(trace.get('certificates') or [])} 份证书\n最近流水：\n" +
                    "\n".join(
                        f"· {str(l.get('created_at') or '')[:10]} "
                        f"{l.get('change_type_name') or l.get('change_type') or ''} "
                        f"{_num(l.get('quantity'))}{l.get('quantity_unit') or ''}"
                        f"（{l.get('handled_by') or l.get('operator') or ''}）"
                        for l in logs),
                    "tools": self.tools}

        # 6) 领用（写操作 → confirm）
        if OUT_RE.search(t):
            m = self._pick_material(await self._materials(), t)
            if not m:
                return {"text": "没有找到对应物质，请说明物质名称或编号。", "tools": self.tools}
            qm = re.search(r"(\d+)\s*瓶", t)
            qty = int(qm.group(1)) if qm else 1
            _, stock = await self._api("get_stock", "/api/stock",
                                       {"keyword": m["name"]},
                                       record_args={"keyword": m["name"]})
            stock = stock if isinstance(stock, list) else []
            if stock and all(s.get("tracking_mode") == "container" for s in stock):
                return {"text": f"「{m['name']}」按容器（单瓶余量）管理，"
                        "请在「容器」页操作或告诉我容器编号。", "tools": self.tools}
            usable = [s for s in stock
                      if (s.get("quantity") or 0) > 0
                      and (s.get("days_to_expiry") or 0) > 0
                      and s.get("quantity_status") == "confirmed"
                      and s.get("verification_status") == "verified"]
            usable.sort(key=lambda s: s.get("days_to_expiry") or 10**9)
            if not usable:
                return {"text": f"「{m['name']}」当前没有可用批次（可能过期或未核验）。",
                        "tools": self.tools}
            target = usable[0]
            return {
                "text": f"推荐批次：{target['batch_no']}"
                        f"（FEFO：{target['days_to_expiry']} 天后到期，"
                        f"库存 {target['quantity']} 瓶）。\n\n"
                        f"确认领用 {qty} 瓶吗？回复「确认」即可执行出库。",
                "tools": self.tools,
                "confirm": {"action": "stock_out", "batch_id": target["batch_id"],
                            "quantity": qty, "material_name": m["name"],
                            "batch_no": target["batch_no"]},
            }

        # 7) 设备状态
        if re.search(r"设备|校准|检定装置", t):
            _, devices = await self._api("get_device_status", "/api/devices",
                                         record_args={})
            devices = devices if isinstance(devices, list) else []
            from ..clock import today as _today
            today_s = _today().isoformat()
            lines = []
            for d in devices:
                nvd = d.get("next_verification_date")
                if not nvd:
                    st = "⚠️ 校准日期待补录"
                elif str(nvd) < today_s:
                    st = f"❌ 校准已过期（{nvd}）"
                else:
                    st = f"✅ 有效至 {nvd}"
                lines.append(f"· {d.get('name')}：{st}")
            return {"text": "设备校准状态：\n" + "\n".join(lines), "tools": self.tools}

        # 8) 批次/效期（兜底：更特异的意图已在上面返回）
        if re.search(r"GBW\(E\)\s*\d+|批次|效期|有效期", t):
            m = self._pick_material(await self._materials(), t)
            if m:
                self.tools.append({"name": "search_materials",
                                   "args": {"keyword": m.get("code") or m["name"]},
                                   "ok": True, "result": {"count": 1}})
                _, bs = await self._api("get_batches", "/api/batches",
                                        {"material_id": m["id"]},
                                        record_args={"material_id": m["id"]})
                bs = bs if isinstance(bs, list) else []
                from ..clock import today as _today
                today_s = _today().isoformat()
                lines = []
                for b in bs:
                    exp = b.get("expiry_date")
                    if not exp:
                        tag = "（不可领用）"
                    elif str(exp) < today_s:
                        tag = "（已过期 ❌）"
                    else:
                        tag = ""
                    lines.append(f"· 批次 {b.get('batch_no')}："
                                 f"有效期至 {exp or '待补录'}{tag}")
                return {"text": f"「{m['name']}」（{m.get('code')}）共 {len(bs)} 个批次：\n" +
                        "\n".join(lines), "tools": self.tools}

        return {"text": "我可以查询：库存、批次效期、任务可行性、采购建议、预警、"
                "设备状态、追溯记录，\n也可以帮你发起领用（会先向你确认）。换个问法试试？",
                "tools": self.tools}


# ------------------------------------------------------------ LLM 引擎
def _trim_history(messages: list) -> list[dict]:
    """只保留最近 MAX_HISTORY_MESSAGES 条 user/assistant 消息，且不从 assistant 开头。"""
    history = [{"role": m.get("role", "user"), "content": m.get("content", "")}
               for m in messages if m.get("role") in ("user", "assistant")]
    history = history[-MAX_HISTORY_MESSAGES:]
    while history and history[0]["role"] == "assistant":
        history = history[1:]
    return history


# 上下文指代词：用于判断 search_documents 关键词是否允许沿用上轮
_REF_WORDS = ("刚才", "那份", "这份", "上一份", "前面", "上述", "该文档", "继续")


def _validate_keyword(keyword: Any, history: list[dict]) -> str:
    """search_documents 关键词兜底：无效或指代不明时改用当前问题检索。"""
    current = (history[-1].get("content") if history else "") or ""
    if not isinstance(keyword, str) or not keyword.strip():
        return current.strip()
    keyword = keyword.strip()
    if keyword in current:
        return keyword
    if any(w in current for w in _REF_WORDS):
        for m in history[:-1]:
            if m.get("role") == "user" and keyword in (m.get("content") or ""):
                return keyword
    return current.strip()


async def _llm_chat(messages: list, ex: AgentExecutor) -> Optional[dict]:
    """OpenAI 兼容 Function Calling；未配置或调用失败返回 None（走规则引擎）。"""
    base, key, model = (settings.agent_llm_base_url,
                        settings.agent_llm_api_key,
                        settings.agent_llm_model)
    if not (base and key and model):
        return None
    tools_def = _load_tools()
    if not tools_def:
        return None

    history = _trim_history(messages)
    llm_msgs = [{"role": "system", "content": SYSTEM_PROMPT}] + history

    collected: list[dict] = []
    confirm: Optional[dict] = None
    tool_cache: dict = {}  # 本轮已执行工具结果缓存，避免模型重复调用
    tool_count = 0

    try:
        async with httpx.AsyncClient(timeout=settings.agent_llm_timeout) as client:
            while True:
                r = await client.post(
                    f"{base}/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={"model": model, "messages": llm_msgs, "tools": tools_def,
                          "tool_choice": "auto", "temperature": 0.2})
                if r.status_code != 200:
                    return None
                msg = r.json()["choices"][0]["message"]
                calls = msg.get("tool_calls") or []
                if not calls:
                    return {"text": msg.get("content") or "（Agent 无响应）",
                            "tools": collected, "confirm": confirm}
                llm_msgs.append(msg)
                for tc in calls:
                    if tool_count >= MAX_TOOL_CALLS:
                        return {"text": "已达到工具调用次数上限，请尝试简化问题。",
                                "tools": collected, "confirm": confirm}
                    name = tc["function"]["name"]
                    try:
                        args = json.loads(tc["function"].get("arguments") or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    if name == "search_documents":
                        args["keyword"] = _validate_keyword(args.get("keyword"), history)
                    cache_key = (name, json.dumps(args, ensure_ascii=False,
                                                  sort_keys=True))
                    if cache_key in tool_cache:
                        ok_flag, result = tool_cache[cache_key]
                    else:
                        if name == "stock_out":
                            # 拦截写操作 → 前端确认流（补齐展示字段）
                            ok, stock = await ex.call("get_stock", {})
                            row = next((s for s in (stock if ok and isinstance(stock, list) else [])
                                        if s.get("batch_id") == args.get("batch_id")), {})
                            confirm = {"action": "stock_out",
                                       "batch_id": args.get("batch_id"),
                                       "quantity": args.get("quantity", 1),
                                       "material_name": row.get("material_name", ""),
                                       "batch_no": row.get("batch_no", "")}
                            result = {"deferred": "等待用户在前端确认后执行出库"}
                            ok_flag = True
                        elif name in WRITE_TOOLS:
                            result = {"error": "聊天页暂不支持该写操作，"
                                               "请引导用户在对应页面表单操作"}
                            ok_flag = False
                        else:
                            ok_flag, result = await ex.call(name, args)
                        tool_cache[cache_key] = (ok_flag, result)
                        collected.append({"name": name, "args": args,
                                          "ok": ok_flag, "result": result})
                    tool_count += 1
                    llm_msgs.append({
                        "role": "tool", "tool_call_id": tc.get("id", ""),
                        "content": json.dumps(result, ensure_ascii=False)[:6000]})
    except Exception:
        return None
    return None


# ------------------------------------------------------------ 入口
async def run_agent(messages: list, user_text: str,
                    base_url: str, auth_header: str) -> dict:
    """chat 接口主入口：优先 LLM 引擎，失败/未配置走规则引擎。"""
    ex = AgentExecutor(base_url, auth_header)
    llm = await _llm_chat(messages, ex)
    if llm is not None:
        return llm
    engine = RuleEngine(ex)
    return await engine.answer(user_text or
                               (messages[-1].get("content") if messages else ""))
