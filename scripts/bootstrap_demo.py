# -*- coding: utf-8 -*-
"""本机演示库 bootstrap（一次性）：无真实档案库时，按前端 mock 数据集
建出 stdmaterial_demo，让演示后端 + /api/agent/chat 能在本机跑通。
数据口径与 frontend/src/mock/data.js 一致，全部标记 data_source。
"""
import os
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

os.environ.update({
    "STD_DB_HOST": "127.0.0.1",
    "STD_DB_PORT": "33062",
    "STD_DB_USER": "root",
    "STD_DB_PASSWORD": "techysky123",
    "STD_DB_NAME": "stdmaterial_demo",
    "STD_ENV": "development",
    "STD_INCLUDE_DEMO_DATA": "1",
})

import pymysql  # noqa: E402

T = date.today()


def od(days: int) -> date:
    return T + timedelta(days=days)


def main():
    # ---- 1. 建库 + schema + migrations ----
    conn = pymysql.connect(host="127.0.0.1", port=33062, user="root",
                           password="techysky123", charset="utf8mb4", autocommit=True)
    with conn.cursor() as cur:
        cur.execute("CREATE DATABASE IF NOT EXISTS `stdmaterial_demo` "
                    "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn.close()

    conn = pymysql.connect(host="127.0.0.1", port=33062, user="root",
                           password="techysky123", database="stdmaterial_demo",
                           charset="utf8mb4", autocommit=True)
    sys.path.insert(0, str(PROJ / "migrations"))
    from migrate import split_statements  # noqa: E402
    sql = (PROJ / "schema.sql").read_text(encoding="utf-8")
    with conn.cursor() as cur:
        for stmt in split_statements(sql):
            s = stmt.strip()
            if not s or s.upper().startswith("USE "):
                continue
            cur.execute(stmt)
    conn.close()
    print("[1/3] schema applied")

    import subprocess
    env = dict(os.environ)
    r = subprocess.run([str(PROJ / ".venv/Scripts/python.exe"),
                        str(PROJ / "migrations/migrate.py")], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    def _safe(s):
        return s.encode("gbk", errors="replace").decode("gbk")
    print(_safe(r.stdout[-1500:] if len(r.stdout) > 1500 else r.stdout))
    if r.returncode != 0:
        print(_safe(r.stderr[-2000:]))
        sys.exit(1)
    print("[2/3] migrations applied")

    # ---- 2. 造数据（对齐 frontend/src/mock/data.js）----
    from app.auth import hash_password  # noqa: E402
    from app.database import SessionLocal  # noqa: E402
    from app.models import (Batch, BatchValue, Certificate, Container, Device,  # noqa: E402
                            Material, Project, ProjectDevice, ProjectMaterial,
                            Stock, StockLog, User)

    db = SessionLocal()

    def matspec(id, code, name, **kw):
        base = dict(category="国家二级", producer="中国计量科学研究院",
                    verification_status="verified", status=1, data_source="certificate")
        base.update(kw)
        return Material(id=id, code=code, name=name, **base)

    mats = [
        matspec(1, "GBW(E) 130103", "无水乙醇中甲基对硫磷",
                standard_value=Decimal("10.3"), value_unit="ng/µL", cas_no="298-00-0",
                rel_uncertainty=Decimal("2"), uncertainty_note="k=2",
                pack_spec="1mL/瓶", min_stock_quantity=Decimal("3"), min_stock_unit="瓶",
                usage_note="气相色谱仪检定用"),
        matspec(3, "GBW(E) 130102", "异辛烷中正十六烷",
                standard_value=Decimal("5.00"), value_unit="mg/L", cas_no="544-76-3",
                rel_uncertainty=Decimal("2"), uncertainty_note="k=2",
                pack_spec="1mL/瓶", min_stock_quantity=Decimal("2"), min_stock_unit="瓶",
                usage_note="气相色谱仪检定用（柱效与分离度）"),
        matspec(4, "GBW(E) 130104", "异辛烷中邻苯二甲酸二甲酯",
                standard_value=Decimal("5.00"), value_unit="mg/L", cas_no="131-11-3",
                rel_uncertainty=Decimal("2"), uncertainty_note="k=2",
                pack_spec="1mL/瓶", min_stock_quantity=Decimal("3"), min_stock_unit="瓶",
                usage_note="气相色谱仪检定用"),
        matspec(6, "GBW(E) 130245", "甲醇中苯系物混合溶液",
                standard_value=Decimal("5.00"), value_unit="mg/L",
                rel_uncertainty=Decimal("3"), uncertainty_note="k=2",
                pack_spec="1mL/瓶", min_stock_quantity=Decimal("2"), min_stock_unit="瓶",
                usage_note="液相色谱仪检定用"),
        matspec(7, "GBW(E) 130247", "乙腈中萘溶液",
                standard_value=Decimal("10.0"), value_unit="µg/mL", cas_no="91-20-3",
                rel_uncertainty=Decimal("2"), uncertainty_note="k=2",
                pack_spec="1mL/瓶", min_stock_quantity=Decimal("5"), min_stock_unit="瓶",
                usage_note="液相色谱仪检定用（泵流量与检测器）"),
        matspec(12, "GBW(E) 130406", "甲醇中胆固醇溶液标准物质",
                standard_value=Decimal("5.00"), value_unit="µg/mL", cas_no="57-88-5",
                rel_uncertainty=Decimal("5"), uncertainty_note="k=2",
                pack_spec="2mL/瓶", min_stock_quantity=Decimal("1"), min_stock_unit="瓶",
                usage_note="液相色谱仪检定用（容器余量管理）", remark="容器明细管理示例"),
        matspec(5, "GBW(E) 082064", "偶氮苯/马拉硫磷双组分溶液",
                value_unit="ng/µL", uncertainty_note="双组分，见组分页",
                pack_spec="1mL/瓶", min_stock_quantity=Decimal("1"), min_stock_unit="瓶",
                usage_note="液相色谱仪检定用（多组分示例）",
                remark="多组分物质，standard_value 为空，需看组分页"),
        matspec(8, "GBW(E) 130199", "异辛烷中硬脂酸甲酯",
                standard_value=Decimal("5.00"), value_unit="mg/L", cas_no="112-61-8",
                rel_uncertainty=Decimal("2"), uncertainty_note="k=2",
                pack_spec="1mL/瓶", usage_note="气相色谱仪检定用",
                remark="档案待核验示例", verification_status="pending",
                data_source="import"),
    ]
    db.add_all(mats)

    def b(id, mid, no, cert, exp, vs="verified", ds="certificate", remark=None):
        return Batch(id=id, material_id=mid, batch_no=no, certification_date=cert,
                     expiry_date=exp, status=1, verification_status=vs,
                     data_source=ds, remark=remark)

    db.add_all([
        b(1, 1, "2506", date(2025, 6, 3), date(2027, 4, 3)),
        b(2, 3, "2208", date(2022, 8, 1), date(2025, 1, 4),
          remark="真实证书有效期，未篡改（过期拦截场景）"),
        b(4, 3, "2502", date(2025, 2, 10), date(2027, 3, 10), remark="FEFO 首选"),
        b(5, 3, "2507", date(2025, 7, 28), date(2027, 10, 28)),
        b(6, 3, "2602", date(2026, 2, 1), date(2028, 3, 1)),
        b(7, 4, "2504", date(2025, 4, 15), od(200)),
        b(9, 7, "25001", date(2025, 1, 20), od(300), remark="库存 1 瓶（库存不足场景）"),
        b(11, 6, "2509", date(2025, 9, 1), od(400)),
        b(20, 12, "26041", date(2026, 4, 1), od(500), remark="容器挂载批次"),
        b(30, 5, "2505", date(2025, 5, 1), od(20), remark="临期示例"),
        b(31, 8, "2512", None, None, vs="pending", ds="import", remark="待核验批次"),
        b(36, 1, "DEMO-101-001", od(-30), od(25), ds="demo",
          remark="演示批次（动态有效期，非真实证书）"),
        b(37, 5, "DEMO-064-001", od(-30), od(25), ds="demo",
          remark="演示批次（动态有效期，非真实证书）"),
    ])
    db.flush()

    def s(id, bid, qty, minq, loc, tm="bottle", qs="confirmed"):
        return Stock(id=id, batch_id=bid, quantity=qty, min_quantity=minq,
                     location=loc, quantity_status=qs, tracking_mode=tm,
                     data_source="demo")

    db.add_all([
        s(1, 1, 10, 3, "试剂柜A-01"),
        s(2, 2, 3, None, "试剂柜A-02"),
        s(3, 4, 5, 2, "试剂柜A-03"),
        s(4, 5, 4, None, "试剂柜A-04"),
        s(5, 6, 6, None, "试剂柜A-05"),
        s(6, 7, 2, 3, "试剂柜B-01"),
        s(7, 9, 1, 5, "试剂柜B-02"),
        s(8, 11, 5, 2, "试剂柜B-03"),
        s(9, 20, 1, 1, "试剂柜C-01", tm="container"),
        s(10, 30, 4, 1, "试剂柜C-02"),
        s(11, 31, 0, None, "试剂柜C-03", qs="pending_count"),
        s(12, 36, 2, None, "试剂柜A-06"),
        s(13, 37, 2, None, "试剂柜C-04"),
    ])

    db.add(Container(id=1, batch_id=20, container_code="DEMO-C-001",
                     initial_quantity=Decimal("100"), remaining_quantity=Decimal("100"),
                     quantity_unit="mL",
                     location="试剂柜C-01", status=1, quantity_status="confirmed",
                     low_quantity=Decimal("10"), data_source="demo",
                     remark="演示容器（场景5：使用 5mL → 剩 95mL）"))

    def dev(id, name, asset, mc, cert_from, cert_to, last_v, next_v,
            vs="verified", ds="device_certificate", remark=None, model=None):
        return Device(id=id, name=name, device_type="measurement_standard",
                      asset_no=asset, metrology_code=mc, model=model,
                      manufacturer="岛津", owner_unit="杭州市质量计量科学研究院",
                      manager="张工", cert_no="浙计考字(2025)第0118号",
                      cert_valid_from=cert_from, cert_valid_to=cert_to,
                      last_verification_date=last_v, next_verification_date=next_v,
                      verification_cycle_months=12, status=1,
                      verification_status=vs, data_source=ds, remark=remark)

    db.add_all([
        dev(1, "气相色谱仪检定装置", "ZC-2019-001", "JJG 700-2016",
            od(-275), od(90), od(-275), od(90), model="GC-2010Plus"),
        dev(2, "液相色谱仪检定装置", "ZC-2020-002", "JJG 705-2014",
            od(-275), od(90), od(-275), od(90), model="LC-20A"),
        dev(15, "演示装置-校准已过期", "ZC-2021-015", "JJG 705-2014",
            od(-395), od(60), od(-395), od(-30), ds="demo", model="DEMO-DEV",
            remark="【演示】校准日期为演示模拟(demo)，非真实档案"),
        dev(16, "紫外可见分光光度计检定装置", "ZC-2022-016", "JJG 178-2007",
            None, None, None, None, vs="pending", ds="manual", model="UV-2600",
            remark="校准日期待补录示例"),
    ])

    def pj(id, code, name, desc=None, ds="manual", remark=None):
        return Project(id=id, code=code, name=name, category="色谱",
                       description=desc, standard_code=code if code.startswith("JJG") else None,
                       status=1, verification_status="verified", data_source=ds, remark=remark)

    db.add_all([
        pj(1, "JJG 700-2016", "气相色谱仪检定", "柱效、分离度、检测器灵敏度"),
        pj(2, "JJG 705-2014", "液相色谱仪检定", "泵流量、检测器"),
        pj(3, "DEMO-SHORT", "演示任务-库存不足", "需要 10 瓶但库存只有 1 瓶",
           ds="demo", remark="场景4"),
        pj(4, "DEMO-DEVCAL", "演示任务-设备校准过期", "配套设备校准已过期，任务阻断",
           ds="demo", remark="场景9"),
    ])
    db.flush()

    def pm(pid, mid, usage, unit="瓶", conc=None, basis=None):
        return ProjectMaterial(project_id=pid, material_id=mid,
                               requirement_type="required",
                               expected_usage=Decimal(usage), usage_unit=unit,
                               concentration_requirement=conc, basis=basis,
                               verification_status="confirmed")

    db.add_all([
        pm(1, 1, "1", conc="10.3 ng/µL", basis="JJG 700-2016 柱效与分离度"),
        pm(1, 3, "1", conc="5.00 mg/L", basis="JJG 700-2016 柱效与分离度"),
        pm(2, 6, "1", conc="5.00 mg/L", basis="JJG 705-2014 泵流量"),
        pm(2, 7, "1", conc="10.0 µg/mL", basis="JJG 705-2014 检测器"),
        pm(3, 7, "10", basis="演示：需 10 瓶"),
        pm(4, 6, "1", basis="演示：物质充足但设备过期"),
    ])

    def pd(pid, did, role="measurement_standard"):
        return ProjectDevice(project_id=pid, device_id=did, relation_role=role,
                             requirement_type="required", basis="演示配置",
                             verification_status="confirmed")

    db.add_all([pd(1, 1), pd(2, 2), pd(3, 2), pd(4, 15)])

    # 证书元数据（无实体文件，仅供页面/追溯展示）
    def cert(id, bid, ver, no, iss, vs, ds="certificate"):
        return Certificate(id=id, batch_id=bid, cert_version=ver, cert_no=no,
                           file_path="attachments/demo.pdf", original_filename="demo.pdf",
                           file_sha256=f"{id:064x}", file_size=286400,
                           issued_by="中国计量科学研究院", issued_date=iss,
                           is_current=1, verification_status=vs, data_source=ds)

    db.add_all([
        cert(1, 1, "2.0", "国制标计字(2025)第0312号", date(2025, 6, 3), "verified"),
        cert(2, 4, "2.0", "国制标计字(2025)第0188号", date(2025, 2, 10), "verified"),
        cert(3, 2, "1.0", "国制标计字(2022)第0905号", date(2022, 8, 1), "verified"),
        cert(4, 31, "2.0", "国制标计字(2025)第1201号", date(2025, 12, 1), "pending_extraction"),
        cert(5, 20, "2.0", "国制标计字(2026)第0066号", date(2026, 4, 1), "pending"),
    ])

    db.add_all([
        BatchValue(batch_id=1, standard_value=Decimal("10.3"), value_unit="ng/µL",
                   uncertainty=Decimal("2"), uncertainty_type="relative",
                   uncertainty_unit="%", coverage_factor="k=2",
                   value_key="demo-bv-1", verification_status="certificate_verified",
                   source="certificate"),
        BatchValue(batch_id=4, standard_value=Decimal("5.00"), value_unit="mg/L",
                   uncertainty=Decimal("2"), uncertainty_type="relative",
                   uncertainty_unit="%", coverage_factor="k=2",
                   value_key="demo-bv-2", verification_status="certificate_verified",
                   source="certificate"),
        BatchValue(batch_id=30, component="偶氮苯", standard_value=Decimal("10.0"),
                   value_unit="ng/µL", uncertainty=Decimal("3"),
                   uncertainty_type="relative", uncertainty_unit="%",
                   coverage_factor="k=2", wavelength="254 nm", temperature="20℃",
                   value_key="demo-bv-3", verification_status="certificate_verified",
                   source="certificate"),
        BatchValue(batch_id=30, component="马拉硫磷", standard_value=Decimal("10.1"),
                   value_unit="ng/µL", uncertainty=Decimal("3"),
                   uncertainty_type="relative", uncertainty_unit="%",
                   coverage_factor="k=2", wavelength="254 nm", temperature="20℃",
                   value_key="demo-bv-4", verification_status="certificate_verified",
                   source="certificate"),
    ])

    for username, pwd, real, role in (("admin", "admin123", "演示管理员", 1),
                                      ("xiaowang", "op123", "演示操作员", 2),
                                      ("guest", "view123", "演示查询员", 3)):
        db.add(User(username=username, password_hash=hash_password(pwd), salt=None,
                    real_name=real, role=role, status=1, remark="演示账号（仅演示库）"))

    # 场景7：130103 批次2506 近 60 天每天领用 1 瓶 + 期初入库
    for i in range(60):
        db.add(StockLog(batch_id=1, change_type=2, quantity=Decimal("1"),
                        quantity_unit="瓶", handled_by="演示操作员",
                        purpose="演示消耗记录", data_source="demo",
                        created_at=datetime.combine(T, datetime.min.time()) - timedelta(days=i)))
    db.add(StockLog(batch_id=1, change_type=1, quantity=Decimal("100"),
                    quantity_unit="瓶", handled_by="演示操作员",
                    purpose="演示期初入库", data_source="demo",
                    created_at=datetime.combine(T, datetime.min.time()) - timedelta(days=90)))

    db.commit()
    print("[3/3] fixtures inserted")

    from app.services.alerts import run_alert_check  # noqa: E402
    print("alerts:", run_alert_check(db, on_date=T))
    db.close()


if __name__ == "__main__":
    main()
