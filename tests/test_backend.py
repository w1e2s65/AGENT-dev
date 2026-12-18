# -*- coding: utf-8 -*-
"""后端核心测试（独立测试数据库 stdmaterial_test，绝不触碰真实业务库）

覆盖需求第十七节要求的主要场景；日期相关测试通过 monkeypatch app.clock._TEST_DATE 控制，
不依赖机器当前日期。
"""
import threading
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

import app.clock as clock
from app.database import SessionLocal
from app.main import app
from app.models import StockLog
from app.services.alerts import run_alert_check
from conftest import (auth_headers, confirm_stock, login, make_batch,
                      make_material, make_usable_batch)


# ---------------------------------------------------------------- 1-4 安装/升级见 test_upgrade.py

def test_health_after_fresh_install(client):
    """测试1：全新安装成功后健康检查"""
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


# ---------------------------------------------------------------- 8-12 入库/领用与幂等
def test_stock_in_and_idempotency(client, admin):
    """测试8/9/12：正常入库；重复入库请求不重复增加库存；相同幂等键不同参数返回冲突"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-IN-001", "B001", qty=5)
    body = {"batch_id": bid, "quantity": 3, "request_id": "req-in-1", "handled_by": "张三"}
    r1 = client.post("/api/stock/in", json=body, headers=h)
    assert r1.status_code == 200, r1.text
    assert Decimal(r1.json()["quantity_after"]) == 8
    # 重复提交同一 request_id → duplicate=true，不再加库存
    r2 = client.post("/api/stock/in", json=body, headers=h)
    assert r2.status_code == 200, r2.text
    assert r2.json()["duplicate"] is True
    assert r2.json()["log_id"] == r1.json()["log_id"]
    assert Decimal(r2.json()["quantity_after"]) == 8
    # 相同 request_id 不同业务参数 → 409 冲突，绝不静默返回成功
    r3 = client.post("/api/stock/in", json={**body, "quantity": 5}, headers=h)
    assert r3.status_code == 409, r3.text
    stock = client.get("/api/stock", headers=h).json()
    row = [s for s in stock if s["batch_id"] == bid][0]
    assert row["quantity"] == 8


def test_stock_out_idempotency_and_conflict(client, admin):
    """测试10/11/12：正常领用；重复领用不重复扣减；相同幂等键不同参数返回冲突"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-OUT-001", "B001", qty=10)
    body = {"batch_id": bid, "quantity": 2, "request_id": "req-out-1", "purpose": "检定任务"}
    r1 = client.post("/api/stock/out", json=body, headers=h)
    assert r1.status_code == 200, r1.text
    assert Decimal(r1.json()["quantity_after"]) == 8
    r2 = client.post("/api/stock/out", json=body, headers=h)
    assert r2.status_code == 200 and r2.json()["duplicate"] is True
    assert Decimal(r2.json()["quantity_after"]) == 8
    r3 = client.post("/api/stock/out", json={**body, "quantity": 3}, headers=h)
    assert r3.status_code == 409
    # 超量领用 → 400，不变负
    r4 = client.post("/api/stock/out", json={"batch_id": bid, "quantity": 99}, headers=h)
    assert r4.status_code == 400


def test_concurrent_consume_no_negative(client, admin):
    """测试13：并发领用不会产生负库存"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-CC-001", "B001", qty=10)

    def do(i):
        c = TestClient(app)
        r = c.post("/api/stock/out", json={
            "batch_id": bid, "quantity": 1, "request_id": f"cc-{i}",
        }, headers=h)
        return r.status_code

    results = []
    threads = [threading.Thread(target=lambda i=i: results.append(do(i))) for i in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    ok = sum(1 for s in results if s == 200)
    fail = sum(1 for s in results if s == 400)
    assert ok == 10 and fail == 2, results
    stock = client.get("/api/stock", headers=h).json()
    assert [s for s in stock if s["batch_id"] == bid][0]["quantity"] == 0


def test_expired_batch_rejected(client, admin):
    """测试14：过期批次禁止领用"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-EXP-001", "B001", expiry="2020-01-01", qty=5)
    r = client.post("/api/stock/out", json={"batch_id": bid, "quantity": 1}, headers=h)
    assert r.status_code == 400 and "过期" in r.json()["detail"]


def test_disabled_material_rejected(client, admin):
    """测试15：停用物质禁止领用"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-DIS-001", "B001", qty=5)
    assert client.post(f"/api/materials/{mid}/disable", headers=h).status_code == 200
    r = client.post("/api/stock/out", json={"batch_id": bid, "quantity": 1}, headers=h)
    assert r.status_code == 400 and "停用" in r.json()["detail"]


def test_opened_expired_container_rejected(client, admin, operator, monkeypatch):
    """测试16：开瓶后失效的容器禁止使用（日期可控）"""
    d = date(2026, 12, 10)
    monkeypatch.setattr(clock, "_TEST_DATE", d)
    oh = auth_headers(operator["token"])
    ah = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, ah, "T-OPEN-001", "B001", qty=0)
    r = client.post("/api/containers", json={
        "batch_id": bid, "container_code": "C1", "initial_quantity": "2",
        "quantity_unit": "mL", "status": 1, "quantity_status": "pending_count",
    }, headers=oh)
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    assert client.post("/api/stock/check", json={
        "container_id": cid, "counted_quantity": "2", "reason": "盘点确认",
    }, headers=ah).status_code == 200
    r = client.post(f"/api/containers/{cid}/open", json={
        "opened_shelf_life_days": 1, "reason": "开瓶",
    }, headers=oh)
    assert r.status_code == 200, r.text
    # 开瓶 2 天后：开瓶有效期 D+1 已过，禁止使用
    monkeypatch.setattr(clock, "_TEST_DATE", d + timedelta(days=2))
    r = client.post("/api/stock/consume", json={
        "container_id": cid, "quantity": "0.5", "request_id": "opened-expired-1",
    }, headers=oh)
    assert r.status_code == 400 and "失效" in r.json()["detail"], r.text


def test_container_remaining_deduction(client, admin, operator):
    """测试17：实际余量正确扣减（mL 精度）"""
    oh = auth_headers(operator["token"])
    ah = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, ah, "T-CON-001", "B001", qty=0)
    r = client.post("/api/containers", json={
        "batch_id": bid, "container_code": "C1", "initial_quantity": "2.000",
        "quantity_unit": "mL", "status": 1, "quantity_status": "pending_count",
    }, headers=oh)
    cid = r.json()["id"]
    client.post("/api/stock/check", json={"container_id": cid, "counted_quantity": "2",
                                          "reason": "盘点"}, headers=ah)
    r = client.post(f"/api/containers/{cid}/open", json={"reason": "开瓶"}, headers=oh)
    assert r.status_code == 200
    r = client.post("/api/stock/consume", json={
        "container_id": cid, "quantity": "0.5", "request_id": "consume-1",
    }, headers=oh)
    assert r.status_code == 200, r.text
    assert Decimal(r.json()["quantity_after"]) == Decimal("1.5")
    assert Decimal(r.json()["before_quantity"]) == Decimal("2")
    # 超余量扣减 → 400
    r = client.post("/api/stock/consume", json={
        "container_id": cid, "quantity": "9", "request_id": "consume-2",
    }, headers=oh)
    assert r.status_code == 400
    # 重复幂等
    r = client.post("/api/stock/consume", json={
        "container_id": cid, "quantity": "0.5", "request_id": "consume-1",
    }, headers=oh)
    assert r.status_code == 200 and r.json()["duplicate"] is True


def test_adjust_and_scrap_leave_trace(client, admin):
    """测试18：库存调整及报废正确留痕（流水+审计）"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-ADJ-001", "B001", qty=10)
    r = client.post("/api/stock/adjust", json={
        "batch_id": bid, "new_quantity": 7, "reason": "盘点差异调整",
    }, headers=h)
    assert r.status_code == 200 and Decimal(r.json()["quantity_after"]) == 7
    r = client.post("/api/stock/scrap", json={
        "batch_id": bid, "quantity": 2, "reason": "破损报废",
    }, headers=h)
    assert r.status_code == 200 and Decimal(r.json()["quantity_after"]) == 5
    logs = client.get(f"/api/stock/logs?batch_id={bid}", headers=h).json()
    types = [l["change_type"] for l in logs]
    assert 4 in types and 3 in types
    adjust_log = [l for l in logs if l["change_type"] == 4][0]
    assert adjust_log["reason"] == "盘点差异调整"
    assert Decimal(adjust_log["before_quantity"]) == Decimal("10")
    assert Decimal(adjust_log["after_quantity"]) == Decimal("7")
    # 报废/调整必须填写原因
    assert client.post("/api/stock/scrap", json={"batch_id": bid, "quantity": 1}, headers=h).status_code == 422
    assert client.post("/api/stock/adjust", json={"batch_id": bid, "new_quantity": 1}, headers=h).status_code == 422
    # 审计同事务留痕
    audit = client.get("/api/audit/logs?action=stock_scrap", headers=h).json()
    assert any(a["target_id"] == bid for a in audit)


def test_pending_stock_no_false_purchase_advice(client, admin):
    """测试19：未盘点数据不产生错误采购建议（不凭空建议1瓶）"""
    h = auth_headers(admin["token"])
    mid = make_material(client, h, "T-PUR-001", "待盘点物质")
    bid = make_batch(client, h, mid, "B001")  # 库存卡默认待盘点，不盘点
    r = client.get(f"/api/purchase/suggestions?material_id={mid}", headers=h)
    assert r.status_code == 200
    row = [x for x in r.json() if x["material_id"] == mid][0]
    assert row["data_status"] == "unknown_stock", row
    assert Decimal(row["suggested_qty"]) == 0
    assert "盘点" in row["reason"]


def test_purchase_calculation(client, admin):
    """测试26：采购计算结果正确（日均2×90 + 2×30 - 0 = 240）"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-PUR-CALC", "B001", qty=0)
    # 直接写入 30 天真实消耗记录（每天 2 瓶，data_source=operation）
    db = SessionLocal()
    try:
        for i in range(30):
            db.add(StockLog(batch_id=bid, change_type=2, quantity=2, quantity_unit="瓶",
                            data_source="operation",
                            created_at=datetime.now() - timedelta(days=i)))
        db.commit()
    finally:
        db.close()
    r = client.get("/api/purchase/suggestions?lead_days=90&safety_days=30&material_id=" + str(mid),
                   headers=h)
    row = [x for x in r.json() if x["material_id"] == mid][0]
    assert Decimal(row["daily_avg"]) == Decimal("2"), row
    assert Decimal(row["needed_qty"]) == Decimal("180")
    assert Decimal(row["safety_qty"]) == Decimal("60")
    assert Decimal(row["suggested_qty"]) == Decimal("240")
    assert row["risk_level"] == "high"


# ---------------------------------------------------------------- 项目/FEFO
def test_project_link_and_missing_config(client, admin):
    """测试20/22(部分)：项目关联正确；未配置物质的项目明确返回配置缺失"""
    h = auth_headers(admin["token"])
    r = client.post("/api/projects", json={"code": "PRJ-T1", "name": "测试项目",
                                           "verification_status": "verified"}, headers=h)
    assert r.status_code == 201
    pid = r.json()["id"]
    brief = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()
    assert brief["task_ready"] is False
    assert any("尚未配置任何标准物质" in b for b in brief["block_reasons"])
    mid, bid = make_usable_batch(client, h, "T-PRJ-001", "B001", qty=5)
    r = client.post(f"/api/projects/{pid}/materials", json={
        "material_id": mid, "requirement_type": "required",
        "expected_usage": "1", "usage_unit": "瓶", "basis": "测试",
        "verification_status": "confirmed",
    }, headers=h)
    assert r.status_code == 200
    brief = client.get(f"/api/projects/{pid}/task-brief", headers=h).json()
    assert len(brief["materials"]) == 1
    assert brief["materials"][0]["material_id"] == mid


def test_fefo_recommendation(client, admin):
    """测试21：FEFO 推荐结果正确（近效期批次优先）"""
    h = auth_headers(admin["token"])
    mid = make_material(client, h, "T-FEFO-001", "FEFO物质")
    b_far = make_batch(client, h, mid, "FAR", expiry="2030-01-01")
    b_near = make_batch(client, h, mid, "NEAR", expiry="2027-01-01")
    confirm_stock(client, h, b_far, 5)
    confirm_stock(client, h, b_near, 5)
    r = client.post("/api/projects", json={"code": "PRJ-FEFO", "name": "FEFO项目",
                                           "verification_status": "verified"}, headers=h)
    pid = r.json()["id"]
    client.post(f"/api/projects/{pid}/materials", json={
        "material_id": mid, "requirement_type": "required",
        "expected_usage": "1", "usage_unit": "瓶", "verification_status": "confirmed",
    }, headers=h)
    brief = client.get(f"/api/projects/{pid}/task-brief?planned_date=2026-12-17", headers=h).json()
    m = brief["materials"][0]
    assert m["recommended_batch_id"] == b_near
    assert "近效期先用" in m["recommend_reason"]


def test_missing_expiry_not_recommended(client, admin):
    """测试22：有效期缺失时不错误推荐，任务不可开展"""
    h = auth_headers(admin["token"])
    mid = make_material(client, h, "T-NOEXP-001", "无有效期物质")
    bid = make_batch(client, h, mid, "B001", expiry=None)
    confirm_stock(client, h, bid, 5)
    r = client.post("/api/projects", json={"code": "PRJ-NOEXP", "name": "无有效期项目",
                                           "verification_status": "verified"}, headers=h)
    pid = r.json()["id"]
    client.post(f"/api/projects/{pid}/materials", json={
        "material_id": mid, "requirement_type": "required", "verification_status": "confirmed",
    }, headers=h)
    brief = client.get(f"/api/projects/{pid}/task-brief?planned_date=2026-12-17", headers=h).json()
    m = brief["materials"][0]
    assert m["recommended_batch_id"] is None
    assert m["shortage"] is True
    assert any("有效期缺失" in r2 for r2 in m["batches"][0]["unusable_reasons"])
    assert brief["task_ready"] is False


# ---------------------------------------------------------------- 预警
def test_expiry_alert_boundary(client, admin):
    """测试23：临期预警边界日期正确（第7天含、第8天不属于7天档）"""
    h = auth_headers(admin["token"])
    d = date(2026, 12, 1)
    mid1 = make_material(client, h, "T-AL-001", "临期7天")
    mid2 = make_material(client, h, "T-AL-002", "临期8天")
    b1 = make_batch(client, h, mid1, "B1", expiry=str(d + timedelta(days=7)))
    b2 = make_batch(client, h, mid2, "B2", expiry=str(d + timedelta(days=8)))
    db = SessionLocal()
    try:
        run_alert_check(db, on_date=d)
        from app.models import AlertEvent
        from sqlalchemy import select
        rows = db.execute(select(AlertEvent).where(AlertEvent.alert_type == "expiring_7",
                                                   AlertEvent.status == "open")).scalars().all()
        ids = {r.target_id for r in rows}
        assert b1 in ids and b2 not in ids, ids
    finally:
        db.close()


def test_low_stock_alerts(client, admin):
    """测试24：低库存预警正确；待盘点不误报"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-LOW-001", "B001", qty=2, min_qty=3)
    mid2, bid2 = make_usable_batch(client, h, "T-LOW-002", "B002", qty=5, min_qty=3)
    # 第三个批次保持待盘点（qty 5 但不确认）→ 不应产生低库存预警
    mid3 = make_material(client, h, "T-LOW-003", "待盘点")
    bid3 = make_batch(client, h, mid3, "B003")
    db = SessionLocal()
    try:
        run_alert_check(db, on_date=date(2026, 12, 1))
        from app.models import AlertEvent
        from sqlalchemy import select
        lows = db.execute(select(AlertEvent).where(AlertEvent.alert_type == "low_stock_batch",
                                                   AlertEvent.status == "open")).scalars().all()
        ids = {a.target_id for a in lows}
        assert bid in ids and bid2 not in ids and bid3 not in ids, ids
    finally:
        db.close()


def test_alert_dedup_no_duplicates(client, admin):
    """测试25：预警重复运行不重复生成"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-DEDUP-001", "B001", qty=2, min_qty=3)
    db = SessionLocal()
    try:
        from app.models import AlertEvent
        from sqlalchemy import select, func
        run_alert_check(db, on_date=date(2026, 12, 1))
        n1 = db.execute(select(func.count(AlertEvent.id)).where(
            AlertEvent.alert_type == "low_stock_batch", AlertEvent.status == "open")).scalar()
        run_alert_check(db, on_date=date(2026, 12, 1))
        n2 = db.execute(select(func.count(AlertEvent.id)).where(
            AlertEvent.alert_type == "low_stock_batch", AlertEvent.status == "open")).scalar()
        assert n1 == n2 == 1
    finally:
        db.close()


# ---------------------------------------------------------------- 权限（F6）
def test_viewer_cannot_write(client, viewer):
    """测试27：查询员不能执行写操作"""
    vh = auth_headers(viewer["token"])
    r = client.post("/api/stock/in", json={"batch_id": 1, "quantity": 1}, headers=vh)
    assert r.status_code == 403
    r = client.post("/api/materials", json={"code": "X", "name": "X"}, headers=vh)
    assert r.status_code == 403


def test_operator_cannot_be_spoofed(client, operator, admin):
    """测试28：操作人不能被请求参数随意冒充（审计以登录身份为准，经手人单独记录）"""
    oh = auth_headers(operator["token"])
    ah = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, ah, "T-ACTOR-001", "B001", qty=10)
    r = client.post("/api/stock/in", json={
        "batch_id": bid, "quantity": 1, "operator": "冒充的大领导",
        "handled_by": "实际经手人小李", "request_id": "actor-1",
    }, headers=oh)
    assert r.status_code == 200, r.text
    assert r.json()["actor"] == "王小明"          # 系统操作人=登录用户
    assert r.json()["handled_by"] == "实际经手人小李"
    logs = client.get(f"/api/stock/logs?batch_id={bid}", headers=ah).json()
    log = [l for l in logs if l["change_type"] == 1][0]
    assert log["handled_by"] == "实际经手人小李"
    audit = client.get(f"/api/audit/logs?action=stock_in&target_id={bid}", headers=ah).json()
    assert audit and audit[0]["username_snapshot"] == "xiaowang"


def test_disabled_user_loses_access(client, operator, admin):
    """测试29：已停用用户不能继续操作（令牌不信任旧身份）"""
    oh = auth_headers(operator["token"])
    ah = auth_headers(admin["token"])
    users = client.get("/api/users", headers=ah).json()
    uid = [u["id"] for u in users if u["username"] == "xiaowang"][0]
    assert client.post(f"/api/users/{uid}/disable", headers=ah).status_code == 200
    r = client.get("/api/materials", headers=oh)
    assert r.status_code == 403
    r = client.post("/api/stock/in", json={"batch_id": 1, "quantity": 1}, headers=oh)
    assert r.status_code == 403


# ---------------------------------------------------------------- 证书工作流
def test_certificate_upload_workflow(client, operator, admin):
    """测试30：证书上传（内容校验/重复拦截）→ 识别草稿 → 人工确认 → 原件下载"""
    oh = auth_headers(operator["token"])
    ah = auth_headers(admin["token"])
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"
    files = {"file": ("cert.pdf", pdf_bytes, "application/pdf")}
    r = client.post("/api/certificates/upload", files=files, headers=oh)
    assert r.status_code == 200, r.text
    cert_id = r.json()["id"]
    # 完全相同的文件重复上传 → 409（SHA256 去重）
    r2 = client.post("/api/certificates/upload", files=files, headers=oh)
    assert r2.status_code == 409, r2.text
    # 扩展名异常但内容为 PDF 的文件按内容接收（用不同内容，避免与上一份 SHA 相同）
    pdf2 = pdf_bytes + b"\n% extra\n"
    r3 = client.post("/api/certificates/upload",
                     files={"file": ("weird.ext", pdf2, "application/octet-stream")},
                     headers=oh)
    assert r3.status_code == 200, r3.text
    # Agent 提交识别结果
    r = client.post(f"/api/certificates/{cert_id}/extraction", json={
        "material": {"code": "GBW(E) 999001", "name": "上传测试标准物质",
                     "producer": "测试单位", "category": "国家二级"},
        "batch": {"batch_no": "UP001", "certification_date": "2026-01-01",
                  "expiry_date": "2028-01-01"},
        "certificate": {"cert_version": "1.0", "issued_by": "测试单位"},
        "values": [{"standard_value": "1.00e-7", "value_unit": "g/mL",
                    "uncertainty": "4", "coverage_factor": "k=2"}],
    }, headers=oh)
    assert r.status_code == 200 and r.json()["status"] == "pending", r.text
    # 未确认前不允许已核验档案
    detail = client.get(f"/api/certificates/{cert_id}", headers=oh).json()
    assert detail["verification_status"] == "pending"
    # 人工确认（管理员）
    r = client.post(f"/api/certificates/{cert_id}/confirm", headers=ah)
    assert r.status_code == 200, r.text
    assert r.json()["batch_no"] == "UP001"
    assert r.json()["stock_status"] == "pending_count"
    # 原件下载
    r = client.get(f"/api/certificates/{cert_id}/file", headers=oh)
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF-")
    # 历史留痕
    r = client.get(f"/api/certificates/{cert_id}/history", headers=oh)
    assert r.status_code == 200
    assert any(a["action"] == "certificate_confirm" for a in r.json()["audit"])


# ---------------------------------------------------------------- 兼容性
def test_legacy_endpoints_still_work(client, admin):
    """测试31：所有已有对接接口保持可用"""
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-LEGACY-001", "B001", qty=5)
    for path in ["/api/materials", "/api/batches", "/api/stock", "/api/stock/logs",
                 "/api/alerts/expiry", "/api/alerts/stock", "/api/alerts/device-cert",
                 "/api/purchase/suggestions", "/api/stats/consumption", "/api/certificates",
                 "/api/devices"]:
        r = client.get(path, headers=h)
        assert r.status_code == 200, (path, r.text)
    # 老字段 operator 仍然被接受
    r = client.post("/api/stock/out", json={
        "batch_id": bid, "quantity": 1, "operator": "王小明", "task": "某公司检定",
    }, headers=h)
    assert r.status_code == 200
    # 设备任务一查（老接口扩展）：先建一台设备
    r = client.post("/api/devices", json={"name": "测试检定装置", "asset_no": "T001",
                                          "verification_status": "certificate_verified"},
                    headers=h)
    assert r.status_code == 201, r.text
    did = r.json()["id"]
    r = client.get(f"/api/devices/{did}/task-brief", headers=h)
    assert r.status_code == 200
    assert "calibration_status" in r.json()


def test_batch_values_multi_dim(client, admin):
    """130066 多波长多温度定值结构验证（新批次用API写入）"""
    h = auth_headers(admin["token"])
    mid = make_material(client, h, "T-MULTI-001", "多波长物质")
    bid = make_batch(client, h, mid, "B001")
    r = client.post(f"/api/batches/{bid}/values", json={
        "component": "透射比", "standard_value": "18.1", "value_unit": "%τ",
        "uncertainty": "0.2", "uncertainty_type": "expanded",
        "wavelength": "235.0 nm", "temperature": "20℃",
    }, headers=h)
    assert r.status_code == 201
    r2 = client.post(f"/api/batches/{bid}/values", json={
        "component": "透射比", "standard_value": "22.8", "value_unit": "%τ",
        "uncertainty": "0.2", "wavelength": "350.0 nm", "temperature": "20℃",
    }, headers=h)
    assert r2.status_code == 201
    vals = client.get(f"/api/batches/{bid}/values", headers=h).json()
    assert len(vals) == 2
