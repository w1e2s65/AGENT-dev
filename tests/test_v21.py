# -*- coding: utf-8 -*-
"""V2.1 专项回归测试（任务可执行性判断/幂等参数一致性/整瓶转容器/演示库隔离）"""
import os
import subprocess
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pymysql
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.clock as clock
from conftest import (PROJ, auth_headers, confirm_stock, make_batch,
                      make_material, make_usable_batch)

DEMO_TEST_DB = "stdmaterial_demo_test"


def _demo_env() -> dict:
    env = dict(os.environ)
    env["STD_DEMO_DB_NAME"] = DEMO_TEST_DB
    env["STD_DEMO_ALLOW_EXTRA"] = DEMO_TEST_DB
    env["STD_SOURCE_DB"] = "stdmaterial"
    env.setdefault("STD_DB_PASSWORD", "123456")
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _init_demo_subprocess(reset: bool = True):
    cmd = [sys.executable, "scripts/init_demo.py"]
    if reset:
        cmd.append("--reset")
    r = subprocess.run(cmd, cwd=str(PROJ), env=_demo_env(), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, (r.stdout or "")[-3000:] + (r.stderr or "")
    return r.stdout


def _demo_session():
    pwd = os.environ.get("STD_DB_PASSWORD", "123456")
    engine = create_engine(
        f"mysql+pymysql://root:{pwd}@127.0.0.1:3306/{DEMO_TEST_DB}?charset=utf8mb4",
        pool_pre_ping=True)
    return sessionmaker(bind=engine, expire_on_commit=False)()


# ---------------------------------------------------------------- 项目任务可执行性判断
def _make_project_with_material(client, h, code, mid, expected_usage, usage_unit):
    r = client.post("/api/projects", json={"code": code, "name": code,
                                           "verification_status": "verified"}, headers=h)
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    r = client.post(f"/api/projects/{pid}/materials", json={
        "material_id": mid, "requirement_type": "required",
        "expected_usage": str(expected_usage) if expected_usage is not None else None,
        "usage_unit": usage_unit, "verification_status": "confirmed",
    }, headers=h)
    assert r.status_code == 200, r.text
    return pid


def test_v21_insufficient_stock_blocks_task(client, admin):
    """新增测试1：存在库存但需求量不足 → task_ready=false"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V21-INS-001", "B001", qty=3)
    pid = _make_project_with_material(client, h, "V21-INS", mid, 5, "瓶")
    brief = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()
    m = brief["materials"][0]
    assert m["status"] == "insufficient_stock"
    assert m["sufficient"] is False
    assert Decimal(m["required_quantity"]) == 5 and Decimal(m["available_quantity"]) == 3
    assert brief["task_ready"] is False
    assert any("库存不足" in b for b in brief["block_reasons"])
    assert "库存不足" in brief["summary"]


def test_v21_task_quantity_scaling(client, admin):
    """新增测试2：任务数量放大后库存不足"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V21-SCALE-001", "B001", qty=10)
    pid = _make_project_with_material(client, h, "V21-SCALE", mid, 5, "瓶")
    brief = client.get(f"/api/projects/{pid}/task-brief?task_quantity=3", headers=h).json()
    m = brief["materials"][0]
    assert m["status"] == "insufficient_stock"
    assert Decimal(m["required_quantity"]) == 15 and Decimal(m["available_quantity"]) == 10
    assert brief["task_ready"] is False


def test_v21_multi_batch_sum_sufficient(client, admin):
    """新增测试3：多批次合计库存满足需求"""
    h = auth_headers(admin["token"])
    mid = make_material(client, h, "V21-MB-001", "多批次物质")
    b1 = make_batch(client, h, mid, "B1", expiry="2030-01-01")
    b2 = make_batch(client, h, mid, "B2", expiry="2030-02-01")
    confirm_stock(client, h, b1, 3)
    confirm_stock(client, h, b2, 7)
    pid = _make_project_with_material(client, h, "V21-MB", mid, 10, "瓶")
    brief = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()
    m = brief["materials"][0]
    assert m["status"] == "sufficient"
    assert m["available_quantity"] == "10"
    assert brief["task_ready"] is True


def test_v21_multi_container_plan(client, admin, operator):
    """新增测试4：多容器余量合计满足需求，单个不足时返回可执行分配方案"""
    h = auth_headers(admin["token"])
    oh = auth_headers(operator["token"])
    mid, bid = make_usable_batch(client, h, "V21-MC-001", "B001", qty=0)
    for code, vol in (("C-A", "60"), ("C-B", "40")):
        r = client.post("/api/containers", json={
            "batch_id": bid, "container_code": code, "initial_quantity": vol,
            "quantity_unit": "mL", "status": 1,
        }, headers=oh)
        assert r.status_code == 201, r.text
        cid = r.json()["id"]
        r = client.post("/api/stock/check", json={
            "container_id": cid, "counted_quantity": vol, "reason": "盘点确认",
        }, headers=h)
        assert r.status_code == 200, r.text
    pid = _make_project_with_material(client, h, "V21-MC", mid, 100, "mL")
    brief = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()
    m = brief["materials"][0]
    assert m["status"] == "sufficient", m
    assert Decimal(m["available_quantity"]) == 100
    assert len(m["allocation_plan"]) == 2
    assert sum(Decimal(x["quantity"]) for x in m["allocation_plan"]) == Decimal("100")
    # 同一次任务反复查询不产生库存变动
    before = client.get("/api/containers", headers=h).json()
    client.get(f"/api/projects/{pid}/task-brief", headers=h)
    client.get(f"/api/projects/{pid}/task-brief", headers=h)
    after = client.get("/api/containers", headers=h).json()
    assert [(c["remaining_quantity"]) for c in before] == [(c["remaining_quantity"]) for c in after]


def test_v21_unit_mismatch(client, admin):
    """新增测试5：单位不一致不得直接计算"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V21-UNIT-001", "B001", qty=5)  # 瓶
    pid = _make_project_with_material(client, h, "V21-UNIT", mid, 100, "mL")
    brief = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()
    m = brief["materials"][0]
    assert m["status"] == "unit_mismatch"
    assert brief["task_ready"] is False
    assert any("单位" in b for b in brief["block_reasons"])


def test_v21_usage_not_configured(client, admin):
    """新增测试6：未配置预计用量 → 有合格库存但不能宣称数量满足"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V21-NOUSE-001", "B001", qty=5)
    pid = _make_project_with_material(client, h, "V21-NOUSE", mid, None, None)
    brief = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()
    m = brief["materials"][0]
    assert m["status"] == "usage_not_configured"
    assert m["shortage"] is False          # 有合格库存
    assert m["sufficient"] is False        # 但不能宣称满足
    assert brief["task_ready"] is False
    assert any("未配置预计用量" in b for b in brief["block_reasons"])


def test_v21_idempotency_diff_task_and_purpose(client, admin):
    """新增测试7/8：同一 request_id 但不同任务/用途 → 409"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V21-IDEM-001", "B001", qty=20)
    body = {"batch_id": bid, "quantity": 1, "task": "任务A", "request_id": "v21-idem-1"}
    assert client.post("/api/stock/out", json=body, headers=h).status_code == 200
    r = client.post("/api/stock/out", json={**body, "task": "任务B"}, headers=h)
    assert r.status_code == 409, r.text
    r2 = client.post("/api/stock/out", json={**body, "task": "任务A", "purpose": "用途X"}, headers=h)
    assert r2.status_code == 409, r2.text
    # 完全相同参数重试仍返回原始结果
    r3 = client.post("/api/stock/out", json=body, headers=h)
    assert r3.status_code == 200 and r3.json()["duplicate"] is True


def test_v21_convert_with_capacity_and_repeat(client, admin):
    """新增测试9/10：整瓶转容器容量正确；重复转换不产生额外库存"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V21-CONV-001", "B001", qty=20)
    r = client.post("/api/stock/convert-to-containers", json={
        "batch_id": bid, "reason": "演示迁移", "capacity_per_container": "100",
        "quantity_unit": "mL",
    }, headers=h)
    assert r.status_code == 200, r.text
    assert len(r.json()["containers_created"]) == 20
    rows = client.get(f"/api/containers?batch_id={bid}", headers=h).json()
    assert len(rows) == 20
    assert all(Decimal(c["initial_quantity"]) == Decimal("100") for c in rows)
    assert all(c["quantity_unit"] == "mL" for c in rows)
    # stock.quantity 退化为容器数缓存（20，无翻倍）
    stock = client.get("/api/stock", headers=h).json()
    assert [s for s in stock if s["batch_id"] == bid][0]["quantity"] == 20
    # 重复转换 → 409，容器数不变
    r2 = client.post("/api/stock/convert-to-containers", json={
        "batch_id": bid, "reason": "再转一次", "capacity_per_container": "100",
        "quantity_unit": "mL",
    }, headers=h)
    assert r2.status_code == 409, r2.text
    assert len(client.get(f"/api/containers?batch_id={bid}", headers=h).json()) == 20


def test_v21_opened_expired_reject(client, admin, operator, monkeypatch):
    """新增测试11：开瓶失效后无法领用（日期可控）"""
    d = date(2026, 12, 10)
    monkeypatch.setattr(clock, "_TEST_DATE", d)
    h = auth_headers(admin["token"])
    oh = auth_headers(operator["token"])
    mid, bid = make_usable_batch(client, h, "V21-OPEN-001", "B001", qty=0)
    r = client.post("/api/containers", json={
        "batch_id": bid, "container_code": "C1", "initial_quantity": "10",
        "quantity_unit": "mL", "status": 1,
    }, headers=oh)
    cid = r.json()["id"]
    client.post("/api/stock/check", json={"container_id": cid, "counted_quantity": "10",
                                          "reason": "盘点"}, headers=h)
    client.post(f"/api/containers/{cid}/open", json={
        "opened_shelf_life_days": 1, "reason": "开瓶", "request_id": "v21-open-1",
    }, headers=oh)
    monkeypatch.setattr(clock, "_TEST_DATE", d + timedelta(days=2))
    r = client.post("/api/stock/consume", json={
        "container_id": cid, "quantity": "1", "request_id": "v21-consume-1",
    }, headers=oh)
    assert r.status_code == 400 and "失效" in r.json()["detail"]


def test_v21_planned_date_later_than_expiry(client, admin):
    """新增测试12：计划检定日期晚于批次有效期 → 不可开展"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V21-PLAN-001", "B001", expiry="2027-04-03", qty=5)
    pid = _make_project_with_material(client, h, "V21-PLAN", mid, 1, "瓶")
    brief = client.get(f"/api/projects/{pid}/task-brief?planned_date=2028-01-01", headers=h).json()
    assert brief["task_ready"] is False
    m = brief["materials"][0]
    assert m["shortage"] is True
    assert any("过期" in r for r in m["batches"][0]["unusable_reasons"])


# ---------------------------------------------------------------- 演示库（独立）
@pytest.fixture(scope="module")
def demo_db():
    _init_demo_subprocess(reset=True)
    yield
    # 清理测试演示库
    conn = pymysql.connect(host="127.0.0.1", port=3306, user="root",
                           password=os.environ.get("STD_DB_PASSWORD", "123456"),
                           autocommit=True)
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{DEMO_TEST_DB}`")
    conn.close()


def _real_db_snapshot() -> tuple:
    conn = pymysql.connect(host="127.0.0.1", port=3306, user="root",
                           password=os.environ.get("STD_DB_PASSWORD", "123456"),
                           database="stdmaterial", autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM stock_log")
            n1 = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM stock")
            n2 = cur.fetchone()[0]
            cur.execute("SELECT COALESCE(SUM(quantity),0) FROM stock")
            n3 = cur.fetchone()[0]
        return n1, n2, int(n3)
    finally:
        conn.close()


def test_v21_demo_isolation(demo_db, monkeypatch):
    """新增测试13：演示数据与真实库完全隔离（初始化不触碰真实业务库）"""
    before = _real_db_snapshot()
    _init_demo_subprocess(reset=True)  # 再重建一次演示测试库
    after = _real_db_snapshot()
    assert before == after
    # 演示测试库自身有 demo 数据
    db = _demo_session()
    try:
        from app.models import Stock, StockLog, Project
        assert db.query(Stock).filter(Stock.data_source == "demo").count() > 0
        assert db.query(StockLog).filter(StockLog.data_source == "demo").count() > 0
        assert db.query(Project).filter(Project.code == "DEMO-SHORT").count() == 1
    finally:
        db.close()


def test_v21_demo_task_ready_flow(demo_db, monkeypatch):
    """新增测试14：演示环境 task_ready=true 完整成功流程（气相项目 + FEFO）"""
    monkeypatch.setenv("STD_INCLUDE_DEMO_DATA", "1")
    db = _demo_session()
    try:
        from app.models import Material, Project, StockLog
        from app.services.taskbrief import project_task_brief
        gc = db.query(Project).filter(Project.code == "JJG 700-2016").one()
        brief = project_task_brief(db, gc.id, on=date.today(), task_quantity=1)
        assert brief.task_ready is True, brief.block_reasons
        # FEFO：130102 可用批次 2502(2027-03-10)/2507(2027-10-28)/2602(2028-03-01) → 推荐 2502
        m102 = [x for x in brief.materials if x.material_code == "GBW(E) 130102"][0]
        rec = next((b for b in m102.batches if b.batch_id == m102.recommended_batch_id), None)
        assert rec is not None and rec.batch_no == "2502"
        assert "近效期先用" in m102.recommend_reason
        # 摘要与结构化字段一致
        assert "可以开展" in brief.summary
        # 场景4：DEMO-SHORT 库存不足
        proj_short = db.query(Project).filter(Project.code == "DEMO-SHORT").one()
        brief2 = project_task_brief(db, proj_short.id, on=date.today(), task_quantity=1)
        assert brief2.task_ready is False
        m = brief2.materials[0]
        assert m.status == "insufficient_stock"
        assert Decimal(m.required_quantity) == 10 and Decimal(m.available_quantity) == 1
        # 场景9：DEMO-DEVCAL 设备校准过期
        proj_devcal = db.query(Project).filter(Project.code == "DEMO-DEVCAL").one()
        brief3 = project_task_brief(db, proj_devcal.id, on=date.today(), task_quantity=1)
        assert brief3.task_ready is False
        assert any("校准/检定已过期" in b for b in brief3.block_reasons)
        # 场景3：过期批次领用被拒（直接调库存服务验证）
        from app.services import inventory
        from app.auth import CurrentUser
        from fastapi import HTTPException
        from app.models import Batch as B
        b_exp = db.query(B).join(Material, B.material_id == Material.id).filter(
            Material.code == "GBW(E) 130102", B.batch_no == "2208").one()
        body = type("Body", (), {"request_id": "v21-demo-exp", "batch_id": b_exp.id,
                                 "quantity": 1, "operator": None, "handled_by": "演示操作员",
                                 "purpose": None, "task": None})()
        with pytest.raises(HTTPException) as ei:
            inventory.stock_out(db, body, CurrentUser(0, "local_demo", 1, "演示"))
        assert "过期" in ei.value.detail
    finally:
        db.close()


def test_v21_demo_purchase_and_alerts(demo_db, monkeypatch):
    """新增测试15：演示环境采购建议能够正常计算（使用自身 demo 消耗数据）+ 低库存预警"""
    monkeypatch.setenv("STD_INCLUDE_DEMO_DATA", "1")
    db = _demo_session()
    try:
        from app.models import Material, AlertEvent
        from app.services.purchase import purchase_suggestions
        m103 = db.query(Material).filter(Material.code == "GBW(E) 130103").one()
        rows = [r for r in purchase_suggestions(db, material_id=m103.id) if r.material_id == m103.id]
        assert rows, "演示库采购建议应能基于 demo 消耗数据计算"
        row = rows[0]
        assert row.data_status == "ok"
        assert Decimal(row.daily_avg) == Decimal("1")      # 60天×1瓶
        assert Decimal(row.usable_stock) == Decimal("10")
        assert Decimal(row.suggested_qty) == Decimal("110")  # 90+30-10
        assert row.reason  # 可解释
        # 场景6：130104 库存2 <= 下限3 → 低库存预警
        from app.services.alerts import run_alert_check
        run_alert_check(db, on_date=date.today())
        lows = db.query(AlertEvent).filter(AlertEvent.alert_type == "low_stock_batch",
                                           AlertEvent.status == "open").all()
        m104 = db.query(Material).filter(Material.code == "GBW(E) 130104").one()
        from app.models import Batch, Stock
        b104 = db.query(Batch).filter(Batch.material_id == m104.id,
                                      Batch.batch_no == "25051").one()
        assert any(a.target_id == b104.id for a in lows)
    finally:
        db.close()
