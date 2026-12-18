"""数据质量接口（V2.2）：总体统计 / 问题列表（分页、筛选）。

- 只读：基于 app/services/data_quality 动态计算，不修改业务数据库。
- 权限：管理员（数据质量明细包含文件路径等敏感信息）。
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..auth import ROLE_ADMIN, require_roles
from ..database import get_db
from ..services.data_quality import run_checks, summarize

router = APIRouter(prefix="/api/data-quality", tags=["数据质量"])

admin_only = require_roles(ROLE_ADMIN)


@router.get("/summary", summary="数据质量总体统计")
def data_quality_summary(db: Session = Depends(get_db), user=Depends(admin_only)):
    issues = run_checks(db)
    return {"summary": summarize(issues),
            "levels": {"P0": "严重错误", "P1": "数据缺失或业务风险",
                       "P2": "需要完善", "INFO": "提示"}}


@router.get("/issues", summary="数据问题列表（分页、筛选）")
def data_quality_issues(
    level: str = Query("", description="按级别筛选：P0/P1/P2/INFO，空=全部"),
    check: str = Query("", description="按检查项筛选，如 cert_attachment_missing"),
    page: int = Query(1, ge=1, description="页码，从1开始"),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db), user=Depends(admin_only),
):
    issues = run_checks(db)
    if level:
        issues = [x for x in issues if x["level"] == level]
    if check:
        issues = [x for x in issues if x["check"] == check]
    total = len(issues)
    start = (page - 1) * page_size
    return {
        "total": total, "page": page, "page_size": page_size,
        "summary": summarize(issues),
        "items": issues[start:start + page_size],
    }
