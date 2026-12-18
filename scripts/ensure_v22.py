# -*- coding: utf-8 -*-
"""V2.2 数据就绪编排（供一键脚本）：真实档案导入 + V2.2 专项修复 + 数据质量摘要。

- 幂等：默认仅在未标记 data_import_v22 时执行；已标记则跳过（--force 可强制）。
- 失败即非零退出并输出中文错误；不覆盖用户已维护的业务数据。
- 数据质量检查为只读摘要，不阻断启动（严重问题由 check_data_quality.py 单独排查）。

用法：
    python scripts/ensure_v22.py           # 需要时执行导入+修复
    python scripts/ensure_v22.py --force   # 强制重跑（仍幂等）
目标库由 STD_DB_NAME 指定（默认 stdmaterial）。
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import SystemSetting  # noqa: E402

MARKER = "data_import_v22"


def is_ready(db) -> bool:
    row = db.execute(select(SystemSetting).where(SystemSetting.key == MARKER)).scalar_one_or_none()
    return row is not None


def mark_ready(db) -> None:
    row = db.execute(select(SystemSetting).where(SystemSetting.key == MARKER)).scalar_one_or_none()
    if row is None:
        db.add(SystemSetting(key=MARKER, value={"version": "2.2", "at": datetime.now().isoformat(timespec="seconds")},
                             description="V2.2 真实档案导入+专项修复完成标记（一键脚本幂等跳过依据）"))
    else:
        row.value = {"version": "2.2", "at": datetime.now().isoformat(timespec="seconds")}
    db.commit()


def run_quality_summary() -> None:
    from app.services.data_quality import run_checks, summarize
    db = SessionLocal()
    try:
        s = summarize(run_checks(db))
        print(f"[数据质量] 总计 {s['total']} 项：P0={s['by_level'].get('P0', 0)} "
              f"P1={s['by_level'].get('P1', 0)} P2={s['by_level'].get('P2', 0)} "
              f"INFO={s['by_level'].get('INFO', 0)}（只读检查，详见 scripts/check_data_quality.py）")
    finally:
        db.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        if is_ready(db) and not args.force:
            if db.execute(select(SystemSetting).where(SystemSetting.key == "review232")).scalar_one_or_none() is None:
                import fix_v231_rules
                fix_v231_rules.apply(db, dry_run=False)
                db.add(SystemSetting(key="review232", value={"done": True}))
                db.commit()
            db.close()
            print("[跳过] V2.2 真实档案导入与专项修复已完成，无需重复执行（--force 可强制）")
            run_quality_summary()
            return 0
    finally:
        db.close()

    try:
        print("[1/3] 正在导入/核对市质科院真实证书数据（幂等）...")
        import import_real_data
        report = import_real_data.run(do_import=True)
        if report.get("unprocessed"):
            print(f"[警告] 存在未处理文件：{report['unprocessed']}")
        if report.get("cert_path_missing"):
            print(f"[警告] 证书附件缺失：{report['cert_path_missing']}")

        # 导入在自己的会话中提交；重新开新会话执行修复，避免 REPEATABLE READ 快照读不到新数据
        print("[2/3] 正在执行 V2.2 专项数据修复（幂等）...")
        db2 = SessionLocal()
        try:
            import fix_v22_data
            diff = fix_v22_data.apply_fixes(db2)
            if diff.get("errors"):
                db2.rollback()
                print(f"[失败] V2.2 数据修复发现冲突：{diff['errors']}")
                return 1
            print(f"      22052 定值补录 {diff.get('uv22052_added', 0)} 条；"
                  f"考核证书组分 {diff.get('devcert_values_added', 0)} 条；溯源回填完成")

            print("      正在执行 V2.3 数据真实性修复（核验人清理/核验状态对齐，幂等）...")
            import fix_v23_data
            d23 = fix_v23_data.run(db2)
            if d23.get("errors"):
                db2.rollback()
                print(f"[失败] V2.3 数据修复冲突：{d23['errors']}")
                return 1
            print(f"      核验人清理：bv={d23.get('cleanup_batch_value',0)} "
                  f"material={d23.get('cleanup_material',0)} "
                  f"batch={d23.get('cleanup_batch',0)} project={d23.get('cleanup_project',0)}")

            print("      正在补录 V2.3 业务字段/开瓶规则/来源字段（幂等，自动来源核对）...")
            import fill_v23_rules, fill_v23_business, backfill_sources, fix_v231_rules
            n_rules = fill_v23_rules.run(db2)
            n_biz = fill_v23_business.run(db2)
            n_src = backfill_sources.run(db2)
            n231 = fix_v231_rules.apply(db2, dry_run=False)
            print(f"      开瓶规则 {n_rules} 种、业务字段 {n_biz}、来源字段 +{n_src['source_field']} 字段/"
                  f"+{n_src['source_table']} 表格/+{n_src['source_page']} 页码；批次级规则 {len(n231['changed'])} 条")
            mark_ready(db2)
        finally:
            db2.close()

        print(f"[3/3] 已标记 {MARKER}，后续一键启动将跳过全量导入。")
        run_quality_summary()
        return 0
    except Exception as e:
        print(f"[失败] V2.2 数据就绪流程出错：{e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
