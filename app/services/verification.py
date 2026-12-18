# -*- coding: utf-8 -*-
"""人工核验请求服务（V2.3.2）

原则：
- 只有真实登录且有业务核验权限（管理员）的账号才能执行 confirm；
- 未经登录确认时只生成 pending 请求，不写 verified_by、不改 human_verified；
- confirm 时把该批次定值置为 human_verified，并写入 verified_by/verified_at/verified_basis/verified_note；
- 所有动作写 audit_log，保留修改前状态。
"""
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AuditLog, Batch, BatchValue, ManualVerificationRequest
from .audit import record_audit

# 与 fix_v23_data._STATUS_RANK 保持一致
_RANK = {
    "rejected": 0, "conflict": 1, "incomplete": 2, "pending_verification": 2,
    "pending": 2, "machine_extracted": 3, "source_checked": 4,
    "certificate_verified": 4, "verified": 5, "human_verified": 5,
}


def _worst_status(values) -> str:
    if not values:
        return "pending"
    worst_rank = min(_RANK.get(v.verification_status or "pending", 2) for v in values)
    if worst_rank >= 5:
        return "human_verified"
    for s, r in sorted(_RANK.items(), key=lambda kv: kv[1]):
        if r == worst_rank:
            return s
    return "pending"


def _require_real_login(user) -> None:
    if not settings.auth_enabled:
        raise HTTPException(400, "未启用登录鉴权，无法确认真实登录确认人；请启用 STD_AUTH_ENABLED=1 后再确认")
    if not getattr(user, "user_id", None):
        raise HTTPException(400, "当前不是真实登录账号，拒绝写入人工核验记录")


def create_request(db: Session, user, target_type: str, target_id: int,
                   basis: str, note: str | None = None) -> ManualVerificationRequest:
    target_type = (target_type or "batch").strip()
    if target_type != "batch":
        raise HTTPException(400, "目前仅支持按批次创建人工核验请求（target_type=batch）")
    batch = db.get(Batch, target_id)
    if batch is None:
        raise HTTPException(404, "批次不存在")
    values = db.execute(select(BatchValue).where(BatchValue.batch_id == batch.id)).scalars().all()
    if not values:
        raise HTTPException(400, "该批次没有定值，无法创建核验请求")
    req = ManualVerificationRequest(
        target_type="batch", target_id=batch.id, scope="batch_values",
        expected_count=len(values), target_ids=[v.id for v in values], status="pending",
        requested_basis=basis, requested_note=note,
        requested_by=(getattr(user, "username", None) or "system"),
        requested_at=datetime.now())
    db.add(req)
    db.flush()
    record_audit(db, user, "manual_verification_request", "batch", batch.id,
                 {"status": "none"},
                 {"request_id": req.id, "scope": "batch_values",
                  "expected_count": len(values), "basis": basis, "note": note},
                 reason=f"生成人工核验待确认请求：{basis}")
    return req


def confirm_request(db: Session, user, request_id: int,
                    basis: str | None = None, note: str | None = None) -> ManualVerificationRequest:
    _require_real_login(user)
    req = db.execute(select(ManualVerificationRequest)
                     .where(ManualVerificationRequest.id == request_id)
                     .with_for_update()).scalar_one_or_none()
    if req is None:
        raise HTTPException(404, "核验请求不存在")
    if req.status != "pending":
        raise HTTPException(409, f"该核验请求状态为 {req.status}，不能重复确认")
    if req.target_type != "batch":
        raise HTTPException(400, "仅支持批次级核验确认")
    batch = db.get(Batch, req.target_id)
    if batch is None:
        raise HTTPException(404, "批次不存在")
    q = select(BatchValue).where(BatchValue.batch_id == batch.id)
    if req.target_ids:
        q = q.where(BatchValue.id.in_(req.target_ids))
    values = db.execute(q).scalars().all()
    if not values:
        raise HTTPException(400, "待核验定值不存在")
    now = datetime.now()
    before = {
        "batch_verification_status": batch.verification_status,
        "values": [{"id": v.id, "verification_status": v.verification_status,
                    "verified_by": v.verified_by} for v in values],
    }
    use_basis = basis or req.requested_basis
    use_note = note if note is not None else req.requested_note
    for v in values:
        v.verification_status = "human_verified"
        v.verified_by = getattr(user, "username", None)
        v.verified_at = now
        v.verified_basis = use_basis
        v.verified_note = use_note
    new_batch_status = _worst_status(values)
    batch.verification_status = new_batch_status
    req.status = "confirmed"
    req.confirmed_by = getattr(user, "username", None)
    req.confirmed_by_user_id = getattr(user, "user_id", None) or None
    req.confirmed_at = now
    req.confirmed_basis = use_basis
    req.confirmed_note = use_note
    record_audit(db, user, "manual_verification_confirm", "batch", batch.id, before,
                 {"batch_verification_status": new_batch_status,
                  "confirmed_count": len(values), "verification_status": "human_verified",
                  "verified_by": getattr(user, "username", None),
                  "verified_basis": use_basis, "verified_note": use_note},
                 reason=f"人工核验确认：{use_basis}")
    return req


def reject_request(db: Session, user, request_id: int, reason: str) -> ManualVerificationRequest:
    _require_real_login(user)
    req = db.execute(select(ManualVerificationRequest)
                     .where(ManualVerificationRequest.id == request_id)
                     .with_for_update()).scalar_one_or_none()
    if req is None:
        raise HTTPException(404, "核验请求不存在")
    if req.status != "pending":
        raise HTTPException(409, f"该核验请求状态为 {req.status}，不能驳回")
    req.status = "rejected"
    req.rejected_by = getattr(user, "username", None)
    req.rejected_at = datetime.now()
    req.reject_reason = reason
    record_audit(db, user, "manual_verification_reject", "batch", req.target_id,
                 {"status": "pending"}, {"status": "rejected", "reject_reason": reason},
                 reason=f"驳回人工核验请求：{reason}")
    return req
