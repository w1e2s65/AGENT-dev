# -*- coding: utf-8 -*-
"""V2.2.2 部署稳定性回归：健康检查脚本 / 鉴权与环境隔离 / 路径无依赖 / 接口一致性。"""
import http.server
import json
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from conftest import PROJ, auth_headers

sys.path.insert(0, str(PROJ / "scripts"))
import wait_for_backend  # noqa: E402


class _Handler(http.server.BaseHTTPRequestHandler):
    payload = {"service": "stdmaterial-backend", "database": "ok",
               "env": "development", "version": "2.2.2", "status": "ok"}
    status_code = 200

    def do_GET(self):
        body = json.dumps(self.payload).encode("utf-8")
        self.send_response(self.status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture()
def test_server():
    # 每次复位类属性，避免用例间污染
    _Handler.payload = {"service": "stdmaterial-backend", "database": "ok",
                        "env": "development", "version": "2.2.2", "status": "ok"}
    _Handler.status_code = 200
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{port}/api/health", _Handler
    srv.shutdown()
    srv.server_close()
    _Handler.payload = {"service": "stdmaterial-backend", "database": "ok",
                        "env": "development", "version": "2.2.2", "status": "ok"}


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


# ---------------- 健康检查脚本 ----------------
def test_wait_health_ok(test_server):
    url, _ = test_server
    assert wait_for_backend.check_health(url, "stdmaterial-backend", "development", 5, 1, False) == 0


def test_wait_health_wrong_service(test_server):
    url, handler = test_server
    handler.payload = {"service": "other-app", "database": "ok", "env": "development"}
    assert wait_for_backend.check_health(url, "stdmaterial-backend", None, 5, 1, False) == 2


def test_wait_health_db_unavailable(test_server):
    url, handler = test_server
    handler.payload = {"service": "stdmaterial-backend", "database": "unavailable",
                       "env": "development"}
    assert wait_for_backend.check_health(url, "stdmaterial-backend", None, 5, 1, False) == 2


def test_wait_health_env_mismatch(test_server):
    url, handler = test_server
    handler.payload = {"service": "stdmaterial-backend", "database": "ok", "env": "production"}
    assert wait_for_backend.check_health(url, "stdmaterial-backend", "development", 5, 1, False) == 2


def test_wait_health_check_only_running(test_server):
    url, _ = test_server
    assert wait_for_backend.check_health(url, "stdmaterial-backend", "development", 5, 1, True) == 0


def test_wait_health_check_only_not_running():
    url = f"http://127.0.0.1:{_free_port()}/api/health"
    assert wait_for_backend.check_health(url, "stdmaterial-backend", None, 3, 1, True) == 3


def test_wait_health_timeout():
    url = f"http://127.0.0.1:{_free_port()}/api/health"
    assert wait_for_backend.check_health(url, "stdmaterial-backend", None, 2, 1, False) == 1


def test_wait_health_noninteractive_no_stdin(test_server):
    """管道/重定向下运行健康检查脚本不因标准输入失败"""
    url, _ = test_server
    r = subprocess.run(
        [sys.executable, str(PROJ / "scripts" / "wait_for_backend.py"), url,
         "--expect-service", "stdmaterial-backend", "--expect-env", "development", "--check-only"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr


def test_wait_health_space_chinese_dir(test_server, tmp_path):
    """中文+空格目录下健康检查脚本可运行"""
    url, _ = test_server
    d = tmp_path / "中文 目录 测试"
    d.mkdir()
    shutil = __import__("shutil")
    shutil.copy(PROJ / "scripts" / "wait_for_backend.py", d / "wait_for_backend.py")
    r = subprocess.run([sys.executable, str(d / "wait_for_backend.py"), url,
                        "--expect-service", "stdmaterial-backend",
                        "--expect-env", "development", "--check-only"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr


# ---------------- 鉴权与环境隔离 ----------------
def _run_py(env: dict, code: str) -> subprocess.CompletedProcess:
    e = dict(os.environ)
    e.update(env)
    e["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run([sys.executable, "-c", code], env=e, cwd=str(PROJ),
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_config_production_missing_secret_reject():
    r = _run_py({"STD_ENV": "production", "STD_AUTH_ENABLED": "1", "STD_AUTH_SECRET": "",
                 "STD_DB_PASSWORD": "x"},
                "try:\n import app.config\n print('NO-ERROR')\nexcept RuntimeError as e:\n print('REJECT:', e)")
    assert "STD_AUTH_SECRET" in r.stdout and "NO-ERROR" not in r.stdout


def test_config_lan_requires_auth():
    r = _run_py({"STD_ENV": "lan", "STD_AUTH_ENABLED": "0", "STD_BIND_HOST": "0.0.0.0"},
                "from app.config import settings; print(settings.validate())")
    assert "启用鉴权" in r.stdout


def test_config_no_auth_forbid_public_bind():
    r = _run_py({"STD_ENV": "development", "STD_AUTH_ENABLED": "0", "STD_BIND_HOST": "0.0.0.0"},
                "from app.config import settings; print(settings.validate())")
    assert "0.0.0.0" in r.stdout and "鉴权" in r.stdout


def test_config_production_forbid_demo_db():
    r = _run_py({"STD_ENV": "production", "STD_AUTH_ENABLED": "1", "STD_AUTH_SECRET": "s" * 32,
                 "STD_DB_PASSWORD": "x", "STD_DB_NAME": "stdmaterial_demo"},
                "from app.config import settings; print(settings.validate())")
    assert "演示数据库" in r.stdout


def test_demo_data_not_pollute_real_db():
    # 真实库名（不含 demo）即使误设 STD_INCLUDE_DEMO_DATA=1 也绝不纳入演示数据
    r = _run_py({"STD_DB_NAME": "stdmaterial", "STD_INCLUDE_DEMO_DATA": "1"},
                "from app.demo import include_demo_data; print(include_demo_data())")
    assert r.stdout.strip() == "False", r.stdout + r.stderr
    # 演示库名（含 demo）自动纳入
    r2 = _run_py({"STD_DB_NAME": "stdmaterial_demo"},
                 "from app.demo import include_demo_data; print(include_demo_data())")
    assert r2.stdout.strip() == "True", r2.stdout + r2.stderr


# ---------------- 路径无依赖 ----------------
def test_import_no_desktop_dependency():
    r = _run_py({"STD_REAL_DATA_DIR": "Z:\\不存在的个人目录\\abc"},
                "from scripts import import_real_data; import pathlib; "
                "print(import_real_data.SRC); "
                "assert 'attachments' in str(import_real_data.SRC) or import_real_data.SRC.exists()")
    assert r.returncode == 0, r.stderr


def test_attachments_archive_present():
    arch = PROJ / "attachments" / "市质科院数据"
    assert arch.exists()
    pdfs = [p for p in arch.rglob("*") if p.is_file() and p.read_bytes()[:5] == b"%PDF-"]
    # 35 份原件（含 1 份 250630 异常扩展名 .pdf，不含 .pdf 后缀），按 PDF 文件头识别
    assert len(pdfs) >= 35, f"附件归档不完整：仅 {len(pdfs)} 份 PDF"


# ---------------- 接口一致性 / Swagger ----------------
def test_swagger_and_openapi(client):
    assert client.get("/docs").status_code == 200
    spec = client.get("/openapi.json")
    assert spec.status_code == 200
    assert spec.json()["info"]["version"] == "2.4.0"


def test_agent_tools_match_api(tmp_path):
    """Agent 工具定义与 openapi 路径一致性（由生成器实际生成后校验）"""
    out = tmp_path / "artifacts"
    r = subprocess.run([sys.executable, str(PROJ / "scripts" / "gen_delivery_artifacts.py"),
                        str(out)], cwd=str(PROJ), env=dict(os.environ),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stderr
    tools = json.loads((out / "Agent工具定义.json").read_text(encoding="utf-8"))
    spec = json.loads((out / "openapi.json").read_text(encoding="utf-8"))
    paths = spec["paths"]
    missing = [t["x-backend"]["path"] for t in tools if t["x-backend"]["path"] not in paths]
    assert not missing, f"工具与 API 不一致：{missing}"
    assert len(tools) == 25


def test_health_has_identity(client):
    h = client.get("/api/health").json()
    assert h["service"] == "stdmaterial-backend"
    assert h["database"] == "ok"
    assert h["version"] == "2.4.0"
