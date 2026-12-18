"""登录接口（F6）"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import (ROLE_NAMES, create_token, get_current_user, verify_password)
from ..clock import now
from ..database import get_db
from ..models import User
from ..schemas import LoginBody, LoginResult

router = APIRouter(prefix="/api/auth", tags=["登录"])


@router.post("/login", summary="登录获取令牌（鉴权开启时用）", response_model=LoginResult)
def login(body: LoginBody, db: Session = Depends(get_db)):
    u = db.execute(select(User).where(User.username == body.username)).scalar_one_or_none()
    if u is None:
        raise HTTPException(401, "用户名或密码错误")
    ok, upgraded = verify_password(body.password, u.password_hash, u.salt)
    if not ok:
        raise HTTPException(401, "用户名或密码错误")
    if u.status != 1:
        raise HTTPException(403, "该账号已停用，请联系管理员")
    if upgraded is not None:  # 旧格式哈希登录成功后自动升级为 PBKDF2
        u.password_hash = upgraded
        u.salt = None
    u.last_login_at = now()
    db.commit()
    return LoginResult(token=create_token(u.id, u.role),
                       user_id=u.id, username=u.username,
                       role=u.role, role_name=ROLE_NAMES.get(u.role, str(u.role)))


@router.get("/me", summary="当前登录用户（从可信身份获取，不信任请求体）")
def me(user=Depends(get_current_user)):
    return {
        "valid": user.user_id > 0,
        "user_id": user.user_id,
        "username": user.username,
        "role": user.role,
        "role_name": user.role_name,
        "real_name": user.real_name,
        "demo_mode": user.user_id == 0,
    }
