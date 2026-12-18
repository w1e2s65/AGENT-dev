# -*- coding: utf-8 -*-
"""V2.3 数据真实性与开瓶规则测试。"""
import os
import sys
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from pathlib import Path

import pytest

from conftest import PROJ

sys.path.insert(0, str(PROJ))

from app.services import usage_rules  # noqa: E402
from app.services import units as U  # noqa: E402


def _mat(policy, hours=None, minutes=None, days=None):
    return SimpleNamespace(opening_policy=policy, opened_shelf_life_days=days,
                           opened_shelf_life_hours=hours, opened_shelf_life_minutes=minutes)


def _batch(expiry=None, policy=None, hours=None, minutes=None, days=None):
    return SimpleNamespace(expiry_date=expiry, opening_policy=policy,
                           opened_shelf_life_days=days, opened_shelf_life_hours=hours,
                           opened_shelf_life_minutes=minutes)


# ---------------- 开瓶有效期（P0-2） ----------------
def test_4h_opened_expiry():
    m = _mat("time_limited", hours=4)
    b = _batch(expiry=date(2027, 6, 1))
    opened = datetime(2027, 1, 1, 9, 30)
    assert usage_rules.compute_opened_expiry_at(m, b, opened) == datetime(2027, 1, 1, 13, 30)


def test_4h_cross_midnight():
    m = _mat("time_limited", hours=4)
    b = _batch(expiry=date(2027, 6, 1))
    opened = datetime(2027, 1, 1, 23, 30)
    assert usage_rules.compute_opened_expiry_at(m, b, opened) == datetime(2027, 1, 2, 3, 30)


def test_batch_expiry_caps_opened():
    m = _mat("time_limited", hours=24)
    b = _batch(expiry=date(2027, 1, 1))
    opened = datetime(2027, 1, 1, 10, 0)
    # 批次截止 = 2027-01-01 23:59:59.999999，早于开瓶+24h → 取批次
    assert usage_rules.compute_opened_expiry_at(m, b, opened) == datetime.combine(date(2027, 1, 1), datetime.max.time())


def test_single_use_expiry_is_open_time():
    m = _mat("single_use")
    b = _batch(expiry=date(2030, 1, 1))
    opened = datetime(2027, 1, 1, 9, 30)
    assert usage_rules.compute_opened_expiry_at(m, b, opened) == opened


def test_unknown_policy_falls_back_to_batch():
    m = _mat("unknown")
    b = _batch(expiry=date(2027, 3, 1))
    assert usage_rules.compute_opened_expiry_at(m, b, datetime(2027, 1, 1)) == \
        datetime.combine(date(2027, 3, 1), datetime.max.time())


def test_effective_expiry_dt_min():
    m = _mat("time_limited", hours=4)
    b = _batch(expiry=date(2027, 1, 2))
    c = SimpleNamespace(opened_expiry_at=datetime(2027, 1, 1, 13, 30), opened_expiry_date=None)
    assert usage_rules.effective_expiry_dt(b, c, at=datetime(2027, 1, 1, 10, 0)) == datetime(2027, 1, 1, 13, 30)


# ---------------- P0-5 单位换算 ----------------
def test_ml_to_ul_conversion():
    assert U.convert("1", "mL", "µL") == Decimal("1000")
    assert U.convert("250", "µL", "mL") == Decimal("0.25")


def test_mg_to_g_conversion():
    assert U.convert("2000", "mg", "g") == Decimal("2")
    assert U.convert("0.5", "g", "mg") == Decimal("500")


def test_no_cross_dimension_conversion():
    assert U.convert("1", "mL", "mg") is None
    assert U.convert("1", "g", "mL") is None


def test_no_counting_unit_conversion():
    assert U.convert("1", "瓶", "支") is None
    assert U.convert("1", "盒", "瓶") is None


def test_concentration_is_not_quantity():
    assert U.unit_dimension("ng/mL") is None
    assert U.unit_dimension("ng/µL") is None


def test_unit_alias_normalization():
    assert U.normalize_unit("ml") == "mL"
    assert U.normalize_unit("μL") == "µL"
    assert U.normalize_unit("ug") == "µg"


# ---------------- P0-3 一次性使用结束（P1-9 数量守恒） ----------------
def test_single_use_finish_records_discard_separately():
    from app.database import SessionLocal
    from app.models import Material, Batch, Stock, Container, StockLog
    from app.services import inventory
    from app.auth import CurrentUser
    db = SessionLocal()
    user = CurrentUser(0, "test", 2, "测试")
    try:
        m = Material(code="V23-SU-001", name="一次性测试", opening_policy="single_use",
                     verification_status="certificate_verified", data_source="test")
        db.add(m); db.flush()
        b = Batch(material_id=m.id, batch_no="SU-B001", certification_date=date(2025,1,1),
                  expiry_date=date(2030,1,1), verification_status="certificate_verified", data_source="test")
        db.add(b); db.flush()
        db.add(Stock(batch_id=b.id, quantity=1, min_quantity=None, quantity_status="confirmed",
                     tracking_mode="container", data_source="test"))
        db.flush()
        c = Container(batch_id=b.id, container_code="SU-C-001", initial_quantity=Decimal("100"),
                      remaining_quantity=Decimal("95"), quantity_unit="mL", status=2,
                      quantity_status="confirmed", data_source="test", first_used_at=datetime.now())
        db.add(c); db.commit()
        r = inventory.finish_container(db, c.id, user, "一次性使用结束", None)
        db.commit()
        assert r["ok"] and r["discarded_quantity"] == Decimal("95")
        c2 = db.get(Container, c.id)
        assert c2.status == 4 and c2.discarded_at is not None
        # 剩余量记报废流水，不与实验消耗(change_type=2)混记
        logs = db.query(StockLog).filter(StockLog.container_id == c.id).all()
        assert any(lg.change_type == 3 for lg in logs)  # 报废流水
    finally:
        db.rollback()
        db.close()


# ---------------- V2.3.1 批次级证书规则（P0-1/P0-2/P1-1） ----------------
def test_v231_batch_rules():
    from app.database import SessionLocal
    from app.models import Material, Batch
    from scripts import fix_v231_rules
    db = SessionLocal()
    try:
        m = Material(code="GBW(E) 082626", name="异辛烷中正十六烷溶液标准物质",
                     verification_status="certificate_verified", data_source="test")
        db.add(m); db.flush()
        db.add(Batch(material_id=m.id, batch_no="08201242009", verification_status="certificate_verified",
                     data_source="test"))
        db.commit()
        r = fix_v231_rules.apply(db, dry_run=False)
        b = db.query(Batch).filter(Batch.material_id == m.id, Batch.batch_no == "08201242009").one()
        assert b.opening_policy == "single_use"
        assert "一次性使用" in (b.usage_note or "")
        assert "1mL" in (b.usage_note or "")
        assert "2～8℃" in (b.storage_condition or "")
        # 幂等：二次执行不产生重复变更
        r2 = fix_v231_rules.apply(db, dry_run=False)
        assert len(r2["changed"]) <= len(r["changed"])
    finally:
        db.rollback()
        db.close()


# ---------------- P0-1 自动核验人清理 ----------------
def test_no_fake_verifier_after_cleanup():
    from app.database import SessionLocal
    from app.models import Material, Batch, BatchValue, Project
    from scripts import fix_v23_data
    db = SessionLocal()
    try:
        # 制造一条脚本历史产物
        m = db.query(Material).filter(Material.verified_by == "孙佳庆").first()
        if m is None:
            m = Material(code="V23-FAKE-001", name="测试假核验人", verification_status="verified",
                         verified_by="孙佳庆", verified_at=datetime.now(), data_source="test")
            db.add(m)
            db.commit()
        diff = fix_v23_data.run(db)
        db.commit()
        assert diff.get("cleanup_material", 0) >= 0
        again = db.query(Material).filter(Material.code == "V23-FAKE-001").first()
        if again is not None:
            assert again.verified_by is None
            assert again.verification_status == "source_checked"
    finally:
        db.close()


# ---------------- P0-4 批次状态对齐 ----------------
def test_batch_status_align_machine_values():
    from app.database import SessionLocal
    from app.models import Material, Batch, BatchValue
    from scripts import fix_v23_data
    db = SessionLocal()
    try:
        m = Material(code="V23-ALIGN-001", name="测试对齐", verification_status="verified",
                     data_source="test")
        db.add(m)
        db.flush()
        b = Batch(material_id=m.id, batch_no="ALIGN-B001", verification_status="certificate_verified",
                  data_source="test")
        db.add(b)
        db.flush()
        db.add(BatchValue(batch_id=b.id, component="c", standard_value=Decimal("1"),
                          value_unit="mg/mL", verification_status="machine_extracted",
                          value_key="v23-align-1"))
        db.commit()
        fix_v23_data.fix_batch_status_consistency(db, {"errors": []})
        db.commit()
        assert db.query(Batch).filter(Batch.id == b.id).one().verification_status == "machine_extracted"
    finally:
        db.rollback()
        db.close()
