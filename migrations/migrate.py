# -*- coding: utf-8 -*-
"""数据库增量迁移执行器（版本管理，避免重复执行）

用法（项目根目录）：
    python migrations/migrate.py

说明：
- 依次执行 migrations/*.sql（按文件名排序），每个文件只执行一次，
  执行记录写入 schema_migrations 表（含 SHA256 校验和）；
- 已执行过的迁移再次运行会被跳过；已执行但内容被改动会报错拒绝执行
  （避免同一版本号对应不同内容造成状态混乱）；
- 迁移失败时打印明确中文错误并以非零码退出；
- 数据库连接参数读环境变量 STD_DB_HOST/PORT/USER/PASSWORD/NAME（与后端一致）。
"""
import hashlib
import os
import sys
from datetime import datetime
from pathlib import Path

import pymysql

BASE = Path(__file__).resolve().parent

try:
    from dotenv import load_dotenv

    for _cand in (BASE.parent / ".env", BASE.parent / ".env.local"):
        if _cand.exists():
            load_dotenv(_cand)
            break
except ImportError:
    pass

DB_HOST = os.getenv("STD_DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("STD_DB_PORT", "3306"))
DB_USER = os.getenv("STD_DB_USER", "root")
DB_PASSWORD = os.getenv("STD_DB_PASSWORD", "")
DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")


def _conn() -> pymysql.Connection:
    try:
        return pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER,
                               password=DB_PASSWORD, database=DB_NAME,
                               charset="utf8mb4", autocommit=True)
    except Exception as e:
        print(f"[失败] 无法连接数据库 {DB_HOST}:{DB_PORT}/{DB_NAME}：{e}")
        print("      请检查 MySQL 是否启动、STD_DB_* 环境变量是否正确。")
        sys.exit(1)


def _strip_leading_comments(stmt: str) -> str:
    lines = stmt.splitlines()
    while lines and lines[0].strip().startswith("--"):
        lines.pop(0)
    return "\n".join(lines).strip()


def split_statements(sql: str) -> list[str]:
    """按 DELIMITER 指令切分 SQL 语句（支持存储过程体）。"""
    statements: list[str] = []
    delim = ";"
    buf: list[str] = []
    for raw_line in sql.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if stripped.upper().startswith("DELIMITER"):
            parts = stripped.split()
            if len(parts) >= 2:
                if buf:
                    statements.append(_strip_leading_comments("\n".join(buf)))
                    buf = []
                delim = parts[1]
            continue
        if delim in line:
            head, _, tail = line.partition(delim)
            buf.append(head)
            statements.append(_strip_leading_comments("\n".join(buf)))
            buf = [tail] if tail.strip() else []
        else:
            buf.append(line)
    if "".join(buf).strip():
        statements.append(_strip_leading_comments("\n".join(buf)))
    return [s for s in statements if s]


def ensure_version_table(conn: pymysql.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """CREATE TABLE IF NOT EXISTS schema_migrations (
                   id INT UNSIGNED NOT NULL AUTO_INCREMENT,
                   version VARCHAR(64) NOT NULL,
                   name VARCHAR(255) DEFAULT NULL,
                   checksum VARCHAR(64) DEFAULT NULL,
                   applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                   PRIMARY KEY (id),
                   UNIQUE KEY uk_migration_version (version)
               ) ENGINE=InnoDB COMMENT='数据库迁移版本表'"""
        )


def main() -> int:
    print("== 数据库增量迁移开始 ==")
    conn = _conn()
    ensure_version_table(conn)
    files = sorted(BASE.glob("*.sql"))
    if not files:
        print("[提示] migrations/ 下没有迁移文件，无需升级。")
        return 0
    ran = skipped = 0
    for path in files:
        version = path.stem
        sql = path.read_text(encoding="utf-8")
        checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()
        with conn.cursor() as cur:
            cur.execute("SELECT checksum FROM schema_migrations WHERE version=%s", (version,))
            row = cur.fetchone()
        if row:
            if row[0] == checksum:
                print(f"[跳过] {path.name} 已执行过，无需重复执行")
                skipped += 1
                continue
            print(f"[失败] 迁移 {path.name} 已执行过但文件内容被修改（原校验 {row[0][:12]}…，现校验 {checksum[:12]}…）。")
            print("      请不要修改已发布的迁移文件；如需变更请新增版本号更高的迁移文件。")
            return 1
        print(f"[执行] {path.name} ...")
        try:
            with conn.cursor() as cur:
                for i, stmt in enumerate(split_statements(sql), 1):
                    if not stmt.strip():
                        continue
                    if stmt.strip().upper().startswith("USE "):
                        # pymysql 连接已选中目标库；跳过 USE 语句，防止误切到其它库
                        continue
                    cur.execute(stmt)
        except Exception as e:
            print(f"[失败] 执行 {path.name} 第 {i} 条语句出错：{e}")
            print(f"      语句开头：{stmt[:160]}")
            print("      请把以上报错截图发给后端负责人；数据库可恢复至迁移前备份。")
            return 1
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO schema_migrations (version, name, checksum, applied_at) VALUES (%s,%s,%s,%s)",
                (version, path.name, checksum, datetime.now()),
            )
        print(f"[完成] {path.name}")
        ran += 1
    print(f"== 迁移结束：新执行 {ran} 个，跳过 {skipped} 个 ==")
    return 0


if __name__ == "__main__":
    sys.exit(main())
