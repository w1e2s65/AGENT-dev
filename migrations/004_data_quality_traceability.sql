-- ============================================================
-- 迁移 004（V2.2）：证书数据来源追溯 + 多组分证书定值
-- - 为 material/batch/batch_value/project/project_material/project_device/device
--   增加来源追溯字段（source_certificate_id / source_device_certificate_id /
--   source_type / source_page / source_table / source_field / source_hash /
--   extraction_method / verified_by / verified_at），区分
--   标准物质证书/计量标准考核证书/设备检定/校准证书/人工录入/演示数据。
-- - 新增 device_certificate_value：考核证书中的组分参考值（如 GBW(E)082064 偶氮苯/马拉硫磷），
--   支持按证书版本（is_current）区分现行值与历史值，历史值不参与默认查询与任务判断。
-- 幂等：依赖 001 建立的 zmig_* 过程，可重复执行；不修改 001/002/003 及其校验和。
-- ============================================================
USE stdmaterial;

CALL zmig_add_col('material','source_certificate_id','INT UNSIGNED DEFAULT NULL COMMENT ''来源：标准物质证书 certificate.id''');
CALL zmig_add_col('material','source_device_certificate_id','INT UNSIGNED DEFAULT NULL COMMENT ''来源：计量标准考核证书 device_certificate.id''');
CALL zmig_add_col('material','source_type','VARCHAR(32) DEFAULT NULL COMMENT ''certificate/device_certificate/manual/demo''');
CALL zmig_add_col('material','verified_by','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('material','verified_at','DATETIME DEFAULT NULL');
CALL zmig_add_index('material','idx_material_src_cert','(source_certificate_id)');

CALL zmig_add_col('batch','source_certificate_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('batch','source_device_certificate_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('batch','source_type','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('batch','verified_by','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('batch','verified_at','DATETIME DEFAULT NULL');
CALL zmig_add_index('batch','idx_batch_src_cert','(source_certificate_id)');

CALL zmig_add_col('batch_value','source_certificate_id','INT UNSIGNED DEFAULT NULL COMMENT ''来源证书 certificate.id''');
CALL zmig_add_col('batch_value','source_device_certificate_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('batch_value','source_type','VARCHAR(32) DEFAULT NULL COMMENT ''certificate/device_certificate/manual''');
CALL zmig_add_col('batch_value','source_page','VARCHAR(16) DEFAULT NULL COMMENT ''证书页码''');
CALL zmig_add_col('batch_value','source_table','VARCHAR(16) DEFAULT NULL COMMENT ''证书表格编号，如表1/表2''');
CALL zmig_add_col('batch_value','source_field','VARCHAR(64) DEFAULT NULL COMMENT ''原字段位置''');
CALL zmig_add_col('batch_value','source_hash','CHAR(64) DEFAULT NULL COMMENT ''来源证书文件SHA256''');
CALL zmig_add_col('batch_value','extraction_method','VARCHAR(32) DEFAULT NULL COMMENT ''pdftotext/ocr/manual''');
CALL zmig_add_col('batch_value','verified_by','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('batch_value','verified_at','DATETIME DEFAULT NULL');
CALL zmig_add_index('batch_value','idx_bv_src_cert','(source_certificate_id)');

CALL zmig_add_col('project','source_device_certificate_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('project','source_type','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('project','verified_by','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('project','verified_at','DATETIME DEFAULT NULL');

CALL zmig_add_col('project_material','source_device_certificate_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('project_material','source_type','VARCHAR(32) DEFAULT NULL');

CALL zmig_add_col('project_device','source_device_certificate_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('project_device','source_type','VARCHAR(32) DEFAULT NULL');

CALL zmig_add_col('device','source_device_certificate_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('device','source_type','VARCHAR(32) DEFAULT NULL');

-- 考核证书组分定值表（多组分物质的证书参考值，区分现行/历史版本）
CREATE TABLE IF NOT EXISTS device_certificate_value (
    id                      INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    device_certificate_id   INT UNSIGNED    NOT NULL COMMENT '考核证书 device_certificate.id',
    component               VARCHAR(64)     NOT NULL COMMENT '组分名称，如 偶氮苯/马拉硫磷',
    standard_value          DECIMAL(24,12)  NOT NULL COMMENT '证书参考浓度',
    value_unit              VARCHAR(32)     DEFAULT NULL COMMENT '单位（ng/µL 与 ng/mL 相差1000倍，禁止混用）',
    uncertainty             DECIMAL(24,12)  DEFAULT NULL,
    uncertainty_type        VARCHAR(16)     DEFAULT 'relative',
    uncertainty_unit        VARCHAR(16)     DEFAULT '%',
    coverage_factor         VARCHAR(16)     DEFAULT NULL COMMENT '包含因子 k',
    source_page             VARCHAR(16)     DEFAULT NULL,
    source_table            VARCHAR(16)     DEFAULT NULL,
    source_field            VARCHAR(64)     DEFAULT NULL,
    source_type             VARCHAR(32)     DEFAULT 'device_certificate',
    verification_status     VARCHAR(32)     DEFAULT 'machine_extracted' COMMENT 'machine_extracted/source_checked/human_verified/conflict/incomplete',
    verified_by             VARCHAR(64)     DEFAULT NULL,
    verified_at             DATETIME        DEFAULT NULL,
    extraction_method       VARCHAR(32)     DEFAULT NULL COMMENT 'ocr/pdftotext/manual',
    value_key               VARCHAR(255)    NOT NULL COMMENT '幂等唯一键',
    created_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_devcert_value (device_certificate_id, value_key),
    KEY idx_devcert_value_cert (device_certificate_id),
    CONSTRAINT fk_devcert_value FOREIGN KEY (device_certificate_id) REFERENCES device_certificate (id)
) ENGINE=InnoDB COMMENT='考核证书组分定值表（多组分物质证书参考值，区分现行/历史版本）';
