# -*- coding: utf-8 -*-
"""浓度/组分/条件要求解析与匹配（F2 任务判断）。

project_material.concentration_requirement 为可解释文本，约定格式（空格分隔键值对，
多个组分/条件用 "；" / ";" 或换行分隔）：

    组分=偶氮苯 浓度=10 ng/µL            # 精确匹配（=，容差 0）
    组分=偶氮苯 浓度≥10 ng/µL            # 范围匹配
    组分=偶氮苯 浓度=10±0.5 ng/µL        # 容差匹配
    组分=透射比 波长=235.0 nm 温度=20℃    # 条件匹配（存在该条件下定值即满足）
    组分=透射比 波长=235.0 nm 温度=20℃ 浓度=18.1 %τ   # 条件 + 浓度

也兼容 "组分=偶氮苯 10 ng/µL" 这种"组分名 + 数值 + 单位"裸写形式。

未解析出任何要求（空文本/无组分/无浓度/无条件）时返回空列表，不阻断。
"""
import re
from dataclasses import dataclass
from decimal import Decimal

from .units import convert_concentration, normalize_unit

_CLAUSE_SPLIT = re.compile(r"[；;\n]+")
_COMPONENT_RE = re.compile(r"(?:组分|component)\s*[:=：]\s*([^\s]+)")
_CONC_RE = re.compile(
    r"(?:浓度|concentration)\s*[:=：]?\s*"
    r"([≥≤<>~±]?)\s*(\d+(?:\.\d+)?)\s*"
    r"(?:±\s*(\d+(?:\.\d+)?))?\s*([^\s；;]+)"
)
_WAVELENGTH_RE = re.compile(r"(?:波长|wavelength)\s*[:=：]\s*(\d+(?:\.\d+)?)\s*(nm)?")
_TEMPERATURE_RE = re.compile(r"(?:温度|temperature)\s*[:=：]\s*(\d+(?:\.\d+)?)\s*℃?")
_BANDWIDTH_RE = re.compile(r"(?:带宽|bandwidth)\s*[:=：]\s*(\d+(?:\.\d+)?)\s*(nm)?")
_BARE_CONC_RE = re.compile(r"(\d+(?:\.\d+)?)\s*([^\s；;]+)")
_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)")


@dataclass
class Requirement:
    component: str | None = None
    value: Decimal | None = None
    unit: str | None = None
    op: str = "="          # = >= <= > < ~
    tolerance: Decimal | None = None
    wavelength: str | None = None
    temperature: str | None = None
    bandwidth: str | None = None
    raw: str = ""


def parse_requirements(text: str | None) -> list[Requirement]:
    if not text or not text.strip():
        return []
    out: list[Requirement] = []
    for clause in _CLAUSE_SPLIT.split(text):
        clause = clause.strip()
        if not clause:
            continue
        req = _parse_clause(clause)
        if req is not None:
            out.append(req)
    return out


def _parse_clause(clause: str) -> Requirement | None:
    req = Requirement(raw=clause)

    m = _COMPONENT_RE.search(clause)
    if m:
        req.component = m.group(1).strip()
    m = _WAVELENGTH_RE.search(clause)
    if m:
        req.wavelength = f"{m.group(1)} nm"
    m = _TEMPERATURE_RE.search(clause)
    if m:
        req.temperature = f"{m.group(1)}℃"
    m = _BANDWIDTH_RE.search(clause)
    if m:
        req.bandwidth = f"{m.group(1)}nm"

    m = _CONC_RE.search(clause)
    if m:
        req.op = m.group(1) or "="
        req.value = Decimal(m.group(2))
        if m.group(3):
            req.tolerance = Decimal(m.group(3))
        req.unit = m.group(4).strip()
        return req

    # 无显式"浓度"键时，允许"数值 + 单位"裸写（单位须含 "/" 或以 % 开头，避免误吞波长/温度）
    if req.component or req.wavelength or req.temperature or req.bandwidth:
        for bm in _BARE_CONC_RE.finditer(clause):
            unit = bm.group(2)
            if "/" in unit or unit.startswith("%"):
                req.value = Decimal(bm.group(1))
                req.unit = unit
                req.op = "="
                break

    # 既无组分、浓度，又无条件 → 视为未配置
    if req.component is None and req.value is None and req.wavelength is None \
            and req.temperature is None and req.bandwidth is None:
        return None
    return req


def match_batch(batch_values, requirements: list[Requirement]) -> tuple[bool, list[str]]:
    """对单个批次的 batch_value 列表逐个匹配所有要求。返回 (是否全部满足, 原因列表)。"""
    reasons: list[str] = []
    for req in requirements:
        ok, reason = _match_requirement(batch_values, req)
        if not ok:
            reasons.append(reason)
    return (not reasons), reasons


def _candidates(batch_values, req: Requirement):
    out = []
    for bv in batch_values:
        if req.component is not None and _norm(bv.component) != _norm(req.component):
            continue
        if req.wavelength is not None and _norm_wavelength(bv.wavelength) != req.wavelength:
            continue
        if req.temperature is not None and _norm_temperature(bv.temperature) != req.temperature:
            continue
        if req.bandwidth is not None and not _match_bandwidth(bv, req.bandwidth):
            continue
        out.append(bv)
    return out


def _match_requirement(batch_values, req: Requirement) -> tuple[bool, str]:
    candidates = _candidates(batch_values, req)
    if req.value is None:
        if candidates:
            return True, ""
        return False, f"可用批次未找到满足条件 {_describe_conditions(req)} 的批次定值"

    for bv in candidates:
        if _value_matches(bv, req):
            return True, ""

    sample = _sample_text(candidates)
    need = _need_text(req)
    comp = req.component or "组分"
    if sample is not None:
        return False, f"组分 {comp} 需要 {need}，现有批次为 {sample}"
    return False, f"组分 {comp} 需要 {need}，可用批次无匹配定值"


def _value_matches(bv, req: Requirement) -> bool:
    if bv.standard_value is None or bv.value_unit is None:
        return False
    target = req.unit
    if normalize_unit(bv.value_unit) == normalize_unit(target):
        cv = Decimal(bv.standard_value)
    else:
        cv = convert_concentration(bv.standard_value, bv.value_unit, target)
        if cv is None:
            return False
    return _satisfies(cv, req.value, req.op, req.tolerance)


def _satisfies(cv: Decimal, value: Decimal, op: str, tolerance: Decimal | None) -> bool:
    if op in (">=", "≥"):
        return cv >= value
    if op in ("<=", "≤"):
        return cv <= value
    if op == ">":
        return cv > value
    if op == "<":
        return cv < value
    # "=" / "~" / "±"
    diff = abs(cv - value)
    if tolerance is not None:
        return diff <= tolerance
    return diff == 0


def _sample_text(candidates) -> str | None:
    for bv in candidates:
        if bv.standard_value is not None and bv.value_unit is not None:
            return f"{_fmt_decimal(bv.standard_value)} {bv.value_unit}"
    return None


def _need_text(req: Requirement) -> str:
    unit = req.unit or ""
    if req.tolerance is not None:
        val = f"{_fmt_decimal(req.value)}±{_fmt_decimal(req.tolerance)} {unit}"
    else:
        val = f"{_fmt_decimal(req.value)} {unit}"
    if req.op in (">=", "≥"):
        return f"≥{val}"
    if req.op in ("<=", "≤"):
        return f"≤{val}"
    if req.op in (">", "<"):
        return f"{req.op}{val}"
    return val


def _describe_conditions(req: Requirement) -> str:
    parts = []
    if req.component:
        parts.append(f"组分 {req.component}")
    if req.wavelength:
        parts.append(f"波长 {req.wavelength}")
    if req.temperature:
        parts.append(f"温度 {req.temperature}")
    if req.bandwidth:
        parts.append(f"带宽 {req.bandwidth}")
    return "、".join(parts) if parts else "浓度要求"


def _match_bandwidth(bv, bandwidth: str) -> bool:
    note = re.sub(r"\s+", "", bv.condition_note or "")
    bw = re.sub(r"\s+", "", bandwidth)
    return bool(note) and bw in note


def _norm_wavelength(s) -> str:
    m = _NUM_RE.search(str(s or ""))
    return f"{m.group(1)} nm" if m else _norm(s)


def _norm_temperature(s) -> str:
    m = _NUM_RE.search(str(s or ""))
    return f"{m.group(1)}℃" if m else _norm(s)


def _norm(s) -> str:
    if s is None:
        return ""
    return normalize_unit(str(s)).strip()


def _fmt_decimal(v) -> str:
    s = format(Decimal(v), "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s
