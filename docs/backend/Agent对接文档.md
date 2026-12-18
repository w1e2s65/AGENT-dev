# Agent 对接文档（V2.2 简版）

> 完整交付包见：`D:\ChatGPT\杭州市质科院_Agent对接资料_V2.2.zip`（00 必读/01 工具调用文档/
> 02 业务场景调用流程/03 参数与返回字段/04 自然语言测试用例/05 业务规则与约束/06 证书识别对接/
> 07 演示数据说明/openapi.json/Agent工具定义.json/Agent调用示例.py）。

- 工具：24 个（新增 get_material_components / get_material_traceability /
  get_batch_traceability / get_certificate_integrity / get_data_quality_summary），
  Function Calling 定义见 Agent工具定义.json。
- 任务查询：get_project_task_brief（task_ready/status/required/available/allocation_plan/block_reasons）。
- 物质推荐：FEFO（recommended_batch_id/reason）；库存不足判断：status=insufficient_stock；
  设备有效性：calibration_status（unknown 不得说“正常”）。
- 证书溯源：traceability 接口返回原始证书/页码/表格/提取方式/核验人；
  证书识别流程见 06（上传→extraction→管理员 confirm→盘点）。
- 采购建议：get_purchase_suggestions（data_status≠ok 时说明数据限制，禁止编造数量）。
- 异常处理：400 转述 detail；409 幂等冲突停止重试并换新 request_id；401 重新登录。
- 禁止编造：库存/效期/批次/浓度/设备状态一律以后端返回为准（见 05 业务规则与约束）。



## 十、V2.2.2 增补（部署稳定性）
- 健康接口新增 service/version；团队联调走 `start_lan.bat`（0.0.0.0:8002，强制鉴权，独立演示库）。
- 未开鉴权禁止监听 0.0.0.0；鉴权用 Bearer，不启用 Cookie 凭证；CORS 生产禁止 `*`。
- 25 个工具定义不变，与 openapi 路径一一对应。
