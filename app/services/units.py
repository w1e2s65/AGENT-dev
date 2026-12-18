# -*- coding: utf-8 -*-
"""统一计量单位处理（V2.3，P0-5）。

- 计数单位（瓶/支/盒/包/套/个）之间**不自动换算**（除非有明确的包装换算关系，另行配置）；
  只有同计数单位才能相加。
- 同维度（体积 L/mL/µL；质量 kg/g/mg/µg）按标准换算（Decimal，禁止 float）。
- 质量与体积之间、浓度（ng/mL、ng/µL、%mol/mol 等）不当作库存余量、不换算。
- 统一 μ/µ/u 表示差异；保留原始单位。
"""
from decimal import Decimal, localcontext

COUNTING_UNITS = {"瓶", "支", "盒", "包", "套", "个", "枚", "板"}
VOLUME_UNITS = {"L", "mL", "µL"}
MASS_UNITS = {"kg", "g", "mg", "µg"}

_ALIAS = {
    "ml": "mL", "l": "L", "ul": "µL", "μl": "µL", "µl": "µL",
    "ug": "µg", "μg": "µg", "μG": "µg", "µG": "µg",
    "KG": "kg", "Kg": "kg", "G": "g",
}


def normalize_unit(u: str | None) -> str | None:
    if u is None:
        return None
    u = u.strip().replace("μ", "µ").replace("μ", "µ")
    return _ALIAS.get(u, u)


def unit_dimension(u: str | None) -> str | None:
    """count / volume / mass / concentration(其它一律不可换算) / None"""
    u = normalize_unit(u)
    if u is None:
        return None
    if u in COUNTING_UNITS:
        return "count"
    if u in VOLUME_UNITS:
        return "volume"
    if u in MASS_UNITS:
        return "mass"
    return None


def same_counting(u1: str | None, u2: str | None) -> bool:
    return normalize_unit(u1) == normalize_unit(u2)


def convert(value, from_u: str, to_u: str) -> Decimal | None:
    """同维度换算；计数单位不同/跨维度返回 None。value 用 str/Decimal 传入。"""
    f, t = normalize_unit(from_u), normalize_unit(to_u)
    if f is None or t is None:
        return None
    v = Decimal(str(value))
    if f == t:
        return v
    df, dt = unit_dimension(f), unit_dimension(t)
    if df is None or df != dt or df == "count":
        return None
    if df == "volume":
        base = {"L": Decimal("1"), "mL": Decimal("0.001"), "µL": Decimal("0.000001")}
        return v * base[f] / base[t]
    if df == "mass":
        base = {"kg": Decimal("1"), "g": Decimal("0.001"), "mg": Decimal("0.000001"),
                "µg": Decimal("0.000000001")}
        return v * base[f] / base[t]
    return None


def conversion_factor(db, material_id, from_u, to_u) -> Decimal | None:
    """按 unit_conversion 表查询换算因子（1 from_unit = factor to_unit）。

    - 先查物质级（material_id），再查全局（material_id IS NULL），物质级优先；
    - 支持反向：若仅配置了 to_unit -> from_unit，则返回其倒数；
    - 无配置返回 None。全程 Decimal，禁止 float。
    """
    if db is None:
        return None
    f, t = normalize_unit(from_u), normalize_unit(to_u)
    if f is None or t is None or f == t:
        return None
    from sqlalchemy import select
    from ..models import UnitConversion

    def _lookup(mat_id):
        forward = db.execute(
            select(UnitConversion)
            .where(UnitConversion.from_unit == f, UnitConversion.to_unit == t,
                   UnitConversion.material_id == mat_id)
            .order_by(UnitConversion.id).limit(1)
        ).scalar_one_or_none()
        if forward is not None:
            return Decimal(forward.factor)
        reverse = db.execute(
            select(UnitConversion)
            .where(UnitConversion.from_unit == t, UnitConversion.to_unit == f,
                   UnitConversion.material_id == mat_id)
            .order_by(UnitConversion.id).limit(1)
        ).scalar_one_or_none()
        if reverse is not None:
            with localcontext() as ctx:
                ctx.prec = 40
                return Decimal(1) / Decimal(reverse.factor)
        return None

    if material_id is not None:
        factor = _lookup(material_id)
        if factor is not None:
            return factor
    return _lookup(None)


def convert_quantity(db, value, from_u, to_u, material_id=None) -> Decimal | None:
    """带包装换算表查询的统一换算（库存/采购/任务统计共用）。

    - 同单位 → 原值；
    - 同维度（体积/质量）→ 标准换算（Decimal）；
    - 计数单位之间 / 计数↔体积/质量 → 仅存在明确配置（先物质级、再全局）才换算；
    - 体积↔质量、浓度/未知单位 → 一律 None（不跨维度乱换）。
    """
    f, t = normalize_unit(from_u), normalize_unit(to_u)
    if f is None or t is None:
        return None
    v = Decimal(str(value))
    if f == t:
        return v
    df, dt = unit_dimension(f), unit_dimension(t)
    if df is not None and df == dt and df != "count":
        return convert(v, f, t)
    if df is None or dt is None:
        return None
    if df == "count" or dt == "count":
        factor = conversion_factor(db, material_id, f, t)
        if factor is not None:
            return v * factor
    return None


_MASS_SCALE = {
    "kg": Decimal("1"), "g": Decimal("1E-3"), "mg": Decimal("1E-6"),
    "µg": Decimal("1E-9"), "ng": Decimal("1E-12"), "pg": Decimal("1E-15"),
}
_VOLUME_SCALE = {"L": Decimal("1"), "mL": Decimal("1E-3"), "µL": Decimal("1E-6")}


def convert_concentration(value, from_u, to_u) -> Decimal | None:
    """浓度单位换算（质量/体积，如 ng/µL ↔ ng/mL 差 1000 倍）。

    - 仅支持 "质量/体积" 形式（ng/µL、mg/mL、g/mL、pg/µL 等）；
    - %mol/mol、%τ、% 等特殊/无量纲单位不跨单位换算（返回 None，仅同单位匹配）；
    - 全程 Decimal，禁止 float。
    """
    f, t = normalize_unit(from_u), normalize_unit(to_u)
    if f is None or t is None:
        return None
    v = Decimal(str(value))
    if f == t:
        return v
    fm, fv = _split_ratio(f)
    tm, tv = _split_ratio(t)
    if None in (fm, fv, tm, tv):
        return None
    if fm not in _MASS_SCALE or fv not in _VOLUME_SCALE \
            or tm not in _MASS_SCALE or tv not in _VOLUME_SCALE:
        return None
    return v * (_MASS_SCALE[fm] / _MASS_SCALE[tm]) * (_VOLUME_SCALE[tv] / _VOLUME_SCALE[fv])


def _split_ratio(u: str) -> tuple[str | None, str | None]:
    parts = u.split("/")
    if len(parts) != 2:
        return None, None
    return parts[0].strip(), parts[1].strip()
