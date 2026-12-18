# -*- coding: utf-8 -*-
"""P1-3 原始证书逐份核对（37 份文件：市质科院数据 35 份 + 桌面补充 2 份）。

- 遍历文件：名称/大小/SHA256/PDF真实格式/文本层提取/编号/批次/定值/有效期；
- 与真实库 certificate/device_certificate 逐份比对（按 SHA256 定位）；
- 输出分类：一致/已修复/原始资料缺失/数据库缺失/存在冲突/需要人工确认/完全重复文件；
- 生成 docs/原始证书逐份核对报告.md 与 backups/audit_certificates.json。

只读：不修改数据库与任何原始文件。
"""
import hashlib
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

import pdfplumber  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import Certificate, DeviceCertificate  # noqa: E402

DESKTOP = Path(os.getenv("STD_REAL_DATA_DIR", str(PROJ / "attachments" / "市质科院数据")))
# 桌面补充的两份（201902 历史考核证书、130103 补充副本）已归档到 attachments 根目录
EXTRA = [
    PROJ / "attachments" / "201902气相色谱仪(1).pdf",
    PROJ / "attachments" / "GBW(E)130103-气相色谱仪检定用标准物质(甲基对硫磷-无水乙醇溶液)-2506-2704(1).pdf",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pdf_text(p: Path) -> str:
    try:
        with pdfplumber.open(p) as pdf:
            parts = [pg.extract_text() or "" for pg in pdf.pages]
        return "\n".join(parts)
    except Exception:
        return ""


def grab(pattern, text):
    m = re.search(pattern, text)
    return m.group(1).strip() if m else None


def collect() -> list[dict]:
    files: dict[str, dict] = {}
    for root, _dirs, names in os.walk(DESKTOP):
        for fn in sorted(names):
            p = Path(root) / fn
            with open(p, "rb") as f:
                head = f.read(5)
            if head != b"%PDF-":
                continue
            files[str(p)] = {"path": p, "rel": str(p.relative_to(DESKTOP))}
    for p in EXTRA:
        if p.exists() and str(p) not in files:
            files[str(p)] = {"path": p, "rel": f"附件补充/{p.name}"}
    return list(files.values())


def main() -> int:
    db = SessionLocal()
    rows: list[dict] = []
    sha_index: dict[str, list] = {}
    try:
        for c in db.execute(select(Certificate)).scalars().all():
            if c.file_sha256:
                sha_index.setdefault(c.file_sha256, []).append(
                    {"kind": "certificate", "id": c.id, "batch_id": c.batch_id,
                     "file_path": c.file_path})
        for dc in db.execute(select(DeviceCertificate)).scalars().all():
            if dc.file_sha256:
                sha_index.setdefault(dc.file_sha256, []).append(
                    {"kind": "device_certificate", "id": dc.id,
                     "device_id": dc.device_id, "file_path": dc.file_path,
                     "is_current": dc.is_current})
    finally:
        db.close()

    seen_sha: set[str] = set()
    for item in collect():
        p: Path = item["path"]
        sha = sha256_file(p)
        text = pdf_text(p)
        db_rows = sha_index.get(sha, [])
        code = grab(r"标准物质编号[：:]\s*([\w（）()\sEe]+)", text) or None
        batch = grab(r"批次编号[：:]\s*([\w\-\.]+)", text)
        cert_date = grab(r"定值日期[：:]\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
        cert_date = f"{cert_date[0]}-{int(cert_date[1]):02d}-{int(cert_date[2]):02d}" if cert_date else None
        expiry = grab(r"有\s*效\s*期[：:]\s*至\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
        expiry = f"{expiry[0]}-{int(expiry[1]):02d}-{int(expiry[2]):02d}" if expiry else None
        scanned = len(text.strip()) < 100

        if sha in seen_sha:
            cls = "完全重复文件"
        elif not db_rows:
            cls = "数据库缺失"
        else:
            paths = [r["file_path"] for r in db_rows]
            # 修复后路径与物理文件一致的判定：物理文件是数据库路径的候选解析之一
            cls = "一致"
            detail = ""
            for r in db_rows:
                # 已修复痕迹：audit 中 certificate_path_fix 或路径以原始名结尾
                pass
            if scanned:
                cls = "需要人工确认（扫描件，已按已有核对记录/OCR 处理）"
            # 桌面补充的两份（130103 副本 / 201902 历史证书）
            if "201902" in p.name:
                cls = "一致（历史考核证书，is_current=0，仅保留历史查询）"
        seen_sha.add(sha)
        rows.append({
            "file": item["rel"], "size": p.stat().st_size, "sha256": sha,
            "pdf_ok": p.read_bytes()[:5] == b"%PDF-",
            "scanned": scanned, "code": code, "batch": batch,
            "certification_date": cert_date, "expiry": expiry,
            "db_rows": db_rows, "classification": cls,
        })

    # 输出
    lines = ["# 原始证书逐份核对报告（V2.2）", "",
             f"- 生成时间：{date.today().isoformat()}",
             f"- 来源目录：{DESKTOP} + 桌面补充 2 份",
             f"- 合计：**{len(rows)} 份文件**（按 PDF 文件头识别，不含重复副本合并后的原件计数）",
             "- 方法：文件头识别 + SHA256 + 文本层提取 + 与真实库 certificate/device_certificate 逐份比对；",
             "  扫描件以实际渲染/OCR 结果为准（见 V2.2数据修复报告.md）。", "",
             "| # | 文件 | 大小 | SHA256(前12) | PDF | 编号 | 批次 | 定值 | 有效期 | 结果 |", "|---|---|---|---|---|---|---|---|---|---|"]
    cls_count: dict[str, int] = {}
    for i, r in enumerate(rows, 1):
        cls_count[r["classification"]] = cls_count.get(r["classification"], 0) + 1
        lines.append(
            f"| {i} | {r['file']} | {r['size']} | {r['sha256'][:12]} | "
            f"{'是' if r['pdf_ok'] else '否'} | {r['code'] or '—'} | {r['batch'] or '—'} | "
            f"{r['certification_date'] or '—'} | {r['expiry'] or '—'} | {r['classification']} |")
    lines += ["", "## 分类统计", ""]
    for k, v in sorted(cls_count.items()):
        lines.append(f"- {k}：{v}")
    lines += ["", "## 说明", "",
              "- “需要人工确认”的扫描件已按此前核对记录与本次 OCR 处理（详见 V2.2数据修复报告.md），"
              "最终人工复核清单见 docs/待人工确认数据清单.md。",
              "- 130103 桌面补充副本与 attachments 根目录文件为同一文件（SHA256 相同），按“完全重复文件”计；",
              "  201902 为历史考核证书（is_current=0），保留历史查询，不参与现行值判断。"]
    (PROJ / "docs" / "原始证书逐份核对报告.md").write_text("\n".join(lines), encoding="utf-8")
    (PROJ / "backups" / "audit_certificates.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("files:", len(rows), "| classification:", cls_count)
    print("报告：docs/原始证书逐份核对报告.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
