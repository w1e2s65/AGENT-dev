"""用户管理接口（F6，仅管理员）"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, ROLE_NAMES, hash_password, require_roles
from ..database import get_db
from ..models import User
from ..schemas import UserCreate, UserOut, UserResetPassword, UserUpdate
from ..services.audit import record_audit

router = APIRouter(prefix="/api/users", tags=["用户管理"])

admin_only = require_roles(ROLE_ADMIN)


def _out(u: User) -> UserOut:
    return UserOut(
        id=u.id, username=u.username, real_name=u.real_name, role=u.role,
        role_name=ROLE_NAMES.get(u.role, str(u.role)), status=u.status,
        last_login_at=u.last_login_at, created_at=u.created_at,
    )


@router.get("", summary="用户列表", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), user=Depends(admin_only)):
    return [_out(u) for u in db.execute(select(User).order_by(User.id)).scalars().all()]


@router.post("", summary="新增用户", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db), user=Depends(admin_only)):
    if db.execute(select(User).where(User.username == body.username)).scalar_one_or_none():
        raise HTTPException(409, f"用户名 {body.username} 已存在")
    u = User(username=body.username, password_hash=hash_password(body.password),
             salt=None, real_name=body.real_name, role=body.role, remark=body.remark)
    db.add(u)
    db.flush()
    record_audit(db, user, "user_create", "sys_user", u.id,
                 None, {"username": body.username, "role": body.role})
    db.commit()
    return _out(u)


@router.put("/{user_id}", summary="编辑用户（姓名/角色）", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db),
                user=Depends(admin_only)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "用户不存在")
    before = {"real_name": u.real_name, "role": u.role}
    changes = body.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(u, k, v)
    record_audit(db, user, "user_update", "sys_user", user_id, before,
                 {k: changes.get(k) for k in before if k in changes})
    db.commit()
    return _out(u)


@router.post("/{user_id}/disable", summary="停用用户（立即失去访问权限）", response_model=UserOut)
def disable_user(user_id: int, db: Session = Depends(get_db), user=Depends(admin_only)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "用户不存在")
    u.status = 2
    record_audit(db, user, "user_disable", "sys_user", user_id, {"status": 1}, {"status": 2})
    db.commit()
    return _out(u)


@router.post("/{user_id}/enable", summary="启用用户", response_model=UserOut)
def enable_user(user_id: int, db: Session = Depends(get_db), user=Depends(admin_only)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "用户不存在")
    u.status = 1
    record_audit(db, user, "user_enable", "sys_user", user_id, {"status": 2}, {"status": 1})
    db.commit()
    return _out(u)


@router.post("/{user_id}/reset-password", summary="重置密码", response_model=UserOut)
def reset_password(user_id: int, body: UserResetPassword, db: Session = Depends(get_db),
                   user=Depends(admin_only)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "用户不存在")
    u.password_hash = hash_password(body.new_password)
    u.salt = None
    record_audit(db, user, "user_reset_password", "sys_user", user_id,
                 None, {"password_changed": True})
    db.commit()
    return _out(u)
