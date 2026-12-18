-- ============================================================
-- 标准物质智能台账系统 —— MySQL 全新建库脚本（v2.0，全新安装用）
-- 数据库名：stdmaterial   字符集：utf8mb4
-- 执行方式：mysql -u root -p < schema.sql
-- 说明：本脚本为“全新安装”路径；已有数据库请用 migrations/migrate.py 增量升级，
--       真实数据用 scripts/import_real_data.py 导入（均幂等）。
-- ============================================================

CREATE DATABASE IF NOT EXISTS stdmaterial
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE stdmaterial;

-- ------------------------------------------------------------
-- 1. 标准物质主表 material
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS material (
    id                  INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    code                VARCHAR(64)     DEFAULT NULL COMMENT '标准物质编号，如 GBW(E) 130103；内部自配物质可为空',
    name                VARCHAR(128)    NOT NULL COMMENT '中文名称',
    name_en             VARCHAR(255)    DEFAULT NULL COMMENT '英文名称',
    cas_no              VARCHAR(64)     DEFAULT NULL COMMENT 'CAS 号',
    standard_value      DECIMAL(24,12)  DEFAULT NULL COMMENT '标准值/浓度值（物质默认定值，支持 1e-7 级精度）',
    value_unit          VARCHAR(32)     DEFAULT NULL COMMENT '标准值单位，如 ng/uL、mg/mL、g/mL',
    rel_uncertainty     DECIMAL(24,12)  DEFAULT NULL COMMENT '相对扩展不确定度(%)',
    uncertainty_note    VARCHAR(64)     DEFAULT NULL COMMENT '包含因子说明，如 k=2',
    category            VARCHAR(64)     DEFAULT NULL COMMENT '类别：国家一级/国家二级/自配',
    producer            VARCHAR(255)    DEFAULT NULL COMMENT '研制（生产）单位',
    producer_phone      VARCHAR(64)     DEFAULT NULL,
    pack_spec           VARCHAR(255)    DEFAULT NULL COMMENT '包装规格，如 2mL/瓶',
    storage_condition   VARCHAR(255)    DEFAULT NULL COMMENT '储存条件',
    usage_note          TEXT            DEFAULT NULL COMMENT '使用说明',
    min_sample_amount   VARCHAR(64)     DEFAULT NULL COMMENT '最小取样量',
    traceability_info   TEXT            DEFAULT NULL COMMENT '量值溯源信息',
    hazard_note         VARCHAR(255)    DEFAULT NULL COMMENT '危险性/使用防护说明',
    remark              VARCHAR(255)    DEFAULT NULL COMMENT '备注（编号待补录等）',
    status              TINYINT         NOT NULL DEFAULT 1 COMMENT '1=在用 2=停用（台账不真删）',
    min_stock_quantity  DECIMAL(24,12)  DEFAULT NULL COMMENT '物质级库存下限',
    min_stock_unit      VARCHAR(32)     DEFAULT NULL COMMENT '库存下限单位',
    purchase_unit       VARCHAR(32)     DEFAULT NULL COMMENT '采购计量单位，如 瓶/支',
    purchase_pack_size  DECIMAL(24,12)  DEFAULT 1 COMMENT '每包装数量（采购建议按此向上取整）',
    opened_shelf_life_days INT          DEFAULT NULL COMMENT '开瓶后有效期（天）',
    opening_policy       VARCHAR(32)     DEFAULT NULL COMMENT 'single_use/immediate_use/time_limited/reusable/unknown',
    opened_shelf_life_hours INT UNSIGNED DEFAULT NULL COMMENT '开瓶后限时使用（小时）',
    opened_shelf_life_minutes INT UNSIGNED DEFAULT NULL COMMENT '开瓶后限时使用（分钟）',
    opening_rule_source  VARCHAR(255)    DEFAULT NULL COMMENT '开瓶规则来源（证书/页码/业务确认）',
    opening_rule_verified VARCHAR(32)    DEFAULT NULL COMMENT '开瓶规则核验状态',
    min_sample_value     DECIMAL(24,12)  DEFAULT NULL COMMENT '最小取样数值',
    min_sample_unit      VARCHAR(16)     DEFAULT NULL COMMENT '最小取样单位',
    min_sample_source    VARCHAR(255)    DEFAULT NULL COMMENT '最小取样来源',
    min_sample_page      VARCHAR(16)     DEFAULT NULL COMMENT '最小取样所在页码',
    verification_status VARCHAR(32)     DEFAULT 'pending' COMMENT '核验状态：pending/certificate_verified/verified/machine_extracted/source_checked/conflict/incomplete',
    data_source         VARCHAR(32)     DEFAULT NULL COMMENT '数据来源：certificate/device_certificate/import/manual/demo',
    source_certificate_id       INT UNSIGNED DEFAULT NULL COMMENT '来源：标准物质证书 certificate.id',
    source_device_certificate_id INT UNSIGNED DEFAULT NULL COMMENT '来源：计量标准考核证书 device_certificate.id',
    source_type         VARCHAR(32)     DEFAULT NULL COMMENT 'certificate/device_certificate/manual/demo',
    verified_by         VARCHAR(64)     DEFAULT NULL,
    verified_at         DATETIME        DEFAULT NULL,
    verified_basis      VARCHAR(255)    DEFAULT NULL COMMENT '核验依据',
    verified_note       VARCHAR(255)    DEFAULT NULL COMMENT '核验意见',
    updated_by          VARCHAR(64)     DEFAULT NULL,
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_material_code (code)
) ENGINE=InnoDB COMMENT='标准物质主表';

-- ------------------------------------------------------------
-- 2. 批次表 batch
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS batch (
    id                  INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    material_id         INT UNSIGNED    NOT NULL COMMENT '所属标准物质，material.id',
    batch_no            VARCHAR(64)     NOT NULL COMMENT '批次编号（字符串，保留前导零）',
    certification_date  DATE            DEFAULT NULL COMMENT '定值日期',
    expiry_date         DATE            DEFAULT NULL COMMENT '有效期至（效期预警依据）',
    status              TINYINT         NOT NULL DEFAULT 1 COMMENT '1=在用 2=停用',
    verification_status VARCHAR(32)     DEFAULT 'pending' COMMENT '核验状态',
    data_source         VARCHAR(32)     DEFAULT NULL,
    source_certificate_id       INT UNSIGNED DEFAULT NULL,
    source_device_certificate_id INT UNSIGNED DEFAULT NULL,
    source_type         VARCHAR(32)     DEFAULT NULL,
    verified_by         VARCHAR(64)     DEFAULT NULL,
    verified_at         DATETIME        DEFAULT NULL,
    verified_basis      VARCHAR(255)    DEFAULT NULL COMMENT '核验依据',
    verified_note       VARCHAR(255)    DEFAULT NULL COMMENT '核验意见',
    opening_policy       VARCHAR(32)     DEFAULT NULL COMMENT '批次级开瓶规则（覆盖物质级）',
    opened_shelf_life_hours INT UNSIGNED DEFAULT NULL,
    opened_shelf_life_minutes INT UNSIGNED DEFAULT NULL,
    opening_rule_source  VARCHAR(255)    DEFAULT NULL,
    opening_rule_verified VARCHAR(32)    DEFAULT NULL,
    min_sample_value     DECIMAL(24,12)  DEFAULT NULL,
    min_sample_unit      VARCHAR(16)     DEFAULT NULL,
    min_sample_source    VARCHAR(255)    DEFAULT NULL,
    min_sample_page      VARCHAR(16)     DEFAULT NULL,
    storage_condition   TEXT            DEFAULT NULL COMMENT '批次级储存条件（覆盖物质主表）',
    usage_note          TEXT            DEFAULT NULL COMMENT '批次级使用说明（覆盖物质主表）',
    updated_by          VARCHAR(64)     DEFAULT NULL,
    remark              VARCHAR(255)    DEFAULT NULL,
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_batch (material_id, batch_no),
    CONSTRAINT fk_batch_material FOREIGN KEY (material_id) REFERENCES material (id)
) ENGINE=InnoDB COMMENT='批次表';

-- ------------------------------------------------------------
-- 3. 批次定值表 batch_value（支持批次级定值覆盖、多组分/多波长/多温度）
-- ------------------------------------------------------------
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
    wavelength         VARCHAR(32)     DEFAULT NULL COMMENT '波长（多波长标准物质）',
    temperature        VARCHAR(32)     DEFAULT NULL COMMENT '温度条件',
    condition_note     VARCHAR(255)    DEFAULT NULL COMMENT '其他条件（带宽等）',
    source             VARCHAR(32)     DEFAULT NULL COMMENT '来源',
    verification_status VARCHAR(32)    DEFAULT 'certificate_verified',
    source_certificate_id       INT UNSIGNED DEFAULT NULL COMMENT '来源证书 certificate.id',
    source_device_certificate_id INT UNSIGNED DEFAULT NULL,
    source_type         VARCHAR(32)     DEFAULT NULL COMMENT 'certificate/device_certificate/manual',
    source_page         VARCHAR(16)     DEFAULT NULL COMMENT '证书页码',
    source_table        VARCHAR(16)     DEFAULT NULL COMMENT '证书表格编号',
    source_field        VARCHAR(64)     DEFAULT NULL,
    source_hash         CHAR(64)        DEFAULT NULL COMMENT '来源证书文件SHA256',
    source_pdf_page     VARCHAR(16)     DEFAULT NULL COMMENT 'PDF物理页码（从1开始）',
    source_printed_page VARCHAR(16)     DEFAULT NULL COMMENT '证书正文印刷页码',
    source_section      VARCHAR(64)     DEFAULT NULL COMMENT '定值所在章节',
    source_excerpt      TEXT            DEFAULT NULL COMMENT '原文摘录（追溯依据）',
    extraction_method   VARCHAR(32)     DEFAULT NULL COMMENT 'pdftotext/ocr/manual',
    verified_by         VARCHAR(64)     DEFAULT NULL,
    verified_at         DATETIME        DEFAULT NULL,
    verified_basis      VARCHAR(255)    DEFAULT NULL COMMENT '核验依据',
    verified_note       VARCHAR(255)    DEFAULT NULL COMMENT '核验意见',
    value_key          VARCHAR(255)    NOT NULL COMMENT '幂等唯一键',
    created_at         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_batch_value (batch_id, value_key),
    CONSTRAINT fk_bv_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB COMMENT='批次定值表（多组分/多波长/多温度，一批准多条）';

-- ------------------------------------------------------------
-- 4. 库存表 stock（bottle 模式为唯一事实来源；container 模式为容器数量缓存）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stock (
    id              INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    batch_id        INT UNSIGNED    NOT NULL COMMENT '批次，batch.id（一物一批一条）',
    quantity        INT             NOT NULL DEFAULT 0 COMMENT 'bottle模式=现存整瓶数；container模式=容器数量缓存',
    min_quantity    DECIMAL(24,12)  DEFAULT NULL COMMENT '批次库存下限（NULL=未配置）',
    location        VARCHAR(64)     DEFAULT NULL,
    quantity_status VARCHAR(32)     DEFAULT 'pending_count' COMMENT 'pending_count待盘点/confirmed已确认',
    tracking_mode   VARCHAR(16)     DEFAULT 'bottle' COMMENT 'bottle整瓶/container容器明细',
    data_source     VARCHAR(32)     DEFAULT NULL,
    last_counted_at DATETIME        DEFAULT NULL,
    updated_by      VARCHAR(64)     DEFAULT NULL,
    updated_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_stock_batch (batch_id),
    CONSTRAINT fk_stock_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB COMMENT='库存表';

-- ------------------------------------------------------------
-- 5. 容器表 container（开瓶余量/气瓶独立管理；container 模式唯一事实来源）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS container (
    id                  INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    batch_id            INT UNSIGNED    NOT NULL COMMENT '批次，batch.id',
    container_code      VARCHAR(64)     NOT NULL COMMENT '容器编号',
    initial_quantity    DECIMAL(24,12)  NOT NULL COMMENT '初始数量',
    remaining_quantity  DECIMAL(24,12)  NOT NULL COMMENT '剩余数量',
    quantity_unit       VARCHAR(32)     NOT NULL COMMENT '数量单位（不同单位禁止混加）',
    opened_at           DATETIME        DEFAULT NULL,
    opened_by           VARCHAR(64)     DEFAULT NULL,
    opened_by_user_id   INT UNSIGNED    DEFAULT NULL,
    opened_expiry_date  DATE            DEFAULT NULL COMMENT '开瓶有效期（实际使用截止=与批次有效期取较早者）',
    opened_expiry_at    DATETIME        DEFAULT NULL COMMENT '开瓶有效截止时间（精确到秒）',
    first_used_at       DATETIME        DEFAULT NULL COMMENT '首次实际使用时间',
    last_used_at        DATETIME        DEFAULT NULL COMMENT '最近使用时间',
    discarded_at        DATETIME        DEFAULT NULL COMMENT '报废/待处置时间',
    location            VARCHAR(64)     DEFAULT NULL,
    status              TINYINT         NOT NULL DEFAULT 1 COMMENT '1未开封 2使用中 3已耗尽 4已报废 5待盘点',
    quantity_status     VARCHAR(32)     DEFAULT 'pending_count' COMMENT 'pending_count待盘点/confirmed已确认',
    low_quantity        DECIMAL(24,12)  DEFAULT NULL COMMENT '单瓶低余量阈值',
    remark              VARCHAR(255)    DEFAULT NULL,
    data_source         VARCHAR(32)     DEFAULT NULL,
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_container_code (batch_id, container_code),
    KEY idx_container_batch (batch_id),
    CONSTRAINT fk_container_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB COMMENT='容器表（开瓶余量/气瓶独立管理）';

-- ------------------------------------------------------------
-- 6. 出入库流水表 stock_log（append-only，不可篡改）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stock_log (
    id               INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    batch_id         INT UNSIGNED    NOT NULL COMMENT '批次，batch.id',
    container_id     INT UNSIGNED    DEFAULT NULL COMMENT '容器，container.id',
    change_type      TINYINT         NOT NULL COMMENT '1入库 2领用/使用 3报废 4调整 5盘点 6开瓶',
    quantity         DECIMAL(24,12)  NOT NULL COMMENT '变动数量（实际单位见 quantity_unit）',
    quantity_unit    VARCHAR(32)     DEFAULT NULL COMMENT '实际计量单位',
    before_quantity  DECIMAL(24,12)  DEFAULT NULL COMMENT '变动前数量',
    after_quantity   DECIMAL(24,12)  DEFAULT NULL COMMENT '变动后数量',
    operator         VARCHAR(64)     DEFAULT NULL COMMENT '实际经手人（兼容旧字段）',
    operator_user_id INT UNSIGNED    DEFAULT NULL COMMENT '系统操作人用户id（可信登录身份）',
    handled_by       VARCHAR(64)     DEFAULT NULL COMMENT '实际经手人姓名',
    purpose          VARCHAR(255)    DEFAULT NULL COMMENT '用途/备注',
    reason           VARCHAR(255)    DEFAULT NULL COMMENT '盘点/报废/调整原因',
    task             VARCHAR(128)    DEFAULT NULL COMMENT '关联的检定/校准任务',
    request_id       VARCHAR(64)     DEFAULT NULL COMMENT '幂等ID，同一请求重复提交只生效一次',
    idempotency_key  CHAR(64)        DEFAULT NULL COMMENT '完整业务参数哈希（同 request_id 参数一致性校验）',
    data_source      VARCHAR(32)     DEFAULT 'operation' COMMENT 'operation真实业务/demo演示数据',
    created_at       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_log_request (request_id),
    KEY idx_log_batch (batch_id),
    KEY idx_log_container (container_id),
    KEY idx_log_idem (idempotency_key),
    CONSTRAINT fk_log_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB COMMENT='出入库流水表（append-only）';

-- ------------------------------------------------------------
-- 7. 证书表 certificate（原件+元数据+核验状态；上传草稿 batch_id 可为空）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS certificate (
    id                  INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    batch_id            INT UNSIGNED    DEFAULT NULL COMMENT '所属批次（上传草稿可为空）',
    cert_version        VARCHAR(16)     DEFAULT NULL COMMENT '证书版本号，如 2.0',
    cert_no             VARCHAR(64)     DEFAULT NULL COMMENT '证书编号（如有）',
    file_path           VARCHAR(512)    DEFAULT NULL COMMENT '受控相对路径（attachments/ 下）',
    original_filename   VARCHAR(255)    DEFAULT NULL COMMENT '原始文件名',
    source_path         VARCHAR(512)    DEFAULT NULL COMMENT '原始来源路径（归档前）',
    file_sha256         CHAR(64)        DEFAULT NULL COMMENT '文件SHA256（重复检测）',
    file_size           INT UNSIGNED    DEFAULT NULL,
    mime_type           VARCHAR(64)     DEFAULT 'application/pdf',
    file_type           VARCHAR(32)     DEFAULT NULL COMMENT 'certificate/record/verification 等',
    issued_by           VARCHAR(255)    DEFAULT NULL COMMENT '发证单位',
    issued_date         DATE            DEFAULT NULL COMMENT '发证/定值日期',
    is_current          TINYINT         NOT NULL DEFAULT 1 COMMENT '1=当前版本 0=历史版本',
    duplicate_of_id     INT UNSIGNED    DEFAULT NULL COMMENT '完全相同的文件副本指向首条记录',
    extraction_id       INT UNSIGNED    DEFAULT NULL,
    verification_status VARCHAR(32)     DEFAULT 'pending_extraction' COMMENT 'pending_extraction/pending/verified/rejected',
    data_source         VARCHAR(32)     DEFAULT NULL COMMENT 'certificate/import/upload/manual',
    uploaded_by         VARCHAR(64)     DEFAULT NULL,
    updated_by          VARCHAR(64)     DEFAULT NULL,
    remark              VARCHAR(255)    DEFAULT NULL,
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_cert_batch (batch_id),
    KEY idx_cert_sha256 (file_sha256),
    CONSTRAINT fk_cert_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB COMMENT='标准物质证书表';

-- ------------------------------------------------------------
-- 8. 证书识别草稿表 certificate_extraction（人工确认前不入正式档案）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS certificate_extraction (
    id                   INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    certificate_id       INT UNSIGNED  NOT NULL,
    extracted_json       JSON          DEFAULT NULL COMMENT 'Agent结构化识别结果',
    validation_errors    JSON          DEFAULT NULL COMMENT '字段校验结果',
    status               VARCHAR(32)   NOT NULL DEFAULT 'pending' COMMENT 'pending/confirmed/rejected',
    uploaded_at          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    uploaded_by          VARCHAR(64)   DEFAULT NULL,
    uploaded_by_user_id  INT UNSIGNED  DEFAULT NULL,
    confirmed_at         DATETIME      DEFAULT NULL,
    confirmed_by         VARCHAR(64)   DEFAULT NULL,
    confirmed_by_user_id INT UNSIGNED  DEFAULT NULL,
    reject_reason        VARCHAR(255)  DEFAULT NULL,
    source               VARCHAR(32)   DEFAULT 'agent',
    created_at           DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_ext_cert (certificate_id),
    CONSTRAINT fk_ext_cert FOREIGN KEY (certificate_id) REFERENCES certificate (id)
) ENGINE=InnoDB COMMENT='证书识别草稿表';

-- ------------------------------------------------------------
-- 9. 仪器/检定装置表 device（区分考核证书与设备自身检定/校准）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS device (
    id                      INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    name                    VARCHAR(128)    NOT NULL COMMENT '仪器/装置名称',
    device_type             VARCHAR(32)     DEFAULT 'measurement_standard' COMMENT 'measurement_standard计量标准/supporting配套仪器',
    asset_no                VARCHAR(64)     DEFAULT NULL COMMENT '资产编号',
    metrology_code          VARCHAR(32)     DEFAULT NULL COMMENT '计量标准代码',
    model                   VARCHAR(64)     DEFAULT NULL COMMENT '设备型号',
    manufacturer            VARCHAR(128)    DEFAULT NULL COMMENT '制造厂家',
    serial_no               VARCHAR(64)     DEFAULT NULL COMMENT '出厂编号',
    owner_unit              VARCHAR(128)    DEFAULT NULL COMMENT '建标单位',
    location                VARCHAR(64)     DEFAULT NULL COMMENT '存放位置',
    manager                 VARCHAR(64)     DEFAULT NULL COMMENT '管理人员',
    verify_range            TEXT            DEFAULT NULL COMMENT '测量范围描述',
    uncertainty             VARCHAR(255)    DEFAULT NULL COMMENT '不确定度/准确度等级',
    cert_no                 VARCHAR(64)     DEFAULT NULL COMMENT '计量标准考核证书编号',
    cert_valid_from         DATE            DEFAULT NULL COMMENT '考核证书有效期起',
    cert_valid_to           DATE            DEFAULT NULL COMMENT '考核证书有效期至（仅考核证书，不等同校准有效期）',
    verification_cycle_months INT           DEFAULT NULL COMMENT '检定/校准周期（月）',
    last_verification_date  DATE            DEFAULT NULL COMMENT '上次检定/校准日期',
    next_verification_date  DATE            DEFAULT NULL COMMENT '下次检定/校准日期',
    status                  TINYINT         NOT NULL DEFAULT 1 COMMENT '1=启用 2=停用',
    verification_status     VARCHAR(32)     DEFAULT 'pending',
    data_source             VARCHAR(32)     DEFAULT NULL,
    source_device_certificate_id INT UNSIGNED DEFAULT NULL COMMENT '来源：考核证书 device_certificate.id',
    source_type             VARCHAR(32)     DEFAULT NULL COMMENT 'device_certificate/manual/demo',
    updated_by              VARCHAR(64)     DEFAULT NULL,
    remark                  VARCHAR(255)    DEFAULT NULL,
    created_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE=InnoDB COMMENT='仪器/检定装置表';

-- ------------------------------------------------------------
-- 10. 设备证书档案表 device_certificate（考核/检定/校准，支持历史版本）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS device_certificate (
    id                INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    device_id         INT UNSIGNED  NOT NULL,
    cert_type         VARCHAR(32)   NOT NULL DEFAULT 'assessment' COMMENT 'assessment考核/verification检定/calibration校准',
    cert_no           VARCHAR(64)   DEFAULT NULL,
    cert_version      VARCHAR(16)   DEFAULT NULL,
    valid_from        DATE          DEFAULT NULL,
    valid_to          DATE          DEFAULT NULL,
    file_path         VARCHAR(512)  DEFAULT NULL,
    original_filename VARCHAR(255)  DEFAULT NULL,
    file_sha256       CHAR(64)      DEFAULT NULL,
    issued_by         VARCHAR(255)  DEFAULT NULL,
    issued_date       DATE          DEFAULT NULL,
    is_current        TINYINT       NOT NULL DEFAULT 1,
    source_path       VARCHAR(512)  DEFAULT NULL,
    data_source       VARCHAR(32)   DEFAULT NULL,
    created_at        DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_device_cert (device_id, cert_type, cert_no),
    CONSTRAINT fk_dc_device FOREIGN KEY (device_id) REFERENCES device (id)
) ENGINE=InnoDB COMMENT='设备证书档案表';

-- ------------------------------------------------------------
-- 10.1 考核证书组分定值表 device_certificate_value
-- ------------------------------------------------------------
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
    verification_status     VARCHAR(32)     DEFAULT 'machine_extracted',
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

-- ------------------------------------------------------------
-- 11. 仪器-物资关联表 device_material（兼容旧接口）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS device_material (
    id          INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    device_id   INT UNSIGNED    NOT NULL COMMENT '仪器，device.id',
    material_id INT UNSIGNED    NOT NULL COMMENT '标准物质，material.id',
    usage_note  VARCHAR(255)    DEFAULT NULL COMMENT '用途说明',
    created_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_dev_mat (device_id, material_id),
    CONSTRAINT fk_dm_device   FOREIGN KEY (device_id)   REFERENCES device (id),
    CONSTRAINT fk_dm_material FOREIGN KEY (material_id) REFERENCES material (id)
) ENGINE=InnoDB COMMENT='仪器-标准物质关联表';

-- ------------------------------------------------------------
-- 12. 检定项目表 project
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS project (
    id                  INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    code                VARCHAR(64)     DEFAULT NULL COMMENT '项目编号/规程代码，如 JJG 700-2016',
    name                VARCHAR(128)    NOT NULL,
    category            VARCHAR(64)     DEFAULT NULL COMMENT '检定/校准/测试',
    description         TEXT            DEFAULT NULL,
    standard_code       VARCHAR(64)     DEFAULT NULL COMMENT '计量标准代码',
    status              TINYINT         NOT NULL DEFAULT 1 COMMENT '1=在用 2=停用',
    verification_status VARCHAR(32)     DEFAULT 'pending',
    data_source         VARCHAR(32)     DEFAULT NULL,
    source_device_certificate_id INT UNSIGNED DEFAULT NULL,
    source_type         VARCHAR(32)     DEFAULT NULL,
    verified_by         VARCHAR(64)     DEFAULT NULL,
    verified_at         DATETIME        DEFAULT NULL,
    verified_basis      VARCHAR(255)    DEFAULT NULL COMMENT '核验依据',
    verified_note       VARCHAR(255)    DEFAULT NULL COMMENT '核验意见',
    updated_by          VARCHAR(64)     DEFAULT NULL,
    remark              VARCHAR(255)    DEFAULT NULL,
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_project_code (code)
) ENGINE=InnoDB COMMENT='检定项目表';

-- ------------------------------------------------------------
-- 13. 项目-标准物质关联表 project_material
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS project_material (
    id                        INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    project_id                INT UNSIGNED    NOT NULL,
    material_id               INT UNSIGNED    NOT NULL,
    requirement_type          VARCHAR(16)     NOT NULL DEFAULT 'required' COMMENT 'required必需/optional可选',
    expected_usage            DECIMAL(24,12)  DEFAULT NULL COMMENT '预计单次用量',
    usage_unit                VARCHAR(32)     DEFAULT NULL COMMENT '使用单位',
    concentration_requirement VARCHAR(255)    DEFAULT NULL COMMENT '浓度要求',
    usage_note                VARCHAR(255)    DEFAULT NULL COMMENT '使用说明',
    basis                     VARCHAR(255)    DEFAULT NULL COMMENT '关联依据（证书编号等）',
    verification_status       VARCHAR(32)     DEFAULT 'pending' COMMENT 'confirmed已确认/pending待确认',
    source_device_certificate_id INT UNSIGNED DEFAULT NULL,
    source_type               VARCHAR(32)     DEFAULT NULL,
    created_at                DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at                DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_project_material (project_id, material_id),
    CONSTRAINT fk_pm_project  FOREIGN KEY (project_id)  REFERENCES project (id),
    CONSTRAINT fk_pm_material FOREIGN KEY (material_id) REFERENCES material (id)
) ENGINE=InnoDB COMMENT='项目-标准物质关联表';

-- ------------------------------------------------------------
-- 14. 项目-设备关联表 project_device
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS project_device (
    id                  INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    project_id          INT UNSIGNED  NOT NULL,
    device_id           INT UNSIGNED  NOT NULL,
    relation_role       VARCHAR(32)   DEFAULT 'supporting' COMMENT 'measurement_standard主标准/supporting配套',
    requirement_type    VARCHAR(16)   DEFAULT 'required' COMMENT 'required/optional',
    usage_note          VARCHAR(255)  DEFAULT NULL,
    basis               VARCHAR(255)  DEFAULT NULL,
    verification_status VARCHAR(32)   DEFAULT 'pending',
    source_device_certificate_id INT UNSIGNED DEFAULT NULL,
    source_type         VARCHAR(32)   DEFAULT NULL,
    created_at          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_project_device (project_id, device_id),
    CONSTRAINT fk_pd_project FOREIGN KEY (project_id) REFERENCES project (id),
    CONSTRAINT fk_pd_device  FOREIGN KEY (device_id)  REFERENCES device (id)
) ENGINE=InnoDB COMMENT='项目-设备关联表';

-- ------------------------------------------------------------
-- 15. 系统用户表 sys_user（F6 权限）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sys_user (
    id            INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    username      VARCHAR(64)   NOT NULL COMMENT '登录名',
    password_hash VARCHAR(255)  NOT NULL COMMENT 'PBKDF2-SHA256（兼容旧版 sha256(salt+密码)）',
    salt          VARCHAR(32)   DEFAULT NULL COMMENT '旧格式盐；PBKDF2 已内含',
    real_name     VARCHAR(64)   DEFAULT NULL COMMENT '姓名',
    role          TINYINT       NOT NULL DEFAULT 3 COMMENT '1=管理员 2=操作员 3=查询员',
    status        TINYINT       NOT NULL DEFAULT 1 COMMENT '1=启用 2=停用',
    last_login_at DATETIME      DEFAULT NULL,
    remark        VARCHAR(255)  DEFAULT NULL,
    created_at    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_user_name (username)
) ENGINE=InnoDB COMMENT='系统用户表';

-- ------------------------------------------------------------
-- 16. 统一审计日志表 audit_log（append-only）
-- ------------------------------------------------------------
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

-- ------------------------------------------------------------
-- 17. 预警事件表 alert_event（去重/生命周期）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alert_event (
    id             INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    alert_type     VARCHAR(64)   NOT NULL COMMENT 'expired/expiring_*/low_stock_*/exhausted/pending_count/projected_shortage/opened_expiring/device_*',
    severity       VARCHAR(16)   NOT NULL DEFAULT 'info' COMMENT 'info/warning/critical',
    target_type    VARCHAR(32)   DEFAULT NULL,
    target_id      INT UNSIGNED  DEFAULT NULL,
    dedupe_key     VARCHAR(255)  NOT NULL,
    active_key     VARCHAR(255)  DEFAULT NULL COMMENT '打开状态去重键；解除置NULL，再次发生可重新触发',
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

-- ------------------------------------------------------------
-- 18. 系统配置表 system_setting
-- ------------------------------------------------------------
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

-- ------------------------------------------------------------
-- 19. 在途采购登记表 purchase_in_transit（如有数据）
-- ------------------------------------------------------------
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

-- ------------------------------------------------------------
-- 20. 人工核验待确认请求表 manual_verification_request
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS manual_verification_request (
    id                   INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    target_type          VARCHAR(32)     NOT NULL COMMENT 'batch/batch_value/material',
    target_id            INT UNSIGNED    NOT NULL COMMENT '对象ID',
    scope                VARCHAR(32)     DEFAULT 'batch_values' COMMENT 'batch_values=批次全部定值',
    expected_count       INT UNSIGNED    DEFAULT NULL,
    target_ids           JSON            DEFAULT NULL COMMENT '精确的待核验对象ID列表',
    status               VARCHAR(16)     NOT NULL DEFAULT 'pending' COMMENT 'pending/confirmed/rejected/cancelled',
    requested_basis      VARCHAR(512)    DEFAULT NULL COMMENT '提请确认的依据',
    requested_note       VARCHAR(512)    DEFAULT NULL,
    requested_by         VARCHAR(64)     DEFAULT 'system',
    requested_at         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    confirmed_by         VARCHAR(64)     DEFAULT NULL COMMENT '实际确认人账号（真实登录身份）',
    confirmed_by_user_id INT UNSIGNED    DEFAULT NULL,
    confirmed_at         DATETIME        DEFAULT NULL,
    confirmed_basis      VARCHAR(512)    DEFAULT NULL,
    confirmed_note       VARCHAR(512)    DEFAULT NULL,
    rejected_by          VARCHAR(64)     DEFAULT NULL,
    rejected_at          DATETIME        DEFAULT NULL,
    reject_reason        VARCHAR(512)    DEFAULT NULL,
    created_at           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_mvr_target (target_type, target_id),
    KEY idx_mvr_status (status)
) ENGINE=InnoDB COMMENT='人工核验待确认请求';

-- ------------------------------------------------------------
-- 21. 包装换算关系表 unit_conversion（计数单位/包装与体积质量的换算依据）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS unit_conversion (
    id          INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    material_id INT UNSIGNED    DEFAULT NULL COMMENT '物质ID（NULL=全局换算，适用于所有物质）',
    from_unit   VARCHAR(32)     NOT NULL COMMENT '源单位，如 盒/瓶/mL',
    to_unit     VARCHAR(32)     NOT NULL COMMENT '目标单位，如 支/mL',
    factor      DECIMAL(24,12)  NOT NULL COMMENT '换算因子：1 from_unit = factor to_unit',
    source      VARCHAR(32)     DEFAULT NULL COMMENT 'manual/import/certificate',
    updated_by  VARCHAR(64)     DEFAULT NULL,
    created_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_unit_conv (material_id, from_unit, to_unit),
    KEY idx_uc_material (material_id),
    CONSTRAINT fk_uc_material FOREIGN KEY (material_id) REFERENCES material (id)
) ENGINE=InnoDB COMMENT='包装换算关系表';

-- ------------------------------------------------------------
-- 20. 数据库版本管理表 schema_migrations
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS schema_migrations (
    id         INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    version    VARCHAR(64)   NOT NULL,
    name       VARCHAR(255)  DEFAULT NULL,
    checksum   VARCHAR(64)   DEFAULT NULL,
    applied_at DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_migration_version (version)
) ENGINE=InnoDB COMMENT='数据库迁移版本表';
