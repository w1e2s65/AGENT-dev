# -*- coding: utf-8 -*-
"""数据质量检查核心（V2.2）：只读检查，绝不修改业务数据库。

返回 [{check, level, target_type, target_id, message, detail}]，
level ∈ P0(严重)/P1(数据缺失或业务风险)/P2(需完善)/INFO(提示)。
被 scripts/check_data_quality.py（CLI）与 /api/data-quality/*（接口）共用。
"""
import hashlib
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import (Batch, BatchValue, Certificate, Container, Device,
                      DeviceCertificate, DeviceCertificateValue,
                      DeviceMaterial, Material, Project, ProjectDevice,
                      ProjectMaterial, PurchaseInTransit, Stock, StockLog, User)
from .certificates import resolve_certificate_file


def sha256_of(path) -> str | None:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def run_checks(db: Session) -> list[dict]:
    issues: list[dict] = []

    def add(check, level, ttype, tid, message, detail=None):
        issues.append({"check": check, "level": level, "target_type": ttype,
                       "target_id": tid, "message": message, "detail": detail})

    on = date.today()

    # 1. 证书附件不存在 / 2. 哈希不一致 / 3. PDF 格式异常
    for c in db.execute(select(Certificate)).scalars().all():
        if not c.file_path:
            add("cert_attachment_missing", "P1", "certificate", c.id,
                "证书未登记文件路径", c.file_path)
            continue
        p = resolve_certificate_file(c)
        if p is None:
            add("cert_attachment_missing", "P0", "certificate", c.id,
                f"证书附件不存在：{c.file_path}")
            continue
        calc = sha256_of(p)
        if c.file_sha256 and calc and calc != c.file_sha256:
            add("cert_hash_mismatch", "P0", "certificate", c.id,
                f"证书文件 SHA256 与登记不一致：{c.file_path}")
        if p.suffix.lower() == ".pdf" or c.mime_type == "application/pdf":
            head = None
            try:
                with open(p, "rb") as f:
                    head = f.read(5)
            except OSError:
                pass
            if head is not None and head != b"%PDF-":
                add("pdf_format_abnormal", "P1", "certificate", c.id,
                    f"PDF 文件头异常：{c.file_path}")

    # 4. 重复证书（同批次同文件多行均视为当前版本）
    rows = db.execute(
        select(Certificate.batch_id, Certificate.file_path, func.count(Certificate.id))
        .where(Certificate.batch_id.is_not(None), Certificate.is_current == 1)
        .group_by(Certificate.batch_id, Certificate.file_path)
        .having(func.count(Certificate.id) > 1)
    ).all()
    for bid, fp, n in rows:
        add("duplicate_certificates", "P1", "batch", bid,
            f"批次存在 {n} 条同文件当前证书：{fp}")

    # 6. 同批次同条件重复定值
    rows = db.execute(
        select(BatchValue.batch_id, BatchValue.temperature, BatchValue.wavelength,
               BatchValue.condition_note, func.count(BatchValue.id))
        .group_by(BatchValue.batch_id, BatchValue.temperature, BatchValue.wavelength,
                  BatchValue.condition_note)
        .having(func.count(BatchValue.id) > 1)
    ).all()
    for bid, t, w, cond, n in rows:
        add("duplicate_values", "P1", "batch", bid,
            f"同批次同测量条件({t}/{w}/{cond})存在 {n} 条定值")

    # 7. 批次缺少定值 / 8. 定值缺少单位 / 9. 定值缺少来源
    for b, m in db.execute(select(Batch, Material).join(Material, Batch.material_id == Material.id)).all():
        nvals = db.execute(select(func.count(BatchValue.id)).where(
            BatchValue.batch_id == b.id)).scalar() or 0
        has_cert = db.execute(select(func.count(Certificate.id)).where(
            Certificate.batch_id == b.id)).scalar() or 0
        if has_cert and nvals == 0 and m.standard_value is None:
            add("batch_missing_values", "P1", "batch", b.id,
                f"批次 {b.batch_no}（{m.code or m.name}）有证书但无定值且物质默认定值为空")
        for bv in db.execute(select(BatchValue).where(BatchValue.batch_id == b.id)).scalars():
            if not bv.value_unit:
                add("value_missing_unit", "P0", "batch_value", bv.id,
                    f"定值缺单位：批次 {b.batch_no} 组分 {bv.component or '—'}")
            if bv.source_certificate_id is None and (bv.source_type or "certificate") != "manual":
                add("value_missing_source", "P1", "batch_value", bv.id,
                    f"定值缺证书来源：批次 {b.batch_no} 组分 {bv.component or '—'}")
            if bv.verification_status in ("verified", "human_verified") and bv.source_hash is None:
                add("value_missing_source", "P2", "batch_value", bv.id,
                    f"已确认定值缺来源证书哈希：批次 {b.batch_no}")

    # 10. 有效期早于定值日期
    for b in db.execute(select(Batch).where(Batch.expiry_date.is_not(None),
                                            Batch.certification_date.is_not(None))).scalars():
        if b.expiry_date < b.certification_date:
            add("expiry_before_certification", "P0", "batch", b.id,
                f"批次 {b.batch_no} 有效期({b.expiry_date})早于定值日期({b.certification_date})")

    # 11. 已过期批次仍具备“可领用资格”配置（状态在用+已确认库存>0；演示数据除外）
    for s, b, m in db.execute(select(Stock, Batch, Material)
                              .join(Batch, Stock.batch_id == Batch.id)
                              .join(Material, Batch.material_id == Material.id)
                              .where(Stock.data_source != "demo")).all():
        expired = b.expiry_date is not None and b.expiry_date < on
        if expired and b.status == 1 and s.quantity_status == "confirmed" and s.quantity > 0:
            add("expired_batch_claimable", "P1", "batch", b.id,
                f"已过期批次 {b.batch_no}（{m.code or m.name}）库存 {s.quantity} 已确认且批次在用（领用接口会拦截，建议停用或报废）")

    # 12. 待盘点但存在历史数量（信息提示；演示数据除外）
    for s, b in db.execute(select(Stock, Batch).join(Batch, Stock.batch_id == Batch.id)
                           .where(Stock.quantity_status == "pending_count",
                                  Stock.quantity > 0, Stock.data_source != "demo")).all():
        add("pending_stock_with_qty", "P2", "batch", b.id,
            f"批次 {b.batch_no} 待盘点但历史数量为 {s.quantity}，需实际盘点确认")

    # 13. 演示数据隔离（真实库）
    if "demo" not in settings.db_name.lower():
        n_demo = db.execute(select(func.count(StockLog.id)).where(
            StockLog.data_source == "demo")).scalar() or 0
        if n_demo:
            add("demo_data_in_real_db", "INFO", None, None,
                f"真实库存在 {n_demo} 条演示流水（已按 data_source=demo 隔离，统计/采购默认排除）")

    # 14. 设备考核证书有效期与校准有效期混用（两者完全相同视为可疑）
    for d in db.execute(select(Device).where(Device.cert_valid_to.is_not(None),
                                             Device.next_verification_date.is_not(None))).scalars():
        if d.cert_valid_to == d.next_verification_date and d.last_verification_date is None:
            add("device_cert_validity_mix", "P1", "device", d.id,
                f"设备「{d.name}」校准有效期与考核证书有效期相同且无上次校准日期，疑似混用")

    # 15. 项目关联失效
    for pm in db.execute(select(ProjectMaterial)).scalars().all():
        p = db.get(Project, pm.project_id)
        m = db.get(Material, pm.material_id)
        if p is None or m is None or p.status != 1 or m.status != 1:
            add("project_link_invalid", "P1", "project_material", pm.id,
                f"项目-物质关联失效（project={pm.project_id}, material={pm.material_id}）")

    # 16. 新旧证书数据冲突（提示：历史值与现行值不同属正常版本差异，列为 INFO 供人工确认）
    cur = db.execute(select(DeviceCertificateValue).join(DeviceCertificate)
                     .where(DeviceCertificate.is_current == 1)).scalars().all()
    hist = db.execute(select(DeviceCertificateValue).join(DeviceCertificate)
                      .where(DeviceCertificate.is_current == 0)).scalars().all()
    cur_map = {(v.component, v.value_unit): v for v in cur}
    for v in hist:
        c = cur_map.get((v.component, v.value_unit))
        if c is not None and c.standard_value != v.standard_value:
            add("cert_version_value_diff", "INFO", "device_certificate_value", v.id,
                f"组分 {v.component} 现行值 {c.standard_value}{c.value_unit} 与历史值 "
                f"{v.standard_value}{v.value_unit} 不同（历史值不参与默认查询与任务判断）")

    # 17. 多组分不完整
    for m in db.execute(select(Material).where(Material.name.like("%偶氮苯%"))).scalars():
        n = db.execute(select(func.count(DeviceCertificateValue.id)).where(
            DeviceCertificateValue.component.in_(("偶氮苯", "马拉硫磷")))).scalar() or 0
        if n < 2:
            add("multi_component_incomplete", "P1", "material", m.id,
                f"多组分物质「{m.name}」组分定值不完整（当前 {n} 条）")

    # 18. 外键孤儿
    orphan_checks = [
        ("batch_orphan_material", Batch, "material_id", Material),
        ("batch_value_orphan_batch", BatchValue, "batch_id", Batch),
        ("stock_orphan_batch", Stock, "batch_id", Batch),
        ("container_orphan_batch", Container, "batch_id", Batch),
        ("stock_log_orphan_batch", StockLog, "batch_id", Batch),
        ("device_certificate_orphan_device", DeviceCertificate, "device_id", Device),
        ("project_material_orphan_project", ProjectMaterial, "project_id", Project),
        ("project_material_orphan_material", ProjectMaterial, "material_id", Material),
        ("project_device_orphan_project", ProjectDevice, "project_id", Project),
        ("project_device_orphan_device", ProjectDevice, "device_id", Device),
        ("purchase_orphan_material", PurchaseInTransit, "material_id", Material),
    ]
    for check, model, fk, ref in orphan_checks:
        parent_ids = set(db.execute(select(ref.id)).scalars().all())
        for row in db.execute(select(model)).scalars().all():
            val = getattr(row, fk)
            if val not in parent_ids:
                add("orphan_fk", "P0", model.__tablename__, row.id,
                    f"{model.__tablename__} id={row.id} 外键 {fk}={val} 无对应记录")
    # device_material 双向外键检查
    dev_ids = set(db.execute(select(Device.id)).scalars().all())
    mat_ids = set(db.execute(select(Material.id)).scalars().all())
    for dm in db.execute(select(DeviceMaterial)).scalars().all():
        if dm.device_id not in dev_ids or dm.material_id not in mat_ids:
            add("orphan_fk", "P0", "device_material", dm.id,
                f"device_material id={dm.id} 外键失效（device={dm.device_id}, material={dm.material_id}）")

    # 19. 库存缓存与容器余量不一致（container 模式缓存数）
    for s, b in db.execute(select(Stock, Batch).join(Batch, Stock.batch_id == Batch.id)
                           .where(Stock.tracking_mode == "container")).all():
        cnt = db.execute(select(func.count(Container.id)).where(
            Container.batch_id == b.id, Container.status.in_([1, 2]))).scalar() or 0
        if s.quantity != cnt:
            add("stock_cache_mismatch", "P0", "batch", b.id,
                f"批次 {b.batch_no} 库存缓存 {s.quantity} ≠ 在册容器数 {cnt}")

    # 20. 核验状态与数据完整性不一致（演示数据除外）
    demo_batches = set(db.execute(select(Stock.batch_id).where(
        Stock.data_source == "demo")).scalars().all())
    for b, m in db.execute(select(Batch, Material).join(Material, Batch.material_id == Material.id)).all():
        if b.id in demo_batches:
            continue
        nvals = db.execute(select(func.count(BatchValue.id)).where(
            BatchValue.batch_id == b.id)).scalar() or 0
        if (b.verification_status in ("verified", "human_verified")) and nvals == 0 \
                and m.standard_value is None:
            add("verification_inconsistent", "P1", "batch", b.id,
                f"批次 {b.batch_no} 标记已确认但无任何定值且物质默认定值为空")
        if (b.verification_status or "").startswith("machine_") and nvals > 0:
            for bv in db.execute(select(BatchValue).where(BatchValue.batch_id == b.id)).scalars():
                if (bv.verification_status or "") not in ("machine_extracted", "conflict"):
                    add("verification_inconsistent", "P2", "batch_value", bv.id,
                        f"批次 {b.batch_no} 为机器提取状态，但定值 id={bv.id} 状态为 {bv.verification_status}")

    # ---- V2.3 新增检查 ----
    # 21. 脚本自动冒充人工核验（verified_by 非空但 sys_user 无此账号）
    usernames = set(db.execute(select(User.username)).scalars().all())
    for model, label in ((Material, "material"), (Batch, "batch"),
                         (BatchValue, "batch_value"), (Project, "project")):
        for row in db.execute(select(model).where(model.verified_by.is_not(None))).scalars().all():
            if row.verified_by not in usernames:
                add("fake_verifier", "P0", label, row.id,
                    f"{label} id={row.id} 核验人「{row.verified_by}」非系统账号，疑似脚本自动填写")
    # 22. 定值缺来源页码/表格（有证书但来源不全）
    for bv in db.execute(select(BatchValue)).scalars().all():
        if bv.source_certificate_id is not None and bv.source_page is None:
            add("value_source_page_missing", "P2", "batch_value", bv.id,
                f"定值 id={bv.id} 有来源证书但缺来源页码")
    # 23. 开瓶规则未配置（物质在用且物质级与全部批次级均无规则才提示）
    for m in db.execute(select(Material).where(Material.status == 1)).scalars().all():
        if m.opening_policy not in (None, "unknown", ""):
            continue
        batch_rules = db.execute(select(func.count(Batch.id)).where(
            Batch.material_id == m.id, Batch.opening_policy.is_not(None))).scalar() or 0
        nbatches = db.execute(select(func.count(Batch.id)).where(
            Batch.material_id == m.id)).scalar() or 0
        if nbatches > 0 and batch_rules >= nbatches:
            continue  # 批次级规则已覆盖
        add("opening_rule_missing", "P1", "material", m.id,
            f"标准物质「{m.code or m.name}」开瓶使用规则未配置（原件不明确则标 unknown 并待确认）")
    # 24. 最低库存阈值来源不明确（阈值已配置但无业务确认依据）
    for s in db.execute(select(Stock).where(Stock.min_quantity.is_not(None))).scalars().all():
        add("min_quantity_unverified", "P2", "stock", s.id,
            f"库存卡 id={s.id} 设定了下限 {s.min_quantity}，但来源未标注（仅系统默认/导入默认会被清理为 NULL）")
    # 25. 物质主表默认定值 vs 批次定值差异（正常：批次级覆盖物质默认；提示业务以批次定值为准）
    for m in db.execute(select(Material).where(Material.standard_value.is_not(None))).scalars().all():
        bvs = db.execute(select(BatchValue).join(Batch, BatchValue.batch_id == Batch.id)
                         .where(Batch.material_id == m.id)).scalars().all()
        for bv in bvs:
            if bv.standard_value != m.standard_value:
                add("material_batch_value_diff", "INFO", "material", m.id,
                    f"物质「{m.code or m.name}」默认定值 {m.standard_value}{m.value_unit or ''} 与批次"
                    f" {bv.batch.batch_no if bv.batch else ''} 定值 {bv.standard_value}{bv.value_unit or ''} 不同"
                    "（正常：批次定值优先于物质默认定值，任务以批次定值为准）")
                break
    return issues


def summarize(issues: list[dict]) -> dict:
    by_level = {"P0": 0, "P1": 0, "P2": 0, "INFO": 0}
    by_check: dict[str, int] = {}
    for it in issues:
        by_level[it["level"]] = by_level.get(it["level"], 0) + 1
        by_check[it["check"]] = by_check.get(it["check"], 0) + 1
    return {"total": len(issues), "by_level": by_level, "by_check": by_check}
