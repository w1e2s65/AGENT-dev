# -*- coding: utf-8 -*-
"""数据质量检查 CLI（V2.2，只读，不修改业务数据库）

用法：
    python scripts/check_data_quality.py                     # 控制台文本报告
    python scripts/check_data_quality.py --format json       # JSON
    python scripts/check_data_quality.py --format html       # 生成 HTML 报告
目标库：STD_DB_NAME（默认 stdmaterial）；演示库先设 STD_DB_NAME=stdmaterial_demo。
HTML 默认输出 docs/数据质量检查报告.html（可用 STD_QUALITY_OUT 覆盖）。
"""
import argparse
import json
import os
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from app.database import SessionLocal  # noqa: E402
from app.services.data_quality import run_checks, summarize  # noqa: E402

LEVEL_CN = {"P0": "严重错误", "P1": "数据缺失或业务风险", "P2": "需要完善", "INFO": "提示"}


def html_report(issues: list[dict], summary: dict) -> str:
    rows = []
    for it in issues:
        color = {"P0": "#c0392b", "P1": "#e67e22", "P2": "#f1c40f", "INFO": "#7f8c8d"}.get(it["level"], "#333")
        rows.append(
            f"<tr><td><b style='color:{color}'>{it['level']}</b></td>"
            f"<td>{it['check']}</td><td>{it['target_type'] or ''}</td><td>{it['target_id'] or ''}</td>"
            f"<td>{it['message']}</td></tr>")
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>数据质量检查报告（V2.2）</title>
<style>body{{font-family:'Microsoft YaHei',sans-serif;margin:24px;background:#f7f9fb}}
table{{border-collapse:collapse;width:100%;background:#fff}}th,td{{border:1px solid #d5dce3;padding:6px 10px;text-align:left;font-size:13px}}
th{{background:#394b59;color:#fff}}</style></head><body>
<h1>标准物质智能台账系统 数据质量检查报告（V2.2）</h1>
<p>检查时间：{__import__('datetime').datetime.now().isoformat(timespec='seconds')}；
目标库：{os.getenv('STD_DB_NAME', 'stdmaterial')}；只读检查，未修改任何业务数据。</p>
<h2>汇总</h2><ul>
<li>总计：{summary['total']} 项</li>
<li>P0（严重）：{summary['by_level'].get('P0', 0)}　P1（数据缺失/业务风险）：{summary['by_level'].get('P1', 0)}</li>
<li>P2（需完善）：{summary['by_level'].get('P2', 0)}　INFO（提示）：{summary['by_level'].get('INFO', 0)}</li></ul>
<h2>问题清单</h2>
<table><tr><th>级别</th><th>检查项</th><th>对象类型</th><th>对象ID</th><th>说明</th></tr>
{''.join(rows)}</table>
<p>检查项口径见 docs/V2.2数据修复报告.md 与 app/services/data_quality.py。</p>
</body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser(description="数据质量检查（只读）")
    ap.add_argument("--format", choices=["text", "json", "html"], default="text")
    args = ap.parse_args()
    db = SessionLocal()
    try:
        issues = run_checks(db)
    finally:
        db.close()
    summary = summarize(issues)
    if args.format == "json":
        print(json.dumps({"summary": summary, "issues": issues}, ensure_ascii=False, indent=2))
        return 0
    if args.format == "html":
        out = Path(os.getenv("STD_QUALITY_OUT", str(PROJ / "docs" / "数据质量检查报告.html")))
        out.write_text(html_report(issues, summary), encoding="utf-8")
        print("HTML 报告：", out)
        return 0
    print(f"== 数据质量检查（{os.getenv('STD_DB_NAME', 'stdmaterial')}，只读）==")
    print(f"总计 {summary['total']} 项：P0={summary['by_level'].get('P0',0)} "
          f"P1={summary['by_level'].get('P1',0)} P2={summary['by_level'].get('P2',0)} "
          f"INFO={summary['by_level'].get('INFO',0)}")
    for it in issues:
        print(f"[{it['level']}] {it['check']} ({it['target_type']}#{it['target_id']}) {it['message']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
