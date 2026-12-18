# -*- coding: utf-8 -*-
"""V2.2 交付包构建（D:\ChatGPT）：
01 前端组对接资料 / 02 Agent组对接资料 / 03 数据后端完整交付包_孙佳庆_V2.2 / 总包 + SHA256SUMS。

只读原始开发目录；排除敏感与无关内容；证书原件仅进 03 完整包并注明内部使用范围。
"""
import hashlib
import json
import os
import shutil
import zipfile
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
STAGE = Path(os.environ.get("STD_DELIVERY_DIR", r"D:\ChatGPT")) / "_stage"
COMMON = STAGE / "common"
OUT = Path(os.environ.get("STD_DELIVERY_DIR", r"D:\ChatGPT"))
OUT.mkdir(parents=True, exist_ok=True)

PKG_FE = OUT / "01_前端组对接资料"
PKG_AG = OUT / "02_Agent组对接资料"
PKG_BE = OUT / "03_数据后端完整交付包_孙佳庆_V2.2.2"
BASE_V21 = Path(r"D:\华为云码道复赛_后端交付_V2.1")

# ---------------------------------------------------------------- 01 前端包
if PKG_FE.exists():
    shutil.rmtree(PKG_FE)
shutil.copytree(BASE_V21 / "01_前端组对接资料", PKG_FE)
shutil.copy2(COMMON / "openapi.json", PKG_FE / "openapi.json")
shutil.copy2(COMMON / "Postman接口集合.json", PKG_FE / "Postman接口集合.json")
shutil.copy2(COMMON / "Postman本地演示环境.json", PKG_FE / "Postman本地演示环境.json")
shutil.copy2(SRC / "docs" / "比赛演示数据说明.md", PKG_FE / "05_比赛演示数据说明.md")

import subprocess, sys  # noqa: E402
subprocess.run([sys.executable, str(SRC / "scripts" / "gen_frontend_api_doc.py"),
                str(COMMON / "openapi.json"), str(PKG_FE / "01_前端API对接文档.md")],
               check=True)

fe_extra = """

## 九、V2.2 补充（前端）

1. 新增接口：数据质量 `GET /api/data-quality/summary`、`/issues?level=&check=&page=&page_size=`（管理员）；
   组分 `GET /api/materials/{id}/components`；溯源 `GET /api/materials/{id}/traceability`、
   `GET /api/batches/{id}/traceability`；证书版本 `GET /api/certificates/{id}/versions`；
   完整性 `GET /api/certificates/{id}/integrity`。
2. 展示变化：GBW(E)082064 `standard_value` 为 null（展示“双组分”，进入组分页看
   偶氮苯/马拉硫磷现行值与历史值）；130066 三个批次各 40 条定值（temperature/wavelength/condition_note 三维展示）；
   证书列表注意 `duplicate_of_id`/`is_current=0` 的历史副本行。
3. 核验状态新增 machine_extracted/source_checked/human_verified/conflict/incomplete/rejected
   （可用集合 = verified/human_verified/certificate_verified/source_checked；机器提取状态不得领用）。
4. 证书下载已兼容异常扩展名历史路径；所有示例见 openapi.json 与 Postman 集合。
"""
with open(PKG_FE / "00_前端必读.md", "a", encoding="utf-8") as f:
    f.write(fe_extra)

fe_page = """

### 28. 数据质量页（新增）
- 接口：`GET /api/data-quality/summary`、`GET /api/data-quality/issues?level=&check=&page=&page_size=`。
- 展示：P0/P1/P2/INFO 计数与问题清单（check/message/target）。角色：管理员；查询员禁用。

### 29. 多组分/溯源页（新增）
- 组分：`GET /api/materials/{id}/components`（现行/历史证书组分 + 批次定值）。
- 溯源：`GET /api/materials/{id}/traceability`、`GET /api/batches/{id}/traceability`
  （原始证书/页码/表格/提取方式/核验人）；证书版本 `GET /api/certificates/{id}/versions`。
"""
with open(PKG_FE / "02_前端页面与接口映射.md", "a", encoding="utf-8") as f:
    f.write(fe_page)

fe_cases = """

| 36 | 数据质量页 | GET /api/data-quality/summary、/issues | P0=0、P1=0（真实库），问题清单可筛选 |
| 37 | 组分页 | GET /api/materials/5/components | 现行2条+历史2条（ng/µL），历史不参与默认 |
| 38 | 溯源页 | GET /api/batches/29/traceability | 每条约 source_page/table/extraction_method |
| 39 | 证书完整性 | GET /api/certificates/44/integrity | exists/sha_match/pdf_magic_ok/status=ok |
| 40 | 机器提取拦截 | 对 machine_extracted 批次领用 | 400 “未完成核验” |
"""
with open(PKG_FE / "03_前端联调测试用例.md", "a", encoding="utf-8") as f:
    f.write(fe_cases)

fe_dict = """

## 五、V2.2 新增枚举

| 字段 | 取值 | 中文展示 |
|---|---|---|
| 核验状态 verification_status（扩展） | pending_verification / machine_extracted / source_checked / human_verified / conflict / incomplete / rejected | 待核验 / 机器提取(黄) / 已对照原件(绿) / 人工确认(绿) / 冲突(红) / 资料不完整(灰) / 核验不通过(灰) |
| 数据质量级别 | P0 / P1 / P2 / INFO | 严重(红) / 风险(橙) / 需完善(黄) / 提示(灰) |
| 证书版本 is_current | 1 / 0 | 现行 / 历史（历史值不参与默认查询与任务判断） |
| 提取方式 extraction_method | pdftotext / ocr(rapidocr) / manual | 文本层 / OCR机器 / 人工 |
| 溯源类型 source_type | certificate / device_certificate / manual / demo | 标准物质证书 / 考核证书 / 人工录入 / 演示 |

> 082064 展示：standard_value=null → “双组分”，组分页显示 偶氮苯10.0 ng/µL、马拉硫磷10.1 ng/µL（现行）。
"""
with open(PKG_FE / "04_前端字段字典.md", "a", encoding="utf-8") as f:
    f.write(fe_dict)

# ---------------------------------------------------------------- 02 Agent 包
if PKG_AG.exists():
    shutil.rmtree(PKG_AG)
shutil.copytree(BASE_V21 / "02_Agent组对接资料", PKG_AG)
shutil.copy2(COMMON / "openapi.json", PKG_AG / "openapi.json")
shutil.copy2(COMMON / "Agent工具定义.json", PKG_AG / "Agent工具定义.json")
shutil.copy2(SRC / "docs" / "比赛演示数据说明.md", PKG_AG / "07_比赛演示数据说明.md")

# 重新生成 01/03 工具文档（25 个工具）
tools = json.loads((COMMON / "Agent工具定义.json").read_text(encoding="utf-8"))
KEY_FIELDS = {
    "search_materials": "id/code/name/standard_value/value_unit/verification_status/status",
    "get_material_detail": "全部档案字段 + verification_status/data_source",
    "get_batches": "id/batch_no/certification_date/expiry_date/status/verification_status",
    "get_stock": "quantity/quantity_status(pending_count=未知)/tracking_mode/days_to_expiry",
    "get_containers": "remaining_quantity/quantity_unit/status/effective_expiry_date",
    "get_project_task_brief": "task_ready/materials[].status/required_quantity/available_quantity/allocation_plan/recommended_batch_id/block_reasons/summary",
    "get_device_task_brief": "device_cert_ok/calibration_status/task_ready/block_reasons",
    "get_expiry_alerts": "batch_id/material_name/batch_no/expiry_date/days_to_expiry(负数=过期)",
    "get_low_stock_alerts": "quantity/min_quantity（仅已盘点确认的有效库存）",
    "get_purchase_suggestions": "data_status/daily_avg/usable_stock/suggested_qty/reason/risk_level",
    "get_consumption_stats": "month/in_qty/out_qty/scrap_qty",
    "get_material_trace": "material/batches/certificates/stock_logs/containers/projects/audit",
    "get_certificates": "id/batch_no/file_path/file_sha256/verification_status",
    "get_device_status": "cert_valid_to(考核证书)/next_verification_date(校准) 分开",
    "stock_in": "ok/log_id/quantity_after/duplicate/actor/handled_by",
    "stock_out": "同 stock_in",
    "stock_consume": "quantity_after/before_quantity/quantity_unit/duplicate",
    "submit_certificate_extraction": "status(pending)/validation_errors",
    "confirm_certificate": "ok/material_id/batch_id/stock_status(pending_count)",
    "get_alert_summary": "summary(by_type/by_severity)/top_critical/top_warnings/suggestion",
    "get_material_components": "current_certificate_components/historical_certificate_components/batch_values/note",
    "get_material_traceability": "material.source_* / source_certificate / batches[].values_source(页码/表格/提取方式/核验人)",
    "get_batch_traceability": "batch.source_* / source_certificate / values[]的source_page/source_table/extraction_method",
    "get_certificate_integrity": "exists/size/sha_match/pdf_magic_ok/status",
    "get_data_quality_summary": "summary.total/by_level(P0/P1/P2/INFO)/by_check",
}
L = ["# 01 Agent 工具调用文档（V2.2，25 个工具）", "",
     "> 全部对应真实后端接口；Function Calling 定义见 `Agent工具定义.json`。",
     "> 写库存工具必须带 request_id；写操作先用户确认；数据一律以后端返回为准。", ""]
for t in tools:
    f = t["function"]
    x = t["x-backend"]
    L.append(f"## {f['name']} — {f['description'].split('：', 1)[0]}")
    L.append("")
    L.append(f"- **后端接口**：`{x['method']} {x['path']}`")
    L.append(f"- **是否写操作**：{'是' if x['write'] else '否'}")
    L.append(f"- **是否需用户确认**：{'是' if x['confirm'] else '否'}")
    L.append(f"- **权限**：{x.get('roles') or '登录即可'}")
    L.append(f"- **关键返回字段**：{KEY_FIELDS.get(f['name'], '—')}")
    props = f["parameters"]["properties"]
    if props:
        L.append("")
        L.append("| 参数 | 类型 | 必填 | 说明 |")
        L.append("|---|---|---|---|")
        for k, v in props.items():
            req = k in f["parameters"]["required"]
            L.append(f"| {k} | {v['type']} | {'是' if req else '否'} | {v['description']} |")
    L.append("")
    L.append("**输入示例**：")
    L.append("```json")
    example = {}
    for k, v in props.items():
        if v["type"] == "integer":
            example[k] = 1
        elif v["type"] == "number":
            example[k] = "5"
        elif v["type"] == "object":
            example[k] = {}
        elif v["type"] == "array":
            example[k] = []
        else:
            example[k] = "示例值"
    L.append(json.dumps(example, ensure_ascii=False))
    L.append("```")
    L.append("")
(PKG_AG / "01_Agent工具调用文档.md").write_text("\n".join(L), encoding="utf-8")

ag03 = (BASE_V21 / "02_Agent组对接资料" / "03_Agent工具参数与返回字段.md").read_text(encoding="utf-8")
ag03 += """

## 四、V2.2 新增工具返回字段口径

| 工具 | 关键字段 | 口径 |
|---|---|---|
| get_material_components | current_certificate_components / historical_certificate_components | 按证书 is_current 区分；历史值不参与默认查询与任务判断；value_unit 注意 ng/µL 与 ng/mL |
| get_material_traceability | material.source_* / source_certificate / batches[].values_source[] | 原始证书 id/页码/表格/字段/哈希/提取方式/核验人 |
| get_batch_traceability | batch.source_* / values[] 溯源字段 | 逐条定值溯源 |
| get_certificate_integrity | exists/size/sha_match/pdf_magic_ok/status | status=ok/sha_mismatch/not_pdf/missing |
| get_data_quality_summary | summary.by_level/by_check | P0 严重/P1 风险/P2 完善/INFO 提示 |
"""
(PKG_AG / "03_Agent工具参数与返回字段.md").write_text(ag03, encoding="utf-8")

ag05 = (BASE_V21 / "02_Agent组对接资料" / "05_Agent业务规则与约束.md").read_text(encoding="utf-8")
ag05 += """

## V2.2 增补规则

16. 多组分物质（如 GBW(E)082064）不得引用单一 standard_value：使用 get_material_components
    区分组分与现行/历史证书版本；历史值不得当作当前值回答。
17. 考核证书中的参考浓度不冒充具体采购批次的认证值；回答时说明数据来源与核验状态。
18. 溯源类问题使用 traceability 接口（原始证书/页码/表格/提取方式/核验人），
    核验状态 machine_extracted 的数据必须说明“机器提取，待人工复核”。
19. 证书附件问题使用 get_certificate_integrity；文件缺失/哈希不一致必须报告，不得臆断“存在”。
20. 数据质量结论只引用 get_data_quality_summary 的返回，不得自行断言“数据完全正确”。
"""
(PKG_AG / "05_Agent业务规则与约束.md").write_text(ag05, encoding="utf-8")

ag06 = (BASE_V21 / "02_Agent组对接资料" / "06_证书识别与后端对接.md").read_text(encoding="utf-8")
ag06 += """

## 五、V2.2 增补：识别结果溯源字段

提交 extraction 后，人工确认时后端为批次定值保存来源追溯（certificate.id/页码/表格/提取方式）。
Agent 组无需额外传溯源字段；但识别 JSON 的 values 建议附带 `source_page`（定值所在页）、
`source_table`（表号）便于人工复核（可放入 meta 或每条的扩展键，后端仅存草稿）。
"""
(PKG_AG / "06_证书识别与后端对接.md").write_text(ag06, encoding="utf-8")

# Agent 调用示例：追加 components/traceability 示例
example_extra = """

# ---- V2.2 新增：组分与溯源示例 ----
def demo_v22(c: StdClient):
    # 多组分物质
    comp = c.get("/api/materials/5/components")
    print("082064 组分（现行）：",
          [(x["component"], x["standard_value"], x["value_unit"])
           for x in comp["current_certificate_components"]])
    print("082064 组分（历史）：",
          [(x["component"], x["standard_value"], x["value_unit"])
           for x in comp["historical_certificate_components"]])
    # 批次溯源（130066/22052 的 40 条定值，含页码/表格/提取方式）
    trace = c.get("/api/batches/29/traceability")
    v0 = trace["values"][0]
    print("22052 首条定值溯源：", v0["wavelength"], v0["temperature"],
          v0["condition_note"], v0["source_table"], v0["extraction_method"])
    # 证书完整性
    integ = c.get("/api/certificates/44/integrity")
    print("250630 证书完整性：", integ["status"], integ["size"], integ["sha_match"])
"""
with open(PKG_AG / "Agent调用示例.py", "a", encoding="utf-8") as f:
    f.write(example_extra)

print("前端/Agent 包已更新")
