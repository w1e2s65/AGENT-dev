"""Pydantic 请求/响应模型（接口契约，与数据库、API 文档同步）"""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


# ---------- 标准物质 ----------
class MaterialCreate(BaseModel):
    code: Optional[str] = Field(None, max_length=64, description="标准物质编号，如 GBW(E) 130103")
    name: str = Field(..., max_length=128, description="中文名称")
    name_en: Optional[str] = None
    cas_no: Optional[str] = None
    standard_value: Optional[Decimal] = Field(None, description="标准值（物质默认定值），支持高精度")
    value_unit: Optional[str] = None
    rel_uncertainty: Optional[Decimal] = None
    uncertainty_note: Optional[str] = None
    category: Optional[str] = None
    producer: Optional[str] = None
    producer_phone: Optional[str] = None
    pack_spec: Optional[str] = None
    storage_condition: Optional[str] = None
    usage_note: Optional[str] = None
    min_sample_amount: Optional[str] = None
    traceability_info: Optional[str] = None
    hazard_note: Optional[str] = None
    remark: Optional[str] = None
    min_stock_quantity: Optional[Decimal] = Field(None, description="物质级库存下限")
    min_stock_unit: Optional[str] = None
    purchase_unit: Optional[str] = Field(None, description="采购计量单位，如 瓶")
    purchase_pack_size: Optional[Decimal] = Field(Decimal("1"), description="每包装数量")
    opened_shelf_life_days: Optional[int] = Field(None, description="开瓶后有效期（天）")
    verification_status: Optional[str] = Field("pending", description="pending/certificate_verified/verified")
    data_source: Optional[str] = None


class MaterialOut(MaterialCreate):
    id: int
    status: int = Field(1, description="1=在用 2=停用")
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MaterialUpdate(BaseModel):
    """编辑物资：只提交要改的字段，没提交的保持原样"""
    code: Optional[str] = None
    name: Optional[str] = None
    name_en: Optional[str] = None
    cas_no: Optional[str] = None
    standard_value: Optional[Decimal] = None
    value_unit: Optional[str] = None
    rel_uncertainty: Optional[Decimal] = None
    uncertainty_note: Optional[str] = None
    category: Optional[str] = None
    producer: Optional[str] = None
    producer_phone: Optional[str] = None
    pack_spec: Optional[str] = None
    storage_condition: Optional[str] = None
    usage_note: Optional[str] = None
    min_sample_amount: Optional[str] = None
    traceability_info: Optional[str] = None
    hazard_note: Optional[str] = None
    remark: Optional[str] = None
    min_stock_quantity: Optional[Decimal] = None
    min_stock_unit: Optional[str] = None
    purchase_unit: Optional[str] = None
    purchase_pack_size: Optional[Decimal] = None
    opened_shelf_life_days: Optional[int] = None
    opened_shelf_life_hours: Optional[int] = None
    opening_policy: Optional[str] = Field(None, description="single_use/immediate_use/time_limited/reusable/unknown")
    opening_rule_source: Optional[str] = None
    opening_rule_verified: Optional[str] = None
    verification_status: Optional[str] = None
    data_source: Optional[str] = None


# ---------- 批次 ----------
class BatchCreate(BaseModel):
    material_id: int = Field(..., description="所属标准物质 id")
    batch_no: str = Field(..., max_length=64, description="批次号（字符串，保留前导零）")
    certification_date: Optional[date] = None
    expiry_date: Optional[date] = None
    verification_status: Optional[str] = "pending"
    data_source: Optional[str] = None
    remark: Optional[str] = None


class BatchUpdate(BaseModel):
    batch_no: Optional[str] = Field(None, max_length=64)
    certification_date: Optional[date] = None
    expiry_date: Optional[date] = None
    verification_status: Optional[str] = None
    data_source: Optional[str] = None
    remark: Optional[str] = None
    storage_condition: Optional[str] = None
    usage_note: Optional[str] = None
    opening_policy: Optional[str] = Field(None, description="single_use/immediate_use/time_limited/reusable/unknown")
    opened_shelf_life_hours: Optional[int] = None
    opened_shelf_life_minutes: Optional[int] = None
    opening_rule_source: Optional[str] = None
    opening_rule_verified: Optional[str] = None
    min_sample_value: Optional[Decimal] = None
    min_sample_unit: Optional[str] = None
    min_sample_source: Optional[str] = None
    min_sample_page: Optional[str] = None


class BatchOut(BaseModel):
    id: int
    material_id: int
    batch_no: str
    certification_date: Optional[date] = None
    expiry_date: Optional[date] = None
    status: int
    verification_status: Optional[str] = None
    data_source: Optional[str] = None
    remark: Optional[str] = None
    material_code: Optional[str] = None
    material_name: Optional[str] = None

    model_config = {"from_attributes": True}


class BatchValueCreate(BaseModel):
    component: Optional[str] = None
    standard_value: Decimal = Field(..., description="标准值，支持 1.00×10^-7 级别精度")
    value_unit: Optional[str] = None
    uncertainty: Optional[Decimal] = None
    uncertainty_type: Optional[str] = Field(None, description="relative/expanded")
    uncertainty_unit: Optional[str] = None
    coverage_factor: Optional[str] = None
    wavelength: Optional[str] = None
    temperature: Optional[str] = None
    condition_note: Optional[str] = None
    source: Optional[str] = "manual"
    verification_status: Optional[str] = "pending"


class BatchValueOut(BatchValueCreate):
    id: int
    batch_id: int
    verified_by: Optional[str] = None
    verified_at: Optional[datetime] = None
    verified_basis: Optional[str] = None
    verified_note: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- 库存 ----------
class StockView(BaseModel):
    """一条库存（批次维度，含物资信息与效期天数）"""
    stock_id: int
    batch_id: int
    batch_no: str
    material_id: int
    material_code: Optional[str] = None
    material_name: str
    quantity: int
    min_quantity: Optional[int] = Field(None, description="库存下限（未配置时为 None）")
    location: Optional[str] = None
    expiry_date: Optional[date] = None
    days_to_expiry: Optional[int] = Field(None, description="距有效期天数，负数=已过期")
    batch_status: int = Field(1, description="批次状态 1=在用 2=停用")
    material_status: int = Field(1, description="物质状态 1=在用 2=停用")
    verification_status: Optional[str] = Field(None, description="批次核验状态")
    quantity_status: Optional[str] = Field(None, description="pending_count待盘点/confirmed已确认")
    tracking_mode: Optional[str] = Field("bottle", description="bottle/container")


REQUEST_ID_DESC = ("幂等ID（可选）。前端/Agent 新调用推荐每次业务操作生成一个 UUID；"
                   "网络重试必须复用同一个 request_id（同键同参数返回原始结果，同键不同参数返回409）；"
                   "不传 request_id 时无法保证重试幂等")


class StockInCreate(BaseModel):
    """入库请求。request_id 可选（保持旧接口兼容）：同一 id 重复提交只生效一次"""
    batch_id: int
    quantity: int = Field(..., gt=0, description="入库数量（瓶）")
    operator: Optional[str] = Field(None, description="【兼容旧字段】实际经手人，审计以登录用户为准")
    handled_by: Optional[str] = Field(None, description="实际经手人")
    purpose: Optional[str] = None
    request_id: Optional[str] = Field(None, max_length=64, description=REQUEST_ID_DESC)


class StockOutCreate(BaseModel):
    """领用/出库请求。request_id 可选（保持旧接口兼容）：同一 id 只生效一次"""
    batch_id: int
    quantity: int = Field(..., gt=0, description="领用数量（瓶）")
    operator: Optional[str] = Field(None, description="【兼容旧字段】实际经手人，审计以登录用户为准")
    handled_by: Optional[str] = None
    purpose: Optional[str] = None
    task: Optional[str] = Field(None, max_length=128, description="关联的检定/校准任务")
    request_id: Optional[str] = Field(None, max_length=64, description=REQUEST_ID_DESC)


class StockConsumeCreate(BaseModel):
    """容器/批次实际用量扣减（F2：支持开瓶后按 mL/g/mg 实际用量扣减）"""
    batch_id: Optional[int] = Field(None, description="批次id（bottle 模式）")
    container_id: Optional[int] = Field(None, description="容器id（container 模式，二选一）")
    quantity: Decimal = Field(..., gt=0, description="使用量（大于0，不能超过可用余量）")
    operator: Optional[str] = Field(None, description="【兼容旧字段】")
    handled_by: Optional[str] = None
    purpose: Optional[str] = None
    task: Optional[str] = Field(None, max_length=128)
    request_id: Optional[str] = Field(None, max_length=64, description=REQUEST_ID_DESC)


class StockCheckCreate(BaseModel):
    """盘点：真实档案无盘点数据时保持待盘点，有盘点后确认"""
    batch_id: Optional[int] = None
    container_id: Optional[int] = None
    counted_quantity: Decimal = Field(..., ge=0, description="盘点数量（批次=瓶数；容器=实际余量）")
    min_quantity: Optional[int] = Field(None, ge=0, description="（仅批次盘点）同时更新库存下限")
    location: Optional[str] = None
    reason: str = Field(..., min_length=1, max_length=255, description="盘点原因（必填）")
    request_id: Optional[str] = Field(None, max_length=64, description=REQUEST_ID_DESC)


class StockScrapCreate(BaseModel):
    batch_id: Optional[int] = None
    container_id: Optional[int] = None
    quantity: Optional[Decimal] = Field(None, gt=0, description="报废数量；容器报废可不填（整容器报废）")
    reason: str = Field(..., min_length=1, max_length=255, description="报废原因（必填）")
    request_id: Optional[str] = Field(None, max_length=64, description=REQUEST_ID_DESC)


class StockAdjustCreate(BaseModel):
    """库存调整（管理员）：直接指定调整后数量，必须填写原因"""
    batch_id: Optional[int] = None
    container_id: Optional[int] = None
    new_quantity: Decimal = Field(..., ge=0, description="调整后数量")
    reason: str = Field(..., min_length=1, max_length=255, description="调整原因（必填）")
    request_id: Optional[str] = Field(None, max_length=64, description=REQUEST_ID_DESC)


class ConvertToContainersBody(BaseModel):
    """整瓶库存迁移为容器明细（管理员）。capacity 缺省=每瓶1个容器（整瓶管理，不推断容量）"""
    batch_id: int
    reason: str = Field(..., min_length=1, max_length=255, description="迁移原因（必填）")
    capacity_per_container: Optional[Decimal] = Field(
        None, gt=0, description="每瓶实际容量（如 100）；有可靠容量信息才填写，缺省保持整瓶管理（1/瓶）")
    quantity_unit: str = Field("瓶", max_length=32, description="容量单位（如 mL；与 capacity 配合使用）")


class StockChangeResult(BaseModel):
    ok: bool
    log_id: int
    batch_id: int
    container_id: Optional[int] = None
    quantity_after: Decimal
    before_quantity: Optional[Decimal] = None
    quantity_unit: Optional[str] = None
    duplicate: bool = Field(False, description="True=该 request_id 之前已处理过，本次未重复生效")
    actor: Optional[str] = Field(None, description="系统操作人（可信登录身份）")
    handled_by: Optional[str] = Field(None, description="实际经手人")
    min_sample_status: Optional[str] = Field(None, description="最小取样量校验结果：ok/below/incompatible；未配置为 null")
    min_sample_note: Optional[str] = Field(None, description="最小取样量提示（低于/单位不兼容时给出）")


class StockLogView(BaseModel):
    id: int
    batch_id: int
    container_id: Optional[int] = None
    change_type: int
    change_type_name: str
    quantity: Decimal
    quantity_unit: Optional[str] = None
    before_quantity: Optional[Decimal] = None
    after_quantity: Optional[Decimal] = None
    operator: Optional[str] = None
    handled_by: Optional[str] = None
    purpose: Optional[str] = None
    reason: Optional[str] = None
    task: Optional[str] = None
    data_source: Optional[str] = None
    created_at: datetime
    material_name: Optional[str] = None
    batch_no: Optional[str] = None


# ---------- 容器 ----------
class ContainerCreate(BaseModel):
    batch_id: int
    container_code: str = Field(..., max_length=64)
    initial_quantity: Decimal = Field(..., gt=0, description="初始数量")
    quantity_unit: str = Field(..., max_length=32, description="数量单位，如 mL/g/mg/瓶/MPa")
    remaining_quantity: Optional[Decimal] = Field(None, description="剩余数量，默认等于初始数量")
    status: int = Field(1, description="1未开封 2使用中 3已耗尽 4已报废 5待盘点")
    quantity_status: Optional[str] = "pending_count"
    location: Optional[str] = None
    low_quantity: Optional[Decimal] = None
    remark: Optional[str] = None
    opened_expiry_date: Optional[date] = None


class ContainerOpenCreate(BaseModel):
    opened_expiry_date: Optional[date] = Field(None, description="开瓶有效期（人工配置）；缺省按证书/物质配置推算")
    opened_shelf_life_days: Optional[int] = Field(None, ge=1, description="开瓶后有效天数（优先于日期）")
    location: Optional[str] = None
    reason: Optional[str] = None
    request_id: Optional[str] = Field(None, max_length=64, description=REQUEST_ID_DESC)


class ContainerOut(BaseModel):
    id: int
    batch_id: int
    container_code: str
    initial_quantity: Decimal
    remaining_quantity: Decimal
    quantity_unit: str
    opened_at: Optional[datetime] = None
    opened_by: Optional[str] = None
    opened_expiry_date: Optional[date] = None
    effective_expiry_date: Optional[date] = Field(None, description="实际使用截止=原始有效期与开瓶有效期较早者")
    location: Optional[str] = None
    status: int
    status_name: str
    quantity_status: Optional[str] = None
    low_quantity: Optional[Decimal] = None
    remark: Optional[str] = None
    batch_no: Optional[str] = None
    material_code: Optional[str] = None
    material_name: Optional[str] = None
    batch_expiry_date: Optional[date] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- 预警 ----------
class ExpiryAlert(BaseModel):
    batch_id: int
    material_code: Optional[str] = None
    material_name: str
    batch_no: str
    expiry_date: date
    days_to_expiry: int
    quantity: int
    location: Optional[str] = None
    verification_status: Optional[str] = None
    quantity_status: Optional[str] = None


class StockAlert(BaseModel):
    stock_id: int
    batch_id: int
    material_name: str
    material_code: Optional[str] = None
    batch_no: str
    quantity: int
    min_quantity: Optional[int] = None
    location: Optional[str] = None
    quantity_status: Optional[str] = None


class DeviceCertAlert(BaseModel):
    device_id: int
    name: str
    asset_no: Optional[str] = None
    cert_valid_to: date
    days_left: int


class AlertEventOut(BaseModel):
    id: int
    alert_type: str
    severity: str
    target_type: Optional[str] = None
    target_id: Optional[int] = None
    status: str
    title: Optional[str] = None
    message: Optional[str] = None
    first_seen_at: datetime
    last_seen_at: datetime
    resolved_at: Optional[datetime] = None
    acknowledged_at: Optional[datetime] = None
    handled_at: Optional[datetime] = None
    handled_by: Optional[str] = None

    model_config = {"from_attributes": True}


class AlertConfigOut(BaseModel):
    expiry_warning_days: list[int] = [7, 30, 60, 90]
    default_days: int = 90
    device_cert_days: int = 90


# ---------- 仪器 ----------
class DeviceCreate(BaseModel):
    name: str = Field(..., max_length=128)
    device_type: Optional[str] = Field("measurement_standard", description="measurement_standard/supporting")
    asset_no: Optional[str] = None
    metrology_code: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    serial_no: Optional[str] = None
    owner_unit: Optional[str] = None
    location: Optional[str] = None
    manager: Optional[str] = None
    verify_range: Optional[str] = None
    uncertainty: Optional[str] = None
    cert_no: Optional[str] = None
    cert_valid_from: Optional[date] = None
    cert_valid_to: Optional[date] = None
    verification_cycle_months: Optional[int] = None
    last_verification_date: Optional[date] = None
    next_verification_date: Optional[date] = None
    verification_status: Optional[str] = "pending"
    data_source: Optional[str] = None
    remark: Optional[str] = None


class DeviceUpdate(BaseModel):
    name: Optional[str] = None
    device_type: Optional[str] = None
    asset_no: Optional[str] = None
    metrology_code: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    serial_no: Optional[str] = None
    owner_unit: Optional[str] = None
    location: Optional[str] = None
    manager: Optional[str] = None
    verify_range: Optional[str] = None
    uncertainty: Optional[str] = None
    cert_no: Optional[str] = None
    cert_valid_from: Optional[date] = None
    cert_valid_to: Optional[date] = None
    verification_cycle_months: Optional[int] = None
    last_verification_date: Optional[date] = None
    next_verification_date: Optional[date] = None
    verification_status: Optional[str] = None
    data_source: Optional[str] = None
    remark: Optional[str] = None


class DeviceOut(BaseModel):
    id: int
    name: str
    device_type: Optional[str] = None
    asset_no: Optional[str] = None
    metrology_code: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    serial_no: Optional[str] = None
    owner_unit: Optional[str] = None
    location: Optional[str] = None
    manager: Optional[str] = None
    verify_range: Optional[str] = None
    uncertainty: Optional[str] = None
    cert_no: Optional[str] = None
    cert_valid_from: Optional[date] = None
    cert_valid_to: Optional[date] = None
    verification_cycle_months: Optional[int] = None
    last_verification_date: Optional[date] = None
    next_verification_date: Optional[date] = None
    status: int
    verification_status: Optional[str] = None
    data_source: Optional[str] = None
    remark: Optional[str] = None

    model_config = {"from_attributes": True}


class DeviceMaterialView(BaseModel):
    material_id: int
    material_code: Optional[str] = None
    material_name: str
    usage_note: Optional[str] = None


# ---------- 项目 ----------
class ProjectCreate(BaseModel):
    code: Optional[str] = Field(None, max_length=64, description="项目编号/规程代码")
    name: str = Field(..., max_length=128)
    category: Optional[str] = None
    description: Optional[str] = None
    standard_code: Optional[str] = None
    verification_status: Optional[str] = "pending"
    data_source: Optional[str] = None
    remark: Optional[str] = None


class ProjectUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    standard_code: Optional[str] = None
    verification_status: Optional[str] = None
    data_source: Optional[str] = None
    remark: Optional[str] = None


class ProjectOut(BaseModel):
    id: int
    code: Optional[str] = None
    name: str
    category: Optional[str] = None
    description: Optional[str] = None
    standard_code: Optional[str] = None
    status: int
    verification_status: Optional[str] = None
    data_source: Optional[str] = None
    remark: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectMaterialLink(BaseModel):
    material_id: int
    requirement_type: str = Field("required", description="required必需/optional可选")
    expected_usage: Optional[Decimal] = None
    usage_unit: Optional[str] = None
    concentration_requirement: Optional[str] = None
    usage_note: Optional[str] = None
    basis: Optional[str] = Field(None, description="关联依据（证书编号等）")
    verification_status: Optional[str] = "pending"


class ProjectDeviceLink(BaseModel):
    device_id: int
    relation_role: str = Field("supporting", description="measurement_standard/supporting")
    requirement_type: str = Field("required", description="required/optional")
    usage_note: Optional[str] = None
    basis: Optional[str] = None
    verification_status: Optional[str] = "pending"


# ---------- 统计（F7） ----------
class ConsumptionRow(BaseModel):
    month: str = Field(..., description="月份，如 2026-11")
    material_id: int
    material_name: str
    in_qty: Decimal = Field(0, description="该月入库量")
    out_qty: Decimal = Field(0, description="该月领用/使用量")
    scrap_qty: Decimal = Field(0, description="该月报废量")


# ---------- 采购建议（F5） ----------
class PurchaseSuggestion(BaseModel):
    material_id: int
    material_code: Optional[str] = None
    material_name: str
    data_status: str = Field("ok", description="ok/incomplete_units/insufficient_history/unknown_stock/pending_stock/no_need")
    used_in_window: Decimal = Field(0, description="统计窗口内实际消耗量（与采购单位一致）")
    window_days: int = 0
    actual_days: int = 0
    daily_avg: Decimal = Field(0, description="日均消耗")
    lead_days: int = 0
    safety_days: int = 0
    needed_qty: Decimal = Field(0, description="预计需求 = 日均×提前天数")
    safety_qty: Decimal = Field(0, description="安全库存 = 日均×安全天数")
    usable_stock: Decimal = Field(0, description="当前有效库存（已核验、未过期、已盘点）")
    expiring_soon_qty: Decimal = Field(0, description="临期内可能消耗不完的部分")
    consumable_cover: Decimal = Field(0, description="预计可消耗的有效库存（FEFO/临期折算）")
    in_transit: Decimal = Field(0, description="已确认在途采购量")
    suggested_qty: Decimal = Field(0, description="建议采购量（按包装规格向上取整）")
    suggested_date: Optional[date] = Field(None, description="建议采购日期")
    risk_level: str = Field("none", description="none/low/medium/high")
    shortage: bool = Field(False, description="True=当前无任何可用库存")
    reason: str = Field("", description="算法过程的人话解释")


# ---------- 检定任务一查（F2 场景） ----------
class BatchBrief(BaseModel):
    batch_id: int
    batch_no: str
    expiry_date: Optional[date] = None
    days_to_expiry: Optional[int] = None
    expired: bool = False
    usable: bool = Field(True, description="在用、已核验、未过期且有可用库存")
    unusable_reasons: list[str] = []
    quantity: int = 0
    quantity_status: Optional[str] = None
    verification_status: Optional[str] = None
    location: Optional[str] = None


class ContainerBrief(BaseModel):
    container_id: int
    container_code: str
    remaining_quantity: Decimal
    quantity_unit: str
    status: int
    status_name: str
    opened: bool = False
    opened_expiry_date: Optional[date] = None
    effective_expiry_date: Optional[date] = None
    usable: bool = True
    unusable_reasons: list[str] = []
    location: Optional[str] = None


class AllocationItem(BaseModel):
    """多容器/多批次分配方案中的一条：从哪个容器/批次取多少"""
    container_id: Optional[int] = None
    batch_id: Optional[int] = None
    quantity: Decimal
    quantity_unit: Optional[str] = None
    note: Optional[str] = None


class MaterialBrief(BaseModel):
    """项目/装置所需的一种标准物质及其全部可用性信息"""
    material_id: int
    material_code: Optional[str] = None
    material_name: str
    usage_note: Optional[str] = None
    requirement_type: str = "required"
    expected_usage: Optional[Decimal] = None
    usage_unit: Optional[str] = None
    concentration_requirement: Optional[str] = Field(None, description="项目配置的浓度/组分/条件要求（原文）")
    concentration_status: str = Field("not_configured", description=(
        "not_configured未配置 / satisfied满足 / mismatch不满足"))
    concentration_note: Optional[str] = Field(None, description="浓度匹配说明或具体不满足原因")
    material_status: int = 1
    verification_status: Optional[str] = None
    batches: list[BatchBrief] = []
    containers: list[ContainerBrief] = []
    usable_stock: Decimal = 0
    sufficient: bool = False
    status: str = Field("no_usable_batch", description=(
        "sufficient库存充足 / insufficient_stock可用库存不足 / usage_not_configured未配置预计用量 / "
        "unit_mismatch单位不兼容 / concentration_mismatch浓度组分不满足 / no_usable_batch无可用批次 / "
        "pending_count库存待盘点 / all_expired全部批次过期 / pending_verification档案待核验 / material_disabled物质停用"))
    required_quantity: Optional[Decimal] = Field(None, description="任务预计需求量 = expected_usage × task_quantity")
    available_quantity: Optional[Decimal] = Field(None, description="与需求同单位的可用数量合计（不同单位不混加）")
    allocation_plan: list[AllocationItem] = Field([], description="多容器/多批次合计满足需求时的可执行分配方案")
    recommended_batch_id: Optional[int] = None
    recommended_container_id: Optional[int] = None
    recommend_reason: Optional[str] = None
    shortage: bool = Field(True, description="True=该物资当前无任何可用批次（兼容旧字段）")


class ProjectTaskBrief(BaseModel):
    """项目维度检定任务一查：返回项目、所需物质、设备、推荐批次/容器、结论"""
    project: ProjectOut
    planned_date: date
    task_quantity: int = 1
    materials: list[MaterialBrief] = []
    devices: list[dict] = []
    missing_required: list[str] = Field([], description="缺少的必要物质/设备名称")
    task_ready: bool = Field(False, description="当前任务是否满足开展条件")
    ready_reasons: list[str] = []
    block_reasons: list[str] = []
    summary: str = ""


class DeviceTaskBrief(BaseModel):
    """接检定任务时的“一查全部”：物资+库存+推荐批次+设备状态（兼容旧字段，v2.1 增加任务结论）"""
    device: DeviceOut
    planned_date: Optional[date] = None
    device_cert_ok: bool = True
    device_cert_note: Optional[str] = None
    calibration_status: Optional[str] = Field(None, description="valid/expired/unknown（与考核证书分开）")
    calibration_note: Optional[str] = None
    materials: list[MaterialBrief] = []
    task_ready: bool = Field(False, description="与项目维度一致的任务开展条件结论")
    ready_reasons: list[str] = []
    block_reasons: list[str] = []
    summary: str = ""


# ---------- 证书档案 ----------
class ExtractionSubmit(BaseModel):
    """Agent 提交的结构化识别结果（人工确认前为草稿）"""
    material: dict = Field(..., description="物质信息：code/name/name_en/cas_no/category/producer 等")
    batch: dict = Field(..., description="批次信息：batch_no/certification_date/expiry_date")
    certificate: dict = Field({}, description="证书信息：cert_version/issued_by/issued_date")
    values: list[dict] = Field(..., description="定值记录列表：[{component,standard_value,value_unit,uncertainty,...}]")
    meta: dict = Field({}, description="附加信息：pack_spec/storage_condition/usage_note 等")


class CertificateOut(BaseModel):
    id: int
    batch_id: Optional[int] = None
    batch_no: Optional[str] = None
    material_code: Optional[str] = None
    material_name: Optional[str] = None
    cert_version: Optional[str] = None
    cert_no: Optional[str] = None
    file_path: Optional[str] = None
    original_filename: Optional[str] = None
    file_sha256: Optional[str] = None
    file_size: Optional[int] = None
    issued_by: Optional[str] = None
    issued_date: Optional[date] = None
    is_current: int = 1
    duplicate_of_id: Optional[int] = None
    verification_status: Optional[str] = None
    data_source: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- 用户 ----------
class UserCreate(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=6, max_length=64, description="初始密码（首次登录建议修改）")
    real_name: Optional[str] = None
    role: int = Field(3, ge=1, le=3, description="1=管理员 2=操作员 3=查询员")
    remark: Optional[str] = None


class UserUpdate(BaseModel):
    real_name: Optional[str] = None
    role: Optional[int] = Field(None, ge=1, le=3)
    remark: Optional[str] = None


class UserResetPassword(BaseModel):
    new_password: str = Field(..., min_length=6, max_length=64)


class UserOut(BaseModel):
    id: int
    username: str
    real_name: Optional[str] = None
    role: int
    role_name: str
    status: int
    last_login_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class LoginBody(BaseModel):
    username: str = Field(..., max_length=64)
    password: str = Field(..., max_length=64)


class LoginResult(BaseModel):
    token: str
    user_id: int
    username: str
    role: int
    role_name: str


class AuditLogOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    username_snapshot: Optional[str] = None
    action: str
    target_type: Optional[str] = None
    target_id: Optional[int] = None
    reason: Optional[str] = None
    request_id: Optional[str] = None
    source: Optional[str] = None
    created_at: datetime
    before_data: Optional[dict] = None
    after_data: Optional[dict] = None

    model_config = {"from_attributes": True}


class ManualVerificationCreate(BaseModel):
    target_type: str = Field("batch", description="待核验对象类型：batch/batch_value")
    target_id: int = Field(..., description="对象ID（batch 时为 batch_id）")
    basis: str = Field(..., max_length=512, description="提请确认的依据")
    note: Optional[str] = Field(None, max_length=512, description="提请确认的意见")


class ManualVerificationConfirmBody(BaseModel):
    basis: Optional[str] = Field(None, max_length=512, description="核验依据（缺省沿用提请依据）")
    note: Optional[str] = Field(None, max_length=512, description="核验意见")


class ManualVerificationRejectBody(BaseModel):
    reason: str = Field(..., max_length=512, description="驳回原因")


class ManualVerificationOut(BaseModel):
    id: int
    target_type: str
    target_id: int
    scope: Optional[str] = None
    expected_count: Optional[int] = None
    status: str
    requested_basis: Optional[str] = None
    requested_note: Optional[str] = None
    requested_by: Optional[str] = None
    requested_at: datetime
    confirmed_by: Optional[str] = None
    confirmed_by_user_id: Optional[int] = None
    confirmed_at: Optional[datetime] = None
    confirmed_basis: Optional[str] = None
    confirmed_note: Optional[str] = None
    rejected_by: Optional[str] = None
    rejected_at: Optional[datetime] = None
    reject_reason: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- 包装换算关系 ----------
class UnitConversionCreate(BaseModel):
    """新增包装换算：1 from_unit = factor to_unit；material_id 为空=全局"""
    material_id: Optional[int] = Field(None, description="物质ID（None=全局换算）")
    from_unit: str = Field(..., max_length=32, description="源单位，如 盒/瓶/mL")
    to_unit: str = Field(..., max_length=32, description="目标单位，如 支/mL")
    factor: Decimal = Field(..., gt=0, description="换算因子：1 from_unit = factor to_unit")
    source: Optional[str] = Field(None, description="manual/import/certificate")


class UnitConversionUpdate(BaseModel):
    factor: Optional[Decimal] = Field(None, gt=0, description="换算因子（必填且大于0）")
    source: Optional[str] = None


class UnitConversionOut(BaseModel):
    id: int
    material_id: Optional[int] = None
    from_unit: str
    to_unit: str
    factor: Decimal
    source: Optional[str] = None
    updated_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
