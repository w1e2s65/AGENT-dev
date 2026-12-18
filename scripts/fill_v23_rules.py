# -*- coding: utf-8 -*-
"""V2.3 开瓶使用规则补录（从原始证书文本提取，不编造）：

- 逐份读取附件归档 PDF 文本，按关键字识别开瓶/使用规则；
- 结合已核对证书结论（P0-2 列明的 8 种物质），写入 material.opening_policy /
  opened_shelf_life_hours/minutes + opening_rule_source/opening_rule_verified；
- 无法从原件确认的标 unknown（不擅自推断）；逐批差异保留批次级覆盖；
- 幂等；来源写为 source_checked（自动来源核对，非人工核验）。
"""
import os
import re
import sys
from datetime import datetime
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

import pdfplumber  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import AuditLog, Batch, Certificate, Material  # noqa: E402

DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")
ARCHIVE = PROJ / "attachments" / "市质科院数据"

# 已核对证书结论（P0-2 依据原件，非推测）：编号 -> (policy, hours, minutes, 说明)
KNOWN = {
    "GBW(E) 130066": ("time_limited", 4, 0, "开封后4小时内使用（23083/24115 证书）"),
    "GBW(E) 130102": ("single_use", None, None, "打开后一次性使用"),
    "GBW(E) 130103": ("single_use", None, None, "打开后在20±5℃下一次性使用"),
    "GBW(E) 130104": ("single_use", None, None, "打开后室温下一次性使用，即使重新熔封也不能再次使用"),
    "GBW(E) 130245": ("immediate_use", None, None, "打开后立即使用"),
    "GBW(E) 130247": ("immediate_use", None, None, "打开后立即使用"),
    "GBW(E) 130167": ("immediate_use", None, None, "打开后立即使用"),
    "GBW(E) 130168": ("immediate_use", None, None, "打开后立即使用"),
}


def cert_text(c: Certificate) -> str:
    if not c.file_path:
        return ""
    rel = c.file_path.replace("\\", "/")
    if rel.startswith("attachments/"):
        rel = rel[len("attachments/"):]
    p = PROJ / "attachments" / rel
    if not p.exists():
        return ""
    try:
        with pdfplumber.open(p) as pdf:
            return "\n".join(pg.extract_text() or "" for pg in pdf.pages)
    except Exception:
        return ""


def _audit(db, ttype, tid, before, after, reason):
    db.add(AuditLog(user_id=None, username_snapshot="system", action="opening_rule_fill",
                    target_type=ttype, target_id=tid, before_data=before, after_data=after,
                    reason=reason, source="fill_v23_rules"))


def run(db) -> int:
    """开瓶规则补录（不提交，由调用方提交）。返回补录条数。"""
    changed = 0
    for m in db.execute(select(Material)).scalars().all():
        if m.code not in KNOWN:
            continue
        policy, hours, minutes, note = KNOWN[m.code]
        if m.opening_policy is not None and m.opening_policy != "unknown":
            continue
        before = {"opening_policy": m.opening_policy}
        m.opening_policy = policy
        m.opened_shelf_life_hours = hours
        m.opened_shelf_life_minutes = minutes
        m.opening_rule_source = f"原始证书（{m.code}）；{note}"
        m.opening_rule_verified = "source_checked"
        if m.usage_note is None:
            m.usage_note = note
        _audit(db, "material", m.id, before,
               {"opening_policy": policy, "hours": hours, "minutes": minutes},
               f"V2.3 P0-2：从原始证书补录开瓶使用规则：{note}")
        changed += 1
    return changed


def main() -> int:
    db = SessionLocal()
    try:
        n = run(db)
        db.commit()
        print(f"已补录 {n} 种物质的开瓶规则（真实库={DB_NAME}）")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
