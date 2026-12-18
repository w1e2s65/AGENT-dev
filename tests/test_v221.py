# -*- coding: utf-8 -*-
"""V2.2.1 一键部署回归：ensure_v22 编排 / 全新环境初始化 / 重复启动跳过 / 演示库完整。"""
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pymysql
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from conftest import PROJ, _admin_conn, run_sql_file

V221_DB = "stdmaterial_test_v221"
DEMO_DB = "stdmaterial_demo_test_v221"


def _env(db: str) -> dict:
    env = dict(os.environ)
    env["STD_DB_NAME"] = db
    env.setdefault("STD_DB_PASSWORD", os.environ.get("STD_DB_PASSWORD", ""))
    env["PYTHONIOENCODING"] = "utf-8"
    env["STD_REAL_DATA_DIR"] = str(PROJ / "attachments" / "市质科院数据")
    env["STD_REPORT_PATH"] = str(PROJ / "backups" / f"report_{db}.md")
    return env


def _run(cmd, env):
    r = subprocess.run(cmd, cwd=str(PROJ), env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, (r.stdout or "")[-3000:] + (r.stderr or "")
    return r.stdout


def _engine(db: str):
    pwd = os.environ.get("STD_DB_PASSWORD", "")
    e = create_engine(f"mysql+pymysql://{os.environ.get('STD_DB_USER','root')}:{pwd}@127.0.0.1:3306/{db}?charset=utf8mb4",
                      pool_pre_ping=True)
    return sessionmaker(bind=e, expire_on_commit=False)()


def _mkdb(db: str, legacy: bool = False):
    conn = _admin_conn()
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{db}`")
        cur.execute(f"CREATE DATABASE `{db}` DEFAULT CHARACTER SET utf8mb4 DEFAULT COLLATE utf8mb4_unicode_ci")
    conn.close()
    if legacy:
        run_sql_file(db, (PROJ / "tests" / "fixtures" / "legacy_schema.sql").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def v221_db():
    _mkdb(V221_DB)
    _run([sys.executable, "scripts/apply_schema.py"], _env(V221_DB))
    _run([sys.executable, "migrations/migrate.py"], _env(V221_DB))
    _run([sys.executable, "scripts/ensure_v22.py"], _env(V221_DB))
    yield
    conn = _admin_conn()
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{V221_DB}`")
    conn.close()


def test_v221_fresh_full_data(v221_db):
    """全新环境一键流程：15物质/31批次/148定值/130066三批次各40/082064双组分/11设备/2项目"""
    db = _engine(V221_DB)
    try:
        from app.models import (Batch, BatchValue, Device, Material, Project,
                                DeviceCertificateValue)
        assert db.query(Material).count() == 15
        assert db.query(Batch).count() == 31
        assert db.query(BatchValue).count() == 148
        assert db.query(Device).count() == 11
        assert db.query(Project).count() == 2
        m066 = db.query(Material).filter(Material.code == "GBW(E) 130066").one()
        for bno in ("23083", "24115", "22052"):
            n = db.query(BatchValue).join(Batch, BatchValue.batch_id == Batch.id).filter(
                Batch.material_id == m066.id, Batch.batch_no == bno).count()
            assert n == 40, bno
        m5 = db.query(Material).filter(Material.code == "GBW(E) 082064").one()
        assert m5.standard_value is None and "双组分" in (m5.remark or "")
        assert db.query(DeviceCertificateValue).count() == 5
        # 250630 附件有效
        from app.models import Certificate
        c = db.query(Certificate).filter(Certificate.file_path.like("%250630%")).first()
        from app.services.certificates import resolve_certificate_file
        assert c is not None and resolve_certificate_file(c) is not None
        # 质量：P0（严重业务错误）必须为 0；P1 允许为“原始资料不明确/待确认”的数据不完整项
        from app.services.data_quality import run_checks, summarize
        s = summarize(run_checks(db))
        assert s["by_level"].get("P0", 0) == 0
        assert s["by_check"].get("fake_verifier", 0) == 0
    finally:
        db.close()


def test_v221_repeat_start_skips(v221_db):
    """重复启动：ensure_v22 跳过、迁移全部跳过"""
    out = _run([sys.executable, "scripts/ensure_v22.py"], _env(V221_DB))
    assert "跳过" in out
    out2 = _run([sys.executable, "migrations/migrate.py"], _env(V221_DB))
    assert "跳过" in out2 and "新执行 0" in out2


def test_v221_apply_schema_target_db_only():
    """apply_schema 只作用于目标库，不触碰真实库"""
    db = "stdmaterial_test_v221_schema"
    conn = _admin_conn()
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{db}`")
        cur.execute(f"CREATE DATABASE `{db}` DEFAULT CHARACTER SET utf8mb4")
        cur.execute("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='stdmaterial'")
        real_before = cur.fetchone()[0]
    conn.close()
    _run([sys.executable, "scripts/apply_schema.py"], _env(db))
    conn = _admin_conn()
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='{db}'")
        n = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA='stdmaterial'")
        real_after = cur.fetchone()[0]
        cur.execute(f"DROP DATABASE IF EXISTS `{db}`")
    conn.close()
    assert n >= 20
    assert real_before == real_after


def test_v221_demo_complete():
    """演示库一键流程（init_demo + migrate + ensure_v22）后任务判断与组分完整"""
    db = DEMO_DB
    _mkdb(db)
    env = _env(db)
    env["STD_DEMO_DB_NAME"] = db
    env["STD_DEMO_ALLOW_EXTRA"] = db
    env["STD_SOURCE_DB"] = "stdmaterial"
    _run([sys.executable, "scripts/init_demo.py", "--reset"], env)
    _run([sys.executable, "migrations/migrate.py"], env)
    _run([sys.executable, "scripts/ensure_v22.py"], env)
    s = _engine(db)
    try:
        from app.models import Project, Material, DeviceCertificateValue
        from app.services.taskbrief import project_task_brief
        from datetime import date
        gc = s.query(Project).filter(Project.code == "JJG 700-2016").one()
        assert project_task_brief(s, gc.id, on=date.today(), task_quantity=1).task_ready is True
        short = s.query(Project).filter(Project.code == "DEMO-SHORT").one()
        assert project_task_brief(s, short.id, on=date.today()).task_ready is False
        assert s.query(DeviceCertificateValue).count() == 5
    finally:
        s.close()
    conn = _admin_conn()
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{db}`")
    conn.close()
