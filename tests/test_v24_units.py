# -*- coding: utf-8 -*-
"""V2.4 包装换算关系测试（unit_conversion 表 + 库存/采购/任务统计折算）。"""
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from conftest import auth_headers, make_usable_batch

from app.database import SessionLocal
from app.models import Material, StockLog, UnitConversion
from app.services import units as U


def _add_conversion(db, from_u, to_u, factor, material_id=None, source="test"):
    row = UnitConversion(from_unit=from_u, to_unit=to_u, factor=Decimal(str(factor)),
                         material_id=material_id, source=source)
    db.add(row)
    db.flush()
    return row


def _material(db, code):
    m = Material(code=code, name="换算测试物质", verification_status="verified",
                 data_source="test")
    db.add(m)
    db.flush()
    return m


# ---------------- 换算表查询 / convert_quantity ----------------
def test_counting_conversion_with_config():
    """有配置：计数单位按配置换算（1盒=10支 → 2盒=20支）"""
    db = SessionLocal()
    try:
        _add_conversion(db, "盒", "支", "10")
        db.commit()
        assert U.convert_quantity(db, "2", "盒", "支") == Decimal("20")
    finally:
        db.rollback()
        db.close()


def test_no_config_returns_none():
    """无配置：计数单位不换算，返回 None"""
    db = SessionLocal()
    try:
        assert U.convert_quantity(db, "1", "瓶", "支") is None
        assert U.convert_quantity(db, "1", "盒", "瓶") is None
    finally:
        db.close()


def test_cross_dimension_forbidden():
    """跨维度禁止：体积↔质量即使有配置也不换算（不跨维度乱换）"""
    db = SessionLocal()
    try:
        _add_conversion(db, "mL", "g", "1")
        db.commit()
        assert U.convert_quantity(db, "100", "mL", "g") is None
        assert U.convert_quantity(db, "1", "g", "mL") is None
    finally:
        db.rollback()
        db.close()


def test_material_priority_over_global():
    """物质级优先于全局：同 (from_unit,to_unit) 时物质级因子生效，其它物质回落全局"""
    db = SessionLocal()
    try:
        _add_conversion(db, "盒", "支", "12")  # 全局
        m = _material(db, "V24-PRIO-1")
        _add_conversion(db, "盒", "支", "10", material_id=m.id)  # 物质级
        m2 = _material(db, "V24-PRIO-2")
        db.commit()
        assert U.convert_quantity(db, "1", "盒", "支", material_id=m.id) == Decimal("10")
        assert U.convert_quantity(db, "1", "盒", "支", material_id=m2.id) == Decimal("12")
    finally:
        db.rollback()
        db.close()


def test_reverse_conversion():
    """方向可逆：配置 1瓶=100mL 后，mL→瓶 取倒数"""
    db = SessionLocal()
    try:
        _add_conversion(db, "瓶", "mL", "100")
        db.commit()
        assert U.convert_quantity(db, "1", "瓶", "mL") == Decimal("100")
        assert U.convert_quantity(db, "50", "mL", "瓶") == Decimal("0.5")
    finally:
        db.rollback()
        db.close()


# ---------------- 采购统计：2盒+5支 折算 ----------------
def test_purchase_box_to_branch_conversion(client, admin):
    """配置 1盒=10支 后把 2盒+5支 折算为 25支；未配置时不得相加（仅计同单位）"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V24-PUR-001", "B001", qty=0)
    with SessionLocal() as db:
        db.get(Material, mid).purchase_unit = "支"
        db.add(StockLog(batch_id=bid, change_type=2, quantity=2, quantity_unit="盒",
                        data_source="operation", created_at=datetime.now()))
        db.add(StockLog(batch_id=bid, change_type=2, quantity=5, quantity_unit="支",
                        data_source="operation", created_at=datetime.now()))
        db.commit()

    # 未配置：盒 无法折算，仅计 5 支
    row = client.get(f"/api/purchase/suggestions?material_id={mid}", headers=h).json()[0]
    assert Decimal(str(row["used_in_window"])) == Decimal("5")
    assert row["data_status"] == "incomplete_units"

    # 配置后：2盒(20支) + 5支 = 25支
    with SessionLocal() as db:
        db.add(UnitConversion(material_id=mid, from_unit="盒", to_unit="支",
                              factor=Decimal("10"), source="test"))
        db.commit()
    row = client.get(f"/api/purchase/suggestions?material_id={mid}", headers=h).json()[0]
    assert Decimal(str(row["used_in_window"])) == Decimal("25")
    assert row["data_status"] == "ok"


# ---------------- 任务统计：瓶↔支 折算 ----------------
def test_taskbrief_bottle_to_branch_conversion(client, admin):
    """配置 1瓶=10支 后任务按 支 折算瓶库存；未配置时 unit_mismatch"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V24-TB-001", "B001", qty=5)  # 5瓶
    pid = client.post("/api/projects", json={"code": "PRJ-V24", "name": "换算任务",
                                             "verification_status": "verified"}, headers=h).json()["id"]
    client.post(f"/api/projects/{pid}/materials", json={
        "material_id": mid, "requirement_type": "required",
        "expected_usage": "50", "usage_unit": "支", "verification_status": "confirmed",
    }, headers=h)

    m = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()["materials"][0]
    assert m["status"] == "unit_mismatch"

    with SessionLocal() as db:
        db.add(UnitConversion(material_id=mid, from_unit="瓶", to_unit="支",
                              factor=Decimal("10"), source="test"))
        db.commit()
    m = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()["materials"][0]
    assert m["status"] == "sufficient", m
    assert Decimal(m["available_quantity"]) == Decimal("50")
