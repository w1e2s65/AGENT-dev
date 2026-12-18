# -*- coding: utf-8 -*-
"""应用 schema.sql（跳过 USE / CREATE DATABASE，目标库由 STD_DB_NAME 指定）。

供一键脚本在“已创建好目标库”后调用，避免 schema.sql 内置 `USE stdmaterial` 误切到其它库。
用法：python scripts/apply_schema.py
"""
import os
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

import pymysql  # noqa: E402

from migrations.migrate import split_statements  # noqa: E402

DB_NAME = os.getenv("STD_DB_NAME", "stdmaterial")
DB_HOST = os.getenv("STD_DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("STD_DB_PORT", "3306"))
DB_USER = os.getenv("STD_DB_USER", "root")
DB_PASSWORD = os.getenv("STD_DB_PASSWORD", "")


def main() -> int:
    sql = (PROJ / "schema.sql").read_text(encoding="utf-8")
    try:
        conn = pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER,
                               password=DB_PASSWORD, database=DB_NAME,
                               charset="utf8mb4", autocommit=True)
    except Exception as e:
        print(f"[失败] 无法连接数据库 {DB_HOST}:{DB_PORT}/{DB_NAME}：{e}")
        return 1
    try:
        with conn.cursor() as cur:
            for stmt in split_statements(sql):
                s = stmt.strip()
                if not s or s.upper().startswith("USE ") or s.upper().startswith("CREATE DATABASE"):
                    continue
                cur.execute(stmt)
    except Exception as e:
        print(f"[失败] 建库建表出错：{e}")
        return 1
    finally:
        conn.close()
    print(f"[完成] 已在 {DB_NAME} 应用 schema.sql（20 张业务表 + 版本表）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
