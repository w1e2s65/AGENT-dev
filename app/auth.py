"""鉴权与权限（F6）：

- 角色：1=管理员（全部权限） 2=操作员（日常入库/领用/开瓶/使用记录/授权查询） 3=查询员（只读）
- 令牌：HMAC-SHA256 签名，12 小时有效；每次请求都会重新加载用户，
  停用账户立即失效、角色以数据库为准（不信任令牌内的角色）。
- 密码：PBKDF2-SHA256（26 万次迭代）；兼容旧版 sha256(salt+密码) 的存量账号，
  老账号登录成功后自动升级为 PBKDF2。
- 操作人：一律取登录用户（get_current_user），不信任请求体中的 operator 字段；
  请求体可填写 handled_by（实际经手人），与系统操作人分开留痕。
- 本地演示：STD_DEMO_MODE=1 且未启用鉴权时，以本地演示账号放行（明确隔离的演示配置，
  与正式鉴权环境隔离，生产环境禁止）。
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .clock import now
from .config import AUTH_SECRET, settings
from .database import get_db

ROLE_ADMIN, ROLE_OPERATOR, ROLE_VIEWER = 1, 2, 3
ROLE_NAMES = {1: "管理员", 2: "操作员", 3: "查询员"}

PBKDF2_ITERATIONS = 260_000
PBKDF2_PREFIX = "pbkdf2_sha256$"


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("ascii"), PBKDF2_ITERATIONS
    )
    return f"{PBKDF2_PREFIX}{PBKDF2_ITERATIONS}${salt}${digest.hex()}"


def _legacy_hash(password: str, salt: str) -> str:
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


def verify_password(password: str, stored: str, salt: str | None) -> tuple[bool, str | None]:
    """返回 (是否通过, 若为旧格式则返回升级后的新哈希)"""
    if stored and stored.startswith(PBKDF2_PREFIX):
        try:
            _, iterations, stored_salt, stored_hash = stored.split("$")
            digest = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), stored_salt.encode("ascii"), int(iterations)
            )
            return hmac.compare_digest(digest.hex(), stored_hash), None
        except ValueError:
            return False, None
    # 旧格式 sha256(salt+password)
    if salt and stored and hmac.compare_digest(_legacy_hash(password, salt), stored):
        return True, hash_password(password)
    return False, None


def create_token(user_id: int, role: int) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({
        "uid": user_id,
        "iat": int(time.time()),
        "exp": int(time.time()) + settings.token_hours * 3600,
    }).encode()).decode()
    sig = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def decode_token(token: str) -> dict:
    try:
        payload, sig = token.rsplit(".", 1)
        expect = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expect):
            raise ValueError("bad signature")
        data = json.loads(base64.urlsafe_b64decode(payload))
        if data.get("exp", 0) < time.time():
            raise ValueError("expired")
        if "uid" not in data:
            raise ValueError("bad payload")
        return data
    except Exception:
        raise HTTPException(401, "令牌无效或已过期，请重新登录")


class CurrentUser:
    """可信用户上下文：user_id=0 表示未启用鉴权时的本地演示身份"""

    def __init__(self, user_id: int, username: str, role: int, real_name: str | None = None):
        self.user_id = user_id
        self.username = username
        self.role = role
        self.real_name = real_name

    @property
    def role_name(self) -> str:
        return ROLE_NAMES.get(self.role, str(self.role))

    @property
    def actor_name(self) -> str:
        return self.real_name or self.username


def get_current_user(request: Request, db: Session = Depends(get_db)) -> CurrentUser:
    """统一取可信用户。未启用鉴权时返回本地演示身份（仅限演示配置）。"""
    if not settings.auth_enabled:
        if not settings.demo_mode:
            raise HTTPException(503, "鉴权未启用且非演示模式，服务配置异常")
        return CurrentUser(0, "local_demo", ROLE_ADMIN, "本地演示")

    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "未登录：请先调用 /api/auth/login 获取令牌")
    data = decode_token(auth[7:])
    user = db.get(__import__("app.models", fromlist=["User"]).User, data["uid"])
    if user is None:
        raise HTTPException(401, "账号不存在，请重新登录")
    if user.status != 1:
        raise HTTPException(403, "该账号已停用，请联系管理员")
    return CurrentUser(user.id, user.username, user.role, user.real_name)


def require_roles(*roles: int):
    """路由依赖工厂：要求登录用户具备指定角色之一（角色号越小权限越大，附加继承管理员）"""
    allowed = set(roles) | {ROLE_ADMIN}

    def dep(user: CurrentUser = Depends(get_current_user)):
        if user.role not in allowed:
            need = "、".join(ROLE_NAMES.get(r, str(r)) for r in roles)
            raise HTTPException(403, f"{user.role_name} 无权执行该操作，需要角色：{need}")
        return user

    return dep


def auth_guard(request: Request, user: CurrentUser = Depends(get_current_user)):
    """向后兼容的守卫：鉴权启用时统一要求登录且账户在用（细粒度权限由 require_roles 控制）。"""
    return user


def auth_guard_get(request: Request, user: CurrentUser = Depends(get_current_user)):
    """GET 守卫：与写守卫一致地校验登录与账户状态（文件访问等统一权限）。"""
    return user
