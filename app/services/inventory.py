"""库存业务核心（F2）：

- 库存事实来源：
    * tracking_mode='bottle'：stock.quantity 是唯一事实来源（整瓶/整支/整盒）
    * tracking_mode='container'：container 表明细是唯一事实来源，
      stock.quantity 只是“在册容器数量缓存”，由本模块统一维护，禁止其他路径直接改。
- 所有变动：事务 + 行锁(FOR UPDATE) + 防负库存 + request_id 幂等 + 失败回滚 + 同事务审计。
- 幂等规则：相同 request_id 且业务参数一致 → 返回原始结果（duplicate=true）；
  相同 request_id 但参数不一致 → 409 冲突，绝不静默返回成功。
- 合规校验：停用物质/停用批次/过期批次/开瓶失效容器/已报废/已耗尽/未盘点/未核验均禁止正常使用。
"""
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..clock import now, today
from ..config import settings
from ..models import (USABLE_VERIFY_STATUSES, Batch, Container, Material, Stock,
                      StockLog)
from ..schemas import StockChangeResult
from .audit import record_audit

CHANGE_TYPE_NAME = {1: "入库", 2: "领用", 3: "报废", 4: "调整", 5: "盘点", 6: "开瓶"}

CONTAINER_STATUS_NAME = {1: "未开封", 2: "使用中", 3: "已耗尽", 4: "已报废", 5: "待盘点"}


# ---------------------------------------------------------------- 幂等（v2.1：完整业务参数一致性）
def _canonical_key(params: dict) -> str:
    """把业务参数规范化为稳定字符串再哈希。参数包括类型、对象、数量、任务、单位、用途、经手人、原因等。"""

    def norm(v):
        if isinstance(v, Decimal):
            return str(v)
        if isinstance(v, date):
            return v.isoformat()
        if isinstance(v, bool):
            return "1" if v else "0"
        if v is None:
            return None
        return str(v)

    payload = {k: norm(params[k]) for k in sorted(params)}
    return hashlib.sha1(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _idempotency_guard(db: Session, request_id: str | None, params: dict) -> StockLog | None:
    """返回已存在的流水（业务参数一致时）；参数不一致抛 409。

    v2.1：比较存储的 idempotency_key（完整业务参数哈希），覆盖任务/单位/用途/经手人/原因等字段。
    历史流水（迁移前无 idempotency_key）保持宽松兼容：同 request_id 重试直接返回原始结果，
    避免旧请求重试报错。
    """
    if not request_id:
        return None
    exist = db.execute(
        select(StockLog).where(StockLog.request_id == request_id)
    ).scalar_one_or_none()
    if exist is None:
        return None
    if exist.idempotency_key is None:
        return exist  # 历史流水：兼容旧请求重试
    key = _canonical_key(params)
    if exist.idempotency_key == key:
        return exist
    raise HTTPException(
        409,
        f"幂等键 request_id={request_id} 已用于不同业务参数"
        f"（原操作：批次id={exist.batch_id} 类型={CHANGE_TYPE_NAME.get(exist.change_type, exist.change_type)}"
        f" 数量={exist.quantity}）。相同 request_id 必须对应相同业务参数（含任务/用途/原因/经手人等），"
        f"请更换 request_id 重试",
    )


def _commit_or_conflict(db: Session, request_id: str | None, params: dict,
                        actor: str, handled_by: str | None) -> StockChangeResult | None:
    """提交事务；并发下同 request_id 撞唯一键时回滚并重新比对，返回原始结果或 409。"""
    try:
        db.commit()
        return None
    except IntegrityError:
        db.rollback()
        if not request_id:
            raise
        exist = db.execute(
            select(StockLog).where(StockLog.request_id == request_id)
        ).scalar_one_or_none()
        if exist is not None:
            dup = _idempotency_guard(db, request_id, params)  # 相同→返回流水；不同→抛 409
            return _duplicate_result(dup, actor, handled_by)
        raise


def _duplicate_result(log: StockLog, actor: str, handled_by: str | None) -> StockChangeResult:
    return StockChangeResult(
        ok=True, log_id=log.id, batch_id=log.batch_id, container_id=log.container_id,
        quantity_after=Decimal(log.after_quantity) if log.after_quantity is not None else Decimal(0),
        before_quantity=Decimal(log.before_quantity) if log.before_quantity is not None else None,
        quantity_unit=log.quantity_unit, duplicate=True, actor=actor, handled_by=log.handled_by or handled_by,
    )


# ---------------------------------------------------------------- 行锁
def _lock_stock(db: Session, batch_id: int) -> Stock | None:
    return db.execute(
        select(Stock).where(Stock.batch_id == batch_id).with_for_update()
    ).scalar_one_or_none()


def _lock_batch(db: Session, batch_id: int) -> Batch | None:
    return db.execute(
        select(Batch).where(Batch.id == batch_id).with_for_update()
    ).scalar_one_or_none()


def _lock_material(db: Session, material_id: int) -> Material | None:
    return db.execute(
        select(Material).where(Material.id == material_id).with_for_update()
    ).scalar_one_or_none()


def _lock_container(db: Session, container_id: int) -> Container | None:
    return db.execute(
        select(Container).where(Container.id == container_id).with_for_update()
    ).scalar_one_or_none()


# ---------------------------------------------------------------- 效期/合规
def effective_expiry(batch: Batch, container: Container | None = None) -> date | None:
    """实际使用截止日期 = 原始有效期与开瓶有效期较早者"""
    cand = [d for d in (batch.expiry_date, container.opened_expiry_date if container else None) if d]
    return min(cand) if cand else None


def validate_batch_for_use(db: Session, batch_id: int, on: date | None = None) -> tuple[Batch, Material]:
    """正常领用/使用的批次合规校验；不通过抛 400。返回 (batch, material)。"""
    on = on or today()
    batch = _lock_batch(db, batch_id)
    if batch is None:
        raise HTTPException(404, "批次不存在")
    material = _lock_material(db, batch.material_id)
    if material is None:
        raise HTTPException(404, "标准物质不存在")
    if material.status != 1:
        raise HTTPException(400, f"标准物质「{material.name}」已停用，禁止正常领用")
    if batch.status != 1:
        raise HTTPException(400, f"批次 {batch.batch_no} 已停用，禁止正常领用")
    if (material.verification_status or "") not in USABLE_VERIFY_STATUSES:
        raise HTTPException(400, f"标准物质「{material.name}」未完成核验，不得判定为有效可用")
    if (batch.verification_status or "") not in USABLE_VERIFY_STATUSES:
        raise HTTPException(400, f"批次 {batch.batch_no} 未完成核验，不得判定为有效可用")
    if batch.expiry_date is None:
        raise HTTPException(400, f"批次 {batch.batch_no} 有效期缺失，禁止正常使用（请先补录有效期并核验）")
    if batch.expiry_date < on:
        raise HTTPException(400, f"批次 {batch.batch_no} 已于 {batch.expiry_date} 过期，禁止使用")
    return batch, material


def validate_container_for_use(db: Session, container_id: int, on: date | None = None) -> Container:
    """容器合规校验（含开瓶失效），不通过抛 400。"""
    on = on or today()
    container = _lock_container(db, container_id)
    if container is None:
        raise HTTPException(404, "容器不存在")
    batch, _material = validate_batch_for_use(db, container.batch_id, on)
    if container.status in (3,):
        raise HTTPException(400, f"容器 {container.container_code} 已耗尽，禁止使用")
    if container.status == 4:
        raise HTTPException(400, f"容器 {container.container_code} 已报废，禁止使用")
    if container.status == 5:
        raise HTTPException(400, f"容器 {container.container_code} 待盘点，盘点确认后方可使用")
    if (container.quantity_status or "") != "confirmed":
        raise HTTPException(400, f"容器 {container.container_code} 未完成盘点确认，禁止使用")
    eff = effective_expiry(batch, container)
    if eff is not None and eff < on:
        raise HTTPException(400, f"容器 {container.container_code} 开瓶后已失效（实际使用截止 {eff}），禁止使用")
    # V2.3 实时校验：时间级截止时间（精确到秒，跨午夜/截止瞬间正确判断）
    from .usage_rules import effective_expiry_dt, opening_policy_of
    eff_dt = effective_expiry_dt(batch, container)
    if eff_dt is not None and eff_dt <= now():
        raise HTTPException(400, f"容器 {container.container_code} 开瓶后已失效（截止 {eff_dt}），禁止使用")
    # 一次性使用：已使用过则禁止再次使用
    policy = opening_policy_of(_material, batch)
    if policy in ("single_use", "immediate_use") and getattr(container, "first_used_at", None) is not None:
        raise HTTPException(400, f"容器 {container.container_code} 为一次性使用物质，已使用过，禁止重复使用")
    if container.remaining_quantity <= 0:
        raise HTTPException(400, f"容器 {container.container_code} 余量为 0，禁止使用")
    return container


def _fmt_qty(v) -> str:
    """Decimal 展示：去掉 DECIMAL(24,12) 补的末尾 0，如 2.000000000000 → 2。"""
    s = format(Decimal(v), "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _check_min_sample(batch: Batch, material: Material, quantity, unit: str) -> tuple[str | None, str | None]:
    """校验实际取样量是否低于证书最小取样量（批次级优先，其次物质级）。

    返回 (status, note)：
    - (None, None)          未配置最小取样量，不假设为 0、不阻断；
    - ("ok", None)          等于/高于最小取样量，不提示；
    - ("below", note)       低于最小取样量，给出明确提示；
    - ("incompatible", note) 单位不兼容（如证书 mg、实际 mL），不强行比较。
    """
    ms_value = batch.min_sample_value
    ms_unit = batch.min_sample_unit
    if ms_value is None or ms_unit is None:
        ms_value = material.min_sample_value
        ms_unit = material.min_sample_unit
    if ms_value is None or ms_unit is None:
        return None, None

    from .units import convert
    conv = convert(quantity, unit, ms_unit)
    if conv is None:
        return "incompatible", (f"单位不兼容，无法判断最小取样量"
                                f"（证书最小取样量 {_fmt_qty(ms_value)} {ms_unit}，实际用量单位 {unit}）")
    if Decimal(conv) < Decimal(ms_value):
        return "below", (f"实际 {_fmt_qty(conv)} {ms_unit} 低于最小取样量 {_fmt_qty(ms_value)} {ms_unit}")
    return "ok", None


def _sync_container_cache(db: Session, batch_id: int) -> None:
    """container 模式下，把 stock.quantity 同步为在册容器数（状态1未开封/2使用中）。"""
    stock = _lock_stock(db, batch_id)
    if stock is None:
        raise HTTPException(404, "该批次没有库存记录")
    count = db.execute(
        select(func.count(Container.id))
        .where(Container.batch_id == batch_id, Container.status.in_([1, 2]))
    ).scalar() or 0
    stock.tracking_mode = "container"
    stock.quantity = int(count)
    if stock.quantity_status != "confirmed":
        # 容器登记本身不自动确认真实数量；只有盘点/调整后才 confirmed
        pass


def _add_log(db: Session, batch_id: int, change_type: int, quantity: Decimal, unit: str,
             before: Decimal | None, after: Decimal | None, user, container_id: int | None = None,
             purpose: str | None = None, reason: str | None = None, task: str | None = None,
             request_id: str | None = None, handled_by: str | None = None,
             data_source: str = "operation", idempotency_key: str | None = None) -> StockLog:
    log = StockLog(
        batch_id=batch_id, container_id=container_id, change_type=change_type,
        quantity=quantity, quantity_unit=unit, before_quantity=before, after_quantity=after,
        operator=handled_by, handled_by=handled_by,
        operator_user_id=getattr(user, "user_id", None) or None,
        purpose=purpose, reason=reason, task=task, request_id=request_id, data_source=data_source,
        idempotency_key=idempotency_key, created_at=now(),
    )
    db.add(log)
    db.flush()
    return log


# ---------------------------------------------------------------- 入库
def stock_in(db: Session, body, user) -> StockChangeResult:
    rid = body.request_id
    handled_by = body.handled_by or body.operator
    params = {
        "change_type": 1, "batch_id": body.batch_id, "container_id": None,
        "quantity": Decimal(body.quantity), "purpose": body.purpose or None,
        "handled_by": handled_by,
    }
    dup = _idempotency_guard(db, rid, params)
    if dup is not None:
        return _duplicate_result(dup, user.actor_name, handled_by)

    stock = _lock_stock(db, body.batch_id)
    if stock is None:
        raise HTTPException(404, "该批次没有库存记录，请先创建批次")
    batch, material = validate_batch_for_use(db, body.batch_id)
    if stock.tracking_mode == "container":
        raise HTTPException(409, "该批次使用容器明细管理，请通过 POST /api/containers 登记容器，禁止直接改整瓶库存")

    before = Decimal(stock.quantity)
    stock.quantity += int(body.quantity)
    stock.updated_by = user.actor_name
    log = _add_log(db, body.batch_id, 1, Decimal(body.quantity), "瓶", before,
                   Decimal(stock.quantity), user, purpose=body.purpose,
                   request_id=rid, handled_by=handled_by,
                   idempotency_key=_canonical_key(params) if rid else None)
    record_audit(db, user, "stock_in", "batch", body.batch_id,
                 {"quantity": before}, {"quantity": Decimal(stock.quantity)},
                 reason=body.purpose, request_id=rid)
    dup_result = _commit_or_conflict(db, rid, params, user.actor_name, handled_by)
    if dup_result is not None:
        return dup_result
    return StockChangeResult(ok=True, log_id=log.id, batch_id=body.batch_id,
                             quantity_after=Decimal(stock.quantity), before_quantity=before,
                             quantity_unit="瓶", actor=user.actor_name, handled_by=handled_by)


# ---------------------------------------------------------------- 领用（整瓶，bottle 模式）
def stock_out(db: Session, body, user) -> StockChangeResult:
    rid = body.request_id
    handled_by = body.handled_by or body.operator
    params = {
        "change_type": 2, "batch_id": body.batch_id, "container_id": None,
        "quantity": Decimal(body.quantity), "purpose": body.purpose or None,
        "task": body.task or None, "handled_by": handled_by,
    }
    dup = _idempotency_guard(db, rid, params)
    if dup is not None:
        return _duplicate_result(dup, user.actor_name, handled_by)

    stock = _lock_stock(db, body.batch_id)
    if stock is None:
        raise HTTPException(404, "该批次没有库存记录")
    batch, material = validate_batch_for_use(db, body.batch_id)
    if stock.tracking_mode == "container":
        raise HTTPException(409, "该批次使用容器明细管理，请改用 POST /api/stock/consume 并指定 container_id，禁止绕过容器扣减")
    if (stock.quantity_status or "") != "confirmed":
        raise HTTPException(400, f"批次 {batch.batch_no} 库存待盘点（未确认真实数量），禁止领用；请先 POST /api/stock/check 盘点确认")
    if stock.quantity < body.quantity:
        raise HTTPException(400, f"库存不足：现存 {stock.quantity}，申请 {body.quantity}")

    # 最小取样量校验（整瓶领用单位为"瓶"，与质量/体积证书单位不兼容时不强行比较）
    ms_status, ms_note = _check_min_sample(batch, material, Decimal(body.quantity), "瓶")
    if settings.min_sample_enforce and ms_status == "below":
        raise HTTPException(400, ms_note)

    before = Decimal(stock.quantity)
    stock.quantity -= int(body.quantity)
    stock.updated_by = user.actor_name
    log = _add_log(db, body.batch_id, 2, Decimal(body.quantity), "瓶", before,
                   Decimal(stock.quantity), user, purpose=body.purpose, task=body.task,
                   request_id=rid, handled_by=handled_by,
                   idempotency_key=_canonical_key(params) if rid else None)
    record_audit(db, user, "stock_out", "batch", body.batch_id,
                 {"quantity": before}, {"quantity": Decimal(stock.quantity)},
                 reason=body.purpose, request_id=rid)
    if ms_status in ("below", "incompatible"):
        record_audit(db, user, "stock_min_sample_check", "batch", body.batch_id,
                     {"quantity": str(Decimal(body.quantity)), "quantity_unit": "瓶"},
                     {"min_sample_status": ms_status, "min_sample_note": ms_note},
                     reason=ms_note, request_id=rid)
    dup_result = _commit_or_conflict(db, rid, params, user.actor_name, handled_by)
    if dup_result is not None:
        return dup_result
    return StockChangeResult(ok=True, log_id=log.id, batch_id=body.batch_id,
                             quantity_after=Decimal(stock.quantity), before_quantity=before,
                             quantity_unit="瓶", actor=user.actor_name, handled_by=handled_by,
                             min_sample_status=ms_status, min_sample_note=ms_note)


# ---------------------------------------------------------------- 实际用量扣减
def consume(db: Session, body, user) -> StockChangeResult:
    rid = body.request_id
    handled_by = body.handled_by or body.operator
    if body.container_id is not None:
        container = _lock_container(db, body.container_id)
        if container is None:
            raise HTTPException(404, "容器不存在")
        if body.batch_id is not None and body.batch_id != container.batch_id:
            raise HTTPException(400, "container_id 与 batch_id 不匹配")
        params = {
            "change_type": 2, "batch_id": container.batch_id,
            "container_id": body.container_id, "quantity": Decimal(body.quantity),
            "quantity_unit": container.quantity_unit, "purpose": body.purpose or None,
            "task": body.task or None, "handled_by": handled_by,
        }
        dup = _idempotency_guard(db, rid, params)
        if dup is not None:
            return _duplicate_result(dup, user.actor_name, handled_by)
        validate_container_for_use(db, body.container_id)
        container = _lock_container(db, body.container_id)
        batch = _lock_batch(db, container.batch_id)
        material = _lock_material(db, batch.material_id)
        qty = Decimal(body.quantity)
        if qty <= 0:
            raise HTTPException(400, "使用量必须大于 0")
        if qty > container.remaining_quantity:
            raise HTTPException(400, f"余量不足：容器 {container.container_code} 剩余 {container.remaining_quantity}{container.quantity_unit}，申请 {qty}{container.quantity_unit}")
        # 最小取样量校验
        ms_status, ms_note = _check_min_sample(batch, material, qty, container.quantity_unit)
        if settings.min_sample_enforce and ms_status == "below":
            raise HTTPException(400, ms_note)
        before = Decimal(container.remaining_quantity)
        container.remaining_quantity = before - qty
        if container.first_used_at is None:
            container.first_used_at = now()
        container.last_used_at = now()
        if container.remaining_quantity == 0:
            container.status = 3
        log = _add_log(db, container.batch_id, 2, qty, container.quantity_unit, before,
                       container.remaining_quantity, user, container_id=container.id,
                       purpose=body.purpose, task=body.task, request_id=rid, handled_by=handled_by,
                       idempotency_key=_canonical_key(params) if rid else None)
        _sync_container_cache(db, container.batch_id)
        record_audit(db, user, "stock_consume", "container", container.id,
                     {"remaining_quantity": before}, {"remaining_quantity": container.remaining_quantity},
                     reason=body.purpose, request_id=rid)
        if ms_status in ("below", "incompatible"):
            record_audit(db, user, "stock_min_sample_check", "container", container.id,
                         {"quantity": str(qty), "quantity_unit": container.quantity_unit},
                         {"min_sample_status": ms_status, "min_sample_note": ms_note},
                         reason=ms_note, request_id=rid)
        dup_result = _commit_or_conflict(db, rid, params, user.actor_name, handled_by)
        if dup_result is not None:
            return dup_result
        return StockChangeResult(ok=True, log_id=log.id, batch_id=container.batch_id,
                                 container_id=container.id, quantity_after=container.remaining_quantity,
                                 before_quantity=before, quantity_unit=container.quantity_unit,
                                 actor=user.actor_name, handled_by=handled_by,
                                 min_sample_status=ms_status, min_sample_note=ms_note)
    # 未给 container_id：按整瓶领用（bottle 模式），与旧接口同规则
    if body.batch_id is None:
        raise HTTPException(400, "请指定 batch_id 或 container_id")
    if Decimal(body.quantity) != Decimal(int(body.quantity)):
        raise HTTPException(400, "整瓶领用数量必须为整数瓶")
    from ..schemas import StockOutCreate
    return stock_out(db, StockOutCreate(
        batch_id=body.batch_id, quantity=int(body.quantity), operator=handled_by,
        handled_by=handled_by, purpose=body.purpose, task=body.task, request_id=rid), user)


# ---------------------------------------------------------------- 盘点
def stock_check(db: Session, body, user) -> StockChangeResult:
    rid = body.request_id
    qty = Decimal(body.counted_quantity)
    if qty < 0:
        raise HTTPException(400, "盘点数量不能为负数")
    if body.container_id is not None:
        container = _lock_container(db, body.container_id)
        if container is None:
            raise HTTPException(404, "容器不存在")
        if body.batch_id is not None and body.batch_id != container.batch_id:
            raise HTTPException(400, "container_id 与 batch_id 不匹配")
        params = {
            "change_type": 5, "batch_id": container.batch_id,
            "container_id": body.container_id, "quantity": qty,
            "reason": body.reason or None, "location": body.location or None,
        }
        dup = _idempotency_guard(db, rid, params)
        if dup is not None:
            return _duplicate_result(dup, user.actor_name, None)
        before = Decimal(container.remaining_quantity)
        container.remaining_quantity = qty
        container.quantity_status = "confirmed"
        if body.location is not None:
            container.location = body.location
        if qty == 0:
            container.status = 3
        elif container.status in (5,):
            container.status = 1
        log = _add_log(db, container.batch_id, 5, qty, container.quantity_unit, before,
                       qty, user, container_id=container.id, reason=body.reason,
                       request_id=rid, handled_by=None,
                       idempotency_key=_canonical_key(params) if rid else None)
        _sync_container_cache(db, container.batch_id)
        record_audit(db, user, "stock_check", "container", container.id,
                     {"remaining_quantity": before}, {"remaining_quantity": qty},
                     reason=body.reason, request_id=rid)
        dup_result = _commit_or_conflict(db, rid, params, user.actor_name, None)
        if dup_result is not None:
            return dup_result
        return StockChangeResult(ok=True, log_id=log.id, batch_id=container.batch_id,
                                 container_id=container.id, quantity_after=qty,
                                 before_quantity=before, quantity_unit=container.quantity_unit,
                                 actor=user.actor_name)
    if body.batch_id is None:
        raise HTTPException(400, "请指定 batch_id 或 container_id")
    params = {
        "change_type": 5, "batch_id": body.batch_id, "container_id": None, "quantity": qty,
        "reason": body.reason or None, "location": body.location or None,
        "min_quantity": getattr(body, "min_quantity", None),
    }
    dup = _idempotency_guard(db, rid, params)
    if dup is not None:
        return _duplicate_result(dup, user.actor_name, None)
    stock = _lock_stock(db, body.batch_id)
    if stock is None:
        raise HTTPException(404, "该批次没有库存记录")
    batch = _lock_batch(db, body.batch_id)
    if batch is None:
        raise HTTPException(404, "批次不存在")
    if stock.tracking_mode == "container":
        raise HTTPException(409, "该批次使用容器明细管理，请指定 container_id 逐个盘点")
    before = Decimal(stock.quantity)
    stock.quantity = int(qty)
    if getattr(body, "min_quantity", None) is not None:
        stock.min_quantity = int(body.min_quantity)
    stock.quantity_status = "confirmed"
    stock.last_counted_at = now()
    if body.location is not None:
        stock.location = body.location
    stock.updated_by = user.actor_name
    log = _add_log(db, body.batch_id, 5, qty, "瓶", before, qty, user,
                   reason=body.reason, request_id=rid,
                   idempotency_key=_canonical_key(params) if rid else None)
    record_audit(db, user, "stock_check", "batch", body.batch_id,
                 {"quantity": before}, {"quantity": qty}, reason=body.reason, request_id=rid)
    dup_result = _commit_or_conflict(db, rid, params, user.actor_name, None)
    if dup_result is not None:
        return dup_result
    return StockChangeResult(ok=True, log_id=log.id, batch_id=body.batch_id,
                             quantity_after=qty, before_quantity=before, quantity_unit="瓶",
                             actor=user.actor_name)


# ---------------------------------------------------------------- 报废
def scrap(db: Session, body, user) -> StockChangeResult:
    rid = body.request_id
    if body.container_id is not None:
        container = _lock_container(db, body.container_id)
        if container is None:
            raise HTTPException(404, "容器不存在")
        if container.status == 4:
            raise HTTPException(400, f"容器 {container.container_code} 已报废")
        before = Decimal(container.remaining_quantity)
        status_before = container.status
        qty = Decimal(body.quantity) if body.quantity is not None else before
        if qty <= 0:
            raise HTTPException(400, "报废数量必须大于 0")
        params = {
            "change_type": 3, "batch_id": container.batch_id,
            "container_id": body.container_id, "quantity": qty,
            "reason": body.reason or None,
        }
        dup = _idempotency_guard(db, rid, params)
        if dup is not None:
            return _duplicate_result(dup, user.actor_name, None)
        container.status = 4
        log = _add_log(db, container.batch_id, 3, qty, container.quantity_unit, before,
                       container.remaining_quantity, user, container_id=container.id,
                       reason=body.reason, request_id=rid,
                       idempotency_key=_canonical_key(params) if rid else None)
        _sync_container_cache(db, container.batch_id)
        record_audit(db, user, "stock_scrap", "container", container.id,
                     {"status": status_before, "remaining_quantity": before},
                     {"status": 4, "remaining_quantity": container.remaining_quantity},
                     reason=body.reason, request_id=rid)
        dup_result = _commit_or_conflict(db, rid, params, user.actor_name, None)
        if dup_result is not None:
            return dup_result
        return StockChangeResult(ok=True, log_id=log.id, batch_id=container.batch_id,
                                 container_id=container.id,
                                 quantity_after=container.remaining_quantity,
                                 before_quantity=before, quantity_unit=container.quantity_unit,
                                 actor=user.actor_name)
    if body.batch_id is None:
        raise HTTPException(400, "请指定 batch_id 或 container_id")
    qty = Decimal(body.quantity) if body.quantity is not None else None
    stock = _lock_stock(db, body.batch_id)
    if stock is None:
        raise HTTPException(404, "该批次没有库存记录")
    batch = _lock_batch(db, body.batch_id)
    if batch is None:
        raise HTTPException(404, "批次不存在")
    if stock.tracking_mode == "container":
        raise HTTPException(409, "该批次使用容器明细管理，请指定 container_id 报废")
    qty = qty if qty is not None else Decimal(stock.quantity)
    if qty <= 0:
        raise HTTPException(400, "报废数量必须大于 0")
    if int(qty) != qty:
        raise HTTPException(400, "整瓶报废数量必须为整数")
    if qty > stock.quantity:
        raise HTTPException(400, f"报废数量超过现存数量：现存 {stock.quantity}，申请报废 {int(qty)}")
    params = {
        "change_type": 3, "batch_id": body.batch_id, "container_id": None, "quantity": qty,
        "reason": body.reason or None,
    }
    dup = _idempotency_guard(db, rid, params)
    if dup is not None:
        return _duplicate_result(dup, user.actor_name, None)
    before = Decimal(stock.quantity)
    stock.quantity -= int(qty)
    stock.updated_by = user.actor_name
    log = _add_log(db, body.batch_id, 3, qty, "瓶", before, Decimal(stock.quantity),
                   user, reason=body.reason, request_id=rid,
                   idempotency_key=_canonical_key(params) if rid else None)
    record_audit(db, user, "stock_scrap", "batch", body.batch_id,
                 {"quantity": before}, {"quantity": Decimal(stock.quantity)},
                 reason=body.reason, request_id=rid)
    dup_result = _commit_or_conflict(db, rid, params, user.actor_name, None)
    if dup_result is not None:
        return dup_result
    return StockChangeResult(ok=True, log_id=log.id, batch_id=body.batch_id,
                             quantity_after=Decimal(stock.quantity), before_quantity=before,
                             quantity_unit="瓶", actor=user.actor_name)


# ---------------------------------------------------------------- 调整
def adjust(db: Session, body, user) -> StockChangeResult:
    rid = body.request_id
    qty = Decimal(body.new_quantity)
    if qty < 0:
        raise HTTPException(400, "调整后数量不能为负数")
    if body.container_id is not None:
        container = _lock_container(db, body.container_id)
        if container is None:
            raise HTTPException(404, "容器不存在")
        params = {
            "change_type": 4, "batch_id": container.batch_id,
            "container_id": body.container_id, "quantity": qty,
            "reason": body.reason or None,
        }
        dup = _idempotency_guard(db, rid, params)
        if dup is not None:
            return _duplicate_result(dup, user.actor_name, None)
        before = Decimal(container.remaining_quantity)
        container.remaining_quantity = qty
        container.quantity_status = "confirmed"
        if qty == 0:
            container.status = 3
        elif container.status in (3, 4):
            container.status = 2
        log = _add_log(db, container.batch_id, 4, qty, container.quantity_unit, before,
                       qty, user, container_id=container.id, reason=body.reason, request_id=rid,
                       idempotency_key=_canonical_key(params) if rid else None)
        _sync_container_cache(db, container.batch_id)
        record_audit(db, user, "stock_adjust", "container", container.id,
                     {"remaining_quantity": before}, {"remaining_quantity": qty},
                     reason=body.reason, request_id=rid)
        dup_result = _commit_or_conflict(db, rid, params, user.actor_name, None)
        if dup_result is not None:
            return dup_result
        return StockChangeResult(ok=True, log_id=log.id, batch_id=container.batch_id,
                                 container_id=container.id, quantity_after=qty,
                                 before_quantity=before, quantity_unit=container.quantity_unit,
                                 actor=user.actor_name)
    if body.batch_id is None:
        raise HTTPException(400, "请指定 batch_id 或 container_id")
    if int(qty) != qty:
        raise HTTPException(400, "整瓶调整数量必须为整数")
    params = {
        "change_type": 4, "batch_id": body.batch_id, "container_id": None, "quantity": qty,
        "reason": body.reason or None,
    }
    dup = _idempotency_guard(db, rid, params)
    if dup is not None:
        return _duplicate_result(dup, user.actor_name, None)
    stock = _lock_stock(db, body.batch_id)
    if stock is None:
        raise HTTPException(404, "该批次没有库存记录")
    batch = _lock_batch(db, body.batch_id)
    if batch is None:
        raise HTTPException(404, "批次不存在")
    if stock.tracking_mode == "container":
        raise HTTPException(409, "该批次使用容器明细管理，请指定 container_id 调整")
    before = Decimal(stock.quantity)
    stock.quantity = int(qty)
    stock.quantity_status = "confirmed"
    stock.last_counted_at = now()
    stock.updated_by = user.actor_name
    log = _add_log(db, body.batch_id, 4, qty, "瓶", before, qty, user,
                   reason=body.reason, request_id=rid,
                   idempotency_key=_canonical_key(params) if rid else None)
    record_audit(db, user, "stock_adjust", "batch", body.batch_id,
                 {"quantity": before}, {"quantity": qty}, reason=body.reason, request_id=rid)
    dup_result = _commit_or_conflict(db, rid, params, user.actor_name, None)
    if dup_result is not None:
        return dup_result
    return StockChangeResult(ok=True, log_id=log.id, batch_id=body.batch_id,
                             quantity_after=qty, before_quantity=before, quantity_unit="瓶",
                             actor=user.actor_name)


# ---------------------------------------------------------------- 库存阈值维护
def set_threshold(db: Session, batch_id: int, min_quantity: int, user) -> Stock:
    stock = _lock_stock(db, batch_id)
    if stock is None:
        raise HTTPException(404, "该批次没有库存记录")
    before = stock.min_quantity
    stock.min_quantity = int(min_quantity)
    stock.updated_by = user.actor_name
    record_audit(db, user, "stock_threshold", "batch", batch_id,
                 {"min_quantity": before}, {"min_quantity": int(min_quantity)})
    db.commit()
    return stock


# ---------------------------------------------------------------- 容器登记/开瓶/迁移
def add_container(db: Session, body, user) -> Container:
    batch = _lock_batch(db, body.batch_id)
    if batch is None:
        raise HTTPException(404, "批次不存在")
    material = _lock_material(db, batch.material_id)
    if material.status != 1:
        raise HTTPException(400, f"标准物质「{material.name}」已停用，禁止登记容器")
    if batch.status != 1:
        raise HTTPException(400, f"批次 {batch.batch_no} 已停用，禁止登记容器")
    stock = _lock_stock(db, body.batch_id)
    if stock is None:
        raise HTTPException(404, "该批次没有库存记录，请先创建批次")
    if stock.tracking_mode == "bottle" and stock.quantity > 0:
        raise HTTPException(
            409,
            f"该批次现有整瓶库存 {stock.quantity} 瓶（bottle 模式）。为避免双重计数，"
            f"请先盘点确认后调用 POST /api/stock/convert-to-containers 迁移为容器，或继续按整瓶管理",
        )
    initial = Decimal(body.initial_quantity)
    if batch.batch_no == "08201242009" and material.code == "GBW(E) 082626":
        from .units import convert
        if convert(initial, body.quantity_unit, "mL") != Decimal(1):
            raise HTTPException(400, "请按实际装量 1 mL 登记该批次容器")
    if initial <= 0:
        raise HTTPException(400, "初始数量必须大于 0")
    remaining = Decimal(body.remaining_quantity) if body.remaining_quantity is not None else initial
    if remaining < 0 or remaining > initial:
        raise HTTPException(400, "剩余数量必须在 0 到初始数量之间")
    if body.status == 2 and not body.opened_expiry_date:
        raise HTTPException(400, "登记为使用中状态时请提供 opened_expiry_date（开瓶有效期）")
    container = Container(
        batch_id=body.batch_id, container_code=body.container_code,
        initial_quantity=initial, remaining_quantity=remaining,
        quantity_unit=body.quantity_unit, status=body.status,
        quantity_status=body.quantity_status or "pending_count",
        location=body.location, low_quantity=body.low_quantity,
        remark=body.remark, opened_expiry_date=body.opened_expiry_date,
        data_source="manual",
    )
    db.add(container)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"该批次已有容器编号 {body.container_code}")
    stock.tracking_mode = "container"
    _sync_container_cache(db, body.batch_id)
    record_audit(db, user, "container_create", "container", container.id,
                 None, {"container_code": container.container_code,
                        "initial_quantity": initial, "quantity_unit": body.quantity_unit,
                        "quantity_status": container.quantity_status})
    db.commit()
    return container


def open_container(db: Session, container_id: int, body, user) -> Container:
    container = _lock_container(db, container_id)
    if container is None:
        raise HTTPException(404, "容器不存在")
    batch = _lock_batch(db, container.batch_id)
    material = _lock_material(db, batch.material_id)
    rid = getattr(body, "request_id", None)
    if container.status == 2:
        # 已开瓶：同 request_id 幂等返回；无 request_id 则按重复操作报错
        if rid:
            params = {
                "change_type": 6, "batch_id": container.batch_id,
                "container_id": container_id, "quantity": Decimal(1),
                "opened_expiry_date": body.opened_expiry_date,
                "opened_shelf_life_days": body.opened_shelf_life_days,
                "location": body.location or None, "reason": body.reason or None,
            }
            _idempotency_guard(db, rid, params)  # 相同→返回流水；不同→409
            return container
        raise HTTPException(400, f"容器 {container.container_code} 已开瓶（状态=使用中）")
    if container.status != 1:
        raise HTTPException(400, f"容器 {container.container_code} 状态为「{CONTAINER_STATUS_NAME.get(container.status)}」，只有未开封容器才能开瓶")
    if material.status != 1:
        raise HTTPException(400, f"标准物质「{material.name}」已停用，禁止开瓶")
    if batch.status != 1:
        raise HTTPException(400, f"批次 {batch.batch_no} 已停用，禁止开瓶")
    if batch.expiry_date is not None and batch.expiry_date < today():
        raise HTTPException(400, f"批次 {batch.batch_no} 已过期，禁止开瓶")
    if (container.quantity_status or "") != "confirmed":
        raise HTTPException(400, f"容器 {container.container_code} 未完成盘点确认，禁止开瓶")
    on = today()
    # 用户显式提供“更严格”截止时间可接受并留痕；否则按证书规则/批次有效期计算
    if body.opened_expiry_date is not None:
        opened_expiry = body.opened_expiry_date
        opened_expiry_at = None
    elif body.opened_shelf_life_days is not None:
        opened_expiry = on + timedelta(days=body.opened_shelf_life_days)
        opened_expiry_at = None
    else:
        from .usage_rules import compute_opened_expiry_at, opening_policy_of
        _open_at = now()
        _exp_at = compute_opened_expiry_at(material, batch, _open_at)
        opened_expiry = _exp_at.date() if _exp_at else batch.expiry_date
        opened_expiry_at = _exp_at
    if opened_expiry is not None and opened_expiry < on:
        raise HTTPException(400, "开瓶有效期早于当前日期，请核对配置")
    params = {
        "change_type": 6, "batch_id": container.batch_id,
        "container_id": container_id, "quantity": Decimal(1),
        "opened_expiry_date": body.opened_expiry_date,
        "opened_shelf_life_days": body.opened_shelf_life_days,
        "location": body.location or None, "reason": body.reason or None,
    }
    dup = _idempotency_guard(db, rid, params)
    if dup is not None:
        return container
    before = {"status": container.status, "opened_at": container.opened_at}
    container.status = 2
    container.opened_at = now()
    container.opened_by = user.actor_name
    container.opened_by_user_id = getattr(user, "user_id", None) or None
    container.opened_expiry_date = opened_expiry
    container.opened_expiry_at = opened_expiry_at
    from .usage_rules import opening_policy_of
    policy = opening_policy_of(material, batch)
    if policy in ("single_use", "immediate_use"):
        container.remark = (container.remark or "") + "；【一次性使用】开瓶后不得重复使用"
    if policy == "unknown":
        container.remark = (container.remark or "") + "；【开瓶规则未知，待复核】"
    if body.location is not None:
        container.location = body.location
    log = _add_log(db, container.batch_id, 6, Decimal(1), "瓶", None, None, user,
                   container_id=container.id, reason=body.reason, request_id=rid,
                   idempotency_key=_canonical_key(params) if rid else None)
    record_audit(db, user, "container_open", "container", container.id,
                 before, {"status": 2, "opened_at": str(container.opened_at),
                          "opened_expiry_date": str(opened_expiry)}, reason=body.reason)
    dup_result = _commit_or_conflict(db, rid, params, user.actor_name, None)
    if dup_result is not None:
        return container
    return container


def finish_container(db: Session, container_id: int, user, reason: str, request_id: str | None) -> dict:
    """一次性使用物质容器“使用结束”：剩余量进入报废/待处置，不与实验消耗混记。

    - 仅限 single_use / immediate_use 物质的容器；
    - 记录 first/last_used_at、discarded_at；剩余量记报废流水（change_type=3），
      已使用量由 consume 流水记录，两者分开，保证数量守恒；
    - 幂等（request_id）；并发用行锁防止同一容器重复结束。
    """
    from .usage_rules import opening_policy_of
    rid = request_id
    container = _lock_container(db, container_id)
    if container is None:
        raise HTTPException(404, "容器不存在")
    batch = _lock_batch(db, container.batch_id)
    material = _lock_material(db, batch.material_id)
    policy = opening_policy_of(material, batch)
    if policy not in ("single_use", "immediate_use"):
        raise HTTPException(400, f"该容器开瓶规则为「{policy}」，仅一次性/立即使用物质需调用使用结束")
    if container.status not in (2,):
        raise HTTPException(400, f"容器 {container.container_code} 状态为「{CONTAINER_STATUS_NAME.get(container.status)}」，只有使用中容器才能结束使用")
    params = {"change_type": 3, "batch_id": container.batch_id, "container_id": container_id,
              "reason": reason or None}
    dup = _idempotency_guard(db, rid, params) if rid else None
    if dup is not None:
        return {"ok": True, "duplicate": True, "container_id": container_id,
                "discarded_quantity": Decimal(0)}
    before = {"status": container.status, "remaining": str(container.remaining_quantity)}
    discarded = Decimal(container.remaining_quantity)
    container.status = 4  # 已报废（剩余量进入待处置流程）
    container.discarded_at = now()
    if container.first_used_at is None:
        container.first_used_at = now()
    container.last_used_at = now()
    if discarded > 0:
        _add_log(db, container.batch_id, 3, discarded, container.quantity_unit,
                 discarded, Decimal(0), user, container_id=container.id, reason=reason,
                 request_id=rid, idempotency_key=_canonical_key(params) if rid else None)
    _sync_container_cache(db, container.batch_id)
    record_audit(db, user, "container_finish", "container", container.id, before,
                 {"status": 4, "discarded_quantity": str(discarded),
                  "discarded_at": str(container.discarded_at)},
                 reason=reason, request_id=rid)
    _commit_or_conflict(db, rid, params, user.actor_name, None) if rid else None
    return {"ok": True, "container_id": container_id, "discarded_quantity": discarded,
            "discarded_unit": container.quantity_unit, "status": "discarded"}


def convert_to_containers(db: Session, batch_id: int, user, reason: str,
                          capacity: Decimal | None = None, unit: str = "瓶") -> dict:
    """整瓶库存 → 容器明细。

    - 缺省（capacity=None）：每瓶生成 1 个容器（1瓶/个），保持整瓶管理，不推断实际容量；
    - 提供 capacity 时：每瓶生成 1 个容器，初始/剩余容量 = capacity（单位 unit）。
    - 事实来源切换：迁移前 stock.quantity 为唯一来源；迁移后 container 为唯一来源，
      stock.quantity 退化为容器数缓存（数值不变，库存不翻倍）。
    - 防重复/并发：行锁 + tracking_mode 检查，重复调用 409。
    """
    stock = _lock_stock(db, batch_id)
    if stock is None:
        raise HTTPException(404, "该批次没有库存记录")
    batch = _lock_batch(db, batch_id)
    if batch is None:
        raise HTTPException(404, "批次不存在")
    if stock.tracking_mode == "container":
        raise HTTPException(409, "该批次已经是容器管理模式，重复转换被拒绝（库存不会翻倍）")
    if (stock.quantity_status or "") != "confirmed":
        raise HTTPException(400, "整瓶库存未盘点确认，禁止迁移（请先 POST /api/stock/check 盘点）")
    n = stock.quantity
    if n <= 0:
        raise HTTPException(400, "现存整瓶数量为 0，无需迁移")
    if capacity is not None and capacity <= 0:
        raise HTTPException(400, "capacity_per_container 必须大于 0")
    if batch.batch_no == "08201242009" and db.get(Material, batch.material_id).code == "GBW(E) 082626":
        from .units import convert
        if capacity is None:
            capacity, unit = Decimal(1), "mL"
        elif convert(capacity, unit, "mL") != Decimal(1):
            raise HTTPException(400, "该批次证书标明实际装量 1 mL，2 mL 仅为安瓿规格")
    per = capacity if capacity is not None else Decimal(1)
    created = []
    for i in range(1, n + 1):
        code = f"{batch.batch_no}-{i:03d}"
        exists = db.execute(select(Container).where(
            Container.batch_id == batch_id, Container.container_code == code)).scalar_one_or_none()
        if exists:
            continue
        c = Container(
            batch_id=batch_id, container_code=code, initial_quantity=per,
            remaining_quantity=per, quantity_unit=unit, status=1,
            quantity_status="confirmed", location=stock.location,
            data_source="legacy_convert",
        )
        db.add(c)
        created.append(code)
    db.flush()  # 让 _sync_container_cache 的计数查询看到新容器（SessionLocal autoflush=False）
    stock.tracking_mode = "container"
    _sync_container_cache(db, batch_id)
    log = _add_log(db, batch_id, 4, Decimal(n), "瓶", Decimal(n), Decimal(stock.quantity), user,
                   reason=f"整瓶库存迁移为容器明细（每容器 {per}{unit}）：{reason}")
    record_audit(db, user, "stock_convert_containers", "batch", batch_id,
                 {"tracking_mode": "bottle", "quantity": n},
                 {"tracking_mode": "container", "containers_created": created,
                  "capacity_per_container": str(per), "quantity_unit": unit},
                 reason=reason)
    db.commit()
    return {"ok": True, "batch_id": batch_id, "containers_created": created,
            "capacity_per_container": str(per), "quantity_unit": unit,
            "note": "库存事实来源已切换为容器明细；stock.quantity 退化为容器数缓存（数值不变，无翻倍）"}
