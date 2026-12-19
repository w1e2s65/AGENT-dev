// 脱机演示数据：结构与字段名完全对齐后端 openapi.json
// 固定 ID 与十个演示场景见后端《05_比赛演示数据说明》
import { offsetDays, today } from '../utils/format'

const T = today()

/** 标准物质档案（MaterialOut） */
export const materials = [
  {
    id: 1, code: 'GBW(E) 130103', name: '无水乙醇中甲基对硫磷', name_en: 'Methyl Parathion in Absolute Ethanol',
    cas_no: '298-00-0', standard_value: '10.3', value_unit: 'ng/µL', rel_uncertainty: '2',
    uncertainty_note: 'k=2', category: '国家二级', producer: '中国计量科学研究院',
    producer_phone: '010-64524710', pack_spec: '1mL/瓶', storage_condition: '冷藏、避光',
    usage_note: '气相色谱仪检定用', min_sample_amount: null,
    traceability_info: '量值可溯源至SI基本单位', hazard_note: '有毒，避免皮肤接触',
    remark: null, min_stock_quantity: '3', min_stock_unit: '瓶', purchase_unit: '瓶',
    purchase_pack_size: '1', opened_shelf_life_days: 30, opened_shelf_life_hours: null,
    opening_policy: 'time_limited', opening_rule_source: '证书', opening_rule_verified: 'verified',
    verification_status: 'verified', data_source: 'certificate',
    status: 1, created_at: offsetDays(-400) + ' 09:00:00', updated_at: offsetDays(-30) + ' 10:00:00'
  },
  {
    id: 3, code: 'GBW(E) 130102', name: '异辛烷中正十六烷', name_en: 'n-Hexadecane in Isooctane',
    cas_no: '544-76-3', standard_value: '5.00', value_unit: 'mg/L', rel_uncertainty: '2',
    uncertainty_note: 'k=2', category: '国家二级', producer: '中国计量科学研究院',
    producer_phone: '010-64524710', pack_spec: '1mL/瓶', storage_condition: '冷藏、避光',
    usage_note: '气相色谱仪检定用（柱效与分离度）', min_sample_amount: null,
    traceability_info: '量值可溯源至SI基本单位', hazard_note: '易燃',
    remark: null, min_stock_quantity: '2', min_stock_unit: '瓶', purchase_unit: '瓶',
    purchase_pack_size: '1', opened_shelf_life_days: 30, opened_shelf_life_hours: null,
    opening_policy: 'time_limited', opening_rule_source: '证书', opening_rule_verified: 'verified',
    verification_status: 'verified', data_source: 'certificate',
    status: 1, created_at: offsetDays(-500) + ' 09:00:00', updated_at: offsetDays(-60) + ' 10:00:00'
  },
  {
    id: 4, code: 'GBW(E) 130104', name: '异辛烷中邻苯二甲酸二甲酯', name_en: 'DMP in Isooctane',
    cas_no: '131-11-3', standard_value: '5.00', value_unit: 'mg/L', rel_uncertainty: '2',
    uncertainty_note: 'k=2', category: '国家二级', producer: '中国计量科学研究院',
    producer_phone: '010-64524710', pack_spec: '1mL/瓶', storage_condition: '冷藏、避光',
    usage_note: '气相色谱仪检定用', min_sample_amount: null,
    traceability_info: '量值可溯源至SI基本单位', hazard_note: null,
    remark: null, min_stock_quantity: '3', min_stock_unit: '瓶', purchase_unit: '瓶',
    purchase_pack_size: '1', opened_shelf_life_days: 30, opened_shelf_life_hours: null,
    opening_policy: 'time_limited', opening_rule_source: '证书', opening_rule_verified: 'verified',
    verification_status: 'verified', data_source: 'certificate',
    status: 1, created_at: offsetDays(-450) + ' 09:00:00', updated_at: offsetDays(-45) + ' 10:00:00'
  },
  {
    id: 6, code: 'GBW(E) 130245', name: '甲醇中苯系物混合溶液', name_en: 'BTEX Mixture in Methanol',
    cas_no: null, standard_value: '5.00', value_unit: 'mg/L', rel_uncertainty: '3',
    uncertainty_note: 'k=2', category: '国家二级', producer: '中国计量科学研究院',
    producer_phone: '010-64524710', pack_spec: '1mL/瓶', storage_condition: '冷藏、避光',
    usage_note: '液相色谱仪检定用', min_sample_amount: null,
    traceability_info: '量值可溯源至SI基本单位', hazard_note: '易燃有毒',
    remark: null, min_stock_quantity: '2', min_stock_unit: '瓶', purchase_unit: '瓶',
    purchase_pack_size: '1', opened_shelf_life_days: 30, opened_shelf_life_hours: null,
    opening_policy: 'time_limited', opening_rule_source: '证书', opening_rule_verified: 'verified',
    verification_status: 'verified', data_source: 'certificate',
    status: 1, created_at: offsetDays(-300) + ' 09:00:00', updated_at: offsetDays(-20) + ' 10:00:00'
  },
  {
    id: 7, code: 'GBW(E) 130247', name: '乙腈中萘溶液', name_en: 'Naphthalene in Acetonitrile',
    cas_no: '91-20-3', standard_value: '10.0', value_unit: 'µg/mL', rel_uncertainty: '2',
    uncertainty_note: 'k=2', category: '国家二级', producer: '中国计量科学研究院',
    producer_phone: '010-64524710', pack_spec: '1mL/瓶', storage_condition: '冷藏、避光',
    usage_note: '液相色谱仪检定用（泵流量与检测器）', min_sample_amount: null,
    traceability_info: '量值可溯源至SI基本单位', hazard_note: '易燃',
    remark: null, min_stock_quantity: '5', min_stock_unit: '瓶', purchase_unit: '瓶',
    purchase_pack_size: '1', opened_shelf_life_days: 30, opened_shelf_life_hours: null,
    opening_policy: 'time_limited', opening_rule_source: '证书', opening_rule_verified: 'verified',
    verification_status: 'verified', data_source: 'certificate',
    status: 1, created_at: offsetDays(-280) + ' 09:00:00', updated_at: offsetDays(-15) + ' 10:00:00'
  },
  {
    id: 12, code: 'GBW(E) 130406', name: '甲醇中胆固醇溶液标准物质', name_en: 'Standard Solution of Cholesterol in Methanol',
    cas_no: '57-88-5', standard_value: '5.00', value_unit: 'µg/mL', rel_uncertainty: '5',
    uncertainty_note: 'k=2', category: '国家二级', producer: '中国计量科学研究院',
    producer_phone: '010-64524710', pack_spec: '2mL/瓶', storage_condition: '冷藏、避光',
    usage_note: '液相色谱仪检定用（容器余量管理）', min_sample_amount: null,
    traceability_info: '量值可溯源至SI基本单位', hazard_note: '易燃',
    remark: '容器明细管理示例', min_stock_quantity: '1', min_stock_unit: '瓶', purchase_unit: '瓶',
    purchase_pack_size: '1', opened_shelf_life_days: 30, opened_shelf_life_hours: null,
    opening_policy: 'time_limited', opening_rule_source: '证书', opening_rule_verified: 'verified',
    verification_status: 'verified', data_source: 'certificate',
    status: 1, created_at: offsetDays(-200) + ' 09:00:00', updated_at: offsetDays(-10) + ' 10:00:00'
  },
  {
    id: 5, code: 'GBW(E) 082064', name: '偶氮苯/马拉硫磷双组分溶液', name_en: 'Azobenzene / Malathion Mixture',
    cas_no: null, standard_value: null, value_unit: 'ng/µL', rel_uncertainty: null,
    uncertainty_note: '双组分，见组分页', category: '国家二级', producer: '中国计量科学研究院',
    producer_phone: '010-64524710', pack_spec: '1mL/瓶', storage_condition: '冷藏、避光',
    usage_note: '液相色谱仪检定用（多组分示例）', min_sample_amount: null,
    traceability_info: '量值可溯源至SI基本单位', hazard_note: null,
    remark: '多组分物质，standard_value 为空，需看组分页', min_stock_quantity: '1', min_stock_unit: '瓶',
    purchase_unit: '瓶', purchase_pack_size: '1', opened_shelf_life_days: 30, opened_shelf_life_hours: null,
    opening_policy: 'time_limited', opening_rule_source: '证书', opening_rule_verified: 'verified',
    verification_status: 'verified', data_source: 'certificate',
    status: 1, created_at: offsetDays(-180) + ' 09:00:00', updated_at: offsetDays(-8) + ' 10:00:00'
  },
  {
    id: 8, code: 'GBW(E) 130199', name: '异辛烷中硬脂酸甲酯', name_en: 'Methyl Stearate in Isooctane',
    cas_no: '112-61-8', standard_value: '5.00', value_unit: 'mg/L', rel_uncertainty: '2',
    uncertainty_note: 'k=2', category: '国家二级', producer: '中国计量科学研究院',
    producer_phone: '010-64524710', pack_spec: '1mL/瓶', storage_condition: '冷藏、避光',
    usage_note: '气相色谱仪检定用', min_sample_amount: null,
    traceability_info: '量值可溯源至SI基本单位', hazard_note: null,
    remark: '档案待核验示例', min_stock_quantity: null, min_stock_unit: null, purchase_unit: '瓶',
    purchase_pack_size: '1', opened_shelf_life_days: null, opened_shelf_life_hours: null,
    opening_policy: 'unknown', opening_rule_source: null, opening_rule_verified: null,
    verification_status: 'pending', data_source: 'import',
    status: 1, created_at: offsetDays(-20) + ' 09:00:00', updated_at: offsetDays(-5) + ' 10:00:00'
  }
]

/** 批次（BatchOut） */
export const batches = [
  { id: 1, material_id: 1, batch_no: '2506', certification_date: '2025-06-03', expiry_date: '2027-04-03', status: 1, verification_status: 'verified', data_source: 'certificate', remark: null },
  { id: 2, material_id: 3, batch_no: '2208', certification_date: '2022-08-01', expiry_date: '2025-01-04', status: 1, verification_status: 'verified', data_source: 'certificate', remark: '真实证书有效期，未篡改（过期拦截场景）' },
  { id: 4, material_id: 3, batch_no: '2502', certification_date: '2025-02-10', expiry_date: '2027-03-10', status: 1, verification_status: 'verified', data_source: 'certificate', remark: 'FEFO 首选' },
  { id: 5, material_id: 3, batch_no: '2507', certification_date: '2025-07-28', expiry_date: '2027-10-28', status: 1, verification_status: 'verified', data_source: 'certificate', remark: null },
  { id: 6, material_id: 3, batch_no: '2602', certification_date: '2026-02-01', expiry_date: '2028-03-01', status: 1, verification_status: 'verified', data_source: 'certificate', remark: null },
  { id: 7, material_id: 4, batch_no: '2504', certification_date: '2025-04-15', expiry_date: offsetDays(200), status: 1, verification_status: 'verified', data_source: 'certificate', remark: null },
  { id: 9, material_id: 7, batch_no: '25001', certification_date: '2025-01-20', expiry_date: offsetDays(300), status: 1, verification_status: 'verified', data_source: 'certificate', remark: '库存 1 瓶（库存不足场景）' },
  { id: 11, material_id: 6, batch_no: '2509', certification_date: '2025-09-01', expiry_date: offsetDays(400), status: 1, verification_status: 'verified', data_source: 'certificate', remark: null },
  { id: 20, material_id: 12, batch_no: '26041', certification_date: '2026-04-01', expiry_date: offsetDays(500), status: 1, verification_status: 'verified', data_source: 'certificate', remark: '容器挂载批次' },
  { id: 30, material_id: 5, batch_no: '2505', certification_date: '2025-05-01', expiry_date: offsetDays(20), status: 1, verification_status: 'verified', data_source: 'certificate', remark: '临期示例' },
  { id: 31, material_id: 8, batch_no: '2512', certification_date: null, expiry_date: null, status: 1, verification_status: 'pending', data_source: 'import', remark: '待核验批次' },
  { id: 36, material_id: 1, batch_no: 'DEMO-101-001', certification_date: offsetDays(-30), expiry_date: offsetDays(25), status: 1, verification_status: 'verified', data_source: 'demo', remark: '演示批次（动态有效期，非真实证书）' },
  { id: 37, material_id: 5, batch_no: 'DEMO-064-001', certification_date: offsetDays(-30), expiry_date: offsetDays(25), status: 1, verification_status: 'verified', data_source: 'demo', remark: '演示批次（动态有效期，非真实证书）' }
]

/** 库存卡（StockView） */
export const stocks = [
  { stock_id: 1, batch_id: 1, batch_no: '2506', material_id: 1, material_code: 'GBW(E) 130103', material_name: '无水乙醇中甲基对硫磷', quantity: 10, min_quantity: '3', location: '试剂柜A-01', expiry_date: '2027-04-03', days_to_expiry: 473, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 2, batch_id: 2, batch_no: '2208', material_id: 3, material_code: 'GBW(E) 130102', material_name: '异辛烷中正十六烷', quantity: 3, min_quantity: null, location: '试剂柜A-02', expiry_date: '2025-01-04', days_to_expiry: -711, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 3, batch_id: 4, batch_no: '2502', material_id: 3, material_code: 'GBW(E) 130102', material_name: '异辛烷中正十六烷', quantity: 5, min_quantity: '2', location: '试剂柜A-03', expiry_date: '2027-03-10', days_to_expiry: 449, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 4, batch_id: 5, batch_no: '2507', material_id: 3, material_code: 'GBW(E) 130102', material_name: '异辛烷中正十六烷', quantity: 4, min_quantity: null, location: '试剂柜A-04', expiry_date: '2027-10-28', days_to_expiry: 681, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 5, batch_id: 6, batch_no: '2602', material_id: 3, material_code: 'GBW(E) 130102', material_name: '异辛烷中正十六烷', quantity: 6, min_quantity: null, location: '试剂柜A-05', expiry_date: '2028-03-01', days_to_expiry: 806, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 6, batch_id: 7, batch_no: '2504', material_id: 4, material_code: 'GBW(E) 130104', material_name: '异辛烷中邻苯二甲酸二甲酯', quantity: 2, min_quantity: '3', location: '试剂柜B-01', expiry_date: offsetDays(200), days_to_expiry: 200, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 7, batch_id: 9, batch_no: '25001', material_id: 7, material_code: 'GBW(E) 130247', material_name: '乙腈中萘溶液', quantity: 1, min_quantity: '5', location: '试剂柜B-02', expiry_date: offsetDays(300), days_to_expiry: 300, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 8, batch_id: 11, batch_no: '2509', material_id: 6, material_code: 'GBW(E) 130245', material_name: '甲醇中苯系物混合溶液', quantity: 5, min_quantity: '2', location: '试剂柜B-03', expiry_date: offsetDays(400), days_to_expiry: 400, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 9, batch_id: 20, batch_no: '26041', material_id: 12, material_code: 'GBW(E) 130406', material_name: '甲醇中胆固醇溶液标准物质', quantity: 1, min_quantity: '1', location: '试剂柜C-01', expiry_date: offsetDays(500), days_to_expiry: 500, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'container' },
  { stock_id: 10, batch_id: 30, batch_no: '2505', material_id: 5, material_code: 'GBW(E) 082064', material_name: '偶氮苯/马拉硫磷双组分溶液', quantity: 4, min_quantity: '1', location: '试剂柜C-02', expiry_date: offsetDays(20), days_to_expiry: 20, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 11, batch_id: 31, batch_no: '2512', material_id: 8, material_code: 'GBW(E) 130199', material_name: '异辛烷中硬脂酸甲酯', quantity: 0, min_quantity: null, location: '试剂柜C-03', expiry_date: null, days_to_expiry: null, batch_status: 1, material_status: 1, verification_status: 'pending', quantity_status: 'pending_count', tracking_mode: 'bottle' },
  { stock_id: 12, batch_id: 36, batch_no: 'DEMO-101-001', material_id: 1, material_code: 'GBW(E) 130103', material_name: '无水乙醇中甲基对硫磷', quantity: 2, min_quantity: null, location: '试剂柜A-06', expiry_date: offsetDays(25), days_to_expiry: 25, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' },
  { stock_id: 13, batch_id: 37, batch_no: 'DEMO-064-001', material_id: 5, material_code: 'GBW(E) 082064', material_name: '偶氮苯/马拉硫磷双组分溶液', quantity: 2, min_quantity: null, location: '试剂柜C-04', expiry_date: offsetDays(25), days_to_expiry: 25, batch_status: 1, material_status: 1, verification_status: 'verified', quantity_status: 'confirmed', tracking_mode: 'bottle' }
]

/** 容器（ContainerOut） */
export const containers = [
  {
    id: 1, batch_id: 20, container_code: 'DEMO-C-001', initial_quantity: '100', remaining_quantity: '100',
    quantity_unit: 'mL', opened_at: null, opened_by: null, opened_expiry_date: null,
    effective_expiry_date: offsetDays(500), location: '试剂柜C-01', status: 1, status_name: '未开封',
    quantity_status: 'confirmed', low_quantity: '10', remark: '演示容器（场景5：使用 5mL → 剩 95mL）',
    batch_no: '26041', material_code: 'GBW(E) 130406', material_name: '甲醇中胆固醇溶液标准物质',
    batch_expiry_date: offsetDays(500), created_at: offsetDays(-30) + ' 09:00:00'
  }
]

/** 配套设备（DeviceOut） */
export const devices = [
  {
    id: 1, name: '气相色谱仪检定装置', device_type: '检定装置', asset_no: 'ZC-2019-001',
    metrology_code: 'JJG 700-2016', model: 'GC-2010Plus', manufacturer: '岛津', serial_no: 'C12066000123',
    owner_unit: '杭州市质量计量科学研究院', location: '色谱室101', manager: '张工',
    verify_range: '柱温箱、检测器', uncertainty: null, cert_no: '浙计考字(2025)第0118号',
    cert_valid_from: offsetDays(-275), cert_valid_to: offsetDays(90),
    verification_cycle_months: 12, last_verification_date: offsetDays(-275),
    next_verification_date: offsetDays(90), status: 1, verification_status: 'verified',
    data_source: 'device_certificate', remark: null
  },
  {
    id: 2, name: '液相色谱仪检定装置', device_type: '检定装置', asset_no: 'ZC-2020-002',
    metrology_code: 'JJG 705-2014', model: 'LC-20A', manufacturer: '岛津', serial_no: 'L12066000456',
    owner_unit: '杭州市质量计量科学研究院', location: '色谱室102', manager: '李工',
    verify_range: '泵流量、检测器', uncertainty: null, cert_no: '浙计考字(2025)第0119号',
    cert_valid_from: offsetDays(-275), cert_valid_to: offsetDays(90),
    verification_cycle_months: 12, last_verification_date: offsetDays(-275),
    next_verification_date: offsetDays(90), status: 1, verification_status: 'verified',
    data_source: 'device_certificate', remark: null
  },
  {
    id: 15, name: '演示装置-校准已过期', device_type: '检定装置', asset_no: 'ZC-2021-015',
    metrology_code: 'JJG 705-2014', model: 'DEMO-DEV', manufacturer: '演示', serial_no: 'DEMO-00015',
    owner_unit: '杭州市质量计量科学研究院', location: '演示室', manager: '王工',
    verify_range: '演示', uncertainty: null, cert_no: '浙计考字(2024)第0999号',
    cert_valid_from: offsetDays(-395), cert_valid_to: offsetDays(60),
    verification_cycle_months: 12, last_verification_date: offsetDays(-395),
    next_verification_date: offsetDays(-30), status: 1, verification_status: 'verified',
    data_source: 'demo', remark: '【演示】校准日期为演示模拟(demo)，非真实档案'
  },
  {
    id: 16, name: '紫外可见分光光度计检定装置', device_type: '检定装置', asset_no: 'ZC-2022-016',
    metrology_code: 'JJG 178-2007', model: 'UV-2600', manufacturer: '岛津', serial_no: 'U12066000789',
    owner_unit: '杭州市质量计量科学研究院', location: '光谱室201', manager: '陈工',
    verify_range: '波长准确度、透射比', uncertainty: null, cert_no: null,
    cert_valid_from: null, cert_valid_to: null,
    verification_cycle_months: 12, last_verification_date: null,
    next_verification_date: null, status: 1, verification_status: 'pending',
    data_source: 'manual', remark: '校准日期待补录示例'
  }
]

/** 检定项目（ProjectOut） */
export const projects = [
  { id: 1, code: 'JJG 700-2016', name: '气相色谱仪检定', category: '色谱', description: '柱效、分离度、检测器灵敏度', standard_code: 'JJG 700-2016', status: 1, verification_status: 'verified', data_source: 'manual', remark: null, created_at: offsetDays(-300) + ' 09:00:00' },
  { id: 2, code: 'JJG 705-2014', name: '液相色谱仪检定', category: '色谱', description: '泵流量、检测器', standard_code: 'JJG 705-2014', status: 1, verification_status: 'verified', data_source: 'manual', remark: null, created_at: offsetDays(-300) + ' 09:00:00' },
  { id: 3, code: 'DEMO-SHORT', name: '演示任务-库存不足', category: '演示', description: '需要 10 瓶但库存只有 1 瓶', standard_code: null, status: 1, verification_status: 'verified', data_source: 'demo', remark: '场景4', created_at: offsetDays(-30) + ' 09:00:00' },
  { id: 4, code: 'DEMO-DEVCAL', name: '演示任务-设备校准过期', category: '演示', description: '配套设备校准已过期，任务阻断', standard_code: null, status: 1, verification_status: 'verified', data_source: 'demo', remark: '场景9', created_at: offsetDays(-30) + ' 09:00:00' }
]

/** 项目与物质关联 */
export const projectMaterials = [
  { project_id: 1, material_id: 1, requirement_type: 'required', expected_usage: '1', usage_unit: '瓶', concentration_requirement: '10.3 ng/µL', basis: 'JJG 700-2016 柱效与分离度' },
  { project_id: 1, material_id: 3, requirement_type: 'required', expected_usage: '1', usage_unit: '瓶', concentration_requirement: '5.00 mg/L', basis: 'JJG 700-2016 柱效与分离度' },
  { project_id: 2, material_id: 6, requirement_type: 'required', expected_usage: '1', usage_unit: '瓶', concentration_requirement: '5.00 mg/L', basis: 'JJG 705-2014 泵流量' },
  { project_id: 2, material_id: 7, requirement_type: 'required', expected_usage: '1', usage_unit: '瓶', concentration_requirement: '10.0 µg/mL', basis: 'JJG 705-2014 检测器' },
  { project_id: 3, material_id: 7, requirement_type: 'required', expected_usage: '10', usage_unit: '瓶', concentration_requirement: null, basis: '演示：需 10 瓶' },
  { project_id: 4, material_id: 6, requirement_type: 'required', expected_usage: '1', usage_unit: '瓶', concentration_requirement: null, basis: '演示：物质充足但设备过期' }
]

/** 项目与设备关联 */
export const projectDevices = [
  { project_id: 1, device_id: 1 },
  { project_id: 2, device_id: 2 },
  { project_id: 3, device_id: 2 },
  { project_id: 4, device_id: 15 }
]

/** 证书（CertificateOut） */
export const certificates = [
  { id: 1, batch_id: 1, batch_no: '2506', material_code: 'GBW(E) 130103', material_name: '无水乙醇中甲基对硫磷', cert_version: '2.0', cert_no: '国制标计字(2025)第0312号', file_path: 'attachments/GBW(E)130103-2506.pdf', original_filename: 'GBW(E)130103-气相色谱仪检定用标准物质-2506.pdf', file_sha256: 'a3f5c8e2d1b4f7a9c6e0d2b8f4a1c7e9d3b5f8a2c6e0d4b7f9a1c3e5d8b2f4', file_size: 286400, issued_by: '中国计量科学研究院', issued_date: '2025-06-03', is_current: 1, duplicate_of_id: null, verification_status: 'verified', data_source: 'certificate', created_at: offsetDays(-400) + ' 09:00:00' },
  { id: 2, batch_id: 4, batch_no: '2502', material_code: 'GBW(E) 130102', material_name: '异辛烷中正十六烷', cert_version: '2.0', cert_no: '国制标计字(2025)第0188号', file_path: 'attachments/GBW(E)130102-2502.pdf', original_filename: 'GBW(E)130102-2502.pdf', file_sha256: 'b7d2e4f6a8c0e2d4f6a8b0c2e4f6a8d0b2c4e6f8a0d2b4c6e8f0a2d4b6c8e0', file_size: 312000, issued_by: '中国计量科学研究院', issued_date: '2025-02-10', is_current: 1, duplicate_of_id: null, verification_status: 'verified', data_source: 'certificate', created_at: offsetDays(-380) + ' 09:00:00' },
  { id: 3, batch_id: 2, batch_no: '2208', material_code: 'GBW(E) 130102', material_name: '异辛烷中正十六烷', cert_version: '1.0', cert_no: '国制标计字(2022)第0905号', file_path: 'attachments/GBW(E)130102-2208.pdf', original_filename: 'GBW(E)130102-2208.pdf', file_sha256: 'c9e1f3a5b7d9e1f3a5c7b9d1e3f5a7c9b1d3e5f7a9c1b3d5e7f9a1c3b5d7e9', file_size: 298000, issued_by: '中国计量科学研究院', issued_date: '2022-08-01', is_current: 1, duplicate_of_id: null, verification_status: 'verified', data_source: 'certificate', created_at: offsetDays(-900) + ' 09:00:00' },
  { id: 4, batch_id: 31, batch_no: '2512', material_code: 'GBW(E) 130199', material_name: '异辛烷中硬脂酸甲酯', cert_version: '2.0', cert_no: '国制标计字(2025)第1201号', file_path: 'attachments/GBW(E)130199-2512.pdf', original_filename: 'GBW(E)130199-2512.pdf', file_sha256: 'd0f2a4b6c8e0f2a4b6d8c0e2f4a6b8d0c2e4f6a8b0d2c4e6f8a0b2d4c6e8f0', file_size: 275000, issued_by: '中国计量科学研究院', issued_date: '2025-12-01', is_current: 1, duplicate_of_id: null, verification_status: 'pending_extraction', data_source: 'certificate', created_at: offsetDays(-2) + ' 09:00:00' },
  { id: 5, batch_id: 20, batch_no: '26041', material_code: 'GBW(E) 130406', material_name: '甲醇中胆固醇溶液标准物质', cert_version: '2.0', cert_no: '国制标计字(2026)第0066号', file_path: 'attachments/GBW(E)130406-26041.pdf', original_filename: 'GBW(E)130406-26041.pdf', file_sha256: 'e1a3b5c7d9f1a3b5c7e9d1f3a5b7c9e1d3f5a7b9c1e3d5f7a9b1c3e5d7f9a1', file_size: 264000, issued_by: '中国计量科学研究院', issued_date: '2026-04-01', is_current: 1, duplicate_of_id: null, verification_status: 'pending', data_source: 'certificate', created_at: offsetDays(-1) + ' 09:00:00' }
]

/** 批次定值（BatchValueOut） */
export const batchValues = [
  { id: 1, batch_id: 1, component: null, standard_value: '10.3', value_unit: 'ng/µL', uncertainty: '2', uncertainty_type: 'relative', uncertainty_unit: '%', coverage_factor: 'k=2', wavelength: null, temperature: null, condition_note: null },
  { id: 2, batch_id: 4, component: null, standard_value: '5.00', value_unit: 'mg/L', uncertainty: '2', uncertainty_type: 'relative', uncertainty_unit: '%', coverage_factor: 'k=2', wavelength: null, temperature: null, condition_note: null },
  { id: 3, batch_id: 30, component: '偶氮苯', standard_value: '10.0', value_unit: 'ng/µL', uncertainty: '3', uncertainty_type: 'relative', uncertainty_unit: '%', coverage_factor: 'k=2', wavelength: '254 nm', temperature: '20℃', condition_note: '带宽 4nm' },
  { id: 4, batch_id: 30, component: '马拉硫磷', standard_value: '10.1', value_unit: 'ng/µL', uncertainty: '3', uncertainty_type: 'relative', uncertainty_unit: '%', coverage_factor: 'k=2', wavelength: '254 nm', temperature: '20℃', condition_note: '带宽 4nm' }
]

/** 多组分（现行 + 历史） */
export const materialComponents = {
  5: {
    material_id: 5,
    material_code: 'GBW(E) 082064',
    material_name: '偶氮苯/马拉硫磷双组分溶液',
    note: '该物质 standard_value 为空（双组分），请看下方组分',
    current: [
      { component: '偶氮苯', standard_value: '10.0', value_unit: 'ng/µL', uncertainty: '3', coverage_factor: 'k=2', batch_no: '2505', cert_no: '国制标计字(2025)第0501号', is_current: 1 },
      { component: '马拉硫磷', standard_value: '10.1', value_unit: 'ng/µL', uncertainty: '3', coverage_factor: 'k=2', batch_no: '2505', cert_no: '国制标计字(2025)第0501号', is_current: 1 }
    ],
    history: [
      { component: '偶氮苯', standard_value: '9.8', value_unit: 'ng/µL', uncertainty: '3', coverage_factor: 'k=2', batch_no: '2301', cert_no: '国制标计字(2023)第0012号', is_current: 0 },
      { component: '马拉硫磷', standard_value: '9.9', value_unit: 'ng/µL', uncertainty: '3', coverage_factor: 'k=2', batch_no: '2301', cert_no: '国制标计字(2023)第0012号', is_current: 0 }
    ]
  }
}

/** 场景7：物质 1 近 60 天每日领用 1 瓶（对齐后端演示口径），每 20 天入库 20 瓶 */
function scenario7Logs() {
  const rows = []
  let q = 10
  let id = 900
  for (let d = 60; d >= 1; d--) {
    if (d % 20 === 0) {
      rows.push({
        id: id++, batch_id: 1, container_id: null, change_type: 1, change_type_name: '入库',
        quantity: '20', quantity_unit: '瓶', before_quantity: String(q), after_quantity: String(q + 20),
        operator: 'admin', handled_by: '小李', purpose: '采购到货', reason: null, task: null, data_source: 'demo',
        created_at: offsetDays(-d) + ' 09:00:00', material_name: '无水乙醇中甲基对硫磷', batch_no: '2506'
      })
      q += 20
    }
    rows.push({
      id: id++, batch_id: 1, container_id: null, change_type: 2, change_type_name: '领用·使用',
      quantity: '1', quantity_unit: '瓶', before_quantity: String(q), after_quantity: String(q - 1),
      operator: 'xiaowang', handled_by: '小王', purpose: '气相色谱仪检定', reason: null,
      task: 'JD-2026-0' + String(1000 + d), data_source: 'demo',
      created_at: offsetDays(-d) + ' 14:00:00', material_name: '无水乙醇中甲基对硫磷', batch_no: '2506'
    })
    q -= 1
  }
  return rows
}

/** 库存流水（StockLogView） */
export const stockLogs = [
  ...scenario7Logs(),
  { id: 1, batch_id: 1, container_id: null, change_type: 1, change_type_name: '入库', quantity: '10', quantity_unit: '瓶', before_quantity: '0', after_quantity: '10', operator: 'admin', handled_by: '小王', purpose: '采购到货', reason: null, task: null, data_source: 'demo', created_at: offsetDays(-60) + ' 09:30:00', material_name: '无水乙醇中甲基对硫磷', batch_no: '2506' },
  { id: 2, batch_id: 1, container_id: null, change_type: 2, change_type_name: '领用·使用', quantity: '1', quantity_unit: '瓶', before_quantity: '11', after_quantity: '10', operator: 'xiaowang', handled_by: '小王', purpose: '气相色谱仪检定', reason: null, task: 'JD-2026-0001', data_source: 'demo', created_at: offsetDays(-45) + ' 14:20:00', material_name: '无水乙醇中甲基对硫磷', batch_no: '2506' },
  { id: 3, batch_id: 1, container_id: null, change_type: 2, change_type_name: '领用·使用', quantity: '1', quantity_unit: '瓶', before_quantity: '12', after_quantity: '11', operator: 'xiaowang', handled_by: '小王', purpose: '气相色谱仪检定', reason: null, task: 'JD-2026-0002', data_source: 'demo', created_at: offsetDays(-30) + ' 10:15:00', material_name: '无水乙醇中甲基对硫磷', batch_no: '2506' },
  { id: 4, batch_id: 4, container_id: null, change_type: 1, change_type_name: '入库', quantity: '5', quantity_unit: '瓶', before_quantity: '0', after_quantity: '5', operator: 'admin', handled_by: '小李', purpose: '采购到货', reason: null, task: null, data_source: 'demo', created_at: offsetDays(-25) + ' 11:00:00', material_name: '异辛烷中正十六烷', batch_no: '2502' },
  { id: 5, batch_id: 7, container_id: null, change_type: 5, change_type_name: '盘点', quantity: '2', quantity_unit: '瓶', before_quantity: '2', after_quantity: '2', operator: 'admin', handled_by: '管理员', purpose: null, reason: '月度盘点', task: null, data_source: 'demo', created_at: offsetDays(-15) + ' 16:00:00', material_name: '异辛烷中邻苯二甲酸二甲酯', batch_no: '2504' },
  { id: 6, batch_id: 20, container_id: 1, change_type: 6, change_type_name: '开瓶', quantity: '0', quantity_unit: 'mL', before_quantity: '100', after_quantity: '100', operator: 'xiaowang', handled_by: '小王', purpose: null, reason: '检定任务需要', task: 'JD-2026-0003', data_source: 'demo', created_at: offsetDays(-8) + ' 09:10:00', material_name: '甲醇中胆固醇溶液标准物质', batch_no: '26041' },
  { id: 7, batch_id: 2, container_id: null, change_type: 3, change_type_name: '报废', quantity: '1', quantity_unit: '瓶', before_quantity: '4', after_quantity: '3', operator: 'admin', handled_by: '管理员', purpose: null, reason: '已过期，按规定报废', task: null, data_source: 'demo', created_at: offsetDays(-5) + ' 15:30:00', material_name: '异辛烷中正十六烷', batch_no: '2208' },
  { id: 8, batch_id: 11, container_id: null, change_type: 2, change_type_name: '领用·使用', quantity: '2', quantity_unit: '瓶', before_quantity: '7', after_quantity: '5', operator: 'xiaowang', handled_by: '小李', purpose: '液相色谱仪检定', reason: null, task: 'JD-2026-0004', data_source: 'demo', created_at: offsetDays(-2) + ' 13:45:00', material_name: '甲醇中苯系物混合溶液', batch_no: '2509' }
]

/** 审计日志（AuditLogOut） */
export const auditLogs = [
  { id: 1, user_id: 1, username_snapshot: 'admin', action: 'stock_in', target_type: 'stock', target_id: 1, reason: null, request_id: 'a1b2c3d4-0001', source: 'web', created_at: offsetDays(-60) + ' 09:30:00', before_data: null, after_data: '{"quantity":"10"}' },
  { id: 2, user_id: 2, username_snapshot: 'xiaowang', action: 'stock_out', target_type: 'stock', target_id: 1, reason: null, request_id: 'a1b2c3d4-0002', source: 'web', created_at: offsetDays(-45) + ' 14:20:00', before_data: '{"quantity":"11"}', after_data: '{"quantity":"10"}' },
  { id: 3, user_id: 2, username_snapshot: 'xiaowang', action: 'stock_out', target_type: 'stock', target_id: 1, reason: null, request_id: 'a1b2c3d4-0003', source: 'web', created_at: offsetDays(-30) + ' 10:15:00', before_data: '{"quantity":"12"}', after_data: '{"quantity":"11"}' },
  { id: 4, user_id: 1, username_snapshot: 'admin', action: 'stock_check', target_type: 'stock', target_id: 6, reason: '月度盘点', request_id: 'a1b2c3d4-0004', source: 'web', created_at: offsetDays(-15) + ' 16:00:00', before_data: '{"quantity_status":"pending_count"}', after_data: '{"quantity_status":"confirmed","quantity":"2"}' },
  { id: 5, user_id: 2, username_snapshot: 'xiaowang', action: 'container_open', target_type: 'container', target_id: 1, reason: '检定任务需要', request_id: 'a1b2c3d4-0005', source: 'web', created_at: offsetDays(-8) + ' 09:10:00', before_data: '{"status":1}', after_data: '{"status":2}' },
  { id: 6, user_id: 1, username_snapshot: 'admin', action: 'stock_scrap', target_type: 'stock', target_id: 2, reason: '已过期，按规定报废', request_id: 'a1b2c3d4-0006', source: 'web', created_at: offsetDays(-5) + ' 15:30:00', before_data: '{"quantity":"4"}', after_data: '{"quantity":"3"}' },
  { id: 7, user_id: 1, username_snapshot: 'admin', action: 'material_create', target_type: 'material', target_id: 8, reason: null, request_id: 'a1b2c3d4-0007', source: 'web', created_at: offsetDays(-20) + ' 09:00:00', before_data: null, after_data: '{"code":"GBW(E) 130199"}' },
  { id: 8, user_id: 1, username_snapshot: 'admin', action: 'alert_run', target_type: 'alert', target_id: null, reason: null, request_id: 'a1b2c3d4-0008', source: 'scheduler', created_at: offsetDays(-1) + ' 08:00:00', before_data: null, after_data: '{"created":6}' }
]

/** 用户（UserOut） */
export const users = [
  { id: 1, username: 'admin', real_name: '张管理', role: 1, role_name: '管理员', status: 1, last_login_at: offsetDays(0) + ' 08:30:00', created_at: offsetDays(-400) + ' 09:00:00' },
  { id: 2, username: 'xiaowang', real_name: '小王', role: 2, role_name: '操作员', status: 1, last_login_at: offsetDays(-1) + ' 14:00:00', created_at: offsetDays(-300) + ' 09:00:00' },
  { id: 3, username: 'guest', real_name: '访客', role: 3, role_name: '查询员', status: 1, last_login_at: offsetDays(-3) + ' 10:00:00', created_at: offsetDays(-200) + ' 09:00:00' }
]

/** 预警事件（AlertEventOut） */
export const alertEvents = [
  { id: 1, alert_type: 'expired', severity: 'critical', target_type: 'batch', target_id: 2, status: 'open', title: '批次已过期', message: 'GBW(E) 130102 批次 2208 已于 2025-01-04 过期', first_seen_at: offsetDays(-30) + ' 08:00:00', last_seen_at: offsetDays(0) + ' 08:00:00', resolved_at: null, acknowledged_at: null, handled_at: null, handled_by: null },
  { id: 2, alert_type: 'low_stock_batch', severity: 'warning', target_type: 'batch', target_id: 7, status: 'open', title: '批次低库存', message: 'GBW(E) 130104 批次 2504 库存 2 瓶 ≤ 下限 3 瓶', first_seen_at: offsetDays(-10) + ' 08:00:00', last_seen_at: offsetDays(0) + ' 08:00:00', resolved_at: null, acknowledged_at: null, handled_at: null, handled_by: null },
  { id: 3, alert_type: 'low_stock_batch', severity: 'warning', target_type: 'batch', target_id: 9, status: 'open', title: '批次低库存', message: 'GBW(E) 130247 批次 25001 库存 1 瓶 ≤ 下限 5 瓶', first_seen_at: offsetDays(-10) + ' 08:00:00', last_seen_at: offsetDays(0) + ' 08:00:00', resolved_at: null, acknowledged_at: null, handled_at: null, handled_by: null },
  { id: 4, alert_type: 'expiring_30', severity: 'warning', target_type: 'batch', target_id: 30, status: 'open', title: '30天内到期', message: 'GBW(E) 082064 批次 2505 将于 ' + offsetDays(20) + ' 到期', first_seen_at: offsetDays(-5) + ' 08:00:00', last_seen_at: offsetDays(0) + ' 08:00:00', resolved_at: null, acknowledged_at: null, handled_at: null, handled_by: null },
  { id: 5, alert_type: 'expiring_30', severity: 'warning', target_type: 'batch', target_id: 36, status: 'open', title: '30天内到期', message: 'GBW(E) 130103 批次 DEMO-101-001 将于 ' + offsetDays(25) + ' 到期', first_seen_at: offsetDays(-5) + ' 08:00:00', last_seen_at: offsetDays(0) + ' 08:00:00', resolved_at: null, acknowledged_at: null, handled_at: null, handled_by: null },
  { id: 6, alert_type: 'pending_count', severity: 'info', target_type: 'batch', target_id: 31, status: 'open', title: '库存待盘点', message: 'GBW(E) 130199 批次 2512 数量未知，需盘点确认', first_seen_at: offsetDays(-3) + ' 08:00:00', last_seen_at: offsetDays(0) + ' 08:00:00', resolved_at: null, acknowledged_at: null, handled_at: null, handled_by: null },
  { id: 7, alert_type: 'device_calibration_expired', severity: 'critical', target_type: 'device', target_id: 15, status: 'open', title: '设备校准过期', message: '演示装置-校准已过期 校准有效期已于 ' + offsetDays(-30) + ' 届满', first_seen_at: offsetDays(-30) + ' 08:00:00', last_seen_at: offsetDays(0) + ' 08:00:00', resolved_at: null, acknowledged_at: null, handled_at: null, handled_by: null }
]

/** 演示账号（仅演示库） */
export const demoAccounts = [
  { username: 'admin', password: 'admin123', role: 1, role_name: '管理员', real_name: '张管理' },
  { username: 'xiaowang', password: 'op123', role: 2, role_name: '操作员', real_name: '小王' },
  { username: 'guest', password: 'view123', role: 3, role_name: '查询员', real_name: '访客' }
]

/** 消耗统计（ConsumptionRow） */
export const consumption = [
  { month: offsetDays(-150).slice(0, 7), in_qty: '12', out_qty: '3', scrap_qty: '0' },
  { month: offsetDays(-120).slice(0, 7), in_qty: '8', out_qty: '4', scrap_qty: '0' },
  { month: offsetDays(-90).slice(0, 7), in_qty: '10', out_qty: '5', scrap_qty: '1' },
  { month: offsetDays(-60).slice(0, 7), in_qty: '6', out_qty: '4', scrap_qty: '0' },
  { month: offsetDays(-30).slice(0, 7), in_qty: '9', out_qty: '6', scrap_qty: '0' },
  { month: T.slice(0, 7), in_qty: '5', out_qty: '2', scrap_qty: '0' }
]

/** 按项目统计 */
export const byProject = [
  { project_id: 1, project_name: '气相色谱仪检定', out_qty: '9', task_count: 9 },
  { project_id: 2, project_name: '液相色谱仪检定', out_qty: '5', task_count: 5 },
  { project_id: 3, project_name: '演示任务-库存不足', out_qty: '0', task_count: 0 },
  { project_id: 4, project_name: '演示任务-设备校准过期', out_qty: '0', task_count: 0 }
]

/** 按操作人统计 */
export const byOperator = [
  { operator: '小王', out_qty: '14', in_qty: '10', scrap_qty: '0' },
  { operator: '小李', out_qty: '6', in_qty: '5', scrap_qty: '0' },
  { operator: '管理员', out_qty: '0', in_qty: '35', scrap_qty: '1' }
]

/** 在途采购 */
export const inTransit = [
  { id: 1, material_id: 4, material_code: 'GBW(E) 130104', material_name: '异辛烷中邻苯二甲酸二甲酯', quantity: '6', unit: '瓶', po_no: 'CG-2026-0012', expected_date: offsetDays(15), status: 'in_transit', remark: null },
  { id: 2, material_id: 7, material_code: 'GBW(E) 130247', material_name: '乙腈中萘溶液', quantity: '10', unit: '瓶', po_no: 'CG-2026-0013', expected_date: offsetDays(20), status: 'in_transit', remark: null }
]

/** 数据质量问题清单 */
export const qualityIssues = [
  { level: 'P1', check: 'batch_expiry_missing', message: '批次 2512 缺少有效期（证书待识别）', target: 'batch:31' },
  { level: 'P2', check: 'material_verification_pending', message: '物质 GBW(E) 130199 尚未完成核验', target: 'material:8' },
  { level: 'P2', check: 'device_calibration_unknown', message: '设备「紫外可见分光光度计检定装置」校准日期待补录', target: 'device:16' },
  { level: 'INFO', check: 'stock_pending_count', message: '1 个批次库存待盘点', target: 'stock:11' }
]

/** 单位换算 */
export const unitConversions = [
  { id: 1, from_unit: '瓶', to_unit: 'mL', factor: '2', material_id: 12, remark: '130406 每瓶 2mL' },
  { id: 2, from_unit: '瓶', to_unit: 'mL', factor: '1', material_id: null, remark: '通用：1mL/瓶' }
]

export const DEMO_TODAY = T
