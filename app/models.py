"""ORM 模型（与 schema.sql / migrations 保持一致）

状态枚举约定（字符串，便于扩展与可读）：
- material/batch.verification_status: pending(待核验) | certificate_verified(有证书证据) | verified(人工确认)
- material/batch.data_source: certificate | device_certificate | import | manual | demo
- stock.quantity_status: pending_count(待盘点) | confirmed(已盘点确认)
- stock.tracking_mode: bottle(整瓶计数) | container(容器明细管理)
- container.status: 1未开封 2使用中 3已耗尽 4已报废 5待盘点
- stock_log.change_type: 1入库 2领用/使用 3报废 4调整 5盘点 6开瓶
"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (DATE, DATETIME, JSON, BigInteger, Date, ForeignKey, Index,
                        Numeric, String, Text, UniqueConstraint)
from sqlalchemy.dialects.mysql import INTEGER as MysqlInteger
from sqlalchemy.dialects.mysql import TINYINT as MysqlTinyint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# 可用（可正常领用/推荐）的核验状态
# V2.2 兼容映射：certificate_verified/source_checked=已对照原件，verified/human_verified=人工确认；
# machine_extracted(机器提取)/conflict(冲突)/incomplete(不完整)/rejected(驳回) 一律不可用。
USABLE_VERIFY_STATUSES = ("verified", "human_verified", "certificate_verified", "source_checked")


class Material(Base):
    """标准物质主表"""
    __tablename__ = "material"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, comment="标准物质编号，如 GBW(E) 130103")
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="中文名称")
    name_en: Mapped[str | None] = mapped_column(String(255))
    cas_no: Mapped[str | None] = mapped_column(String(64))
    standard_value: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), comment="标准值/浓度值（物质默认定值）")
    value_unit: Mapped[str | None] = mapped_column(String(32), comment="标准值单位")
    rel_uncertainty: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), comment="相对扩展不确定度(%)")
    uncertainty_note: Mapped[str | None] = mapped_column(String(64), comment="包含因子说明，如 k=2")
    category: Mapped[str | None] = mapped_column(String(64), comment="类别：国家一级/国家二级/自配等")
    producer: Mapped[str | None] = mapped_column(String(255), comment="研制（生产）单位")
    producer_phone: Mapped[str | None] = mapped_column(String(64))
    pack_spec: Mapped[str | None] = mapped_column(String(255), comment="包装规格，如 2mL/瓶")
    storage_condition: Mapped[str | None] = mapped_column(String(255), comment="储存条件")
    usage_note: Mapped[str | None] = mapped_column(Text, comment="使用说明")
    min_sample_amount: Mapped[str | None] = mapped_column(String(64), comment="最小取样量")
    traceability_info: Mapped[str | None] = mapped_column(Text, comment="量值溯源信息")
    hazard_note: Mapped[str | None] = mapped_column(String(255))
    remark: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[int] = mapped_column(MysqlTinyint, default=1, nullable=False, comment="1=在用 2=停用")
    min_stock_quantity: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), comment="物质级库存下限")
    min_stock_unit: Mapped[str | None] = mapped_column(String(32), comment="库存下限单位")
    purchase_unit: Mapped[str | None] = mapped_column(String(32), comment="采购计量单位，如 瓶/支")
    purchase_pack_size: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), default=Decimal("1"), comment="每包装数量（按此向上取整）")
    opened_shelf_life_days: Mapped[int | None] = mapped_column(MysqlInteger, comment="开瓶后有效期（天），证书或人工配置")
    opening_policy: Mapped[str | None] = mapped_column(String(32), comment="single_use/immediate_use/time_limited/reusable/unknown")
    opened_shelf_life_hours: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True), comment="开瓶后限时使用（小时）")
    opened_shelf_life_minutes: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True), comment="开瓶后限时使用（分钟）")
    opening_rule_source: Mapped[str | None] = mapped_column(String(255), comment="开瓶规则来源（证书/页码/业务确认）")
    opening_rule_verified: Mapped[str | None] = mapped_column(String(32), comment="开瓶规则核验状态")
    min_sample_value: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), comment="最小取样数值")
    min_sample_unit: Mapped[str | None] = mapped_column(String(16), comment="最小取样单位")
    min_sample_source: Mapped[str | None] = mapped_column(String(255), comment="最小取样来源（证书/页码）")
    min_sample_page: Mapped[str | None] = mapped_column(String(16), comment="最小取样所在页码")
    verification_status: Mapped[str | None] = mapped_column(String(32), default="pending", comment="核验状态")
    data_source: Mapped[str | None] = mapped_column(String(32), comment="数据来源")
    source_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True), comment="来源：标准物质证书 certificate.id")
    source_device_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True), comment="来源：计量标准考核证书 device_certificate.id")
    source_type: Mapped[str | None] = mapped_column(String(32), comment="certificate/device_certificate/manual/demo")
    verified_by: Mapped[str | None] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column(DATETIME)
    verified_basis: Mapped[str | None] = mapped_column(String(255), comment="核验依据")
    verified_note: Mapped[str | None] = mapped_column(String(255), comment="核验意见")
    updated_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)

    batches: Mapped[list["Batch"]] = relationship(back_populates="material")


class Batch(Base):
    """批次表（定值等以 batch_value 为准，支持批次级覆盖）"""
    __tablename__ = "batch"
    __table_args__ = (UniqueConstraint("material_id", "batch_no", name="uk_batch"),)

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    material_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("material.id"), nullable=False)
    batch_no: Mapped[str] = mapped_column(String(64), nullable=False, comment="批次编号，全部按字符串保存，保留前导零")
    certification_date: Mapped[date | None] = mapped_column(DATE, comment="定值日期")
    expiry_date: Mapped[date | None] = mapped_column(DATE, comment="有效期至")
    status: Mapped[int] = mapped_column(MysqlTinyint, default=1, nullable=False, comment="1=在用 2=停用")
    verification_status: Mapped[str | None] = mapped_column(String(32), default="pending")
    data_source: Mapped[str | None] = mapped_column(String(32))
    source_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    source_device_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    source_type: Mapped[str | None] = mapped_column(String(32))
    verified_by: Mapped[str | None] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column(DATETIME)
    verified_basis: Mapped[str | None] = mapped_column(String(255))
    verified_note: Mapped[str | None] = mapped_column(String(255))
    opening_policy: Mapped[str | None] = mapped_column(String(32), comment="批次级开瓶规则（覆盖物质级）")
    opened_shelf_life_hours: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    opened_shelf_life_minutes: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    opening_rule_source: Mapped[str | None] = mapped_column(String(255))
    opening_rule_verified: Mapped[str | None] = mapped_column(String(32))
    min_sample_value: Mapped[Decimal | None] = mapped_column(Numeric(24, 12))
    min_sample_unit: Mapped[str | None] = mapped_column(String(16))
    min_sample_source: Mapped[str | None] = mapped_column(String(255))
    min_sample_page: Mapped[str | None] = mapped_column(String(16))
    storage_condition: Mapped[str | None] = mapped_column(Text, comment="批次级储存条件（覆盖物质主表）")
    usage_note: Mapped[str | None] = mapped_column(Text, comment="批次级使用说明（覆盖物质主表）")
    updated_by: Mapped[str | None] = mapped_column(String(64))
    remark: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)

    material: Mapped[Material] = relationship(back_populates="batches")
    stock: Mapped["Stock | None"] = relationship(back_populates="batch")
    certificates: Mapped[list["Certificate"]] = relationship(back_populates="batch")
    values: Mapped[list["BatchValue"]] = relationship(back_populates="batch")
    containers: Mapped[list["Container"]] = relationship(back_populates="batch")


class BatchValue(Base):
    """批次定值表：支持多组分/多波长/多温度，一批准多条；可为空则回落物质默认定值"""
    __tablename__ = "batch_value"
    __table_args__ = (UniqueConstraint("batch_id", "value_key", name="uk_batch_value"),)

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    batch_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("batch.id"), nullable=False)
    component: Mapped[str | None] = mapped_column(String(64), comment="组分名称")
    standard_value: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False, comment="标准值")
    value_unit: Mapped[str | None] = mapped_column(String(32), comment="标准值单位")
    uncertainty: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), comment="不确定度数值")
    uncertainty_type: Mapped[str | None] = mapped_column(String(16), comment="relative=相对 / expanded=扩展")
    uncertainty_unit: Mapped[str | None] = mapped_column(String(16), comment="不确定度单位（如 %）")
    coverage_factor: Mapped[str | None] = mapped_column(String(16), comment="包含因子 k")
    wavelength: Mapped[str | None] = mapped_column(String(32), comment="波长（多波长标准物质）")
    temperature: Mapped[str | None] = mapped_column(String(32), comment="温度条件")
    condition_note: Mapped[str | None] = mapped_column(String(255), comment="其他条件（带宽等）")
    source: Mapped[str | None] = mapped_column(String(32), comment="来源：certificate/import/manual")
    verification_status: Mapped[str | None] = mapped_column(String(32), default="certificate_verified")
    source_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True), comment="来源证书 certificate.id")
    source_device_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    source_type: Mapped[str | None] = mapped_column(String(32), comment="certificate/device_certificate/manual")
    source_page: Mapped[str | None] = mapped_column(String(16), comment="证书页码")
    source_table: Mapped[str | None] = mapped_column(String(16), comment="证书表格编号")
    source_field: Mapped[str | None] = mapped_column(String(64), comment="原字段位置")
    source_hash: Mapped[str | None] = mapped_column(String(64), comment="来源证书文件SHA256")
    source_pdf_page: Mapped[str | None] = mapped_column(String(16), comment="PDF物理页码（从1开始）")
    source_printed_page: Mapped[str | None] = mapped_column(String(16), comment="证书正文印刷页码")
    source_section: Mapped[str | None] = mapped_column(String(64), comment="定值所在章节")
    source_excerpt: Mapped[str | None] = mapped_column(Text, comment="原文摘录（追溯依据）")
    extraction_method: Mapped[str | None] = mapped_column(String(32), comment="pdftotext/ocr/manual")
    verified_by: Mapped[str | None] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column(DATETIME)
    verified_basis: Mapped[str | None] = mapped_column(String(255), comment="核验依据")
    verified_note: Mapped[str | None] = mapped_column(String(255), comment="核验意见")
    value_key: Mapped[str] = mapped_column(String(255), nullable=False, comment="唯一键哈希（幂等导入用）")
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)

    batch: Mapped[Batch] = relationship(back_populates="values")


class Stock(Base):
    """库存表（批次维度汇总；bottle 模式为唯一事实来源，container 模式为容器数量缓存）"""
    __tablename__ = "stock"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    batch_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("batch.id"), unique=True, nullable=False)
    quantity: Mapped[int] = mapped_column(MysqlInteger, default=0, nullable=False,
                                          comment="bottle模式=现存整瓶数；container模式=容器数量缓存")
    min_quantity: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), nullable=True, comment="批次库存下限（NULL=未配置）")
    location: Mapped[str | None] = mapped_column(String(64))
    quantity_status: Mapped[str | None] = mapped_column(String(32), default="pending_count",
                                                        comment="pending_count待盘点 / confirmed已确认")
    tracking_mode: Mapped[str | None] = mapped_column(String(16), default="bottle",
                                                      comment="bottle整瓶 / container容器明细")
    data_source: Mapped[str | None] = mapped_column(String(32))
    last_counted_at: Mapped[datetime | None] = mapped_column(DATETIME)
    updated_by: Mapped[str | None] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)

    batch: Mapped[Batch] = relationship(back_populates="stock")


class Container(Base):
    """容器表：开瓶余量/气瓶独立管理，是 container 模式的唯一库存事实来源"""
    __tablename__ = "container"
    __table_args__ = (UniqueConstraint("batch_id", "container_code", name="uk_container_code"),)

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    batch_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("batch.id"), nullable=False)
    container_code: Mapped[str] = mapped_column(String(64), nullable=False, comment="容器编号")
    initial_quantity: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False, comment="初始数量")
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False, comment="剩余数量")
    quantity_unit: Mapped[str] = mapped_column(String(32), nullable=False, comment="数量单位（不同单位禁止混加）")
    opened_at: Mapped[datetime | None] = mapped_column(DATETIME)
    opened_by: Mapped[str | None] = mapped_column(String(64))
    opened_by_user_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    opened_expiry_date: Mapped[date | None] = mapped_column(DATE, comment="开瓶有效期（与批次有效期取较早者生效）")
    opened_expiry_at: Mapped[datetime | None] = mapped_column(DATETIME, comment="开瓶有效截止时间（精确到秒）")
    first_used_at: Mapped[datetime | None] = mapped_column(DATETIME, comment="首次实际使用时间")
    last_used_at: Mapped[datetime | None] = mapped_column(DATETIME, comment="最近使用时间")
    discarded_at: Mapped[datetime | None] = mapped_column(DATETIME, comment="报废/待处置时间")
    location: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[int] = mapped_column(MysqlTinyint, default=1, nullable=False,
                                        comment="1未开封 2使用中 3已耗尽 4已报废 5待盘点")
    quantity_status: Mapped[str | None] = mapped_column(String(32), default="pending_count",
                                                        comment="pending_count待盘点 / confirmed已确认")
    low_quantity: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), comment="单瓶低余量阈值")
    remark: Mapped[str | None] = mapped_column(String(255))
    data_source: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)

    batch: Mapped[Batch] = relationship(back_populates="containers")


class StockLog(Base):
    """出入库流水表：append-only，所有库存变动的不可篡改记录"""
    __tablename__ = "stock_log"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    batch_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("batch.id"), nullable=False)
    container_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    change_type: Mapped[int] = mapped_column(MysqlTinyint, nullable=False,
                                             comment="1入库 2领用/使用 3报废 4调整 5盘点 6开瓶")
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False, comment="变动数量（实际单位见 quantity_unit）")
    quantity_unit: Mapped[str | None] = mapped_column(String(32))
    before_quantity: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), comment="变动前数量")
    after_quantity: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), comment="变动后数量")
    operator: Mapped[str | None] = mapped_column(String(64), comment="实际经手人（保留旧字段）")
    operator_user_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True), comment="系统操作人用户id")
    handled_by: Mapped[str | None] = mapped_column(String(64), comment="实际经手人姓名")
    purpose: Mapped[str | None] = mapped_column(String(255))
    reason: Mapped[str | None] = mapped_column(String(255), comment="盘点/报废/调整原因")
    task: Mapped[str | None] = mapped_column(String(128), comment="关联检定/校准任务")
    request_id: Mapped[str | None] = mapped_column(String(64), unique=True, comment="幂等ID")
    idempotency_key: Mapped[str | None] = mapped_column(String(64), comment="完整业务参数哈希（同 request_id 参数一致性校验）")
    data_source: Mapped[str | None] = mapped_column(String(32), default="operation")
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)


class Certificate(Base):
    """标准物质证书档案表（原件+元数据+核验状态；人工确认前不得标记为已核验）"""
    __tablename__ = "certificate"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    batch_id: Mapped[int | None] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("batch.id"), nullable=True, comment="所属批次（上传草稿可为空）")
    cert_version: Mapped[str | None] = mapped_column(String(16), comment="证书版本号")
    cert_no: Mapped[str | None] = mapped_column(String(64), comment="证书编号（如有）")
    file_path: Mapped[str | None] = mapped_column(String(512), comment="受控相对路径（attachments/ 下）")
    original_filename: Mapped[str | None] = mapped_column(String(255), comment="原始文件名")
    source_path: Mapped[str | None] = mapped_column(String(512), comment="原始来源路径（归档前）")
    file_sha256: Mapped[str | None] = mapped_column(String(64), index=True, comment="文件SHA256，用于重复检测")
    file_size: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    mime_type: Mapped[str | None] = mapped_column(String(64), default="application/pdf")
    file_type: Mapped[str | None] = mapped_column(String(32), comment="certificate标准物质证书/record记录/verification检定记录等")
    issued_by: Mapped[str | None] = mapped_column(String(255), comment="发证单位")
    issued_date: Mapped[date | None] = mapped_column(DATE, comment="发证/定值日期")
    is_current: Mapped[int] = mapped_column(MysqlTinyint, default=1, comment="1=当前版本 0=历史版本")
    duplicate_of_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True), comment="完全相同的文件副本指向首条记录")
    extraction_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    verification_status: Mapped[str | None] = mapped_column(String(32), default="pending_extraction",
                                                           comment="pending_extraction/pending/verified/rejected")
    data_source: Mapped[str | None] = mapped_column(String(32), comment="certificate/import/upload/manual")
    uploaded_by: Mapped[str | None] = mapped_column(String(64))
    updated_by: Mapped[str | None] = mapped_column(String(64))
    remark: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)

    batch: Mapped[Batch | None] = relationship(back_populates="certificates")


class CertificateExtraction(Base):
    """Agent 识别结果草稿：人工确认前只保存在这里，不生成正式档案"""
    __tablename__ = "certificate_extraction"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    certificate_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("certificate.id"), nullable=False)
    extracted_json: Mapped[dict | None] = mapped_column(JSON, comment="Agent提交的结构化识别结果")
    validation_errors: Mapped[dict | None] = mapped_column(JSON, comment="字段校验结果")
    status: Mapped[str] = mapped_column(String(32), default="pending", comment="pending/confirmed/rejected")
    uploaded_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    uploaded_by: Mapped[str | None] = mapped_column(String(64))
    uploaded_by_user_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DATETIME)
    confirmed_by: Mapped[str | None] = mapped_column(String(64))
    confirmed_by_user_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    reject_reason: Mapped[str | None] = mapped_column(String(255))
    source: Mapped[str | None] = mapped_column(String(32), default="agent")
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class Device(Base):
    """仪器/检定装置表（F8：区分计量标准考核证书与设备自身检定/校准记录）"""
    __tablename__ = "device"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    device_type: Mapped[str | None] = mapped_column(String(32), default="measurement_standard",
                                                    comment="measurement_standard计量标准装置/supporting配套仪器")
    asset_no: Mapped[str | None] = mapped_column(String(64), comment="资产编号")
    metrology_code: Mapped[str | None] = mapped_column(String(32), comment="计量标准代码")
    model: Mapped[str | None] = mapped_column(String(64), comment="设备型号")
    manufacturer: Mapped[str | None] = mapped_column(String(128), comment="制造厂家")
    serial_no: Mapped[str | None] = mapped_column(String(64), comment="出厂编号")
    owner_unit: Mapped[str | None] = mapped_column(String(128), comment="建标单位")
    location: Mapped[str | None] = mapped_column(String(64), comment="存放位置")
    manager: Mapped[str | None] = mapped_column(String(64), comment="管理人员")
    verify_range: Mapped[str | None] = mapped_column(Text)
    uncertainty: Mapped[str | None] = mapped_column(String(255))
    cert_no: Mapped[str | None] = mapped_column(String(64), comment="计量标准考核证书编号")
    cert_valid_from: Mapped[date | None] = mapped_column(DATE, comment="考核证书有效期起")
    cert_valid_to: Mapped[date | None] = mapped_column(DATE, comment="考核证书有效期至（仅考核证书，不等同校准有效期）")
    verification_cycle_months: Mapped[int | None] = mapped_column(MysqlInteger, comment="检定/校准周期（月）")
    last_verification_date: Mapped[date | None] = mapped_column(DATE, comment="上次检定/校准日期")
    next_verification_date: Mapped[date | None] = mapped_column(DATE, comment="下次检定/校准日期")
    status: Mapped[int] = mapped_column(MysqlTinyint, default=1, nullable=False, comment="1=启用 2=停用")
    verification_status: Mapped[str | None] = mapped_column(String(32), default="pending")
    data_source: Mapped[str | None] = mapped_column(String(32))
    source_device_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True),
                                                                    comment="来源：考核证书 device_certificate.id")
    source_type: Mapped[str | None] = mapped_column(String(32), comment="device_certificate/manual/demo")
    updated_by: Mapped[str | None] = mapped_column(String(64))
    remark: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)

    materials: Mapped[list["DeviceMaterial"]] = relationship(back_populates="device")
    certificates: Mapped[list["DeviceCertificate"]] = relationship(back_populates="device")


class DeviceCertificate(Base):
    """设备证书档案：区分考核证书/检定证书/校准证书，支持历史版本"""
    __tablename__ = "device_certificate"
    __table_args__ = (
        Index("idx_device_cert", "device_id", "cert_type", "cert_no"),
    )

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("device.id"), nullable=False)
    cert_type: Mapped[str] = mapped_column(String(32), default="assessment",
                                           comment="assessment考核/verification检定/calibration校准")
    cert_no: Mapped[str | None] = mapped_column(String(64))
    cert_version: Mapped[str | None] = mapped_column(String(16))
    valid_from: Mapped[date | None] = mapped_column(DATE)
    valid_to: Mapped[date | None] = mapped_column(DATE)
    file_path: Mapped[str | None] = mapped_column(String(512))
    original_filename: Mapped[str | None] = mapped_column(String(255))
    file_sha256: Mapped[str | None] = mapped_column(String(64))
    issued_by: Mapped[str | None] = mapped_column(String(255))
    issued_date: Mapped[date | None] = mapped_column(DATE)
    is_current: Mapped[int] = mapped_column(MysqlTinyint, default=1)
    source_path: Mapped[str | None] = mapped_column(String(512))
    data_source: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)

    device: Mapped[Device] = relationship(back_populates="certificates")
    values: Mapped[list["DeviceCertificateValue"]] = relationship(back_populates="certificate")


class DeviceCertificateValue(Base):
    """考核证书组分定值表（多组分物质证书参考值；按 is_current 区分现行/历史版本）"""
    __tablename__ = "device_certificate_value"
    __table_args__ = (UniqueConstraint("device_certificate_id", "value_key", name="uk_devcert_value"),)

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    device_certificate_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("device_certificate.id"), nullable=False)
    component: Mapped[str] = mapped_column(String(64), nullable=False, comment="组分名称，如 偶氮苯/马拉硫磷")
    standard_value: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False, comment="证书参考浓度")
    value_unit: Mapped[str | None] = mapped_column(String(32), comment="单位（ng/µL 与 ng/mL 相差1000倍，禁止混用）")
    uncertainty: Mapped[Decimal | None] = mapped_column(Numeric(24, 12))
    uncertainty_type: Mapped[str | None] = mapped_column(String(16), default="relative")
    uncertainty_unit: Mapped[str | None] = mapped_column(String(16), default="%")
    coverage_factor: Mapped[str | None] = mapped_column(String(16))
    source_page: Mapped[str | None] = mapped_column(String(16))
    source_table: Mapped[str | None] = mapped_column(String(16))
    source_field: Mapped[str | None] = mapped_column(String(64))
    source_type: Mapped[str | None] = mapped_column(String(32), default="device_certificate")
    verification_status: Mapped[str | None] = mapped_column(
        String(32), default="machine_extracted",
        comment="machine_extracted/source_checked/human_verified/conflict/incomplete")
    verified_by: Mapped[str | None] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column(DATETIME)
    extraction_method: Mapped[str | None] = mapped_column(String(32), comment="ocr/pdftotext/manual")
    value_key: Mapped[str] = mapped_column(String(255), nullable=False, comment="幂等唯一键")
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)

    certificate: Mapped[DeviceCertificate] = relationship(back_populates="values")


class DeviceMaterial(Base):
    """仪器-标准物质关联表（兼容旧接口，保留不动）"""
    __tablename__ = "device_material"
    __table_args__ = (UniqueConstraint("device_id", "material_id", name="uk_dev_mat"),)

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("device.id"), nullable=False)
    material_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("material.id"), nullable=False)
    usage_note: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)

    device: Mapped[Device] = relationship(back_populates="materials")
    material: Mapped[Material] = relationship()


class Project(Base):
    """检定/校准项目表（F1：独立检定项目管理）"""
    __tablename__ = "project"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, comment="项目编号/规程代码，如 JJG 700-2016")
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str | None] = mapped_column(String(64), comment="项目类别：检定/校准/测试")
    description: Mapped[str | None] = mapped_column(Text)
    standard_code: Mapped[str | None] = mapped_column(String(64), comment="对应计量标准代码")
    status: Mapped[int] = mapped_column(MysqlTinyint, default=1, nullable=False, comment="1=在用 2=停用")
    verification_status: Mapped[str | None] = mapped_column(String(32), default="pending")
    data_source: Mapped[str | None] = mapped_column(String(32))
    source_device_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True),
                                                                    comment="来源：考核证书 device_certificate.id")
    source_type: Mapped[str | None] = mapped_column(String(32))
    verified_by: Mapped[str | None] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column(DATETIME)
    verified_basis: Mapped[str | None] = mapped_column(String(255), comment="核验依据")
    verified_note: Mapped[str | None] = mapped_column(String(255), comment="核验意见")
    updated_by: Mapped[str | None] = mapped_column(String(64))
    remark: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class ProjectMaterial(Base):
    """项目-标准物质关联（必需/可选、预计用量、浓度要求等）"""
    __tablename__ = "project_material"
    __table_args__ = (UniqueConstraint("project_id", "material_id", name="uk_project_material"),)

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("project.id"), nullable=False)
    material_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("material.id"), nullable=False)
    requirement_type: Mapped[str] = mapped_column(String(16), default="required",
                                                  comment="required必需 / optional可选")
    expected_usage: Mapped[Decimal | None] = mapped_column(Numeric(24, 12), comment="预计单次用量")
    usage_unit: Mapped[str | None] = mapped_column(String(32), comment="使用单位")
    concentration_requirement: Mapped[str | None] = mapped_column(String(255), comment="浓度要求")
    usage_note: Mapped[str | None] = mapped_column(String(255), comment="使用说明")
    basis: Mapped[str | None] = mapped_column(String(255), comment="关联依据（证书编号等）")
    verification_status: Mapped[str | None] = mapped_column(String(32), default="pending",
                                                            comment="confirmed已确认 / pending待确认")
    source_device_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    source_type: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class ProjectDevice(Base):
    """项目-设备关联（主标准/配套仪器，必需或可选）"""
    __tablename__ = "project_device"
    __table_args__ = (UniqueConstraint("project_id", "device_id", name="uk_project_device"),)

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("project.id"), nullable=False)
    device_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("device.id"), nullable=False)
    relation_role: Mapped[str | None] = mapped_column(String(32), default="supporting",
                                                      comment="measurement_standard主标准/supporting配套")
    requirement_type: Mapped[str | None] = mapped_column(String(16), default="required")
    usage_note: Mapped[str | None] = mapped_column(String(255))
    basis: Mapped[str | None] = mapped_column(String(255))
    verification_status: Mapped[str | None] = mapped_column(String(32), default="pending")
    source_device_certificate_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    source_type: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class User(Base):
    """系统用户表（F6）：role 1=管理员 2=操作员 3=查询员"""
    __tablename__ = "sys_user"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    salt: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="旧格式保留；PBKDF2 已内含盐")
    real_name: Mapped[str | None] = mapped_column(String(64))
    role: Mapped[int] = mapped_column(MysqlTinyint, default=3, nullable=False, comment="1=管理员 2=操作员 3=查询员")
    status: Mapped[int] = mapped_column(MysqlTinyint, default=1, nullable=False, comment="1=启用 2=停用")
    last_login_at: Mapped[datetime | None] = mapped_column(DATETIME)
    remark: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class AuditLog(Base):
    """统一审计日志（append-only，与业务变更同事务写入）"""
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(MysqlInteger(unsigned=True), "mysql"),
                                    primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    username_snapshot: Mapped[str | None] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(32))
    target_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    before_data: Mapped[dict | None] = mapped_column(JSON)
    after_data: Mapped[dict | None] = mapped_column(JSON)
    reason: Mapped[str | None] = mapped_column(String(255))
    request_id: Mapped[str | None] = mapped_column(String(64))
    source: Mapped[str | None] = mapped_column(String(32), default="api")
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)


class AlertEvent(Base):
    """预警事件表：去重（active_key）、生命周期（首见/末见/已读/处理/解除/再触发）"""
    __tablename__ = "alert_event"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False,
                                            comment="expired/expiring/low_stock_batch/low_stock_material/"
                                                    "low_container/exhausted/pending_count/projected_shortage/"
                                                    "opened_expiring/device_cert_expiring/device_cert_expired/"
                                                    "device_calibration_expiring/device_calibration_expired")
    severity: Mapped[str] = mapped_column(String(16), default="info", comment="info/warning/critical")
    target_type: Mapped[str | None] = mapped_column(String(32))
    target_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    dedupe_key: Mapped[str] = mapped_column(String(255), nullable=False)
    active_key: Mapped[str | None] = mapped_column(String(255), unique=True, comment="打开状态时的去重键，解除后置NULL")
    status: Mapped[str] = mapped_column(String(16), default="open", comment="open/resolved")
    title: Mapped[str | None] = mapped_column(String(255))
    message: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict | None] = mapped_column(JSON)
    first_seen_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    last_seen_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    resolved_at: Mapped[datetime | None] = mapped_column(DATETIME)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DATETIME)
    handled_at: Mapped[datetime | None] = mapped_column(DATETIME)
    handled_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class SystemSetting(Base):
    """系统配置表（预警天数、库存阈值等）"""
    __tablename__ = "system_setting"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    value: Mapped[dict | None] = mapped_column(JSON)
    description: Mapped[str | None] = mapped_column(String(255))
    updated_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class PurchaseInTransit(Base):
    """在途采购登记（如有数据；无数据不影响建议）"""
    __tablename__ = "purchase_in_transit"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    material_id: Mapped[int] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("material.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False)
    quantity_unit: Mapped[str | None] = mapped_column(String(32))
    expected_date: Mapped[date | None] = mapped_column(DATE)
    supplier: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str | None] = mapped_column(String(16), default="open", comment="open/arrived/cancelled")
    remark: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class ManualVerificationRequest(Base):
    """人工核验待确认请求（V2.3.2）：来源无法对应到已登录且具备核验权限的账号时，
    不代填核验人、不伪造签字，生成 pending 请求；待有权限账号登录后确认才写入 human_verified。"""
    __tablename__ = "manual_verification_request"
    __table_args__ = (Index("idx_mvr_target", "target_type", "target_id"),
                      Index("idx_mvr_status", "status"))

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="batch/batch_value/material")
    target_id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), nullable=False, comment="对象ID")
    scope: Mapped[str | None] = mapped_column(String(32), default="batch_values")
    expected_count: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    target_ids: Mapped[list | None] = mapped_column(JSON, comment="精确的待核验对象ID列表")
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False,
                                       comment="pending/confirmed/rejected/cancelled")
    requested_basis: Mapped[str | None] = mapped_column(String(512))
    requested_note: Mapped[str | None] = mapped_column(String(512))
    requested_by: Mapped[str | None] = mapped_column(String(64), default="system")
    requested_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    confirmed_by: Mapped[str | None] = mapped_column(String(64), comment="实际确认人账号（真实登录身份）")
    confirmed_by_user_id: Mapped[int | None] = mapped_column(MysqlInteger(unsigned=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DATETIME)
    confirmed_basis: Mapped[str | None] = mapped_column(String(512))
    confirmed_note: Mapped[str | None] = mapped_column(String(512))
    rejected_by: Mapped[str | None] = mapped_column(String(64))
    rejected_at: Mapped[datetime | None] = mapped_column(DATETIME)
    reject_reason: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class UnitConversion(Base):
    """包装换算关系表：1 from_unit = factor to_unit；material_id 为 NULL 表示全局换算"""
    __tablename__ = "unit_conversion"
    __table_args__ = (UniqueConstraint("material_id", "from_unit", "to_unit", name="uk_unit_conv"),)

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    material_id: Mapped[int | None] = mapped_column(
        MysqlInteger(unsigned=True), ForeignKey("material.id"), nullable=True,
        comment="物质ID（NULL=全局换算，适用于所有物质）")
    from_unit: Mapped[str] = mapped_column(String(32), nullable=False, comment="源单位，如 盒/瓶/mL")
    to_unit: Mapped[str] = mapped_column(String(32), nullable=False, comment="目标单位，如 支/mL")
    factor: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False,
                                            comment="换算因子：1 from_unit = factor to_unit")
    source: Mapped[str | None] = mapped_column(String(32), comment="manual/import/certificate")
    updated_by: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now, onupdate=datetime.now)


class SchemaMigration(Base):
    """数据库版本管理表"""
    __tablename__ = "schema_migrations"

    id: Mapped[int] = mapped_column(MysqlInteger(unsigned=True), primary_key=True, autoincrement=True)
    version: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(255))
    checksum: Mapped[str | None] = mapped_column(String(64))
    applied_at: Mapped[datetime] = mapped_column(DATETIME, default=datetime.now)
