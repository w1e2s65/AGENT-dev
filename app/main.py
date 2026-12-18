"""FastAPI 入口：标准物质智能台账系统 —— 数据后端

启动：python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
文档：http://127.0.0.1:8000/docs （Swagger）
健康检查：GET /api/health
"""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from . import __version__
from .auth import auth_guard, auth_guard_get
from .clock import now
from .config import settings
from .database import engine
from .routers import (agent, alerts, audit, auth, batches, certificates,
                      containers, data_quality, devices, materials, projects,
                      purchase, stats, stock, unit_conversions, users,
                      verification)


async def _scheduler_loop():
    """每日定时预警检查：多进程靠 MySQL GET_LOCK 防重复调度"""
    from .services.alerts import run_scheduled_check
    last_date = None
    while True:
        try:
            await asyncio.sleep(30)
            t = now()
            if t.strftime("%H:%M") >= settings.alert_check_time and last_date != t.date():
                await asyncio.to_thread(run_scheduled_check)
                last_date = t.date()
        except asyncio.CancelledError:
            break
        except Exception:  # 调度异常不影响主服务
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    problems = settings.validate()
    if problems:
        raise RuntimeError("配置校验失败，拒绝启动：" + "；".join(problems))
    # 启动时连一下库，连不上直接报错，避免带病运行
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    task = None
    if settings.scheduler_enabled and settings.env != "test":
        task = asyncio.create_task(_scheduler_loop())
    yield
    if task is not None:
        task.cancel()


app = FastAPI(
    title="标准物质智能台账系统 - 数据后端",
    version=__version__,
    description="模块①数据库 + 模块②后端业务。Agent 组、前端组通过本 API 对接。",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=False,  # 使用 Bearer 令牌，不启用 Cookie 凭证，避免通配来源泄露凭证
)

# 登录接口无守卫；其余接口统一要求登录（鉴权开启时），细粒度权限在各自路由内声明
READ_GUARD = [Depends(auth_guard_get)]
WRITE_GUARD = [Depends(auth_guard)]

app.include_router(auth.router)
app.include_router(users.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(materials.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(batches.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(stock.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(containers.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(certificates.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(projects.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(devices.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(alerts.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(purchase.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(stats.router, dependencies=READ_GUARD)
app.include_router(audit.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(data_quality.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(verification.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(unit_conversions.router, dependencies=READ_GUARD + WRITE_GUARD)
app.include_router(agent.router, dependencies=READ_GUARD)


@app.get("/", tags=["系统"])
def root():
    return {"service": "stdmaterial-backend", "version": __version__,
            "docs": "/docs", "status": "running",
            "auth_enabled": settings.auth_enabled, "env": settings.env}


@app.get("/api/health", tags=["系统"], summary="后端健康检查（含数据库连接检查）")
def health():
    with engine.connect() as conn:
        db_ok = conn.execute(text("SELECT 1")).scalar() == 1
    return {
        "service": "stdmaterial-backend",
        "version": __version__,
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "unavailable",
        "auth_enabled": settings.auth_enabled,
        "env": settings.env,
        "scheduler_enabled": settings.scheduler_enabled,
        "server_time": datetime.now().isoformat(timespec="seconds"),
    }
