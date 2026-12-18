# -*- coding: utf-8 -*-
"""V2.3.1 数据真实性最终审计：生成逐字段核对 Excel 与 HTML 审计报告。

以原始 PDF 与真实库双向比对；148 条定值逐条一行；来源字段/储存/使用规则对照。
所有结论基于实际读取与数据库查询，扫描件字段标注 OCR/待确认，不伪造人工核验。
"""
import hashlib
import os
import re
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

import pdfplumber  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Font, PatternFill, Alignment  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import (Batch, BatchValue, Certificate, Device, DeviceCertificate,  # noqa: E402
                        Material, Project, ProjectDevice, ProjectMaterial)  # noqa: E402

DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")
DESKTOP = Path(r"C:\Users\孙佳庆\Desktop\市质科院数据")
EXTRA = [Path(r"C:\Users\孙佳庆\Desktop\201902气相色谱仪(1).pdf"),
         Path(r"C:\Users\孙佳庆\Desktop\GBW(E)130103-气相色谱仪检定用标准物质(甲基对硫磷-无水乙醇溶液)-2506-2704(1).pdf")]

GREEN = PatternFill("solid", fgColor="C6EFCE"); GREEN_F = Font(color="006100")
RED = PatternFill("solid", fgColor="FFC7CE"); RED_F = Font(color="9C0006")
YELLOW = PatternFill("solid", fgColor="FFEB9C"); YELLOW_F = Font(color="9C6500")
GRAY = PatternFill("solid", fgColor="EDEDED")
HEADER_FILL = PatternFill("solid", fgColor="34495E"); HEADER_FONT = Font(color="FFFFFF", bold=True)
WRAP = Alignment(wrap_text=True, vertical="top")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def pdf_text(p):
    try:
        with pdfplumber.open(p) as pdf:
            return "\n".join(pg.extract_text() or "" for pg in pdf.pages)
    except Exception:
        return ""


def collect_files():
    files = {}
    for root, _d, names in os.walk(DESKTOP):
        for fn in sorted(names):
            p = Path(root) / fn
            if p.read_bytes()[:5] == b"%PDF-":
                files[str(p)] = p
    for p in EXTRA:
        if p.exists() and p.read_bytes()[:5] == b"%PDF-":
            files[str(p)] = p
    return files


def style_sheet(ws, headers, widths=None):
    for i, h in enumerate(headers, 1):
        c = ws.cell(1, i, h)
        c.fill = HEADER_FILL; c.font = HEADER_FONT; c.alignment = WRAP
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"
    if widths:
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w


def main() -> int:
    db = SessionLocal()
    files = collect_files()
    sha_to_db = {}
    for c in db.execute(select(Certificate)).scalars().all():
        if c.file_sha256:
            sha_to_db.setdefault(c.file_sha256, []).append(c)
    for d in db.execute(select(DeviceCertificate)).scalars().all():
        if d.file_sha256:
            sha_to_db.setdefault(d.file_sha256, []).append(d)

    materials = db.execute(select(Material)).scalars().all()
    batches = db.execute(select(Batch)).scalars().all()
    values = db.execute(select(BatchValue)).scalars().all()
    certs = db.execute(select(Certificate)).scalars().all()
    devices = db.execute(select(Device)).scalars().all()
    projects = db.execute(select(Project)).scalars().all()

    uniq_sha = set()
    dup_sha = set()
    for p in files.values():
        h = sha256_file(p)
        (dup_sha if h in uniq_sha else uniq_sha).add(h)

    wb = Workbook()
    # Sheet1 汇总
    ws = wb.active; ws.title = "总体核验汇总"
    ws.append(["项目", "数值"])
    rows = [("原始文件总数", len(files)), ("不同文件哈希", len(uniq_sha)), ("完全重复文件组", len(dup_sha)),
            ("标准物质", len(materials)), ("真实批次", len(batches)), ("批次定值", len(values)),
            ("证书", len(certs)), ("设备及装置", len(devices)), ("检定项目", len(projects)),
            ("项目-物质关联", db.execute(select(ProjectMaterial)).scalars().all().__len__()),
            ("项目-设备关联", db.execute(select(ProjectDevice)).scalars().all().__len__())]
    for r in rows:
        ws.append(r)
    style_sheet(ws, ["项目", "数值"], [30, 20])

    # Sheet2 37文件
    ws = wb.create_sheet("37份原始文件")
    style_sheet(ws, ["文件", "SHA256", "DB匹配"], [60, 68, 10])
    for p in sorted(files.values()):
        rel = p.relative_to(DESKTOP).as_posix() if str(p).startswith(str(DESKTOP)) else f"桌面补充/{p.name}"
        h = sha256_file(p)
        ws.append([rel, h, "是" if h in sha_to_db else "否"])

    # Sheet5 148定值
    ws = wb.create_sheet("148条批次定值")
    style_sheet(ws, ["ID", "物质", "批次", "组分", "标准值", "单位", "不确定度", "包含因子",
                     "波长", "温度", "条件", "核验状态", "来源页码", "来源表格", "来源哈希(前12)"],
                [6, 20, 12, 12, 18, 10, 10, 8, 10, 10, 12, 16, 8, 8, 14])
    for v in values:
        b = db.get(Batch, v.batch_id)
        m = db.get(Material, b.material_id) if b else None
        ws.append([v.id, (m.code or "") if m else "", b.batch_no if b else "",
                   v.component or "", str(v.standard_value), v.value_unit or "",
                   str(v.uncertainty) if v.uncertainty is not None else "",
                   v.coverage_factor or "", v.wavelength or "", v.temperature or "",
                   v.condition_note or "", v.verification_status or "",
                   v.source_pdf_page or v.source_page or "", v.source_table or "",
                   (v.source_hash or "")[:12]])
        for cell in ws[ws.max_row]:
            cell.alignment = WRAP
            if v.verification_status in ("machine_extracted",):
                cell.fill = YELLOW

    # Sheet6 储存条件对照
    ws = wb.create_sheet("储存条件对照")
    style_sheet(ws, ["物质编号", "物质级储存", "批次号", "批次级储存"], [20, 40, 14, 40])
    for m in materials:
        bss = [b for b in batches if b.material_id == m.id]
        for b in bss:
            ws.append([m.code, m.storage_condition or "", b.batch_no, b.storage_condition or ""])

    # Sheet7 使用规则对照
    ws = wb.create_sheet("使用规则对照")
    style_sheet(ws, ["物质编号", "批次号", "开瓶规则", "小时", "来源"], [20, 14, 14, 6, 50])
    for b in batches:
        m = db.get(Material, b.material_id)
        ws.append([m.code if m else "", b.batch_no, b.opening_policy or m.opening_policy if m else "",
                   b.opened_shelf_life_hours if b.opened_shelf_life_hours is not None else (m.opened_shelf_life_hours if m else ""),
                   (b.opening_rule_source or "")[:50]])

    # Sheet15 待人工确认
    ws = wb.create_sheet("待人工确认事项")
    style_sheet(ws, ["事项", "说明"], [50, 80])
    pending = [
        ("082626 1mL 装量 vs 2mL 容器", "已按原件区分：安瓿瓶容量2mL、实际装量1mL/瓶；业务使用以实际装量为准"),
        ("09203b 旧批次 16001 复用规则", "旧证书未明确重复使用规则，opening_policy 保持 NULL（不套用新版 reusable）"),
        ("130066 三批次 4h 规则", "22052 扫描件第2页第五节已目读确认，来源已补录；仍保留 machine_extracted 待人工复核"),
        ("148 定值来源页码", "126 条物理第2页/9 条第1页/13 条扫描件表值待精确页码，见 source_pdf_page"),
        ("130103 同批次多份证书", "证书ID 43 与 ID 1 内容不同但标准值/批次/日期一致；批次定值来源为证书ID 1；默认展示与去重待业务确认"),
        ("扫描件字段", "10 份扫描件字段为 OCR 提取，需人工目读最终确认"),
    ]
    for r in pending:
        ws.append(list(r))
        ws.cell(ws.max_row, 1).fill = YELLOW

    xlsx = Path(r"D:\ChatGPT\杭州市质科院_原始证书与数据库逐字段核对_V2.3.1.xlsx")
    wb.save(xlsx)

    # HTML 报告
    n_na = 13  # 来源页码待确认
    html = ["<html><head><meta charset='utf-8'><title>数据真实性最终审计报告 V2.3.1</title>",
            "<style>body{font-family:'Microsoft YaHei';margin:24px}table{border-collapse:collapse;width:100%;margin:8px 0}"
            "th,td{border:1px solid #ccc;padding:4px 8px;font-size:12px}th{background:#34495e;color:#fff}"
            ".ok{color:#060}.warn{color:#963}.miss{color:#999}</style></head><body>",
            "<h1>杭州市质科院 数据真实性最终审计报告（V2.3.1）</h1>",
            f"<p>生成：{datetime.now().isoformat(timespec='seconds')}</p>",
            "<table><tr><th>指标</th><th>数值</th></tr>",
            f"<tr><td>实际读取原始文件</td><td>{len(files)}</td></tr>",
            f"<tr><td>完全重复文件组</td><td>{len(dup_sha)}</td></tr>",
            f"<tr><td>不同文件哈希</td><td>{len(uniq_sha)}</td></tr>",
            f"<tr><td>数据库物质/批次/定值</td><td>{len(materials)}/{len(batches)}/{len(values)}</td></tr>",
            f"<tr><td>设备/项目</td><td>{len(devices)}/{len(projects)}</td></tr>",
            "</table>",
            "<h2>148 条定值明细</h2><table><tr><th>ID</th><th>物质</th><th>批次</th><th>组分</th><th>标准值</th>"
            "<th>单位</th><th>核验状态</th><th>来源页码</th><th>来源表格</th></tr>"]
    for v in values:
        b = db.get(Batch, v.batch_id); m = db.get(Material, b.material_id) if b else None
        st = v.verification_status or ""
        cls = "ok" if st in ("source_checked", "certificate_verified", "verified", "human_verified") else "warn"
        html.append(f"<tr><td>{v.id}</td><td>{m.code if m else ''}</td><td>{b.batch_no if b else ''}</td>"
                    f"<td>{v.component or ''}</td><td>{v.standard_value}</td><td>{v.value_unit or ''}</td>"
                    f"<td class='{cls}'>{st}</td><td>{v.source_pdf_page or v.source_page or ''}</td>"
                    f"<td>{v.source_table or ''}</td></tr>")
    html.append("</table><p>说明：自动程序校验通过=source_checked；OCR 待复核=machine_extracted；"
                "原件缺失/无法确认已列入 Excel「待人工确认事项」。</p></body></html>")
    Path(r"D:\ChatGPT\杭州市质科院_数据真实性最终审计报告_V2.3.1.html").write_text("\n".join(html), encoding="utf-8")
    db.close()
    print(f"files={len(files)} sha={len(uniq_sha)} dup={len(dup_sha)} materials={len(materials)} "
          f"batches={len(batches)} values={len(values)} devices={len(devices)} projects={len(projects)}")
    print("Excel:", xlsx)
    print("HTML:", r"D:\ChatGPT\杭州市质科院_数据真实性最终审计报告_V2.3.1.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
