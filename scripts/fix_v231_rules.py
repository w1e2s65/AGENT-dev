# -*- coding: utf-8 -*-
"""V2.3.1 批次级证书业务规则精细化修复（dry-run + 幂等 + 审计）。

依据：原始证书正文（P0-1~P1-4），批次级储存/使用说明覆盖物质主表；
开瓶规则、前处理条件、装量/容量区分均按原件录入，来源写 source_checked（自动来源核对，非人工核验）。

用法：
    python scripts/fix_v231_rules.py            # 应用（幂等）
    python scripts/fix_v231_rules.py --dry-run  # 只打印将修改，不写库
"""
import argparse
import json
import os
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import AuditLog, Batch, Material  # noqa: E402

DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")

# (物质编号, 批次号) -> 批次级规则（依据原始证书正文）
BATCH_RULES = {
    ("GBW(E) 082626", "08201242009"): dict(
        opening_policy="single_use",
        usage_note="使用前应恒温至（20±3）℃；安瓿瓶打开后一次性使用，不可熔封后再次作为标准物质使用；"
                   "2mL安瓿瓶封装，实际装量1mL/瓶；低温2～8℃、避光保存。",
        storage_condition="低温2～8℃、避光保存",
        opening_rule_source="原始证书「异辛烷中正十六烷溶液标准物质20-2204.pdf」第2页第八节",
    ),
    ("GBW(E) 130066", "22052"): dict(
        opening_rule_source="22-23.pdf 第2页第五节，开封后4小时内使用",
    ),
    ("GBW09203b", "16001"): dict(
        opening_policy="unknown",
        storage_condition="4℃冰箱中储存，避免紫外线和阳光照射；使用时需先在室温下平衡",
        usage_note="最小取样量2mg；包装0.3g/瓶；使用时需先在室温下平衡",
        opening_rule_source="原始证书「胆固醇纯度16-26年5月.pdf」",
    ),
    ("GBW09203b", "25041"): dict(
        storage_condition="0～8℃冷藏、避光、干燥保存",
        usage_note="使用前于室温（25±5）℃平衡30分钟以上再打开包装使用；样品开封后应尽快恢复密封状态；"
                   "最小取样量2mg；包装300mg/瓶（玻璃瓶，瓶内充氮气）",
        opening_policy="reusable",
        opening_rule_source="原始证书「GBW09203b-胆固醇纯度标准物质-25041-3004.pdf」第2页",
    ),
    ("GBW(E) 130102", "2103"): dict(
        storage_condition="低温保存",
        opening_rule_source="原始扫描证书「2103」第2页",
    ),
}


def _norm_cmp(m, b, key, val) -> bool:
    cur = getattr(b, key)
    return cur is not None


# (物质编号) -> 物质级规则补录（依据原始证书正文）
MATERIAL_RULES = {
    "GBW(E) 130167": dict(
        storage_condition="阴凉、干燥、避光的洁净环境",
        usage_note="开封后立即使用，不可再次熔封后作为标准物质使用",
    ),
    "GBW(E) 130168": dict(
        storage_condition="阴凉、干燥、避光的洁净环境",
        usage_note="开封后立即使用，不可再次熔封后作为标准物质使用",
    ),
    "GBW(E) 130245": dict(
        usage_note="使用前于室温（20±3）℃平衡，摇动均匀；安瓿瓶一经打开应立即使用，"
                   "不可再次熔封后作为标准物质使用",
    ),
    "GBW(E) 130247": dict(
        usage_note="使用前于室温（20±3）℃平衡，摇动均匀；安瓿瓶一经打开应立即使用，"
                   "不可再次熔封后作为标准物质使用",
    ),
    # 061662 氮中甲烷：证书第2页「五、包装、存储及使用」原文（2升气瓶，可反复使用，
    # 使用压力下限0.5MPa；非“开封后一次性/限时”规则）
    "GBW(E) 061662": dict(
        opening_policy="reusable",
        opening_rule_source="氮中甲烷证书 第2页「五、包装、存储及使用」",
        opening_rule_verified="source_checked",
        usage_note="2升气瓶，充填压力9.5MPa，使用压力下限0.5MPa；使用压力调节器和过滤器，"
                   "严格防止泄漏和玷污；气瓶远离热源，避免阳光直射，防止撞击。",
    ),
}


def apply(db, dry_run: bool) -> dict:
    changed = []
    # 批次级规则
    for (mcode, bno), rules in BATCH_RULES.items():
        m = db.execute(select(Material).where(Material.code == mcode)).scalar_one_or_none()
        if m is None:
            changed.append(f"[缺失物质] {mcode}")
            continue
        b = db.execute(select(Batch).where(Batch.material_id == m.id,
                                           Batch.batch_no == bno)).scalar_one_or_none()
        if b is None:
            changed.append(f"[缺失批次] {mcode}/{bno}")
            continue
        before, after = {}, {}
        for k, v in rules.items():
            if k == "opening_rule_source":
                cur = (b.opening_rule_source or "")
                if v not in cur:
                    after[k] = (cur + "；" + v).strip("；")
            elif getattr(b, k) is None or getattr(b, k) == "":
                after[k] = v
            elif getattr(b, k) != v:
                changed.append(f"[保留既有] {mcode}/{bno}.{k} 现有={getattr(b,k)[:40]!r} 未覆盖")
        if after:
            before = {k: (getattr(b, k) or "")[:80] for k in after}
            changed.append({"material": mcode, "batch": bno, "before": before,
                            "after": {k: (v or "")[:80] for k, v in after.items()}})
            if not dry_run:
                for k, v in after.items():
                    setattr(b, k, v)
                db.add(AuditLog(user_id=None, username_snapshot="system",
                                action="batch_rule_fix", target_type="batch", target_id=b.id,
                                before_data=before, after_data=after,
                                reason=f"V2.3.1 按原始证书补录批次级业务规则：{mcode}/{bno}",
                                source="fix_v231_rules"))
    # 物质级规则
    for mcode, rules in MATERIAL_RULES.items():
        m = db.execute(select(Material).where(Material.code == mcode)).scalar_one_or_none()
        if m is None:
            changed.append(f"[缺失物质] {mcode}")
            continue
        after = {}
        for k, v in rules.items():
            cur = getattr(m, k) or ""
            if k == "storage_condition" and cur != v:
                after[k] = v  # 补“洁净环境”
            elif k == "usage_note" and (not cur or v not in cur):
                after[k] = (cur + "。" + v).strip("。") if cur else v
            elif k == "opening_policy":
                if not cur:
                    after[k] = v
            elif k == "opening_rule_source":
                if not cur or v not in cur:
                    after[k] = (cur + "；" + v).strip("；") if cur else v
            elif k == "opening_rule_verified":
                if not cur:
                    after[k] = v
        if after:
            before = {k: (getattr(m, k) or "")[:80] for k in after}
            changed.append({"material": mcode, "before": before,
                            "after": {k: (v or "")[:80] for k, v in after.items()}})
            if not dry_run:
                for k, v in after.items():
                    setattr(m, k, v)
                db.add(AuditLog(user_id=None, username_snapshot="system",
                                action="material_rule_fix", target_type="material", target_id=m.id,
                                before_data=before, after_data=after,
                                reason=f"V2.3.1 按原始证书补录物质级业务规则：{mcode}",
                                source="fix_v231_rules"))
    # Only previously reviewed PDF revisions and matching batch links qualify.
    import json
    from app.models import BatchValue, Certificate
    pages = json.loads(Path(__file__).with_name("verified_pages.json").read_text("utf-8"))
    q = (select(BatchValue, Material.code, Batch.batch_no, Certificate)
         .join(Batch, Batch.id == BatchValue.batch_id)
         .join(Material, Material.id == Batch.material_id)
         .join(Certificate, Certificate.id == BatchValue.source_certificate_id)
         .where(BatchValue.source_pdf_page.is_(None)))
    for val, code, number, cert in db.execute(q):
        entry = pages.get(val.source_hash)
        if (not entry or entry[:2] != [code, number] or cert.batch_id != val.batch_id
                or cert.file_sha256 != val.source_hash):
            continue
        page = str(entry[2])
        changed.append(dict(value_id=val.id, after={"source_pdf_page":page}))
        if not dry_run:
            val.source_pdf_page = page
            db.add(AuditLog(user_id=None, username_snapshot="system",
                action="pdf_page_link", target_type="batch_value", target_id=val.id,
                before_data={"source_pdf_page":None}, after_data={"source_pdf_page":page},
                reason="核对原始 PDF 物理页，SHA256 " + val.source_hash, source="fix_v231_rules"))
    if not dry_run:
        db.commit()
    return {"changed": changed}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        r = apply(db, args.dry_run)
        print(f"[{'dry-run' if args.dry_run else '应用'}] 真实库={DB_NAME}")
        for c in r["changed"]:
            print(" ", c if isinstance(c, str) else {**c, "after": c["after"]})
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
