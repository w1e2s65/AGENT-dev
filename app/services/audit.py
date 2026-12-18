"""统一审计记录（F6）：与业务变更在同一数据库事务内写入。

调用方式（在业务函数内，业务尚未 commit 前）：
    record_audit(db, user, action="stock_out", target_type="batch", target_id=b.id,
                 before={"quantity": 5}, after={"quantity": 3}, reason="...", request_id=rid)
随后由业务函数统一 db.commit()，保证流水与审计同事务、同生共死。
"""
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import AuditLog


def _trim(data, max_len: int = 4000) -> dict | None:
    if data is None:
        return None
    return {str(k)[:64]: str(v)[:max_len] for k, v in data.items()} if isinstance(data, dict) else {"value": str(data)[:max_len]}


def record_audit(
    db: Session,
    user,
    action: str,
    target_type: str | None,
    target_id: int | None,
    before: dict | None = None,
    after: dict | None = None,
    reason: str | None = None,
    request_id: str | None = None,
    source: str = "api",
) -> AuditLog:
    log = AuditLog(
        user_id=getattr(user, "user_id", None) or None,
        username_snapshot=getattr(user, "username", None),
        action=action,
        target_type=target_type,
        target_id=target_id,
        before_data=_trim(before),
        after_data=_trim(after),
        reason=reason,
        request_id=request_id,
        source=source,
    )
    db.add(log)
    return log


def changed_fields(old: dict, new: dict) -> tuple[dict, dict]:
    """从旧/新完整字段中抽出发生变化的字段，用于审计留痕"""
    before, after = {}, {}
    for key in set(old) | set(new):
        ov, nv = old.get(key), new.get(key)
        if ov != nv:
            before[key] = ov
            after[key] = nv
    return before, after
