# -*- coding: utf-8 -*-
"""人工核验请求接口（V2.3.2）：
- 待确认请求查询（登录即可）
- 创建待确认请求（管理员）
- 确认/驳回（管理员；必须真实登录，确认人取当前登录账号，不接收请求体指定核验人）
"""
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, require_roles
from ..database import get_db
from ..models import ManualVerificationRequest
from ..schemas import (ManualVerificationConfirmBody, ManualVerificationCreate,
                       ManualVerificationOut, ManualVerificationRejectBody)
from ..services import verification as ver_svc

router = APIRouter(prefix="/api/verification", tags=["人工核验"])

admin_only = require_roles(ROLE_ADMIN)


@router.get("/requests", summary="人工核验请求列表（待确认/已确认/已驳回）",
            response_model=list[ManualVerificationOut])
def list_requests(status: str = Query("", description="按状态过滤：pending/confirmed/rejected；空=全部"),
                  target_type: str = Query("", description="对象类型过滤，如 batch"),
                  target_id: int = Query(0, description="对象ID过滤，0=全部"),
                  db: Session = Depends(get_db)):
    q = select(ManualVerificationRequest)
    if status:
        q = q.where(ManualVerificationRequest.status == status)
    if target_type:
        q = q.where(ManualVerificationRequest.target_type == target_type)
    if target_id:
        q = q.where(ManualVerificationRequest.target_id == target_id)
    return db.execute(q.order_by(ManualVerificationRequest.id.desc())).scalars().all()


@router.get("/requests/{request_id}", summary="人工核验请求详情",
            response_model=ManualVerificationOut)
def get_request(request_id: int, db: Session = Depends(get_db)):
    req = db.get(ManualVerificationRequest, request_id)
    if req is None:
        raise HTTPException(404, "核验请求不存在")
    return req


@router.post("/requests", summary="创建人工核验待确认请求（管理员；不改核验状态）")
def create_request(body: ManualVerificationCreate, db: Session = Depends(get_db),
                   user=Depends(admin_only)):
    req = ver_svc.create_request(db, user, body.target_type, body.target_id,
                                 body.basis, body.note)
    db.commit()
    return {"ok": True, "request_id": req.id, "status": req.status}


@router.post("/requests/{request_id}/confirm",
             summary="确认人工核验（管理员；确认人=当前登录账号，写入 human_verified 与审计）",
             response_model=ManualVerificationOut)
def confirm_request(request_id: int, body: ManualVerificationConfirmBody | None = None,
                    db: Session = Depends(get_db), user=Depends(admin_only)):
    req = ver_svc.confirm_request(db, user, request_id,
                                  body.basis if body else None,
                                  body.note if body else None)
    db.commit()
    db.refresh(req)
    return req


@router.post("/requests/{request_id}/reject", summary="驳回人工核验请求（管理员）",
             response_model=ManualVerificationOut)
def reject_request(request_id: int, body: ManualVerificationRejectBody = Body(...),
                   db: Session = Depends(get_db), user=Depends(admin_only)):
    req = ver_svc.reject_request(db, user, request_id, body.reason)
    db.commit()
    db.refresh(req)
    return req
