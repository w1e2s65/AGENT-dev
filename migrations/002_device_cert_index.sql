-- ============================================================
-- 迁移 002：device_certificate 唯一键修正
-- 背景：同一设备同一考核证书编号存在历史换版（201902 旧版 + 20270828 新版），
--       (device_id, cert_type, cert_no) 不应唯一，改为普通索引（幂等）。
-- 依赖：001 建立的 zmig_add_index / zmig_add_fk 过程。
-- ============================================================
USE stdmaterial;

DROP PROCEDURE IF EXISTS zmig_drop_index;
DROP PROCEDURE IF EXISTS zmig_drop_fk;
DELIMITER $$
CREATE PROCEDURE zmig_drop_index(IN t_name VARCHAR(128), IN i_name VARCHAR(128))
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.STATISTICS
             WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = t_name AND INDEX_NAME = i_name) THEN
    SET @s = CONCAT('ALTER TABLE `', t_name, '` DROP INDEX `', i_name, '`');
    PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
  END IF;
END$$
CREATE PROCEDURE zmig_drop_fk(IN t_name VARCHAR(128), IN fk_name VARCHAR(128))
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.TABLE_CONSTRAINTS
             WHERE CONSTRAINT_SCHEMA = DATABASE() AND TABLE_NAME = t_name
               AND CONSTRAINT_NAME = fk_name AND CONSTRAINT_TYPE = 'FOREIGN KEY') THEN
    SET @s = CONCAT('ALTER TABLE `', t_name, '` DROP FOREIGN KEY `', fk_name, '`');
    PREPARE stmt FROM @s; EXECUTE stmt; DEALLOCATE PREPARE stmt;
  END IF;
END$$
DELIMITER ;

-- 先解除外键 → 删唯一索引 → 建普通索引 → 恢复外键（外键可用普通索引）
CALL zmig_drop_fk('device_certificate','fk_dc_device');
CALL zmig_drop_index('device_certificate','uk_device_cert');
CALL zmig_add_index('device_certificate','idx_device_cert','(device_id, cert_type, cert_no)');
CALL zmig_add_fk('device_certificate','fk_dc_device','FOREIGN KEY (device_id) REFERENCES device (id)');
