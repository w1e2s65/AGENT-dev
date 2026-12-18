-- ============================================================
-- 演示数据（seed）—— 全部来自桌面两份真实证书
-- 1. GBW(E)130103 标准物质证书（批次 2506，有效期至 2027-04-03）
-- 2. 201902 气相色谱仪检定装置 计量标准考核证书（2015~2019）
-- 执行方式：mysql -u root -p stdmaterial < seed.sql
--          （先执行 schema.sql 建表）
-- ============================================================

USE stdmaterial;

-- ---------- 标准物质主表 ----------
-- 1号：GBW(E) 130103，证书字段齐全
INSERT INTO material
    (id, code, name, name_en, cas_no, standard_value, value_unit,
     rel_uncertainty, uncertainty_note, category, producer, producer_phone,
     pack_spec, storage_condition, hazard_note)
VALUES
    (1, 'GBW(E) 130103', '无水乙醇中甲基对硫磷', 'Methylparathion in Ethanol',
     '298-00-0', 10.3, 'ng/uL', 3.000, 'k=2', '国家二级',
     '中国计量科学研究院', '010-64524710',
     '1mL/瓶（2mL棕色安瓿瓶熔封）', '低温、避光',
     '有毒有害物质，使用时应注意防护，避免吸入或与皮肤接触；剩余溶液置于专门废液瓶集中处理');

-- 2~5号：计量标准考核证书（201902气相色谱仪检定装置）上列出的配套标准物质
-- 编号考核证书上未给出，置 NULL，remark 登记待补录
INSERT INTO material
    (id, code, name, standard_value, value_unit, rel_uncertainty, uncertainty_note, remark)
VALUES
    (2, NULL, '甲苯中苯',              5.0,    'mg/mL', 3.000, 'k=2', '编号待补录（见201902考核证书）'),
    (3, NULL, '异辛烷中正十六烷',      100.0,  'ng/mL', 3.000, 'k=2', '编号待补录（见201902考核证书）'),
    (4, NULL, '异辛烷中丙体六六六',    101.0,  'ng/mL', 3.000, 'k=2', '编号待补录（见201902考核证书）'),
    (5, NULL, '异辛烷中偶氮苯-马拉硫磷', 10.1, 'ng/uL', 3.000, 'k=2', '编号待补录（见201902考核证书）；马拉硫磷 8.68 ng/uL');

-- ---------- 批次表 ----------
INSERT INTO batch
    (id, material_id, batch_no, certification_date, expiry_date, status, remark)
VALUES
    (1, 1, '2506', '2025-04-04', '2027-04-03', 1, '定值日期 2025年04月04日');

-- ---------- 证书表 ----------
INSERT INTO certificate
    (id, batch_id, cert_version, file_path, issued_by, issued_date)
VALUES
    (1, 1, '2.0',
     'attachments/GBW(E)130103-气相色谱仪检定用标准物质(甲基对硫磷-无水乙醇溶液)-2506-2704(1).pdf',
     '中国计量科学研究院', '2025-04-04');

-- ---------- 库存表 ----------
INSERT INTO stock (id, batch_id, quantity, min_quantity, location)
VALUES
    (1, 1, 5, 2, '低温柜A-01');

-- ---------- 出入库流水表 ----------
-- 演示消耗历史：2026-06 入库17瓶，之后每月领用2瓶（王小明，气相色谱仪检定任务）
-- 现存 = 17 - 2x6 = 5 瓶，与库存表一致
INSERT INTO stock_log (batch_id, change_type, quantity, operator, purpose, task, request_id, created_at)
VALUES
    (1, 1, 17, '王小明', '首批采购入库', NULL, NULL, '2026-06-01 09:30:00'),
    (1, 2, 2, '王小明', '检定领用', '某食品企业气相色谱仪检定', NULL, '2026-06-10 14:00:00'),
    (1, 2, 2, '王小明', '检定领用', '某环境监测站气相色谱仪检定', NULL, '2026-07-08 10:20:00'),
    (1, 2, 2, '王小明', '检定领用', '某乳业公司气相色谱仪检定', NULL, '2026-08-12 15:40:00'),
    (1, 2, 2, '王小明', '检定领用', '某农产品检测中心气相色谱仪检定', NULL, '2026-09-09 09:10:00'),
    (1, 2, 2, '王小明', '检定领用', '某药企气相色谱仪检定', NULL, '2026-10-14 11:30:00'),
    (1, 2, 2, '王小明', '检定领用', '某质检所气相色谱仪检定', NULL, '2026-11-11 16:00:00');

-- ---------- 系统用户表（F6 权限演示账号） ----------
-- 3 个演示账号（管理员/操作员/查询员），初始密码由初始化说明发放；
-- 正式环境请立即修改初始密码（POST /api/users/{id}/reset-password）。
-- 默认不开启鉴权；开启方式见 README / .env.example。
INSERT INTO sys_user (id, username, password_hash, salt, real_name, role, status)
VALUES
    (1, 'admin',    '69eea49f09ac63cd016ece5028f73ec3058ebde1d6b0e8a48b32dfb7203d41d5', 's0001', '系统管理员', 1, 1),
    (2, 'xiaowang', '28158ee837150bf46e036f1ce937acb5199214170aefa5675075a08cc67629a3', 's0002', '王小明', 2, 1),
    (3, 'guest',    'd585e1dc9b812c1abc3634f86eb77d45449714bc44dda79be926612b84963501', 's0003', '查询账号', 3, 1);

-- ---------- 仪器/检定装置表 ----------
-- 来自 201902 计量标准考核证书：[2004]浙量标杭证字第074号
INSERT INTO device
    (id, name, asset_no, metrology_code, owner_unit, verify_range, uncertainty,
     cert_valid_from, cert_valid_to, status)
VALUES
    (1, '气相色谱仪检定装置', '201902', '46116907',
     '杭州市质量技术监督检测院',
     '标准物质：甲苯中苯5.0mg/mL；异辛烷中正十六烷100ng/mL；无水乙醇中甲基对硫磷10.0ng/uL；异辛烷中丙体六六六101ng/mL；异辛烷中偶氮苯10.1ng/uL、马拉硫磷8.68ng/uL；温度：(0~300)℃',
     '标准物质 3%，k=2；工业热电阻 B级',
     '2015-02-10', '2019-02-09', 1);

-- ---------- 仪器-物资关联表 ----------
INSERT INTO device_material (device_id, material_id, usage_note)
VALUES
    (1, 1, 'FPD 检测器检定/校准用，考核证书浓度 10.0 ng/uL'),
    (1, 2, '检定用（考核证书：甲苯中苯 5.0 mg/mL）'),
    (1, 3, '检定用（考核证书：异辛烷中正十六烷 100 ng/mL）'),
    (1, 4, '检定用（考核证书：异辛烷中丙体六六六 101 ng/mL）'),
    (1, 5, '检定用（考核证书：偶氮苯 10.1 ng/uL / 马拉硫磷 8.68 ng/uL）');
