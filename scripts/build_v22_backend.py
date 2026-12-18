# -*- coding: utf-8 -*-
"""V2.2 后端完整交付包构建 + 三个 ZIP + 总包 + SHA256SUMS（D:\ChatGPT）。"""
import hashlib
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

SRC = Path(r"D:\huaweisunjiaqingfusai")
OUT = Path(r"D:\ChatGPT")
STAGE = OUT / "_stage"
COMMON = STAGE / "common"
PKG_BE = OUT / "03_数据后端完整交付包_孙佳庆_V2.2.1"
PKG_FE = OUT / "01_前端组对接资料"
PKG_AG = OUT / "02_Agent组对接资料"

EXCLUDE_DIRS = {".venv", "venv", "__pycache__", ".pytest_cache", ".git", ".idea",
                ".vscode", "backups", "img", "txt", "_stage"}
EXCLUDE_BUILD_FILES = {"build_v22_backend.py", "build_v22_delivery.py"}
EXCLUDE_FILES = {".env", ".env.local", "*.pyc", "*.pyo", "*.log"}


def _ignore(directory, names):
    out = set()
    for n in names:
        p = Path(directory) / n
        if n in EXCLUDE_DIRS:
            out.add(n)
        elif n in EXCLUDE_BUILD_FILES:
            out.add(n)
        elif n in EXCLUDE_FILES:
            out.add(n)
        elif n.startswith(".env") and n != ".env.example":
            out.add(n)
        elif p.is_file() and p.suffix in (".pyc", ".pyo"):
            out.add(n)
        elif p.is_file() and (n.startswith("fix_v22_diff_") or n.startswith("report_")
                              or n.startswith("quality_") or n.startswith("audit_")):
            out.add(n)  # 排除运行期差异/报告临时文件（已在 docs 有正式版）
    return out


def build_backend() -> None:
    if PKG_BE.exists():
        shutil.rmtree(PKG_BE)
    shutil.copytree(SRC, PKG_BE, ignore=_ignore)
    # 数据导入目录只保留程序与解析产物（排除渲染大图）
    imp = PKG_BE / "数据导入"
    if imp.exists():
        shutil.rmtree(imp)
        shutil.copytree(SRC / "数据导入", imp, ignore=lambda d, names: {
            n for n in names if Path(d, n).is_dir() and n in ("img", "txt")})

    # 测试密码脱敏：交付包内不携带本机默认密码
    def sanitize(rel: str, old: str, new: str):
        p = PKG_BE / rel
        if p.exists():
            p.write_text(p.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    sanitize("tests/conftest.py",
             'os.environ.setdefault("STD_DB_PASSWORD", "123456")',
             'os.environ.setdefault("STD_DB_PASSWORD", "")  # 运行测试前请设置 STD_DB_PASSWORD 环境变量')
    sanitize("tests/test_v21.py",
             'env.setdefault("STD_DB_PASSWORD", "123456")',
             'env["STD_DB_PASSWORD"] = os.environ.get("STD_DB_PASSWORD", "")')
    sanitize("tests/test_v21.py",
             'os.environ.get("STD_DB_PASSWORD", "123456")',
             'os.environ.get("STD_DB_PASSWORD", "")')

    # delivery/ 目录
    delivery = PKG_BE / "delivery"
    delivery.mkdir(exist_ok=True)
    for f in ("openapi.json", "Postman接口集合.json", "Postman本地演示环境.json",
              "Agent工具定义.json"):
        shutil.copy2(COMMON / f, delivery / f)
    (delivery / "版本说明.md").write_text(
        f"""# 版本说明（V2.2）

- 版本：V2.2.1（一键部署完善），构建时间 {datetime.now().isoformat(timespec='seconds')}
- 变更要点：P0-1 附件路径修复、P0-2 130066/22052 定值补录、P0-3 082064 双组分、
  迁移004 溯源字段 + device_certificate_value 表、核验状态扩展、数据质量检查（CLI+API+HTML）、
  8 个新接口（data-quality/traceability/components/versions/integrity）。
- 升级：python migrations\\migrate.py → scripts\\import_real_data.py → scripts\\fix_v22_data.py
  （详见 docs/数据库升级与回滚说明.md）。
- 测试：python -m pytest tests -q（50 项；需设置 STD_DB_PASSWORD 环境变量，使用独立测试库）。
- 演示：start_demo.bat（stdmaterial_demo，端口 8002）；重置演示库 scripts\\init_demo.py --reset。
""", encoding="utf-8")
    (delivery / "交付文件清单.md").write_text(
        """# 交付文件清单（V2.2 后端完整包）

| 类别 | 内容 |
|---|---|
| 应用 | app/（全部后端源码：models/schemas/services/routers） |
| 数据库 | schema.sql、migrations/001~004、migrate.py |
| 数据 | scripts/import_real_data.py、fix_v22_data.py、init_demo.py、check_data_quality.py、audit_certificates.py |
| 测试 | tests/（50 项，含 fixtures） |
| 文档 | docs/（API/表结构/升级回滚/测试报告/核验报告/质量报告/流程图/ER图/技术亮点/功能清单/工作成果/前端文档/Agent文档） |
| 启动 | start.bat、start_demo.bat、teammate_setup.bat、requirements*.txt、.env.example |
| 接口交付 | delivery/（openapi.json、Postman 集合与环境、Agent 工具定义） |
| 附件 | attachments/（证书原件归档；仅团队内部与比赛使用，含证书中单位联系电话，不得外传） |

排除：.env、真实数据库密码/JWT密钥、数据库备份、.venv、__pycache__、.pytest_cache、临时文件。
""", encoding="utf-8")

    # docs 附加：ER 图 + 前端/Agent 文档子目录
    docs = PKG_BE / "docs"
    for name in ("数据库ER图.mmd", "数据库ER图.html", "数据库ER图.svg"):
        shutil.copy2(COMMON / name, docs / name)
    if (docs / "前端组对接文档").exists():
        shutil.rmtree(docs / "前端组对接文档")
    shutil.copytree(PKG_FE, docs / "前端组对接文档")
    if (docs / "Agent组对接文档").exists():
        shutil.rmtree(docs / "Agent组对接文档")
    shutil.copytree(PKG_AG, docs / "Agent组对接文档")

    # 包根：先看我（V2.2）
    shutil.copy2(SRC / "先看我-交付说明.md", PKG_BE / "00_先看我_交付说明.md")


def zip_dir(src: Path, dst: Path) -> tuple[int, int]:
    n = 0
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(src.parent).as_posix())
                n += 1
    return n, dst.stat().st_size


def main() -> None:
    build_backend()

    zips = [
        (PKG_FE, OUT / "杭州市质科院_前端对接资料_V2.2.1.zip"),
        (PKG_AG, OUT / "杭州市质科院_Agent对接资料_V2.2.1.zip"),
        (PKG_BE, OUT / "杭州市质科院_数据后端_V2.2.1.zip"),
    ]
    results = []
    for src, dst in zips:
        if dst.exists():
            dst.unlink()
        n, size = zip_dir(src, dst)
        results.append((dst, n, size))
        print(f"{dst.name}: {n} 个文件, {size} 字节")

    # 总包（三个文件夹 + 00 说明，不含嵌套 ZIP）
    total_dir = OUT / "杭州市质科院_数据后端交付_总包_V2.2.1"
    if total_dir.exists():
        shutil.rmtree(total_dir)
    total_dir.mkdir(parents=True)
    shutil.copytree(PKG_FE, total_dir / "01_前端组对接资料")
    shutil.copytree(PKG_AG, total_dir / "02_Agent组对接资料")
    shutil.copytree(PKG_BE, total_dir / "03_数据后端完整交付包_孙佳庆_V2.2.1")
    root_note = OUT / "00_交付说明_先看我.md"
    root_note.write_text(f"""# 00 交付说明（先看我，V2.2.1）

- 三个压缩包（解压后即用）：
  1. `杭州市质科院_前端对接资料_V2.2.1.zip` —— 给**前端组**（文档/OpenAPI/Postman）。
  2. `杭州市质科院_Agent对接资料_V2.2.1.zip` —— 给**Agent组**（工具定义/调用示例/业务规则）。
  3. `杭州市质科院_数据后端_V2.2.1.zip` —— **完整后端包**（源码/迁移/脚本/测试/文档/证书原件归档）。
- 本目录 `杭州市质科院_数据后端交付_总包_V2.2.1/` 为未压缩版三包合集（验证用）。
- 启动：真实环境 `start.bat`（8000），演示环境 `start_demo.bat`（8002，独立演示库）。
- 升级顺序：一键脚本自动执行 `migrations\\migrate.py` → `scripts\\ensure_v22.py`
  （内部：真实档案导入 + V2.2 专项修复 + 质量摘要，均幂等，标记后跳过）。
- 测试：50+ 项自动化测试（独立测试库，需设置 STD_DB_PASSWORD）。
- 证书原件仅限团队内部与比赛使用（含单位联系电话，不得外传）；前端/Agent 对接包不含原件。
- 核验结果：docs/V2.2数据修复报告.md、docs/原始证书逐份核对报告.md、docs/待人工确认数据清单.md。
- 构建时间：{datetime.now().isoformat(timespec='seconds')}　后端负责人：孙佳庆
""", encoding="utf-8")

    total_zip = OUT / "杭州市质科院_数据后端交付_总包_V2.2.1.zip"
    if total_zip.exists():
        total_zip.unlink()
    n, size = zip_dir(total_dir, total_zip)
    print(f"{total_zip.name}: {n} 个文件, {size} 字节")

    # SHA256SUMS
    lines = ["# SHA256SUMS（V2.2.1 交付）", f"# 生成时间：{datetime.now().isoformat(timespec='seconds')}", ""]
    for p in sorted(OUT.glob("*.zip")):
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        lines.append(f"{h}  {p.name}")
    (OUT / "SHA256SUMS.txt").write_text("\n".join(lines), encoding="utf-8")
    print("SHA256SUMS.txt 已生成")


if __name__ == "__main__":
    main()
