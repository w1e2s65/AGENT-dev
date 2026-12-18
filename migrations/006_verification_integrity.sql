-- ============================================================
-- 迁移 006（V2.3）：核验依据与意见字段
-- 为 batch_value/material/batch/project 增加 verified_basis/verified_note，
-- 用于记录真实人工核验的核验依据与核验意见（与 verified_by/verified_at 配套）。
-- 程序自动导入/自动来源核对不写核验人，只写核验状态（source_checked/machine_extracted）。
-- 幂等：依赖 001 的 zmig_* 过程；不修改 001~005 及其校验和。
-- ============================================================
USE stdmaterial;

CALL zmig_add_col('batch_value','verified_basis','VARCHAR(255) DEFAULT NULL COMMENT ''核验依据（如：对照原件第2页表1）''');
CALL zmig_add_col('batch_value','verified_note','VARCHAR(255) DEFAULT NULL COMMENT ''核验意见''');
CALL zmig_add_col('material','verified_basis','VARCHAR(255) DEFAULT NULL COMMENT ''核验依据''');
CALL zmig_add_col('material','verified_note','VARCHAR(255) DEFAULT NULL COMMENT ''核验意见''');
CALL zmig_add_col('batch','verified_basis','VARCHAR(255) DEFAULT NULL');
CALL zmig_add_col('batch','verified_note','VARCHAR(255) DEFAULT NULL');
CALL zmig_add_col('project','verified_basis','VARCHAR(255) DEFAULT NULL');
CALL zmig_add_col('project','verified_note','VARCHAR(255) DEFAULT NULL');
