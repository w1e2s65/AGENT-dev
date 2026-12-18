"""统计与档案查询（F7）：总览/按项目/按操作员/按批次/按月 + 全生命周期追溯"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..clock import today
from ..database import get_db
from ..demo import include_demo_data
from ..models import (AlertEvent, AuditLog, Batch, BatchValue, Certificate,
                      Container, Device, Material, Project, ProjectMaterial,
                      Stock, StockLog, User)
from ..schemas import ConsumptionRow
from ..services.inventory import CHANGE_TYPE_NAME

router = APIRouter(prefix="/api/stats", tags=["统计"])


@router.get("/consumption", summary="按月消耗统计（入库/领用/报废，按物资）",
            response_model=list[ConsumptionRow])
def consumption(
    material_id: int = Query(0, description="按物资过滤，0=全部"),
    months: int = Query(6, ge=1, le=36, description="统计最近多少个月"),
    db: Session = Depends(get_db),
):
    start = today() - timedelta(days=months * 30)
    month_expr = func.date_format(StockLog.created_at, "%Y-%m")

    q = (
        select(month_expr.label("month"),
               Batch.material_id,
               Material.name,
               StockLog.change_type,
               func.sum(StockLog.quantity))
        .join(Batch, StockLog.batch_id == Batch.id)
        .join(Material, Batch.material_id == Material.id)
        .where(StockLog.created_at >= start)
        .group_by("month", Batch.material_id, Material.name, StockLog.change_type)
        .order_by("month", Batch.material_id)
    )
    if not include_demo_data(db):
        q = q.where(StockLog.data_source != "demo")
    if material_id:
        q = q.where(Batch.material_id == material_id)

    rows = db.execute(q).all()
    merged: dict[tuple[str, int], dict] = {}
    for month, mat_id, mat_name, change_type, total in rows:
        key = (month, mat_id)
        row = merged.setdefault(key, {
            "month": month, "material_id": mat_id, "material_name": mat_name,
            "in_qty": Decimal(0), "out_qty": Decimal(0), "scrap_qty": Decimal(0)})
        if change_type == 1:
            row["in_qty"] += Decimal(total)
        elif change_type == 2:
            row["out_qty"] += Decimal(total)
        elif change_type == 3:
            row["scrap_qty"] += Decimal(total)
    return [ConsumptionRow(**v) for v in sorted(
        merged.values(), key=lambda r: (r["month"], r["material_id"]))]


@router.get("/overview", summary="统计总览（数量/有效库存/过期/待核验/待盘点/预警）")
def overview(db: Session = Depends(get_db)):
    on = today()
    cnt = lambda model: db.execute(select(func.count(model.id))).scalar() or 0

    effective_stock = 0
    expired_batches = 0
    pending_count = 0
    unverified_materials = 0
    rows = db.execute(
        select(Stock, Batch, Material)
        .join(Batch, Stock.batch_id == Batch.id)
        .join(Material, Batch.material_id == Material.id)
    ).all()
    for s, b, m in rows:
        if b.expiry_date is not None and b.expiry_date < on and b.status == 1:
            expired_batches += 1
        if s.quantity_status == "pending_count":
            pending_count += 1
        if b.status == 1 and m.status == 1 and b.expiry_date is not None \
                and b.expiry_date >= on and s.quantity_status == "confirmed":
            effective_stock += s.quantity
        if (m.verification_status or "") not in ("verified", "certificate_verified"):
            unverified_materials += 1

    open_alerts = db.execute(
        select(func.count(AlertEvent.id)).where(AlertEvent.status == "open")
    ).scalar() or 0

    return {
        "materials": cnt(Material), "batches": cnt(Batch),
        "certificates": cnt(Certificate), "containers": cnt(Container),
        "devices": cnt(Device), "projects": cnt(Project), "users": cnt(User),
        "effective_stock_bottles": effective_stock,
        "expired_batches": expired_batches,
        "pending_count": pending_count,
        "unverified_materials": unverified_materials,
        "open_alerts": open_alerts,
        "as_of": on.isoformat(),
    }


@router.get("/by-project", summary="按检定项目统计（消耗量按项目关联物质汇总）")
def by_project(
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    db: Session = Depends(get_db),
):
    date_from = date_from or today() - timedelta(days=365)
    date_to = date_to or today()
    from sqlalchemy import true
    demo_cond = true() if include_demo_data(db) else (StockLog.data_source != "demo")
    q = (
        select(Project.id, Project.name, Project.code,
               func.coalesce(func.sum(StockLog.quantity), 0))
        .select_from(Project)
        .outerjoin(ProjectMaterial, ProjectMaterial.project_id == Project.id)
        .outerjoin(Batch, Batch.material_id == ProjectMaterial.material_id)
        .outerjoin(StockLog, (StockLog.batch_id == Batch.id)
                   & (StockLog.change_type == 2) & demo_cond
                   & (StockLog.created_at >= date_from) & (StockLog.created_at <= date_to))
        .group_by(Project.id, Project.name, Project.code)
        .order_by(Project.id)
    )
    rows = db.execute(q).all()
    return [
        {"project_id": pid, "project_code": code, "project_name": name,
         "consumed": Decimal(total), "date_from": date_from, "date_to": date_to}
        for pid, name, code, total in rows
    ]


@router.get("/by-operator", summary="按操作人员统计（系统操作人 + 实际经手人）")
def by_operator(
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    db: Session = Depends(get_db),
):
    date_from = date_from or today() - timedelta(days=365)
    date_to = date_to or today()
    from sqlalchemy import true
    demo_cond = true() if include_demo_data(db) else (StockLog.data_source != "demo")
    rows = db.execute(
        select(func.coalesce(StockLog.handled_by, StockLog.operator), StockLog.operator_user_id,
               StockLog.change_type, func.count(StockLog.id), func.coalesce(func.sum(StockLog.quantity), 0))
        .where(StockLog.created_at >= date_from, StockLog.created_at <= date_to, demo_cond)
        .group_by(func.coalesce(StockLog.handled_by, StockLog.operator), StockLog.operator_user_id,
                  StockLog.change_type)
    ).all()
    merged: dict[str, dict] = {}
    for who, uid, ctype, n, qty in rows:
        key = who or f"user_{uid}" or "未知"
        r = merged.setdefault(key, {"operator": who, "user_id": uid,
                                    "in_count": 0, "out_count": 0, "other_count": 0,
                                    "in_qty": Decimal(0), "out_qty": Decimal(0),
                                    "other_qty": Decimal(0)})
        if ctype == 1:
            r["in_count"] += n
            r["in_qty"] += Decimal(qty)
        elif ctype == 2:
            r["out_count"] += n
            r["out_qty"] += Decimal(qty)
        else:
            r["other_count"] += n
            r["other_qty"] += Decimal(qty)
    return list(merged.values())


@router.get("/by-batch", summary="按批次统计")
def by_batch(
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    db: Session = Depends(get_db),
):
    date_from = date_from or today() - timedelta(days=365)
    date_to = date_to or today()
    rows = db.execute(
        select(Batch.id, Batch.batch_no, Material.id, Material.code, Material.name,
               Stock.quantity, Stock.quantity_status, Batch.expiry_date,
               func.coalesce(func.sum(case_in(StockLog)), 0))
        .join(Material, Batch.material_id == Material.id)
        .outerjoin(Stock, Stock.batch_id == Batch.id)
        .outerjoin(StockLog, (StockLog.batch_id == Batch.id)
                   & (StockLog.created_at >= date_from) & (StockLog.created_at <= date_to))
        .group_by(Batch.id, Batch.batch_no, Material.id, Material.code, Material.name,
                  Stock.quantity, Stock.quantity_status, Batch.expiry_date)
        .order_by(Batch.id)
    ).all()
    from sqlalchemy import case
    out = []
    for bid, bno, mid, code, name, qty, qs, expiry, total in rows:
        out.append({"batch_id": bid, "batch_no": bno, "material_id": mid,
                    "material_code": code, "material_name": name,
                    "stock_quantity": qty, "quantity_status": qs,
                    "expiry_date": expiry, "total_change_qty": Decimal(total)})
    return out


def case_in(col):
    from sqlalchemy import case
    return case((col.in_([1, 2, 3]), col), else_=0)


@router.get("/materials/{material_id}/trace", summary="标准物质全生命周期追溯")
def material_trace(material_id: int, db: Session = Depends(get_db)):
    m = db.get(Material, material_id)
    if m is None:
        raise HTTPException(404, "标准物质不存在")
    batches = db.execute(select(Batch).where(Batch.material_id == material_id)
                         .order_by(Batch.id)).scalars().all()
    certs = db.execute(
        select(Certificate).where(Certificate.batch_id.in_([b.id for b in batches] or [0]))
        .order_by(Certificate.id)
    ).scalars().all()
    logs = db.execute(
        select(StockLog).where(StockLog.batch_id.in_([b.id for b in batches] or [0]))
        .order_by(StockLog.id)
    ).scalars().all()
    containers = db.execute(
        select(Container).where(Container.batch_id.in_([b.id for b in batches] or [0]))
        .order_by(Container.id)
    ).scalars().all()
    projects = db.execute(
        select(Project).join(ProjectMaterial, ProjectMaterial.project_id == Project.id)
        .where(ProjectMaterial.material_id == material_id)
    ).scalars().all()
    audits = db.execute(
        select(AuditLog).where(AuditLog.target_type == "material", AuditLog.target_id == material_id)
        .order_by(AuditLog.id)
    ).scalars().all()
    return {
        "material": {"id": m.id, "code": m.code, "name": m.name, "status": m.status,
                     "verification_status": m.verification_status, "data_source": m.data_source,
                     "producer": m.producer, "created_at": m.created_at},
        "batches": [
            {"id": b.id, "batch_no": b.batch_no, "certification_date": b.certification_date,
             "expiry_date": b.expiry_date, "status": b.status,
             "verification_status": b.verification_status}
            for b in batches
        ],
        "certificates": [
            {"id": c.id, "batch_id": c.batch_id, "file_path": c.file_path,
             "issued_by": c.issued_by, "issued_date": c.issued_date,
             "is_current": c.is_current, "verification_status": c.verification_status}
            for c in certs
        ],
        "stock_logs": [
            {"id": l.id, "batch_id": l.batch_id, "container_id": l.container_id,
             "change_type": CHANGE_TYPE_NAME.get(l.change_type, l.change_type),
             "quantity": str(l.quantity), "quantity_unit": l.quantity_unit,
             "handled_by": l.handled_by, "reason": l.reason, "purpose": l.purpose,
             "task": l.task, "created_at": l.created_at}
            for l in logs
        ],
        "containers": [
            {"id": c.id, "batch_id": c.batch_id, "container_code": c.container_code,
             "remaining_quantity": str(c.remaining_quantity), "quantity_unit": c.quantity_unit,
             "status": c.status, "opened_at": c.opened_at, "opened_by": c.opened_by,
             "opened_expiry_date": c.opened_expiry_date, "location": c.location}
            for c in containers
        ],
        "projects": [{"id": p.id, "code": p.code, "name": p.name} for p in projects],
        "audit": [
            {"id": a.id, "action": a.action, "username": a.username_snapshot,
             "created_at": a.created_at, "reason": a.reason}
            for a in audits
        ],
    }


@router.get("/batches/{batch_id}/trace", summary="批次全生命周期追溯")
def batch_trace(batch_id: int, db: Session = Depends(get_db)):
    b = db.get(Batch, batch_id)
    if b is None:
        raise HTTPException(404, "批次不存在")
    logs = db.execute(select(StockLog).where(StockLog.batch_id == batch_id)
                      .order_by(StockLog.id)).scalars().all()
    values = db.execute(select(BatchValue).where(BatchValue.batch_id == batch_id)
                        .order_by(BatchValue.id)).scalars().all()
    certs = db.execute(select(Certificate).where(Certificate.batch_id == batch_id)
                       .order_by(Certificate.id)).scalars().all()
    containers = db.execute(select(Container).where(Container.batch_id == batch_id)
                            .order_by(Container.id)).scalars().all()
    stock = db.execute(select(Stock).where(Stock.batch_id == batch_id)).scalar_one_or_none()
    audits = db.execute(select(AuditLog).where(AuditLog.target_type == "batch",
                                               AuditLog.target_id == batch_id)
                        .order_by(AuditLog.id)).scalars().all()
    return {
        "batch": {"id": b.id, "batch_no": b.batch_no, "material_id": b.material_id,
                  "certification_date": b.certification_date, "expiry_date": b.expiry_date,
                  "status": b.status, "verification_status": b.verification_status},
        "stock": None if stock is None else {
            "quantity": stock.quantity, "quantity_status": stock.quantity_status,
            "tracking_mode": stock.tracking_mode, "location": stock.location},
        "values": [
            {"id": v.id, "component": v.component, "standard_value": str(v.standard_value),
             "value_unit": v.value_unit, "uncertainty": str(v.uncertainty) if v.uncertainty is not None else None,
             "uncertainty_type": v.uncertainty_type, "coverage_factor": v.coverage_factor,
             "wavelength": v.wavelength, "temperature": v.temperature,
             "condition_note": v.condition_note}
            for v in values
        ],
        "certificates": [{"id": c.id, "file_path": c.file_path, "issued_by": c.issued_by,
                           "issued_date": c.issued_date, "is_current": c.is_current} for c in certs],
        "containers": [{"id": c.id, "container_code": c.container_code,
                        "remaining_quantity": str(c.remaining_quantity),
                        "quantity_unit": c.quantity_unit, "status": c.status,
                        "opened_at": c.opened_at, "opened_expiry_date": c.opened_expiry_date}
                       for c in containers],
        "stock_logs": [
            {"id": l.id, "change_type": CHANGE_TYPE_NAME.get(l.change_type, l.change_type),
             "quantity": str(l.quantity), "quantity_unit": l.quantity_unit,
             "before_quantity": str(l.before_quantity) if l.before_quantity is not None else None,
             "after_quantity": str(l.after_quantity) if l.after_quantity is not None else None,
             "handled_by": l.handled_by, "reason": l.reason, "task": l.task,
             "request_id": l.request_id, "created_at": l.created_at}
            for l in logs
        ],
        "audit": [{"id": a.id, "action": a.action, "username": a.username_snapshot,
                   "created_at": a.created_at, "reason": a.reason} for a in audits],
    }
