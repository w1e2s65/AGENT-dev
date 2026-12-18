# -*- coding: utf-8 -*-
"""V2.2 专项数据修复（幂等，可重复执行）：

P0-2  130066 批次22052 扫描件定值补录（44格OCR → 20℃/2nm 重复条件一致 → 合并为40条独立定值），
      核验23083/24115共80条定值与原件一致、同条件无重复；
P0-3  GBW(E)082064 新旧074号考核证书双组分（偶氮苯/马拉硫磷）结构化保存，
      历史值不参与默认查询；清理旧备注；130101 单组分检查；
P1-1  证书数据来源追溯回填（material/batch/batch_value/project/project_material/
      project_device/device 的 source_* 字段）；
P1-2  核验状态细化（新增 machine_extracted/source_checked/conflict/incomplete 使用）。

用法（默认真实库；演示库先设置 STD_DB_NAME=stdmaterial_demo）：
    python scripts/fix_v22_data.py
所有修复写入 audit_log 并输出差异 JSON 到 backups/fix_v22_diff.json。
"""
import hashlib
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import (AuditLog, Batch, BatchValue, Certificate, Device,  # noqa: E402
                        DeviceCertificate, DeviceCertificateValue, Material,
                        Project, ProjectDevice, ProjectMaterial)  # noqa: E402

DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")

# 130066 三批次独立定值（原件核对结果：22-23.pdf OCR 与 23083/24115 文本层完全一致）
UV_TEMP = {
    "10": {"235.0": "18.0", "257.0": "13.5", "313.0": "51.2", "350.0": "22.6"},
    "15": {"235.0": "18.0", "257.0": "13.6", "313.0": "51.3", "350.0": "22.7"},
    "20": {"235.0": "18.1", "257.0": "13.7", "313.0": "51.3", "350.0": "22.8"},
    "25": {"235.0": "18.1", "257.0": "13.7", "313.0": "51.3", "350.0": "22.9"},
    "30": {"235.0": "18.2", "257.0": "13.8", "313.0": "51.3", "350.0": "22.9"},
}
UV_BW = {
    "1": {"235.0": "18.1", "257.0": "13.6", "313.0": "51.3", "350.0": "22.8"},
    "2": {"235.0": "18.1", "257.0": "13.7", "313.0": "51.3", "350.0": "22.8"},
    "3": {"235.0": "18.1", "257.0": "13.7", "313.0": "51.2", "350.0": "22.8"},
    "4": {"235.0": "18.2", "257.0": "13.7", "313.0": "51.1", "350.0": "22.9"},
    "5": {"235.0": "18.2", "257.0": "13.8", "313.0": "51.0", "350.0": "22.9"},
    "6": {"235.0": "18.2", "257.0": "13.8", "313.0": "50.9", "350.0": "22.9"},
}


def uv_canonical_rows():
    rows = []
    for t, cols in UV_TEMP.items():
        for w, val in cols.items():
            rows.append(dict(component="透射比", standard_value=Decimal(val), value_unit="%τ",
                             uncertainty=Decimal("0.2"), uncertainty_type="expanded",
                             uncertainty_unit="%", coverage_factor="k=2",
                             wavelength=f"{w} nm", temperature=f"{t}℃",
                             condition_note="带宽 2nm", source_table="表1"))
    for bw, cols in UV_BW.items():
        for w, val in cols.items():
            rows.append(dict(component="透射比", standard_value=Decimal(val), value_unit="%τ",
                             uncertainty=Decimal("0.2"), uncertainty_type="expanded",
                             uncertainty_unit="%", coverage_factor="k=2",
                             wavelength=f"{w} nm", temperature="20℃",
                             condition_note=f"带宽 {bw}nm", source_table="表2"))
    return rows


def value_key(batch_id: int, d: dict) -> str:
    raw = "|".join(str(d.get(k) or "") for k in
                   ("component", "standard_value", "value_unit", "wavelength",
                    "temperature", "condition_note", "uncertainty", "uncertainty_type"))
    return hashlib.sha1(f"{batch_id}|{raw}".encode()).hexdigest()


def audit(db, action, target_type, target_id, before, after, reason):
    db.add(AuditLog(user_id=None, username_snapshot="fix_v22_data", action=action,
                    target_type=target_type, target_id=target_id,
                    before_data=before, after_data=after, reason=reason,
                    source="fix_v22_data"))


def cert_of_batch(db, batch_id: int) -> Certificate | None:
    return db.execute(select(Certificate).where(Certificate.batch_id == batch_id,
                                                Certificate.is_current == 1)
                      .order_by(Certificate.id)).scalars().first()


def scan_shas(db) -> set[str]:
    out = set()
    for c in db.execute(select(Certificate).where(Certificate.file_sha256.is_not(None))).scalars():
        out.add(c.file_sha256)
    return out


def fix_uv(db, diff) -> None:
    m = db.execute(select(Material).where(Material.code == "GBW(E) 130066")).scalar_one_or_none()
    if m is None:
        diff["errors"].append("130066 物质不存在")
        return
    canonical = uv_canonical_rows()
    for batch_no in ("23083", "24115", "22052"):
        b = db.execute(select(Batch).where(Batch.material_id == m.id,
                                           Batch.batch_no == batch_no)).scalar_one_or_none()
        if b is None:
            diff["errors"].append(f"130066/{batch_no} 批次不存在")
            continue
        rows = db.execute(select(BatchValue).where(BatchValue.batch_id == b.id)).scalars().all()
        cert = cert_of_batch(db, b.id)
        if batch_no in ("23083", "24115"):
            # 核验原有80条与原件一致、同条件无重复
            keys = [r.value_key for r in rows]
            if len(keys) != len(set(keys)):
                diff["errors"].append(f"130066/{batch_no} 存在重复条件定值")
            by_cond = {}
            for r in rows:
                cond = (r.temperature, r.wavelength, r.condition_note)
                by_cond[cond] = (str(r.standard_value), r.value_unit)
            mismatch = []
            for c in canonical:
                cond = (c["temperature"], c["wavelength"], c["condition_note"])
                if cond not in by_cond:
                    mismatch.append(f"{cond} 缺失")
                else:
                    try:
                        if Decimal(by_cond[cond][0]) != c["standard_value"] or \
                                (by_cond[cond][1] or "").strip() != c["value_unit"]:
                            mismatch.append(f"{cond} 值不一致：库{by_cond[cond][0]} vs 原件{c['standard_value']}")
                    except Exception:
                        mismatch.append(f"{cond} 无法解析：{by_cond[cond][0]}")
            # 数量核验：应为 40 条独立定值（44 格中 20℃/2nm 重复条件合并）
            if len(rows) != 40:
                mismatch.append(f"定值条数 {len(rows)} ≠ 40")
            if mismatch:
                diff["errors"].append(f"130066/{batch_no} 与原件不一致：{mismatch}")
            # 回填来源追溯（仅来源字段；不写核验人——核验人只能来自真实登录操作）
            for r in rows:
                if r.source_certificate_id is None and cert is not None:
                    r.source_certificate_id = cert.id
                    r.source_type = "certificate"
                    r.source_hash = cert.file_sha256
                    r.extraction_method = "pdftotext"
                    r.source_page = "2"
                    r.verification_status = "source_checked"
        else:  # 22052 扫描件：OCR 补录
            added = 0
            merged_dup = 0
            added_keys = set()
            for c in canonical:
                key = value_key(b.id, c)
                if key in added_keys:
                    # 20℃/2nm 在表1与表2中重复出现且数值一致 → 合并为一条
                    merged_dup += 1
                    continue
                if key in {r.value_key for r in rows} or db.execute(
                        select(BatchValue.id).where(BatchValue.batch_id == b.id,
                                                    BatchValue.value_key == key)).scalar_one_or_none():
                    continue
                db.add(BatchValue(
                    batch_id=b.id, component=c["component"],
                    standard_value=c["standard_value"], value_unit=c["value_unit"],
                    uncertainty=c["uncertainty"], uncertainty_type=c["uncertainty_type"],
                    uncertainty_unit=c["uncertainty_unit"], coverage_factor=c["coverage_factor"],
                    wavelength=c["wavelength"], temperature=c["temperature"],
                    condition_note=c["condition_note"], source="certificate",
                    verification_status="machine_extracted",
                    source_certificate_id=cert.id if cert else None,
                    source_type="certificate", source_page="2",
                    source_table=c["source_table"], source_field="透射比",
                    source_hash=cert.file_sha256 if cert else None,
                    extraction_method="ocr(rapidocr)",
                    verified_by=None, verified_at=None, value_key=key))
                added_keys.add(key)
                added += 1
            if added:
                diff["uv22052_added"] = added
                diff["uv22052_merged_dup"] = merged_dup
                audit(db, "batch_value_fill", "batch", b.id,
                      {"values_before": len(rows)}, {"values_after": len(rows) + added,
                                                     "merged_duplicate_conditions": merged_dup},
                      "P0-2 22052扫描件透射比定值OCR补录（44格，20℃/2nm重复一致→合并40条独立定值；待人工复核）")
            # 批次核验状态：机器提取，待人工复核（该批次已过期，不影响领用判断）
            # 但若已人工确认（human_verified/verified）或其定值已人工确认，不再降级覆盖
            has_human = any((r.verification_status or "") in ("human_verified", "verified") for r in rows)
            if not has_human and b.verification_status != "machine_extracted":
                audit(db, "batch_verification_change", "batch", b.id,
                      {"verification_status": b.verification_status},
                      {"verification_status": "machine_extracted"},
                      "P0-2 定值为扫描件机器提取，待人工复核")
                b.verification_status = "machine_extracted"
            if not has_human and (not b.remark or "待人工复核" not in (b.remark or "")):
                b.remark = (b.remark or "") + "；透射比定值为扫描件OCR机器提取（2026-12-17），待人工复核"


def fix_082064(db, diff) -> None:
    m = db.execute(select(Material).where(Material.code == "GBW(E) 082064")).scalar_one_or_none()
    if m is None:
        diff["errors"].append("082064 物质不存在")
        return
    d = db.execute(select(Device).where(Device.metrology_code == "46116907")).scalar_one_or_none()
    if d is None:
        diff["errors"].append("气相色谱仪检定装置(46116907) 不存在")
        return
    certs = db.execute(select(DeviceCertificate).where(
        DeviceCertificate.device_id == d.id, DeviceCertificate.cert_type == "assessment")
        .order_by(DeviceCertificate.id)).scalars().all()
    # 组件参考值（原件OCR核对，ng/μL 与 ng/mL 区分）
    values = {
        "current": [("偶氮苯", Decimal("10.0"), "ng/µL"),
                    ("马拉硫磷", Decimal("10.1"), "ng/µL")],
        "history": [("偶氮苯", Decimal("10.1"), "ng/µL"),
                    ("马拉硫磷", Decimal("8.68"), "ng/µL")],
    }
    for c in certs:
        comps = values["current"] if c.is_current else values["history"]
        for comp, val, unit in comps:
            key = hashlib.sha1(
                f"{c.id}|{comp}|{val}|{unit}|relative|%".encode()).hexdigest()
            if not db.execute(select(DeviceCertificateValue.id).where(
                    DeviceCertificateValue.device_certificate_id == c.id,
                    DeviceCertificateValue.value_key == key)).scalar_one_or_none():
                db.add(DeviceCertificateValue(
                    device_certificate_id=c.id, component=comp,
                    standard_value=val, value_unit=unit,
                    uncertainty=Decimal("3.0"), uncertainty_type="relative",
                    uncertainty_unit="%", coverage_factor="k=2",
                    source_page="2", source_table="计量标准器",
                    source_field=f"082064/{comp}",
                    source_type="device_certificate",
                    verification_status="machine_extracted",
                    extraction_method="ocr(rapidocr)", value_key=key))
                diff["devcert_values_added"] = diff.get("devcert_values_added", 0) + 1
    # 物质层：多组分不再用单一 standard_value 误导；清理旧备注
    before = {"standard_value": str(m.standard_value), "remark": m.remark}
    changed = False
    if m.standard_value is not None:
        m.standard_value = None
        changed = True
    new_remark = ("双组分：偶氮苯/马拉硫磷（现行074号考核证书：10.0/10.1 ng/µL，Urel=3% k=2；"
                  "历史证书：10.1/8.68 ng/µL）。编号已补录；组分定值见 /api/materials/{id}/components；"
                  "考核证书参考浓度不冒充具体采购批次的认证值")
    if (m.remark or "") != new_remark:
        m.remark = new_remark
        changed = True
    if m.verification_status != "source_checked":
        m.verification_status = "source_checked"
        changed = True
    if changed:
        audit(db, "material_components_fix", "material", m.id, before,
              {"standard_value": None, "remark": new_remark,
               "verification_status": "source_checked"},
              "P0-3 082064 双组分结构化保存，清除旧备注，历史值不参与默认查询")

    # 130101 单组分检查（无问题，仅记录组分参考值便于追溯）
    m101 = db.execute(select(Material).where(Material.code == "GBW(E) 130101")).scalar_one_or_none()
    if m101 is not None:
        for c in certs:
            if not c.is_current:
                continue
            key = hashlib.sha1(f"{c.id}|甲苯中苯|5.00|mg/mL|relative|%".encode()).hexdigest()
            if not db.execute(select(DeviceCertificateValue.id).where(
                    DeviceCertificateValue.device_certificate_id == c.id,
                    DeviceCertificateValue.value_key == key)).scalar_one_or_none():
                db.add(DeviceCertificateValue(
                    device_certificate_id=c.id, component="甲苯中苯",
                    standard_value=Decimal("5.00"), value_unit="mg/mL",
                    uncertainty=Decimal("3.0"), uncertainty_type="relative",
                    uncertainty_unit="%", coverage_factor="k=2",
                    source_page="2", source_table="计量标准器",
                    source_field="130101", source_type="device_certificate",
                    verification_status="machine_extracted",
                    extraction_method="ocr(rapidocr)", value_key=key))
                diff["devcert_values_added"] = diff.get("devcert_values_added", 0) + 1


def backfill_traceability(db, diff) -> None:
    # 批次定值：来源证书
    for bv in db.execute(select(BatchValue)).scalars().all():
        if bv.source_certificate_id is not None:
            continue
        b = db.get(Batch, bv.batch_id)
        cert = cert_of_batch(db, bv.batch_id) if b else None
        if cert is None:
            continue
        bv.source_certificate_id = cert.id
        bv.source_type = "certificate"
        bv.source_hash = cert.file_sha256
        if not bv.extraction_method:
            bv.extraction_method = "pdftotext"
        if bv.source_page is None and bv.wavelength:
            bv.source_page = "2"
    # 物质/批次：来源证书
    for m in db.execute(select(Material)).scalars().all():
        if m.source_certificate_id is None:
            cert = db.execute(select(Certificate).join(Batch, Certificate.batch_id == Batch.id)
                              .where(Batch.material_id == m.id, Certificate.is_current == 1)
                              .order_by(Certificate.id)).scalars().first()
            if cert is not None:
                m.source_certificate_id = cert.id
                m.source_type = "certificate"
    for b in db.execute(select(Batch)).scalars().all():
        if b.source_certificate_id is None:
            cert = cert_of_batch(db, b.id)
            if cert is not None:
                b.source_certificate_id = cert.id
                b.source_type = "certificate"
    # 设备/项目/关联：来源考核证书
    for d in db.execute(select(Device)).scalars().all():
        if d.source_device_certificate_id is None and d.metrology_code:
            dc = db.execute(select(DeviceCertificate).where(
                DeviceCertificate.is_current == 1)).scalars().all()
            dc = [x for x in dc if db.get(Device, x.device_id).metrology_code == d.metrology_code]
            if dc:
                d.source_device_certificate_id = dc[0].id
                d.source_type = "device_certificate"
    for p in db.execute(select(Project)).scalars().all():
        if p.source_device_certificate_id is None and p.standard_code:
            d = db.execute(select(Device).where(Device.metrology_code == p.standard_code)).scalar_one_or_none()
            dc = None
            if d is not None:
                dc = db.execute(select(DeviceCertificate).where(
                    DeviceCertificate.device_id == d.id, DeviceCertificate.is_current == 1,
                    DeviceCertificate.cert_type == "assessment")).scalars().first()
            if dc is not None:
                p.source_device_certificate_id = dc.id
                p.source_type = "device_certificate"
    for pm in db.execute(select(ProjectMaterial)).scalars().all():
        if pm.source_device_certificate_id is None:
            p = db.get(Project, pm.project_id)
            pm.source_device_certificate_id = p.source_device_certificate_id if p else None
            pm.source_type = "device_certificate"
    for pd in db.execute(select(ProjectDevice)).scalars().all():
        if pd.source_device_certificate_id is None:
            p = db.get(Project, pd.project_id)
            pd.source_device_certificate_id = p.source_device_certificate_id if p else None
            pd.source_type = "device_certificate"
    diff["traceability_backfilled"] = True


def apply_fixes(db) -> dict:
    """V2.2 数据修复核心（幂等），提交事务后返回差异摘要。可被 ensure_v22 复用。"""
    diff = {"db": DB_NAME, "errors": [], "uv22052_added": 0,
            "devcert_values_added": 0, "traceability_backfilled": False}
    fix_uv(db, diff)
    fix_082064(db, diff)
    backfill_traceability(db, diff)
    db.commit()
    return diff


def main() -> int:
    db = SessionLocal()
    try:
        diff = apply_fixes(db)
        out = PROJ / "backups" / f"fix_v22_diff_{DB_NAME}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(diff, ensure_ascii=False, indent=2))
        print("diff 文件：", out)
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
