# -*- coding: utf-8 -*-
"""接口冒烟测试（演示配置：未开启鉴权，本地演示身份）"""
import os
import sys
from pathlib import Path

os.environ.setdefault("STD_ENV", "test")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)

checks = [
    ("GET", "/api/health", None),
    ("GET", "/api/materials", None),
    ("GET", "/api/stock", None),
    ("GET", "/api/batches?keyword=250630", None),
    ("GET", "/api/batches/35/values", None),
    ("GET", "/api/certificates?limit=3", None),
    ("GET", "/api/projects", None),
    ("GET", "/api/projects/1/task-brief", None),
    ("GET", "/api/devices/1/task-brief", None),
    ("GET", "/api/alerts/expiry", None),
    ("GET", "/api/alerts/summary", None),
    ("GET", "/api/purchase/suggestions", None),
    ("GET", "/api/stats/overview", None),
    ("GET", "/api/audit/logs?limit=5", None),
    ("GET", "/api/materials/9", None),
    ("GET", "/api/batches/35/trace", None),    ("GET", "/api/containers", None),
]

fails = 0
for method, path, body in checks:
    r = client.request(method, path, json=body)
    ok = r.status_code < 400
    print(f"[{'OK' if ok else 'FAIL'}] {r.status_code} {method} {path}")
    if not ok:
        fails += 1
        print("    ", r.text[:300])

# 证书原件下载（种子证书）
r = client.get("/api/certificates/1/file")
print(f"[{'OK' if r.status_code == 200 else 'FAIL'}] {r.status_code} GET /api/certificates/1/file "
      f"content-type={r.headers.get('content-type')}")
if r.status_code != 200:
    fails += 1

print("fails =", fails)
sys.exit(1 if fails else 0)
