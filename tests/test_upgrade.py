# -*- coding: utf-8 -*-
"""数据库升级 + 真实数据导入测试（独立库 stdmaterial_test_legacy）

覆盖：全新安装 / 旧库增量升级 / 重复迁移不损坏数据 / 真实证书重复导入幂等 /
250630 补录 / 1e-7 精度 / 氮中甲烷批次独立定值 / 旧占位批号不重现。
"""
import os
import subprocess
import sys
from pathlib import Path

import pymysql
import pytest

from conftest import LEGACY_DB, PROJ, _admin_conn, reset_db, run_sql_file

ENV = dict(os.environ)
ENV["STD_DB_NAME"] = LEGACY_DB
ENV.setdefault("STD_DB_PASSWORD", os.environ.get("STD_DB_PASSWORD", ""))
ENV["PYTHONIOENCODING"] = "utf-8"
ENV["STD_REAL_DATA_DIR"] = str(PROJ / "attachments" / "市质科院数据")
ENV["STD_REPORT_PATH"] = str(PROJ / "backups" / "test_report_legacy.md")
ENV["STD_ENV"] = "test"


def query(sql: str):
    conn = _admin_conn()
    try:
        conn.select_db(LEGACY_DB)
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()
    finally:
        conn.close()


@pytest.fixture(scope="module", autouse=True)
def legacy_db():
    reset_db(LEGACY_DB, with_schema=False)
    run_sql_file(LEGACY_DB, (PROJ / "tests" / "fixtures" / "legacy_schema.sql").read_text(encoding="utf-8"))
    yield


def test_fresh_install_schema(clean_db):
    """测试1（补充）：全新 schema.sql 可直接安装（test 库）"""
    from conftest import TEST_DB
    conn = _admin_conn()
    try:
        conn.select_db(TEST_DB)
        with conn.cursor() as cur:
            cur.execute("SHOW TABLES")
            names = {r[0] for r in cur.fetchall()}
    finally:
        conn.close()
    assert {"material", "batch", "batch_value", "container", "project",
            "audit_log", "alert_event", "schema_migrations"} <= names


def test_upgrade_from_legacy_and_repeat(legacy_db):
    """测试2/3：旧数据库升级成功；重复迁移不损坏数据"""
    r = subprocess.run([sys.executable, "migrations/migrate.py"], cwd=str(PROJ),
                       env=ENV, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    assert r.returncode == 0, (r.stdout or "") + (r.stderr or "")
    tables = {x[0] for x in query("SHOW TABLES")}
    assert {"batch_value", "container", "project", "alert_event", "audit_log",
            "device_certificate", "schema_migrations"} <= tables
    # 旧数据保留
    assert query("SELECT COUNT(*) FROM material")[0][0] == 5
    assert query("SELECT COUNT(*) FROM stock_log")[0][0] == 2
    # 重复迁移：跳过，不损坏数据
    r2 = subprocess.run([sys.executable, "migrations/migrate.py"], cwd=str(PROJ),
                        env=ENV, capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
    assert r2.returncode == 0
    assert query("SELECT COUNT(*) FROM material")[0][0] == 5


def _snapshot() -> tuple:
    return (
        query("SELECT COUNT(*) FROM material")[0][0],
        query("SELECT COUNT(*) FROM batch")[0][0],
        query("SELECT COUNT(*) FROM certificate")[0][0],
        query("SELECT COUNT(*) FROM batch_value")[0][0],
        query("SELECT COUNT(*) FROM project")[0][0],
        query("SELECT COUNT(*) FROM device")[0][0],
    )


def test_real_data_import_idempotent(legacy_db):
    """测试4：真实证书重复导入不产生重复记录"""
    subprocess.run([sys.executable, "migrations/migrate.py"], cwd=str(PROJ), env=ENV, check=True)
    def run_import():
        r = subprocess.run([sys.executable, "scripts/import_real_data.py"],
                           cwd=str(PROJ), env=ENV, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        assert r.returncode == 0, (r.stdout or "")[-2000:] + (r.stderr or "")
        return r.stdout or ""

    out1 = run_import()
    snap1 = _snapshot()
    out2 = run_import()  # 第二次执行
    snap2 = _snapshot()
    assert snap1 == snap2, (snap1, snap2)
    # 第二次执行不新增任何批次/证书/定值
    assert "batches_created: 0" in out2
    assert "certificates_added: 0" in out2


def test_p0_data_fixes(legacy_db):
    """测试5/6/7/旧占位批号：250630 补录、1e-7 精度、氮中甲烷独立定值、占位批号不重现"""
    # 250630 批次
    rows = query("SELECT batch_no, expiry_date FROM batch WHERE batch_no='250630'")
    assert rows and str(rows[0][1]) == "2027-06-29"
    # 1.00×10^-7 精确保存
    val = query("SELECT standard_value FROM material WHERE code='GBW(E) 130168'")[0][0]
    assert float(val) == pytest.approx(0.0000001)
    # 氮中甲烷 4 个真实批次独立定值
    rows = query(
        "SELECT b.batch_no, bv.standard_value FROM batch b "
        "JOIN batch_value bv ON bv.batch_id=b.id "
        "JOIN material m ON b.material_id=m.id WHERE m.code='GBW(E) 061662' ORDER BY b.batch_no")
    assert [(r[0], float(r[1])) for r in rows] == [
        ("0107062", 0.995), ("163244317135", 1.01),
        ("250173001", 1.06), ("811005008", 1.03)]
    # 旧占位批号不再出现
    old = query("SELECT COUNT(*) FROM batch WHERE batch_no IN ('2311','2411','2511','2611')")[0][0]
    assert old == 0
    # 130102 不同批次独立定值（2507=101、2602=101、2208=100）
    rows = query(
        "SELECT b.batch_no, bv.standard_value FROM batch b JOIN batch_value bv ON bv.batch_id=b.id "
        "JOIN material m ON b.material_id=m.id WHERE m.code='GBW(E) 130102' ORDER BY b.batch_no")
    assert ("2507", 101.0) in [(r[0], float(r[1])) for r in rows]
    assert ("2208", 100.0) in [(r[0], float(r[1])) for r in rows]
    # 库存卡一律待盘点
    assert query("SELECT COUNT(*) FROM stock WHERE quantity_status='pending_count'")[0][0] > 0
    # 演示流水隔离
    assert query("SELECT COUNT(*) FROM stock_log WHERE data_source='demo'")[0][0] == 2


def test_project_relations_from_certificates(legacy_db):
    """测试20：依据考核证书建立项目/设备/物质关联（GBW(E)130103 ↔ 气相色谱仪检定装置）"""
    rows = query(
        "SELECT p.code, m.code, pm.requirement_type, pm.verification_status "
        "FROM project_material pm JOIN project p ON pm.project_id=p.id "
        "JOIN material m ON pm.material_id=m.id WHERE m.code='GBW(E) 130103'")
    assert rows and rows[0][0] == "JJG 700-2016"
    assert rows[0][1] == "GBW(E) 130103" and rows[0][2] == "required"
    assert rows[0][3] == "confirmed"
