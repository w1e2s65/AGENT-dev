# -*- coding: utf-8 -*-
"""包装/单位换算关系接口（V2.4）

配置“1 from_unit = factor to_unit”，供库存/采购/任务统计跨包装换算使用。
- 查询：登录即可；新增/修改/删除：管理员。
- 物质级（material_id 非空）优先于全局（material_id 为空）。
- 全部写操作写 audit_log。
"""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, require_roles
from ..database import get_db
from ..models import Material, UnitConversion
from ..schemas import (UnitConversionCreate, UnitConversionOut,
                       UnitConversionUpdate)
from ..services.audit import record_audit
from ..services.units import normalize_unit

router = APIRouter(prefix="/api/unit-conversions", tags=["单位换算"])

admin_only = require_roles(ROLE_ADMIN)


def _dup_filter(material_id):
    return (UnitConversion.material_id.is_(None) if material_id is None
            else UnitConversion.material_id == material_id)


@router.get("", summary="包装/单位换算关系列表", response_model=list[UnitConversionOut])
def list_conversions(material_id: int = Query(0, description="按物质过滤；0=全部"),
                     from_unit: str = Query("", description="按源单位过滤"),
                     to_unit: str = Query("", description="按目标单位过滤"),
                     db: Session = Depends(get_db)):
    q = select(UnitConversion)
    if material_id:
        q = q.where(UnitConversion.material_id == material_id)
    if from_unit:
        q = q.where(UnitConversion.from_unit == from_unit.strip())
    if to_unit:
        q = q.where(UnitConversion.to_unit == to_unit.strip())
    return db.execute(q.order_by(UnitConversion.id)).scalars().all()


@router.post("", summary="新增换算关系（管理员）", response_model=UnitConversionOut,
             status_code=201)
def create_conversion(body: UnitConversionCreate, db: Session = Depends(get_db),
                      user=Depends(admin_only)):
    fu, tu = normalize_unit(body.from_unit), normalize_unit(body.to_unit)
    if not fu or not tu:
        raise HTTPException(400, "单位不能为空或无法识别")
    if fu == tu:
        raise HTTPException(400, "源单位与目标单位不能相同")
    if body.factor is None or Decimal(body.factor) <= 0:
        raise HTTPException(400, "换算因子必须大于 0")
    if body.material_id is not None and db.get(Material, body.material_id) is None:
        raise HTTPException(404, f"物质不存在：id={body.material_id}")
    exist = db.execute(select(UnitConversion).where(
        _dup_filter(body.material_id),
        UnitConversion.from_unit == fu,
        UnitConversion.to_unit == tu)).scalar_one_or_none()
    if exist is not None:
        raise HTTPException(409, f"换算关系已存在（id={exist.id}），请直接修改或删除")
    row = UnitConversion(material_id=body.material_id, from_unit=fu, to_unit=tu,
                         factor=Decimal(str(body.factor)), source=body.source or "manual",
                         updated_by=user.actor_name)
    db.add(row)
    db.flush()
    record_audit(db, user, "unit_conversion_create", "unit_conversion", row.id,
                 None, {"material_id": row.material_id, "from_unit": fu,
                        "to_unit": tu, "factor": str(row.factor), "source": row.source})
    db.commit()
    return row


@router.put("/{conv_id}", summary="修改换算因子（管理员）",
            response_model=UnitConversionOut)
def update_conversion(conv_id: int, body: UnitConversionUpdate,
                      db: Session = Depends(get_db), user=Depends(admin_only)):
    row = db.get(UnitConversion, conv_id)
    if row is None:
        raise HTTPException(404, "换算关系不存在")
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(400, "没有需要修改的字段")
    if "factor" in changes and (changes["factor"] is None or Decimal(changes["factor"]) <= 0):
        raise HTTPException(400, "换算因子必须大于 0")
    before = {k: str(getattr(row, k)) for k in changes}
    for k, v in changes.items():
        setattr(row, k, v)
    row.updated_by = user.actor_name
    record_audit(db, user, "unit_conversion_update", "unit_conversion", conv_id,
                 before, {k: str(changes[k]) for k in changes})
    db.commit()
    return row


@router.delete("/{conv_id}", summary="删除换算关系（管理员）")
def delete_conversion(conv_id: int, db: Session = Depends(get_db),
                      user=Depends(admin_only)):
    row = db.get(UnitConversion, conv_id)
    if row is None:
        raise HTTPException(404, "换算关系不存在")
    before = {"material_id": row.material_id, "from_unit": row.from_unit,
              "to_unit": row.to_unit, "factor": str(row.factor),
              "source": row.source}
    db.delete(row)
    record_audit(db, user, "unit_conversion_delete", "unit_conversion", conv_id,
                 before, None)
    db.commit()
    return {"ok": True, "deleted_id": conv_id}
