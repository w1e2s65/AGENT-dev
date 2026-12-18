"""审计日志查询（F6）：append-only，普通接口不可修改/删除"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, require_roles
from ..database import get_db
from ..models import AuditLog
from ..schemas import AuditLogOut

router = APIRouter(prefix="/api/audit", tags=["审计"])

admin_only = require_roles(ROLE_ADMIN)


@router.get("/logs", summary="审计日志列表（管理员；仅查询，无修改/删除接口）",
            response_model=list[AuditLogOut])
def list_audit_logs(
    action: str = Query("", description="按操作类型过滤，如 stock_out/certificate_confirm"),
    target_type: str = Query("", description="目标类型：material/batch/stock/certificate/device/project/user"),
    target_id: int = Query(0, description="目标id"),
    username: str = Query("", description="按操作人过滤"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    request_id: str = Query("", description="按请求幂等ID过滤"),
    limit: int = Query(200, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user=Depends(admin_only),
):
    q = select(AuditLog)
    if action:
        q = q.where(AuditLog.action == action)
    if target_type:
        q = q.where(AuditLog.target_type == target_type)
    if target_id:
        q = q.where(AuditLog.target_id == target_id)
    if username:
        q = q.where(AuditLog.username_snapshot.like(f"%{username}%"))
    if request_id:
        q = q.where(AuditLog.request_id == request_id)
    if date_from:
        q = q.where(AuditLog.created_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        q = q.where(AuditLog.created_at <= datetime.combine(date_to, datetime.max.time()))
    return db.execute(q.order_by(AuditLog.id.desc()).offset(offset).limit(limit)).scalars().all()


@router.get("/actions", summary="审计动作清单")
def list_actions():
    return {
        "actions": [
            "material_create/update/disable/enable/delete",
            "batch_create/update/disable/enable/delete",
            "batch_value_create/delete",
            "stock_in", "stock_out", "stock_consume", "stock_check",
            "stock_scrap", "stock_adjust", "stock_convert_containers",
            "container_create", "container_open",
            "certificate_upload/extraction/confirm/reject",
            "device_create/update/disable/enable", "device_certificate_upload",
            "project_create/update/disable/enable/delete",
            "project_material_link/unlink", "project_device_link/unlink",
            "user_create/update/disable/enable/reset_password",
            "purchase_in_transit_create/arrive",
        ],
        "note": "历史流水(stock_log)与审计日志(audit_log)均为 append-only，系统不提供修改/删除接口",
    }
