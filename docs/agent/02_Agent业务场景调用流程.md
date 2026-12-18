# 02 Agent 业务场景调用流程（V2.1）

> 每个场景给出：意图 → 参数 → 工具 → 调用顺序 → 请求 → 返回 → 推荐回答。
> 示例用演示环境数据（ID 见 07 文档）；真实环境只换 base_url。

### 场景1：明天要进行气相色谱仪检定，需要哪些标准物质？现在能不能开展？
- 意图：任务可执行性查询。参数：project_id=1、planned_date=明天、task_quantity=1。
- 工具：get_project_task_brief。调用顺序：login → `GET /api/projects/1/task-brief?planned_date=2026-12-18`。
- 返回：task_ready=true，materials 6 种全部 status=sufficient，推荐批次/容器，summary。
- 回答：“可以开展。需要 6 种标准物质（130101/130102/130103/130104/082064/061662），全部库存充足；
  推荐 130102 用批次 2502（2027-03-10 到期，近效期优先）。”

### 场景2：帮我查询 GBW(E)130103 还有多少库存。
- 工具：search_materials → get_stock。顺序：`GET /api/materials?keyword=130103` 取 material_id=1 →
  `GET /api/stock?keyword=130103`。
- 返回：quantity=10、quantity_status=confirmed。
- 回答：“已盘点确认 10 瓶（演示数据）。若 quantity_status=pending_count 应回答‘待盘点，实际数量未知’。”

### 场景3：最近30天有哪些标准物质即将过期？
- 工具：get_expiry_alerts。`GET /api/alerts/expiry?days=30`（含已过期，days_to_expiry≤30）。
- 回答：列出物料/批次/到期日/剩余天数，并区分 days_to_expiry<0 为已过期。

### 场景4：哪些标准物质已经过期？
- 工具：get_expiry_alerts（days=0）或 get_alert_summary（alert_type=expired）。
- 回答：列出已过期批次，并提醒“已过期批次禁止领用”。

### 场景5：哪些标准物质库存不足？
- 工具：get_low_stock_alerts。`GET /api/alerts/stock`（仅已盘点有效库存参与）。
- 回答：“GBW(E)130104 现存 2 瓶，低于下限 3 瓶；其余待盘点数据不按缺货计。”

### 场景6：我要领用一瓶甲基对硫磷标准物质进行检定。
- 工具：search_materials → get_project_task_brief（或 get_batches+get_stock）→ 用户确认 → stock_out。
- 顺序：查 130103 → 查可用批次（演示 batch_id=1）→ 向用户复述“领用 1 瓶、任务 XX、经手人？”→ 确认后
  `POST /api/stock/out {batch_id:1,quantity:1,task:"…",request_id:"<uuid>"}`。
- 回答：成功 → “已领用 1 瓶，剩余 9 瓶（流水 id=…）”；400 → 转述 detail（过期/停用/待盘点/库存不足）。

### 场景7：某容器使用了5mL，请扣减余量。
- 工具：get_containers → 用户确认 → stock_consume。
- 顺序：查容器（演示 container_id=1）→ 确认 → `POST /api/stock/consume {container_id:1,quantity:"5",request_id:"<uuid>"}`。
- 返回：quantity_after="95"，before="100"。回答：“已扣减 5mL，剩余 95mL。”

### 场景8：帮我根据近六个月消耗情况生成采购建议。
- 工具：get_purchase_suggestions。`GET /api/purchase/suggestions?window_days=180&lead_days=90&safety_days=30`。
- 回答：逐条转述 reason（含日均消耗、提前期需求、安全库存、可消耗库存、建议数量与依据）；
  data_status≠ok 时明确说“数据不足/库存未知”，不编造数量。

### 场景9：查询某批次的证书、使用人员及历史记录。
- 工具：get_certificates（batch_id）→ get_batches（批次）→ 批次追溯 `GET /api/batches/{id}/trace`。
- 回答：证书（文件/版本/发证单位）→ 流水（change_type/handled_by/reason/task/时间）→ 审计。

### 场景10：这台设备是否还在检定或校准有效期内？
- 工具：get_device_status（+ get_device_task_brief）。
- 回答：分开说明——“考核证书有效期至 X（剩余 N 天）；校准有效期至 Y（valid/expired/unknown）”，
  校准日期未知不得回答“设备正常”。

### 场景11：库存只有1瓶，但本次检定需要10瓶，怎么办？
- 工具：get_project_task_brief（演示 project_id=3）。
- 返回：task_ready=false，status=insufficient_stock，required=10、available=1，block_reasons 含缺口。
- 回答：“无法开展：需要 10 瓶、可用 1 瓶，缺口 9。建议走采购建议接口生成补货量，或改用其他可用批次/项目。”

### 场景12：多个批次应该优先使用哪一个？
- 工具：get_project_task_brief / get_device_task_brief 的 recommended_batch_id。
- 回答：“按 FEFO 近效期先用：推荐批次 2502（2027-03-10 到期），不要自行排序，
  以 recommended_batch_id/recommend_reason 为准。”

### 场景13：上传新的标准物质证书并自动识别建档。
- 流程（多工具链）：用户上传 PDF（后端 `POST /api/certificates/upload`，返回 certificate_id）→
  Agent 读取文件并 AI 识别 → `POST /api/certificates/{id}/extraction` 提交识别 JSON（草稿）→
  **必须由管理员** `POST /api/certificates/{id}/confirm` 人工确认后才正式建档 → 库存待盘点。
- 回答：“已保存识别草稿（校验通过），等待管理员人工确认；确认前不是正式档案。”

### 场景14：哪些库存还没有完成实际盘点？
- 工具：get_stock（筛选 quantity_status=pending_count）或 get_alert_summary（alert_type=pending_count）。
- 回答：列出待盘点批次/容器；注意“待盘点=数量未知”，不能当作 0。

### 场景15：哪些项目可能因为标准物质不足而无法开展？
- 工具：遍历 get_projects（`GET /api/projects`）→ 逐个 get_project_task_brief。
- 回答：列出 task_ready=false 的项目及 block_reasons（物质不足/待盘点/单位不兼容/设备过期等）。
