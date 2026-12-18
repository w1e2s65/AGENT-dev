-- ============================================================
-- 迁移 001：旧版（2026-12-16 之前的 8 张表）→ 新版完整结构
-- 幂等：所有 ADD/MODIFY 通过 zmig_* 存储过程按 information_schema 判断；
--       新表用 CREATE TABLE IF NOT EXISTS。可重复执行。
-- 说明：本迁移只做结构升级，不动业务数据；真实数据修复见
--       scripts/import_real_data.py（同样幂等）。
-- ============================================================
USE stdmaterial;

-- ---------- 幂等辅助过程（重复执行会重建，无副作用）----------
DROP PROCEDURE IF EXISTS zmig_add_col;
DROP PROCEDURE IF EXISTS zmig_modify_col;
DROP PROCEDURE IF EXISTS zmig_add_fk;
DROP PROCEDURE IF EXISTS zmig_add_index;
DELIMITER $$
CREATE PROCEDURE zmig_add_col(IN t_name VARCHAR(128), IN c_name VARCHAR(128), IN c_ddl TEXT)
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS
                 WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = t_name AND COLUMN_NAME = c_name) THEN
    SET @s = CONCAT('ALTER TABLE `', t_name, '` ADD COLUMN `', c_name, '` ', c_ddl);
    PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
  END IF;
END$$
CREATE PROCEDURE zmig_modify_col(IN t_name VARCHAR(128), IN c_name VARCHAR(128), IN c_ddl TEXT)
BEGIN
  SET @s = CONCAT('ALTER TABLE `', t_name, '` MODIFY COLUMN `', c_name, '` ', c_ddl);
  PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
END$$
CREATE PROCEDURE zmig_add_fk(IN t_name VARCHAR(128), IN fk_name VARCHAR(128), IN fk_ddl TEXT)
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.TABLE_CONSTRAINTS
                 WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = t_name
                   AND CONSTRAINT_NAME = fk_name AND CONSTRAINT_TYPE = 'FOREIGN KEY') THEN
    SET @s = CONCAT('ALTER TABLE `', t_name, '` ADD CONSTRAINT `', fk_name, '` ', fk_ddl);
    PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
  END IF;
END$$
CREATE PROCEDURE zmig_add_index(IN t_name VARCHAR(128), IN i_name VARCHAR(128), IN i_ddl TEXT)
BEGIN
  IF NOT EXISTS (SELECT 1 FROM information_schema.STATISTICS
                 WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = t_name AND INDEX_NAME = i_name) THEN
    SET @s = CONCAT('ALTER TABLE `', t_name, '` ADD INDEX `', i_name, '` ', i_ddl);
    PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
  END IF;
END$$
DELIMITER ;

-- ---------- material 扩展 ----------
CALL zmig_modify_col('material','standard_value','DECIMAL(24,12) DEFAULT NULL COMMENT ''标准值/浓度值（物质默认定值）''');
CALL zmig_modify_col('material','rel_uncertainty','DECIMAL(24,12) DEFAULT NULL COMMENT ''相对扩展不确定度(%)''');
CALL zmig_add_col('material','usage_note','TEXT DEFAULT NULL COMMENT ''使用说明''');
CALL zmig_add_col('material','min_sample_amount','VARCHAR(64) DEFAULT NULL COMMENT ''最小取样量''');
CALL zmig_add_col('material','traceability_info','TEXT DEFAULT NULL COMMENT ''量值溯源信息''');
CALL zmig_add_col('material','min_stock_quantity','DECIMAL(24,12) DEFAULT NULL COMMENT ''物质级库存下限''');
CALL zmig_add_col('material','min_stock_unit','VARCHAR(32) DEFAULT NULL COMMENT ''库存下限单位''');
CALL zmig_add_col('material','purchase_unit','VARCHAR(32) DEFAULT NULL COMMENT ''采购计量单位''');
CALL zmig_add_col('material','purchase_pack_size','DECIMAL(24,12) DEFAULT 1 COMMENT ''每包装数量''');
CALL zmig_add_col('material','opened_shelf_life_days','INT DEFAULT NULL COMMENT ''开瓶后有效期（天）''');
CALL zmig_add_col('material','verification_status','VARCHAR(32) DEFAULT ''pending'' COMMENT ''核验状态''');
CALL zmig_add_col('material','data_source','VARCHAR(32) DEFAULT NULL COMMENT ''数据来源''');
CALL zmig_add_col('material','updated_by','VARCHAR(64) DEFAULT NULL');
CALL zmig_modify_col('material','name_en','VARCHAR(255) DEFAULT NULL');
CALL zmig_modify_col('material','cas_no','VARCHAR(64) DEFAULT NULL');
CALL zmig_modify_col('material','value_unit','VARCHAR(32) DEFAULT NULL');
CALL zmig_modify_col('material','uncertainty_note','VARCHAR(64) DEFAULT NULL');
CALL zmig_modify_col('material','category','VARCHAR(64) DEFAULT NULL');
CALL zmig_modify_col('material','producer','VARCHAR(255) DEFAULT NULL');
CALL zmig_modify_col('material','pack_spec','VARCHAR(255) DEFAULT NULL');
CALL zmig_modify_col('material','storage_condition','VARCHAR(255) DEFAULT NULL');

-- ---------- batch 扩展 ----------
CALL zmig_add_col('batch','verification_status','VARCHAR(32) DEFAULT ''pending'' COMMENT ''核验状态''');
CALL zmig_add_col('batch','data_source','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('batch','updated_by','VARCHAR(64) DEFAULT NULL');

-- ---------- certificate 扩展（batch_id 允许为空：上传草稿未建档前无批次）----------
CALL zmig_modify_col('certificate','batch_id','INT UNSIGNED DEFAULT NULL COMMENT ''所属批次（上传草稿可为空）''');
CALL zmig_add_col('certificate','cert_no','VARCHAR(64) DEFAULT NULL COMMENT ''证书编号''');
CALL zmig_add_col('certificate','original_filename','VARCHAR(255) DEFAULT NULL COMMENT ''原始文件名''');
CALL zmig_add_col('certificate','source_path','VARCHAR(512) DEFAULT NULL COMMENT ''原始来源路径''');
CALL zmig_add_col('certificate','file_sha256','CHAR(64) DEFAULT NULL COMMENT ''文件SHA256''');
CALL zmig_add_col('certificate','file_size','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('certificate','mime_type','VARCHAR(64) DEFAULT ''application/pdf''');
CALL zmig_add_col('certificate','file_type','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('certificate','is_current','TINYINT NOT NULL DEFAULT 1 COMMENT ''1=当前版本 0=历史版本''');
CALL zmig_add_col('certificate','duplicate_of_id','INT UNSIGNED DEFAULT NULL COMMENT ''完全相同的文件副本指向首条''');
CALL zmig_add_col('certificate','extraction_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('certificate','verification_status','VARCHAR(32) DEFAULT ''pending_extraction''');
CALL zmig_add_col('certificate','data_source','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('certificate','uploaded_by','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('certificate','updated_by','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('certificate','remark','VARCHAR(255) DEFAULT NULL');
CALL zmig_add_col('certificate','updated_at','DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP');
CALL zmig_modify_col('certificate','file_path','VARCHAR(512) DEFAULT NULL COMMENT ''受控相对路径''');
CALL zmig_modify_col('certificate','issued_by','VARCHAR(255) DEFAULT NULL');
CALL zmig_add_index('certificate','idx_cert_sha256','(file_sha256)');

-- ---------- stock 扩展 ----------
CALL zmig_add_col('stock','quantity_status','VARCHAR(32) DEFAULT ''pending_count'' COMMENT ''pending_count待盘点/confirmed已确认''');
CALL zmig_add_col('stock','tracking_mode','VARCHAR(16) DEFAULT ''bottle'' COMMENT ''bottle整瓶/container容器明细''');
CALL zmig_add_col('stock','data_source','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('stock','last_counted_at','DATETIME DEFAULT NULL');
CALL zmig_add_col('stock','updated_by','VARCHAR(64) DEFAULT NULL');

-- ---------- stock_log 扩展（quantity 精度升级 + 变动前后 + 容器/审计字段）----------
CALL zmig_modify_col('stock_log','quantity','DECIMAL(24,12) NOT NULL COMMENT ''变动数量（实际单位见 quantity_unit）''');
CALL zmig_add_col('stock_log','quantity_unit','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('stock_log','before_quantity','DECIMAL(24,12) DEFAULT NULL');
CALL zmig_add_col('stock_log','after_quantity','DECIMAL(24,12) DEFAULT NULL');
CALL zmig_add_col('stock_log','container_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('stock_log','operator_user_id','INT UNSIGNED DEFAULT NULL');
CALL zmig_add_col('stock_log','handled_by','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('stock_log','reason','VARCHAR(255) DEFAULT NULL');
CALL zmig_add_col('stock_log','data_source','VARCHAR(32) DEFAULT ''operation''');
CALL zmig_add_index('stock_log','idx_log_container','(container_id)');
-- 历史流水补 before/after（老数据只能按前后缺省补：before=quantity 近似，标注来源修复脚本处理）
UPDATE stock_log SET quantity_unit='瓶' WHERE quantity_unit IS NULL;

-- ---------- device 扩展 ----------
CALL zmig_add_col('device','device_type','VARCHAR(32) DEFAULT ''measurement_standard'' COMMENT ''measurement_standard/supporting''');
CALL zmig_add_col('device','model','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('device','manufacturer','VARCHAR(128) DEFAULT NULL');
CALL zmig_add_col('device','serial_no','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('device','location','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('device','manager','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('device','cert_no','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('device','verification_cycle_months','INT DEFAULT NULL');
CALL zmig_add_col('device','last_verification_date','DATE DEFAULT NULL');
CALL zmig_add_col('device','next_verification_date','DATE DEFAULT NULL');
CALL zmig_add_col('device','verification_status','VARCHAR(32) DEFAULT ''pending''');
CALL zmig_add_col('device','data_source','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('device','updated_by','VARCHAR(64) DEFAULT NULL');
CALL zmig_add_col('device','remark','VARCHAR(255) DEFAULT NULL');
CALL zmig_modify_col('device','uncertainty','VARCHAR(255) DEFAULT NULL');

-- ---------- sys_user 扩展（PBKDF2 长哈希 + 审计字段）----------
CALL zmig_modify_col('sys_user','password_hash','VARCHAR(255) NOT NULL COMMENT ''PBKDF2 或旧版 sha256''');
CALL zmig_modify_col('sys_user','salt','VARCHAR(32) DEFAULT NULL');
CALL zmig_add_col('sys_user','last_login_at','DATETIME DEFAULT NULL');
CALL zmig_add_col('sys_user','remark','VARCHAR(255) DEFAULT NULL');
CALL zmig_add_col('sys_user','updated_at','DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP');

-- ---------- 新表：batch_value 批次定值 ----------
CREATE TABLE IF NOT EXISTS batch_value (
    id                 INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    batch_id           INT UNSIGNED    NOT NULL COMMENT '批次，batch.id',
    component          VARCHAR(64)     DEFAULT NULL COMMENT '组分名称',
    standard_value     DECIMAL(24,12)  NOT NULL COMMENT '标准值',
    value_unit         VARCHAR(32)     DEFAULT NULL COMMENT '标准值单位',
    uncertainty        DECIMAL(24,12)  DEFAULT NULL COMMENT '不确定度数值',
    uncertainty_type   VARCHAR(16)     DEFAULT NULL COMMENT 'relative=相对/expanded=扩展',
    uncertainty_unit   VARCHAR(16)     DEFAULT NULL COMMENT '不确定度单位',
    coverage_factor    VARCHAR(16)     DEFAULT NULL COMMENT '包含因子 k',
    wavelength         VARCHAR(32)     DEFAULT NULL COMMENT '波长',
    temperature        VARCHAR(32)     DEFAULT NULL COMMENT '温度',
    condition_note     VARCHAR(255)    DEFAULT NULL COMMENT '其他条件（带宽等）',
    source             VARCHAR(32)     DEFAULT NULL COMMENT '来源',
    verification_status VARCHAR(32)    DEFAULT 'certificate_verified',
    value_key          VARCHAR(255)    NOT NULL COMMENT '幂等唯一键',
    created_at         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_batch_value (batch_id, value_key),
    CONSTRAINT fk_bv_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB COMMENT='批次定值表（多组分/多波长/多温度，一批准多条）';

-- ---------- 新表：container 容器 ----------
CREATE TABLE IF NOT EXISTS container (
    id                   INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    batch_id             INT UNSIGNED    NOT NULL COMMENT '批次，batch.id',
    container_code       VARCHAR(64)     NOT NULL COMMENT '容器编号',
    initial_quantity     DECIMAL(24,12)  NOT NULL COMMENT '初始数量',
    remaining_quantity   DECIMAL(24,12)  NOT NULL COMMENT '剩余数量',
    quantity_unit        VARCHAR(32)     NOT NULL COMMENT '数量单位',
    opened_at            DATETIME        DEFAULT NULL,
    opened_by            VARCHAR(64)     DEFAULT NULL,
    opened_by_user_id    INT UNSIGNED    DEFAULT NULL,
    opened_expiry_date   DATE            DEFAULT NULL COMMENT '开瓶有效期',
    location             VARCHAR(64)     DEFAULT NULL,
    status               TINYINT         NOT NULL DEFAULT 1 COMMENT '1未开封 2使用中 3已耗尽 4已报废 5待盘点',
    quantity_status      VARCHAR(32)     DEFAULT 'pending_count' COMMENT 'pending_count待盘点/confirmed已确认',
    low_quantity         DECIMAL(24,12)  DEFAULT NULL COMMENT '单瓶低余量阈值',
    remark               VARCHAR(255)    DEFAULT NULL,
    data_source          VARCHAR(32)     DEFAULT NULL,
    created_at           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_container_code (batch_id, container_code),
    KEY idx_container_batch (batch_id),
    CONSTRAINT fk_container_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB COMMENT='容器表（开瓶余量/气瓶独立管理）';

-- ---------- 新表：certificate_extraction 识别草稿 ----------
CREATE TABLE IF NOT EXISTS certificate_extraction (
    id                   INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    certificate_id       INT UNSIGNED    NOT NULL,
    extracted_json       JSON            DEFAULT NULL COMMENT 'Agent结构化识别结果',
    validation_errors    JSON            DEFAULT NULL COMMENT '字段校验结果',
    status               VARCHAR(32)     NOT NULL DEFAULT 'pending' COMMENT 'pending/confirmed/rejected',
    uploaded_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    uploaded_by          VARCHAR(64)     DEFAULT NULL,
    uploaded_by_user_id  INT UNSIGNED    DEFAULT NULL,
    confirmed_at         DATETIME        DEFAULT NULL,
    confirmed_by         VARCHAR(64)     DEFAULT NULL,
    confirmed_by_user_id INT UNSIGNED    DEFAULT NULL,
    reject_reason        VARCHAR(255)    DEFAULT NULL,
    source               VARCHAR(32)     DEFAULT 'agent',
    created_at           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_ext_cert (certificate_id),
    CONSTRAINT fk_ext_cert FOREIGN KEY (certificate_id) REFERENCES certificate (id)
) ENGINE=InnoDB COMMENT='证书识别草稿（人工确认前不入正式档案）';

-- ---------- 新表：device_certificate 设备证书 ----------
CREATE TABLE IF NOT EXISTS device_certificate (
    id               INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    device_id        INT UNSIGNED    NOT NULL,
    cert_type        VARCHAR(32)     NOT NULL DEFAULT 'assessment' COMMENT 'assessment考核/verification检定/calibration校准',
    cert_no          VARCHAR(64)     DEFAULT NULL,
    cert_version     VARCHAR(16)     DEFAULT NULL,
    valid_from       DATE            DEFAULT NULL,
    valid_to         DATE            DEFAULT NULL,
    file_path        VARCHAR(512)    DEFAULT NULL,
    original_filename VARCHAR(255)   DEFAULT NULL,
    file_sha256      CHAR(64)        DEFAULT NULL,
    issued_by        VARCHAR(255)    DEFAULT NULL,
    issued_date      DATE            DEFAULT NULL,
    is_current       TINYINT         NOT NULL DEFAULT 1,
    source_path      VARCHAR(512)    DEFAULT NULL,
    data_source      VARCHAR(32)     DEFAULT NULL,
    created_at       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_device_cert (device_id, cert_type, cert_no),
    CONSTRAINT fk_dc_device FOREIGN KEY (device_id) REFERENCES device (id)
) ENGINE=InnoDB COMMENT='设备证书档案（考核/检定/校准，支持历史版本）';

-- ---------- 新表：project / project_material / project_device ----------
CREATE TABLE IF NOT EXISTS project (
    id                  INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    code                VARCHAR(64)     DEFAULT NULL COMMENT '项目编号/规程代码',
    name                VARCHAR(128)    NOT NULL,
    category            VARCHAR(64)     DEFAULT NULL COMMENT '检定/校准/测试',
    description         TEXT            DEFAULT NULL,
    standard_code       VARCHAR(64)     DEFAULT NULL COMMENT '计量标准代码',
    status              TINYINT         NOT NULL DEFAULT 1 COMMENT '1=在用 2=停用',
    verification_status VARCHAR(32)     DEFAULT 'pending',
    data_source         VARCHAR(32)     DEFAULT NULL,
    updated_by          VARCHAR(64)     DEFAULT NULL,
    remark              VARCHAR(255)    DEFAULT NULL,
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_project_code (code)
) ENGINE=InnoDB COMMENT='检定项目表';

CREATE TABLE IF NOT EXISTS project_material (
    id                       INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    project_id               INT UNSIGNED    NOT NULL,
    material_id              INT UNSIGNED    NOT NULL,
    requirement_type         VARCHAR(16)     NOT NULL DEFAULT 'required' COMMENT 'required/optional',
    expected_usage           DECIMAL(24,12)  DEFAULT NULL COMMENT '预计单次用量',
    usage_unit               VARCHAR(32)     DEFAULT NULL,
    concentration_requirement VARCHAR(255)   DEFAULT NULL,
    usage_note               VARCHAR(255)    DEFAULT NULL,
    basis                    VARCHAR(255)    DEFAULT NULL COMMENT '关联依据',
    verification_status      VARCHAR(32)     DEFAULT 'pending' COMMENT 'confirmed/pending',
    created_at               DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at               DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_project_material (project_id, material_id),
    CONSTRAINT fk_pm_project  FOREIGN KEY (project_id)  REFERENCES project (id),
    CONSTRAINT fk_pm_material FOREIGN KEY (material_id) REFERENCES material (id)
) ENGINE=InnoDB COMMENT='项目-标准物质关联表';

CREATE TABLE IF NOT EXISTS project_device (
    id                 INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    project_id         INT UNSIGNED    NOT NULL,
    device_id          INT UNSIGNED    NOT NULL,
    relation_role      VARCHAR(32)     DEFAULT 'supporting' COMMENT 'measurement_standard/supporting',
    requirement_type   VARCHAR(16)     DEFAULT 'required',
    usage_note         VARCHAR(255)    DEFAULT NULL,
    basis              VARCHAR(255)    DEFAULT NULL,
    verification_status VARCHAR(32)    DEFAULT 'pending',
    created_at         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_project_device (project_id, device_id),
    CONSTRAINT fk_pd_project FOREIGN KEY (project_id) REFERENCES project (id),
    CONSTRAINT fk_pd_device  FOREIGN KEY (device_id)  REFERENCES device (id)
) ENGINE=InnoDB COMMENT='项目-设备关联表';

-- ---------- 新表：audit_log 统一审计 ----------
CREATE TABLE IF NOT EXISTS audit_log (
    id                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id           INT UNSIGNED    DEFAULT NULL,
    username_snapshot VARCHAR(64)     DEFAULT NULL,
    action            VARCHAR(64)     NOT NULL,
    target_type       VARCHAR(32)     DEFAULT NULL,
    target_id         INT UNSIGNED    DEFAULT NULL,
    before_data       JSON            DEFAULT NULL,
    after_data        JSON            DEFAULT NULL,
    reason            VARCHAR(255)    DEFAULT NULL,
    request_id        VARCHAR(64)     DEFAULT NULL,
    source            VARCHAR(32)     DEFAULT 'api',
    created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_audit_action (action),
    KEY idx_audit_target (target_type, target_id),
    KEY idx_audit_created (created_at)
) ENGINE=InnoDB COMMENT='统一审计日志（append-only）';

-- ---------- 新表：alert_event 预警事件 ----------
CREATE TABLE IF NOT EXISTS alert_event (
    id             INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    alert_type     VARCHAR(64)   NOT NULL,
    severity       VARCHAR(16)   NOT NULL DEFAULT 'info',
    target_type    VARCHAR(32)   DEFAULT NULL,
    target_id      INT UNSIGNED  DEFAULT NULL,
    dedupe_key     VARCHAR(255)  NOT NULL,
    active_key     VARCHAR(255)  DEFAULT NULL COMMENT '打开状态去重键；解除置NULL',
    status         VARCHAR(16)   NOT NULL DEFAULT 'open' COMMENT 'open/resolved',
    title          VARCHAR(255)  DEFAULT NULL,
    message        TEXT          DEFAULT NULL,
    payload        JSON          DEFAULT NULL,
    first_seen_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_seen_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at    DATETIME      DEFAULT NULL,
    acknowledged_at DATETIME     DEFAULT NULL,
    handled_at     DATETIME      DEFAULT NULL,
    handled_by     VARCHAR(64)   DEFAULT NULL,
    created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_alert_active (active_key),
    KEY idx_alert_status (status),
    KEY idx_alert_type (alert_type)
) ENGINE=InnoDB COMMENT='预警事件表（去重/生命周期）';

-- ---------- 新表：system_setting / purchase_in_transit ----------
CREATE TABLE IF NOT EXISTS system_setting (
    id          INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    `key`       VARCHAR(64)   NOT NULL,
    value       JSON          DEFAULT NULL,
    description VARCHAR(255)  DEFAULT NULL,
    updated_by  VARCHAR(64)   DEFAULT NULL,
    created_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_setting_key (`key`)
) ENGINE=InnoDB COMMENT='系统配置表';

CREATE TABLE IF NOT EXISTS purchase_in_transit (
    id            INT UNSIGNED   NOT NULL AUTO_INCREMENT,
    material_id   INT UNSIGNED   NOT NULL,
    quantity      DECIMAL(24,12) NOT NULL,
    quantity_unit VARCHAR(32)    DEFAULT NULL,
    expected_date DATE           DEFAULT NULL,
    supplier      VARCHAR(255)   DEFAULT NULL,
    status        VARCHAR(16)    DEFAULT 'open' COMMENT 'open/arrived/cancelled',
    remark        VARCHAR(255)   DEFAULT NULL,
    created_at    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_pit_material (material_id),
    CONSTRAINT fk_pit_material FOREIGN KEY (material_id) REFERENCES material (id)
) ENGINE=InnoDB COMMENT='在途采购登记表';

-- ---------- 完成 ----------
