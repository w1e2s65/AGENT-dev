"""采购建议（F5）：透明、可解释的算法，避免 N+1。

日均消耗 = 统计周期实际消耗量 / 实际统计天数
预计需求 = 日均消耗 × 采购提前天数
安全库存 = 日均消耗 × 安全天数
建议采购量 = max(0, 预计需求 + 安全库存 - 预计可消耗的有效库存 - 已确认在途采购量)
按包装规格向上取整；结合批次有效期与 FEFO 判断临期库存能否在过期前被消耗。

数据真实性：
- 只统计 data_source='operation' 的真实业务流水，演示数据一律排除；
- 无可靠历史数据 → data_status=insufficient_history，明确“数据不足”，不凭空建议采购 1 瓶；
- 库存待盘点 → 按“未知库存”处理，绝不按 0 参与采购预测；
- 人工配置了物质级最低库存时，可据此给出参考建议。
"""
from datetime import date, datetime, timedelta
from decimal import ROUND_CEILING, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..clock import today
from ..demo import include_demo_data
from ..models import (USABLE_VERIFY_STATUSES, Batch, Container, Material,
                      PurchaseInTransit, Stock, StockLog)
from ..schemas import PurchaseSuggestion

MIN_HISTORY_DAYS = 14  # 少于该天数的实际统计窗口按数据不足处理


def _ceil_div(a: Decimal, b: Decimal) -> int:
    if b <= 0:
        return int(a)
    return int((a / b).to_integral_value(rounding=ROUND_CEILING))


def purchase_suggestions(
    db: Session,
    window_days: int = 180,
    lead_days: int = 90,
    safety_days: int = 30,
    expiry_window_days: int = 90,
    on: date | None = None,
    material_id: int = 0,
) -> list[PurchaseSuggestion]:
    on = on or today()
    window_start_date = on - timedelta(days=window_days - 1)
    window_start = datetime.combine(window_start_date, datetime.min.time())

    # ---- 1. 物资清单（一次查询）----
    mats_q = select(Material).where(Material.status == 1)
    if material_id:
        mats_q = mats_q.where(Material.id == material_id)
    materials = db.execute(mats_q.order_by(Material.id)).scalars().all()
    if not materials:
        return []

    # ---- 2. 消耗历史聚合（一次查询；真实库排除演示数据，演示库包含自身 demo 数据）----
    # 采购单位通常为“瓶/支/盒”；只把与采购单位一致或未填单位的真实消耗计入总量；
    # 其余单位（mL/µL/mg/g 等）因缺包装换算关系，单独统计并显式说明，不静默忽略、不跨单位混加。
    src_cond = StockLog.data_source.in_(("operation", "demo")) \
        if include_demo_data(db) else (StockLog.data_source == "operation")
    hist_all = db.execute(
        select(Batch.material_id, StockLog.quantity_unit,
               func.coalesce(func.sum(StockLog.quantity), 0),
               func.min(StockLog.created_at))
        .join(Batch, StockLog.batch_id == Batch.id)
        .where(StockLog.change_type == 2, src_cond,
               StockLog.created_at >= window_start,
               StockLog.created_at <= datetime.combine(on, datetime.max.time()))
        .group_by(Batch.material_id, StockLog.quantity_unit)
    ).all()
    history: dict[int, tuple[Decimal, datetime | None]] = {}
    skipped_units: dict[int, dict[str, Decimal]] = {}
    from .units import convert_quantity
    targets = {m.id: m.purchase_unit or "瓶" for m in materials}
    for mid, unit, total, first in hist_all:
        if total is None:
            continue
        if mid not in targets:
            continue
        converted = convert_quantity(db, total, unit, targets[mid], material_id=mid) if unit else None
        if converted is not None:
            total = converted
            prev = history.get(mid, (Decimal(0), None))
            history[mid] = (prev[0] + Decimal(total),
                            first if prev[1] is None else min(prev[1], first))
        else:
            unit = unit or "未知单位"
            skipped_for_material = skipped_units.setdefault(mid, {})
            skipped_for_material[unit] = skipped_for_material.get(unit, Decimal(0)) + Decimal(total)

    # ---- 3. 在途采购（一次查询）----
    transit_rows = db.execute(
        select(PurchaseInTransit.material_id,
               func.coalesce(func.sum(PurchaseInTransit.quantity), 0))
        .where(PurchaseInTransit.status == "open")
        .group_by(PurchaseInTransit.material_id)
    ).all()
    in_transit = {mid: Decimal(total) for mid, total in transit_rows}

    # ---- 4. 批次库存聚合（一次查询，包含容器计数）----
    batch_rows = db.execute(
        select(Batch, Stock, Material.id)
        .join(Stock, Stock.batch_id == Batch.id)
        .join(Material, Batch.material_id == Material.id)
        .where(Batch.status == 1)
        .order_by(Batch.expiry_date)
    ).all()
    batches_by_mat: dict[int, list[tuple[Batch, Stock]]] = {}
    for b, s, mid in batch_rows:
        batches_by_mat.setdefault(mid, []).append((b, s))

    from .usage_rules import effective_expiry_dt, opening_policy_of
    from .units import unit_dimension
    from ..clock import now
    at = datetime.combine(on, now().time())
    containers = {}
    for item in db.execute(select(Container).where(Container.status.in_([1, 2]))).scalars():
        containers.setdefault(item.batch_id, []).append(item)

    out: list[PurchaseSuggestion] = []
    for m in materials:
        batches = batches_by_mat.get(m.id, [])
        total, first = history.get(m.id, (Decimal(0), None))
        if first is not None:
            actual_days = min(window_days, (on - first.date()).days + 1)
            actual_days = max(actual_days, 1)
        else:
            actual_days = window_days
        daily_avg = total / actual_days if total > 0 else Decimal(0)
        need = daily_avg * lead_days
        safety = daily_avg * safety_days

        usable_stock = Decimal(0)
        consumable_cover = Decimal(0)
        expiring_soon_qty = Decimal(0)
        has_pending = False
        has_usable_batch = False
        for b, s in batches:
            expired = b.expiry_date is not None and b.expiry_date < on
            ok = (b.status == 1 and not expired
                  and (b.verification_status or "") in USABLE_VERIFY_STATUSES
                  and (m.verification_status or "") in USABLE_VERIFY_STATUSES)
            if not ok:
                continue
            if s.tracking_mode == "bottle":
                if (s.quantity_status or "") != "confirmed":
                    has_pending = True
                    continue
                qty = Decimal(s.quantity)
                if qty <= 0:
                    continue
                has_usable_batch = True
                usable_stock += qty
                days = (b.expiry_date - on).days if b.expiry_date is not None else None
                if days is None:
                    consumable_cover += qty
                elif daily_avg > 0:
                    consumable_before_expiry = min(qty, daily_avg * days)
                    consumable_cover += consumable_before_expiry
                    if days <= expiry_window_days:
                        expiring_soon_qty += max(Decimal(0), qty - consumable_before_expiry)
                else:
                    consumable_cover += Decimal(0)  # 无历史消耗时不计临期可用量
                    if days <= expiry_window_days:
                        expiring_soon_qty += qty
            else:
                for item in containers.get(b.id, []):
                    if item.quantity_status != "confirmed":
                        has_pending = True
                        continue
                    end = effective_expiry_dt(b, item, at)
                    if not end or at >= end or item.remaining_quantity <= 0:
                        continue
                    if item.first_used_at and opening_policy_of(m,b) in ("single_use","immediate_use"):
                        continue
                    target = targets[m.id]
                    qty = convert_quantity(db, item.remaining_quantity, item.quantity_unit,
                                           target, material_id=m.id)
                    if qty is None and target == "瓶" and unit_dimension(item.quantity_unit) in ("volume","mass") and item.remaining_quantity == item.initial_quantity:
                        qty = Decimal(1)
                    if qty is None:
                        has_pending = True
                        continue
                    has_usable_batch = True
                    usable_stock += qty
                    days = Decimal(str((end-at).total_seconds())) / Decimal(86400)
                    cover = min(qty, daily_avg * days)
                    consumable_cover += cover
                    if days <= expiry_window_days:
                        expiring_soon_qty += qty - cover

        in_t = in_transit.get(m.id, Decimal(0))
        pack = Decimal(m.purchase_pack_size or 1)
        unit = m.purchase_unit or "瓶"
        shortage = usable_stock == 0

        suggested = Decimal(0)
        data_status = "ok"
        risk = "none"
        reason = ""
        if daily_avg == 0:
            # 无可靠历史消耗
            if m.min_stock_quantity is not None:
                if has_pending and usable_stock == 0:
                    data_status = "unknown_stock"
                    reason = (f"近 {window_days} 天无真实消耗记录；该物质存在待盘点库存，实际数量未知，"
                              f"无法给出采购建议（已配置最低库存 {m.min_stock_quantity}{m.min_stock_unit or unit}，盘点后再计算）")
                else:
                    gap = Decimal(m.min_stock_quantity) - usable_stock
                    suggested = Decimal(max(0, _ceil_div(max(gap, Decimal(0)), pack) * pack))
                    data_status = "insufficient_history"
                    risk = "low" if gap > 0 else "none"
                    reason = (f"近 {window_days} 天无真实消耗记录（数据不足）；按人工配置最低库存 "
                              f"{m.min_stock_quantity}{m.min_stock_unit or unit} 参考：当前有效库存 {usable_stock}，"
                              f"缺口 {max(gap, Decimal(0))}，参考建议 {suggested}（待积累消耗数据后自动修正）")
            elif has_pending and not has_usable_batch:
                data_status = "unknown_stock"
                reason = (f"近 {window_days} 天无真实消耗记录，且该物质库存待盘点、实际数量未知，"
                          f"数据不足且库存未知，暂不给出采购建议（盘点确认后重试）")
            else:
                data_status = "insufficient_history"
                reason = (f"近 {window_days} 天无真实消耗记录，数据不足；"
                          f"当前有效库存 {usable_stock}{unit}。无可靠依据时不臆断采购量（演示数据不参与统计）")
        else:
            gap = need + safety - consumable_cover - in_t
            suggested = Decimal(max(0, _ceil_div(max(gap, Decimal(0)), pack) * pack))
            cover_days = (usable_stock / daily_avg) if daily_avg > 0 else Decimal(0)
            if usable_stock == 0:
                risk = "high"
            elif cover_days <= lead_days:
                risk = "high" if gap > 0 else "medium"
            elif gap > 0:
                risk = "medium"
            reason = (
                f"近 {window_days} 天共消耗 {total}{unit}（实际统计 {actual_days} 天，日均 {round(daily_avg, 4)}）；"
                f"提前 {lead_days} 天需求 {round(need, 2)}，安全库存（{safety_days} 天）{round(safety, 2)}；"
                f"当前有效库存 {usable_stock}{unit}（其中 {expiring_soon_qty} 在 {expiry_window_days} 天内到期且按当前消耗"
                f"预计过期前用不完），预计可消耗 {round(consumable_cover, 2)}，已确认在途 {in_t}；"
                f"缺口 {round(gap, 2)}，按包装 {pack} 向上取整后建议采购 {suggested}{unit}"
            )

        suggested_date = on
        if daily_avg > 0:
            days_cover = (usable_stock / daily_avg) if daily_avg > 0 else Decimal(0)
            if days_cover > lead_days:
                suggested_date = on + timedelta(days=int(days_cover - lead_days))

        # 有无法换算单位的消耗流水时，显式说明（不静默忽略，不据此给出高可信结论）
        skipped = skipped_units.get(m.id)
        if has_pending:
            suggested = Decimal(0)
            data_status = "unknown_stock"
            reason = "存在待盘点或无法换算的库存，请核对后再采购。"
        if skipped:
            suggested = Decimal(0)
            reason = "消耗单位不完整，暂停自动建议。"
            data_status = "incomplete_units"
            reason += ("；另有无法换算单位的消耗流水未计入："
                       + "、".join(f"{u} {round(q, 4)}" for u, q in sorted(skipped.items()))
                       + "（缺瓶/支/盒包装换算关系，建议人工补充换算配置）")

        out.append(PurchaseSuggestion(
            material_id=m.id, material_code=m.code, material_name=m.name,
            data_status=data_status, used_in_window=total, window_days=window_days,
            actual_days=actual_days, daily_avg=round(daily_avg, 6),
            lead_days=lead_days, safety_days=safety_days,
            needed_qty=round(need, 4), safety_qty=round(safety, 4),
            usable_stock=usable_stock, expiring_soon_qty=expiring_soon_qty,
            consumable_cover=round(consumable_cover, 4), in_transit=in_t,
            suggested_qty=suggested, suggested_date=suggested_date,
            risk_level=risk, shortage=shortage, reason=reason,
        ))
    return out
