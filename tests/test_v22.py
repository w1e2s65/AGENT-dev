# -*- coding: utf-8 -*-
"""V2.2 专项回归测试（数据修复/溯源/质量检查/兼容性）

- 独立测试数据库：stdmaterial_test（进程内 API 测试）、stdmaterial_test_v22（子进程全链路）
- 绝不触碰真实业务库 stdmaterial；演示数据与真实库隔离验证复用 V2.1 用例。
"""
import os
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from conftest import (PROJ, TEST_DB, auth_headers, make_batch, make_material,
                      make_usable_batch)

V22_DB = "stdmaterial_test_v22"


def _env(db: str = V22_DB) -> dict:
    env = dict(os.environ)
    env["STD_DB_NAME"] = db
    env.setdefault("STD_DB_PASSWORD", os.environ.get("STD_DB_PASSWORD", ""))
    env["PYTHONIOENCODING"] = "utf-8"
    env["STD_REAL_DATA_DIR"] = str(PROJ / "attachments" / "市质科院数据")
    env["STD_REPORT_PATH"] = str(PROJ / "backups" / f"report_{db}.md")
    return env


def _run(cmd: list, env: dict):
    r = subprocess.run(cmd, cwd=str(PROJ), env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, (r.stdout or "")[-3000:] + (r.stderr or "")
    return r.stdout


def _v22_session():
    pwd = os.environ.get("STD_DB_PASSWORD", "")
    engine = create_engine(
        f"mysql+pymysql://{os.environ.get('STD_DB_USER', 'root')}:{pwd}@127.0.0.1:3306/{V22_DB}?charset=utf8mb4",
        pool_pre_ping=True)
    return sessionmaker(bind=engine, expire_on_commit=False)()


@pytest.fixture(scope="module")
def v22_db():
    from conftest import _admin_conn, run_sql_file
    import pymysql
    conn = _admin_conn()
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{V22_DB}`")
        cur.execute(f"CREATE DATABASE `{V22_DB}` DEFAULT CHARACTER SET utf8mb4 DEFAULT COLLATE utf8mb4_unicode_ci")
    conn.close()
    run_sql_file(V22_DB, (PROJ / "tests" / "fixtures" / "legacy_schema.sql").read_text(encoding="utf-8"))
    _run([sys.executable, "migrations/migrate.py"], _env())
    _run([sys.executable, "scripts/import_real_data.py"], _env())
    _run([sys.executable, "scripts/fix_v22_data.py"], _env())
    yield
    conn = _admin_conn()
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{V22_DB}`")
    conn.close()


def test_v22_pipeline_results(v22_db):
    """1/4/5/6/7/12：异常扩展名PDF导入、22052定值完整、三批次独立、重复定值不重复插入、
    1e-7精度不丢失、重复执行导入/修复幂等"""
    db = _v22_session()
    try:
        from app.models import Batch, BatchValue, DeviceCertificateValue, Material
        # 异常扩展名证书路径已对齐（不再追加 .pdf）
        certs = db.execute(select(BatchValue).join(Batch, BatchValue.batch_id == Batch.id)
                           .where(Batch.batch_no == "22052")).scalars().all()
        assert len(certs) == 40
        assert all(v.value_unit == "%τ" for v in certs)
        assert all(v.source_certificate_id is not None for v in certs)
        assert all(v.extraction_method == "ocr(rapidocr)" for v in certs)
        # 三批次独立
        for bno in ("23083", "24115", "22052"):
            n = db.execute(select(BatchValue.id).join(Batch, BatchValue.batch_id == Batch.id)
                           .where(Batch.batch_no == bno)).all()
            assert len(n) == 40, bno
        # 总数 148
        assert db.query(BatchValue).count() == 148
        # 1e-7 精度
        m = db.query(Material).filter(Material.code == "GBW(E) 130168").one()
        assert Decimal(m.standard_value) == Decimal("0.0000001")
        # 082064 双组分 + 历史隔离
        m5 = db.query(Material).filter(Material.code == "GBW(E) 082064").one()
        assert m5.standard_value is None
        assert "双组分" in (m5.remark or "")
        vals = db.query(DeviceCertificateValue).all()
        assert len(vals) == 5
        cur_units = {v.value_unit for v in vals}
        assert cur_units == {"ng/µL", "mg/mL"}
    finally:
        db.close()
    # 幂等：重复执行导入与修复不新增
    out = _run([sys.executable, "scripts/import_real_data.py"], _env())
    assert "certificates_added: 0" in out
    out2 = _run([sys.executable, "scripts/fix_v22_data.py"], _env())
    assert '"uv22052_added": 0' in out2 and '"devcert_values_added": 0' in out2


def test_v22_migrations_repeat(v22_db):
    """19：重复执行迁移"""
    out = _run([sys.executable, "migrations/migrate.py"], _env())
    assert "跳过" in out and out.count("跳过") >= 4


def test_v22_quality_json(v22_db):
    """14/15/16：缺失附件/缺定值/核验状态等检查项输出 JSON 且 P0=0"""
    env = _env()
    env["STD_QUALITY_OUT"] = str(PROJ / "backups" / f"quality_{V22_DB}.html")
    out = _run([sys.executable, "scripts/check_data_quality.py", "--format", "json"], env)
    import json
    data = json.loads(out.strip())
    assert data["summary"]["by_level"]["P0"] == 0
    checks = {x["check"] for x in data["issues"]}
    assert "batch_missing_values" not in {x["check"] for x in data["issues"] if x["level"] == "P1"}
    print("quality issues:", data["summary"])


# ---------------------------------------------------------------- 进程内 API 测试（stdmaterial_test）
def test_v22_upload_ext_and_integrity(client, operator, admin):
    """2/3/14：异常扩展名PDF上传、下载200、SHA一致、integrity 接口"""
    import hashlib
    oh = auth_headers(operator["token"])
    ah = auth_headers(admin["token"])
    pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"
    r = client.post("/api/certificates/upload",
                    files={"file": ("异常证书.ext", pdf, "application/octet-stream")}, headers=oh)
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    dl = client.get(f"/api/certificates/{cid}/file", headers=oh)
    assert dl.status_code == 200 and dl.content == pdf
    integ = client.get(f"/api/certificates/{cid}/integrity", headers=oh).json()
    assert integ["exists"] and integ["pdf_magic_ok"] and integ["sha_match"]
    assert integ["actual_sha256"] == hashlib.sha256(pdf).hexdigest()
    # 缺失附件场景
    from app.database import SessionLocal
    from app.models import Certificate
    db = SessionLocal()
    try:
        c = Certificate(batch_id=None, file_path="uploads/missing/not-exist.pdf",
                        verification_status="pending_extraction", data_source="test")
        db.add(c)
        db.commit()
        cid2 = c.id
    finally:
        db.close()
    r = client.get(f"/api/certificates/{cid2}/integrity", headers=oh)
    assert r.status_code == 200 and r.json()["exists"] is False


def test_v22_components_and_traceability(client, admin, operator):
    """8/9/10/11/13：082064双组分查询、新旧证书隔离、历史值不覆盖现行、ng/µL 单位、溯源接口"""
    from app.database import SessionLocal
    from app.models import Device, DeviceCertificate, DeviceCertificateValue, Material
    ah = auth_headers(admin["token"])
    oh = auth_headers(operator["token"])
    db = SessionLocal()
    try:
        m = db.query(Material).filter(Material.code == "GBW(E) 082064").first()
        if m is None:
            m = Material(code="GBW(E) 082064", name="异辛烷中偶氮苯-马拉硫磷",
                         verification_status="certificate_verified", data_source="test")
            db.add(m)
            db.flush()
        d = db.query(Device).filter(Device.metrology_code == "46116907").first()
        if d is None:
            d = Device(name="气相色谱仪检定装置", metrology_code="46116907", status=1,
                       verification_status="certificate_verified", data_source="test")
            db.add(d)
            db.flush()
        cur = DeviceCertificate(device_id=d.id, cert_type="assessment", cert_no="074",
                                valid_from=date(2023, 8, 28), valid_to=date(2027, 8, 28),
                                is_current=1, data_source="test")
        hist = DeviceCertificate(device_id=d.id, cert_type="assessment", cert_no="074",
                                 valid_from=date(2015, 2, 10), valid_to=date(2019, 2, 9),
                                 is_current=0, data_source="test")
        db.add_all([cur, hist])
        db.flush()
        for dc, vals in ((cur, [("偶氮苯", "10.0"), ("马拉硫磷", "10.1")]),
                         (hist, [("偶氮苯", "10.1"), ("马拉硫磷", "8.68")])):
            for comp, val in vals:
                if not db.query(DeviceCertificateValue).filter(
                        DeviceCertificateValue.device_certificate_id == dc.id,
                        DeviceCertificateValue.component == comp).first():
                    db.add(DeviceCertificateValue(
                        device_certificate_id=dc.id, component=comp,
                        standard_value=Decimal(val), value_unit="ng/µL",
                        source_field=f"GBW(E) 082064/{comp}",
                        verification_status="machine_extracted",
                        extraction_method="ocr(rapidocr)",
                        value_key=f"t-{dc.id}-{comp}"))
        db.commit()
        mid = m.id
    finally:
        db.close()
    r = client.get(f"/api/materials/{mid}/components", headers=oh)
    assert r.status_code == 200, r.text
    data = r.json()
    assert {x["component"] for x in data["current_certificate_components"]} == {"偶氮苯", "马拉硫磷"}
    assert {x["component"] for x in data["historical_certificate_components"]} == {"偶氮苯", "马拉硫磷"}
    cur_map = {x["component"]: Decimal(x["standard_value"]) for x in data["current_certificate_components"]}
    hist_map = {x["component"]: Decimal(x["standard_value"]) for x in data["historical_certificate_components"]}
    assert cur_map["偶氮苯"] == Decimal("10.0") and cur_map["马拉硫磷"] == Decimal("10.1")
    assert hist_map["偶氮苯"] == Decimal("10.1") and hist_map["马拉硫磷"] == Decimal("8.68")
    assert all(x["value_unit"] == "ng/µL" for x in data["current_certificate_components"] + data["historical_certificate_components"])
    # 溯源接口
    r = client.get(f"/api/materials/{mid}/traceability", headers=oh)
    assert r.status_code == 200 and "material" in r.json()


def test_v22_quality_api_permission(client, admin, viewer):
    """18：数据质量接口权限（查询员403、管理员200）"""
    ah = auth_headers(admin["token"])
    vh = auth_headers(viewer["token"])
    assert client.get("/api/data-quality/summary", headers=vh).status_code == 403
    r = client.get("/api/data-quality/summary", headers=ah)
    assert r.status_code == 200 and "summary" in r.json()
    r2 = client.get("/api/data-quality/issues?level=P0&page=1&page_size=10", headers=ah)
    assert r2.status_code == 200 and "items" in r2.json()


def test_v22_machine_extracted_not_usable(client, admin):
    """16：机器提取状态不得直接用于正式领用判断"""
    h = auth_headers(admin["token"])
    mid = make_material(client, h, "V22-MACH-001", "机器提取物质", verification="machine_extracted")
    bid = make_batch(client, h, mid, "B001", verification="machine_extracted")
    from conftest import confirm_stock
    confirm_stock(client, h, bid, 5)
    r = client.post("/api/stock/out", json={"batch_id": bid, "quantity": 1}, headers=h)
    assert r.status_code == 400 and "核验" in r.json()["detail"]


def test_v22_device_calib_missing(client, admin):
    """17：设备校准日期缺失处理（unknown，不视为正常）"""
    h = auth_headers(admin["token"])
    r = client.post("/api/devices", json={"name": "无校准日期装置", "cert_valid_from": "2023-01-01",
                                          "cert_valid_to": "2030-01-01",
                                          "verification_status": "certificate_verified"}, headers=h)
    did = r.json()["id"]
    brief = client.get(f"/api/devices/{did}/task-brief", headers=h).json()
    assert brief["calibration_status"] == "unknown"
    assert brief["task_ready"] is False
    assert any("待补录" in b for b in brief["block_reasons"])


def test_v22_traceability_batch_endpoint(client, admin):
    """13：批次溯源接口"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V22-TRACE-001", "B001", qty=5)
    r = client.get(f"/api/batches/{bid}/traceability", headers=h)
    assert r.status_code == 200
    assert r.json()["batch"]["id"] == bid
