# -*- coding: utf-8 -*-
"""交付物生成器（v2.1）：openapi.json / Postman 集合与环境 / Agent 工具定义 /
Agent 调用示例 / 数据库 ER 图（Mermaid + HTML + SVG）。

所有内容从真实 FastAPI 实例与真实模型生成，不编造接口。
用法：python scripts/gen_delivery_artifacts.py <输出目录>
"""
import json
import os
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))
os.environ.setdefault("STD_ENV", "test")

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else str(PROJ / "delivery"))
OUT.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- 1. openapi.json
from app.main import app  # noqa: E402

openapi = app.openapi()
openapi["info"]["title"] = "标准物质智能台账系统 - 数据后端（V2.2.2）"
openapi["info"]["description"] = ("标准物质智能台账系统数据后端接口（杭州市质量计量科学研究院）。"
                                  "真实环境 http://127.0.0.1:8000，演示环境 http://127.0.0.1:8002。"
                                  "鉴权开启时除 /api/auth/login、/api/health 外均需 Bearer 令牌。")
(OUT / "openapi.json").write_text(json.dumps(openapi, ensure_ascii=False, indent=2), encoding="utf-8")
print("openapi.json:", len(openapi["paths"]), "个路径")

# ---------------------------------------------------------------- 2. Postman 集合 v2.1
BODY_EXAMPLES = {
    "/api/auth/login": {"username": "xiaowang", "password": "op123"},
    "/api/materials": {"code": "GBW(E) 130103", "name": "无水乙醇中甲基对硫磷",
                       "standard_value": "10.3", "value_unit": "ng/µL",
                       "verification_status": "certificate_verified", "data_source": "manual"},
    "/api/batches": {"material_id": 1, "batch_no": "2506", "certification_date": "2025-04-04",
                     "expiry_date": "2027-04-03", "verification_status": "certificate_verified"},
    "/api/batches/{batch_id}/values": {"component": "组分", "standard_value": "1.00e-7",
                                       "value_unit": "g/mL", "uncertainty": "4", "coverage_factor": "k=2"},
    "/api/stock/in": {"batch_id": "{{batch_id}}", "quantity": 3, "handled_by": "王小明",
                      "purpose": "采购到货", "request_id": "{{request_id}}"},
    "/api/stock/out": {"batch_id": "{{batch_id}}", "quantity": 1, "handled_by": "王小明",
                       "purpose": "检定领用", "task": "某公司气相色谱仪检定", "request_id": "{{request_id}}"},
    "/api/stock/consume": {"container_id": "{{container_id}}", "quantity": "5",
                           "purpose": "检定使用", "task": "某公司液相色谱仪检定",
                           "request_id": "{{request_id}}"},
    "/api/stock/check": {"batch_id": "{{batch_id}}", "counted_quantity": 10,
                         "min_quantity": 2, "reason": "实际盘点"},
    "/api/stock/scrap": {"batch_id": "{{batch_id}}", "quantity": 1, "reason": "破损报废"},
    "/api/stock/adjust": {"batch_id": "{{batch_id}}", "new_quantity": 9, "reason": "盘点差异调整"},
    "/api/stock/convert-to-containers": {"batch_id": "{{batch_id}}", "reason": "整瓶转容器",
                                         "capacity_per_container": "100", "quantity_unit": "mL"},
    "/api/containers": {"batch_id": "{{batch_id}}", "container_code": "C-001",
                        "initial_quantity": "100", "quantity_unit": "mL", "status": 1},
    "/api/containers/{container_id}/open": {"reason": "检定开瓶", "opened_shelf_life_days": 30},
    "/api/projects": {"code": "JJG 700-2016", "name": "气相色谱仪检定",
                      "verification_status": "verified"},
    "/api/projects/{project_id}/materials": {"material_id": "{{material_id}}",
                                             "requirement_type": "required",
                                             "expected_usage": "1", "usage_unit": "瓶",
                                             "verification_status": "confirmed"},
    "/api/projects/{project_id}/devices": {"device_id": "{{device_id}}",
                                           "relation_role": "measurement_standard",
                                           "requirement_type": "required",
                                           "verification_status": "confirmed"},
    "/api/devices": {"name": "气相色谱仪检定装置", "device_type": "measurement_standard",
                     "metrology_code": "46116907"},
    "/api/certificates/{certificate_id}/extraction": {
        "material": {"code": "GBW(E) 130406", "name": "甲醇中胆固醇溶液标准物质",
                     "producer": "中国计量科学研究院", "category": "国家二级"},
        "batch": {"batch_no": "250630", "certification_date": "2025-06-30",
                  "expiry_date": "2027-06-29"},
        "certificate": {"cert_version": "2.0"},
        "values": [{"standard_value": "5.00", "value_unit": "µg/mL",
                    "uncertainty": "5", "coverage_factor": "k=2"}],
        "meta": {"pack_spec": "2mL/瓶", "storage_condition": "冷藏、避光"},
    },
    "/api/users": {"username": "newop", "password": "change-me-123", "real_name": "新操作员",
                   "role": 2},
    "/api/users/{user_id}/reset-password": {"new_password": "change-me-456"},
    "/api/purchase/in-transit": {"material_id": "{{material_id}}", "quantity": "10",
                                 "quantity_unit": "瓶", "expected_date": "2027-01-15"},
}

TAG_ORDER = ["系统", "登录", "用户管理", "标准物质", "批次", "库存", "容器", "证书档案",
             "检定项目", "仪器", "预警", "采购建议", "统计", "审计"]


def build_postman() -> dict:
    items_by_tag: dict[str, list] = {}
    for path, spec in openapi["paths"].items():
        for method, op in spec.items():
            if method not in ("get", "post", "put", "delete"):
                continue
            tag = (op.get("tags") or ["其他"])[0]
            pm_url = "{{base_url}}" + path.replace("{", ":").replace("}", "")
            item = {
                "name": f"[{method.upper()}] {op.get('summary', path)}",
                "request": {
                    "method": method.upper(),
                    "header": [{"key": "Authorization", "value": "Bearer {{token}}",
                                "type": "text"}],
                    "url": {"raw": pm_url, "host": ["{{base_url}}"],
                            "path": [p.replace("{", ":").replace("}", "")
                                     for p in path.strip("/").split("/")],
                            "variable": [{"key": p.strip("{}"), "value": "1"}
                                         for p in path.split("/") if p.startswith("{")],
                            "query": []},
                    "description": op.get("description") or op.get("summary", ""),
                },
            }
            for p in op.get("parameters", []):
                if p["in"] == "query":
                    item["request"]["url"]["query"].append(
                        {"key": p["name"], "value": "", "description": p.get("description", "")})
                elif p["in"] == "header":
                    pass
            if "requestBody" in op:
                ex = BODY_EXAMPLES.get(path, {})
                item["request"]["body"] = {
                    "mode": "raw",
                    "raw": json.dumps(ex, ensure_ascii=False, indent=2),
                    "options": {"raw": {"language": "json"}},
                }
            items_by_tag.setdefault(tag, []).append(item)

    collection = {
        "info": {
            "name": "标准物质智能台账系统 - 数据后端接口（V2.1）",
            "description": ("真实环境 base_url=http://127.0.0.1:8000；演示环境 base_url=http://127.0.0.1:8002。"
                            "鉴权：POST /api/auth/login 后自动保存 token 到集合变量。"
                            "写库存操作使用 request_id 幂等：同键同参重试返回 duplicate:true，同键不同参数返回 409。"),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{token}}", "type": "string"}]},
        "variable": [
            {"key": "base_url", "value": "http://127.0.0.1:8000"},
            {"key": "token", "value": ""},
        ],
        "event": [{
            "listen": "prerequest",
            "script": {"type": "text/javascript",
                       "exec": ["pm.request.headers.upsert({key:'Authorization', value:'Bearer '+pm.collectionVariables.get('token')});"]},
        }],
        "item": [],
    }
    for tag in TAG_ORDER:
        if tag in items_by_tag:
            collection["item"].append({"name": tag, "item": items_by_tag.pop(tag)})
    for tag, its in items_by_tag.items():
        collection["item"].append({"name": tag, "item": its})
    # 登录请求放最前并自动保存 token
    login_item = None
    for grp in collection["item"]:
        for it in grp["item"]:
            if "/api/auth/login" in it["request"]["url"]["raw"]:
                login_item = it
    if login_item is not None:
        login_item["event"] = [{
            "listen": "test",
            "script": {"type": "text/javascript", "exec": [
                "var j = pm.response.json();",
                "if (j && j.token) { pm.collectionVariables.set('token', j.token);"
                " console.log('已保存 token，有效期12小时'); }"]},
        }]
        login_group = {"name": "0-登录（先执行）", "item": [login_item]}
        collection["item"].insert(0, login_group)
        for grp in collection["item"][1:]:
            for it in grp["item"]:
                if it is login_item:
                    grp["item"].remove(it)
    return collection


collection = build_postman()
(OUT / "Postman接口集合.json").write_text(
    json.dumps(collection, ensure_ascii=False, indent=2), encoding="utf-8")

env = {
    "id": "stdmaterial-v21-env",
    "name": "标准物质台账-本地演示环境",
    "values": [
        {"key": "base_url", "value": "http://127.0.0.1:8002", "enabled": True, "type": "default"},
        {"key": "token", "value": "", "enabled": True, "type": "default"},
        {"key": "material_id", "value": "1", "enabled": True, "type": "default"},
        {"key": "batch_id", "value": "1", "enabled": True, "type": "default"},
        {"key": "container_id", "value": "1", "enabled": True, "type": "default"},
        {"key": "project_id", "value": "1", "enabled": True, "type": "default"},
        {"key": "device_id", "value": "1", "enabled": True, "type": "default"},
        {"key": "request_id", "value": "{{$guid}}", "enabled": True, "type": "default"},
    ],
    "_postman_variable_scope": "environment",
}
(OUT / "Postman本地演示环境.json").write_text(
    json.dumps(env, ensure_ascii=False, indent=2), encoding="utf-8")
print("Postman 集合与环境已生成")

# ---------------------------------------------------------------- 3. Agent 工具定义
TOOLS = [
    dict(name="search_materials", cn="查询标准物质", method="GET",
         path="/api/materials", write=False, confirm=False,
         params={"keyword": {"type": "string", "required": False, "desc": "编号/名称/CAS 模糊搜索"},
                 "status": {"type": "integer", "required": False, "desc": "0全部/1在用/2停用"}},
         intent="按编号或名称查找标准物质档案", chain=[]),
    dict(name="get_material_detail", cn="查询物质详细档案", method="GET",
         path="/api/materials/{material_id}", write=False, confirm=False,
         params={"material_id": {"type": "integer", "required": True, "desc": "标准物质id"}},
         intent="查看某标准物质的完整档案（编号/标准值/单位/不确定度/核验状态等）", chain=[]),
    dict(name="get_batches", cn="查询物质批次", method="GET",
         path="/api/batches", write=False, confirm=False,
         params={"material_id": {"type": "integer", "required": False, "desc": "按物质过滤，0=全部"},
                 "keyword": {"type": "string", "required": False, "desc": "按批次号搜索"}},
         intent="查询某物质的全部批次及效期/核验状态", chain=[]),
    dict(name="get_stock", cn="查询有效库存", method="GET",
         path="/api/stock", write=False, confirm=False,
         params={"keyword": {"type": "string", "required": False, "desc": "按编号/名称搜索"}},
         intent="查询批次维度库存、效期天数、盘点状态（注意 quantity_status=pending_count 表示未知）",
         chain=[]),
    dict(name="get_containers", cn="查询单瓶余量", method="GET",
         path="/api/containers", write=False, confirm=False,
         params={"batch_id": {"type": "integer", "required": False, "desc": "按批次过滤"},
                 "status": {"type": "integer", "required": False, "desc": "容器状态"},
                 "keyword": {"type": "string", "required": False, "desc": "容器编号/物质名搜索"}},
         intent="查询开瓶余量、开瓶有效期与实际使用截止日期", chain=[]),
    dict(name="get_project_task_brief", cn="查询检定项目任务准备情况", method="GET",
         path="/api/projects/{project_id}/task-brief", write=False, confirm=False,
         params={"project_id": {"type": "integer", "required": True, "desc": "检定项目id"},
                 "planned_date": {"type": "string", "required": False, "desc": "计划日期 YYYY-MM-DD"},
                 "task_quantity": {"type": "integer", "required": False, "desc": "任务数量"}},
         intent="检定任务前一次查询：所需物质/批次/推荐/设备/能否开展",
         chain=[]),
    dict(name="get_device_task_brief", cn="查询设备配套物质及可用状态", method="GET",
         path="/api/devices/{device_id}/task-brief", write=False, confirm=False,
         params={"device_id": {"type": "integer", "required": True, "desc": "设备id"},
                 "planned_date": {"type": "string", "required": False, "desc": "计划日期"},
                 "task_quantity": {"type": "integer", "required": False, "desc": "任务数量"}},
         intent="按检定装置查询配套标准物质与装置证书/校准状态", chain=[]),
    dict(name="get_expiry_alerts", cn="查询临期过期物质", method="GET",
         path="/api/alerts/expiry", write=False, confirm=False,
         params={"days": {"type": "integer", "required": False, "desc": "预警窗口天数，默认90"}},
         intent="查询已过期与 N 天内到期的批次", chain=[]),
    dict(name="get_low_stock_alerts", cn="查询低库存物质", method="GET",
         path="/api/alerts/stock", write=False, confirm=False,
         params={}, intent="查询低于库存下限的批次（仅已盘点确认的有效库存参与）", chain=[]),
    dict(name="get_purchase_suggestions", cn="获取采购建议", method="GET",
         path="/api/purchase/suggestions", write=False, confirm=False,
         params={"material_id": {"type": "integer", "required": False, "desc": "按物质过滤，0=全部"},
                 "window_days": {"type": "integer", "required": False, "desc": "统计窗口天数"},
                 "lead_days": {"type": "integer", "required": False, "desc": "采购提前期天数"},
                 "safety_days": {"type": "integer", "required": False, "desc": "安全库存天数"}},
         intent="根据真实消耗生成可解释采购建议（无数据时明确返回数据不足）", chain=[]),
    dict(name="get_consumption_stats", cn="查询历史消耗", method="GET",
         path="/api/stats/consumption", write=False, confirm=False,
         params={"material_id": {"type": "integer", "required": False, "desc": "按物质过滤"},
                 "months": {"type": "integer", "required": False, "desc": "最近多少个月"}},
         intent="按月查询入库/领用/报废统计", chain=[]),
    dict(name="get_material_trace", cn="查询全生命周期", method="GET",
         path="/api/materials/{material_id}/trace", write=False, confirm=False,
         params={"material_id": {"type": "integer", "required": True, "desc": "标准物质id"}},
         intent="档案→证书→批次→入库→开瓶→使用→项目→操作人→调整→报废全链路追溯", chain=[]),
    dict(name="get_certificates", cn="查询证书档案", method="GET",
         path="/api/certificates", write=False, confirm=False,
         params={"batch_id": {"type": "integer", "required": False, "desc": "按批次过滤"},
                 "keyword": {"type": "string", "required": False, "desc": "编号/名称/文件名搜索"},
                 "verification_status": {"type": "string", "required": False, "desc": "核验状态"}},
         intent="查询证书原件登记、版本、SHA256、核验状态", chain=[]),
    dict(name="get_device_status", cn="查询设备状态", method="GET",
         path="/api/devices/{device_id}", write=False, confirm=False,
         params={"device_id": {"type": "integer", "required": True, "desc": "设备id"}},
         intent="查看设备档案：考核证书有效期与校准有效期（两者分开）",
         chain=["get_device_certificates"]),
    dict(name="stock_in", cn="库存入库", method="POST", path="/api/stock/in",
         write=True, confirm=True, roles="操作员及以上",
         params={"batch_id": {"type": "integer", "required": True, "desc": "批次id"},
                 "quantity": {"type": "integer", "required": True, "desc": "入库数量（瓶）"},
                 "handled_by": {"type": "string", "required": False, "desc": "实际经手人"},
                 "purpose": {"type": "string", "required": False, "desc": "用途"},
                 "request_id": {"type": "string", "required": False, "desc": "幂等ID（UUID，重试复用）"}},
         intent="登记采购到货入库；执行前必须与用户确认批次与数量", chain=[]),
    dict(name="stock_out", cn="库存领用", method="POST", path="/api/stock/out",
         write=True, confirm=True, roles="操作员及以上",
         params={"batch_id": {"type": "integer", "required": True, "desc": "批次id"},
                 "quantity": {"type": "integer", "required": True, "desc": "领用数量（瓶）"},
                 "purpose": {"type": "string", "required": False, "desc": "用途"},
                 "task": {"type": "string", "required": False, "desc": "关联检定任务"},
                 "request_id": {"type": "string", "required": False, "desc": "幂等ID"}},
         intent="整瓶领用；执行前必须与用户确认物质/批次/数量/任务，且不得重复扣减", chain=[]),
    dict(name="stock_consume", cn="实际使用量扣减", method="POST", path="/api/stock/consume",
         write=True, confirm=True, roles="操作员及以上",
         params={"container_id": {"type": "integer", "required": False, "desc": "容器id（开瓶余量扣减）"},
                 "batch_id": {"type": "integer", "required": False, "desc": "批次id（整瓶，与容器二选一）"},
                 "quantity": {"type": "number", "required": True, "desc": "使用量（>0 且≤余量）"},
                 "purpose": {"type": "string", "required": False, "desc": "用途"},
                 "task": {"type": "string", "required": False, "desc": "关联检定任务"},
                 "request_id": {"type": "string", "required": False, "desc": "幂等ID"}},
         intent="按 mL/g/mg 实际用量扣减容器余量", chain=[]),
    dict(name="submit_certificate_extraction", cn="提交AI证书识别结果", method="POST",
         path="/api/certificates/{certificate_id}/extraction", write=True, confirm=False,
         roles="操作员及以上",
         params={"certificate_id": {"type": "integer", "required": True, "desc": "上传后返回的证书id"},
                 "material": {"type": "object", "required": True, "desc": "物质信息(code/name/...)"},
                 "batch": {"type": "object", "required": True, "desc": "批次信息(batch_no/certification_date/expiry_date)"},
                 "certificate": {"type": "object", "required": False, "desc": "证书信息"},
                 "values": {"type": "array", "required": True, "desc": "定值记录列表"},
                 "meta": {"type": "object", "required": False, "desc": "包装/储存/使用说明"}},
         intent="把 AI 识别结果保存为待确认草稿（人工确认前不是正式档案）", chain=[]),
    dict(name="confirm_certificate", cn="确认证书建档", method="POST",
         path="/api/certificates/{certificate_id}/confirm", write=True, confirm=True,
         roles="管理员",
         params={"certificate_id": {"type": "integer", "required": True, "desc": "证书id"}},
         intent="管理员人工确认后正式建立物质/批次/定值/证书关联", chain=[]),
    dict(name="get_alert_summary", cn="查询预警汇总", method="GET",
         path="/api/alerts/overview", write=False, confirm=False,
         params={}, intent="一次获取预警总览（按类型/级别计数 + top 列表）", chain=[]),
    dict(name="get_material_components", cn="查询多组分物质的组分定值", method="GET",
         path="/api/materials/{material_id}/components", write=False, confirm=False,
         params={"material_id": {"type": "integer", "required": True, "desc": "标准物质id"}},
         intent="查询双组分/多组分物质的现行与历史证书组分定值及批次定值", chain=[]),
    dict(name="get_material_traceability", cn="查询物质数据来源追溯", method="GET",
         path="/api/materials/{material_id}/traceability", write=False, confirm=False,
         params={"material_id": {"type": "integer", "required": True, "desc": "标准物质id"}},
         intent="查询物质档案/批次/定值的原始证书、页码、表格、提取方式与核验状态", chain=[]),
    dict(name="get_batch_traceability", cn="查询批次数据来源追溯", method="GET",
         path="/api/batches/{batch_id}/traceability", write=False, confirm=False,
         params={"batch_id": {"type": "integer", "required": True, "desc": "批次id"}},
         intent="查询批次的原始证书与每条定值的页码/表格/提取方式", chain=[]),
    dict(name="get_certificate_integrity", cn="检查证书附件完整性", method="GET",
         path="/api/certificates/{certificate_id}/integrity", write=False, confirm=False,
         params={"certificate_id": {"type": "integer", "required": True, "desc": "证书id"}},
         intent="校验证书物理文件存在性、大小、SHA256 与 PDF 文件头", chain=[]),
    dict(name="get_data_quality_summary", cn="查询数据质量统计", method="GET",
         path="/api/data-quality/summary", write=False, confirm=False,
         params={}, intent="查询数据质量检查汇总（P0/P1/P2/INFO 计数）", chain=[],
         roles="管理员"),
]

tools = []
for t in TOOLS:
    props = {}
    required = []
    for k, v in t["params"].items():
        prop = {"type": v["type"], "description": v["desc"]}
        if v["type"] == "object":
            prop["type"] = "object"
            prop["additionalProperties"] = True
        props[k] = prop
        if v.get("required"):
            required.append(k)
    tools.append({
        "type": "function",
        "function": {
            "name": t["name"],
            "description": f"{t['cn']}：{t['intent']}。后端接口 {t['method']} {t['path']}。"
                           + ("【写操作，需用户确认】" if t["confirm"] else "【只读】"),
            "parameters": {
                "type": "object",
                "properties": props,
                "required": required,
            },
        },
        "x-backend": {"method": t["method"], "path": t["path"],
                      "write": t["write"], "confirm": t["confirm"],
                      "roles": t.get("roles"), "chain": t["chain"]},
    })
(OUT / "Agent工具定义.json").write_text(json.dumps(tools, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
print("Agent工具定义:", len(tools), "个")

# ---------------------------------------------------------------- 4. ER 图（Mermaid + HTML + SVG）
TABLES_ER = [
    ("material", "标准物质主表", ["code(编号)", "name(中文名)", "standard_value DECIMAL(24,12)", "value_unit", "rel_uncertainty", "verification_status", "data_source", "status"]),
    ("batch", "批次表", ["batch_no(字符串,保留前导零)", "certification_date", "expiry_date", "verification_status", "data_source", "status"]),
    ("batch_value", "批次定值表", ["component(组分)", "standard_value DECIMAL(24,12)", "value_unit", "uncertainty", "wavelength", "temperature", "coverage_factor", "value_key(唯一)"]),
    ("stock", "批次库存卡", ["quantity(瓶/容器缓存)", "min_quantity", "quantity_status(pending/confirmed)", "tracking_mode(bottle/container)", "location"]),
    ("container", "容器表", ["container_code", "initial_quantity", "remaining_quantity", "quantity_unit", "opened_at", "opened_expiry_date", "status(1-5)", "low_quantity"]),
    ("stock_log", "出入库流水(append-only)", ["change_type(1-6)", "quantity DECIMAL(24,12)", "quantity_unit", "before/after_quantity", "request_id(唯一)", "idempotency_key", "data_source"]),
    ("certificate", "标准物质证书表", ["cert_version", "file_path", "file_sha256", "verification_status", "is_current", "duplicate_of_id"]),
    ("certificate_extraction", "证书识别草稿", ["extracted_json", "validation_errors", "status(pending/confirmed/rejected)"]),
    ("device", "仪器/检定装置", ["device_type(主标准/配套)", "cert_valid_to(考核证书)", "next_verification_date(校准)", "model/manufacturer/serial_no", "status"]),
    ("device_certificate", "设备证书档案", ["cert_type(assessment/verification/calibration)", "valid_from/to", "is_current"]),
    ("device_material", "装置-物质关联", ["usage_note"]),
    ("project", "检定项目", ["code(规程号)", "name", "standard_code", "status"]),
    ("project_material", "项目-物质关联", ["requirement_type(required/optional)", "expected_usage", "usage_unit", "basis(依据)"]),
    ("project_device", "项目-设备关联", ["relation_role(主标准/配套)", "requirement_type", "basis"]),
    ("sys_user", "系统用户", ["username", "password_hash(PBKDF2)", "role(1/2/3)", "status"]),
    ("audit_log", "审计日志(append-only)", ["action", "target_type/id", "before/after_data", "reason", "request_id"]),
    ("alert_event", "预警事件", ["alert_type", "severity", "active_key(唯一去重)", "status(open/resolved)", "first/last_seen_at"]),
    ("system_setting", "系统配置", ["key", "value(JSON)"]),
    ("purchase_in_transit", "在途采购", ["quantity", "expected_date", "status"]),
    ("schema_migrations", "迁移版本", ["version", "checksum"]),
]
ER_EDGES = [
    ("material", "batch", "1:N"),
    ("batch", "batch_value", "1:N"),
    ("batch", "stock", "1:1"),
    ("batch", "container", "1:N"),
    ("batch", "stock_log", "1:N"),
    ("batch", "certificate", "1:N"),
    ("certificate", "certificate_extraction", "1:N"),
    ("device", "device_certificate", "1:N"),
    ("device", "device_material", "1:N"),
    ("material", "device_material", "1:N"),
    ("project", "project_material", "1:N"),
    ("material", "project_material", "1:N"),
    ("project", "project_device", "1:N"),
    ("device", "project_device", "1:N"),
    ("material", "purchase_in_transit", "1:N"),
]

def er_mermaid() -> str:
    lines = ["erDiagram"]
    for t, cn, cols in TABLES_ER:
        lines.append(f'    {t} {{')
        lines.append(f'        string id PK "主键"')
        for c in cols:
            col_name = c.split("(")[0].strip()
            col_type = ("(" + c.split("(", 1)[1] if "(" in c else "")
            lines.append(f'        string {col_name} "{c}"')
        lines.append("    }")
    for a, b, card in ER_EDGES:
        lines.append(f"    {a} ||--o{{ {b} : \"{card}\"")
    return "\n".join(lines)

(OUT / "数据库ER图.mmd").write_text(er_mermaid(), encoding="utf-8")

er_html = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>标准物质智能台账系统 - 数据库ER图(V2.1)</title>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
<style>body{font-family:'Microsoft YaHei',sans-serif;margin:16px;background:#f7f9fb}h1{font-size:20px}
#diagram{background:#fff;border:1px solid #e3e8ee;padding:12px;border-radius:8px}</style></head>
<body><h1>标准物质智能台账系统 数据库ER图（V2.1，20张表）</h1>
<p>外键关系见图中连线；完整字段说明见 docs/数据库表结构说明.md。</p>
<div class="mermaid">
__MERMAID__
</div>
<script>mermaid.initialize({startOnLoad:true, theme:'default'});</script>
</body></html>
""".replace("__MERMAID__", er_mermaid())
(OUT / "数据库ER图.html").write_text(er_html, encoding="utf-8")

# SVG 手工布局（分层网格 + 外键连线，供 PPT 引用）
import math  # noqa: E402

def build_er_svg() -> str:
    w, h = 240, 128
    cols_n, rows_n = 4, 5
    gx, gy = 260, 170
    pos = {}
    for i, (t, cn, cols) in enumerate(TABLES_ER):
        pos[t] = (60 + (i % cols_n) * gx, 60 + (i // cols_n) * gy)
    W = 60 + (cols_n - 1) * gx + w + 60
    H = 60 + (rows_n - 1) * gy + h + 60
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Microsoft YaHei, sans-serif">',
           '<rect width="100%" height="100%" fill="#f7f9fb"/>']
    for a, b, card in ER_EDGES:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        svg.append(f'<line x1="{x1+w//2}" y1="{y1+h}" x2="{x2+w//2}" y2="{y2}" stroke="#5a8cff" stroke-width="1.2" marker-end="url(#arrow)"/>')
    svg.append('<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#5a8cff"/></marker></defs>')
    for t, cn, cols in TABLES_ER:
        x, y = pos[t]
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff" stroke="#394b59" stroke-width="1.5"/>')
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="24" rx="6" fill="#394b59"/>')
        svg.append(f'<text x="{x+w//2}" y="{y+16}" fill="#fff" font-size="12" text-anchor="middle" font-weight="bold">{t}</text>')
        svg.append(f'<text x="{x+w//2}" y="{y+40}" fill="#0e6ba8" font-size="11" text-anchor="middle">{cn}</text>')
        shown = cols[:6]
        for j, c in enumerate(shown):
            svg.append(f'<text x="{x+10}" y="{y+56+j*12}" fill="#333" font-size="9">{c[:24]}</text>')
    svg.append(f'<text x="{W//2}" y="{H-10}" fill="#888" font-size="10" text-anchor="middle">标准物质智能台账系统 数据库ER图 V2.1（20表）—— 连线为外键关系</text>')
    svg.append("</svg>")
    return "\n".join(svg)

(OUT / "数据库ER图.svg").write_text(build_er_svg(), encoding="utf-8")
print("ER 图已生成（.mmd / .html / .svg）")
