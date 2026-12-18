"""采购建议接口（F5）：基于真实消耗的透明算法 + 在途采购登记"""
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, require_roles
from ..clock import today
from ..database import get_db
from ..models import Material, PurchaseInTransit
from ..schemas import PurchaseSuggestion
from ..services.audit import record_audit
from ..services.purchase import purchase_suggestions

router = APIRouter(prefix="/api/purchase", tags=["采购建议"])

admin_only = require_roles(ROLE_ADMIN)


@router.get("/suggestions", summary="采购量建议（按物质逐条给出算法过程，可解释）",
            response_model=list[PurchaseSuggestion])
def suggestions(
    months: int = Query(0, ge=0, le=36, description="【兼容旧参数】统计窗口（月），>0 时优先使用"),
    window_days: int = Query(180, ge=7, le=1095, description="统计窗口（天）"),
    lead_months: int = Query(0, ge=0, le=12, description="【兼容旧参数】采购提前期（月），>0 时优先使用"),
    lead_days: int = Query(90, ge=1, le=365, description="采购提前期（天）"),
    safety_days: int = Query(30, ge=0, le=365, description="安全库存天数"),
    material_id: int = Query(0, description="按物质过滤，0=全部"),
    db: Session = Depends(get_db),
):
    if months > 0:
        window_days = months * 30
    if lead_months > 0:
        lead_days = lead_months * 30
    return purchase_suggestions(db, window_days=window_days, lead_days=lead_days,
                                safety_days=safety_days, material_id=material_id)


class InTransitCreate(BaseModel):
    material_id: int
    quantity: Decimal = Field(..., gt=0)
    quantity_unit: Optional[str] = "瓶"
    expected_date: Optional[date] = None
    supplier: Optional[str] = None
    remark: Optional[str] = None


@router.get("/in-transit", summary="在途采购列表")
def list_in_transit(db: Session = Depends(get_db)):
    rows = db.execute(
        select(PurchaseInTransit, Material.code, Material.name)
        .join(Material, PurchaseInTransit.material_id == Material.id)
        .order_by(PurchaseInTransit.id.desc())
    ).all()
    return [
        {"id": p.id, "material_id": p.material_id, "material_code": code,
         "material_name": name, "quantity": str(p.quantity),
         "quantity_unit": p.quantity_unit, "expected_date": p.expected_date,
         "supplier": p.supplier, "status": p.status, "remark": p.remark,
         "created_at": p.created_at}
        for p, code, name in rows
    ]


@router.post("/in-transit", summary="登记在途采购（如有数据；无数据不影响建议）", status_code=201)
def create_in_transit(body: InTransitCreate, db: Session = Depends(get_db),
                      user=Depends(admin_only)):
    if db.get(Material, body.material_id) is None:
        raise HTTPException(404, "标准物质不存在")
    p = PurchaseInTransit(**body.model_dump())
    db.add(p)
    db.flush()
    record_audit(db, user, "purchase_in_transit_create", "material", body.material_id,
                 None, {"quantity": str(body.quantity), "expected_date": str(body.expected_date)})
    db.commit()
    return {"ok": True, "id": p.id}


@router.post("/in-transit/{row_id}/arrive", summary="在途到货（转为入库请再走入库接口）")
def arrive_in_transit(row_id: int, db: Session = Depends(get_db), user=Depends(admin_only)):
    p = db.get(PurchaseInTransit, row_id)
    if p is None:
        raise HTTPException(404, "在途记录不存在")
    p.status = "arrived"
    record_audit(db, user, "purchase_in_transit_arrive", "material", p.material_id,
                 {"status": "open"}, {"status": "arrived"})
    db.commit()
    return {"ok": True, "id": row_id, "note": "到货后请通过 POST /api/stock/in 或容器登记完成正式入库"}
