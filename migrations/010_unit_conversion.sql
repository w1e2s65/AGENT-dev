-- ============================================================
-- 迁移 010（V2.4）：包装换算关系表
-- 用途：允许配置「1盒=10支」「1瓶=100mL」等包装换算关系，解决“瓶/支/盒不能直接相加”。
-- 规则：
--   - material_id 为空 = 全局换算（适用于所有物质）；非空 = 仅该物质生效，不跨物质混用；
--   - 换算方向可逆：查询时若只配置了 to_unit -> from_unit，则自动取倒数；
--   - 计数单位（瓶/支/盒等）之间、计数↔体积/质量，只有存在明确配置才换算；
--   - 体积↔质量等物理维度跨越仍不换算（units.py 统一判定，不跨维度乱换）。
-- 幂等；不修改 001~009 及其校验和。
-- ============================================================
USE stdmaterial;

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
) ENGINE=InnoDB COMMENT='包装换算关系表（计数单位/包装与体积质量的换算依据）';
