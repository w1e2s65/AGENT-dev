"""证书档案接口（F1/F7）：上传 → Agent 识别草稿 → 人工确认 → 正式建档 → 原件下载 → 历史

人工确认前禁止自动生成已核验的正式档案；文件下载走受控接口（路径包含校验）。
"""
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, ROLE_OPERATOR, require_roles
from ..database import get_db
from ..models import (AuditLog, Batch, Certificate, CertificateExtraction,
                      Material)
from ..schemas import CertificateOut, ExtractionSubmit
from ..services import certificates as cert_svc

router = APIRouter(prefix="/api/certificates", tags=["证书档案"])

operator_only = require_roles(ROLE_OPERATOR)
admin_only = require_roles(ROLE_ADMIN)


def _out(c: Certificate) -> dict:
    d = CertificateOut.model_validate(c).model_dump(mode="json")
    if c.batch is not None:
        d["batch_no"] = c.batch.batch_no
        if c.batch.material is not None:
            d["material_code"] = c.batch.material.code
            d["material_name"] = c.batch.material.name
    return d


@router.get("", summary="证书档案列表（F7；支持编号/批次/名称/状态筛选）")
def list_certificates(
    batch_id: int = Query(0, description="按批次过滤，0=全部"),
    keyword: str = Query("", description="按编号/名称/文件名搜索"),
    verification_status: str = Query("", description="按核验状态过滤"),
    limit: int = Query(200, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = (
        select(Certificate)
        .outerjoin(Batch, Certificate.batch_id == Batch.id)
        .outerjoin(Material, Batch.material_id == Material.id)
    )
    if batch_id:
        q = q.where(Certificate.batch_id == batch_id)
    if keyword:
        like = f"%{keyword}%"
        q = q.where(Material.code.like(like) | Material.name.like(like)
                    | Certificate.original_filename.like(like)
                    | Certificate.file_path.like(like))
    if verification_status:
        q = q.where(Certificate.verification_status == verification_status)
    rows = db.execute(q.order_by(Certificate.id.desc()).offset(offset).limit(limit)).scalars().all()
    return [_out(c) for c in rows]


@router.post("/upload", summary="上传证书 PDF（按实际内容校验格式/大小/SHA256 重复）")
def upload_certificate(file: UploadFile = File(...), db: Session = Depends(get_db),
                       user=Depends(operator_only)):
    return cert_svc.save_upload(db, file, user)


@router.get("/{certificate_id}", summary="证书详情")
def get_certificate(certificate_id: int, db: Session = Depends(get_db)):
    c = db.get(Certificate, certificate_id)
    if c is None:
        raise HTTPException(404, "证书不存在")
    return _out(c)


@router.get("/{certificate_id}/file", summary="证书原件下载（受控接口，自动兼容历史异常扩展名路径）")
def download_certificate(certificate_id: int, db: Session = Depends(get_db)):
    c = db.get(Certificate, certificate_id)
    if c is None:
        raise HTTPException(404, "证书不存在")
    target = cert_svc.resolve_certificate_file(c)
    if target is None:
        raise HTTPException(404, f"文件缺失：{c.file_path}（请检查附件目录）")
    return FileResponse(
        target,
        media_type=c.mime_type or "application/pdf",
        filename=c.original_filename or target.name,
    )


@router.post("/{certificate_id}/extraction", summary="Agent 提交识别结果（草稿，等待人工确认）")
def submit_extraction(certificate_id: int, body: ExtractionSubmit,
                      db: Session = Depends(get_db), user=Depends(operator_only)):
    return cert_svc.submit_extraction(db, certificate_id, body.model_dump(), user)


@router.post("/{certificate_id}/confirm", summary="人工确认建档（管理员；建立物质/批次/定值/证书关联）")
def confirm_certificate(certificate_id: int, db: Session = Depends(get_db),
                        user=Depends(admin_only)):
    return cert_svc.confirm(db, certificate_id, user)


@router.post("/{certificate_id}/reject", summary="驳回识别结果（管理员）")
def reject_certificate(certificate_id: int, reason: str = Query(..., min_length=1),
                       db: Session = Depends(get_db), user=Depends(admin_only)):
    return cert_svc.reject(db, certificate_id, reason, user)


@router.get("/{certificate_id}/history", summary="证书历史（识别/确认/驳回留痕）")
def certificate_history(certificate_id: int, db: Session = Depends(get_db)):
    if db.get(Certificate, certificate_id) is None:
        raise HTTPException(404, "证书不存在")
    exts = db.execute(
        select(CertificateExtraction).where(CertificateExtraction.certificate_id == certificate_id)
        .order_by(CertificateExtraction.id.desc())
    ).scalars().all()
    audits = db.execute(
        select(AuditLog).where(AuditLog.target_type == "certificate",
                               AuditLog.target_id == certificate_id)
        .order_by(AuditLog.id.desc())
    ).scalars().all()
    return {
        "extractions": [
            {"id": e.id, "status": e.status, "uploaded_by": e.uploaded_by,
             "uploaded_at": e.uploaded_at, "validation_errors": e.validation_errors,
             "confirmed_by": e.confirmed_by, "confirmed_at": e.confirmed_at,
             "reject_reason": e.reject_reason}
            for e in exts
        ],
        "audit": [
            {"id": a.id, "action": a.action, "username": a.username_snapshot,
             "reason": a.reason, "created_at": a.created_at}
            for a in audits
        ],
    }


@router.get("/{certificate_id}/versions", summary="证书历史版本（同批次全部证书版本）")
def certificate_versions(certificate_id: int, db: Session = Depends(get_db)):
    c = db.get(Certificate, certificate_id)
    if c is None:
        raise HTTPException(404, "证书不存在")
    if c.batch_id is None:
        return {"certificate_id": certificate_id, "note": "该证书尚未关联批次（草稿），无历史版本",
                "versions": [{"id": c.id, "cert_version": c.cert_version,
                              "file_path": c.file_path, "file_sha256": c.file_sha256,
                              "is_current": c.is_current, "verification_status": c.verification_status,
                              "created_at": c.created_at}]}
    batch = db.get(Batch, c.batch_id)
    source_id = batch.source_certificate_id if batch else None
    rows = db.execute(
        select(Certificate).where(Certificate.batch_id == c.batch_id)
        .order_by(Certificate.is_current.desc(), Certificate.id.desc())
    ).scalars().all()
    rows.sort(key=lambda row: not (row.id == source_id and row.is_current and not row.duplicate_of_id))
    return {
        "display_source_id": next((row.id for row in rows if row.id == source_id and row.is_current and not row.duplicate_of_id), None),
        "certificate_id": certificate_id, "batch_id": c.batch_id,
        "versions": [
            {"id": x.id, "cert_version": x.cert_version, "file_path": x.file_path,
             "file_sha256": x.file_sha256, "issued_by": x.issued_by,
             "issued_date": x.issued_date, "is_current": x.is_current,
             "duplicate_of_id": x.duplicate_of_id,
             "verification_status": x.verification_status, "created_at": x.created_at}
            for x in rows
        ],
    }


@router.get("/{certificate_id}/integrity", summary="证书附件完整性检查（存在/大小/SHA256/PDF文件头）")
def certificate_integrity(certificate_id: int, db: Session = Depends(get_db)):
    import hashlib
    c = db.get(Certificate, certificate_id)
    if c is None:
        raise HTTPException(404, "证书不存在")
    if not c.file_path:
        return {"certificate_id": certificate_id, "file_path": None,
                "exists": False, "status": "missing", "reason": "证书未登记文件路径"}
    target = cert_svc.resolve_certificate_file(c)
    if target is None:
        return {"certificate_id": certificate_id, "file_path": c.file_path,
                "exists": False, "status": "missing", "reason": "物理文件不存在（含历史异常扩展名候选）"}
    data = target.read_bytes()
    actual_sha = hashlib.sha256(data).hexdigest()
    stored_sha = c.file_sha256
    sha_match = (stored_sha is not None and stored_sha == actual_sha) or stored_sha is None
    pdf_ok = data[:5] == b"%PDF-"
    return {
        "certificate_id": certificate_id, "file_path": c.file_path,
        "resolved_path_name": target.name,
        "exists": True, "size": len(data),
        "stored_sha256": stored_sha, "actual_sha256": actual_sha,
        "sha_match": bool(stored_sha == actual_sha),
        "pdf_magic_ok": pdf_ok,
        "mime_type": c.mime_type,
        "status": "ok" if (sha_match and pdf_ok) else ("sha_mismatch" if stored_sha and stored_sha != actual_sha else "not_pdf"),
    }
