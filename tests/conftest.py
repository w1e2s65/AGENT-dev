# -*- coding: utf-8 -*-
"""pytest 公共夹具：独立测试数据库（绝不触碰真实业务库 stdmaterial）

- 测试库：stdmaterial_test（每次测试重建）
- 升级/导入测试库：stdmaterial_test_legacy（单独管理）
- 测试环境：STD_ENV=test、鉴权开启（用测试密钥）、日期可控（monkeypatch app.clock._TEST_DATE）
"""
import os
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

os.environ["STD_ENV"] = "test"
os.environ["STD_AUTH_ENABLED"] = "1"
os.environ["STD_AUTH_SECRET"] = "test-secret-0123456789abcdef0123456789abcdef"
os.environ["STD_DB_NAME"] = "stdmaterial_test"
os.environ.setdefault("STD_DB_PASSWORD", "")
os.environ.setdefault("STD_DB_HOST", "127.0.0.1")
os.environ.setdefault("STD_DB_USER", "root")

import pymysql  # noqa: E402
import pytest  # noqa: E402

from app.auth import hash_password  # noqa: E402
from app.database import SessionLocal, engine  # noqa: E402

TEST_DB = "stdmaterial_test"
LEGACY_DB = "stdmaterial_test_legacy"


def _admin_conn():
    return pymysql.connect(
        host=os.environ["STD_DB_HOST"], port=int(os.environ.get("STD_DB_PORT", "3306")),
        user=os.environ["STD_DB_USER"], password=os.environ["STD_DB_PASSWORD"],
        charset="utf8mb4", autocommit=True,
    )


def run_sql_file(db_name: str, sql: str, charset: str = "utf8mb4") -> None:
    from migrations.migrate import split_statements
    conn = _admin_conn()
    try:
        conn.select_db(db_name)
        with conn.cursor() as cur:
            for stmt in split_statements(sql):
                s = stmt.strip()
                if not s or s.upper().startswith("USE "):
                    # 跳过 USE 语句：连接已选中目标库，防止误切到真实业务库
                    continue
                cur.execute(stmt)
    finally:
        conn.close()


def reset_db(db_name: str = TEST_DB, with_schema: bool = True) -> None:
    conn = _admin_conn()
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{db_name}`")
        cur.execute(f"CREATE DATABASE `{db_name}` DEFAULT CHARACTER SET utf8mb4 DEFAULT COLLATE utf8mb4_unicode_ci")
    conn.close()
    if with_schema:
        run_sql_file(db_name, (PROJ / "schema.sql").read_text(encoding="utf-8"))


def seed_users() -> None:
    from app.models import User
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            db.add_all([
                User(username="admin", password_hash=hash_password("admin123"), salt=None,
                     real_name="系统管理员", role=1, status=1),
                User(username="xiaowang", password_hash=hash_password("op123"), salt=None,
                     real_name="王小明", role=2, status=1),
                User(username="guest", password_hash=hash_password("view123"), salt=None,
                     real_name="查询账号", role=3, status=1),
            ])
            db.commit()
    finally:
        db.close()


@pytest.fixture(scope="session", autouse=True)
def _session_setup():
    reset_db(TEST_DB)
    yield


@pytest.fixture(autouse=True)
def clean_db():
    """每个测试用全新数据库，防止相互污染"""
    reset_db(TEST_DB)
    seed_users()
    yield


@pytest.fixture()
def client(clean_db):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c


def login(client, username: str, password: str) -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin(client):
    return login(client, "admin", "admin123")


@pytest.fixture()
def operator(client):
    return login(client, "xiaowang", "op123")


@pytest.fixture()
def viewer(client):
    return login(client, "guest", "view123")


@pytest.fixture()
def ah(admin):
    return auth_headers(admin["token"])


@pytest.fixture()
def oh(operator):
    return auth_headers(operator["token"])


@pytest.fixture()
def vh(viewer):
    return auth_headers(viewer["token"])


def make_material(client, headers, code: str, name: str = "测试标准物质",
                  expiry: str = "2030-01-01", verification: str = "verified",
                  standard_value: str | None = "1.0", value_unit: str = "ng/µL") -> int:
    r = client.post("/api/materials", json={
        "code": code, "name": name, "verification_status": verification,
        "data_source": "test", "standard_value": standard_value,
        "value_unit": value_unit,
    }, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def make_batch(client, headers, material_id: int, batch_no: str,
               expiry: str = "2030-01-01", certification_date: str = "2025-01-01",
               verification: str = "verified") -> int:
    r = client.post("/api/batches", json={
        "material_id": material_id, "batch_no": batch_no,
        "certification_date": certification_date, "expiry_date": expiry,
        "verification_status": verification, "data_source": "test",
    }, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def confirm_stock(client, headers, batch_id: int, qty: int = 10, min_qty: int = 0):
    r = client.post("/api/stock/check", json={
        "batch_id": batch_id, "counted_quantity": qty, "min_quantity": min_qty,
        "reason": "测试盘点确认",
    }, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def make_usable_batch(client, headers, code: str, batch_no: str, qty: int = 10,
                      name: str = "测试标准物质", expiry: str = "2030-01-01",
                      min_qty: int = 0):
    mid = make_material(client, headers, code, name, expiry)
    bid = make_batch(client, headers, mid, batch_no, expiry)
    confirm_stock(client, headers, bid, qty, min_qty)
    return mid, bid
