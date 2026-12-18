# -*- coding: utf-8 -*-
"""V2.3 开瓶使用规则与有效期统一计算（供库存/任务/预警/采购共用）。

统一业务时区：以服务器可信时间（app.clock.now）为准；普通用户请求体不得延长证书规定期限。
批次级规则覆盖物质级；未知规则不擅自解释为长期有效。
"""
from datetime import date, datetime, time, timedelta

from ..clock import now as server_now

SINGLE_USE = "single_use"
IMMEDIATE_USE = "immediate_use"
TIME_LIMITED = "time_limited"
REUSABLE = "reusable"
UNKNOWN = "unknown"
POLICIES = (SINGLE_USE, IMMEDIATE_USE, TIME_LIMITED, REUSABLE, UNKNOWN)


def opening_policy_of(material, batch) -> str:
    """批次级开瓶规则优先，其次物质级；均无则为 unknown。"""
    p = (batch.opening_policy if batch is not None and batch.opening_policy else
         (material.opening_policy if material is not None and material.opening_policy else UNKNOWN))
    return p if p in POLICIES else UNKNOWN


def opened_life_delta(material, batch) -> timedelta | None:
    """开瓶限时（天/小时/分钟 相加）；None 表示未配置限时。"""
    def pick(attr):
        bv = getattr(batch, attr, None) if batch is not None else None
        mv = getattr(material, attr, None) if material is not None else None
        return bv if bv is not None else mv
    d, h, m = pick("opened_shelf_life_days"), pick("opened_shelf_life_hours"), pick("opened_shelf_life_minutes")
    if d is None and h is None and m is None:
        return None
    return timedelta(days=d or 0, hours=h or 0, minutes=m or 0)


def batch_expiry_dt(batch) -> datetime | None:
    """批次有效期（仅日期）按“有效期当日结束”处理当日边界。"""
    if batch is None or batch.expiry_date is None:
        return None
    return datetime.combine(batch.expiry_date, time.max)


def effective_expiry_dt(batch, container=None, at: datetime | None = None) -> datetime | None:
    """实际有效截止时间 = 批次截止、开瓶截止中的最早者（精确到秒）。"""
    at = at or server_now()
    cands = []
    bdt = batch_expiry_dt(batch)
    if bdt is not None:
        cands.append(bdt)
    if container is not None:
        if getattr(container, "opened_expiry_at", None) is not None:
            cands.append(container.opened_expiry_at)
        elif getattr(container, "opened_expiry_date", None) is not None:
            cands.append(datetime.combine(container.opened_expiry_date, time.max))
    return min(cands) if cands else None


def compute_opened_expiry_at(material, batch, opened_at: datetime | None = None) -> datetime | None:
    """开瓶时计算开瓶截止时间（可信服务器时间 + 证书规则；不晚于批次有效期）。"""
    opened_at = opened_at or server_now()
    policy = opening_policy_of(material, batch)
    delta = opened_life_delta(material, batch)
    expiry = None
    if policy in (SINGLE_USE, IMMEDIATE_USE):
        # 一次性/立即使用：开瓶即视为使用起点，截止=开瓶时间（不得重复使用）
        expiry = opened_at
    elif delta is not None:
        expiry = opened_at + delta
    # 不得晚于批次有效期
    bdt = batch_expiry_dt(batch)
    if expiry is not None and bdt is not None and expiry > bdt:
        expiry = bdt
    elif expiry is None and bdt is not None:
        expiry = bdt
    return expiry
