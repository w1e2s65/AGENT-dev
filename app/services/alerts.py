"""预警服务（F3/F4）：生成/去重/生命周期管理 + 每日自动检查。

- 支持：已过期、7/30/60/90 天到期、开瓶后即将失效、批次低库存、物质级低库存、
  单瓶低余量、已耗尽、待盘点、预计断供、设备考核证书临期/过期、设备校准临期/过期。
- 预警天数可配置（system_setting）。
- 去重：打开状态的预警用 active_key 唯一约束；风险解除→自动 resolve（active_key 置 NULL）；
  风险再次发生→重新生成新预警。记录首次发现时间/最后发现时间/已读/处理状态。
- 多进程部署：每日检查用 MySQL GET_LOCK 全局锁，避免重复调度。
"""
import json
import time
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..clock import now, today
from ..database import SessionLocal
from ..demo import include_demo_data
from ..models import (USABLE_VERIFY_STATUSES, AlertEvent, Batch, Container,
                      Device, Material, Stock, StockLog, SystemSetting)

DEFAULT_EXPIRY_WARNING_DAYS = [7, 30, 60, 90]
DEFAULT_DEVICE_CERT_DAYS = 90
DEFAULT_PROJECTED_DAYS = 30

ALERT_CONFIG_KEY = "alert_config"


def get_alert_config(db: Session) -> dict:
    row = db.execute(
        select(SystemSetting).where(SystemSetting.key == ALERT_CONFIG_KEY)
    ).scalar_one_or_none()
    if row is None:
        return {
            "expiry_warning_days": DEFAULT_EXPIRY_WARNING_DAYS,
            "default_days": 90,
            "device_cert_days": DEFAULT_DEVICE_CERT_DAYS,
            "projected_stock_days": DEFAULT_PROJECTED_DAYS,
        }
    value = row.value or {}
    return {
        "expiry_warning_days": value.get("expiry_warning_days", DEFAULT_EXPIRY_WARNING_DAYS),
        "default_days": int(value.get("default_days", 90)),
        "device_cert_days": int(value.get("device_cert_days", DEFAULT_DEVICE_CERT_DAYS)),
        "projected_stock_days": int(value.get("projected_stock_days", DEFAULT_PROJECTED_DAYS)),
    }


def save_alert_config(db: Session, cfg: dict, actor: str) -> dict:
    cfg = {
        "expiry_warning_days": [int(x) for x in cfg.get("expiry_warning_days", DEFAULT_EXPIRY_WARNING_DAYS)],
        "default_days": int(cfg.get("default_days", 90)),
        "device_cert_days": int(cfg.get("device_cert_days", DEFAULT_DEVICE_CERT_DAYS)),
        "projected_stock_days": int(cfg.get("projected_stock_days", DEFAULT_PROJECTED_DAYS)),
    }
    row = db.execute(
        select(SystemSetting).where(SystemSetting.key == ALERT_CONFIG_KEY)
    ).scalar_one_or_none()
    if row is None:
        row = SystemSetting(key=ALERT_CONFIG_KEY, value=cfg,
                            description="预警配置：到期窗口/设备证书窗口/预计断供窗口")
        db.add(row)
    else:
        row.value = cfg
    row.updated_by = actor
    db.commit()
    return cfg


def _upsert_alert(db: Session, *, alert_type: str, target_type: str, target_id: int,
                  dedupe_key: str, severity: str, title: str, message: str,
                  payload: dict | None, on: datetime) -> None:
    active_key = f"{alert_type}:{target_type}:{target_id}:{dedupe_key}"
    exist = db.execute(
        select(AlertEvent).where(AlertEvent.active_key == active_key)
    ).scalar_one_or_none()
    if exist is not None:
        exist.last_seen_at = on
        exist.severity = severity
        exist.message = message
        exist.payload = payload
        return
    db.add(AlertEvent(
        alert_type=alert_type, severity=severity, target_type=target_type,
        target_id=target_id, dedupe_key=dedupe_key, active_key=active_key,
        status="open", title=title, message=message, payload=payload,
        first_seen_at=on, last_seen_at=on, created_at=on, updated_at=on,
    ))


def _resolve_stale(db: Session, alert_types: list[str], seen_keys: set[str], on: datetime) -> int:
    """解除本轮未再次出现的同类预警（风险解除自动关闭）"""
    if not seen_keys:
        return 0
    rows = db.execute(
        select(AlertEvent).where(
            AlertEvent.status == "open", AlertEvent.alert_type.in_(alert_types)
        )
    ).scalars().all()
    n = 0
    for ev in rows:
        key = f"{ev.alert_type}:{ev.target_type}:{ev.target_id}:{ev.dedupe_key}"
        if key not in seen_keys:
            ev.status = "resolved"
            ev.active_key = None
            ev.resolved_at = on
            ev.updated_at = on
            n += 1
    return n


def run_alert_check(db: Session, on_date: date | None = None) -> dict:
    """执行一次完整预警检查。返回各类预警计数。"""
    on_date = on_date or today()
    on = datetime.combine(on_date, datetime.min.time()) if isinstance(on_date, date) else (on_date or now())
    cfg = get_alert_config(db)
    windows = cfg["expiry_warning_days"]
    max_window = max(windows) if windows else cfg["default_days"]
    counts: dict[str, int] = {}
    seen: dict[str, set[str]] = {}
    all_types: list[str] = []

    def emit(alert_type: str, target_type: str, target_id: int, dedupe_key: str,
             severity: str, title: str, message: str, payload: dict | None = None):
        _upsert_alert(db, alert_type=alert_type, target_type=target_type,
                      target_id=target_id, dedupe_key=dedupe_key, severity=severity,
                      title=title, message=message, payload=payload, on=on)
        seen.setdefault(alert_type, set()).add(f"{alert_type}:{target_type}:{target_id}:{dedupe_key}")
        counts[alert_type] = counts.get(alert_type, 0) + 1
        if alert_type not in all_types:
            all_types.append(alert_type)

    # ---- 1. 批次效期（含已过期、分档临期、开瓶临期）----
    rows = db.execute(
        select(Batch, Material, Stock).join(Material, Batch.material_id == Material.id)
        .join(Stock, Stock.batch_id == Batch.id)
        .where(Batch.status == 1, Batch.expiry_date.is_not(None))
    ).all()
    for b, m, s in rows:
        days = (b.expiry_date - on_date).days
        if days < 0:
            emit("expired", "batch", b.id, "expired", "critical",
                 f"批次 {b.batch_no} 已过期",
                 f"{m.name}（{m.code or '无编号'}）批次 {b.batch_no} 已于 {b.expiry_date} 过期（{abs(days)} 天前）",
                 {"batch_id": b.id, "expiry_date": str(b.expiry_date), "days": days})
        else:
            for w in windows:
                if days <= w:
                    emit(f"expiring_{w}", "batch", b.id, f"expiring_{w}", "warning" if days <= 30 else "info",
                         f"批次 {b.batch_no} {w} 天内到期",
                         f"{m.name} 批次 {b.batch_no} 将于 {b.expiry_date} 到期（剩余 {days} 天）",
                         {"batch_id": b.id, "expiry_date": str(b.expiry_date), "days": days, "window": w})

    # ---- 2. 开瓶后即将失效 ----
    containers = db.execute(
        select(Container, Batch, Material)
        .join(Batch, Container.batch_id == Batch.id)
        .join(Material, Batch.material_id == Material.id)
        .where(Container.status == 2, Container.opened_expiry_date.is_not(None))
    ).all()
    for c, b, m in containers:
        # 实际使用截止 = min(批次有效期, 开瓶有效期)；仅当开瓶有效期是绑定约束时才发开瓶预警
        if b.expiry_date is not None and c.opened_expiry_date > b.expiry_date:
            continue  # 批次有效期更早，批次效期预警已覆盖
        days = (c.opened_expiry_date - on_date).days
        if days < 0:
            emit("opened_expiring", "container", c.id, "expired", "critical",
                 f"容器 {c.container_code} 开瓶后已失效",
                 f"{m.name} 容器 {c.container_code} 开瓶有效期已于 {c.opened_expiry_date} 失效",
                 {"container_id": c.id, "opened_expiry_date": str(c.opened_expiry_date)})
        elif days <= max_window:
            emit("opened_expiring", "container", c.id, f"d{days}", "warning",
                 f"容器 {c.container_code} 开瓶后即将失效",
                 f"{m.name} 容器 {c.container_code} 开瓶有效期至 {c.opened_expiry_date}（剩余 {days} 天）",
                 {"container_id": c.id, "opened_expiry_date": str(c.opened_expiry_date), "days": days})

    # ---- 3. 库存类预警（仅统计已盘点确认、在用、未过期的有效库存）----
    stock_rows = db.execute(
        select(Stock, Batch, Material)
        .join(Batch, Stock.batch_id == Batch.id)
        .join(Material, Batch.material_id == Material.id)
        .where(Batch.status == 1, Material.status == 1)
    ).all()
    material_qty: dict[int, int] = {}
    for s, b, m in stock_rows:
        expired = b.expiry_date is not None and b.expiry_date < on_date
        usable = (not expired and (b.verification_status or "") in USABLE_VERIFY_STATUSES
                  and (m.verification_status or "") in USABLE_VERIFY_STATUSES)
        if s.tracking_mode == "bottle":
            if s.quantity_status != "confirmed":
                emit("pending_count", "batch", b.id, "pending", "info",
                     f"批次 {b.batch_no} 待盘点",
                     f"{m.name} 批次 {b.batch_no} 尚未盘点确认，实际库存未知（不能按 0 参与采购预测）",
                     {"batch_id": b.id})
                continue
            if usable:
                material_qty[m.id] = material_qty.get(m.id, 0) + s.quantity
            if s.quantity == 0:
                emit("exhausted", "batch", b.id, "zero", "warning" if usable else "info",
                     f"批次 {b.batch_no} 已耗尽",
                     f"{m.name} 批次 {b.batch_no} 已盘点确认为 0",
                     {"batch_id": b.id})
            elif usable and s.min_quantity is not None and 0 < s.quantity <= s.min_quantity:
                emit("low_stock_batch", "batch", b.id, "low", "warning",
                     f"批次 {b.batch_no} 库存偏低",
                     f"{m.name} 批次 {b.batch_no} 现存 {s.quantity}（下限 {s.min_quantity}）",
                     {"batch_id": b.id, "quantity": str(s.quantity), "min_quantity": str(s.min_quantity)})
        else:  # container 模式：容器级检查
            cs = db.execute(select(Container).where(Container.batch_id == b.id)).scalars().all()
            # 有效库存只统计“已盘点确认”的容器；待盘点容器另发 pending 预警，不计入有效库存
            active_confirmed = [c for c in cs if c.status in (1, 2) and c.quantity_status == "confirmed"]
            if usable:
                material_qty[m.id] = material_qty.get(m.id, 0) + len(active_confirmed)
            for c in cs:
                if c.quantity_status != "confirmed" and c.status != 4:
                    emit("pending_count", "container", c.id, "pending", "info",
                         f"容器 {c.container_code} 待盘点",
                         f"{m.name} 容器 {c.container_code} 尚未盘点确认",
                         {"container_id": c.id})
                    continue
                if c.status in (1, 2) and c.low_quantity is not None and c.remaining_quantity <= c.low_quantity:
                    emit("low_container", "container", c.id, "low", "warning",
                         f"容器 {c.container_code} 余量偏低",
                         f"{m.name} 容器 {c.container_code} 剩余 {c.remaining_quantity}{c.quantity_unit}"
                         f"（低余量阈值 {c.low_quantity}）",
                         {"container_id": c.id, "remaining": str(c.remaining_quantity)})
                if c.status == 3:
                    emit("exhausted", "container", c.id, "zero", "info",
                         f"容器 {c.container_code} 已耗尽",
                         f"{m.name} 容器 {c.container_code} 已耗尽",
                         {"container_id": c.id})

    # ---- 4. 物质级低库存（下限已配置时）----
    mats = db.execute(select(Material).where(Material.status == 1,
                                             Material.min_stock_quantity.is_not(None))).scalars().all()
    for m in mats:
        qty = material_qty.get(m.id, 0)
        if qty <= int(m.min_stock_quantity):
            emit("low_stock_material", "material", m.id, "low", "warning",
                 f"物质「{m.name}」有效库存偏低",
                 f"{m.name}（{m.code or '无编号'}）有效库存 {qty}{m.min_stock_unit or '瓶'}，低于下限 {m.min_stock_quantity}",
                 {"material_id": m.id, "quantity": qty, "min": str(m.min_stock_quantity)})

    # ---- 5. 预计断供（有可靠消耗历史时；真实库排除演示数据，演示库包含自身 demo 数据）----
    horizon = cfg["projected_stock_days"]
    start = on_date - timedelta(days=180)
    src_cond = StockLog.data_source.in_(("operation", "demo")) \
        if include_demo_data(db) else (StockLog.data_source == "operation")
    usage_rows = db.execute(
        select(Batch.material_id, func.coalesce(func.sum(StockLog.quantity), 0))
        .join(Batch, StockLog.batch_id == Batch.id)
        .where(StockLog.change_type == 2, src_cond,
               StockLog.created_at >= datetime.combine(start, datetime.min.time()),
               StockLog.quantity_unit.is_(None) | (StockLog.quantity_unit == "瓶"))
        .group_by(Batch.material_id)
    ).all()
    daily: dict[int, Decimal] = {}
    for mid, total in usage_rows:
        daily[mid] = Decimal(total) / 180
    for m in mats:
        d = daily.get(m.id)
        if d and d > 0:
            stock_qty = material_qty.get(m.id, 0)
            if Decimal(stock_qty) < d * horizon:
                emit("projected_shortage", "material", m.id, "short", "warning",
                     f"物质「{m.name}」预计断供",
                     f"{m.name} 日均消耗 {round(d, 3)}瓶，预计 {horizon} 天需求 {round(d * horizon, 1)}瓶，"
                     f"当前有效库存 {stock_qty}瓶",
                     {"material_id": m.id, "daily": str(d), "stock": stock_qty})

    # ---- 6. 设备证书/校准预警 ----
    devices = db.execute(select(Device).where(Device.status == 1)).scalars().all()
    dev_days = cfg["device_cert_days"]
    for d in devices:
        if d.cert_valid_to is not None:
            days = (d.cert_valid_to - on_date).days
            if days < 0:
                emit("device_cert_expired", "device", d.id, "expired", "critical",
                     f"设备「{d.name}」考核证书已过期",
                     f"{d.name} 计量标准考核证书已于 {d.cert_valid_to} 过期（{abs(days)} 天前）",
                     {"device_id": d.id})
            elif days <= dev_days:
                emit("device_cert_expiring", "device", d.id, "soon", "warning",
                     f"设备「{d.name}」考核证书临期",
                     f"{d.name} 考核证书 {d.cert_valid_to} 到期（剩余 {days} 天）",
                     {"device_id": d.id, "days": days})
        if d.next_verification_date is not None:
            days = (d.next_verification_date - on_date).days
            if days < 0:
                emit("device_calibration_expired", "device", d.id, "expired", "critical",
                     f"设备「{d.name}」校准/检定已过期",
                     f"{d.name} 校准/检定已于 {d.next_verification_date} 过期（{abs(days)} 天前）",
                     {"device_id": d.id})
            elif days <= dev_days:
                emit("device_calibration_expiring", "device", d.id, "soon", "warning",
                     f"设备「{d.name}」校准/检定临期",
                     f"{d.name} 校准/检定 {d.next_verification_date} 到期（剩余 {days} 天）",
                     {"device_id": d.id, "days": days})

    # ---- 7. 解除本轮未再出现的预警 ----
    resolved = _resolve_stale(db, all_types, set().union(*seen.values()) if seen else set(), on)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # 并发去重冲突时重跑一次（幂等）
        return run_alert_check(db, on_date)
    counts["resolved"] = resolved
    _record_last_run(db, on)
    return counts


def _record_last_run(db: Session, on: datetime) -> None:
    row = db.execute(
        select(SystemSetting).where(SystemSetting.key == "alert_last_run")
    ).scalar_one_or_none()
    if row is None:
        db.add(SystemSetting(key="alert_last_run", value={"at": str(on)},
                             description="最近一次预警检查时间"))
    else:
        row.value = {"at": str(on)}
    db.commit()


# ---------------------------------------------------------------- 调度（多进程防重）
LOCK_NAME = "stdmaterial_alert_check"


def run_scheduled_check(force: bool = False) -> dict:
    """带全局锁的单次检查；返回 skipped 表示其他进程正在执行。"""
    db = SessionLocal()
    try:
        got = db.execute(text(f"SELECT GET_LOCK('{LOCK_NAME}', 1)")).scalar()
        if got != 1:
            return {"skipped": True, "reason": "另一进程正在执行预警检查"}
        try:
            return run_alert_check(db)
        finally:
            db.execute(text(f"SELECT RELEASE_LOCK('{LOCK_NAME}')"))
    finally:
        db.close()
