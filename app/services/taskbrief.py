"""检定任务智能查询（F2 场景核心）：项目维度 / 设备维度任务一查（v2.1 修正可执行性判断）

状态机（material.status，与结构化字段一致）：
- material_disabled     物质停用
- pending_verification  档案待核验
- all_expired           全部批次过期
- pending_count         库存待盘点（未知数量不参与可用性）
- no_usable_batch       无可用批次（其他原因）
- usage_not_configured  未配置预计用量（有合格库存，但不能宣称数量满足）
- unit_mismatch         单位不兼容（不同计量单位不能直接求和）
- insufficient_stock    可用库存不足（0 < 可用 < 预计需求量）
- sufficient            库存充足（可用 >= expected_usage × task_quantity）

推荐规则：有效且已核验 → 满足项目技术要求 → 未过期（含开瓶实际截止=min(批次,开瓶)）
→ 库存足够 → FEFO 近效期优先 → 条件相同时优先已开封容器。
多容器合计满足而单个容器不足时，返回可执行的 allocation_plan。
"""
from datetime import date
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (USABLE_VERIFY_STATUSES, Batch, BatchValue, Container,
                      Device, DeviceMaterial, Material, Project, ProjectDevice,
                      ProjectMaterial, Stock)
from ..schemas import (AllocationItem, BatchBrief, ContainerBrief, DeviceOut,
                       DeviceTaskBrief, MaterialBrief, ProjectOut,
                       ProjectTaskBrief)
from .concentration import match_batch, parse_requirements
from .inventory import CONTAINER_STATUS_NAME, effective_expiry

STATUS_TEXT = {
    "material_disabled": "物质已停用",
    "pending_verification": "档案待核验",
    "machine_extracted": "定值为机器提取，待人工复核",
    "conflict": "数据存在冲突，待人工复核",
    "incomplete": "资料不完整，待补录核验",
    "rejected": "核验不通过",
    "all_expired": "全部批次已过期",
    "pending_count": "库存待盘点",
    "no_usable_batch": "无可用批次",
    "usage_not_configured": "未配置预计用量，无法确认数量满足",
    "unit_mismatch": "计量单位不兼容（不同单位不能直接求和）",
    "concentration_mismatch": "浓度/组分不满足任务要求",
    "insufficient_stock": "可用库存不足",
    "sufficient": "库存充足",
}

# 计数单位（瓶/支/盒等）之间不自动换算，见 app/services/units.py 统一处理


def _batch_brief(b: Batch, s: Stock, on: date) -> BatchBrief:
    expired = b.expiry_date is not None and b.expiry_date < on
    reasons: list[str] = []
    if b.status != 1:
        reasons.append("批次已停用")
    if (b.verification_status or "") not in USABLE_VERIFY_STATUSES:
        reasons.append("批次未完成核验")
    if b.expiry_date is None:
        reasons.append("批次有效期缺失")
    elif expired:
        reasons.append(f"批次已于 {b.expiry_date} 过期")
    if s.tracking_mode == "bottle" and (s.quantity_status or "") != "confirmed":
        reasons.append("库存待盘点")
    usable = not reasons and s.quantity > 0
    return BatchBrief(
        batch_id=b.id, batch_no=b.batch_no, expiry_date=b.expiry_date,
        days_to_expiry=None if b.expiry_date is None else (b.expiry_date - on).days,
        expired=expired, usable=usable, unusable_reasons=reasons,
        quantity=s.quantity, quantity_status=s.quantity_status,
        verification_status=b.verification_status, location=s.location,
    )


def _container_brief(c: Container, batch_usable: bool, on: date, eff: date | None) -> ContainerBrief:
    reasons: list[str] = []
    if not batch_usable:
        reasons.append("所属批次不可用")
    if c.status == 3:
        reasons.append("容器已耗尽")
    elif c.status == 4:
        reasons.append("容器已报废")
    elif c.status == 5:
        reasons.append("容器待盘点")
    if (c.quantity_status or "") != "confirmed":
        reasons.append("容器未完成盘点确认")
    if c.remaining_quantity <= 0:
        reasons.append("容器余量为 0")
    if eff is not None and eff < on:
        reasons.append(f"已于 {eff} 失效（批次/开瓶有效期）")
    usable = not reasons
    return ContainerBrief(
        container_id=c.id, container_code=c.container_code,
        remaining_quantity=c.remaining_quantity, quantity_unit=c.quantity_unit,
        status=c.status, status_name=CONTAINER_STATUS_NAME.get(c.status, str(c.status)),
        opened=c.status == 2, opened_expiry_date=c.opened_expiry_date,
        effective_expiry_date=eff, usable=usable,
        unusable_reasons=reasons, location=c.location,
    )


def build_material_brief(db: Session, m: Material, *, on: date,
                         usage_note: str | None = None, requirement_type: str = "required",
                         expected_usage: Decimal | None = None, usage_unit: str | None = None,
                         concentration_requirement: str | None = None,
                         task_quantity: int = 1) -> MaterialBrief:
    rows = db.execute(
        select(Batch, Stock).join(Stock, Stock.batch_id == Batch.id)
        .where(Batch.material_id == m.id).order_by(Batch.expiry_date)
    ).all()

    containers_by_batch: dict[int, list[Container]] = {}
    values_by_batch: dict[int, list[BatchValue]] = {}
    for b, _s in rows:
        containers_by_batch[b.id] = db.execute(
            select(Container).where(Container.batch_id == b.id).order_by(Container.id)
        ).scalars().all()
        values_by_batch[b.id] = db.execute(
            select(BatchValue).where(BatchValue.batch_id == b.id).order_by(BatchValue.id)
        ).scalars().all()

    briefs: list[BatchBrief] = []
    all_container_briefs: list[ContainerBrief] = []
    usable_batches: list[tuple[Batch, BatchBrief, list[ContainerBrief]]] = []
    for b, s in rows:
        bbrief = _batch_brief(b, s, on)
        cbriefs = []
        for c in containers_by_batch.get(b.id, []):
            eff = effective_expiry(b, c)
            cb = _container_brief(c, bbrief.usable, on, eff)
            if cb.usable and c.status not in (1, 2):
                cb.usable = False
                cb.unusable_reasons.append("容器状态不可领用")
            cbriefs.append(cb)
        all_container_briefs.extend(cbriefs)
        if s.tracking_mode == "container":
            usable_c = [cb for cb in cbriefs if cb.usable]
            bbrief.usable = bool(usable_c)
            if not usable_c:
                seen = set(bbrief.unusable_reasons)
                for cb in cbriefs:
                    for r in cb.unusable_reasons:
                        if r not in seen:
                            seen.add(r)
                            bbrief.unusable_reasons.append(r)
        briefs.append(bbrief)
        if bbrief.usable:
            usable_batches.append((b, bbrief, cbriefs))

    # ---------------- 浓度/组分要求 ----------------
    requirements = parse_requirements(concentration_requirement)
    if not requirements:
        concentration_status = "not_configured"
        concentration_note = "浓度要求未配置"
    else:
        matched, conc_reasons = _match_material(usable_batches, values_by_batch, requirements)
        if matched:
            concentration_status = "satisfied"
            concentration_note = "浓度/组分要求已满足"
        else:
            concentration_status = "mismatch"
            concentration_note = "；".join(conc_reasons)

    # ---------------- 状态判定 ----------------
    status: str
    if m.status != 1:
        status = "material_disabled"
    elif (m.verification_status or "") not in USABLE_VERIFY_STATUSES:
        status = "pending_verification"
    elif not usable_batches:
        all_reasons = []
        for bb in briefs:
            all_reasons.extend(bb.unusable_reasons)
        expired_all = all(bb.expired or "过期" in "".join(bb.unusable_reasons) for bb in briefs)
        if expired_all and briefs:
            status = "all_expired"
        elif any("待盘点" in r or "盘点确认" in r for r in all_reasons):
            status = "pending_count"
        elif any("核验" in r for r in all_reasons):
            status = "pending_verification"
        else:
            status = "no_usable_batch"
    elif concentration_status == "mismatch":
        status = "concentration_mismatch"
    else:
        need = Decimal(expected_usage) * task_quantity if expected_usage is not None else None
        if need is None:
            status = "usage_not_configured"
        else:
            available, avail_unit, note = _available_quantity(db, usable_batches, all_container_briefs,
                                                              usage_unit, m.id)
            if available <= 0:
                status = "unit_mismatch"
            elif available >= need:
                status = "sufficient"
            else:
                status = "insufficient_stock"

    # ---------------- 推荐（FEFO） ----------------
    rec_batch_id, rec_container_id, rec_reason = None, None, None
    if usable_batches:
        def _sort_key(item):
            b, bbrief, cbriefs = item
            s = db.execute(select(Stock).where(Stock.batch_id == b.id)).scalar_one()
            if s.tracking_mode == "container":
                effs = [cb.effective_expiry_date for cb in cbriefs if cb.usable]
                return min(effs) if effs else date.max
            return bbrief.expiry_date or date.max

        rec_b, rec_brief, rec_cbriefs = sorted(usable_batches, key=_sort_key)[0]
        rec_batch_id = rec_b.id
        s = db.execute(select(Stock).where(Stock.batch_id == rec_b.id)).scalar_one()
        if s.tracking_mode == "container":
            usable_c = sorted(
                [cb for cb in rec_cbriefs if cb.usable],
                key=lambda cb: (cb.effective_expiry_date or date.max, not cb.opened),
            )
            if usable_c:
                rec_container_id = usable_c[0].container_id
                c = usable_c[0]
                rec_reason = (f"近效期先用：批次 {rec_brief.batch_no} 于 {rec_brief.expiry_date} 到期；"
                              f"推荐容器 {c.container_code}（剩余 {c.remaining_quantity}{c.quantity_unit}"
                              f"{'，已开封优先利用' if c.opened else ''}）")
            else:
                rec_reason = f"近效期先用：批次 {rec_brief.batch_no} 于 {rec_brief.expiry_date} 到期"
        else:
            rec_reason = (f"近效期先用：批次 {rec_brief.batch_no} 于 {rec_brief.expiry_date} 到期，"
                          f"现存 {rec_brief.quantity} 瓶已盘点确认")

    # ---------------- 数量统计（与需求同单位，不混加） ----------------
    need = Decimal(expected_usage) * task_quantity if expected_usage is not None else None
    available: Decimal | None = None
    available_note = ""
    plan: list[AllocationItem] = []
    if usable_batches:
        available, available_note, plan = _quantity_with_plan(
            db, usable_batches, all_container_briefs, usage_unit, need or Decimal(0), m.id)

    usable_stock = Decimal(0)
    for b, bbrief, cbriefs in usable_batches:
        s = db.execute(select(Stock).where(Stock.batch_id == b.id)).scalar_one()
        if s.tracking_mode == "container":
            usable_stock += Decimal(sum(1 for cb in cbriefs if cb.usable))
        else:
            usable_stock += Decimal(s.quantity)

    return MaterialBrief(
        material_id=m.id, material_code=m.code, material_name=m.name,
        usage_note=usage_note, requirement_type=requirement_type,
        expected_usage=expected_usage, usage_unit=usage_unit,
        concentration_requirement=concentration_requirement,
        concentration_status=concentration_status,
        concentration_note=concentration_note,
        material_status=m.status, verification_status=m.verification_status,
        batches=briefs, containers=all_container_briefs,
        usable_stock=usable_stock,
        sufficient=(status == "sufficient"),
        status=status,
        required_quantity=need,
        available_quantity=available,
        allocation_plan=plan if status == "sufficient" else (plan if status == "insufficient_stock" else []),
        recommended_batch_id=rec_batch_id, recommended_container_id=rec_container_id,
        recommend_reason=rec_reason, shortage=not usable_batches,
    )


def _match_material(usable_batches, values_by_batch, requirements) -> tuple[bool, list[str]]:
    """任一可用批次满足全部浓度/组分要求即通过；否则返回首个不满足批次的原因。"""
    if not usable_batches:
        return False, ["无可用批次可供浓度匹配"]
    for b, _bb, _cb in usable_batches:
        ok, _ = match_batch(values_by_batch.get(b.id, []), requirements)
        if ok:
            return True, []
    _, reasons = match_batch(values_by_batch.get(usable_batches[0][0].id, []), requirements)
    return False, reasons


def _available_quantity(db: Session, usable_batches, container_briefs, usage_unit,
                        material_id) -> tuple[Decimal, str, str]:
    """与需求单位一致的可用数量（无换算依据的单位不混加，明确排除并说明）。
    返回 (数量, 单位, 说明)"""
    from .units import convert_quantity, normalize_unit, unit_dimension
    u = normalize_unit(usage_unit) or "瓶"
    total = Decimal(0)
    other = set()
    for b, bbrief, cbriefs in usable_batches:
        s = db.execute(select(Stock).where(Stock.batch_id == b.id)).scalar_one()
        if s.tracking_mode == "bottle":
            qty = convert_quantity(db, Decimal(s.quantity), "瓶", u, material_id)
            if qty is not None:
                total += qty
            else:
                other.add("瓶")
        else:
            for cb in cbriefs:
                if not cb.usable:
                    continue
                cu = cb.quantity_unit
                base = Decimal(1) if unit_dimension(cu) == "count" else cb.remaining_quantity
                qty = convert_quantity(db, base, cu, u, material_id)
                if qty is not None:
                    total += qty
                else:
                    other.add(cu or "?")
    note = f"另有 {'、'.join(sorted(other))} 单位库存，无换算依据不能直接相加，已排除" if other else ""
    return total, u, note


def _quantity_with_plan(db: Session, usable_batches, container_briefs, usage_unit,
                        need: Decimal, material_id) -> tuple[Decimal, str, list[AllocationItem]]:
    from .units import convert_quantity, normalize_unit, unit_dimension
    u = normalize_unit(usage_unit) or "瓶"
    total = Decimal(0)
    sources: list[AllocationItem] = []
    for b, bbrief, cbriefs in usable_batches:
        s = db.execute(select(Stock).where(Stock.batch_id == b.id)).scalar_one()
        if s.tracking_mode == "bottle":
            q = convert_quantity(db, Decimal(s.quantity), "瓶", u, material_id)
            if q is not None:
                total += q
                sources.append(AllocationItem(batch_id=b.id, quantity=q, quantity_unit=u,
                                             note=f"批次 {b.batch_no}"))
        else:
            for cb in sorted(cbriefs, key=lambda x: (x.effective_expiry_date or date.max, not x.opened)):
                if not cb.usable:
                    continue
                cu = cb.quantity_unit
                base = Decimal(1) if unit_dimension(cu) == "count" else cb.remaining_quantity
                q = convert_quantity(db, base, cu, u, material_id)
                if q is not None:
                    total += q
                    sources.append(AllocationItem(container_id=cb.container_id, quantity=q,
                                                  quantity_unit=u, note=f"容器 {cb.container_code}"))
    return total, "", _build_plan(sources, need)


def _build_plan(sources: list[AllocationItem], need: Decimal) -> list[AllocationItem]:
    """贪心分配：按 FEFO 顺序从多个来源凑足 need，单来源不足时明确需要多来源"""
    if need <= 0:
        return []
    plan: list[AllocationItem] = []
    remaining = need
    for src in sources:
        if remaining <= 0:
            break
        take = min(src.quantity, remaining)
        item = AllocationItem(container_id=src.container_id, batch_id=src.batch_id,
                              quantity=take, quantity_unit=src.quantity_unit, note=src.note)
        plan.append(item)
        remaining -= take
    return plan


def project_task_brief(db: Session, project_id: int, on: date,
                       task_quantity: int = 1) -> ProjectTaskBrief:
    p = db.get(Project, project_id)
    if p is None:
        raise HTTPException(404, "检定项目不存在")
    if p.status != 1:
        raise HTTPException(400, "该检定项目已停用")

    links = db.execute(
        select(ProjectMaterial, Material)
        .join(Material, ProjectMaterial.material_id == Material.id)
        .where(ProjectMaterial.project_id == project_id).order_by(ProjectMaterial.id)
    ).all()
    materials_out: list[MaterialBrief] = []
    missing: list[str] = []
    block_reasons: list[str] = []
    ready_reasons: list[str] = []
    for pm, m in links:
        brief = build_material_brief(
            db, m, on=on, usage_note=pm.usage_note,
            requirement_type=pm.requirement_type,
            expected_usage=pm.expected_usage, usage_unit=pm.usage_unit,
            concentration_requirement=pm.concentration_requirement,
            task_quantity=task_quantity,
        )
        materials_out.append(brief)
        if pm.requirement_type != "required":
            continue
        if brief.status == "sufficient":
            ready_reasons.append(f"物质「{m.name}」库存充足（可用 {brief.available_quantity}"
                                 f"{brief.usage_unit or '瓶'} ≥ 需求 {brief.required_quantity}）")
        else:
            reason = f"物质「{m.name}」{STATUS_TEXT.get(brief.status, brief.status)}"
            missing.append(reason)
            block_reasons.append(reason)
            if brief.status == "concentration_mismatch" and brief.concentration_note:
                block_reasons.append(f"物质「{m.name}」{brief.concentration_note}")
            if brief.status in ("insufficient_stock",):
                block_reasons.append(
                    f"物质「{m.name}」需求 {brief.required_quantity}{brief.usage_unit or '瓶'}，"
                    f"可用 {brief.available_quantity}，缺口 "
                    f"{brief.required_quantity - brief.available_quantity}")

    device_links = db.execute(
        select(ProjectDevice, Device)
        .join(Device, ProjectDevice.device_id == Device.id)
        .where(ProjectDevice.project_id == project_id).order_by(ProjectDevice.id)
    ).all()
    devices_out: list[dict] = []
    for pd_, d in device_links:
        cal_status, cal_note = _device_calibration_status(d, on)
        devices_out.append({
            "device_id": d.id, "name": d.name, "device_type": d.device_type,
            "relation_role": pd_.relation_role, "requirement_type": pd_.requirement_type,
            "status": d.status, "asset_no": d.asset_no, "model": d.model,
            "manufacturer": d.manufacturer, "serial_no": d.serial_no,
            "cert_valid_to": d.cert_valid_to,
            "assessment_cert_days": None if d.cert_valid_to is None else (d.cert_valid_to - on).days,
            "calibration_status": cal_status, "calibration_note": cal_note,
            "next_verification_date": d.next_verification_date,
        })
        if pd_.requirement_type != "required":
            continue
        if d.status != 1:
            block_reasons.append(f"设备「{d.name}」已停用")
        elif d.cert_valid_to is None:
            block_reasons.append(f"设备「{d.name}」考核证书有效期未登记")
        elif d.cert_valid_to < on:
            block_reasons.append(f"设备「{d.name}」考核证书已于 {d.cert_valid_to} 过期（按计划日期 {on}）")
        if cal_status == "expired":
            block_reasons.append(f"设备「{d.name}」校准/检定已过期（{d.next_verification_date}）")
        elif cal_status == "unknown":
            block_reasons.append(f"设备「{d.name}」校准/检定日期待补录，无法确认有效")
        else:
            ready_reasons.append(f"设备「{d.name}」考核证书与校准状态正常")

    if not links:
        block_reasons.append("该检定项目尚未配置任何标准物质，请先完成项目-物质关联配置")

    block_reasons = list(dict.fromkeys(block_reasons))
    missing = list(dict.fromkeys(missing))
    task_ready = not missing and not block_reasons
    if not links:
        summary = "项目配置缺失：该检定项目尚未配置任何标准物质，请先补充项目-物质关联。"
    elif task_ready:
        summary = f"项目「{p.name}」所需 {len(links)} 种标准物质全部满足用量要求，设备状态正常，可以开展本次任务。"
    else:
        summary = "本次任务暂不满足开展条件：" + "；".join(dict.fromkeys(missing + block_reasons)) + "。"

    return ProjectTaskBrief(
        project=ProjectOut.model_validate(p), planned_date=on, task_quantity=task_quantity,
        materials=materials_out, devices=devices_out, missing_required=missing,
        task_ready=task_ready, ready_reasons=ready_reasons, block_reasons=block_reasons,
        summary=summary,
    )


def _device_calibration_status(d: Device, on: date) -> tuple[str, str | None]:
    if d.next_verification_date is None:
        return "unknown", "校准/检定日期待补录（考核证书有效期不等同校准有效期）"
    days = (d.next_verification_date - on).days
    if days < 0:
        return "expired", f"校准/检定已于 {d.next_verification_date} 过期（{abs(days)} 天前）"
    return "valid", f"校准/检定有效期至 {d.next_verification_date}（剩余 {days} 天）"


def device_task_brief(db: Session, device_id: int, on: date | None = None,
                      task_quantity: int = 1) -> DeviceTaskBrief:
    """兼容并完善原有 GET /api/devices/{id}/task-brief（v2.1：与项目维度同一套判定）"""
    on = on or date.today()
    d = db.get(Device, device_id)
    if d is None:
        raise HTTPException(404, "仪器不存在")

    cert_ok, cert_note = True, None
    block_reasons: list[str] = []
    ready_reasons: list[str] = []
    if d.status != 1:
        cert_ok = False
        cert_note = "该检定装置已停用"
        block_reasons.append(f"设备「{d.name}」已停用")
    elif d.cert_valid_to is not None:
        days = (d.cert_valid_to - on).days
        if days < 0:
            cert_ok = False
            cert_note = f"考核证书已于 {d.cert_valid_to} 过期（{abs(days)} 天前），需复查"
            block_reasons.append(cert_note)
        elif days <= 90:
            cert_note = f"考核证书 {d.cert_valid_to} 到期，仅剩 {days} 天"
    elif d.cert_valid_to is None:
        block_reasons.append(f"设备「{d.name}」考核证书有效期未登记")

    cal_status, cal_note = _device_calibration_status(d, on)
    if cal_status == "expired":
        block_reasons.append(f"设备「{d.name}」校准/检定已过期（{d.next_verification_date}）")
    elif cal_status == "unknown":
        block_reasons.append(f"设备「{d.name}」校准/检定日期待补录，无法确认有效")
    else:
        ready_reasons.append(f"设备「{d.name}」考核证书与校准状态正常")

    links = db.execute(
        select(Material, DeviceMaterial)
        .join(DeviceMaterial, DeviceMaterial.material_id == Material.id)
        .where(DeviceMaterial.device_id == device_id).order_by(DeviceMaterial.id)
    ).all()
    materials_out = []
    shortage_names = []
    for m, dm in links:
        brief = build_material_brief(db, m, on=on, usage_note=dm.usage_note,
                                     requirement_type="required", task_quantity=task_quantity)
        materials_out.append(brief)
        if brief.status == "sufficient":
            ready_reasons.append(f"物质「{m.name}」库存充足")
        elif brief.status == "usage_not_configured":
            block_reasons.append(f"物质「{m.name}」未配置预计用量，无法确认数量满足")
        else:
            shortage_names.append(m.name)
            block_reasons.append(f"物质「{m.name}」{STATUS_TEXT.get(brief.status, brief.status)}")

    block_reasons = list(dict.fromkeys(block_reasons))
    ready_reasons = list(dict.fromkeys(ready_reasons))
    task_ready = not block_reasons

    if shortage_names:
        summary = (f"所需 {len(materials_out)} 种标准物质中，{len(shortage_names)} 种当前不可用"
                   f"（{'、'.join(shortage_names)}）；")
    elif materials_out:
        summary = f"所需 {len(materials_out)} 种标准物质均有可用批次；"
    else:
        summary = "该装置未配置任何标准物质；"
    summary += "检定装置状态正常。" if cert_ok else f"注意：{cert_note}"
    if cal_status != "valid":
        summary += f" 设备校准状态：{cal_note}。"

    return DeviceTaskBrief(
        device=DeviceOut.model_validate(d), planned_date=on,
        device_cert_ok=cert_ok, device_cert_note=cert_note,
        calibration_status=cal_status, calibration_note=cal_note,
        materials=materials_out, task_ready=task_ready,
        ready_reasons=ready_reasons, block_reasons=block_reasons, summary=summary)
