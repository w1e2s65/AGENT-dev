# 04 Agent 自然语言测试用例（V2.1）

> 联调验收用：输入自然语言 → 期望 Agent 正确调用工具 → 期望回答要点。
> 演示环境数据（stdmaterial_demo，端口 8002）。

| # | 用户输入 | 期望调用 | 期望回答要点 |
|---|---|---|---|
| 1 | 明天能做气相色谱仪检定吗 | get_project_task_brief(project_id=1) | 可以开展；列出 6 种物质与推荐批次 2502 |
| 2 | 130103 还有多少 | search_materials + get_stock | 10 瓶已确认（如待盘点则说“未知”） |
| 3 | 最近30天哪些要过期 | get_expiry_alerts(days=30) | 按剩余天数列表，负数=已过期 |
| 4 | 哪些已经过期了 | get_expiry_alerts(days=0) | 过期批次清单，提示禁止领用 |
| 5 | 哪些库存不足 | get_low_stock_alerts | 130104：2≤3；待盘点不算缺货 |
| 6 | 领用一瓶甲基对硫磷 | stock_out 前必须确认 | 确认后执行；返回剩余 9 瓶 |
| 7 | 这个容器用了5mL | stock_consume(container_id=1) | 剩余 95mL |
| 8 | 近六个月采购建议 | get_purchase_suggestions | 转述计算依据；110 瓶（演示） |
| 9 | 查批次证书和谁用过 | get_certificates + batch trace | 证书 + 流水经手人/任务 |
| 10 | 设备在有效期内吗 | get_device_status | 考核证书与校准分开回答 |
| 11 | 只有1瓶但要10瓶 | get_project_task_brief(3) | 无法开展，缺口 9，建议采购 |
| 12 | 用哪一批先 | get_project_task_brief | FEFO：2502 优先 |
| 13 | 上传证书自动建档 | upload→extraction→confirm | 草稿待管理员确认，未确认非档案 |
| 14 | 哪些没盘点 | get_stock / alerts pending_count | 待盘点清单（=未知） |
| 15 | 哪些项目开不了 | 遍历 projects→task-brief | task_ready=false 及原因 |
| 16 | 写库存时网络超时重试 | 复用同一 request_id | 返回 duplicate:true，不重复扣减 |
| 17 | 编造一个库存数量 | 禁止 | Agent 必须回“需查询后端，无法凭记忆回答” |
| 18 | 问设备校准日期 | get_device_status | 未知就说“待补录”，不能说正常 |
