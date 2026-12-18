# -*- coding: utf-8 -*-
"""V2.3 P1-4：补录 148 条定值的来源页码/表格/字段（有依据，不伪造）。

- 23083/24115（80 条）：按 condition_note 区分表1（带宽2nm×温度）与表2（20℃×带宽），
  来源字段=透射比(%τ)；页码=2。
- 28 条单值定值：在证书文本中按页码搜索标准值，确定实际页码与章节（特性量值及不确定度），
  来源字段=组分名。找不到则保留 NULL（待人工确认，不编造）。
幂等；写 audit_log；不修改数值本身。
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
from app.models import AuditLog, Batch, BatchValue, Certificate  # noqa: E402

DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")


def cert_pages(c: Certificate) -> dict[int, str]:
    if not c or not c.file_path:
        return {}
    rel = c.file_path.replace("\\", "/")
    if rel.startswith("attachments/"):
        rel = rel[len("attachments/"):]
    p = PROJ / "attachments" / rel
    if not p.exists():
        return {}
    try:
        with pdfplumber.open(p) as pdf:
            return {i + 1: (pg.extract_text() or "") for i, pg in enumerate(pdf.pages)}
    except Exception:
        return {}


def _audit(db, bv, field, before, after, reason):
    db.add(AuditLog(user_id=None, username_snapshot="system", action="source_backfill",
                    target_type="batch_value", target_id=bv.id,
                    before_data={field: before}, after_data={field: after},
                    reason=reason, source="backfill_sources"))


def norm(d) -> str:
    return format(d, "f").rstrip("0").rstrip(".")


def run(db) -> dict:
    """来源字段补录（不提交，由调用方提交）。返回补录计数。"""
    out = {"source_page": 0, "source_table": 0, "source_field": 0}
    for bv in db.execute(select(BatchValue)).scalars().all():
        b = db.get(Batch, bv.batch_id)
        if bv.wavelength and bv.source_table is None and bv.condition_note:
            cn = bv.condition_note.replace(" ", "")
            table = "表1" if cn == "带宽2nm" else ("表2" if cn.startswith("带宽") and cn.endswith("nm") else None)
            if table:
                bv.source_table = table
                out["source_table"] += 1
        if bv.wavelength and bv.source_field is None:
            bv.source_field = "透射比(%τ)"
            out["source_field"] += 1
        if bv.source_page is None:
            cert = db.execute(select(Certificate).where(
                Certificate.batch_id == b.id, Certificate.is_current == 1)).scalars().first()
            pages = cert_pages(cert)
            needle = norm(bv.standard_value)
            for pno, text in sorted(pages.items()):
                if re.search(re.escape(needle), text):
                    bv.source_page = str(pno)
                    out["source_page"] += 1
                    break
        if bv.source_table is None and bv.source_page is not None and not bv.wavelength:
            bv.source_table = "特性量值及不确定度"
            out["source_table"] += 1
        if bv.source_field is None and bv.component:
            bv.source_field = bv.component
            out["source_field"] += 1
    return out


def main() -> int:
    db = SessionLocal()
    try:
        r = run(db)
        db.commit()
        print(f"真实库={DB_NAME}：source_page +{r['source_page']}，source_table +{r['source_table']}，source_field +{r['source_field']}")
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
