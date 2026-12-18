# -*- coding: utf-8 -*-
"""V2.3 数据真实性修复（幂等，可重复执行）：

P0-1  清理脚本自动写入的人工核验人：凡是 verified_by='孙佳庆'（脚本回填、无真实登录依据）
      的记录，清空核验人/时间，核验状态改为 source_checked（自动来源核对），
      并写入 audit_log + 差异 JSON；未写核验人但状态为 machine_extracted 的保持机器提取。
P0-4  核验状态一致性：批次核验状态按“其定值的最差核验状态”向下对齐（不向上提升），
      修复 22052（batch certificate_verified 但定值 machine_extracted）。

用法（默认真实库；演示库先设 STD_DB_NAME=stdmaterial_demo）：
    python scripts/fix_v23_data.py
"""
import json
import os
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import (AuditLog, Batch, BatchValue, Material, Project,  # noqa: E402
                        Stock)  # noqa: E402

DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")

# 核验状态排序（值越大越“可信/正式”）；批次状态按定值最差值对齐
_STATUS_RANK = {
    "rejected": 0, "conflict": 1, "incomplete": 2, "pending_verification": 2,
    "pending": 2, "machine_extracted": 3, "source_checked": 4,
    "certificate_verified": 4, "verified": 5, "human_verified": 5,
}
# 脚本回填的虚假人工核验人（sys_user 中不存在该账号，属导入脚本历史产物）
FAKE_VERIFIER = "孙佳庆"


def _audit(db, action, ttype, tid, before, after, reason):
    db.add(AuditLog(user_id=None, username_snapshot="system", action=action,
                    target_type=ttype, target_id=tid, before_data=before,
                    after_data=after, reason=reason, source="fix_v23_data"))


def cleanup_auto_verified(db, diff) -> None:
    """P0-1：清理脚本自动填写的核验人（仅精确匹配脚本产物）。"""
    tables = [
        ("batch_value", BatchValue), ("material", Material),
        ("batch", Batch), ("project", Project),
    ]
    for label, model in tables:
        fixed = 0
        for row in db.execute(select(model).where(model.verified_by == FAKE_VERIFIER)).scalars().all():
            before = {"verified_by": row.verified_by, "verified_at": str(row.verified_at),
                      "verification_status": row.verification_status}
            row.verified_by = None
            row.verified_at = None
            # 自动来源核对：明确证据为“脚本对照原件导入”，非人工确认
            if (row.verification_status or "") in ("certificate_verified", "verified"):
                row.verification_status = "source_checked"
            _audit(db, "verification_cleanup", label, row.id, before,
                   {"verified_by": None, "verified_at": None,
                    "verification_status": row.verification_status},
                   "V2.3 P0-1：清除脚本自动写入的核验人（无真实登录核验依据），核验状态转为自动来源核对")
            fixed += 1
        diff[f"cleanup_{label}"] = fixed


def fix_batch_status_consistency(db, diff) -> None:
    """P0-4：批次核验状态按其定值最差状态向下对齐（不提升）。"""
    changed = []
    for b in db.execute(select(Batch)).scalars().all():
        vals = db.execute(select(BatchValue).where(BatchValue.batch_id == b.id)).scalars().all()
        if not vals:
            continue
        worst_rank = min(_STATUS_RANK.get(v.verification_status or "pending", 2) for v in vals)
        worst_status = next((s for s, r in sorted(_STATUS_RANK.items(), key=lambda kv: kv[1])
                             if r == worst_rank), "pending")
        cur_rank = _STATUS_RANK.get(b.verification_status or "pending", 2)
        if worst_rank < cur_rank:
            before = {"batch_no": b.batch_no, "verification_status": b.verification_status}
            b.verification_status = worst_status
            _audit(db, "batch_status_align", "batch", b.id, before,
                   {"verification_status": worst_status},
                   "V2.3 P0-4：批次核验状态按定值最差状态向下对齐（基础信息已核验不等于定值已人工确认）")
            changed.append(f"{b.batch_no}: {before['verification_status']} -> {worst_status}")
    diff["batch_status_changed"] = changed


def fix_min_quantity_origin(db, diff) -> None:
    """P1-6：清除导入脚本默认生成的最低库存阈值（无业务依据）。

    仅处理 data_source in (import, certificate) 且 pending_count 的自动生成卡，
    其 min_quantity 为旧导入默认（0/1/2），并非业务人员配置；置 NULL 表示“未配置”。
    演示库(demo)与人工确认的阈值不受影响。
    """
    fixed = 0
    for s in db.execute(select(Stock).where(
            Stock.data_source.in_(("import", "certificate")),
            Stock.quantity_status == "pending_count",
            Stock.min_quantity.is_not(None))).scalars().all():
        before = {"min_quantity": str(s.min_quantity)}
        s.min_quantity = None
        _audit(db, "min_quantity_unset", "stock", s.id, before, {"min_quantity": None},
               "V2.3 P1-6：清除导入脚本默认阈值（无业务依据），标记未配置")
        fixed += 1
    diff["min_quantity_unset"] = fixed


def run(db) -> dict:
    """执行 V2.3 数据真实性修复（不提交事务，由调用方提交），返回差异摘要。"""
    diff = {"db": DB_NAME, "errors": []}
    cleanup_auto_verified(db, diff)
    fix_batch_status_consistency(db, diff)
    fix_min_quantity_origin(db, diff)
    return diff


def main() -> int:
    db = SessionLocal()
    try:
        diff = run(db)
        db.commit()
        out = PROJ / "backups" / f"fix_v23_diff_{DB_NAME}.json"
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
