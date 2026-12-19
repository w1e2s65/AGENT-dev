// 枚举字典：全部按后端《04_前端字段字典》取值，前端只做展示映射，不自己造值

// 用户角色
export const ROLE = { ADMIN: 1, OPERATOR: 2, VIEWER: 3 }
export const ROLE_NAME = { 1: '管理员', 2: '操作员', 3: '查询员' }
export const ROLE_TAG = { 1: 'danger', 2: 'warning', 3: 'info' }

// 通用启用状态（用户/物质/批次/项目/设备）
export const STATUS_NAME = { 1: '在用', 2: '停用' }
export const STATUS_TAG = { 1: 'success', 2: 'info' }

// 容器状态
export const CONTAINER_STATUS_NAME = { 1: '未开封', 2: '使用中', 3: '已耗尽', 4: '已报废', 5: '待盘点' }
export const CONTAINER_STATUS_TAG = { 1: 'info', 2: 'success', 3: 'warning', 4: 'danger', 5: 'info' }

// 核验状态（V2.2 扩展后）
export const VERIFY_NAME = {
  pending: '待核验',
  pending_verification: '待核验',
  machine_extracted: '机器提取',
  certificate_verified: '证书证据',
  source_checked: '已对照原件',
  verified: '已人工确认',
  human_verified: '人工确认',
  conflict: '冲突',
  incomplete: '资料不完整',
  rejected: '核验不通过'
}
export const VERIFY_TAG = {
  pending: 'info',
  pending_verification: 'info',
  machine_extracted: 'warning',
  certificate_verified: 'success',
  source_checked: 'success',
  verified: 'success',
  human_verified: 'success',
  conflict: 'danger',
  incomplete: 'info',
  rejected: 'info'
}

/** 可用于领用的核验状态；机器提取的不得领用 */
export const VERIFY_USABLE = ['verified', 'human_verified', 'certificate_verified', 'source_checked']

// 证书核验状态
export const CERT_VERIFY_NAME = {
  pending_extraction: '待识别',
  pending: '待确认',
  verified: '已确认',
  rejected: '已驳回'
}
export const CERT_VERIFY_TAG = {
  pending_extraction: 'info',
  pending: 'warning',
  verified: 'success',
  rejected: 'danger'
}

// 库存盘点状态
export const QTY_STATUS_NAME = { pending_count: '待盘点', confirmed: '已确认' }
export const QTY_STATUS_TAG = { pending_count: 'info', confirmed: 'success' }

// 库存管理模式
export const TRACKING_NAME = { bottle: '整瓶', container: '容器明细' }

// 库存变动类型
export const CHANGE_TYPE_NAME = { 1: '入库', 2: '领用·使用', 3: '报废', 4: '调整', 5: '盘点', 6: '开瓶' }
export const CHANGE_TYPE_TAG = { 1: 'success', 2: 'primary', 3: 'danger', 4: 'warning', 5: 'info', 6: 'warning' }

// 设备校准状态
export const CALIBRATION_NAME = { valid: '有效', expired: '已过期', unknown: '待补录' }
export const CALIBRATION_TAG = { valid: 'success', expired: 'danger', unknown: 'info' }

// 预警级别
export const SEVERITY_NAME = { info: '提示', warning: '警告', critical: '严重' }
export const SEVERITY_TAG = { info: 'info', warning: 'warning', critical: 'danger' }

// 预警类型
export const ALERT_TYPE_NAME = {
  expired: '已过期',
  expiring_7: '7天内到期',
  expiring_30: '30天内到期',
  expiring_60: '60天内到期',
  expiring_90: '90天内到期',
  opened_expiring: '开瓶后临期',
  low_stock_batch: '批次低库存',
  low_stock_material: '物质低库存',
  low_container: '容器余量不足',
  exhausted: '已耗尽',
  pending_count: '待盘点',
  projected_shortage: '预计短缺',
  device_cert_expiring: '设备证书临期',
  device_cert_expired: '设备证书过期',
  device_calibration_expiring: '设备校准临期',
  device_calibration_expired: '设备校准过期'
}

// 采购风险等级
export const RISK_NAME = { none: '无', low: '低', medium: '中', high: '高' }
export const RISK_TAG = { none: 'info', low: 'success', medium: 'warning', high: 'danger' }

// 采购数据状态
export const DATA_STATUS_NAME = {
  ok: '正常',
  incomplete_units: '单位不完整',
  insufficient_history: '数据不足',
  unknown_stock: '库存未知',
  pending_stock: '待盘点',
  no_need: '无需采购'
}

// 数据来源
export const DATA_SOURCE_NAME = {
  certificate: '证书',
  device_certificate: '考核证书',
  import: '导入',
  manual: '人工',
  demo: '演示'
}

// 需求类型
export const REQUIREMENT_NAME = { required: '必需', optional: '可选' }

// 不确定度类型
export const UNCERTAINTY_TYPE_NAME = { relative: '相对', expanded: '扩展' }

// 设备证书类型
export const DEVICE_CERT_NAME = { assessment: '考核证书', verification: '检定证书', calibration: '校准证书' }

// 提取方式
export const EXTRACTION_NAME = { pdftotext: '文本层', ocr: 'OCR机器', manual: '人工' }

// 溯源类型
export const SOURCE_TYPE_NAME = {
  certificate: '标准物质证书',
  device_certificate: '考核证书',
  manual: '人工录入',
  demo: '演示'
}

// 数据质量级别
export const QUALITY_LEVEL_NAME = { P0: '严重', P1: '风险', P2: '需完善', INFO: '提示' }
export const QUALITY_LEVEL_TAG = { P0: 'danger', P1: 'warning', P2: 'warning', INFO: 'info' }

// 浓度匹配状态（V2.4 新增，mismatch 会阻断任务）
export const CONC_STATUS_NAME = {
  not_configured: '未配置要求',
  satisfied: '满足',
  mismatch: '不满足'
}
export const CONC_STATUS_TAG = { not_configured: 'info', satisfied: 'success', mismatch: 'danger' }

// 项目-设备关联角色
export const RELATION_ROLE_NAME = { measurement_standard: '主标准器', supporting: '配套设备' }

// 最小取样量校验状态（V2.4，默认仅提示不阻断）
export const MIN_SAMPLE_NAME = { ok: '符合', below: '低于最小取样量' }
export const MIN_SAMPLE_TAG = { ok: 'success', below: 'warning' }

// 任务一查：物质状态（V2.4 实际有十种，文档只列了九种）
export const BRIEF_STATUS_NAME = {
  sufficient: '库存充足',
  insufficient_stock: '库存不足',
  usage_not_configured: '未配置预计用量',
  unit_mismatch: '单位不兼容',
  no_usable_batch: '无可用批次',
  pending_count: '库存待盘点',
  all_expired: '全部批次过期',
  pending_verification: '档案待核验',
  material_disabled: '物质已停用',
  concentration_mismatch: '浓度不满足'
}
export const BRIEF_STATUS_TAG = {
  sufficient: 'success',
  insufficient_stock: 'danger',
  usage_not_configured: 'warning',
  unit_mismatch: 'warning',
  no_usable_batch: 'danger',
  pending_count: 'info',
  all_expired: 'danger',
  pending_verification: 'info',
  material_disabled: 'info',
  concentration_mismatch: 'danger'
}

/** 任务状态对应的提示话术（后端文档要求区分「0」和「未知」） */
export const BRIEF_STATUS_HINT = {
  sufficient: '可用量满足本次任务需求',
  insufficient_stock: '有可用批次，但数量不够，请看缺口',
  usage_not_configured: '项目关联未填预计用量，不能判断数量是否满足',
  unit_mismatch: '需求单位与现有库存单位不一致，不同单位不能相加',
  no_usable_batch: '没有满足有效性、核验、库存条件的批次',
  pending_count: '数量未知，需盘点确认，不能当作缺货或 0 库存',
  all_expired: '按计划日期判断，全部批次已过期',
  pending_verification: '物质或批次尚未完成核验',
  material_disabled: '该物质已停用',
  concentration_mismatch: '批次定值不满足项目配置的浓度/组分要求'
}

// 计量单位（不同单位禁止混加）
export const UNITS = ['瓶', '支', '盒', 'mL', 'g', 'mg', 'µg', 'ng', 'pg', '%mol/mol', '%τ', 'MPa']

/** 取映射值，缺失时给出兜底文本 */
export function dict(map, key, fallback = '—') {
  if (key === null || key === undefined || key === '') return fallback
  return map[key] ?? String(key)
}
