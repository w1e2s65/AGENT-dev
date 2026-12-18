-- ============================================================
-- 迁移 009（V2.3.2）：人工核验待确认请求表
-- 用途：当“用户已确认”的核验来源无法对应到已登录且有业务核验权限的账号时，
-- 不写入人工核验人/不伪造签字，而是生成一条 pending 请求；
-- 待有权限账号（管理员）登录后通过 POST /api/verification/requests/{id}/confirm 确认，
-- 才把 batch_value.verification_status 置为 human_verified 并写入 verified_by/verified_at/basis/note。
-- 幂等；不修改 001~008 及其校验和。
-- ============================================================
USE stdmaterial;

CREATE TABLE IF NOT EXISTS manual_verification_request (
    id                   INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    target_type          VARCHAR(32)     NOT NULL COMMENT '待核验对象类型：batch/batch_value/material 等',
    target_id            INT UNSIGNED    NOT NULL COMMENT '待核验对象ID（batch 范围为 batch_id）',
    scope                VARCHAR(32)     DEFAULT 'batch_values' COMMENT 'batch_values=该批次全部定值 / single=单条',
    expected_count       INT UNSIGNED    DEFAULT NULL COMMENT '期望核验的定值条数',
    target_ids           JSON            DEFAULT NULL COMMENT '精确的待核验对象ID列表（batch_value id 数组）',
    status               VARCHAR(16)     NOT NULL DEFAULT 'pending' COMMENT 'pending待确认/confirmed已确认/rejected已驳回/cancelled已取消',
    requested_basis      VARCHAR(512)    DEFAULT NULL COMMENT '提请确认的依据（如：核对原始证书第2页）',
    requested_note       VARCHAR(512)    DEFAULT NULL COMMENT '提请确认的意见',
    requested_by         VARCHAR(64)     DEFAULT 'system' COMMENT '提请来源（系统/登录账号）',
    requested_at         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    confirmed_by         VARCHAR(64)     DEFAULT NULL COMMENT '实际确认人账号（真实登录身份）',
    confirmed_by_user_id INT UNSIGNED    DEFAULT NULL,
    confirmed_at         DATETIME        DEFAULT NULL,
    confirmed_basis      VARCHAR(512)    DEFAULT NULL COMMENT '确认依据',
    confirmed_note       VARCHAR(512)    DEFAULT NULL COMMENT '确认意见',
    rejected_by          VARCHAR(64)     DEFAULT NULL,
    rejected_at          DATETIME        DEFAULT NULL,
    reject_reason        VARCHAR(512)    DEFAULT NULL,
    created_at           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_mvr_target (target_type, target_id),
    KEY idx_mvr_status (status)
) ENGINE=InnoDB COMMENT='人工核验待确认请求（未登录确认时保留；登录后由有权限账号确认）';
