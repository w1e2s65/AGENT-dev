# -*- coding: utf-8 -*-
"""V2.4 包装/单位换算关系接口测试（独立测试库）。"""
from decimal import Decimal

from conftest import auth_headers, make_material


def test_conversion_crud_and_permissions(client, admin, operator, viewer):
    ah = auth_headers(admin["token"])
    oh = auth_headers(operator["token"])
    vh = auth_headers(viewer["token"])
    mid = make_material(client, ah, "UC-TEST-001", verification="verified")

    # 1) 管理员新增全局换算（1 盒 = 10 支）
    r = client.post("/api/unit-conversions", json={
        "from_unit": "盒", "to_unit": "支", "factor": "10"}, headers=ah)
    assert r.status_code == 201, r.text
    cid = r.json()["id"]

    # 2) 列表可见（登录即可）
    r = client.get("/api/unit-conversions", headers=ah)
    assert r.status_code == 200
    assert any(x["id"] == cid and x["from_unit"] == "盒" for x in r.json())
    assert client.get("/api/unit-conversions", headers=vh).status_code == 200

    # 3) 操作员/查询员不能新增、修改、删除
    assert client.post("/api/unit-conversions", json={
        "from_unit": "瓶", "to_unit": "支", "factor": "2"}, headers=oh).status_code == 403
    assert client.put(f"/api/unit-conversions/{cid}",
                      json={"factor": "3"}, headers=oh).status_code == 403
    assert client.delete(f"/api/unit-conversions/{cid}", headers=vh).status_code == 403

    # 4) 重复关系 409
    assert client.post("/api/unit-conversions", json={
        "from_unit": "盒", "to_unit": "支", "factor": "10"}, headers=ah).status_code == 409

    # 5) 修改因子
    r = client.put(f"/api/unit-conversions/{cid}", json={"factor": "12"}, headers=ah)
    assert r.status_code == 200, r.text
    assert Decimal(str(r.json()["factor"])) == Decimal("12")

    # 6) 物质级换算优先于全局
    r = client.post("/api/unit-conversions", json={
        "material_id": mid, "from_unit": "盒", "to_unit": "支", "factor": "8"}, headers=ah)
    assert r.status_code == 201, r.text

    from app.database import SessionLocal
    from app.services.units import convert_quantity
    db = SessionLocal()
    try:
        assert convert_quantity(db, Decimal("2"), "盒", "支", mid) == Decimal("16")
        assert convert_quantity(db, Decimal("2"), "盒", "支", None) == Decimal("24")
    finally:
        db.close()

    # 7) 非法因子 422；相同单位 400
    assert client.post("/api/unit-conversions", json={
        "from_unit": "箱", "to_unit": "支", "factor": "0"}, headers=ah).status_code == 422
    assert client.post("/api/unit-conversions", json={
        "from_unit": "支", "to_unit": "支", "factor": "1"}, headers=ah).status_code == 400

    # 8) 删除
    r = client.delete(f"/api/unit-conversions/{cid}", headers=ah)
    assert r.status_code == 200 and r.json()["deleted_id"] == cid
    remain = client.get("/api/unit-conversions", headers=ah).json()
    assert all(x["id"] != cid for x in remain)

    # 9) 审计留痕
    from app.database import SessionLocal
    from app.models import AuditLog
    db = SessionLocal()
    try:
        actions = {a.action for a in db.query(AuditLog).filter(
            AuditLog.target_type == "unit_conversion").all()}
        assert {"unit_conversion_create", "unit_conversion_update",
                "unit_conversion_delete"} <= actions
    finally:
        db.close()
