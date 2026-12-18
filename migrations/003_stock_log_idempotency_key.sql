-- ============================================================
-- 迁移 003（v2.1）：stock_log 幂等参数一致性
-- 新增 idempotency_key：保存完整业务参数哈希（类型/对象/数量/单位/任务/用途/经手人/原因等），
-- 同一 request_id 重试时严格比较：相同返回原始结果，不同返回 409。
-- 历史流水（该列 NULL）保持宽松兼容：同 request_id 重试直接返回原始结果。
-- 依赖：001 建立的 zmig_add_col / zmig_add_index 过程。
-- ============================================================
USE stdmaterial;

CALL zmig_add_col('stock_log','idempotency_key','CHAR(64) DEFAULT NULL COMMENT ''完整业务参数哈希''');
CALL zmig_add_index('stock_log','idx_log_idem','(idempotency_key)');
