-- ============================================================
-- 旧版（2026-12-16 之前）8 张表结构 + 最小真实数据种子
-- 仅用于测试“旧数据库增量升级 + 真实数据导入幂等”，不含业务真库。
-- ============================================================
USE stdmaterial_test_legacy;

CREATE TABLE material (
    id                 INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    code               VARCHAR(64)      DEFAULT NULL,
    name               VARCHAR(128)     NOT NULL,
    name_en            VARCHAR(128)     DEFAULT NULL,
    cas_no             VARCHAR(32)      DEFAULT NULL,
    standard_value     DECIMAL(12,4)    DEFAULT NULL,
    value_unit         VARCHAR(16)      DEFAULT NULL,
    rel_uncertainty    DECIMAL(6,3)     DEFAULT NULL,
    uncertainty_note   VARCHAR(32)      DEFAULT NULL,
    category           VARCHAR(32)      DEFAULT NULL,
    producer           VARCHAR(128)     DEFAULT NULL,
    producer_phone     VARCHAR(64)      DEFAULT NULL,
    pack_spec          VARCHAR(64)      DEFAULT NULL,
    storage_condition  VARCHAR(64)      DEFAULT NULL,
    hazard_note        VARCHAR(255)     DEFAULT NULL,
    remark             VARCHAR(255)     DEFAULT NULL,
    status             TINYINT          NOT NULL DEFAULT 1,
    created_at         DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_material_code (code)
) ENGINE=InnoDB;

CREATE TABLE batch (
    id                  INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    material_id         INT UNSIGNED    NOT NULL,
    batch_no            VARCHAR(64)     NOT NULL,
    certification_date  DATE            DEFAULT NULL,
    expiry_date         DATE            DEFAULT NULL,
    status              TINYINT         NOT NULL DEFAULT 1,
    remark              VARCHAR(255)    DEFAULT NULL,
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_batch (material_id, batch_no),
    CONSTRAINT fk_batch_material FOREIGN KEY (material_id) REFERENCES material (id)
) ENGINE=InnoDB;

CREATE TABLE certificate (
    id           INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    batch_id     INT UNSIGNED    NOT NULL,
    cert_version VARCHAR(16)     DEFAULT NULL,
    file_path    VARCHAR(255)    DEFAULT NULL,
    issued_by    VARCHAR(128)    DEFAULT NULL,
    issued_date  DATE            DEFAULT NULL,
    created_at   DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_cert_batch (batch_id),
    CONSTRAINT fk_cert_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB;

CREATE TABLE stock (
    id           INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    batch_id     INT UNSIGNED    NOT NULL,
    quantity     INT             NOT NULL DEFAULT 0,
    min_quantity INT             NOT NULL DEFAULT 0,
    location     VARCHAR(64)     DEFAULT NULL,
    updated_at   DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_stock_batch (batch_id),
    CONSTRAINT fk_stock_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB;

CREATE TABLE stock_log (
    id           INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    batch_id     INT UNSIGNED    NOT NULL,
    change_type  TINYINT         NOT NULL,
    quantity     INT             NOT NULL,
    operator     VARCHAR(64)     DEFAULT NULL,
    purpose      VARCHAR(255)    DEFAULT NULL,
    task         VARCHAR(128)    DEFAULT NULL,
    request_id   VARCHAR(64)     DEFAULT NULL,
    created_at   DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_log_request (request_id),
    KEY idx_log_batch (batch_id),
    CONSTRAINT fk_log_batch FOREIGN KEY (batch_id) REFERENCES batch (id)
) ENGINE=InnoDB;

CREATE TABLE device (
    id              INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    name            VARCHAR(128)    NOT NULL,
    asset_no        VARCHAR(64)     DEFAULT NULL,
    metrology_code  VARCHAR(32)     DEFAULT NULL,
    owner_unit      VARCHAR(128)    DEFAULT NULL,
    verify_range    TEXT            DEFAULT NULL,
    uncertainty     VARCHAR(128)    DEFAULT NULL,
    cert_valid_from DATE            DEFAULT NULL,
    cert_valid_to   DATE            DEFAULT NULL,
    status          TINYINT         NOT NULL DEFAULT 1,
    created_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE=InnoDB;

CREATE TABLE device_material (
    id          INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    device_id   INT UNSIGNED    NOT NULL,
    material_id INT UNSIGNED    NOT NULL,
    usage_note  VARCHAR(255)    DEFAULT NULL,
    created_at  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_dev_mat (device_id, material_id),
    CONSTRAINT fk_dm_device   FOREIGN KEY (device_id)   REFERENCES device (id),
    CONSTRAINT fk_dm_material FOREIGN KEY (material_id) REFERENCES material (id)
) ENGINE=InnoDB;

CREATE TABLE sys_user (
    id            INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    username      VARCHAR(64)   NOT NULL,
    password_hash CHAR(64)      NOT NULL,
    salt          CHAR(16)      NOT NULL,
    real_name     VARCHAR(64)   DEFAULT NULL,
    role          TINYINT       NOT NULL DEFAULT 3,
    status        TINYINT       NOT NULL DEFAULT 1,
    created_at    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_user_name (username)
) ENGINE=InnoDB;

-- ---------- 最小真实数据（模拟 2026-12-16 导入后的旧库状态）----------
INSERT INTO material (id, code, name, standard_value, value_unit, rel_uncertainty, uncertainty_note, category, producer, pack_spec, storage_condition, remark) VALUES
 (1,'GBW(E) 130103','无水乙醇中甲基对硫磷',10.3000,'ng/uL',3.000,'k=2','国家二级','中国计量科学研究院','1mL/瓶（2mL棕色安瓿瓶熔封）','低温、避光',NULL),
 (3,'GBW(E) 130102','异辛烷中正十六烷',100.0000,'ng/µL',3.000,'k=2','国家二级','中国计量科学研究院','1mL/瓶','（4~25）℃保存',NULL),
 (4,'GBW(E) 130104','异辛烷中丙体六六六',100.0000,'ng/mL',3.000,'k=2','国家二级','中国计量科学研究院','1mL/瓶','室温避光',NULL),
 (9,'GBW(E) 130168','液相色谱检定用溶液标准物质（萘-甲醇溶液）',NULL,'g/mL',4.000,'k=2','国家二级','中国计量科学研究院','3mL/支（玻璃安瓿）','阴凉、干燥、避光','7浓度系列之一，标准值 1.00×10⁻⁷ g/mL（超出字段精度）'),
 (14,'GBW(E) 061662','氮中甲烷',NULL,'%mol/mol',1.500,'k=2','国家二级','杭州新世纪混合气体有限公司','气瓶（4L/2L）','远离热源、避光','标气浓度随批次 0.995~1.06 %mol/mol');

INSERT INTO batch (id, material_id, batch_no, certification_date, expiry_date, remark) VALUES
 (1,1,'2506','2025-04-04','2027-04-03',NULL),
 (13,9,'25004','2025-09-28','2027-09-27',NULL),
 (14,9,'25006','2025-09-29','2027-09-28',NULL),
 (15,9,'26003','2026-05-25','2028-05-24',NULL),
 (23,14,'2311',NULL,'2024-11-30','旧占位批号：效期取自文件名'),
 (24,14,'2411',NULL,'2025-11-30','旧占位批号：效期取自文件名'),
 (25,14,'2511',NULL,'2026-11-30','旧占位批号：效期取自文件名'),
 (26,14,'2611',NULL,'2027-11-30','旧占位批号：效期取自文件名');

INSERT INTO certificate (batch_id, cert_version, file_path, issued_by, issued_date) VALUES
 (1,'2.0','attachments/GBW(E)130103-气相色谱仪检定用标准物质(甲基对硫磷-无水乙醇溶液)-2506-2704(1).pdf','中国计量科学研究院','2025-04-04'),
 (13,'2.0','attachments/市质科院数据/液相/130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-7浓度/GBW(E)130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-25004-25.09-27.09.pdf','中国计量科学研究院','2025-09-28'),
 (14,'2.0','attachments/市质科院数据/液相/130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-7浓度/GBW(E)130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-27.09.pdf','中国计量科学研究院','2025-09-29'),
 (15,'2.0','attachments/市质科院数据/液相/130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-7浓度/GBW(E)130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-26003-2805.pdf','中国计量科学研究院','2026-05-25'),
 (23,NULL,'attachments/市质科院数据/气相/氮中甲烷气体/氮中甲烷23.11-24.11.pdf',NULL,NULL),
 (24,NULL,'attachments/市质科院数据/气相/氮中甲烷气体/氮中甲烷24.11-25.11.pdf',NULL,NULL),
 (25,NULL,'attachments/市质科院数据/气相/氮中甲烷气体/氮中甲烷25.11-26.11.pdf',NULL,NULL),
 (26,NULL,'attachments/市质科院数据/气相/氮中甲烷气体/氮中甲烷_202611-27.11.pdf',NULL,NULL);

INSERT INTO stock (batch_id, quantity, min_quantity, location) VALUES
 (1,5,2,'低温柜A-01'),(13,0,1,NULL),(14,0,1,NULL),(15,0,1,NULL),
 (23,0,1,NULL),(24,0,1,NULL),(25,0,1,NULL),(26,0,1,NULL);

INSERT INTO stock_log (batch_id, change_type, quantity, operator, purpose, task, request_id, created_at) VALUES
 (1,1,17,'王小明','首批采购入库',NULL,NULL,'2026-06-01 09:30:00'),
 (1,2,2,'王小明','检定领用','某食品企业气相色谱仪检定',NULL,'2026-06-10 14:00:00');

INSERT INTO device (id, name, asset_no, metrology_code, owner_unit, cert_valid_from, cert_valid_to) VALUES
 (1,'气相色谱仪检定装置','201902','46116907','杭州市质量技术监督检测院','2023-08-28','2027-08-28'),
 (2,'液相色谱仪检定装置',NULL,'46116901','杭州市质量技术监督检测院','2023-08-28','2027-08-28');

INSERT INTO device_material (device_id, material_id, usage_note) VALUES
 (1,1,'FPD 检测器检定/校准用'),(1,3,'检定用'),(1,4,'检定用'),(1,14,'GC 检定用（氮中甲烷）'),
 (2,9,'HPLC 检定用（萘-甲醇）');

INSERT INTO sys_user (id, username, password_hash, salt, real_name, role, status) VALUES
 (1,'admin','69eea49f09ac63cd016ece5028f73ec3058ebde1d6b0e8a48b32dfb7203d41d5','s0001','系统管理员',1,1),
 (2,'xiaowang','28158ee837150bf46e036f1ce937acb5199214170aefa5675075a08cc67629a3','s0002','王小明',2,1),
 (3,'guest','d585e1dc9b812c1abc3634f86eb77d45449714bc44dda79be926612b84963501','s0003','查询账号',3,1);
