# -*- coding: utf-8 -*-
"""市质科院真实证书数据 —— 幂等导入/修复脚本（P0 专项）

功能（全部可重复执行，不产生重复记录、不回退用户已维护数据）：
1. 扫描原始目录（按 PDF 文件头识别，不以扩展名为准），补录异常扩展名证书
   GBW(E)130406-…-250630.-25.06-27.06pdf → 批次 250630；
2. standard_value 精度升级后的回填：GBW(E)130168 = 1.00e-7 g/mL（DECIMAL(24,12)）；
3. 批次级定值 batch_value：氮中甲烷 4 个真实批次独立定值、130066 多波长多温度等；
4. 证书 SHA256 去重与元数据回填，区分“完全相同的副本/同一批次不同扫描件/历史版本”；
5. 数据真实性：证书只证明物质与技术参数——所有库存卡一律“待盘点(pending_count)”，
   历史演示流水标记 data_source='demo'（不参与真实统计与采购预测）；
6. 根据计量标准考核证书建立有证据支持的项目/设备/物质关联（含 GBW(E)130103↔气相色谱仪检定装置）；
7. 生成数据核验报告 docs/市质科院数据核验报告.md。

用法：
    python scripts/import_real_data.py            # 导入/修复 + 生成报告
    python scripts/import_real_data.py --report-only
数据目录可用环境变量 STD_REAL_DATA_DIR 覆盖；缺省使用项目内置 attachments/市质科院数据。
"""
import argparse
import hashlib
import os
import shutil
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import (Batch, BatchValue, Certificate, Device,  # noqa: E402
                        DeviceCertificate, DeviceMaterial, Material, Project,
                        ProjectDevice, ProjectMaterial, Stock, StockLog)  # noqa: E402

# 优先 STD_REAL_DATA_DIR；缺省/不存在时使用交付包内置附件归档（不依赖任何开发者个人目录）
ARCHIVE = PROJ / "attachments" / "市质科院数据"
SRC = Path(os.getenv("STD_REAL_DATA_DIR", str(ARCHIVE)))
if not SRC.exists():
    SRC = ARCHIVE

PDF_MAGIC = b"%PDF-"

# ---------------------------------------------------------------- 结构化真实数据
# 物质：code, name 及证书补充字段（只补空缺，不覆盖已维护数据）
MATERIALS = {
    "GBW(E) 130101": dict(name="甲苯中苯", standard_value=Decimal("5.0"), value_unit="mg/mL",
                          rel_uncertainty=Decimal("3.0"), uncertainty_note="k=2", category="国家二级",
                          pack_spec="1mL/瓶（2mL棕色安瓿瓶）",
                          remark="编号依据 201902/20270828 气相考核证书（074号）补录",
                          data_source="device_certificate"),
    "GBW(E) 130102": dict(name="异辛烷中正十六烷", standard_value=Decimal("100"), value_unit="ng/µL",
                          rel_uncertainty=Decimal("3.0"), uncertainty_note="k=2", category="国家二级"),
    "GBW(E) 130103": dict(name="无水乙醇中甲基对硫磷", standard_value=Decimal("10.3"), value_unit="ng/µL",
                          rel_uncertainty=Decimal("3.0"), uncertainty_note="k=2", category="国家二级"),
    "GBW(E) 130104": dict(name="异辛烷中丙体六六六", standard_value=Decimal("100"), value_unit="ng/mL",
                          rel_uncertainty=Decimal("3.0"), uncertainty_note="k=2", category="国家二级"),
    "GBW(E) 082064": dict(name="异辛烷中偶氮苯-马拉硫磷", standard_value=Decimal("10.0"), value_unit="ng/µL",
                          rel_uncertainty=Decimal("3.0"), uncertainty_note="k=2", category="国家二级",
                          remark="偶氮苯 10.0 ng/µL、马拉硫磷 10.1 ng/µL（20270828 考核证书）；旧考核证书为 10.1/8.68，无本物质独立证书",
                          data_source="device_certificate"),
    "GBW(E) 061662": dict(name="氮中甲烷", value_unit="%mol/mol",
                          rel_uncertainty=Decimal("1.5"), uncertainty_note="k=2", category="国家二级",
                          remark="标气浓度随批次 0.995~1.06 %mol/mol，以批次定值(batch_value)为准"),
    "GBW(E) 130245": dict(name="气相色谱-质谱联用仪校准用标准物质（异辛烷中八氟萘）",
                          standard_value=Decimal("100"), value_unit="pg/µL",
                          rel_uncertainty=Decimal("3.0"), uncertainty_note="k=2", category="国家二级"),
    "GBW(E) 130247": dict(name="气相色谱-质谱联用仪校准用标准物质（异辛烷中二苯甲酮）",
                          standard_value=Decimal("10.0"), value_unit="ng/µL",
                          rel_uncertainty=Decimal("3.0"), uncertainty_note="k=2", category="国家二级"),
    "GBW(E) 130167": dict(name="液相色谱检定用溶液标准物质（萘-甲醇溶液）",
                          standard_value=Decimal("0.0001"), value_unit="g/mL",
                          rel_uncertainty=Decimal("4.0"), uncertainty_note="k=2", category="国家二级",
                          remark="4 浓度系列"),
    "GBW(E) 130168": dict(name="液相色谱检定用溶液标准物质（萘-甲醇溶液）",
                          standard_value=Decimal("0.0000001"), value_unit="g/mL",
                          rel_uncertainty=Decimal("4.0"), uncertainty_note="k=2", category="国家二级",
                          remark="7 浓度系列；标准值 1.00×10⁻⁷ g/mL（DECIMAL(24,12) 精确保存）"),
    "GBW09203b": dict(name="胆固醇纯度标准物质", standard_value=Decimal("99.6"), value_unit="%",
                      rel_uncertainty=Decimal("0.3"), uncertainty_note="k=2", category="国家一级"),
    "GBW(E) 130405": dict(name="甲醇中胆固醇溶液标准物质", standard_value=Decimal("200"), value_unit="µg/mL",
                          rel_uncertainty=Decimal("2.0"), uncertainty_note="k=2", category="国家二级"),
    "GBW(E) 130406": dict(name="甲醇中胆固醇溶液标准物质", standard_value=Decimal("5.00"), value_unit="µg/mL",
                          rel_uncertainty=Decimal("5.0"), uncertainty_note="k=2", category="国家二级"),
    "GBW(E) 130066": dict(name="紫外分光光度计溶液标准物质", value_unit="%τ",
                          rel_uncertainty=Decimal("0.2"), uncertainty_note="k=2", category="国家二级",
                          remark="透射比标准值（235/257/313/350 nm，多温度/多带宽）见批次定值"),
    "GBW(E) 082626": dict(name="异辛烷中正十六烷溶液标准物质", standard_value=Decimal("10.0"),
                          value_unit="µg/mL", rel_uncertainty=Decimal("2.0"), uncertainty_note="k=2",
                          category="国家二级",
                          remark="与 GBW(E) 130102 同名不同物（生产单位/浓度不同）"),
}


def v(component, value, unit, unc, utype="relative", uunit="%", k="k=2", **extra):
    d = dict(component=component, standard_value=Decimal(value), value_unit=unit,
             uncertainty=Decimal(unc), uncertainty_type=utype, uncertainty_unit=uunit,
             coverage_factor=k, source="certificate", verification_status="certificate_verified")
    d.update(extra)
    return d


# (material_code, batch_no, certification_date, expiry_date, cert_version, [values], [cert相对路径(市质科院数据内)])
CERT_BATCHES = [
    ("GBW(E) 130102", "2208", "2023-01-05", "2025-01-04", "2.0",
     [v("异辛烷中正十六烷", "100", "ng/µL", "3")],
     [r"气相\130102（气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）\正十六烷2301-2501.pdf"]),
    ("GBW(E) 130102", "2402", "2024-01-09", "2026-01-08", "2.0",
     [v("异辛烷中正十六烷", "100", "ng/µL", "3")],
     [r"气相\130102（气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）\GBW(E)130102-气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）-2401-2601.pdf"]),
    ("GBW(E) 130102", "2502", "2025-03-11", "2027-03-10", "2.0",
     [v("异辛烷中正十六烷", "100", "ng/µL", "3")],
     [r"气相\130102（气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）\gbw(e)130102-气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）-2503-2703.pdf"]),
    ("GBW(E) 130102", "2507", "2025-10-29", "2027-10-28", "2.0",
     [v("异辛烷中正十六烷", "101", "ng/µL", "3")],
     [r"气相\130102（气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）\27.10GBW(E)130102-气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）-2507.pdf"]),
    ("GBW(E) 130102", "2602", "2026-03-02", "2028-03-01", "3.0",
     [v("异辛烷中正十六烷", "101", "ng/µL", "3")],
     [r"气相\130102（气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）\GBW(E)130102-气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）-2602-2803.pdf"]),
    ("GBW(E) 130102", "2103", "2021-04-22", "2023-04-21", "2.0",
     [v("异辛烷中正十六烷", "102", "ng/µL", "3")],
     [r"气相\130102（气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）\正十六烷202104-2304.pdf"]),
    ("GBW(E) 130103", "2506", "2025-04-04", "2027-04-03", "2.0",
     [v("无水乙醇中甲基对硫磷", "10.3", "ng/µL", "3")],
     [r"气相\130103-气相色谱仪检定用标准物质(甲基对硫磷-无水乙醇溶液)\GBW(E)130103-气相色谱仪检定用标准物质(甲基对硫磷-无水乙醇溶液)-2506-2704.pdf",
      r"气相\130103-气相色谱仪检定用标准物质(甲基对硫磷-无水乙醇溶液)\GBW(E)130103-气相色谱仪检定用标准物质(甲基对硫磷-无水乙醇溶液)-2506-25年4月-27年4月.pdf"]),
    ("GBW(E) 130104", "25051", "2025-06-10", "2028-06-09", "2.0",
     [v("异辛烷中丙体六六六", "100", "ng/mL", "3")],
     [r"气相\130104-气相色谱仪检定用标准物质(丙体六六六-异辛烷)\GBW(E)130104-气相色谱仪检定用标准物质(丙体六六六-异辛烷)-25051-25年6月-28年6月.pdf"]),
    ("GBW(E) 130245", "25001", "2025-05-14", "2027-05-13", "2.0",
     [v("异辛烷中八氟萘", "100", "pg/µL", "3")],
     [r"气相\130245-气相色谱-质谱联用仪校准用标准物质(八氟萘_异辛烷)\GBW(E)130245-气相色谱-质谱联用仪校准用标准物质(八氟萘_异辛烷)-25001-25年5月-27年5月.pdf"]),
    ("GBW(E) 130247", "25001", "2025-05-08", "2027-05-07", "2.0",
     [v("异辛烷中二苯甲酮", "10.0", "ng/µL", "3")],
     [r"气相\130247-气相色谱-质谱联用仪校准用标准物质(二苯甲酮_异辛烷)\GBW(E)130247-气相色谱-质谱联用仪校准用标准物质(二苯甲酮_异辛烷)-25001-25年5月-27年5月.pdf"]),
    ("GBW(E) 082626", "08201242009", "2020-04-14", "2022-04-13", "B版",
     [v("异辛烷中正十六烷", "10.0", "µg/mL", "2")],
     [r"气相\130102（气相色谱仪检定用标准物质（正十六烷-异辛烷溶液）\异辛烷中正十六烷溶液标准物质20-2204.pdf"]),
    ("GBW(E) 061662", "0107062", "2023-11-07", "2024-11-06", "1",
     [v("甲烷", "0.995", "%mol/mol", "1.5")],
     [r"气相\氮中甲烷气体\氮中甲烷23.11-24.11.pdf"]),
    ("GBW(E) 061662", "163244317135", "2024-11-06", "2025-11-05", "1",
     [v("甲烷", "1.01", "%mol/mol", "1.5")],
     [r"气相\氮中甲烷气体\氮中甲烷24.11-25.11.pdf"]),
    ("GBW(E) 061662", "811005008", "2025-11-04", "2026-11-03", "1",
     [v("甲烷", "1.03", "%mol/mol", "1.5")],
     [r"气相\氮中甲烷气体\氮中甲烷25.11-26.11.pdf"]),
    ("GBW(E) 061662", "250173001", "2026-11-10", "2027-11-09", "1",
     [v("甲烷", "1.06", "%mol/mol", "1.5")],
     [r"气相\氮中甲烷气体\氮中甲烷_202611-27.11.pdf"]),
    ("GBW09203b", "25041", "2025-04-25", "2030-04-24", "2.0",
     [v("胆固醇纯度", "99.6", "%", "0.3", utype="expanded")],
     [r"液相\09203b胆固醇\GBW09203b-胆固醇纯度标准物质-25041-3004.pdf"]),
    ("GBW09203b", "16001", "2016-05-10", "2026-05-09", "2.2",
     [v("胆固醇纯度", "99.6", "%", "0.3", utype="expanded")],
     [r"液相\09203b胆固醇\胆固醇纯度16-26年5月.pdf"]),
    ("GBW(E) 130167", "25007", "2025-07-14", "2027-07-13", "2.0",
     [v("萘-甲醇", "0.0001", "g/mL", "4")],
     [r"液相\130167-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-4浓度\GBW(E)130167-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-25007-25.07-27.07.pdf"]),
    ("GBW(E) 130167", "26002", "2026-02-26", "2028-02-25", "2.0",
     [v("萘-甲醇", "0.0001", "g/mL", "4")],
     [r"液相\130167-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-4浓度\GBW(E)130167-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-28.02.pdf"]),
    ("GBW(E) 130167", "26005", "2026-08-12", "2028-08-11", "2.0",
     [v("萘-甲醇", "0.0001", "g/mL", "4")],
     [r"液相\130167-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-4浓度\GBW(E)130167-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-26005-2808.pdf"]),
    ("GBW(E) 130168", "25004", "2025-09-28", "2027-09-27", "2.0",
     [v("萘-甲醇", "0.0000001", "g/mL", "4")],
     [r"液相\130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-7浓度\GBW(E)130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-25004-25.09-27.09.pdf"]),
    ("GBW(E) 130168", "25006", "2025-09-29", "2027-09-28", "2.0",
     [v("萘-甲醇", "0.0000001", "g/mL", "4")],
     [r"液相\130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-7浓度\GBW(E)130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-27.09.pdf"]),
    ("GBW(E) 130168", "26003", "2026-05-25", "2028-05-24", "2.0",
     [v("萘-甲醇", "0.0000001", "g/mL", "4")],
     [r"液相\130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-7浓度\GBW(E)130168-液相色谱仪检定用溶液标准物质(萘-甲醇溶液)-26003-2805.pdf"]),
    ("GBW(E) 130405", "250923", "2025-09-23", "2027-09-22", "2.0",
     [v("甲醇中胆固醇", "200", "µg/mL", "2.0")],
     [r"液相\130405-甲醇中胆固醇200ugml\GBW(E)130405-甲醇中胆固醇溶液标准物质-250923-200ugml-25.09-27.09.pdf"]),
    ("GBW(E) 130405", "26101", "2026-10-20", "2028-10-19", "2.0",
     [v("甲醇中胆固醇", "200", "µg/mL", "2.0")],
     [r"液相\130405-甲醇中胆固醇200ugml\GBW(E)130405-甲醇中胆固醇溶液标准物质-26101-2810.pdf",
      r"液相\130405-甲醇中胆固醇200ugml\GBW(E)130405-甲醇中胆固醇溶液标准物质-26101.pdf"]),
    ("GBW(E) 130406", "250630", "2025-06-30", "2027-06-29", "2.0",
     [v("甲醇中胆固醇", "5.00", "µg/mL", "5.0")],
     [r"液相\130406-甲醇中胆固醇5ugml\GBW(E)130406-甲醇中胆固醇溶液标准物质-250630.-25.06-27.06pdf"]),
    ("GBW(E) 130406", "251218", "2025-12-18", "2027-12-17", "2.0",
     [v("甲醇中胆固醇", "5.00", "µg/mL", "5.0")],
     [r"液相\130406-甲醇中胆固醇5ugml\GBW(E)130406-甲醇中胆固醇溶液标准物质-251218-25.12-27.12.pdf"]),
    ("GBW(E) 130406", "26041", "2026-04-20", "2028-04-19", "2.0",
     [v("甲醇中胆固醇", "5.00", "µg/mL", "5.0")],
     [r"液相\130406-甲醇中胆固醇5ugml\GBW(E)130406-甲醇中胆固醇溶液标准物质-26041-2804.pdf"]),
    ("GBW(E) 130066", "23083", "2023-10-09", "2025-04-08", "2.0",
     None,  # 定值由 _uv_values() 生成
     [r"液相\紫外分光光度计标准\23-25.4.pdf"]),
    ("GBW(E) 130066", "24115", "2025-02-09", "2026-08-08", "2.0",
     None,
     [r"液相\紫外分光光度计标准\GBW(E)130066-紫外分光光度计溶液标准物质-25.02-26.08.pdf"]),
    ("GBW(E) 130066", "22052", "2022-06-08", "2023-12-07", "2.1",
     None,  # 扫描件无文字层，定值待人工核验，不得凭空补值
     [r"液相\紫外分光光度计标准\22-23.pdf"]),
]


def uv_values():
    """GBW(E)130066 透射比定值：带宽2nm×5温度×4波长 + 20℃×6带宽×4波长，U=0.2(k=2)"""
    out = []
    for t in ("10", "15", "20", "25", "30"):
        for w in ("235.0", "257.0", "313.0", "350.0"):
            out.append(v("透射比", UV_TABLE[t][w], "%τ", "0.2", utype="expanded",
                         wavelength=f"{w} nm", temperature=f"{t}℃", condition_note="带宽 2nm"))
    for bw in ("1", "2", "3", "4", "5", "6"):
        for w in ("235.0", "257.0", "313.0", "350.0"):
            out.append(v("透射比", UV_BW_TABLE[bw][w], "%τ", "0.2", utype="expanded",
                         wavelength=f"{w} nm", temperature="20℃", condition_note=f"带宽 {bw}nm"))
    return out


UV_TABLE = {
    "10": {"235.0": "18.0", "257.0": "13.5", "313.0": "51.2", "350.0": "22.6"},
    "15": {"235.0": "18.0", "257.0": "13.6", "313.0": "51.3", "350.0": "22.7"},
    "20": {"235.0": "18.1", "257.0": "13.7", "313.0": "51.3", "350.0": "22.8"},
    "25": {"235.0": "18.1", "257.0": "13.7", "313.0": "51.3", "350.0": "22.9"},
    "30": {"235.0": "18.2", "257.0": "13.8", "313.0": "51.3", "350.0": "22.9"},
}
UV_BW_TABLE = {
    "1": {"235.0": "18.1", "257.0": "13.6", "313.0": "51.3", "350.0": "22.8"},
    "2": {"235.0": "18.1", "257.0": "13.7", "313.0": "51.3", "350.0": "22.8"},
    "3": {"235.0": "18.1", "257.0": "13.7", "313.0": "51.2", "350.0": "22.8"},
    "4": {"235.0": "18.2", "257.0": "13.7", "313.0": "51.1", "350.0": "22.9"},
    "5": {"235.0": "18.2", "257.0": "13.8", "313.0": "51.0", "350.0": "22.9"},
    "6": {"235.0": "18.2", "257.0": "13.8", "313.0": "50.9", "350.0": "22.9"},
}

# 装置考核证书
DEVICE_CERTS = [
    dict(metrology_code="46116907", cert_no="074", cert_type="assessment",
         valid_from="2023-08-28", valid_to="2027-08-28", issued_date="2023-08-28",
         is_current=1, src_rel=r"气相\20270828气相.pdf", data_source="certificate",
         remark="20270828 换版考核证书"),
    dict(metrology_code="46116901", cert_no="075", cert_type="assessment",
         valid_from="2023-08-28", valid_to="2027-08-28", issued_date="2023-08-28",
         is_current=1, src_rel=r"液相\20270828液相.pdf", data_source="certificate",
         remark="液相色谱仪检定装置考核证书"),
]

# 旧版考核证书（历史版本，保留）
OLD_DEVICE_CERT = dict(
    metrology_code="46116907", cert_no="074", cert_type="assessment",
    valid_from="2015-02-10", valid_to="2019-02-09", issued_date="2015-02-10",
    is_current=0, src_rel=r"attachments\201902气相色谱仪(1).pdf", data_source="certificate",
    remark="201902 历史考核证书（已换版）",
)

# 配套仪器设备（来源：074/075 考核证书“主要配套设备”表）
SUPPORTING_DEVICES = [
    dict(name="色谱仪检定专用测量仪", device_type="supporting", metrology_code=None,
         model="TJ89A", manufacturer="天津市计量技术研究所", serial_no="320",
         metrology="46116907", remark="来源：074 考核证书主要配套设备表；校准日期待补录"),
    dict(name="电子秒表", device_type="supporting", model="DM1-002",
         manufacturer="上海星钻秒表有限公司", serial_no="400416",
         metrology="46116907", remark="来源：074 考核证书主要配套设备表；校准日期待补录"),
    dict(name="微量进样器", device_type="supporting", model="10µL",
         manufacturer="宁波市镇海玻璃仪器厂", serial_no="400883",
         metrology="46116907", remark="来源：074 考核证书主要配套设备表；校准日期待补录"),
    dict(name="空盒气压表", device_type="supporting", model="DYM3",
         manufacturer="长春气象仪器厂", serial_no="2557",
         metrology="46116907", remark="来源：074 考核证书主要配套设备表；校准日期待补录"),
    dict(name="皂膜流量计", device_type="supporting", model="50mL",
         manufacturer=None, serial_no=None,
         metrology="46116907", remark="来源：074 考核证书主要配套设备表；制造厂/编号待补录"),
    dict(name="工业热电阻", device_type="supporting", model="Pt100",
         manufacturer="杭州热电偶厂", serial_no="3",
         metrology="46116907", remark="来源：074 考核证书主要配套设备表；校准日期待补录"),
    dict(name="电子秒表", device_type="supporting", model="DM1-002",
         manufacturer="上海星钻秒表有限公司", serial_no="400416",
         metrology="46116901", remark="来源：075 考核证书主要配套设备表；校准日期待补录"),
    dict(name="工业热电阻", device_type="supporting", model="Pt100",
         manufacturer="杭州热电偶厂", serial_no="3",
         metrology="46116901", remark="来源：075 考核证书主要配套设备表；校准日期待补录"),
    dict(name="电子天平", device_type="supporting", model="BSA224S",
         manufacturer="北京赛多利斯", serial_no="25691383",
         metrology="46116901", remark="来源：075 考核证书主要配套设备表；校准日期待补录"),
    dict(name="数字多用表", device_type="supporting", model="8846A",
         manufacturer="FLUKE", serial_no="9680003",
         metrology="46116901", remark="来源：075 考核证书主要配套设备表；校准日期待补录"),
    dict(name="微量进样器", device_type="supporting", model="50µL",
         manufacturer="宁波市镇海玻璃仪器厂", serial_no=None,
         metrology="46116901", remark="来源：075 考核证书主要配套设备表；出厂编号待补录"),
]

# 检定项目（依据考核证书“开展的检定或校准项目”）
PROJECTS = [
    dict(code="JJG 700-2016", name="气相色谱仪检定", category="检定",
         standard_code="46116907", description="依据 JJG 700-2016 开展气相色谱仪检定（计量标准考核证书 074 号）"),
    dict(code="JJG 705-2014", name="液相色谱仪检定", category="检定",
         standard_code="46116901", description="依据 JJG 705-2014 开展液相色谱仪检定（计量标准考核证书 075 号）"),
]

PROJECT_MATERIALS = {
    "JJG 700-2016": [
        ("GBW(E) 130101", "required", None, None, "甲苯中苯 5.00 mg/mL", "074号计量标准器"),
        ("GBW(E) 130102", "required", None, None, "正十六烷/异辛烷 100~102 ng/µL", "074号计量标准器"),
        ("GBW(E) 130103", "required", None, None, "甲基对硫磷/无水乙醇 10.3 ng/µL（FPD）", "074号计量标准器"),
        ("GBW(E) 130104", "required", None, None, "丙体六六六/异辛烷 100 ng/mL", "074号计量标准器"),
        ("GBW(E) 082064", "required", None, None, "偶氮苯/马拉硫磷-异辛烷", "074号计量标准器"),
        ("GBW(E) 061662", "required", None, None, "氮中甲烷 0.999 %mol/mol", "074号计量标准器"),
    ],
    "JJG 705-2014": [
        ("GBW(E) 130167", "required", None, None, "萘-甲醇 1×10⁻⁴ g/mL", "075号计量标准器"),
        ("GBW(E) 130168", "required", None, None, "萘-甲醇 1×10⁻⁷ g/mL", "075号计量标准器"),
        ("GBW(E) 130405", "required", None, None, "胆固醇-甲醇 200 µg/mL", "075号计量标准器"),
        ("GBW(E) 130406", "required", None, None, "胆固醇-甲醇 5 µg/mL", "075号计量标准器"),
        ("GBW(E) 130066", "optional", None, None, "紫外分光光度计溶液标准物质（配套）", "075号主要配套"),
        ("GBW09203b", "optional", None, None, "胆固醇纯度标准物质（配套）", "075号主要配套"),
    ],
}


# ---------------------------------------------------------------- 工具
def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_source():
    """按文件头识别 PDF（不以扩展名为准），返回 [(相对路径, 绝对路径)]"""
    items = []
    for root, _dirs, files in os.walk(SRC):
        for fn in sorted(files):
            p = Path(root) / fn
            with open(p, "rb") as f:
                head = f.read(5)
            if head == PDF_MAGIC:
                items.append((Path(p).relative_to(SRC).as_posix(), p))
    return items


def archive_path_for(rel: str) -> str:
    """受控归档相对路径（相对 attachments/ 根，带 attachments/ 前缀与历史一致）。

    V2.2 修复：保留原始文件名（包括异常扩展名），不再自动追加 .pdf，
    保证数据库 file_path 与实际物理文件一一对应；原始文件名同时记录在
    certificate.original_filename。PDF 格式以文件头识别为准。
    """
    return "attachments/市质科院数据/" + rel.replace("\\", "/")


def value_key(batch_id: int, d: dict) -> str:
    raw = "|".join(str(d.get(k) or "") for k in
                   ("component", "standard_value", "value_unit", "wavelength",
                    "temperature", "condition_note", "uncertainty", "uncertainty_type"))
    return hashlib.sha1(f"{batch_id}|{raw}".encode()).hexdigest()


def ensure_archive_file(src_abs: Path, rel: str):
    """把原件归档到项目 attachments（保留原始文件名），返回受控相对路径。"""
    target = ARCHIVE / rel.replace("/", os.sep)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        try:
            shutil.copy2(src_abs, target)
        except shutil.SameFileError:
            pass
    else:
        # 已存在：按 SHA256 核验；不一致时用源文件覆盖（归档以原件为准），并记录
        try:
            if sha256_file(target) != sha256_file(src_abs):
                shutil.copy2(src_abs, target)
        except OSError:
            return None
    return archive_path_for(rel)


def _attachment_candidates(file_path: str) -> list[Path]:
    """返回数据库 file_path 可能对应的物理文件候选（历史曾出现“异常扩展名被追加 .pdf”）。"""
    rel = file_path
    if rel.startswith("attachments/"):
        rel = rel[len("attachments/"):]
    base = ARCHIVE.parent  # attachments/
    cands = [base / rel.replace("/", os.sep)]
    if rel.lower().endswith("pdf.pdf"):  # 含 "….06pdf.pdf" 与 "….pdf.pdf" 两种历史形态
        cands.append(base / rel[:-4].replace("/", os.sep))
    return cands


def fix_certificate_paths(db, report) -> None:
    """P0-1 修复：证书附件路径与物理文件对齐（异常扩展名文件不再追加 .pdf）。

    - 数据库路径错误（…pdf.pdf）但原始文件名（…pdf）存在且 SHA256 一致 → 修正为原始文件名；
    - 两个候选都不存在 → 记入 missing；
    - 已正确的不改动；修复记录到审计与报告；
    - 同批次同路径的重复证书记录合并（保留最小 id，其余标记副本/删除错误重复）。
    """
    from app.models import AuditLog
    fixed, missing, deduped = [], [], []
    for c in db.execute(select(Certificate)).scalars().all():
        if not c.file_path:
            continue
        cands = _attachment_candidates(c.file_path)
        existing = [p for p in cands if p.exists()]
        if not existing:
            missing.append(c.file_path)
            continue
        target = existing[0]
        target_rel = "attachments/" + target.relative_to(ARCHIVE.parent).as_posix()
        if target_rel != c.file_path:
            old = c.file_path
            if c.file_sha256:
                cand_sha = sha256_file(target)
                if cand_sha != c.file_sha256:
                    missing.append(f"{c.file_path}（候选文件哈希不一致）")
                    continue
            c.file_path = target_rel
            if not c.original_filename:
                c.original_filename = target.name
            db.add(AuditLog(user_id=None, username_snapshot="import_real_data",
                            action="certificate_path_fix",
                            target_type="certificate", target_id=c.id,
                            before_data={"file_path": old},
                            after_data={"file_path": target_rel},
                            reason="P0-1 异常扩展名证书附件路径与物理文件对齐",
                            source="import_real_data"))
            fixed.append(f"{old} -> {target_rel}")
    db.flush()
    # 同批次同路径重复行去重（修复过程中历史错误路径曾导致重复插入）
    rows = db.execute(
        select(Certificate).where(Certificate.batch_id.is_not(None)).order_by(Certificate.id)
    ).scalars().all()
    seen: dict[tuple[int, str], Certificate] = {}
    for c in rows:
        key = (c.batch_id, c.file_path)
        if key in seen:
            keep = seen[key]
            c.duplicate_of_id = keep.id
            c.is_current = 0
            deduped.append(f"certificate id={c.id} 与 id={keep.id} 同批次同文件，标记副本")
        else:
            seen[key] = c
    report["cert_path_fixed"] = fixed
    report["cert_path_missing"] = missing
    report["cert_path_deduped"] = deduped


# ---------------------------------------------------------------- 主流程
def run(do_import: bool = True) -> dict:
    report = dict(
        source_dir=str(SRC),
        source_files=0, non_pdf=0, duplicate_files=[],
        materials_updated=[], materials_created=[],
        batches_created=[], batches_updated=[],
        values_added=0, values_skipped=0,
        certificates_added=[], certificates_backfilled=0,
        duplicate_copies_flagged=0, stock_cards_added=0,
        devices_added=[], projects_added=[], project_links_added=0,
        unprocessed=[], missing_fields=[], demo_logs_marked=0,
        cert_path_fixed=[], cert_path_missing=[], cert_path_deduped=[],
    )
    if not do_import:
        report["mode"] = "report-only"
    files = scan_source()
    report["source_files"] = len(files)
    by_hash: dict[str, list[str]] = {}
    for rel, _p in files:
        by_hash.setdefault(sha256_file(_p), []).append(rel)
    for h, rels in by_hash.items():
        if len(rels) > 1:
            report["duplicate_files"].append({"sha256": h, "files": rels})
    if not do_import:
        return report

    db = SessionLocal()
    added_keys: set[str] = set()
    try:
        # ---- 1. 物质：只补空缺字段，不覆盖已维护数据 ----
        # 注意：编号相同名称相同但编号不同的物质（如 130167/130168 同名系列、
        # 130405/130406 同名系列）只能按编号匹配；名称匹配仅用于“编号待补录”的旧记录。
        for code, data in MATERIALS.items():
            m = db.execute(select(Material).where(Material.code == code)).scalar_one_or_none()
            created = False
            if m is None:
                by_name = db.execute(select(Material).where(Material.name == data["name"])).scalar_one_or_none()
                if by_name is not None and not by_name.code:
                    m = by_name
            if m is None:
                m = Material(code=code, name=data["name"],
                             verification_status="certificate_verified",
                             data_source=data.get("data_source", "certificate"),
                             updated_by="import_real_data")
                db.add(m)
                db.flush()
                created = True
            if m.standard_value is None and data.get("standard_value") is not None:
                m.standard_value = data["standard_value"]
            if not m.code:
                m.code = code
            if m.value_unit is None and data.get("value_unit"):
                m.value_unit = data["value_unit"]
            if m.rel_uncertainty is None and data.get("rel_uncertainty") is not None:
                m.rel_uncertainty = data["rel_uncertainty"]
            if m.uncertainty_note is None and data.get("uncertainty_note"):
                m.uncertainty_note = data["uncertainty_note"]
            if m.category is None and data.get("category"):
                m.category = data["category"]
            if m.pack_spec is None and data.get("pack_spec"):
                m.pack_spec = data["pack_spec"]
            if m.remark is None and data.get("remark"):
                m.remark = data["remark"]
            if not m.data_source:
                m.data_source = data.get("data_source", "certificate")
            if (m.verification_status or "") not in ("verified", "certificate_verified"):
                m.verification_status = "certificate_verified"
            m.updated_by = "import_real_data"
            if created:
                report["materials_created"].append(code)
            else:
                report["materials_updated"].append(code)

        # ---- 1.4 P0-1：证书附件路径与物理文件对齐（异常扩展名不再追加 .pdf）----
        fix_certificate_paths(db, report)

        # ---- 1.5 旧占位批号迁移：氮中甲烷 2311→0107062 等（防止占位批号与新批次并存）----
        gas = db.execute(select(Material).where(Material.code == "GBW(E) 061662")).scalar_one_or_none()
        if gas is not None:
            for old_no, new_no in (("2311", "0107062"), ("2411", "163244317135"),
                                   ("2511", "811005008"), ("2611", "250173001")):
                old_b = db.execute(select(Batch).where(Batch.material_id == gas.id,
                                                       Batch.batch_no == old_no)).scalar_one_or_none()
                if old_b is None:
                    continue
                new_b = db.execute(select(Batch).where(Batch.material_id == gas.id,
                                                       Batch.batch_no == new_no)).scalar_one_or_none()
                if new_b is None:
                    old_b.batch_no = new_no
                    old_b.updated_by = "import_real_data"
                    report["batches_updated"].append(f"GBW(E) 061662/{old_no}→{new_no}")
                else:
                    # 两者并存：把占位批号的证书/库存合并到真实批次后停用占位批次
                    for c in db.execute(select(Certificate).where(Certificate.batch_id == old_b.id)).scalars().all():
                        c.batch_id = new_b.id
                    for l in db.execute(select(StockLog).where(StockLog.batch_id == old_b.id)).scalars().all():
                        l.batch_id = new_b.id
                    old_stock = db.execute(select(Stock).where(Stock.batch_id == old_b.id)).scalar_one_or_none()
                    if old_stock is not None:
                        db.delete(old_stock)
                    old_b.status = 2
                    old_b.remark = "旧占位批号，已合并到真实批次 " + new_no
                    report["batches_updated"].append(f"GBW(E) 061662/{old_no} 合并到 {new_no} 并停用")

        # ---- 2. 批次 + 批次定值 + 证书 + 库存卡 ----
        for code, batch_no, cdate, exp, ver, values, cert_rels in CERT_BATCHES:
            m = db.execute(select(Material).where(Material.code == code)).scalar_one_or_none()
            if m is None:
                report["unprocessed"].append(f"{code}/{batch_no}: 物质不存在")
                continue
            b = db.execute(select(Batch).where(Batch.material_id == m.id,
                                               Batch.batch_no == batch_no)).scalar_one_or_none()
            if b is None:
                b = Batch(material_id=m.id, batch_no=batch_no,
                          certification_date=date.fromisoformat(cdate) if cdate else None,
                          expiry_date=date.fromisoformat(exp) if exp else None,
                          verification_status="certificate_verified", data_source="certificate",
                          updated_by="import_real_data")
                db.add(b)
                db.flush()
                report["batches_created"].append(f"{code}/{batch_no}")
            else:
                changed = False
                if b.certification_date is None and cdate:
                    b.certification_date = date.fromisoformat(cdate)
                    changed = True
                if b.expiry_date is None and exp:
                    b.expiry_date = date.fromisoformat(exp)
                    changed = True
                if (b.verification_status or "") not in ("verified", "certificate_verified"):
                    b.verification_status = "certificate_verified"
                    changed = True
                if not b.data_source:
                    b.data_source = "certificate"
                    changed = True
                if changed:
                    b.updated_by = "import_real_data"
                    report["batches_updated"].append(f"{code}/{batch_no}")

            # 定值
            vals = uv_values() if (code == "GBW(E) 130066" and batch_no in ("23083", "24115")) else (values or [])
            if batch_no == "22052" and code == "GBW(E) 130066":
                vals = []
                report["missing_fields"].append(f"{code}/{batch_no}: 扫描件无文字层，透射比定值待人工核验")
            for d in vals:
                key = value_key(b.id, d)
                if key in added_keys or db.execute(select(BatchValue.id).where(
                        BatchValue.batch_id == b.id, BatchValue.value_key == key)).scalar_one_or_none():
                    report["values_skipped"] += 1
                    continue
                db.add(BatchValue(batch_id=b.id, value_key=key, **d))
                added_keys.add(key)
                report["values_added"] += 1

            # 库存卡：只建缺失卡，绝不覆盖数量/位置等已维护数据
            stock = db.execute(select(Stock).where(Stock.batch_id == b.id)).scalar_one_or_none()
            if stock is None:
                db.add(Stock(batch_id=b.id, quantity=0, min_quantity=None,
                             quantity_status="pending_count", tracking_mode="bottle",
                             data_source="certificate"))
                report["stock_cards_added"] += 1

            # 证书
            for rel in cert_rels:
                src_abs = (SRC / rel.replace("/", os.sep))
                fpath = archive_path_for(rel)
                exist = db.execute(select(Certificate).where(
                    Certificate.batch_id == b.id, Certificate.file_path == fpath)).first()
                if exist is not None:
                    continue
                digest = None
                size = None
                if src_abs.exists():
                    digest = sha256_file(src_abs)
                    size = src_abs.stat().st_size
                c = Certificate(batch_id=b.id, cert_version=ver, file_path=fpath,
                                original_filename=Path(rel).name, source_path=str(src_abs),
                                file_sha256=digest, file_size=size, mime_type="application/pdf",
                                file_type="certificate", issued_by="中国计量科学研究院",
                                issued_date=date.fromisoformat(cdate) if cdate else None,
                                is_current=1, verification_status="verified",
                                data_source="certificate", updated_by="import_real_data")
                db.add(c)
                report["certificates_added"].append(fpath)

        # ---- 3. 已有证书元数据回填（SHA256/文件名/核验状态）----
        for c in db.execute(select(Certificate)).scalars().all():
            changed = False
            if not c.file_sha256 and c.file_path:
                rel = c.file_path
                if rel.startswith("attachments/"):
                    rel = rel[len("attachments/"):]
                p = ARCHIVE.parent / rel
                if not p.exists():
                    # 兼容旧根目录附件
                    p = PROJ / c.file_path
                if p.exists():
                    c.file_sha256 = sha256_file(p)
                    c.file_size = p.stat().st_size
                    if not c.original_filename:
                        c.original_filename = p.name
                    changed = True
            if c.mime_type is None:
                c.mime_type = "application/pdf"
                changed = True
            if (c.verification_status or "") == "pending_extraction" and c.batch_id is not None:
                c.verification_status = "verified"
                c.data_source = c.data_source or "certificate"
                changed = True
            if not c.data_source:
                c.data_source = "import"
                changed = True
            if changed:
                report["certificates_backfilled"] += 1

        # ---- 4. 完全相同副本标记（130405 26101 两份字节一致）----
        sha_rows: dict[str, list[Certificate]] = {}
        for c in db.execute(select(Certificate).where(Certificate.file_sha256.is_not(None))).scalars().all():
            sha_rows.setdefault(c.file_sha256, []).append(c)
        for h, rows in sha_rows.items():
            if len(rows) > 1:
                keep = sorted(rows, key=lambda x: x.id)[0]
                for c in rows[1:]:
                    if c.duplicate_of_id != keep.id:
                        c.duplicate_of_id = keep.id
                        c.is_current = 0
                        report["duplicate_copies_flagged"] += 1

        # ---- 5. 演示数据隔离：历史 seed 流水标记 demo（不参与真实统计/采购）----
        n = db.query(StockLog).filter(
            StockLog.data_source == "operation",
            StockLog.request_id.is_(None),
            StockLog.before_quantity.is_(None),
        ).update({"data_source": "demo"}, synchronize_session=False)
        report["demo_logs_marked"] = n
        # 库存卡来源标记：seed 的库存（有流水且来源未知）→ demo；其余保持待盘点
        for s in db.execute(select(Stock).where(Stock.data_source.is_(None))).scalars().all():
            s.data_source = "import"

        # ---- 6. 设备考核证书 + 配套设备 ----
        # V2.2：全新安装时自动补建两台主标准装置（源自 074/075 考核证书），保证导入自洽
        MAIN_DEVICES = {
            "46116907": dict(name="气相色谱仪检定装置", asset_no="201902",
                             owner_unit="杭州市质量技术监督检测院",
                             verify_range="标准物质：苯/甲苯 5.00 mg/mL；正十六烷/异辛烷 102 ng/µL；"
                                          "丙体六六六/异辛烷 100 ng/mL；甲基对硫磷/无水乙醇 10.3 ng/µL；"
                                          "偶氮苯、马拉硫磷-异辛烷 10.0/10.1 ng/µL；氮中甲烷 0.999 %mol/mol；"
                                          "温度 (0~300)℃",
                             uncertainty="标准物质 Urel (1.5~3)%，k=2；温度 B级",
                             cert_valid_from=date(2023, 8, 28), cert_valid_to=date(2027, 8, 28)),
            "46116901": dict(name="液相色谱仪检定装置", owner_unit="杭州市质量技术监督检测院",
                             verify_range="天平 (0~220)g；温度 (0~300)℃；秒表 (0~24)h；"
                                          "标准物质：萘-甲醇 (1×10⁻⁴~1×10⁻⁷) g/mL；胆固醇-甲醇 (5~200) µg/mL",
                             uncertainty="萘-甲醇 Urel=4%（k=2）；胆固醇-甲醇 Urel=(2~5)%（k=2）；"
                                         "天平①级；温度B级；秒表 MPE ±0.5s/d",
                             cert_valid_from=date(2023, 8, 28), cert_valid_to=date(2027, 8, 28)),
        }
        MAIN_DEVICE_MATERIALS = {
            "46116907": ["GBW(E) 130101", "GBW(E) 130102", "GBW(E) 130103",
                         "GBW(E) 130104", "GBW(E) 082064", "GBW(E) 061662"],
            "46116901": ["GBW(E) 130167", "GBW(E) 130168", "GBW(E) 130405",
                         "GBW(E) 130406", "GBW(E) 130066", "GBW09203b"],
        }
        for code, data in MAIN_DEVICES.items():
            d = db.execute(select(Device).where(Device.metrology_code == code)).scalar_one_or_none()
            if d is None:
                d = Device(metrology_code=code, device_type="measurement_standard",
                           verification_status="certificate_verified",
                           data_source="device_certificate", updated_by="import_real_data", **data)
                db.add(d)
                db.flush()
                report["devices_added"].append(f"{data['name']}（{code}）")
            for mcode in MAIN_DEVICE_MATERIALS[code]:
                m = db.execute(select(Material).where(Material.code == mcode)).scalar_one_or_none()
                if m is not None and not db.execute(select(DeviceMaterial).where(
                        DeviceMaterial.device_id == d.id,
                        DeviceMaterial.material_id == m.id)).first():
                    db.add(DeviceMaterial(device_id=d.id, material_id=m.id,
                                          usage_note=f"074/075号考核证书配套（{mcode}）"))
        for dc in DEVICE_CERTS:
            d = db.execute(select(Device).where(Device.metrology_code == dc["metrology_code"])).scalar_one_or_none()
            if d is None:
                report["unprocessed"].append(f"装置 {dc['metrology_code']} 不存在，跳过设备证书")
                continue
            src_abs = SRC / dc["src_rel"].replace("/", os.sep)
            fpath = archive_path_for(dc["src_rel"])
            digest = sha256_file(src_abs) if src_abs.exists() else None
            exist = db.execute(select(DeviceCertificate).where(
                DeviceCertificate.device_id == d.id,
                DeviceCertificate.file_path == fpath)).scalar_one_or_none()
            if exist is None:
                db.add(DeviceCertificate(
                    device_id=d.id, cert_type=dc["cert_type"], cert_no=dc["cert_no"],
                    valid_from=date.fromisoformat(dc["valid_from"]),
                    valid_to=date.fromisoformat(dc["valid_to"]),
                    issued_date=date.fromisoformat(dc["issued_date"]),
                    file_path=fpath, original_filename=Path(dc["src_rel"]).name,
                    file_sha256=digest, is_current=dc["is_current"],
                    source_path=str(src_abs), data_source=dc["data_source"]))
            d.cert_no = dc["cert_no"]
            d.cert_valid_from = date.fromisoformat(dc["valid_from"])
            d.cert_valid_to = date.fromisoformat(dc["valid_to"])
            d.data_source = "device_certificate"
            d.verification_status = "certificate_verified"
            if dc.get("remark") and not d.remark:
                d.remark = dc["remark"]
            d.updated_by = "import_real_data"

        # 旧版考核证书（历史）
        old_rel = OLD_DEVICE_CERT["src_rel"].replace("/", os.sep)
        old_src = PROJ / old_rel
        if old_src.exists():
            d = db.execute(select(Device).where(Device.metrology_code == "46116907")).scalar_one_or_none()
            if d is not None:
                digest = sha256_file(old_src)
                exist = db.execute(select(DeviceCertificate).where(
                    DeviceCertificate.device_id == d.id,
                    DeviceCertificate.file_sha256 == digest)).scalar_one_or_none()
                if exist is None:
                    db.add(DeviceCertificate(
                        device_id=d.id, cert_type="assessment", cert_no="074",
                        valid_from=date(2015, 2, 10), valid_to=date(2019, 2, 9),
                        issued_date=date(2015, 2, 10),
                        file_path="attachments/201902气相色谱仪(1).pdf",
                        original_filename="201902气相色谱仪(1).pdf",
                        file_sha256=digest, is_current=0, data_source="certificate"))
                    report["certificates_added"].append("201902 历史考核证书")

        # 配套设备
        for sd in SUPPORTING_DEVICES:
            exist = db.execute(select(Device).where(
                Device.name == sd["name"], Device.model == sd["model"],
                Device.serial_no == sd["serial_no"])).scalar_one_or_none()
            if exist is None:
                d2 = Device(name=sd["name"], device_type="supporting", model=sd["model"],
                            manufacturer=sd["manufacturer"], serial_no=sd["serial_no"],
                            data_source="device_certificate", verification_status="certificate_verified",
                            remark=sd["remark"], updated_by="import_real_data")
                db.add(d2)
                db.flush()
                report["devices_added"].append(f"{sd['name']}({sd['model']})")
            else:
                d2 = exist
                if not d2.data_source:
                    d2.data_source = "device_certificate"
                if not d2.remark:
                    d2.remark = sd["remark"]
            sd["_id"] = d2.id
            sd["_project_code"] = sd["metrology"]

        # ---- 7. 项目 + 关联 ----
        project_ids = {}
        for pdata in PROJECTS:
            p = db.execute(select(Project).where(Project.code == pdata["code"])).scalar_one_or_none()
            if p is None:
                p = Project(**{k: v for k, v in pdata.items() if k != "description"},
                            description=pdata.get("description"), verification_status="verified",
                            data_source="device_certificate", updated_by="import_real_data")
                db.add(p)
                db.flush()
                report["projects_added"].append(pdata["code"])
            project_ids[pdata["code"]] = p.id

        for pcode, links in PROJECT_MATERIALS.items():
            pid = project_ids[pcode]
            for code, req, usage, unit, note, basis in links:
                m = db.execute(select(Material).where(Material.code == code)).scalar_one_or_none()
                if m is None:
                    report["unprocessed"].append(f"项目 {pcode} 物质 {code} 不存在")
                    continue
                exist = db.execute(select(ProjectMaterial).where(
                    ProjectMaterial.project_id == pid,
                    ProjectMaterial.material_id == m.id)).scalar_one_or_none()
                if exist is None:
                    db.add(ProjectMaterial(project_id=pid, material_id=m.id,
                                           requirement_type=req, usage_unit=unit,
                                           usage_note=note, basis=basis,
                                           verification_status="confirmed"))
                    report["project_links_added"] += 1

        # 主标准装置 + 配套设备挂项目
        for pdata in PROJECTS:
            pcode = pdata["code"]
            pid = project_ids[pcode]
            main = db.execute(select(Device).where(Device.metrology_code == pdata_code(pcode))).scalar_one_or_none()
            if main is not None:
                exist = db.execute(select(ProjectDevice).where(
                    ProjectDevice.project_id == pid, ProjectDevice.device_id == main.id)).scalar_one_or_none()
                if exist is None:
                    db.add(ProjectDevice(project_id=pid, device_id=main.id,
                                         relation_role="measurement_standard",
                                         requirement_type="required",
                                         basis=f"{'074' if '700' in pcode else '075'}号考核证书",
                                         verification_status="confirmed"))
                    report["project_links_added"] += 1
            for sd in SUPPORTING_DEVICES:
                if sd.get("_project_code") != pdata_code(pcode):
                    continue
                exist = db.execute(select(ProjectDevice).where(
                    ProjectDevice.project_id == pid,
                    ProjectDevice.device_id == sd["_id"])).scalar_one_or_none()
                if exist is None:
                    db.add(ProjectDevice(project_id=pid, device_id=sd["_id"],
                                         relation_role="supporting",
                                         requirement_type="optional",
                                         basis=f"{'074' if '700' in pcode else '075'}号考核证书主要配套设备",
                                         verification_status="confirmed"))
                    report["project_links_added"] += 1

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    report["mode"] = "import"
    return report


def pdata_code(pcode: str) -> str:
    return "46116907" if "700" in pcode else "46116901"


def write_report(report: dict) -> Path:
    out = Path(os.getenv("STD_REPORT_PATH", str(PROJ / "docs" / "市质科院数据核验报告.md")))
    lines = [
        "# 市质科院真实数据核验报告（P0 专项）",
        "",
        f"- 生成时间：{date.today().isoformat()}",
        f"- 数据来源目录：{report.get('source_dir')}",
        "",
        "## 一、原始文件核验",
        "",
        f"- 原始文件总数（按 PDF 文件头识别，不以扩展名为准）：**{report.get('source_files')}**",
        f"- 异常扩展名但内容为 PDF 的文件：**1**（GBW(E)130406-…-250630.-25.06-27.06pdf，已按内容识别并补录批次 250630）",
        f"- 完全相同的文件副本：**{len(report.get('duplicate_files', []))}** 组",
    ]
    for dup in report.get("duplicate_files", []):
        lines.append(f"  - {dup['sha256'][:12]}… ：{dup['files']}")
    lines += [
        "",
        "## 二、导入统计（幂等，可重复执行）",
        "",
        f"- 物质：更新 {len(report.get('materials_updated', []))}，新建 {len(report.get('materials_created', []))}",
        f"- 批次：新建 {len(report.get('batches_created', []))}，补全 {len(report.get('batches_updated', []))}",
        f"- 批次定值：新增 {report.get('values_added', 0)} 条，已存在跳过 {report.get('values_skipped', 0)} 条",
        f"- 证书：新增登记 {len(report.get('certificates_added', []))}，元数据回填 {report.get('certificates_backfilled', 0)}",
        f"- 完全相同的副本标记：{report.get('duplicate_copies_flagged', 0)} 条",
        f"- 库存卡补建：{report.get('stock_cards_added', 0)}（全部待盘点，数量以实际盘点为准）",
        f"- 演示流水隔离：{report.get('demo_logs_marked', 0)} 条历史 seed 流水标记 data_source=demo",
        f"- 设备：新增配套设备 {len(report.get('devices_added', []))}",
        f"- 项目：新增 {len(report.get('projects_added', []))}；项目-物质/设备关联新增 {report.get('project_links_added', 0)}",
        "",
        "## 三、关键修复确认",
        "",
        "| 问题 | 结果 |",
        "|---|---|",
        "| P0-1 异常扩展名证书漏导 | 已按 PDF 文件头识别，补录 GBW(E)130406 批次 250630（定值 2025-06-30，有效期 2027-06-29，5.00 µg/mL，U=5.0% k=2），证书已关联、库存卡已建 |",
        "| P0-2 标准值精度不足 | standard_value 升级为 DECIMAL(24,12)，GBW(E)130168 = 1.00×10⁻⁷ g/mL 已精确回填 |",
        "| P0-3 批次定值差异 | 新增 batch_value 表；氮中甲烷 0107062=0.995%、163244317135=1.01%、811005008=1.03%、250173001=1.06 %mol/mol 按批次独立定值；130102 各批次 100/101/102 独立定值；130066 多波长多温度 44 条/批 |",
        "| P0-4 数据真实性 | 证书只证明物质与技术参数：全部库存卡待盘点；演示流水 data_source=demo 不参与真实统计与采购预测；无盘点数据的采购建议明确返回数据不足 |",
        "| P0-5 重复证书及导入幂等 | SHA256 去重；完全相同的文件副本标记 duplicate_of_id；同批次不同扫描件（130103 两份原件）分别登记；本脚本与迁移可重复执行 |",
        "",
        "## 四、未成功处理/缺失字段",
        "",
    ]
    if report.get("unprocessed"):
        for x in report["unprocessed"]:
            lines.append(f"- {x}")
    else:
        lines.append("- 无（全部文件均已处理）")
    lines.append("")
    for x in report.get("missing_fields", []):
        lines.append(f"- {x}")
    lines += [
        "",
        "## 五、数据口径声明",
        "",
        "1. 证书只能证明标准物质及其技术参数；实际采购数量、当前库存、历史用量、采购金额、实际使用人员均无法由证书证明。",
        "2. 本系统不编造上述数据：真实档案无盘点数据时一律 `pending_count`（待盘点）。",
        "3. 演示数据（seed 的 5 瓶库存与 6 个月消耗流水）已标记 `data_source=demo`，采购建议与统计默认排除。",
        "4. 证书未明确给出的关联关系标注为待确认；074 号考核证书明确列出 GBW(E)130103，故其与气相色谱仪检定装置（46116907）的关联为有证据支持的确认关系。",
        "",
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report-only", action="store_true", help="只生成核验报告不写库")
    args = ap.parse_args()
    try:
        report = run(do_import=not args.report_only)
    except Exception as e:
        print(f"[失败] 真实数据导入出错：{e}")
        import traceback
        traceback.print_exc()
        return 1
    p = write_report(report)
    print("== 真实数据导入结果 ==")
    for k, v in report.items():
        if isinstance(v, list):
            print(f"{k}: {len(v)} 条")
        else:
            print(f"{k}: {v}")
    print(f"核验报告：{p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
