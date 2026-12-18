# -*- coding: utf-8 -*-
"""V2.5 浓度/组分要求匹配测试（project_material.concentration_requirement ↔ batch_value）。"""
import sys
from decimal import Decimal
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from conftest import auth_headers, make_usable_batch

from app.database import SessionLocal
from app.models import BatchValue
from app.services.concentration import parse_requirements
from app.services.units import convert_concentration


# ---------------- 单位换算 / 解析 ----------------
def test_convert_concentration_ratio():
    assert convert_concentration("1", "ng/µL", "ng/mL") == Decimal("1000")
    assert convert_concentration("10000", "ng/mL", "ng/µL") == Decimal("10")
    assert convert_concentration("1", "µg/mL", "ng/µL") == Decimal("1")
    assert convert_concentration("1", "%τ", "ng/µL") is None


def test_parse_requirement():
    reqs = parse_requirements("组分=偶氮苯 浓度=10 ng/µL")
    assert len(reqs) == 1
    r = reqs[0]
    assert r.component == "偶氮苯" and r.value == Decimal("10") and r.unit == "ng/µL"

    reqs = parse_requirements("组分=偶氮苯 浓度≥10 ng/µL")
    assert reqs[0].op == "≥"

    reqs = parse_requirements("组分=偶氮苯 浓度=10±0.5 ng/µL")
    assert reqs[0].tolerance == Decimal("0.5")

    reqs = parse_requirements("组分=透射比 波长=235.0 nm 温度=20℃")
    r = reqs[0]
    assert r.wavelength == "235.0 nm" and r.temperature == "20℃" and r.value is None

    assert parse_requirements("") == []
    assert parse_requirements(None) == []


# ---------------- 集成：任务一查 ----------------
def _set_values(bid, values):
    db = SessionLocal()
    try:
        db.query(BatchValue).filter(BatchValue.batch_id == bid).delete()
        for i, d in enumerate(values):
            db.add(BatchValue(batch_id=bid, value_key=f"vk-{bid}-{i}", **d))
        db.commit()
    finally:
        db.close()


_LINK_SEQ = [0]


def _link(client, h, mid, concentration=None, expected="1", usage_unit="瓶"):
    _LINK_SEQ[0] += 1
    code = f"P-{mid}-{_LINK_SEQ[0]}"
    pid = client.post("/api/projects", json={"code": code, "name": code,
                                             "verification_status": "verified"}, headers=h).json()["id"]
    body = {"material_id": mid, "requirement_type": "required",
            "expected_usage": expected, "usage_unit": usage_unit,
            "verification_status": "confirmed"}
    if concentration is not None:
        body["concentration_requirement"] = concentration
    r = client.post(f"/api/projects/{pid}/materials", json=body, headers=h)
    assert r.status_code == 200, r.text
    return pid


def _material_brief(client, h, pid):
    return client.get(f"/api/projects/{pid}/task-brief", headers=h).json()["materials"][0]


def test_concentration_satisfied(client, admin):
    """配置浓度要求且满足 → 可执行"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V25-OK", "B001", qty=5)
    _set_values(bid, [dict(component="偶氮苯", standard_value=Decimal("10"),
                           value_unit="ng/µL", verification_status="certificate_verified")])
    pid = _link(client, h, mid, concentration="组分=偶氮苯 浓度=10 ng/µL")
    m = _material_brief(client, h, pid)
    assert m["status"] == "sufficient", m
    assert m["concentration_status"] == "satisfied"


def test_concentration_mismatch_blocks(client, admin):
    """不满足 → 阻断并给出具体原因"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V25-NO", "B001", qty=5)
    _set_values(bid, [dict(component="偶氮苯", standard_value=Decimal("8.68"),
                           value_unit="ng/µL", verification_status="certificate_verified")])
    pid = _link(client, h, mid, concentration="组分=偶氮苯 浓度=10 ng/µL")
    brief = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()
    m = brief["materials"][0]
    assert m["status"] == "concentration_mismatch", m
    assert m["concentration_status"] == "mismatch"
    assert "偶氮苯" in m["concentration_note"] and "10 ng/µL" in m["concentration_note"] \
        and "8.68" in m["concentration_note"]
    assert brief["task_ready"] is False
    assert any("偶氮苯" in b for b in brief["block_reasons"])


def test_concentration_not_configured(client, admin):
    """未配置 → 不阻断 + 标注“浓度要求未配置”"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V25-NC", "B001", qty=5)
    _set_values(bid, [dict(component="偶氮苯", standard_value=Decimal("8.68"),
                           value_unit="ng/µL", verification_status="certificate_verified")])
    pid = _link(client, h, mid)  # 不配置 concentration_requirement
    m = _material_brief(client, h, pid)
    assert m["status"] == "sufficient", m
    assert m["concentration_status"] == "not_configured"
    assert m["concentration_note"] == "浓度要求未配置"


def test_multi_component(client, admin):
    """多组分逐个匹配：偶氮苯 + 马拉硫磷"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V25-MC", "B001", qty=5)
    _set_values(bid, [
        dict(component="偶氮苯", standard_value=Decimal("10"), value_unit="ng/µL",
             verification_status="certificate_verified"),
        dict(component="马拉硫磷", standard_value=Decimal("10.1"), value_unit="ng/µL",
             verification_status="certificate_verified"),
    ])
    pid = _link(client, h, mid,
                concentration="组分=偶氮苯 浓度=10 ng/µL；组分=马拉硫磷 浓度=10.1 ng/µL")
    m = _material_brief(client, h, pid)
    assert m["status"] == "sufficient", m

    # 第二个组分不满足 → 阻断并点名马拉硫磷
    _set_values(bid, [
        dict(component="偶氮苯", standard_value=Decimal("10"), value_unit="ng/µL",
             verification_status="certificate_verified"),
        dict(component="马拉硫磷", standard_value=Decimal("8.68"), value_unit="ng/µL",
             verification_status="certificate_verified"),
    ])
    m = _material_brief(client, h, pid)
    assert m["status"] == "concentration_mismatch", m
    assert "马拉硫磷" in m["concentration_note"]


def test_multi_wavelength_condition(client, admin):
    """多波长/温度条件匹配：透射比 235.0nm@20℃"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V25-MW", "B001", qty=5)
    _set_values(bid, [
        dict(component="透射比", standard_value=Decimal("18.1"), value_unit="%τ",
             wavelength="235.0 nm", temperature="20℃", condition_note="带宽 2nm",
             verification_status="certificate_verified"),
        dict(component="透射比", standard_value=Decimal("13.7"), value_unit="%τ",
             wavelength="257.0 nm", temperature="20℃", condition_note="带宽 2nm",
             verification_status="certificate_verified"),
    ])
    pid = _link(client, h, mid,
                concentration="组分=透射比 波长=235.0 nm 温度=20℃ 浓度=18.1 %τ")
    m = _material_brief(client, h, pid)
    assert m["status"] == "sufficient", m

    # 要求不存在的波长 → 不满足
    pid2 = _link(client, h, mid,
                 concentration="组分=透射比 波长=313.0 nm 温度=20℃ 浓度=51.3 %τ")
    m = _material_brief(client, h, pid2)
    assert m["status"] == "concentration_mismatch", m


def test_unit_conversion_ng_ul_vs_ng_ml(client, admin):
    """单位换算：10000 ng/mL 等价于 10 ng/µL"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V25-UC", "B001", qty=5)
    _set_values(bid, [dict(component="偶氮苯", standard_value=Decimal("10000"),
                           value_unit="ng/mL", verification_status="certificate_verified")])
    pid = _link(client, h, mid, concentration="组分=偶氮苯 浓度=10 ng/µL")
    m = _material_brief(client, h, pid)
    assert m["status"] == "sufficient", m

    # 5000 ng/mL = 5 ng/µL，不满足 10 ng/µL
    _set_values(bid, [dict(component="偶氮苯", standard_value=Decimal("5000"),
                           value_unit="ng/mL", verification_status="certificate_verified")])
    m = _material_brief(client, h, pid)
    assert m["status"] == "concentration_mismatch", m
    assert "偶氮苯" in m["concentration_note"]
