"""库存接口（F2）：查询/入库/领用/实际用量扣减/盘点/报废/调整（事务+幂等+审计）"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, ROLE_OPERATOR, require_roles
from ..clock import today
from ..database import get_db
from ..models import Batch, Material, Stock, StockLog
from ..schemas import (ConvertToContainersBody, StockAdjustCreate,
                       StockCheckCreate, StockChangeResult, StockConsumeCreate,
                       StockInCreate, StockLogView, StockOutCreate,
                       StockScrapCreate, StockView)
from ..services import inventory

router = APIRouter(prefix="/api/stock", tags=["库存"])

operator_only = require_roles(ROLE_OPERATOR)
admin_only = require_roles(ROLE_ADMIN)

CHANGE_TYPE_NAME = inventory.CHANGE_TYPE_NAME


@router.get("", summary="库存列表（批次维度，含效期天数与核验/盘点状态）",
            response_model=list[StockView])
def list_stock(keyword: str = Query("", description="按编号/名称搜索"),
               db: Session = Depends(get_db)):
    q = (
        select(Stock, Batch.batch_no, Batch.expiry_date, Batch.status,
               Batch.verification_status, Material.id, Material.code, Material.name,
               Material.status)
        .join(Batch, Stock.batch_id == Batch.id)
        .join(Material, Batch.material_id == Material.id)
    )
    if keyword:
        q = q.filter(Material.name.like(f"%{keyword}%")
                     | (Material.code.like(f"%{keyword}%")))
    rows = db.execute(q.order_by(Stock.id)).all()
    on = today()
    return [
        StockView(
            stock_id=s.id, batch_id=s.batch_id, batch_no=batch_no,
            material_id=mat_id, material_code=code, material_name=name,
            quantity=s.quantity, min_quantity=s.min_quantity,
            location=s.location, expiry_date=expiry,
            days_to_expiry=None if expiry is None else (expiry - on).days,
            batch_status=b_status, material_status=mat_status,
            verification_status=b_verify, quantity_status=s.quantity_status,
            tracking_mode=s.tracking_mode,
        )
        for s, batch_no, expiry, b_status, b_verify, mat_id, code, name, mat_status in rows
    ]


@router.post("/in", summary="入库（幂等 request_id 可选；验证物质/批次状态）",
             response_model=StockChangeResult)
def stock_in(body: StockInCreate, db: Session = Depends(get_db),
             user=Depends(operator_only)):
    return inventory.stock_in(db, body, user)


@router.post("/out", summary="领用/出库（整瓶；过期/停用/未核验/待盘点禁止出库；幂等）",
             response_model=StockChangeResult)
def stock_out(body: StockOutCreate, db: Session = Depends(get_db),
              user=Depends(operator_only)):
    return inventory.stock_out(db, body, user)


@router.post("/consume", summary="实际用量扣减（container 模式按 mL/g/mg 扣减；bottle 模式同整瓶领用）",
             response_model=StockChangeResult)
def stock_consume(body: StockConsumeCreate, db: Session = Depends(get_db),
                  user=Depends(operator_only)):
    return inventory.consume(db, body, user)


@router.post("/check", summary="盘点确认（批次整瓶或容器余量；原因必填，记录流水）",
             response_model=StockChangeResult)
def stock_check(body: StockCheckCreate, db: Session = Depends(get_db),
                user=Depends(admin_only)):
    return inventory.stock_check(db, body, user)


@router.post("/scrap", summary="报废（原因必填，记录流水）", response_model=StockChangeResult)
def stock_scrap(body: StockScrapCreate, db: Session = Depends(get_db),
                user=Depends(admin_only)):
    return inventory.scrap(db, body, user)


@router.post("/adjust", summary="库存调整（管理员；原因必填，记录流水）",
             response_model=StockChangeResult)
def stock_adjust(body: StockAdjustCreate, db: Session = Depends(get_db),
                 user=Depends(admin_only)):
    return inventory.adjust(db, body, user)


@router.post("/convert-to-containers", summary="整瓶库存迁移为容器明细管理（管理员；可指定每瓶容量与单位）")
def convert_to_containers(
    body: ConvertToContainersBody | None = None,
    batch_id: int | None = Query(None, description="【兼容旧参数】批次id"),
    reason: str | None = Query(None, min_length=1, description="【兼容旧参数】迁移原因（必填）"),
    capacity_per_container: str | None = Query(None, description="【兼容旧参数】每瓶容量"),
    quantity_unit: str = Query("瓶", description="【兼容旧参数】容量单位"),
    db: Session = Depends(get_db), user=Depends(admin_only),
):
    from decimal import Decimal
    if body is not None:
        bid, reason_text = body.batch_id, body.reason
        cap = body.capacity_per_container
        unit = body.quantity_unit
    else:
        if batch_id is None or not reason:
            raise HTTPException(400, "请提供 batch_id 与 reason（可使用 JSON body 或旧查询参数）")
        bid, reason_text = batch_id, reason
        cap = Decimal(capacity_per_container) if capacity_per_container else None
        unit = quantity_unit
    return inventory.convert_to_containers(db, bid, user, reason_text, capacity=cap, unit=unit)


@router.post("/threshold", summary="维护批次库存下限（管理员）")
def set_threshold(
    batch_id: int = Query(..., description="批次id"),
    min_quantity: int = Query(..., ge=0, description="库存下限（瓶）"),
    db: Session = Depends(get_db), user=Depends(admin_only),
):
    from pydantic import BaseModel
    inventory.set_threshold(db, batch_id, min_quantity, user)
    return {"ok": True, "batch_id": batch_id, "min_quantity": min_quantity}


@router.get("/logs", summary="出入库流水（append-only，普通接口不可修改删除）",
            response_model=list[StockLogView])
def stock_logs(batch_id: int = Query(0, description="按批次过滤，0=全部"),
               limit: int = Query(100, le=500),
               db: Session = Depends(get_db)):
    q = (
        select(StockLog, Material.name, Batch.batch_no)
        .join(Batch, StockLog.batch_id == Batch.id)
        .join(Material, Batch.material_id == Material.id)
    )
    if batch_id:
        q = q.where(StockLog.batch_id == batch_id)
    rows = db.execute(q.order_by(StockLog.id.desc()).limit(limit)).all()
    return [
        StockLogView(
            id=log.id, batch_id=log.batch_id, container_id=log.container_id,
            change_type=log.change_type,
            change_type_name=CHANGE_TYPE_NAME.get(log.change_type, "?"),
            quantity=log.quantity, quantity_unit=log.quantity_unit,
            before_quantity=log.before_quantity, after_quantity=log.after_quantity,
            operator=log.operator, handled_by=log.handled_by,
            purpose=log.purpose, reason=log.reason, task=log.task,
            data_source=log.data_source, created_at=log.created_at,
            material_name=name, batch_no=batch_no,
        )
        for log, name, batch_no in rows
    ]
