# 01 Agent 工具调用文档（V2.2，25 个工具）

> 全部对应真实后端接口；Function Calling 定义见 `Agent工具定义.json`。
> 写库存工具必须带 request_id；写操作先用户确认；数据一律以后端返回为准。

## search_materials — 查询标准物质

- **后端接口**：`GET /api/materials`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：id/code/name/standard_value/value_unit/verification_status/status

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| keyword | string | 否 | 编号/名称/CAS 模糊搜索 |
| status | integer | 否 | 0全部/1在用/2停用 |

**输入示例**：
```json
{"keyword": "示例值", "status": 1}
```

## get_material_detail — 查询物质详细档案

- **后端接口**：`GET /api/materials/{material_id}`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：全部档案字段 + verification_status/data_source

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| material_id | integer | 是 | 标准物质id |

**输入示例**：
```json
{"material_id": 1}
```

## get_batches — 查询物质批次

- **后端接口**：`GET /api/batches`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：id/batch_no/certification_date/expiry_date/status/verification_status

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| material_id | integer | 否 | 按物质过滤，0=全部 |
| keyword | string | 否 | 按批次号搜索 |

**输入示例**：
```json
{"material_id": 1, "keyword": "示例值"}
```

## get_stock — 查询有效库存

- **后端接口**：`GET /api/stock`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：quantity/quantity_status(pending_count=未知)/tracking_mode/days_to_expiry

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| keyword | string | 否 | 按编号/名称搜索 |

**输入示例**：
```json
{"keyword": "示例值"}
```

## get_containers — 查询单瓶余量

- **后端接口**：`GET /api/containers`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：remaining_quantity/quantity_unit/status/effective_expiry_date

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | integer | 否 | 按批次过滤 |
| status | integer | 否 | 容器状态 |
| keyword | string | 否 | 容器编号/物质名搜索 |

**输入示例**：
```json
{"batch_id": 1, "status": 1, "keyword": "示例值"}
```

## get_project_task_brief — 查询检定项目任务准备情况

- **后端接口**：`GET /api/projects/{project_id}/task-brief`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：task_ready/materials[].status/required_quantity/available_quantity/allocation_plan/recommended_batch_id/block_reasons/summary

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| project_id | integer | 是 | 检定项目id |
| planned_date | string | 否 | 计划日期 YYYY-MM-DD |
| task_quantity | integer | 否 | 任务数量 |

**输入示例**：
```json
{"project_id": 1, "planned_date": "示例值", "task_quantity": 1}
```

## get_device_task_brief — 查询设备配套物质及可用状态

- **后端接口**：`GET /api/devices/{device_id}/task-brief`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：device_cert_ok/calibration_status/task_ready/block_reasons

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| device_id | integer | 是 | 设备id |
| planned_date | string | 否 | 计划日期 |
| task_quantity | integer | 否 | 任务数量 |

**输入示例**：
```json
{"device_id": 1, "planned_date": "示例值", "task_quantity": 1}
```

## get_expiry_alerts — 查询临期过期物质

- **后端接口**：`GET /api/alerts/expiry`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：batch_id/material_name/batch_no/expiry_date/days_to_expiry(负数=过期)

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| days | integer | 否 | 预警窗口天数，默认90 |

**输入示例**：
```json
{"days": 1}
```

## get_low_stock_alerts — 查询低库存物质

- **后端接口**：`GET /api/alerts/stock`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：quantity/min_quantity（仅已盘点确认的有效库存）

**输入示例**：
```json
{}
```

## get_purchase_suggestions — 获取采购建议

- **后端接口**：`GET /api/purchase/suggestions`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：data_status/daily_avg/usable_stock/suggested_qty/reason/risk_level

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| material_id | integer | 否 | 按物质过滤，0=全部 |
| window_days | integer | 否 | 统计窗口天数 |
| lead_days | integer | 否 | 采购提前期天数 |
| safety_days | integer | 否 | 安全库存天数 |

**输入示例**：
```json
{"material_id": 1, "window_days": 1, "lead_days": 1, "safety_days": 1}
```

## get_consumption_stats — 查询历史消耗

- **后端接口**：`GET /api/stats/consumption`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：month/in_qty/out_qty/scrap_qty

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| material_id | integer | 否 | 按物质过滤 |
| months | integer | 否 | 最近多少个月 |

**输入示例**：
```json
{"material_id": 1, "months": 1}
```

## get_material_trace — 查询全生命周期

- **后端接口**：`GET /api/materials/{material_id}/trace`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：material/batches/certificates/stock_logs/containers/projects/audit

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| material_id | integer | 是 | 标准物质id |

**输入示例**：
```json
{"material_id": 1}
```

## get_certificates — 查询证书档案

- **后端接口**：`GET /api/certificates`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：id/batch_no/file_path/file_sha256/verification_status

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | integer | 否 | 按批次过滤 |
| keyword | string | 否 | 编号/名称/文件名搜索 |
| verification_status | string | 否 | 核验状态 |

**输入示例**：
```json
{"batch_id": 1, "keyword": "示例值", "verification_status": "示例值"}
```

## get_device_status — 查询设备状态

- **后端接口**：`GET /api/devices/{device_id}`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：cert_valid_to(考核证书)/next_verification_date(校准) 分开

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| device_id | integer | 是 | 设备id |

**输入示例**：
```json
{"device_id": 1}
```

## stock_in — 库存入库

- **后端接口**：`POST /api/stock/in`
- **是否写操作**：是
- **是否需用户确认**：是
- **权限**：操作员及以上
- **关键返回字段**：ok/log_id/quantity_after/duplicate/actor/handled_by

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | integer | 是 | 批次id |
| quantity | integer | 是 | 入库数量（瓶） |
| handled_by | string | 否 | 实际经手人 |
| purpose | string | 否 | 用途 |
| request_id | string | 否 | 幂等ID（UUID，重试复用） |

**输入示例**：
```json
{"batch_id": 1, "quantity": 1, "handled_by": "示例值", "purpose": "示例值", "request_id": "示例值"}
```

## stock_out — 库存领用

- **后端接口**：`POST /api/stock/out`
- **是否写操作**：是
- **是否需用户确认**：是
- **权限**：操作员及以上
- **关键返回字段**：同 stock_in

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | integer | 是 | 批次id |
| quantity | integer | 是 | 领用数量（瓶） |
| purpose | string | 否 | 用途 |
| task | string | 否 | 关联检定任务 |
| request_id | string | 否 | 幂等ID |

**输入示例**：
```json
{"batch_id": 1, "quantity": 1, "purpose": "示例值", "task": "示例值", "request_id": "示例值"}
```

## stock_consume — 实际使用量扣减

- **后端接口**：`POST /api/stock/consume`
- **是否写操作**：是
- **是否需用户确认**：是
- **权限**：操作员及以上
- **关键返回字段**：quantity_after/before_quantity/quantity_unit/duplicate

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| container_id | integer | 否 | 容器id（开瓶余量扣减） |
| batch_id | integer | 否 | 批次id（整瓶，与容器二选一） |
| quantity | number | 是 | 使用量（>0 且≤余量） |
| purpose | string | 否 | 用途 |
| task | string | 否 | 关联检定任务 |
| request_id | string | 否 | 幂等ID |

**输入示例**：
```json
{"container_id": 1, "batch_id": 1, "quantity": "5", "purpose": "示例值", "task": "示例值", "request_id": "示例值"}
```

## submit_certificate_extraction — 提交AI证书识别结果

- **后端接口**：`POST /api/certificates/{certificate_id}/extraction`
- **是否写操作**：是
- **是否需用户确认**：否
- **权限**：操作员及以上
- **关键返回字段**：status(pending)/validation_errors

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| certificate_id | integer | 是 | 上传后返回的证书id |
| material | object | 是 | 物质信息(code/name/...) |
| batch | object | 是 | 批次信息(batch_no/certification_date/expiry_date) |
| certificate | object | 否 | 证书信息 |
| values | array | 是 | 定值记录列表 |
| meta | object | 否 | 包装/储存/使用说明 |

**输入示例**：
```json
{"certificate_id": 1, "material": {}, "batch": {}, "certificate": {}, "values": [], "meta": {}}
```

## confirm_certificate — 确认证书建档

- **后端接口**：`POST /api/certificates/{certificate_id}/confirm`
- **是否写操作**：是
- **是否需用户确认**：是
- **权限**：管理员
- **关键返回字段**：ok/material_id/batch_id/stock_status(pending_count)

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| certificate_id | integer | 是 | 证书id |

**输入示例**：
```json
{"certificate_id": 1}
```

## get_alert_summary — 查询预警汇总

- **后端接口**：`GET /api/alerts/overview`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：summary(by_type/by_severity)/top_critical/top_warnings/suggestion

**输入示例**：
```json
{}
```

## get_material_components — 查询多组分物质的组分定值

- **后端接口**：`GET /api/materials/{material_id}/components`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：current_certificate_components/historical_certificate_components/batch_values/note

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| material_id | integer | 是 | 标准物质id |

**输入示例**：
```json
{"material_id": 1}
```

## get_material_traceability — 查询物质数据来源追溯

- **后端接口**：`GET /api/materials/{material_id}/traceability`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：material.source_* / source_certificate / batches[].values_source(页码/表格/提取方式/核验人)

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| material_id | integer | 是 | 标准物质id |

**输入示例**：
```json
{"material_id": 1}
```

## get_batch_traceability — 查询批次数据来源追溯

- **后端接口**：`GET /api/batches/{batch_id}/traceability`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：batch.source_* / source_certificate / values[]的source_page/source_table/extraction_method

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| batch_id | integer | 是 | 批次id |

**输入示例**：
```json
{"batch_id": 1}
```

## get_certificate_integrity — 检查证书附件完整性

- **后端接口**：`GET /api/certificates/{certificate_id}/integrity`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：登录即可
- **关键返回字段**：exists/size/sha_match/pdf_magic_ok/status

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| certificate_id | integer | 是 | 证书id |

**输入示例**：
```json
{"certificate_id": 1}
```

## get_data_quality_summary — 查询数据质量统计

- **后端接口**：`GET /api/data-quality/summary`
- **是否写操作**：否
- **是否需用户确认**：否
- **权限**：管理员
- **关键返回字段**：summary.total/by_level(P0/P1/P2/INFO)/by_check

**输入示例**：
```json
{}
```
