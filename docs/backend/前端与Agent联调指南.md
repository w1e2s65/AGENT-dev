# 前端与 Agent 联调指南（v2.1，含比赛演示环境）

> 本文所有 ID 均来自**实际初始化结果**（演示库 `stdmaterial_demo`，2026-12-17 初始化），
> 联调前建议先跑一遍 GET 接口核实（`/api/projects`、`/api/materials`、`/api/containers`），
> 不使用编造的 ID。日期类演示数据以初始化当天为基准生成。

## 一、如何启动真实环境

1. 双击 `start.bat`（本机；自动执行增量迁移 → 真实数据幂等核对 → 启动）。
2. 或命令行：
   ```powershell
   .venv\Scripts\python migrations\migrate.py
   .venv\Scripts\python scripts\import_real_data.py
   .venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
3. Swagger：http://127.0.0.1:8000/docs ，健康检查：http://127.0.0.1:8000/api/health
4. 真实库默认鉴权关闭（本地演示配置）；正式环境按 `.env.example` 开启。

## 二、如何启动演示环境（比赛用）

双击 `start_demo.bat`，或命令行：
```powershell
.venv\Scripts\python scripts\init_demo.py           # 幂等初始化（已初始化则跳过）
.venv\Scripts\python scripts\init_demo.py --reset   # 需要重建演示库时（仅演示库生效）
set STD_DB_NAME=stdmaterial_demo
set STD_AUTH_ENABLED=1
set STD_DEMO_MODE=0
set STD_INCLUDE_DEMO_DATA=1
.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8002
```
- 演示 Swagger：http://127.0.0.1:8002/docs ，健康检查：http://127.0.0.1:8002/api/health
- **演示环境启用了登录鉴权**（验证权限场景），演示账号初始化方式：
  `scripts/init_demo.py` 自动创建（详见 `docs/比赛演示数据说明.md`）：
  admin/admin123（管理员）、xiaowang/op123（操作员）、guest/view123（查询员）。
- 演示库与真实库完全隔离（8002/8000，stdmaterial_demo/stdmaterial），重置只作用于演示库。

## 三、通用：登录与幂等约定

```json
POST /api/auth/login
{"username":"xiaowang","password":"op123"}
→ {"token":"...","user_id":2,"role":2,"role_name":"操作员"}
```
- 所有写库存接口推荐带 `request_id`（UUID）：
  同键同参数重试 → `duplicate:true` + 原始结果；同键不同参数 → 409；不传则无重试幂等保护。
- 任务一查（只读，多次查询不会产生库存变动）：
  `GET /api/projects/{id}/task-brief?planned_date=YYYY-MM-DD&task_quantity=N`

## 四、可用 ID 速查（演示库，实际初始化生成）

| 类别 | ID | 对象 |
|---|---|---|
| 项目 | 1 / 2 / 3 / 4 | JJG 700-2016 气相 / JJG 705-2014 液相 / DEMO-SHORT / DEMO-DEVCAL |
| 物质 | 1 / 3 / 4 / 6 / 7 / 12 | 130103 / 130102 / 130104 / 130245 / 130247 / 130406 |
| 批次 | 1 / 2 / 4 / 5 / 6 / 9 / 20 / 36 / 37 | 见《比赛演示数据说明》第三节 |
| 容器 | 1 | DEMO-C-001（批次20，100mL） |
| 设备 | 1 / 2 / 15 | 气相装置 / 液相装置 / 演示装置-校准已过期 |

## 五、十个演示场景的 API 调用顺序与预期

### 场景1：气相任务全部满足（task_ready=true + 推荐批次）
```json
GET /api/projects/1/task-brief?planned_date=2026-12-20&task_quantity=1
Authorization: Bearer <admin token>
→ 200 {
  "task_ready": true,
  "materials":[ {"material_code":"GBW(E) 130102","status":"sufficient",
                 "recommended_batch_id":4,"recommend_reason":"近效期先用：批次 2502 …"} ],
  "summary":"项目「气相色谱仪检定」所需 6 种标准物质全部满足用量要求，设备状态正常，可以开展本次任务。"
}
```
注意：6 种必需物质全部 `status:"sufficient"`；设备 `calibration_status:"valid"`。

### 场景2：多批次近效期优先（FEFO）
```json
GET /api/projects/1/task-brief
→ 物质 GBW(E) 130102 的 recommended_batch_id = 4（批次2502，2027-03-10），
  先于批次5（2507，2027-10-28）与批次6（2602，2028-03-01）。
```

### 场景3：过期批次领用被拒
```json
POST /api/stock/out   Authorization: Bearer <xiaowang token>
{"batch_id":2,"quantity":1,"request_id":"scene3-0001"}
→ 400 {"detail":"批次 2208 已于 2025-01-04 过期，禁止使用"}
```

### 场景4：库存不足（库存1瓶、需求10瓶）
```json
GET /api/projects/3/task-brief
→ 200 {
  "task_ready": false,
  "materials":[{"material_code":"GBW(E) 130247","status":"insufficient_stock",
                "required_quantity":"10","available_quantity":"1"}],
  "block_reasons":["物质「…」可用库存不足","物质「…」需求 10瓶，可用 1，缺口 9"],
  "summary":"本次任务暂不满足开展条件：…"
}
```

### 场景5：容器 100mL 使用 5mL
```json
POST /api/containers/1/open   Authorization: Bearer <xiaowang token>
{"reason":"演示开瓶","opened_shelf_life_days":30}
→ 200 {"container_code":"DEMO-C-001","status":2,"effective_expiry_date":"2027-01-16"}
POST /api/stock/consume
{"container_id":1,"quantity":"5","request_id":"scene5-0001","purpose":"演示使用5mL"}
→ 200 {"quantity_after":"95","before_quantity":"100","quantity_unit":"mL"}
GET /api/stock/logs?batch_id=20
→ 含 change_type 6（开瓶）与 2（使用）两条完整流水（before/after/单位/经手人）
```

### 场景6：低库存预警
```json
POST /api/alerts/run          Authorization: Bearer <admin token>
GET /api/alerts?alert_type=low_stock_batch
→ 含批次 25051（GBW(E) 130104：现存2，下限3）
GET /api/alerts/overview      # 前端/Agent 一次渲染
```

### 场景7：可解释采购建议
```json
GET /api/purchase/suggestions?lead_days=90&safety_days=30&material_id=1
→ 200 [{"material_code":"GBW(E) 130103","data_status":"ok","daily_avg":"1.000000",
        "used_in_window":"60","usable_stock":"10","needed_qty":"90","safety_qty":"30",
        "suggested_qty":"110","reason":"近 180 天共消耗 60瓶（实际统计 60 天，日均 1）；…"}]
```

### 场景8：权限（查询员 403，操作员成功）
```json
POST /api/auth/login {"username":"guest","password":"view123"}  → 拿 guest token
POST /api/stock/out  {"batch_id":4,"quantity":1}   Authorization: guest token
→ 403 {"detail":"查询员 无权执行该操作，需要角色：操作员"}
POST /api/stock/out  {"batch_id":4,"quantity":1,"request_id":"scene8-0001"}  Authorization: xiaowang token
→ 200 {"quantity_after":"3",...}
```

### 场景9：设备校准过期阻断
```json
GET /api/projects/4/task-brief
→ 200 {"task_ready":false,
       "devices":[{"device_id":15,"name":"演示装置-校准已过期","calibration_status":"expired",
                   "calibration_note":"校准/检定已于 2026-11-17 过期（30 天前）"}],
       "block_reasons":["设备「演示装置-校准已过期」校准/检定已过期（2026-11-17）"],
       "summary":"本次任务暂不满足开展条件：…"}
```

### 场景10：追溯
```json
GET /api/materials/1/trace     # 物质全生命周期：档案→证书→批次→入库→开瓶→使用→项目→人员→调整→报废
GET /api/batches/20/trace      # 批次追溯（含容器 DEMO-C-001）
GET /api/stats/by-operator
GET /api/stats/by-project
GET /api/audit/logs            # Authorization: admin token
```

## 六、联调注意（v2.1 变化）

1. `task-brief` 新增 `materials[].status`（sufficient / insufficient_stock / usage_not_configured /
   unit_mismatch / no_usable_batch / pending_count / all_expired / pending_verification / material_disabled）、
   `required_quantity`、`available_quantity`、`allocation_plan`；`task_ready` 只有在
   **全部必需物质库存充足且设备考核证书/校准/启用状态正常**时才为 true。
2. 未配置预计用量的必需物质：报告有合格库存但 `task_ready=false`（不宣称数量满足）。
3. 不同计量单位不直接求和（unit_mismatch）；多容器合计满足时返回 allocation_plan。
4. `POST /api/stock/convert-to-containers` 支持 JSON body
   `{"batch_id":20,"reason":"…","capacity_per_container":"100","quantity_unit":"mL"}`；
   不传容量保持整瓶管理（每瓶 1 个容器）。
5. 幂等键现在比较完整业务参数（任务/用途/单位/经手人/原因），同键不同参数一律 409。
6. 设备维度 `GET /api/devices/{id}/task-brief` 与项目维度同一套判定，并新增
   `task_ready`/`block_reasons`/`ready_reasons`。
