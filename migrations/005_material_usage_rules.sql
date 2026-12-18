-- ============================================================
-- 迁移 005（V2.3）：物质/批次 开瓶使用规则 + 最小取样量 + 容器时间级字段
-- - material/batch 增加 opening_policy、opened_shelf_life_hours/minutes、
--   opening_rule_source、opening_rule_verified（开瓶规则与来源/核验）；
-- - material/batch 增加 min_sample_value/min_sample_unit/min_sample_source/min_sample_page（最小取样量）；
-- - container 增加 opened_expiry_at、first_used_at、last_used_at、discarded_at（时间级生命周期）。
-- 幂等：依赖 001 的 zmig_* 过程；不修改 001~004 及其校验和。
-- ============================================================
USE stdmaterial;

-- 物质级开瓶规则
CALL zmig_add_col('material','opening_policy','VARCHAR(32) DEFAULT NULL COMMENT ''single_use/immediate_use/time_limited/reusable/unknown''');
CALL zmig_add_col('material','opened_shelf_life_hours','INT UNSIGNED DEFAULT NULL COMMENT ''开瓶后限时使用（小时）''');
CALL zmig_add_col('material','opened_shelf_life_minutes','INT UNSIGNED DEFAULT NULL COMMENT ''开瓶后限时使用（分钟，与小时相加）''');
CALL zmig_add_col('material','opening_rule_source','VARCHAR(255) DEFAULT NULL COMMENT ''开瓶规则来源（证书/页码/业务确认）''');
CALL zmig_add_col('material','opening_rule_verified','VARCHAR(32) DEFAULT NULL COMMENT ''开瓶规则核验状态''');
CALL zmig_add_col('material','min_sample_value','DECIMAL(24,12) DEFAULT NULL COMMENT ''最小取样数值''');
CALL zmig_add_col('material','min_sample_unit','VARCHAR(16) DEFAULT NULL COMMENT ''最小取样单位''');
CALL zmig_add_col('material','min_sample_source','VARCHAR(255) DEFAULT NULL COMMENT ''最小取样来源（证书/页码）''');
CALL zmig_add_col('material','min_sample_page','VARCHAR(16) DEFAULT NULL COMMENT ''最小取样所在页码''');

-- 批次级开瓶规则（覆盖物质级）
CALL zmig_add_col('batch','opening_policy','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('batch','opened_shelf_life_hours','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('batch','opened_shelf_life_minutes','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('batch','opening_rule_source','VARCHAR(255) DEFAULT NULL');
CALL zmig_add_col('batch','opening_rule_verified','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('batch','min_sample_value','DECIMAL(24,12) DEFAULT NULL');
CALL zmig_add_col('batch','min_sample_unit','VARCHAR(16) DEFAULT NULL');
CALL zmig_add_col('batch','min_sample_source','VARCHAR(255) DEFAULT NULL');
CALL zmig_add_col('batch','min_sample_page','VARCHAR(16) DEFAULT NULL');

-- 容器时间级生命周期（保留 opened_expiry_date 兼容）
CALL zmig_add_col('container','opened_expiry_at','DATETIME DEFAULT NULL COMMENT ''开瓶有效截止时间（精确到秒，与批次有效期取较早者）''');
CALL zmig_add_col('container','first_used_at','DATETIME DEFAULT NULL COMMENT ''首次实际使用时间''');
CALL zmig_add_col('container','last_used_at','DATETIME DEFAULT NULL COMMENT ''最近使用时间''');
CALL zmig_add_col('container','discarded_at','DATETIME DEFAULT NULL COMMENT ''报废/待处置时间''');
