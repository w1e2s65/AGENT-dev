# 03 Agent 工具参数与返回字段（V2.1）

> 与 `01_Agent工具调用文档.md`（逐工具参数表）配套；本文件补充每个工具的主要返回字段口径
> 与组合调用链说明。返回结构以 `openapi.json` 的 schemas 为准（MaterialBrief/ProjectTaskBrief/
> PurchaseSuggestion 等）。

## 一、主要返回结构字段口径

| 工具 | 关键字段 | 口径说明 |
|---|---|---|
| get_project_task_brief | task_ready | true=全部必需物质 sufficient 且必需设备考核证书/校准/启用正常 |
| ↑ | materials[].status | 九种状态：sufficient / insufficient_stock / usage_not_configured / unit_mismatch / no_usable_batch / pending_count / all_expired / pending_verification / material_disabled |
| ↑ | required_quantity / available_quantity | = expected_usage×task_quantity / 同单位可用合计（不同单位不混加） |
| ↑ | allocation_plan[] | {container_id?, batch_id?, quantity, quantity_unit, note} 多容器/多批次取用方案 |
| ↑ | devices[].calibration_status | valid/expired/unknown（考核证书天数另见 assessment_cert_days） |
| ↑ | block_reasons / missing_required / summary | 中文原因/缺失清单/摘要（与结构化字段一致） |
| get_device_task_brief | device_cert_ok / calibration_status / task_ready | 装置考核证书与校准分开判断 |
| get_stock | quantity_status | pending_count=待盘点（未知，不得当 0）；confirmed=已确认 |
| get_containers | effective_expiry_date | min(批次有效期, 开瓶有效期) |
| get_purchase_suggestions | data_status | ok / insufficient_history / unknown_stock / pending_stock / no_need |
| ↑ | suggested_qty | 按包装向上取整；data_status≠ok 时为 0 且 reason 说明依据/限制 |
| get_expiry_alerts | days_to_expiry | 负数=已过期；7/30/60/90 分档另见 alert_event |
| stock_* | duplicate | true=同 request_id 重试，返回原始结果，未重复变更 |
| ↑ | before_quantity / after_quantity / quantity_unit | 变动前后数量与实际单位（留痕） |
| submit_certificate_extraction | status / validation_errors | pending 待确认；rejected=校验未过（错误列表） |

## 二、组合工具调用链（真实链路）

| 组合工具 | 调用链（参数传递） |
|---|---|
| get_device_status | `GET /api/devices/{device_id}` →（可选）`GET /api/devices/{device_id}/certificates` |
| 场景9 批次追溯 | `GET /api/batches?material_id=` 取批次 → `GET /api/certificates?batch_id=` → `GET /api/batches/{id}/trace` |
| 场景13 证书建档 | upload 返回 certificate_id → extraction(certificate_id, 识别JSON) → confirm(certificate_id, 管理员) |
| 场景1 任务准备 | login → `GET /api/projects/{id}/task-brief`（一次返回全部） |
| 场景6 领用 | search_materials → get_batches/get_stock →（用户确认）→ stock_out（request_id） |

## 三、工具定义 JSON 结构说明

`Agent工具定义.json` 每个元素：
```json
{
  "type": "function",
  "function": {"name": "...", "description": "...", "parameters": {"type":"object","properties":{...},"required":[...]}},
  "x-backend": {"method": "GET", "path": "/api/...", "write": false, "confirm": false, "roles": "...", "chain": []}
}
```
- `x-backend` 为后端补充元数据（Agent 运行时可忽略，联调排查用）。
- 写工具 `write=true` 且 `confirm=true`：框架必须先走“用户确认”环节。


## 四、V2.2 新增工具返回字段口径

| 工具 | 关键字段 | 口径 |
|---|---|---|
| get_material_components | current_certificate_components / historical_certificate_components | 按证书 is_current 区分；历史值不参与默认查询与任务判断；value_unit 注意 ng/µL 与 ng/mL |
| get_material_traceability | material.source_* / source_certificate / batches[].values_source[] | 原始证书 id/页码/表格/字段/哈希/提取方式/核验人 |
| get_batch_traceability | batch.source_* / values[] 溯源字段 | 逐条定值溯源 |
| get_certificate_integrity | exists/size/sha_match/pdf_magic_ok/status | status=ok/sha_mismatch/not_pdf/missing |
| get_data_quality_summary | summary.by_level/by_check | P0 严重/P1 风险/P2 完善/INFO 提示 |
