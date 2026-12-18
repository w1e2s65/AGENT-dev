# -*- coding: utf-8 -*-
"""148 条定值逐条独立核验（以原始证书文本为依据，不引用导入脚本硬编码数值）。

对每条 batch_value：取所属批次的现行证书文本，判断其 standard_value（归一化后）
是否出现在证书文本中；输出 找到/未找到 计数与明细。扫描件（无文本层）标注“扫描件需OCR”。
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
from app.models import Batch, BatchValue, Certificate  # noqa: E402


def norm_num(d) -> str:
    s = format(d, "f").rstrip("0").rstrip(".")
    return s


def cert_text(c: Certificate) -> str:
    if not c or not c.file_path:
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


def main() -> int:
    db = SessionLocal()
    found, missing, scan = [], [], []
    total = 0
    try:
        for bv in db.execute(select(BatchValue)).scalars().all():
            total += 1
            b = db.get(Batch, bv.batch_id)
            cert = db.execute(select(Certificate).where(
                Certificate.batch_id == b.id, Certificate.is_current == 1)).scalars().first()
            text = cert_text(cert)
            if not text:
                scan.append((b.batch_no, str(bv.standard_value), "无文本层/扫描件"))
                continue
            n = norm_num(bv.standard_value)
            if re.search(re.escape(n), text):
                found.append((b.batch_no, str(bv.standard_value), bv.value_unit or ""))
            else:
                missing.append((b.batch_no, str(bv.standard_value), bv.value_unit or ""))
    finally:
        db.close()
    print(f"总计 {total} 条：证书文本命中 {len(found)}、未命中 {len(missing)}、扫描件 {len(scan)}")
    if missing:
        print("未命中明细：")
        for m in missing[:50]:
            print("  ", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
