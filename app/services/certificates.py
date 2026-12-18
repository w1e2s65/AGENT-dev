"""证书档案服务（F1/F7 证书工作流）：

上传PDF → 后端保存原件及文件元数据 → Agent提交识别JSON（草稿） → 字段校验
→ 有权限的工作人员人工确认 → 正式建立物质、批次、批次定值及证书关联
→ 后续再补充实际库存（盘点）。

- 人工确认前只保存草稿，绝不自动生成“已核验”的正式档案；
- 上传校验：实际内容（PDF/图片魔数）、大小、重复（SHA256）；
- 存储使用受控相对路径，下载走接口（路径包含校验，禁止目录穿越）。
"""
import hashlib
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..clock import now
from ..config import settings
from ..models import (Batch, BatchValue, Certificate, CertificateExtraction,
                      Material, Stock)
from .audit import record_audit

PDF_MAGIC = b"%PDF-"
IMAGE_MAGICS = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")

REQUIRED_MATERIAL_FIELDS = ("name",)
REQUIRED_BATCH_FIELDS = ("batch_no", "expiry_date")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_code(raw: str) -> str:
    c = raw.replace("（", "(").replace("）", ")")
    c = re.sub(r"\s+", "", c).upper()
    return c


def parse_decimal(v) -> Decimal:
    if v is None:
        raise ValueError("数值不能为空")
    if isinstance(v, Decimal):
        return v
    if isinstance(v, (int, float)):
        return Decimal(str(v))
    s = str(v).strip()
    s = s.replace("×", "e").replace("x", "e").replace("X", "e").replace("−", "-")
    try:
        return Decimal(s)
    except InvalidOperation:
        raise ValueError(f"无法解析数值：{v}")


def safe_store_path(rel: str) -> Path:
    """把受控相对路径解析到附件目录，禁止越界。

    兼容旧数据：历史记录里 file_path 带 'attachments/' 前缀（相对项目根），
    与新的受控相对路径（uploads/...）统一解析到附件根目录下。
    """
    base = settings.attachment_dir.resolve()
    rel = rel.replace("\\", "/")
    if rel.startswith("attachments/"):
        rel = rel[len("attachments/"):]
    target = (base / rel).resolve()
    if not str(target).startswith(str(base)):
        raise HTTPException(400, "非法文件路径")
    return target


def resolve_certificate_file(c) -> Path | None:
    """按 SHA256/路径候选解析证书物理文件（V2.2）。

    兼容历史数据错误：异常扩展名文件曾被追加 '.pdf'（…pdf.pdf），
    若该路径不存在则回退到原始文件名（…pdf）。返回存在的受控路径或 None。
    """
    if not c.file_path:
        return None
    base = settings.attachment_dir.resolve()
    rel = c.file_path.replace("\\", "/")
    if rel.startswith("attachments/"):
        rel = rel[len("attachments/"):]
    cands = [rel]
    if rel.lower().endswith("pdf.pdf"):  # 含 "….pdf.pdf" 与 "….06pdf.pdf" 两种历史形态
        cands.append(rel[:-4])
    for cand in cands:
        p = (base / cand).resolve()
        if p.exists() and str(p).startswith(str(base)):
            return p
    return None


def _detect_mime(data: bytes) -> str:
    if data[:5] == PDF_MAGIC:
        return "application/pdf"
    if data[:8] == IMAGE_MAGICS[0]:
        return "image/png"
    if data[:3] == IMAGE_MAGICS[1]:
        return "image/jpeg"
    return ""


def save_upload(db: Session, file: UploadFile, user) -> dict:
    data = file.file.read()
    if not data:
        raise HTTPException(400, "文件内容为空")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(400, f"文件超过大小限制（{settings.max_upload_mb}MB）")
    mime = _detect_mime(data)
    if not mime:
        raise HTTPException(400, "文件格式不支持或内容损坏：仅接受 PDF 或图片（PNG/JPG），且必须按实际内容校验，不以扩展名为准")
    if file.filename and "." in file.filename and file.filename.rsplit(".", 1)[1].lower() not in {"pdf", "png", "jpg", "jpeg"}:
        # 扩展名异常但内容合法的文件（如真实数据中的异常扩展名证书）按内容接收
        pass

    digest = _sha256(data)
    dup = db.execute(
        select(Certificate).where(Certificate.file_sha256 == digest)
    ).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(
            409,
            f"文件与已有证书完全相同（SHA256={digest[:12]}…，证书id={dup.id}，批次id={dup.batch_id}）。"
            f"完全相同的文件副本不会重复登记；同一批次不同扫描件/不同证书请确认确实为不同文件",
        )

    month = now().strftime("%Y/%m")
    ext = Path(file.filename or "certificate.pdf").suffix.lower() or ".pdf"
    rel = f"uploads/{month}/{uuid4().hex}{ext}"
    target = safe_store_path(rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)

    cert = Certificate(
        batch_id=None, file_path=rel, original_filename=file.filename,
        file_sha256=digest, file_size=len(data), mime_type=mime,
        file_type="certificate", verification_status="pending_extraction",
        data_source="upload", uploaded_by=user.actor_name,
    )
    db.add(cert)
    db.flush()
    ext_row = CertificateExtraction(
        certificate_id=cert.id, status="pending", uploaded_at=now(),
        uploaded_by=user.actor_name, uploaded_by_user_id=getattr(user, "user_id", None) or None,
        source="upload",
    )
    db.add(ext_row)
    cert.extraction_id = ext_row.id
    record_audit(db, user, "certificate_upload", "certificate", cert.id,
                 None, {"file_path": rel, "sha256": digest, "size": len(data)})
    db.commit()
    return {"id": cert.id, "extraction_id": ext_row.id, "file_path": rel,
            "sha256": digest, "size": len(data), "mime_type": mime,
            "status": "pending_extraction",
            "next_step": "POST /api/certificates/{id}/extraction 提交 Agent 识别结果，"
                         "再由管理员 POST /api/certificates/{id}/confirm 人工确认建档"}


def validate_extraction(payload: dict) -> tuple[list[str], dict]:
    """字段校验：返回 (错误列表, 规范化后的数据)"""
    errors: list[str] = []
    material = payload.get("material") or {}
    batch = payload.get("batch") or {}
    values = payload.get("values") or []
    if not material.get("name"):
        errors.append("material.name（中文名称）必填")
    if not batch.get("batch_no"):
        errors.append("batch.batch_no（批次编号）必填")
    if not batch.get("expiry_date"):
        errors.append("batch.expiry_date（有效期至）必填")
    else:
        try:
            date.fromisoformat(str(batch["expiry_date"]))
        except ValueError:
            errors.append("batch.expiry_date 格式应为 YYYY-MM-DD")
    if not values:
        errors.append("values（定值记录）至少一条")
    norm_values = []
    for i, v in enumerate(values):
        try:
            sv = parse_decimal(v.get("standard_value"))
        except ValueError as e:
            errors.append(f"values[{i}].standard_value：{e}")
            continue
        if not v.get("value_unit"):
            errors.append(f"values[{i}].value_unit 必填")
        nv = dict(v)
        nv["standard_value"] = sv
        if v.get("uncertainty") is not None:
            try:
                nv["uncertainty"] = parse_decimal(v["uncertainty"])
            except ValueError:
                errors.append(f"values[{i}].uncertainty 无法解析")
        norm_values.append(nv)
    return errors, {"material": material, "batch": batch,
                    "certificate": payload.get("certificate") or {},
                    "values": norm_values, "meta": payload.get("meta") or {}}


def _jsonable(obj):
    """JSON 列不接受 Decimal：存储前转字符串（业务处理仍用 Decimal）。"""
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(x) for x in obj]
    return obj


def submit_extraction(db: Session, cert_id: int, payload: dict, user) -> dict:
    cert = db.get(Certificate, cert_id)
    if cert is None:
        raise HTTPException(404, "证书不存在")
    if cert.verification_status == "verified":
        raise HTTPException(409, "该证书已人工确认，不允许再覆盖识别草稿")
    errors, norm = validate_extraction(payload)
    ext = db.execute(
        select(CertificateExtraction).where(CertificateExtraction.certificate_id == cert_id)
        .order_by(CertificateExtraction.id.desc())
    ).scalars().first()
    if ext is None:
        ext = CertificateExtraction(certificate_id=cert_id, status="pending", uploaded_at=now(),
                                    uploaded_by=user.actor_name)
        db.add(ext)
    ext.extracted_json = _jsonable(norm)
    ext.validation_errors = {"errors": errors} if errors else None
    ext.status = "rejected" if errors else "pending"
    ext.source = "agent"
    ext.updated_at = now()
    cert.verification_status = "pending"
    cert.updated_by = user.actor_name
    record_audit(db, user, "certificate_extraction", "certificate", cert_id,
                 None, {"errors": errors, "material": norm["material"].get("code") or norm["material"].get("name")},
                 reason="Agent 提交识别结果")
    db.commit()
    return {"id": cert_id, "extraction_id": ext.id, "status": ext.status,
            "validation_errors": errors, "detail": "校验通过，等待管理员人工确认" if not errors else "校验未通过，请 Agent 修正后重新提交"}


def _find_or_create_material(db: Session, mdata: dict, user) -> Material:
    code = mdata.get("code")
    name = mdata.get("name")
    if code:
        normalized = normalize_code(code)
        exist = None
        for m in db.execute(select(Material)).scalars().all():
            if m.code and normalize_code(m.code) == normalized:
                exist = m
                break
        if exist is not None:
            if str(name).strip() != exist.name.strip() and str(name).strip() not in exist.name and exist.name not in str(name):
                raise HTTPException(409, f"标准物质编号 {code} 已存在但名称不一致（库内：{exist.name}），请人工核对后再确认")
            return exist
    exist = db.execute(select(Material).where(Material.name == name)).scalar_one_or_none()
    if exist is not None and not exist.code:
        # 名称匹配仅用于“编号待补录”的旧记录；已有编号的同名物质（同系列不同编号）必须按编号处理
        return exist
    m = Material(
        code=code, name=name, name_en=mdata.get("name_en"), cas_no=mdata.get("cas_no"),
        category=mdata.get("category"), producer=mdata.get("producer"),
        producer_phone=mdata.get("producer_phone"),
        verification_status="verified", data_source="certificate",
        updated_by=user.actor_name,
    )
    db.add(m)
    db.flush()
    return m


def _value_key(batch_id: int, v: dict) -> str:
    raw = "|".join(str(v.get(k) or "") for k in
                   ("component", "standard_value", "value_unit", "wavelength",
                    "temperature", "condition_note", "uncertainty", "uncertainty_type"))
    return hashlib.sha1(f"{batch_id}|{raw}".encode()).hexdigest()


def confirm(db: Session, cert_id: int, user) -> dict:
    """人工确认：正式建立物质、批次、定值、证书关联；库存卡先建待盘点卡。"""
    cert = db.get(Certificate, cert_id)
    if cert is None:
        raise HTTPException(404, "证书不存在")
    if cert.verification_status == "verified":
        raise HTTPException(409, "该证书已确认建档")
    ext = db.execute(
        select(CertificateExtraction).where(CertificateExtraction.certificate_id == cert_id)
        .order_by(CertificateExtraction.id.desc())
    ).scalars().first()
    if ext is None or ext.extracted_json is None:
        raise HTTPException(400, "还没有 Agent 识别结果，请先调用 POST /api/certificates/{id}/extraction")
    if ext.status == "rejected" or (ext.validation_errors or {}).get("errors"):
        raise HTTPException(400, "识别结果校验未通过，不能确认建档：" + "；".join((ext.validation_errors or {}).get("errors", [])))
    norm = ext.extracted_json
    material = _find_or_create_material(db, norm["material"], user)
    bdata = norm["batch"]
    batch_no = str(bdata["batch_no"])
    batch = db.execute(
        select(Batch).where(Batch.material_id == material.id, Batch.batch_no == batch_no)
    ).scalar_one_or_none()
    created_batch = batch is None
    if batch is None:
        batch = Batch(
            material_id=material.id, batch_no=batch_no,
            certification_date=_to_date(bdata.get("certification_date")),
            expiry_date=_to_date(bdata.get("expiry_date")),
            verification_status="verified", data_source="certificate",
            updated_by=user.actor_name,
        )
        db.add(batch)
        db.flush()
    else:
        if bdata.get("expiry_date") and _to_date(bdata["expiry_date"]) != batch.expiry_date:
            raise HTTPException(409, f"批次 {batch_no} 已存在且有效期不同（库内 {batch.expiry_date}），请人工核对")
        if (batch.verification_status or "") != "verified":
            batch.verification_status = "verified"
            batch.data_source = "certificate"
            batch.updated_by = user.actor_name

    # 批次定值
    n_values = 0
    for v in norm["values"]:
        key = _value_key(batch.id, v)
        exist = db.execute(select(BatchValue).where(BatchValue.batch_id == batch.id,
                                                    BatchValue.value_key == key)).scalar_one_or_none()
        if exist is None:
            db.add(BatchValue(
                batch_id=batch.id, component=v.get("component"),
                standard_value=parse_decimal(v["standard_value"]),
                value_unit=v.get("value_unit"),
                uncertainty=parse_decimal(v["uncertainty"]) if v.get("uncertainty") is not None else None,
                uncertainty_type=v.get("uncertainty_type"),
                uncertainty_unit=v.get("uncertainty_unit"),
                coverage_factor=v.get("coverage_factor"),
                wavelength=v.get("wavelength"), temperature=v.get("temperature"),
                condition_note=v.get("condition_note"),
                source="certificate", verification_status="certificate_verified",
                value_key=key,
            ))
            n_values += 1
    # 物质默认定值：单值且物质尚未有默认值时回填
    meta = norm.get("meta") or {}
    if len(norm["values"]) == 1:
        v0 = norm["values"][0]
        if material.standard_value is None and not v0.get("component"):
            material.standard_value = parse_decimal(v0["standard_value"])
            material.value_unit = v0.get("value_unit")
            if v0.get("uncertainty") is not None and material.rel_uncertainty is None:
                material.rel_uncertainty = v0["uncertainty"]
            material.uncertainty_note = v0.get("coverage_factor") or material.uncertainty_note
        for field in ("pack_spec", "storage_condition", "usage_note", "min_sample_amount",
                      "traceability_info", "hazard_note"):
            if meta.get(field) and getattr(material, field) is None:
                setattr(material, field, meta[field])
    if not created_batch:
        if (material.verification_status or "") != "verified" and (material.verification_status or "") != "certificate_verified":
            material.verification_status = "certificate_verified"

    # 证书挂批次
    cert.batch_id = batch.id
    cert.verification_status = "verified"
    cert.data_source = "certificate"
    cert.issued_by = cert.issued_by or (norm["certificate"] or {}).get("issued_by")
    cert.cert_version = cert.cert_version or (norm["certificate"] or {}).get("cert_version")
    cert.issued_date = cert.issued_date or _to_date((norm["certificate"] or {}).get("issued_date") or bdata.get("certification_date"))
    cert.updated_by = user.actor_name
    ext.status = "confirmed"
    ext.confirmed_at = now()
    ext.confirmed_by = user.actor_name
    ext.confirmed_by_user_id = getattr(user, "user_id", None) or None

    # 库存卡：数量以实际盘点为准，先建待盘点卡（绝不臆造库存）
    stock = db.execute(select(Stock).where(Stock.batch_id == batch.id)).scalar_one_or_none()
    if stock is None:
        db.add(Stock(batch_id=batch.id, quantity=0, min_quantity=0,
                     quantity_status="pending_count", tracking_mode="bottle",
                     data_source="certificate"))
    record_audit(db, user, "certificate_confirm", "certificate", cert_id,
                 None, {"material_id": material.id, "batch_id": batch.id,
                        "batch_no": batch_no, "values_added": n_values},
                 reason="人工确认证书并正式建档")
    db.commit()
    return {"ok": True, "certificate_id": cert_id, "material_id": material.id,
            "batch_id": batch.id, "batch_no": batch_no,
            "batch_created": created_batch, "values_added": n_values,
            "stock_status": "pending_count", "stock_note": "库存待盘点：证书不能证明实际采购/库存数量，请通过 POST /api/stock/check 盘点确认"}


def reject(db: Session, cert_id: int, reason: str, user) -> dict:
    cert = db.get(Certificate, cert_id)
    if cert is None:
        raise HTTPException(404, "证书不存在")
    cert.verification_status = "rejected"
    cert.updated_by = user.actor_name
    ext = db.execute(
        select(CertificateExtraction).where(CertificateExtraction.certificate_id == cert_id)
        .order_by(CertificateExtraction.id.desc())
    ).scalars().first()
    if ext is not None:
        ext.status = "rejected"
        ext.reject_reason = reason
    record_audit(db, user, "certificate_reject", "certificate", cert_id,
                 None, {"reason": reason})
    db.commit()
    return {"ok": True, "certificate_id": cert_id, "status": "rejected", "reason": reason}


def _to_date(v) -> date | None:
    if v is None:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        raise HTTPException(400, f"日期格式错误：{v}，应为 YYYY-MM-DD")
