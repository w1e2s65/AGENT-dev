"""标准物质 CRUD 接口（F1）：含核验状态/数据来源/库存阈值等新字段 + 审计"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, require_roles
from ..database import get_db
from ..models import Batch, DeviceMaterial, Material, ProjectMaterial
from ..schemas import MaterialCreate, MaterialOut, MaterialUpdate
from ..services.audit import changed_fields, record_audit

router = APIRouter(prefix="/api/materials", tags=["标准物质"])

admin_only = require_roles(ROLE_ADMIN)


def _out(m: Material) -> dict:
    d = MaterialOut.model_validate(m).model_dump(mode="json")
    d["standard_value"] = str(m.standard_value) if m.standard_value is not None else None
    d["rel_uncertainty"] = str(m.rel_uncertainty) if m.rel_uncertainty is not None else None
    return d


@router.get("", summary="物资列表（支持关键字搜索）")
def list_materials(
    keyword: str = Query("", description="按编号/名称/CAS模糊搜索"),
    status: int = Query(0, description="0=全部 1=在用 2=停用"),
    db: Session = Depends(get_db),
):
    q = db.query(Material)
    if keyword:
        like = f"%{keyword}%"
        q = q.filter(or_(Material.code.like(like),
                         Material.name.like(like),
                         Material.name_en.like(like),
                         Material.cas_no.like(like)))
    if status:
        q = q.filter(Material.status == status)
    return [_out(m) for m in q.order_by(Material.id).all()]


@router.get("/{material_id}", summary="物资详情")
def get_material(material_id: int, db: Session = Depends(get_db)):
    m = db.get(Material, material_id)
    if m is None:
        raise HTTPException(404, "标准物质不存在")
    return _out(m)


@router.get("/{material_id}/trace", summary="标准物质全生命周期追溯")
def material_trace_route(material_id: int, db: Session = Depends(get_db)):
    from .stats import material_trace
    return material_trace(material_id, db)


@router.get("/{material_id}/traceability", summary="物质数据来源追溯（原始证书/考核证书/页码/表格）")
def material_traceability(material_id: int, db: Session = Depends(get_db)):
    from ..models import BatchValue, Certificate, Project, ProjectMaterial
    m = db.get(Material, material_id)
    if m is None:
        raise HTTPException(404, "标准物质不存在")
    src_cert = db.get(Certificate, m.source_certificate_id) if m.source_certificate_id else None
    batches = db.execute(select(Batch).where(Batch.material_id == material_id)).scalars().all()
    batch_sources = []
    for b in batches:
        cert = db.get(Certificate, b.source_certificate_id) if b.source_certificate_id else None
        vals = db.execute(select(BatchValue).where(BatchValue.batch_id == b.id)).scalars().all()
        batch_sources.append({
            "batch_id": b.id, "batch_no": b.batch_no,
            "source_certificate_id": b.source_certificate_id,
            "source_type": b.source_type, "verified_by": b.verified_by,
            "verified_at": b.verified_at,
            "certificate": None if cert is None else {
                "id": cert.id, "file_path": cert.file_path,
                "file_sha256": cert.file_sha256, "issued_by": cert.issued_by,
                "issued_date": cert.issued_date, "cert_version": cert.cert_version,
                "is_current": cert.is_current},
            "values_source": [
                {"value_id": v.id, "component": v.component,
                 "source_pdf_page": v.source_pdf_page, "source_page": v.source_page, "source_table": v.source_table,
                 "source_field": v.source_field, "source_hash": v.source_hash,
                 "extraction_method": v.extraction_method,
                 "verification_status": v.verification_status,
                 "verified_by": v.verified_by, "verified_at": v.verified_at}
                for v in vals
            ],
        })
    projects = db.execute(
        select(Project).join(ProjectMaterial, ProjectMaterial.project_id == Project.id)
        .where(ProjectMaterial.material_id == material_id)).scalars().all()
    return {
        "material": {"id": m.id, "code": m.code, "name": m.name,
                     "verification_status": m.verification_status, "data_source": m.data_source,
                     "source_certificate_id": m.source_certificate_id,
                     "source_device_certificate_id": m.source_device_certificate_id,
                     "source_type": m.source_type, "verified_by": m.verified_by,
                     "verified_at": m.verified_at},
        "source_certificate": None if src_cert is None else {
            "id": src_cert.id, "file_path": src_cert.file_path,
            "file_sha256": src_cert.file_sha256, "issued_by": src_cert.issued_by,
            "issued_date": src_cert.issued_date, "cert_version": src_cert.cert_version},
        "batches": batch_sources,
        "projects": [{"id": p.id, "code": p.code, "name": p.name,
                      "source_device_certificate_id": p.source_device_certificate_id,
                      "source_type": p.source_type} for p in projects],
    }


@router.get("/{material_id}/components", summary="多组分物质的组分及定值（含证书版本区分）")
def material_components(material_id: int, db: Session = Depends(get_db)):
    from ..models import (BatchValue, DeviceCertificate,
                          DeviceCertificateValue)
    m = db.get(Material, material_id)
    if m is None:
        raise HTTPException(404, "标准物质不存在")
    # 组件映射：优先按 device_certificate_value.source_field（如 082064/偶氮苯）匹配
    rows = db.execute(
        select(DeviceCertificateValue, DeviceCertificate)
        .join(DeviceCertificate, DeviceCertificateValue.device_certificate_id == DeviceCertificate.id)
        .where((DeviceCertificateValue.source_field == (m.code or ""))
               | (DeviceCertificateValue.source_field.like(f"{m.code or ''}/%")))
        .order_by(DeviceCertificate.is_current.desc(), DeviceCertificateValue.component)
    ).all()
    current, history = [], []
    for v, dc in rows:
        item = {"component": v.component, "standard_value": str(v.standard_value),
                "value_unit": v.value_unit, "uncertainty": str(v.uncertainty) if v.uncertainty is not None else None,
                "uncertainty_type": v.uncertainty_type, "coverage_factor": v.coverage_factor,
                "source_page": v.source_page, "source_table": v.source_table,
                "verification_status": v.verification_status, "verified_by": v.verified_by,
                "extraction_method": v.extraction_method,
                "certificate": {"id": dc.id, "cert_no": dc.cert_no,
                                "valid_from": dc.valid_from, "valid_to": dc.valid_to,
                                "is_current": dc.is_current}}
        (current if dc.is_current else history).append(item)
    batch_values = db.execute(
        select(BatchValue, Batch.batch_no)
        .join(Batch, BatchValue.batch_id == Batch.id)
        .where(Batch.material_id == material_id).order_by(BatchValue.id)
    ).all()
    return {
        "material": {"id": m.id, "code": m.code, "name": m.name,
                     "standard_value": str(m.standard_value) if m.standard_value is not None else None,
                     "note": m.remark},
        "current_certificate_components": current,
        "historical_certificate_components": history,
        "batch_values": [
            {"value_id": v.id, "batch_no": bno, "component": v.component,
             "standard_value": str(v.standard_value), "value_unit": v.value_unit,
             "wavelength": v.wavelength, "temperature": v.temperature,
             "condition_note": v.condition_note, "source_table": v.source_table,
             "verification_status": v.verification_status}
            for v, bno in batch_values
        ],
        "note": "历史证书组分值不参与默认查询与任务判断；考核证书参考浓度不冒充具体采购批次的认证值",
    }


@router.post("", summary="新增标准物质", status_code=201)
def create_material(body: MaterialCreate, db: Session = Depends(get_db),
                    user=Depends(admin_only)):
    if body.code:
        exists = db.query(Material).filter(Material.code == body.code).first()
        if exists:
            raise HTTPException(409, f"编号 {body.code} 已存在（id={exists.id}）")
    m = Material(**body.model_dump())
    m.updated_by = user.actor_name
    db.add(m)
    db.flush()
    record_audit(db, user, "material_create", "material", m.id,
                 None, {"code": m.code, "name": m.name})
    db.commit()
    return _out(m)


@router.put("/{material_id}", summary="编辑物资（只改提交的字段）")
def update_material(material_id: int, body: MaterialUpdate, db: Session = Depends(get_db),
                    user=Depends(admin_only)):
    m = db.execute(select(Material).where(Material.id == material_id).with_for_update()).scalar_one_or_none()
    if m is None:
        raise HTTPException(404, "标准物质不存在")
    changes = body.model_dump(exclude_unset=True)
    if "code" in changes and changes["code"]:
        dup = db.query(Material).filter(
            Material.code == changes["code"], Material.id != material_id).first()
        if dup:
            raise HTTPException(409, f"编号 {changes['code']} 已被 id={dup.id} 占用")
    before = {f: getattr(m, f) for f in changes}
    for field, value in changes.items():
        setattr(m, field, value)
    m.updated_by = user.actor_name
    before_diff, after_diff = changed_fields(before, {f: changes[f] for f in changes})
    record_audit(db, user, "material_update", "material", material_id, before_diff, after_diff)
    db.commit()
    return _out(m)


@router.post("/{material_id}/disable", summary="停用物资（下架，不删除历史数据）")
def disable_material(material_id: int, db: Session = Depends(get_db),
                     user=Depends(admin_only)):
    m = db.execute(select(Material).where(Material.id == material_id).with_for_update()).scalar_one_or_none()
    if m is None:
        raise HTTPException(404, "标准物质不存在")
    if m.status == 2:
        return _out(m)
    m.status = 2
    m.updated_by = user.actor_name
    record_audit(db, user, "material_disable", "material", material_id, {"status": 1}, {"status": 2})
    db.commit()
    return _out(m)


@router.post("/{material_id}/enable", summary="启用物资（恢复在用）")
def enable_material(material_id: int, db: Session = Depends(get_db),
                    user=Depends(admin_only)):
    m = db.execute(select(Material).where(Material.id == material_id).with_for_update()).scalar_one_or_none()
    if m is None:
        raise HTTPException(404, "标准物质不存在")
    if m.status == 1:
        return _out(m)
    m.status = 1
    m.updated_by = user.actor_name
    record_audit(db, user, "material_enable", "material", material_id, {"status": 2}, {"status": 1})
    db.commit()
    return _out(m)


@router.delete("/{material_id}", summary="删除物资（仅限还没建过批次的；用过的请停用）")
def delete_material(material_id: int, db: Session = Depends(get_db),
                    user=Depends(admin_only)):
    m = db.get(Material, material_id)
    if m is None:
        raise HTTPException(404, "标准物质不存在")
    if db.query(Batch).filter(Batch.material_id == material_id).first() is not None:
        raise HTTPException(409, "该物资已有批次/库存数据，删除会破坏台账，请改用停用接口 /disable")
    db.query(DeviceMaterial).filter(DeviceMaterial.material_id == material_id).delete()
    db.query(ProjectMaterial).filter(ProjectMaterial.material_id == material_id).delete()
    record_audit(db, user, "material_delete", "material", material_id,
                 {"code": m.code, "name": m.name}, None)
    db.delete(m)
    db.commit()
    return {"ok": True, "deleted_id": material_id}
