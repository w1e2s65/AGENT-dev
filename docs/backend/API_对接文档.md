# API 对接文档（v2.0）

> 对象：前端组 / Agent 组 / 测试组
> 后端：FastAPI + MySQL 8（utf8mb4），启动后 Swagger：http://127.0.0.1:8000/docs
> 健康检查：`GET /api/health`
> 本版本与 v1 的差异见 `docs/接口变更清单.md`；已有接口全部保持可用（字段只增不改名）。

## 〇、通用约定

- 基础地址：`http://<主机>:8000`
- 鉴权：`STD_AUTH_ENABLED=1` 时所有 `/api/*`（登录接口除外）需带请求头
  `Authorization: Bearer <token>`；token 来自 `POST /api/auth/login`。
  未开启鉴权（本地演示配置 `STD_DEMO_MODE=1`）时免登录，操作人记为 `local_demo`。
- 角色：`1=管理员`（档案维护/用户/配置/盘点/报废/调整及全部查询）、
  `2=操作员`（日常入库/领用/开瓶/使用记录/证书上传识别及授权查询）、
  `3=查询员`（只读）。
- 操作人：系统操作人**一律取登录身份**，请求体里的 `operator` 只作为“实际经手人”
  记录（与系统操作人分开留痕），不能冒充操作人。
- 数值：库存与定值支持高精度小数，JSON 响应中 Decimal 输出为字符串（如 `"1.5"`），
  请求中可传字符串或数字。
- 幂等（v2.1 明确规范）：写库存类接口的 `request_id` **可选**（旧接口兼容）；
  **前端/Agent 新调用推荐每次业务操作生成一个 UUID；网络重试必须复用同一个 request_id；**
  同键同参数重试 → `duplicate:true` + 原始操作结果；同键不同业务参数（含任务/用途/单位/
  经手人/原因）→ **409**；**不携带 request_id 时无法保证重试幂等**。
- 枚举：
  - `verification_status`：`pending`（待核验）/`certificate_verified`（证书证据）/`verified`（人工确认）
  - `stock.quantity_status`：`pending_count`（待盘点）/`confirmed`（已盘点确认）
  - `stock.tracking_mode`：`bottle`（整瓶）/`container`（容器明细）
  - `container.status`：1未开封 2使用中 3已耗尽 4已报废 5待盘点
  - `stock_log.change_type`：1入库 2领用/使用 3报废 4调整 5盘点 6开瓶

## 一、Agent 组推荐调用顺序（检定任务场景）

1. `POST /api/auth/login` → 拿 token（鉴权开启时）
2. `GET /api/projects/{project_id}/task-brief?planned_date=YYYY-MM-DD&task_quantity=N`
   → 一次拿到：项目信息、所需标准物质、所需设备、每种物质的全部批次与容器、
   物质启用状态、批次效期状态、开瓶效期状态、实际可用库存、待盘点状态、推荐批次/容器/理由、
   不可用原因、设备是否过期、缺少哪些必要物质、能否开展。
   也可按装置查询：`GET /api/devices/{device_id}/task-brief`（老接口，已完善）。
3. 工作人员确认领用 → 调用扣减接口（见 F2），**扣减时必须重新校验，不能只依赖推荐结果**。
4. 结果核对：`GET /api/stock/logs?batch_id=…`、`GET /api/materials/{id}/trace`。

## 二、接口总览（按模块）

### 系统
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/health` | 公开 | 健康检查（含数据库连接检查） |
| GET | `/` | 公开 | 服务信息 |

### 登录/用户（F6）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/api/auth/login` | 公开 | 登录，返回 token/user/role |
| GET | `/api/auth/me` | 登录 | 当前可信身份 |
| GET | `/api/users` | 管理员 | 用户列表 |
| POST | `/api/users` | 管理员 | 新增用户（含初始密码） |
| PUT | `/api/users/{id}` | 管理员 | 编辑姓名/角色 |
| POST | `/api/users/{id}/disable` | 管理员 | 停用（立即失效） |
| POST | `/api/users/{id}/enable` | 管理员 | 启用 |
| POST | `/api/users/{id}/reset-password` | 管理员 | 重置密码 |

### 标准物质（F1）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/materials?keyword=&status=` | 登录 | 列表/搜索 |
| GET | `/api/materials/{id}` | 登录 | 详情 |
| GET | `/api/materials/{id}/trace` | 登录 | 全生命周期追溯 |
| POST | `/api/materials` | 管理员 | 新增（含高精度标准值、核验状态、数据来源、库存下限等） |
| PUT | `/api/materials/{id}` | 管理员 | 编辑（只改提交字段） |
| POST | `/api/materials/{id}/disable` | 管理员 | 停用（不删历史） |
| POST | `/api/materials/{id}/enable` | 管理员 | 启用 |
| DELETE | `/api/materials/{id}` | 管理员 | 删除（仅限没建过批次的） |

### 批次（F1）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/batches?material_id=&keyword=` | 登录 | 批次列表 |
| GET | `/api/batches/{id}/trace` | 登录 | 批次追溯 |
| GET | `/api/batches/{id}/values` | 登录 | 批次定值列表（多组分/多波长/多温度） |
| POST | `/api/batches` | 管理员 | 新增（自动建待盘点库存卡） |
| PUT | `/api/batches/{id}` | 管理员 | 编辑（行锁防并发冲突） |
| POST | `/api/batches/{id}/values` | 管理员 | 新增/覆盖批次定值 |
| DELETE | `/api/batches/{id}/values/{vid}` | 管理员 | 删除定值记录 |
| POST | `/api/batches/{id}/disable` `/enable` | 管理员 | 停用/启用 |
| DELETE | `/api/batches/{id}` | 管理员 | 删除（仅限无流水的） |

### 包装/单位换算（V2.4）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/unit-conversions?material_id=&from_unit=&to_unit=` | 登录 | 换算关系列表（material_id 为空=全局换算） |
| POST | `/api/unit-conversions` | 管理员 | 新增换算：1 from_unit = factor to_unit；物质级优先于全局 |
| PUT | `/api/unit-conversions/{id}` | 管理员 | 修改换算因子/来源 |
| DELETE | `/api/unit-conversions/{id}` | 管理员 | 删除换算关系 |

### 库存（F2）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/stock` | 登录 | 批次库存列表（含效期/核验/盘点状态） |
| POST | `/api/stock/in` | 操作员+ | 入库（验证物质/批次状态，request_id 幂等） |
| POST | `/api/stock/out` | 操作员+ | 整瓶领用（过期/停用/未核验/待盘点禁止） |
| POST | `/api/stock/consume` | 操作员+ | 实际用量扣减（batch_id 整瓶 或 container_id 按 mL/g/mg） |
| POST | `/api/stock/check` | 管理员 | 盘点确认（批次或容器；原因必填） |
| POST | `/api/stock/scrap` | 管理员 | 报废（原因必填） |
| POST | `/api/stock/adjust` | 管理员 | 库存调整（原因必填） |
| POST | `/api/stock/threshold` | 管理员 | 维护批次库存下限 |
| POST | `/api/stock/convert-to-containers` | 管理员 | 整瓶库存迁移为容器明细（防双重计数） |
| GET | `/api/stock/logs?batch_id=&limit=` | 登录 | 流水（append-only，普通接口不可改删） |

### 容器（F2 开瓶余量）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/containers?batch_id=&status=&keyword=` | 登录 | 容器列表 |
| GET | `/api/containers/{id}` | 登录 | 容器详情（含实际使用截止=批次/开瓶有效期较早者） |
| POST | `/api/containers` | 操作员+ | 登记容器（初始数量/单位/位置） |
| POST | `/api/containers/{id}/open` | 操作员+ | 开瓶（记录开瓶时间/经手人/开瓶有效期） |

### 证书档案（F1/F7 证书工作流）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/certificates?batch_id=&keyword=&verification_status=` | 登录 | 证书列表 |
| POST | `/api/certificates/upload` | 操作员+ | 上传 PDF（按实际内容校验格式/大小/SHA256 去重） |
| GET | `/api/certificates/{id}` | 登录 | 证书详情 |
| GET | `/api/certificates/{id}/file` | 登录 | 原件下载（受控路径） |
| POST | `/api/certificates/{id}/extraction` | 操作员+ | Agent 提交识别 JSON（草稿，等待人工确认） |
| POST | `/api/certificates/{id}/confirm` | 管理员 | 人工确认建档（建物质/批次/定值/证书关联，库存卡待盘点） |
| POST | `/api/certificates/{id}/reject?reason=` | 管理员 | 驳回识别结果 |
| GET | `/api/certificates/{id}/history` | 登录 | 证书历史（识别/确认/驳回留痕） |

### 检定项目（F1/F2）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/projects` | 登录 | 项目列表 |
| GET | `/api/projects/{id}` | 登录 | 项目详情 |
| POST/PUT | `/api/projects` `/api/projects/{id}` | 管理员 | 新增/编辑 |
| POST | `/api/projects/{id}/disable` `/enable` | 管理员 | 停用/启用 |
| GET | `/api/projects/{id}/materials` | 登录 | 项目所需物质（必需/可选、预计用量、浓度要求、依据） |
| POST | `/api/projects/{id}/materials` | 管理员 | 关联物质 |
| DELETE | `/api/projects/{id}/materials/{material_id}` | 管理员 | 解除关联 |
| GET | `/api/projects/{id}/devices` | 登录 | 项目所需设备 |
| POST | `/api/projects/{id}/devices` | 管理员 | 关联设备 |
| DELETE | `/api/projects/{id}/devices/{device_id}` | 管理员 | 解除关联 |
| GET | `/api/projects/{id}/task-brief?planned_date=&task_quantity=` | 登录 | **项目任务一查**（推荐 Agent 首选） |

### 设备（F8）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET/POST/PUT | `/api/devices` `/api/devices/{id}` | 登录/管理员 | 设备 CRUD（区分考核证书与校准有效期字段） |
| POST | `/api/devices/{id}/disable` `/enable` | 管理员 | 停用/启用 |
| GET | `/api/devices/{id}/materials` | 登录 | 装置配套物质（兼容旧接口） |
| GET | `/api/devices/{id}/task-brief` | 登录 | 装置任务一查（兼容旧接口，已完善） |
| GET | `/api/devices/{id}/certificates` | 登录 | 设备证书档案（考核/检定/校准，含历史） |
| POST | `/api/devices/{id}/certificates/upload` | 管理员 | 上传设备证书 |
| GET | `/api/devices/{id}/certificates/{cid}/file` | 登录 | 设备证书下载 |

### 预警（F3/F4）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/alerts/expiry?days=` | 登录 | 批次效期预警（兼容旧接口，含过期） |
| GET | `/api/alerts/stock` | 登录 | 库存下限预警（仅已盘点有效库存参与） |
| GET | `/api/alerts/device-cert?days=` | 登录 | 装置考核证书预警（兼容旧接口） |
| GET | `/api/alerts?status=&alert_type=&severity=` | 登录 | 持久化预警事件列表 |
| GET | `/api/alerts/summary` | 登录 | 统一汇总（按类型/级别计数） |
| GET | `/api/alerts/overview` | 登录 | 预警总览（给前端/Agent 直接展示） |
| POST | `/api/alerts/run` | 管理员 | 手动触发一次检查 |
| POST | `/api/alerts/{id}/ack` | 登录 | 标记已读 |
| POST | `/api/alerts/{id}/resolve` | 管理员 | 标记已处理并解除 |
| GET/PUT | `/api/alerts/config` | 登录/管理员 | 预警配置（7/30/60/90 天窗口、设备证书窗口、断供窗口） |

### 采购建议（F5）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/purchase/suggestions?window_days=&lead_days=&safety_days=&material_id=` | 登录 | 采购建议（可解释算法；兼容旧参数 months/lead_months） |
| GET | `/api/purchase/in-transit` | 登录 | 在途采购列表 |
| POST | `/api/purchase/in-transit` | 管理员 | 登记在途采购 |
| POST | `/api/purchase/in-transit/{id}/arrive` | 管理员 | 到货标记 |

### 统计（F7）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/stats/consumption?material_id=&months=` | 登录 | 按月消耗统计（兼容旧接口） |
| GET | `/api/stats/overview` | 登录 | 统计总览 |
| GET | `/api/stats/by-project?date_from=&date_to=` | 登录 | 按项目统计 |
| GET | `/api/stats/by-operator?date_from=&date_to=` | 登录 | 按操作人员统计 |
| GET | `/api/stats/by-batch?date_from=&date_to=` | 登录 | 按批次统计 |
| GET | `/api/materials/{id}/trace` | 登录 | 物质全生命周期追溯 |
| GET | `/api/batches/{id}/trace` | 登录 | 批次全生命周期追溯 |

### 审计（F6）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/audit/logs?action=&target_type=&target_id=&username=&request_id=&date_from=&date_to=` | 管理员 | 审计日志查询（仅查询，无修改/删除接口） |
| GET | `/api/audit/actions` | 管理员 | 审计动作清单 |

## 三、请求/响应示例

### 1. 登录（鉴权开启时）
```json
POST /api/auth/login
{"username":"你的账号","password":"你的密码"}
→ 200 {"token":"...","user_id":1,"username":"...","role":1,"role_name":"管理员"}
```

### 2. 项目任务一查（Agent 首选）
```json
GET /api/projects/1/task-brief?planned_date=2026-12-20&task_quantity=2
→ 200 {
  "project": {"id":1,"code":"JJG 700-2016","name":"气相色谱仪检定","status":1},
  "planned_date":"2026-12-20","task_quantity":2,
  "materials":[{
    "material_id":1,"material_code":"GBW(E) 130103","material_name":"无水乙醇中甲基对硫磷",
    "requirement_type":"required","expected_usage":"1","usage_unit":"瓶",
    "usable_stock":"5","sufficient":true,
    "batches":[{"batch_id":1,"batch_no":"2506","expiry_date":"2027-04-03",
                "days_to_expiry":104,"expired":false,"usable":true,"quantity":5}],
    "containers":[],
    "recommended_batch_id":1,"recommended_container_id":null,
    "recommend_reason":"近效期先用：批次 2506 于 2027-04-03 到期，现存 5 瓶已盘点确认",
    "shortage":false
  }],
  "devices":[{"device_id":1,"name":"气相色谱仪检定装置","calibration_status":"unknown",
              "calibration_note":"校准/检定日期待补录（考核证书有效期不等同校准有效期）"}],
  "missing_required":[],
  "task_ready":false,
  "block_reasons":["设备「气相色谱仪检定装置」校准/检定日期待补录，无法确认有效"],
  "summary":"本次任务暂不满足开展条件：…"
}
```

### 3. 领用（幂等）
```json
POST /api/stock/out
{"batch_id":1,"quantity":2,"purpose":"某公司气相色谱仪检定","task":"2026-12-20 任务A",
 "handled_by":"王小明","request_id":"uuid-xxxx"}
→ 200 {"ok":true,"log_id":123,"batch_id":1,"quantity_after":"3","before_quantity":"5",
       "quantity_unit":"瓶","duplicate":false,"actor":"系统操作人","handled_by":"王小明"}
再次提交相同 request_id → 200 {"duplicate":true, ...原结果}
相同 request_id 但 quantity=3 → 409 冲突
```

### 4. 容器开瓶与实际用量扣减
```json
POST /api/containers
{"batch_id":12,"container_code":"C-001","initial_quantity":"2.000","quantity_unit":"mL","status":1}
POST /api/stock/check  {"container_id":7,"counted_quantity":"2","reason":"到货盘点"}
POST /api/containers/7/open {"reason":"检定开瓶","opened_shelf_life_days":30}
POST /api/stock/consume {"container_id":7,"quantity":"0.5","request_id":"uuid-yyyy"}
→ 200 {"quantity_after":"1.5","before_quantity":"2.000000000000","quantity_unit":"mL"}
```

### 5. 证书工作流
```json
POST /api/certificates/upload        (multipart file=证书.pdf)
→ 200 {"id":41,"status":"pending_extraction","next_step":"..."}

POST /api/certificates/41/extraction
{"material":{"code":"GBW(E) 130406","name":"甲醇中胆固醇溶液标准物质"},
 "batch":{"batch_no":"250630","certification_date":"2025-06-30","expiry_date":"2027-06-29"},
 "certificate":{"cert_version":"2.0"},
 "values":[{"standard_value":"5.00","value_unit":"µg/mL","uncertainty":"5","coverage_factor":"k=2"}]}
→ 200 {"status":"pending","validation_errors":[]}

POST /api/certificates/41/confirm     (管理员)
→ 200 {"ok":true,"batch_id":35,"batch_no":"250630","values_added":1,
       "stock_status":"pending_count","stock_note":"库存待盘点：证书不能证明实际采购/库存数量..."}
```

### 6. 采购建议
```json
GET /api/purchase/suggestions?lead_days=90&safety_days=30&material_id=1
→ 200 [{
  "material_id":1,"material_code":"GBW(E) 130103","material_name":"无水乙醇中甲基对硫磷",
  "data_status":"ok","used_in_window":"12","window_days":180,"actual_days":90,
  "daily_avg":"0.1333","lead_days":90,"safety_days":30,
  "needed_qty":"12.0","safety_qty":"4.0","usable_stock":"5",
  "consumable_cover":"5.0","in_transit":"0","suggested_qty":"11",
  "suggested_date":"2026-12-17","risk_level":"medium",
  "reason":"近 180 天共消耗 12瓶（实际统计 90 天，日均 0.1333）；..."
}]
无历史消耗且库存待盘点时：data_status="unknown_stock"，suggested_qty=0，明确说明待盘点。
```

### 7. 预警
```json
GET /api/alerts/overview
→ 200 {"summary":{"open_count":12,"by_type":{"expired":2,"expiring_90":8,...},
       "by_severity":{"critical":2,"warning":8,"info":2},"config":{...}},
       "top_critical":[...],"top_warnings":[...],"suggestion":"..."}
POST /api/alerts/run   (管理员，手动触发每日检查；定时任务用 MySQL GET_LOCK 防多进程重复)
```

## 四、异常约定

| 状态码 | 含义 |
|---|---|
| 400 | 业务校验失败（过期/停用/未核验/待盘点/余量不足/超量/有效期缺失/开瓶失效等），detail 为中文原因 |
| 401 | 未登录或令牌无效（鉴权开启时） |
| 403 | 角色权限不足 / 账号已停用 |
| 404 | 资源不存在 |
| 409 | 冲突：编号重复、幂等键参数不一致、文件重复(SHA256)、bottle/container 模式不匹配等 |
| 422 | 请求参数格式错误（Pydantic 校验） |
| 503 | 服务配置异常（如生产环境缺少鉴权配置，启动即失败） |

## 五、前端组对接要点

1. 列表接口返回结构与 v1 兼容（字段只增不改名）；新增接口见《接口变更清单》。
2. 库存展示请同时看 `quantity_status`（待盘点=灰色，不参与可用性）、
   `tracking_mode`（container 模式数量为容器数缓存，明细看 `/api/containers`）。
3. 所有写库存操作请带 `request_id`（UUID），重试安全。
4. 领用前先调 task-brief 获取推荐；正式扣减仍会再次校验。
5. 预警页面建议用 `/api/alerts/overview` 一次渲染，再用 `/api/alerts` 做筛选列表。

## 六、Agent 组封装工具建议（5 个）

1. `login()` — 获取 token
2. `project_task_brief(project_id, planned_date, task_quantity)` — 任务一查
3. `consume_stock(batch_id|container_id, quantity, request_id)` — 领用/使用
4. `query_alerts_overview()` — 预警总览
5. `query_purchase_suggestions(material_id)` — 采购建议

## 七、测试组建议用例（v2 已自动化的场景）

| 用例 | 验证 |
|---|---|
| 正常入库/领用 | quantity 变化正确，流水含变动前后数量与实际单位 |
| 同一 request_id 提交两次 | 只生效一次，第二次 duplicate=true 且返回原始结果 |
| 相同幂等键不同参数 | 409 冲突 |
| 并发领用 | 不会产生负库存（行锁） |
| 过期/停用/未核验/待盘点 | 禁止领用（400，中文原因） |
| 开瓶失效容器 | 禁止使用 |
| 容器余量扣减 | 按 mL/g/mg 高精度扣减，before/after 留痕 |
| 盘点/报废/调整 | 必填原因，流水+审计留痕 |
| 未盘点数据 | 采购建议返回 unknown_stock，不臆造数量 |
| FEFO | 近效期批次优先推荐 |
| 有效期缺失 | 不推荐、任务不可开展 |
| 临期预警边界 | 第 7 天含、第 8 天不含 7 天档 |
| 预警重复运行 | 不重复生成 |
| 查询员写操作 | 403 |
| 操作人冒充 | 审计以登录身份为准 |
| 停用用户 | 立即失去访问权限（403） |
| 证书上传/下载/确认 | 全流程可用，重复上传 409 |

## 八、v2.1 增量说明

1. **任务可执行性**（`GET /api/projects/{id}/task-brief`、`GET /api/devices/{id}/task-brief`）：
   - `materials[].status`：`sufficient` / `insufficient_stock` / `usage_not_configured` /
     `unit_mismatch` / `no_usable_batch` / `pending_count` / `all_expired` /
     `pending_verification` / `material_disabled`；
   - 新增 `required_quantity`（=expected_usage×task_quantity）、`available_quantity`
     （与需求同单位合计，不同单位不混加）、`allocation_plan`（多容器/多批次合计满足时的
     可执行分配方案）；
   - `task_ready=true` 仅当全部必需物质 `status=sufficient` 且必需设备考核证书/校准/
     启用状态正常；未配置预计用量 → `usage_not_configured`，有合格库存但不宣称满足。
2. **幂等**：`stock_log.idempotency_key` 保存完整业务参数哈希（任务/用途/单位/经手人/原因），
   同键异参一律 409；历史流水（无哈希）保持宽松兼容（同键重试返回原始结果）。
3. **整瓶转容器**：`POST /api/stock/convert-to-containers` 支持 JSON body
   `{"batch_id":…,"reason":"…","capacity_per_container":"100","quantity_unit":"mL"}`，
   不传容量保持整瓶管理（每瓶 1 个容器）；转换后 container 为唯一事实来源、
   stock.quantity 退化为容器数缓存（数值不变，无翻倍）；重复转换 409。
4. **演示库**：独立 `stdmaterial_demo`（端口 8002，`start_demo.bat`），复用真实证书档案，
   模拟业务数据全部 `data_source='demo'`；联调见 `docs/前端与Agent联调指南.md` 与
   `docs/比赛演示数据说明.md`；真实库 `stdmaterial` 不受任何影响。


## 九、V2.2 增量说明（数据修复/溯源/质量检查）

1. **新增接口**（详见 docs/V2.2接口变更清单.md）：
   - `GET /api/data-quality/summary`、`GET /api/data-quality/issues`（管理员，只读，分页/筛选）；
   - `GET /api/materials/{id}/traceability`、`GET /api/materials/{id}/components`；
   - `GET /api/batches/{id}/traceability`（`/values` 原有，定值新增溯源字段）；
   - `GET /api/certificates/{id}/versions`、`GET /api/certificates/{id}/integrity`。
2. **组件查询示例**：
   ```json
   GET /api/materials/5/components
   → {"material":{"id":5,"code":"GBW(E) 082064","standard_value":null,"note":"双组分…"},
      "current_certificate_components":[{"component":"偶氮苯","standard_value":"10.0",
        "value_unit":"ng/µL","verification_status":"machine_extracted",…},
        {"component":"马拉硫磷","standard_value":"10.1","value_unit":"ng/µL",…}],
      "historical_certificate_components":[{"component":"偶氮苯","standard_value":"10.1",…},
        {"component":"马拉硫磷","standard_value":"8.68",…}],
      "batch_values":[…], "note":"历史证书组分值不参与默认查询与任务判断…"}
   ```
3. **附件完整性示例**：
   ```json
   GET /api/certificates/44/integrity
   → {"certificate_id":44,"exists":true,"size":876293,"sha_match":true,"pdf_magic_ok":true,"status":"ok"}
   ```
4. **证书下载**：自动兼容异常扩展名历史路径（250630 已修复，下载 200）。
5. 核验状态新值见 `04_前端字段字典` 等价文档（docs/数据库表结构说明.md）；可用集合不变扩展。
