# 05 Agent 业务规则与约束（V2.1，强制）

1. 真实库存、效期、批次、浓度、设备状态**必须来自后端接口**，禁止根据模型记忆编造。
2. 回答数据类问题前必须先调用对应查询工具；工具未返回的数据不得猜测。
3. 任务可执行性只认 `task_ready`、`materials[].status`、`block_reasons`、`summary` 等后端字段。
4. `quantity_status=pending_count`（待盘点）≠ 缺货、≠ 0：回答“实际数量未知，需盘点确认”。
5. `calibration_status=unknown` 不得回答“设备正常”；如实说“校准日期待补录”。
6. 数量不足（insufficient_stock/unit_mismatch/no_usable_batch/all_expired 等）时，
   不得回答“任务可以开展”。
7. 推荐批次以 `recommended_batch_id` / `recommend_reason`（FEFO 近效期优先）为准，
   不得自行按记忆排序。
8. 不同计量单位（瓶 vs mL vs g）不得直接相加；有 `allocation_plan` 时按方案取用。
9. 库存写操作（stock_in/stock_out/stock_consume/confirm_certificate）必须先向用户确认
   物质、批次/容器、数量与关联任务，确认后再调用。
10. 写库存请求必须带 `request_id`（UUID）；**同一次操作重试必须复用同一 request_id**。
11. 禁止因网络异常重试造成重复扣减（后端幂等保证：同键同参 duplicate:true）。
12. 同 request_id 收到 409（参数不一致）时：停止重试，向用户说明并换新 request_id。
13. 未人工确认的 AI 识别结果（certificate_extraction pending）不得当作正式档案，
    不得声称“已建档”。
14. 无历史消耗/库存未知时，不得编造采购数量；转述 `data_status` 与 `reason` 的限制说明。
15. 采购建议必须说明计算依据（日均×提前期+安全库存−可消耗库存−在途）与数据限制。


## V2.2 增补规则

16. 多组分物质（如 GBW(E)082064）不得引用单一 standard_value：使用 get_material_components
    区分组分与现行/历史证书版本；历史值不得当作当前值回答。
17. 考核证书中的参考浓度不冒充具体采购批次的认证值；回答时说明数据来源与核验状态。
18. 溯源类问题使用 traceability 接口（原始证书/页码/表格/提取方式/核验人），
    核验状态 machine_extracted 的数据必须说明“机器提取，待人工复核”。
19. 证书附件问题使用 get_certificate_integrity；文件缺失/哈希不一致必须报告，不得臆断“存在”。
20. 数据质量结论只引用 get_data_quality_summary 的返回，不得自行断言“数据完全正确”。
