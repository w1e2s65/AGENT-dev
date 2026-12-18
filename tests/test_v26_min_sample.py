# -*- coding: utf-8 -*-
"""V2.6 最小取样量校验测试（领用/扣减时低于证书要求给出提示）。"""
import sys
from decimal import Decimal
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from conftest import auth_headers, make_usable_batch

from app.database import SessionLocal
from app.models import Batch, Material


def _setup_container(client, admin, operator, code, quantity_unit, initial="100",
                     min_value=None, min_unit=None, on_batch=False):
    ah = auth_headers(admin["token"])
    oh = auth_headers(operator["token"])
    mid, bid = make_usable_batch(client, ah, code, "B001", qty=0)
    with SessionLocal() as db:
        obj = db.get(Batch, bid) if on_batch else db.get(Material, mid)
        obj.min_sample_value = Decimal(str(min_value)) if min_value is not None else None
        obj.min_sample_unit = min_unit
        db.commit()
    r = client.post("/api/containers", json={
        "batch_id": bid, "container_code": "C1", "initial_quantity": initial,
        "quantity_unit": quantity_unit, "status": 1,
    }, headers=oh)
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    client.post("/api/stock/check", json={"container_id": cid, "counted_quantity": initial,
                                           "reason": "盘点"}, headers=ah)
    return mid, bid, cid, oh


def _consume(client, oh, cid, qty, request_id="r1"):
    return client.post("/api/stock/consume", json={
        "container_id": cid, "quantity": qty, "request_id": request_id,
    }, headers=oh)


def test_min_sample_below_prompt(client, admin, operator):
    """取样量低于最小取样量 → 明确提示（不阻断）"""
    _, _, cid, oh = _setup_container(client, admin, operator, "V26-BELOW", "mg",
                                     min_value="2", min_unit="mg")
    r = _consume(client, oh, cid, "1")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["min_sample_status"] == "below"
    assert "实际 1 mg 低于最小取样量 2 mg" in j["min_sample_note"]


def test_min_sample_mg_to_g_conversion(client, admin, operator):
    """mg 与 g 单位换算后正确比较（1000 mg = 1 g）"""
    _, _, cid, oh = _setup_container(client, admin, operator, "V26-MG2G", "mg",
                                     initial="10000", min_value="2", min_unit="g")
    r = _consume(client, oh, cid, "1000", request_id="a")
    assert r.status_code == 200, r.text
    assert r.json()["min_sample_status"] == "below"
    assert "实际 1 g 低于最小取样量 2 g" in r.json()["min_sample_note"]

    # 2000 mg = 2 g → 等于不提示
    r = _consume(client, oh, cid, "2000", request_id="b")
    assert r.status_code == 200, r.text
    assert r.json()["min_sample_status"] == "ok"
    assert r.json()["min_sample_note"] is None


def test_min_sample_incompatible_unit(client, admin, operator):
    """单位不兼容（证书 mg、实际 mL）→ 提示不比较"""
    _, _, cid, oh = _setup_container(client, admin, operator, "V26-INCOMP", "mL",
                                     min_value="2", min_unit="mg")
    r = _consume(client, oh, cid, "1")
    assert r.status_code == 200, r.text
    assert r.json()["min_sample_status"] == "incompatible"
    assert "单位不兼容" in r.json()["min_sample_note"]


def test_min_sample_unconfigured_no_block(client, admin, operator):
    """未配置最小取样量 → 不假设为 0、不阻断"""
    _, _, cid, oh = _setup_container(client, admin, operator, "V26-NONE", "mg")
    r = _consume(client, oh, cid, "1")
    assert r.status_code == 200, r.text
    assert r.json()["min_sample_status"] is None
    assert r.json()["min_sample_note"] is None
    assert Decimal(r.json()["quantity_after"]) == Decimal("99")


def test_min_sample_batch_priority_over_material(client, admin, operator):
    """批次级最小取样量优先于物质级"""
    ah = auth_headers(admin["token"])
    oh = auth_headers(operator["token"])
    mid, bid = make_usable_batch(client, ah, "V26-PRIO", "B001", qty=0)
    with SessionLocal() as db:
        db.get(Material, mid).min_sample_value = Decimal("10")
        db.get(Material, mid).min_sample_unit = "mg"
        db.get(Batch, bid).min_sample_value = Decimal("2")
        db.get(Batch, bid).min_sample_unit = "mg"
        db.commit()
    r = client.post("/api/containers", json={
        "batch_id": bid, "container_code": "C1", "initial_quantity": "100",
        "quantity_unit": "mg", "status": 1,
    }, headers=oh)
    cid = r.json()["id"]
    client.post("/api/stock/check", json={"container_id": cid, "counted_quantity": "100",
                                           "reason": "盘点"}, headers=ah)
    # 5 mg 低于物质级 10 mg，但不低于批次级 2 mg → 批次级优先，不提示
    r = _consume(client, oh, cid, "5")
    assert r.status_code == 200, r.text
    assert r.json()["min_sample_status"] == "ok"


def test_stock_out_min_sample_incompatible(client, admin):
    """整瓶领用（瓶）与证书质量单位不兼容 → 提示不比较、不阻断"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "V26-OUT", "B001", qty=5)
    with SessionLocal() as db:
        db.get(Material, mid).min_sample_value = Decimal("2")
        db.get(Material, mid).min_sample_unit = "mg"
        db.commit()
    r = client.post("/api/stock/out", json={"batch_id": bid, "quantity": 1}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["min_sample_status"] == "incompatible"
    assert "单位不兼容" in r.json()["min_sample_note"]
