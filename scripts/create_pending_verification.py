# -*- coding: utf-8 -*-
"""生成人工核验待确认请求（V2.3.2，幂等）。

当“用户已确认”的核验来源无法对应到已登录且有业务核验权限的账号时，
不写 verified_by、不改 human_verified、不伪造签字，而是生成一条 pending 请求，
待有权限账号登录后通过 POST /api/verification/requests/{id}/confirm 确认。

用法：
    python scripts/create_pending_verification.py --material "GBW(E) 130066" --batch 22052 \
        --basis "用户已确认批次 22052 的 40 条定值，核对原始证书第 2 页" \
        --note "对话确认，尚未登录，待管理员登录后确认"
"""
import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import (AuditLog, Batch, BatchValue,  # noqa: E402
                        ManualVerificationRequest, Material, User)  # noqa: E402

DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--material", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--basis", required=True)
    ap.add_argument("--note", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        m = db.execute(select(Material).where(Material.code == args.material)).scalar_one_or_none()
        if m is None:
            print(f"[失败] 物质不存在：{args.material}")
            return 1
        b = db.execute(select(Batch).where(Batch.material_id == m.id,
                                           Batch.batch_no == args.batch)).scalar_one_or_none()
        if b is None:
            print(f"[失败] 批次不存在：{args.material}/{args.batch}")
            return 1
        values = db.execute(select(BatchValue).where(BatchValue.batch_id == b.id)).scalars().all()
        if not values:
            print(f"[失败] 批次 {args.batch} 没有定值")
            return 1

        # 权限核实：输出具备业务核验权限的账号（role=1 管理员）
        users = db.execute(select(User).where(User.status == 1)).scalars().all()
        print("[权限核实] 系统账号：")
        for u in users:
            perm = "具备业务核验权限" if u.role == 1 else "不具备业务核验权限"
            print(f"  - {u.username}（{u.real_name or ''}，role={u.role}）{perm}")

        # 已存在同批次 pending 请求则不重复创建
        exist = db.execute(select(ManualVerificationRequest).where(
            ManualVerificationRequest.target_type == "batch",
            ManualVerificationRequest.target_id == b.id,
            ManualVerificationRequest.status == "pending")).scalar_one_or_none()
        if exist is not None:
            print(f"[跳过] 已存在 pending 核验请求 id={exist.id}，不重复创建")
            return 0

        if args.dry_run:
            print(f"[dry-run] 将创建 pending 请求：batch_id={b.id}，定值 {len(values)} 条，"
                  f"basis={args.basis}")
            return 0

        req = ManualVerificationRequest(
            target_type="batch", target_id=b.id, scope="batch_values",
            expected_count=len(values), target_ids=[v.id for v in values],
            status="pending", requested_basis=args.basis, requested_note=args.note,
            requested_by="system_conversation", requested_at=datetime.now())
        db.add(req)
        db.flush()
        db.add(AuditLog(user_id=None, username_snapshot="system",
                        action="manual_verification_request",
                        target_type="batch", target_id=b.id,
                        before_data={"status": "none"},
                        after_data={"request_id": req.id, "scope": "batch_values",
                                    "expected_count": len(values),
                                    "basis": args.basis, "note": args.note},
                        reason=f"生成人工核验待确认请求：{args.basis}",
                        source="create_pending_verification"))
        db.commit()
        print(f"[完成] 已生成 pending 核验请求 id={req.id}：batch {args.batch}，"
              f"{len(values)} 条定值，状态 machine_extracted 保持（待管理员登录后确认）")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
