-- ============================================================
-- 迁移 008（V2.3.1）：批次级证书业务规则 + 定值来源页码/原文摘录
-- - batch 增加 storage_condition / usage_note（批次级储存与使用说明，覆盖物质主表）
-- - batch_value 增加 source_pdf_page（PDF 物理页码，从1开始）、
--   source_printed_page（证书正文印刷页码）、source_section（章节）、
--   source_excerpt（原文摘录，供追溯）
-- 幂等；不修改 001~007 及其校验和。
-- ============================================================
USE stdmaterial;

CALL zmig_add_col('batch','storage_condition','TEXT DEFAULT NULL COMMENT ''批次级储存条件（覆盖物质主表）''');
CALL zmig_add_col('batch','usage_note','TEXT DEFAULT NULL COMMENT ''批次级使用说明（覆盖物质主表）''');

CALL zmig_add_col('batch_value','source_pdf_page','VARCHAR(16) DEFAULT NULL COMMENT ''PDF物理页码（从1开始）''');
CALL zmig_add_col('batch_value','source_printed_page','VARCHAR(16) DEFAULT NULL COMMENT ''证书正文印刷页码''');
CALL zmig_add_col('batch_value','source_section','VARCHAR(64) DEFAULT NULL COMMENT ''定值所在章节''');
CALL zmig_add_col('batch_value','source_excerpt','TEXT DEFAULT NULL COMMENT ''原文摘录（追溯依据）''');
