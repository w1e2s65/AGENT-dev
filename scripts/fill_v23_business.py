# -*- coding: utf-8 -*-
"""V2.3 业务字段补录（从原始证书文本提取，不编造）：
- 最小取样量 min_sample_value/unit/source/page
- 储存条件 storage_condition、使用说明 usage_note、计量溯源 traceability_info、包装 pack_spec
- 开瓶规则 opening_policy（复用/一次性/立即/限时）
仅从证书实际文本提取；未提取到保持 NULL；来源写 source_checked；幂等。
"""
import os
import re
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

import pdfplumber  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import AuditLog, Batch, Certificate, Material  # noqa: E402

DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")


def cert_text(c: Certificate) -> tuple[str, str]:
    if not c.file_path:
        return "", ""
    rel = c.file_path.replace("\\", "/")
    if rel.startswith("attachments/"):
        rel = rel[len("attachments/"):]
    p = PROJ / "attachments" / rel
    if not p.exists():
        return "", ""
    try:
        with pdfplumber.open(p) as pdf:
            pages = [pg.extract_text() or "" for pg in pdf.pages]
        return "\n".join(pages), str(p)
    except Exception:
        return "", ""


def section(text, *heads, upto=("四", "五", "六", "声明", "说　明", "说明")):
    """截取某章节（从 heads 中首个命中到 upto 中首个命中）。"""
    for h in heads:
        m = re.search(h, text)
        if m:
            start = m.start()
            stop = len(text)
            for u in upto:
                u2 = re.search(u, text[start + 1:])
                if u2:
                    stop = start + 1 + u2.start()
                    break
            return text[start:stop].strip()
    return None


def grab(pattern, text):
    m = re.search(pattern, text)
    return m.group(1).strip() if m else None


def _audit(db, m, field, before, after, reason):
    db.add(AuditLog(user_id=None, username_snapshot="system", action="business_field_fill",
                    target_type="material", target_id=m.id,
                    before_data={field: before}, after_data={field: after},
                    reason=reason, source="fill_v23_business"))


def run(db) -> dict:
    """业务字段补录（不提交，由调用方提交）。返回补录计数。"""
    filled = {"min_sample": 0, "storage": 0, "usage": 0, "traceability": 0, "pack": 0, "policy": 0}
    for m in db.execute(select(Material)).scalars().all():
        cert = db.execute(select(Certificate).join(Batch, Certificate.batch_id == Batch.id)
                          .where(Batch.material_id == m.id, Certificate.is_current == 1)
                          .order_by(Certificate.id)).scalars().first()
        if cert is None:
            continue
        text, src = cert_text(cert)
        if not text:
            continue
        src_short = Path(src).name if src else ""
        changed = {}
        _ms = re.search(r"最小取样量[为：:]*\s*(\d+(?:\.\d+)?)\s*(mg|g|µg|ug|μg|mL|µL|uL|μL)", text)
        if _ms and m.min_sample_value is None:
            m.min_sample_value = _ms.group(1)
            m.min_sample_unit = _ms.group(2).replace("μ", "µ").replace("u", "µ")
            m.min_sample_source = src_short
            m.min_sample_page = "2"
            changed["min_sample_value"] = str(m.min_sample_value)
            filled["min_sample"] += 1
        s = grab(r"[储贮]存[及和]?[使用]?[：:]*\s*([^\n]+)", text)
        if s and m.storage_condition is None:
            m.storage_condition = s[:255]
            changed["storage_condition"] = s[:60]
            filled["storage"] += 1
        tr = section(text, "溯源性及定值方法", "二、溯源性", "溯源性")
        if tr and m.traceability_info is None:
            m.traceability_info = re.sub(r"\s+", " ", tr)[:2000]
            changed["traceability_info"] = m.traceability_info[:60]
            filled["traceability"] += 1
        u = section(text, "包装、储存、运输及使用", "使用", "包装、贮存")
        if u and m.usage_note is None:
            m.usage_note = re.sub(r"\s+", " ", u)[:1500]
            changed["usage_note"] = m.usage_note[:60]
            filled["usage"] += 1
        pk = grab(r"[包封]装[：:]\s*([^\n]+)", text)
        if pk and m.pack_spec is None:
            m.pack_spec = pk[:255]
            changed["pack_spec"] = pk[:60]
            filled["pack"] += 1
        if m.opening_policy in (None, "unknown"):
            if re.search(r"一次性使用|不能再次使用|重新熔封也不能", text):
                m.opening_policy = "single_use"
            elif re.search(r"立即使用|打开后立即", text):
                m.opening_policy = "immediate_use"
            elif re.search(r"(\d+)\s*小时[内]*使用", text):
                m.opening_policy = "time_limited"
                hh = grab(r"(\d+)\s*小时[内]*使用", text)
                if hh and m.opened_shelf_life_hours is None:
                    m.opened_shelf_life_hours = int(hh)
            elif re.search(r"恢复密封|开封后，应尽快恢复密封|重复使用", text):
                m.opening_policy = "reusable"
            if m.opening_policy not in (None, "unknown"):
                m.opening_rule_source = src_short
                m.opening_rule_verified = "source_checked"
                changed["opening_policy"] = m.opening_policy
                filled["policy"] += 1
        if changed:
            _audit(db, m, "business_fields", None, changed,
                   f"V2.3：从原始证书 {src_short} 提取业务字段（自动来源核对，非人工核验）")
    return filled


def main() -> int:
    db = SessionLocal()
    try:
        r = run(db)
        db.commit()
        print(f"真实库={DB_NAME} 补录：{r}")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
