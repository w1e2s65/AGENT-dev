"""批次接口（F1）：批次管理 + 批次级定值（batch_value，支持多组分/多波长/多温度）"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, require_roles
from ..database import get_db
from ..models import Batch, BatchValue, Certificate, Material, Stock, StockLog
from ..schemas import (BatchCreate, BatchOut, BatchUpdate, BatchValueCreate,
                       BatchValueOut)
from ..services.audit import record_audit

router = APIRouter(prefix="/api/batches", tags=["批次"])

admin_only = require_roles(ROLE_ADMIN)


@router.get("", summary="批次列表（含物资编号/名称）", response_model=list[BatchOut])
def list_batches(material_id: int = Query(0, description="按物资过滤，0=全部"),
                 keyword: str = Query("", description="按批次号模糊搜索"),
                 db: Session = Depends(get_db)):
    q = (
        select(Batch, Material.code, Material.name)
        .join(Material, Batch.material_id == Material.id)
    )
    if material_id:
        q = q.where(Batch.material_id == material_id)
    if keyword:
        q = q.where(Batch.batch_no.like(f"%{keyword}%"))
    rows = db.execute(q.order_by(Batch.id)).all()
    out = []
    for batch, code, name in rows:
        d = BatchOut.model_validate(batch)
        d.material_code, d.material_name = code, name
        out.append(d)
    return out


@router.get("/{batch_id}/trace", summary="批次全生命周期追溯")
def batch_trace_route(batch_id: int, db: Session = Depends(get_db)):
    from .stats import batch_trace
    return batch_trace(batch_id, db)


@router.get("/{batch_id}/traceability", summary="批次数据来源追溯（原始证书/页码/表格/提取方式）")
def batch_traceability(batch_id: int, db: Session = Depends(get_db)):
    b = db.get(Batch, batch_id)
    if b is None:
        raise HTTPException(404, "批次不存在")
    cert = db.get(Certificate, b.source_certificate_id) if b.source_certificate_id else None
    vals = db.execute(select(BatchValue).where(BatchValue.batch_id == batch_id)
                      .order_by(BatchValue.id)).scalars().all()
    return {
        "batch": {"id": b.id, "batch_no": b.batch_no, "material_id": b.material_id,
                  "certification_date": b.certification_date, "expiry_date": b.expiry_date,
                  "verification_status": b.verification_status, "data_source": b.data_source,
                  "source_certificate_id": b.source_certificate_id,
                  "batch_opening_policy": b.opening_policy,
                  "batch_opening_rule_source": b.opening_rule_source,
                  "batch_storage_condition": b.storage_condition, "batch_usage_note": b.usage_note,
                  "source_type": b.source_type, "verified_by": b.verified_by,
                  "verified_at": b.verified_at},
        "source_certificate": None if cert is None else {
            "id": cert.id, "file_path": cert.file_path, "file_sha256": cert.file_sha256,
            "issued_by": cert.issued_by, "issued_date": cert.issued_date,
            "cert_version": cert.cert_version, "is_current": cert.is_current,
            "verification_status": cert.verification_status},
        "values": [
            {"id": v.id, "component": v.component, "standard_value": str(v.standard_value),
             "value_unit": v.value_unit, "uncertainty": str(v.uncertainty) if v.uncertainty is not None else None,
             "uncertainty_type": v.uncertainty_type, "coverage_factor": v.coverage_factor,
             "wavelength": v.wavelength, "temperature": v.temperature,
             "condition_note": v.condition_note, "source_certificate_id": v.source_certificate_id,
             "source_pdf_page": v.source_pdf_page, "source_page": v.source_page, "source_table": v.source_table,
             "source_field": v.source_field, "source_hash": v.source_hash,
             "extraction_method": v.extraction_method,
             "verification_status": v.verification_status,
             "verified_by": v.verified_by, "verified_at": v.verified_at}
            for v in vals
        ],
    }


@router.post("", summary="新增批次（自动建一条待盘点库存卡）", response_model=BatchOut, status_code=201)
def create_batch(body: BatchCreate, db: Session = Depends(get_db), user=Depends(admin_only)):
    if db.get(Material, body.material_id) is None:
        raise HTTPException(404, "material_id 不存在")
    dup = (
        db.query(Batch)
        .filter(Batch.material_id == body.material_id, Batch.batch_no == body.batch_no)
        .first()
    )
    if dup:
        raise HTTPException(409, f"物资 id={body.material_id} 已有批次 {body.batch_no}")
    b = Batch(**body.model_dump())
    b.updated_by = user.actor_name
    db.add(b)
    db.flush()
    db.add(Stock(batch_id=b.id, quantity=0, min_quantity=0,
                 quantity_status="pending_count", tracking_mode="bottle",
                 data_source=body.data_source or "manual"))
    record_audit(db, user, "batch_create", "batch", b.id,
                 None, {"batch_no": body.batch_no, "expiry_date": str(body.expiry_date)})
    db.commit()
    out = BatchOut.model_validate(b)
    m = db.get(Material, b.material_id)
    out.material_code, out.material_name = m.code, m.name
    return out


@router.put("/{batch_id}", summary="编辑批次（只改提交的字段；行锁防并发冲突）", response_model=BatchOut)
def update_batch(batch_id: int, body: BatchUpdate, db: Session = Depends(get_db),
                 user=Depends(admin_only)):
    b = db.execute(select(Batch).where(Batch.id == batch_id).with_for_update()).scalar_one_or_none()
    if b is None:
        raise HTTPException(404, "批次不存在")
    changes = body.model_dump(exclude_unset=True)
    if "batch_no" in changes and changes["batch_no"] != b.batch_no:
        dup = db.query(Batch).filter(
            Batch.material_id == b.material_id,
            Batch.batch_no == changes["batch_no"],
            Batch.id != batch_id).first()
        if dup:
            raise HTTPException(409, f"该物资已有批次 {changes['batch_no']}")
    before = {k: str(getattr(b, k)) for k in changes}
    for field, value in changes.items():
        setattr(b, field, value)
    b.updated_by = user.actor_name
    record_audit(db, user, "batch_update", "batch", batch_id,
                 before, {k: str(changes[k]) for k in changes})
    db.commit()
    out = BatchOut.model_validate(b)
    m = db.get(Material, b.material_id)
    out.material_code, out.material_name = m.code, m.name
    return out


@router.post("/{batch_id}/disable", summary="停用批次（不再参与预警，不删历史）", response_model=BatchOut)
def disable_batch(batch_id: int, db: Session = Depends(get_db), user=Depends(admin_only)):
    b = db.execute(select(Batch).where(Batch.id == batch_id).with_for_update()).scalar_one_or_none()
    if b is None:
        raise HTTPException(404, "批次不存在")
    if b.status == 2:
        return BatchOut.model_validate(b)
    b.status = 2
    b.updated_by = user.actor_name
    record_audit(db, user, "batch_disable", "batch", batch_id, {"status": 1}, {"status": 2})
    db.commit()
    out = BatchOut.model_validate(b)
    m = db.get(Material, b.material_id)
    out.material_code, out.material_name = m.code, m.name
    return out


@router.post("/{batch_id}/enable", summary="启用批次（恢复在用）", response_model=BatchOut)
def enable_batch(batch_id: int, db: Session = Depends(get_db), user=Depends(admin_only)):
    b = db.execute(select(Batch).where(Batch.id == batch_id).with_for_update()).scalar_one_or_none()
    if b is None:
        raise HTTPException(404, "批次不存在")
    if b.status == 1:
        return BatchOut.model_validate(b)
    b.status = 1
    b.updated_by = user.actor_name
    record_audit(db, user, "batch_enable", "batch", batch_id, {"status": 2}, {"status": 1})
    db.commit()
    out = BatchOut.model_validate(b)
    m = db.get(Material, b.material_id)
    out.material_code, out.material_name = m.code, m.name
    return out


@router.delete("/{batch_id}", summary="删除批次（仅限从没动过库存的；有流水请停用）")
def delete_batch(batch_id: int, db: Session = Depends(get_db), user=Depends(admin_only)):
    b = db.get(Batch, batch_id)
    if b is None:
        raise HTTPException(404, "批次不存在")
    if db.query(StockLog).filter(StockLog.batch_id == batch_id).first() is not None:
        raise HTTPException(409, "该批次已有出入库记录，删除会破坏台账，请改用停用接口 /disable")
    stock = db.execute(select(Stock).where(Stock.batch_id == batch_id)).scalar_one_or_none()
    if stock is not None and stock.quantity != 0:
        raise HTTPException(409, f"该批次库存还有 {stock.quantity} 瓶，请先把库存处理完（领用/报废），或改用停用")
    if stock is not None:
        db.delete(stock)
    for cert in db.query(Certificate).filter(Certificate.batch_id == batch_id).all():
        cert.batch_id = None  # 证书档案不删除，解除批次关联
    db.query(BatchValue).filter(BatchValue.batch_id == batch_id).delete()
    record_audit(db, user, "batch_delete", "batch", batch_id, {"batch_no": b.batch_no}, None)
    db.delete(b)
    db.commit()
    return {"ok": True, "deleted_id": batch_id}


# ---------------------------------------------------------------- 批次定值
@router.get("/{batch_id}/values", summary="批次定值列表（多组分/多波长/多温度）",
            response_model=list[BatchValueOut])
def list_batch_values(batch_id: int, db: Session = Depends(get_db)):
    if db.get(Batch, batch_id) is None:
        raise HTTPException(404, "批次不存在")
    return db.execute(
        select(BatchValue).where(BatchValue.batch_id == batch_id).order_by(BatchValue.id)
    ).scalars().all()


@router.post("/{batch_id}/values", summary="新增/覆盖批次定值（同键覆盖）", status_code=201,
             response_model=BatchValueOut)
def upsert_batch_value(batch_id: int, body: BatchValueCreate, db: Session = Depends(get_db),
                       user=Depends(admin_only)):
    b = db.execute(select(Batch).where(Batch.id == batch_id).with_for_update()).scalar_one_or_none()
    if b is None:
        raise HTTPException(404, "批次不存在")
    import hashlib
    raw = "|".join(str(body.model_dump().get(k) or "") for k in
                   ("component", "standard_value", "value_unit", "wavelength",
                    "temperature", "condition_note", "uncertainty", "uncertainty_type"))
    key = hashlib.sha1(f"{batch_id}|{raw}".encode()).hexdigest()
    exist = db.execute(select(BatchValue).where(
        BatchValue.batch_id == batch_id, BatchValue.value_key == key)).scalar_one_or_none()
    if exist is not None:
        for field, value in body.model_dump().items():
            setattr(exist, field, value)
        db.commit()
        return exist
    bv = BatchValue(batch_id=batch_id, value_key=key, **body.model_dump())
    db.add(bv)
    record_audit(db, user, "batch_value_create", "batch", batch_id,
                 None, {"component": body.component, "standard_value": str(body.standard_value)})
    db.commit()
    return bv


@router.delete("/{batch_id}/values/{value_id}", summary="删除批次定值记录")
def delete_batch_value(batch_id: int, value_id: int, db: Session = Depends(get_db),
                       user=Depends(admin_only)):
    bv = db.execute(select(BatchValue).where(
        BatchValue.id == value_id, BatchValue.batch_id == batch_id)).scalar_one_or_none()
    if bv is None:
        raise HTTPException(404, "定值记录不存在")
    record_audit(db, user, "batch_value_delete", "batch", batch_id,
                 {"component": bv.component, "standard_value": str(bv.standard_value)}, None)
    db.delete(bv)
    db.commit()
    return {"ok": True, "deleted_id": value_id}
