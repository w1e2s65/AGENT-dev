"""仪器/检定装置接口（F8）：区分计量标准考核证书与设备自身检定/校准记录"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, require_roles
from ..clock import now, today
from ..database import get_db
from ..models import (Device, DeviceCertificate, DeviceMaterial, Material)
from ..schemas import (DeviceCreate, DeviceMaterialView, DeviceOut,
                       DeviceTaskBrief, DeviceUpdate)
from ..services.audit import record_audit
from ..services.certificates import safe_store_path
from ..services.taskbrief import device_task_brief

router = APIRouter(prefix="/api/devices", tags=["仪器"])

admin_only = require_roles(ROLE_ADMIN)


@router.get("", summary="仪器列表", response_model=list[DeviceOut])
def list_devices(db: Session = Depends(get_db)):
    return db.query(Device).order_by(Device.id).all()


@router.post("", summary="新增仪器/检定装置", response_model=DeviceOut, status_code=201)
def create_device(body: DeviceCreate, db: Session = Depends(get_db),
                  user=Depends(admin_only)):
    d = Device(**body.model_dump())
    d.updated_by = user.actor_name
    db.add(d)
    db.flush()
    record_audit(db, user, "device_create", "device", d.id,
                 None, {"name": d.name, "asset_no": d.asset_no})
    db.commit()
    return d


@router.put("/{device_id}", summary="编辑仪器（只改提交的字段）", response_model=DeviceOut)
def update_device(device_id: int, body: DeviceUpdate, db: Session = Depends(get_db),
                  user=Depends(admin_only)):
    d = db.get(Device, device_id)
    if d is None:
        raise HTTPException(404, "仪器不存在")
    changes = body.model_dump(exclude_unset=True)
    before = {k: str(getattr(d, k)) for k in changes}
    for field, value in changes.items():
        setattr(d, field, value)
    d.updated_by = user.actor_name
    record_audit(db, user, "device_update", "device", device_id,
                 before, {k: str(changes[k]) for k in changes})
    db.commit()
    return d


@router.post("/{device_id}/disable", summary="停用仪器", response_model=DeviceOut)
def disable_device(device_id: int, db: Session = Depends(get_db),
                   user=Depends(admin_only)):
    d = db.get(Device, device_id)
    if d is None:
        raise HTTPException(404, "仪器不存在")
    d.status = 2
    d.updated_by = user.actor_name
    record_audit(db, user, "device_disable", "device", device_id, {"status": 1}, {"status": 2})
    db.commit()
    return d


@router.post("/{device_id}/enable", summary="启用仪器", response_model=DeviceOut)
def enable_device(device_id: int, db: Session = Depends(get_db),
                  user=Depends(admin_only)):
    d = db.get(Device, device_id)
    if d is None:
        raise HTTPException(404, "仪器不存在")
    d.status = 1
    d.updated_by = user.actor_name
    record_audit(db, user, "device_enable", "device", device_id, {"status": 2}, {"status": 1})
    db.commit()
    return d


@router.get("/{device_id}", summary="仪器详情", response_model=DeviceOut)
def get_device(device_id: int, db: Session = Depends(get_db)):
    d = db.get(Device, device_id)
    if d is None:
        raise HTTPException(404, "仪器不存在")
    return d


@router.get("/{device_id}/materials", summary="仪器配套的标准物质",
            response_model=list[DeviceMaterialView])
def device_materials(device_id: int, db: Session = Depends(get_db)):
    if db.get(Device, device_id) is None:
        raise HTTPException(404, "仪器不存在")
    rows = (
        db.query(DeviceMaterial, Material)
        .join(Material, DeviceMaterial.material_id == Material.id)
        .filter(DeviceMaterial.device_id == device_id)
        .order_by(DeviceMaterial.id)
        .all()
    )
    return [
        DeviceMaterialView(material_id=m.id, material_code=m.code,
                           material_name=m.name, usage_note=dm.usage_note)
        for dm, m in rows
    ]


@router.get("/{device_id}/task-brief", summary="检定任务一查：物资+库存+推荐批次+设备状态（兼容并完善）",
            response_model=DeviceTaskBrief)
def task_brief(device_id: int,
               planned_date: Optional[date] = Query(None, description="计划使用日期，默认今天"),
               task_quantity: int = Query(1, ge=1, le=1000),
               db: Session = Depends(get_db)):
    return device_task_brief(db, device_id, planned_date or today(), task_quantity)


# ---------------------------------------------------------------- 设备证书档案
@router.get("/{device_id}/certificates", summary="设备证书档案（考核/检定/校准，含历史）")
def device_certificates(device_id: int, db: Session = Depends(get_db)):
    if db.get(Device, device_id) is None:
        raise HTTPException(404, "仪器不存在")
    rows = db.execute(
        select(DeviceCertificate).where(DeviceCertificate.device_id == device_id)
        .order_by(DeviceCertificate.is_current.desc(), DeviceCertificate.id.desc())
    ).scalars().all()
    return [
        {"id": c.id, "cert_type": c.cert_type, "cert_no": c.cert_no,
         "cert_version": c.cert_version, "valid_from": c.valid_from,
         "valid_to": c.valid_to, "file_path": c.file_path,
         "original_filename": c.original_filename, "file_sha256": c.file_sha256,
         "issued_by": c.issued_by, "issued_date": c.issued_date,
         "is_current": c.is_current, "data_source": c.data_source, "created_at": c.created_at}
        for c in rows
    ]


def _sync_device_calibration(db: Session, d: Device, on: date | None = None) -> bool:
    """检定/校准证书上传后回写 next_verification_date / last_verification_date。

    - 取该设备所有 verification/calibration 证书中，有效期内（valid_to >= 今天）valid_to 最晚者；
    - 无有效证书（过期/无 valid_to）时保持 next_verification_date 不变（NULL 即"未知"），不臆断；
    - 考核证书（assessment）不在此列，绝不影响校准有效期。
    返回是否发生字段变更。
    """
    on = on or today()
    rows = db.execute(
        select(DeviceCertificate).where(
            DeviceCertificate.device_id == d.id,
            DeviceCertificate.cert_type.in_(("verification", "calibration")),
        )
    ).scalars().all()
    valid = [c for c in rows if c.valid_to is not None and c.valid_to >= on]
    if not valid:
        return False
    latest = max(valid, key=lambda c: c.valid_to)
    new_next = latest.valid_to
    new_last = latest.valid_from or latest.issued_date
    changed = d.next_verification_date != new_next or d.last_verification_date != new_last
    d.next_verification_date = new_next
    d.last_verification_date = new_last
    return changed


@router.post("/{device_id}/certificates/upload", summary="上传设备证书（考核/检定/校准）")
def upload_device_certificate(
    device_id: int,
    file: UploadFile = File(...),
    cert_type: str = Query("assessment", description="assessment考核/verification检定/calibration校准"),
    cert_no: Optional[str] = Query(None),
    valid_from: Optional[date] = Query(None),
    valid_to: Optional[date] = Query(None),
    is_current: int = Query(1, description="1=当前版本 0=历史版本"),
    db: Session = Depends(get_db), user=Depends(admin_only),
):
    d = db.get(Device, device_id)
    if d is None:
        raise HTTPException(404, "仪器不存在")
    data = file.file.read()
    if not data:
        raise HTTPException(400, "文件内容为空")
    if data[:5] != b"%PDF-" and data[:8] != b"\x89PNG\r\n\x1a\n" and data[:3] != b"\xff\xd8\xff":
        raise HTTPException(400, "文件格式不支持：仅接受 PDF 或图片，且按实际内容校验")
    import hashlib
    from uuid import uuid4
    digest = hashlib.sha256(data).hexdigest()
    month = now().strftime("%Y/%m")
    ext = (file.filename or "device.pdf").rsplit(".", 1)[-1].lower()
    rel = f"uploads/device/{month}/{uuid4().hex}.{ext}"
    target = safe_store_path(rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    if is_current:
        for old in db.execute(select(DeviceCertificate).where(
                DeviceCertificate.device_id == device_id,
                DeviceCertificate.cert_type == cert_type)).scalars().all():
            old.is_current = 0
    c = DeviceCertificate(device_id=device_id, cert_type=cert_type, cert_no=cert_no,
                          valid_from=valid_from, valid_to=valid_to, file_path=rel,
                          original_filename=file.filename, file_sha256=digest,
                          is_current=is_current, data_source="upload", issued_date=valid_from)
    db.add(c)
    # 考核证书换版时同步装置有效期（记录不等于校准有效期）
    if cert_type == "assessment" and is_current:
        d.cert_no = cert_no or d.cert_no
        d.cert_valid_from = valid_from
        d.cert_valid_to = valid_to
    # 检定/校准证书：自动回写 next_verification_date / last_verification_date
    before_next = d.next_verification_date
    before_last = d.last_verification_date
    if cert_type in ("verification", "calibration"):
        db.flush()  # 让查询能看到刚登记的新证书（autoflush=False）
        _sync_device_calibration(db, d)
    record_audit(db, user, "device_certificate_upload", "device", device_id,
                 {"next_verification_date": str(before_next) if before_next else None,
                  "last_verification_date": str(before_last) if before_last else None},
                 {"cert_type": cert_type, "cert_no": cert_no,
                  "sha256": digest, "is_current": is_current,
                  "next_verification_date": str(d.next_verification_date) if d.next_verification_date else None,
                  "last_verification_date": str(d.last_verification_date) if d.last_verification_date else None})
    db.commit()
    return {"ok": True, "id": c.id, "file_path": rel, "sha256": digest}


@router.get("/{device_id}/certificates/{cert_id}/file", summary="设备证书原件下载")
def download_device_certificate(device_id: int, cert_id: int, db: Session = Depends(get_db)):
    c = db.execute(select(DeviceCertificate).where(
        DeviceCertificate.id == cert_id,
        DeviceCertificate.device_id == device_id)).scalar_one_or_none()
    if c is None:
        raise HTTPException(404, "设备证书不存在")
    if not c.file_path:
        raise HTTPException(404, "该证书没有登记文件")
    target = safe_store_path(c.file_path)
    if not target.exists():
        raise HTTPException(404, f"文件缺失：{c.file_path}")
    return FileResponse(target, media_type="application/pdf",
                        filename=c.original_filename or target.name)
