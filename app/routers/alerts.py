"""预警接口（F3/F4）：效期/库存/设备证书 + 统一汇总 + 每日检查 + 生命周期管理"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, get_current_user, require_roles
from ..clock import today
from ..database import get_db
from ..models import (AlertEvent, Batch, Device, Material, Stock)
from ..schemas import (AlertEventOut, DeviceCertAlert, ExpiryAlert, StockAlert)
from ..services.alerts import (get_alert_config, run_alert_check,
                               run_scheduled_check, save_alert_config)

router = APIRouter(prefix="/api/alerts", tags=["预警"])

admin_only = require_roles(ROLE_ADMIN)


class AlertConfigBody(BaseModel):
    expiry_warning_days: list[int] = [7, 30, 60, 90]
    default_days: int = 90
    device_cert_days: int = 90
    projected_stock_days: int = 30


# ---------------------------------------------------------------- 原有计算式接口（保持兼容并完善）
@router.get("/expiry", summary="批次效期预警（默认90天内到期，含已过期）",
            response_model=list[ExpiryAlert])
def expiry_alerts(
    days: int = Query(90, ge=1, le=3650, description="预警窗口天数"),
    db: Session = Depends(get_db),
):
    on = today()
    rows = db.execute(
        select(Batch, Material.code, Material.name, Stock.quantity, Stock.location,
               Stock.quantity_status, Material.status)
        .join(Material, Batch.material_id == Material.id)
        .join(Stock, Stock.batch_id == Batch.id)
        .where(Batch.expiry_date.is_not(None), Batch.status == 1, Material.status == 1)
        .order_by(Batch.expiry_date)
    ).all()
    out = []
    for b, code, name, qty, loc, qs, mstatus in rows:
        d = (b.expiry_date - on).days
        if d <= days:
            out.append(ExpiryAlert(
                batch_id=b.id, material_code=code, material_name=name,
                batch_no=b.batch_no, expiry_date=b.expiry_date,
                days_to_expiry=d, quantity=qty, location=loc,
                verification_status=b.verification_status, quantity_status=qs))
    return out


@router.get("/stock", summary="库存下限预警（仅已盘点确认的有效库存参与；待盘点不误报）",
            response_model=list[StockAlert])
def stock_alerts(db: Session = Depends(get_db)):
    on = today()
    rows = db.execute(
        select(Stock, Batch.batch_no, Batch.status, Batch.expiry_date, Material.code, Material.name)
        .join(Batch, Stock.batch_id == Batch.id)
        .join(Material, Batch.material_id == Material.id)
        .where(Stock.quantity_status == "confirmed", Batch.status == 1, Material.status == 1)
        .order_by(Stock.id)
    ).all()
    out = []
    for s, batch_no, b_status, expiry, code, name in rows:
        if expiry is not None and expiry < on:
            continue  # 过期批次不参与“低库存”有效库存口径
        if s.min_quantity is not None and s.quantity <= s.min_quantity:
            out.append(StockAlert(stock_id=s.id, batch_id=s.batch_id, material_name=name,
                                  material_code=code, batch_no=batch_no,
                                  quantity=s.quantity, min_quantity=s.min_quantity,
                                  location=s.location, quantity_status=s.quantity_status))
    return out


@router.get("/device-cert", summary="仪器考核证书效期预警（考核证书不等于校准有效期）",
            response_model=list[DeviceCertAlert])
def device_cert_alerts(
    days: int = Query(90, ge=1, le=3650, description="预警窗口天数"),
    db: Session = Depends(get_db),
):
    on = today()
    rows = db.execute(
        select(Device).where(Device.cert_valid_to.is_not(None), Device.status == 1)
    ).scalars().all()
    return [
        DeviceCertAlert(device_id=d.id, name=d.name, asset_no=d.asset_no,
                        cert_valid_to=d.cert_valid_to,
                        days_left=(d.cert_valid_to - on).days)
        for d in rows if (d.cert_valid_to - on).days <= days
    ]


# ---------------------------------------------------------------- 持久化预警事件
@router.get("", summary="预警事件列表（去重/生命周期）", response_model=list[AlertEventOut])
def list_alert_events(
    status: str = Query("open", description="open/resolved/all"),
    alert_type: str = Query("", description="按类型过滤"),
    severity: str = Query("", description="info/warning/critical"),
    limit: int = Query(200, le=1000),
    db: Session = Depends(get_db),
):
    q = select(AlertEvent)
    if status and status != "all":
        q = q.where(AlertEvent.status == status)
    if alert_type:
        q = q.where(AlertEvent.alert_type == alert_type)
    if severity:
        q = q.where(AlertEvent.severity == severity)
    return db.execute(q.order_by(AlertEvent.last_seen_at.desc()).limit(limit)).scalars().all()


@router.get("/summary", summary="预警统一汇总（按类型/级别计数 + 打开数量）")
def alert_summary(db: Session = Depends(get_db)):
    type_rows = db.execute(
        select(AlertEvent.alert_type, func.count(AlertEvent.id))
        .where(AlertEvent.status == "open").group_by(AlertEvent.alert_type)
    ).all()
    sev_rows = db.execute(
        select(AlertEvent.severity, func.count(AlertEvent.id))
        .where(AlertEvent.status == "open").group_by(AlertEvent.severity)
    ).all()
    total = sum(n for _, n in sev_rows)
    return {
        "open_count": total,
        "by_type": {t: n for t, n in type_rows},
        "by_severity": {s: n for s, n in sev_rows},
        "last_run": None,
        "config": get_alert_config(db),
    }


@router.get("/overview", summary="预警总览（给前端/Agent 直接展示的聚合视图）")
def alert_overview(db: Session = Depends(get_db)):
    summary = alert_summary(db)
    open_rows = db.execute(
        select(AlertEvent).where(AlertEvent.status == "open")
        .order_by(AlertEvent.severity.desc(), AlertEvent.last_seen_at.desc()).limit(50)
    ).scalars().all()
    critical = [a for a in open_rows if a.severity == "critical"]
    warning = [a for a in open_rows if a.severity == "warning"]
    return {
        "summary": summary,
        "top_critical": [AlertEventOut.model_validate(a).model_dump(mode="json") for a in critical[:10]],
        "top_warnings": [AlertEventOut.model_validate(a).model_dump(mode="json") for a in warning[:20]],
        "suggestion": "优先处理 critical（已过期/证书过期），再按有效期先后处理临期预警；待盘点项请尽快盘点确认",
    }


@router.post("/run", summary="手动触发一次预警检查（管理员）")
def run_now(db: Session = Depends(get_db), user=Depends(admin_only)):
    return {"ok": True, "result": run_alert_check(db)}


@router.post("/{alert_id}/ack", summary="标记已读")
def ack_alert(alert_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    a = db.get(AlertEvent, alert_id)
    if a is None:
        raise HTTPException(404, "预警不存在")
    from ..clock import now
    a.acknowledged_at = a.acknowledged_at or now()
    db.commit()
    return {"ok": True, "id": alert_id}


@router.post("/{alert_id}/resolve", summary="标记已处理并解除（管理员）")
def resolve_alert(alert_id: int, db: Session = Depends(get_db), user=Depends(admin_only)):
    a = db.get(AlertEvent, alert_id)
    if a is None:
        raise HTTPException(404, "预警不存在")
    from ..clock import now
    a.status = "resolved"
    a.active_key = None
    a.resolved_at = a.resolved_at or now()
    a.handled_at = now()
    a.handled_by = user.actor_name
    db.commit()
    return {"ok": True, "id": alert_id}


@router.get("/config", summary="读取预警配置")
def read_config(db: Session = Depends(get_db)):
    return get_alert_config(db)


@router.put("/config", summary="更新预警配置（管理员：预警天数/设备证书窗口/断供窗口）")
def update_config(body: AlertConfigBody, db: Session = Depends(get_db),
                  user=Depends(admin_only)):
    cfg = save_alert_config(db, body.model_dump(), user.actor_name)
    return {"ok": True, "config": cfg}
