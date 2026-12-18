# -*- coding: utf-8 -*-
"""V2.3.2 人工核验待确认请求生命周期测试（独立测试库，不触碰真实业务库）。"""
import pytest

from conftest import auth_headers, make_batch, make_material


def _mk_batch_with_values(client, ah):
    mid = make_material(client, ah, "V230-VERIFY-TEST", name="透射比核验测试",
                        verification="machine_extracted", standard_value="18.0", value_unit="%τ")
    bid = make_batch(client, ah, mid, "22052-TEST", verification="machine_extracted")
    for i in range(2):
        r = client.post(f"/api/batches/{bid}/values", json={
            "component": "透射比", "standard_value": str(18.0 + i), "value_unit": "%τ",
            "uncertainty": "0.2", "uncertainty_type": "expanded", "coverage_factor": "k=2",
            "wavelength": "235.0 nm", "temperature": "20℃", "condition_note": "带宽 2nm",
            "verification_status": "machine_extracted",
        }, headers=ah)
        assert r.status_code == 201, r.text
    return mid, bid


def test_create_pending_and_confirm(client, admin, operator, viewer):
    ah = auth_headers(admin["token"])
    mid, bid = _mk_batch_with_values(client, ah)

    # 1) 创建待确认请求
    r = client.post("/api/verification/requests", json={
        "target_type": "batch", "target_id": bid,
        "basis": "用户已确认批次 22052 的 40 条定值，核对原始证书第 2 页",
        "note": "待管理员登录后确认"}, headers=ah)
    assert r.status_code == 200, r.text
    rid = r.json()["request_id"]

    # 2) 创建后定值仍为 machine_extracted，verified_by 为空
    vals = client.get(f"/api/batches/{bid}/values", headers=ah).json()
    assert len(vals) == 2
    assert all(v["verification_status"] == "machine_extracted" for v in vals)
    assert all(v["verified_by"] is None for v in vals)

    # 3) 操作员/查询员无权确认（403）
    oh = auth_headers(operator["token"])
    vh = auth_headers(viewer["token"])
    assert client.post(f"/api/verification/requests/{rid}/confirm", json={}, headers=oh).status_code == 403
    assert client.post(f"/api/verification/requests/{rid}/confirm", json={}, headers=vh).status_code == 403

    # 4) 管理员确认 → human_verified + 确认人=admin + 依据/意见 + 批次状态 + 审计
    r = client.post(f"/api/verification/requests/{rid}/confirm", json={
        "basis": "用户已确认批次 22052 的 40 条定值，核对原始证书第 2 页",
        "note": "数字正确"}, headers=ah)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "confirmed"
    assert body["confirmed_by"] == "admin"
    assert body["confirmed_at"] is not None

    vals = client.get(f"/api/batches/{bid}/values", headers=ah).json()
    assert all(v["verification_status"] == "human_verified" for v in vals)
    assert all(v["verified_by"] == "admin" for v in vals)
    assert all(v["verified_at"] is not None for v in vals)
    assert all(v["verified_basis"] == "用户已确认批次 22052 的 40 条定值，核对原始证书第 2 页" for v in vals)

    bl = client.get("/api/batches", params={"material_id": mid}, headers=ah).json()
    b = [x for x in bl if x["id"] == bid][0]
    assert b["verification_status"] == "human_verified"

    from app.database import SessionLocal
    from app.models import AuditLog
    db = SessionLocal()
    n = db.query(AuditLog).filter(AuditLog.action == "manual_verification_confirm",
                                  AuditLog.target_id == bid).count()
    db.close()
    assert n >= 1

    # 5) 重复确认 409
    assert client.post(f"/api/verification/requests/{rid}/confirm", json={}, headers=ah).status_code == 409


def test_reject_keeps_values(client, admin):
    ah = auth_headers(admin["token"])
    mid, bid = _mk_batch_with_values(client, ah)
    r = client.post("/api/verification/requests", json={
        "target_type": "batch", "target_id": bid, "basis": "核对原件", "note": ""}, headers=ah)
    rid = r.json()["request_id"]
    r2 = client.post(f"/api/verification/requests/{rid}/reject",
                     json={"reason": "需要重新核对"}, headers=ah)
    assert r2.status_code == 200 and r2.json()["status"] == "rejected"
    vals = client.get(f"/api/batches/{bid}/values", headers=ah).json()
    assert all(v["verification_status"] == "machine_extracted" for v in vals)
    assert all(v["verified_by"] is None for v in vals)
