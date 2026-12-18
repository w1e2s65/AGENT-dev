# -*- coding: utf-8 -*-
"""V2.2.2 交付包构建：前端包 + Agent包 + 后端完整包 + 总包 + SHA256SUMS_V2.2.2.txt。

- 输出目录默认 D:\ChatGPT（可用环境变量 STD_DELIVERY_DIR 覆盖）。
- 保留 V2.2 / V2.2.1 旧包（本脚本只生成 *V2.2.2* 文件，不覆盖旧文件）。
"""
import hashlib
import os
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
OUT = Path(os.getenv("STD_DELIVERY_DIR", r"D:\ChatGPT"))
STAGE = OUT / "_stage"
COMMON = STAGE / "common"
PKG_BE = OUT / "03_数据后端完整交付包_孙佳庆_V2.2.2"
PKG_FE = OUT / "01_前端组对接资料"
PKG_AG = OUT / "02_Agent组对接资料"

EXCLUDE_DIRS = {".venv", "venv", "__pycache__", ".pytest_cache", ".git", ".idea",
                ".vscode", "backups", "img", "txt", "_stage", "logs"}
EXCLUDE_BUILD_FILES = {"build_v22_backend.py", "build_v22_delivery.py",
                       "build_v222_backend.py", "build_v222_delivery.py"}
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
            out.add(n)
        elif n.startswith("开发纪要"):
            out.add(n)  # 个人开发日志不入交付包
    return out


SCRUB_PATTERNS = [
    ("D:\\huaweisunjiaqingfusai", "项目根目录"),
    ("D:/huaweisunjiaqingfusai", "项目根目录"),
    ("C:\\Users\\孙佳庆\\Desktop", "原证书目录"),
    ("C:/Users/孙佳庆/Desktop", "原证书目录"),
]
SCRUB_SUFFIXES = {".md", ".py", ".bat", ".txt", ".json", ".example", ".sql", ".mmd", ".html"}


def _scrub_tree(root: Path) -> None:
    """清除交付包文本中的个人电脑绝对路径（文档/脚本内），保留相对路径语义。"""
    for p in root.rglob("*"):
        if p.is_file() and p.suffix in SCRUB_SUFFIXES and p.stat().st_size < 5_000_000:
            try:
                t = p.read_text(encoding="utf-8")
            except Exception:  # noqa: BLE001
                continue
            orig = t
            for a, b in SCRUB_PATTERNS:
                t = t.replace(a, b)
            if t != orig:
                p.write_text(t, encoding="utf-8")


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
    _scrub_tree(PKG_BE)

    # delivery/ 目录
    delivery = PKG_BE / "delivery"
    delivery.mkdir(exist_ok=True)
    for f in ("openapi.json", "Postman接口集合.json", "Postman本地演示环境.json",
              "Agent工具定义.json"):
        shutil.copy2(COMMON / f, delivery / f)
    (delivery / "版本说明.md").write_text(
        f"""# 版本说明（V2.2.2）

- 版本：V2.2.2（部署稳定性修复与最终验收），构建时间 {datetime.now().isoformat(timespec='seconds')}
- 变更要点：
  - 一键脚本去除 timeout/pause 对标准输入的依赖，改用 scripts/wait_for_backend.py HTTP 健康检查轮询；
  - 端口占用/重复启动探测（区分本项目 service/env，不误判其它 200 服务、不强杀进程）；
  - 鉴权与环境隔离：未开鉴权禁止监听 0.0.0.0；生产强制鉴权+密钥+CORS 白名单；新增团队联调 start_lan.bat；
  - 彻底去除个人电脑绝对路径依赖（STD_REAL_DATA_DIR 或项目内 attachments/市质科院数据）；
  - 健康接口新增 service/version 标识。
- 启动：start.bat(本机真实库 8000)、start_demo.bat(演示 8002)、start_lan.bat(团队联调 8002)、teammate_setup.bat(首次安装)。
- 测试：python -m pytest tests -q（54+ 项；需设置 STD_DB_PASSWORD，独立测试库）。
- 说明：证书原件归档含单位及个人联系方式，仅限团队内部与比赛使用，不得公开传播。
""", encoding="utf-8")
    (delivery / "交付文件清单.md").write_text(
        """# 交付文件清单（V2.2.2 后端完整包）

| 类别 | 内容 |
|---|---|
| 应用 | app/（全部后端源码：models/schemas/services/routers） |
| 数据库 | schema.sql、migrations/001~004、migrate.py、apply_schema.py |
| 数据 | scripts/import_real_data.py、fix_v22_data.py、init_demo.py、ensure_v22.py、check_data_quality.py、audit_certificates.py、wait_for_backend.py |
| 测试 | tests/（54+ 项，含 fixtures） |
| 文档 | docs/（验收报告/操作指南/联调指南/测试报告/核验报告/质量报告/流程图/ER图/表结构/前端文档/Agent文档） |
| 启动 | start.bat、start_demo.bat、start_lan.bat、teammate_setup.bat、requirements*.txt、.env.example |
| 接口交付 | delivery/（openapi.json、Postman 集合与环境、Agent 工具定义） |
| 附件 | attachments/（证书原件归档；仅团队内部与比赛使用，含证书中单位联系电话，不得外传） |

排除：.env、真实数据库密码/JWT密钥、数据库备份、.venv、__pycache__、.pytest_cache、logs、临时文件。
""", encoding="utf-8")

    # docs 附加：ER 图 + 前端/Agent 文档子目录
    docs = PKG_BE / "docs"
    for name in ("数据库ER图.mmd", "数据库ER图.html", "数据库ER图.svg"):
        shutil.copy2(COMMON / name, docs / name)
    for sub, src in (("前端组对接文档", PKG_FE), ("Agent组对接文档", PKG_AG)):
        target = docs / sub
        if target.exists():
            shutil.rmtree(target)
        if src.exists():
            shutil.copytree(src, target)

    # 包根：先看我
    if (SRC / "先看我-交付说明.md").exists():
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
        (PKG_FE, OUT / "杭州市质科院_前端对接资料_V2.2.2.zip"),
        (PKG_AG, OUT / "杭州市质科院_Agent对接资料_V2.2.2.zip"),
        (PKG_BE, OUT / "杭州市质科院_数据后端_V2.2.2.zip"),
    ]
    for src, dst in zips:
        if dst.exists():
            dst.unlink()
        n, size = zip_dir(src, dst)
        print(f"{dst.name}: {n} 个文件, {size} 字节")

    total_dir = OUT / "杭州市质科院_数据后端交付_总包_V2.2.2"
    if total_dir.exists():
        shutil.rmtree(total_dir)
    total_dir.mkdir(parents=True)
    shutil.copytree(PKG_FE, total_dir / "01_前端组对接资料")
    shutil.copytree(PKG_AG, total_dir / "02_Agent组对接资料")
    shutil.copytree(PKG_BE, total_dir / "03_数据后端完整交付包_孙佳庆_V2.2.2")

    root_note = OUT / "00_V2.2.2交付说明_先看我.md"
    root_note.write_text(f"""# 00 V2.2.2 交付说明（先看我）

- 三个压缩包（解压后即用）：
  1. `杭州市质科院_前端对接资料_V2.2.2.zip` —— 给**前端组**（文档/OpenAPI/Postman）。
  2. `杭州市质科院_Agent对接资料_V2.2.2.zip` —— 给**Agent组**（工具定义/调用示例/业务规则）。
  3. `杭州市质科院_数据后端_V2.2.2.zip` —— **完整后端包**（源码/迁移/脚本/测试/文档/证书原件归档）。
- 本目录 `杭州市质科院_数据后端交付_总包_V2.2.2/` 为未压缩版三包合集（验证用）。
- 启动（一键，含 HTTP 健康检查）：
  - `teammate_setup.bat` 首次安装（真实库 stdmaterial，本机 127.0.0.1:8000）；
  - `start.bat` 后续启动（真实库，本机 8000）；
  - `start_demo.bat` 演示环境（stdmaterial_demo，本机 8002，强制鉴权）；
  - `start_lan.bat` 团队联调（0.0.0.0:8002，强制鉴权 + 独立演示库）。
- 升级顺序由一键脚本自动完成：`migrate.py → ensure_v22.py（导入+修复+质量摘要）`，幂等、标记后跳过。
- 校验：`SHA256SUMS_V2.2.2.txt`。
- 测试：`python -m pytest tests -q`（54+ 项，独立测试库，需设置 STD_DB_PASSWORD）。
- 证书原件仅限团队内部与比赛使用（含单位联系电话，不得外传）；前端/Agent 对接包不含原件。
- 关键文档：docs/V2.2.2最终验收报告.md、docs/一键部署操作指南.md、docs/团队局域网联调指南.md。
- 构建时间：{datetime.now().isoformat(timespec='seconds')}　后端负责人：孙佳庆
""", encoding="utf-8")

    total_zip = OUT / "杭州市质科院_数据后端交付_总包_V2.2.2.zip"
    if total_zip.exists():
        total_zip.unlink()
    n, size = zip_dir(total_dir, total_zip)
    print(f"{total_zip.name}: {n} 个文件, {size} 字节")

    # 仅 V2.2.2 的校验文件
    lines = ["# SHA256SUMS（V2.2.2 交付）",
             f"# 生成时间：{datetime.now().isoformat(timespec='seconds')}", ""]
    for p in sorted(OUT.glob("*V2.2.2*.zip")):
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        lines.append(f"{h}  {p.name}")
    (OUT / "SHA256SUMS_V2.2.2.txt").write_text("\n".join(lines), encoding="utf-8")
    print("SHA256SUMS_V2.2.2.txt 已生成")


if __name__ == "__main__":
    main()
