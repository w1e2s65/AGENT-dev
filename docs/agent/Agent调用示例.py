# -*- coding: utf-8 -*-
"""Agent 调用示例（V2.1，可直接运行；Python + requests）

用法：
    pip install requests
    python Agent调用示例.py
环境变量：API_BASE_URL（默认演示环境 http://127.0.0.1:8002）
演示账号：xiaowang/op123（见 07_比赛演示数据说明.md）
"""
import json
import os
import uuid

import requests

BASE = os.getenv("API_BASE_URL", "http://127.0.0.1:8002")
USERNAME = os.getenv("API_USER", "xiaowang")
PASSWORD = os.getenv("API_PASSWORD", "op123")


class StdClient:
    """最小后端客户端：登录、请求头、幂等重试。"""

    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.token = ""

    def login(self, username: str, password: str) -> dict:
        r = requests.post(f"{self.base}/api/auth/login",
                          json={"username": username, "password": password}, timeout=15)
        r.raise_for_status()
        data = r.json()
        self.token = data["token"]
        return data

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def get(self, path: str, **params) -> dict:
        r = requests.get(f"{self.base}{path}", params=params,
                         headers=self._headers(), timeout=15)
        r.raise_for_status()
        return r.json()

    def post(self, path: str, body: dict | None = None, retry_request_id: str | None = None) -> dict:
        """写接口：新操作用 body 里的 request_id；重试复用 retry_request_id。"""
        body = dict(body or {})
        if retry_request_id:
            body["request_id"] = retry_request_id
        r = requests.post(f"{self.base}{path}", json=body, headers=self._headers(), timeout=30)
        if r.status_code in (200, 201):
            data = r.json()
            if data.get("duplicate"):
                print("  [幂等] 重复请求，未重复生效，返回原始结果")
            return data
        raise RuntimeError(f"{r.status_code}: {r.json().get('detail')}")


def main() -> None:
    c = StdClient(BASE)
    me = c.login(USERNAME, PASSWORD)
    print("登录成功：", me["username"], me["role_name"])

    # 1. 查询物质
    mats = c.get("/api/materials", keyword="130103")
    print("search_materials:", [(m["id"], m["code"], m["name"]) for m in mats])

    # 2. 库存
    stock = c.get("/api/stock", keyword="130103")
    print("get_stock:", [(s["batch_id"], s["quantity"], s["quantity_status"]) for s in stock])

    # 3. 项目任务一查（只读，多次调用无副作用）
    brief = c.get("/api/projects/1/task-brief", planned_date="2026-12-20", task_quantity=1)
    print("task_ready:", brief["task_ready"], "| summary:", brief["summary"][:60], "…")
    if brief["materials"]:
        m = brief["materials"][0]
        print("  首个物质:", m["material_code"], m["status"],
              "需", m["required_quantity"], "有", m["available_quantity"],
              "推荐批次", m["recommended_batch_id"])

    # 4. 领用（幂等：新操作生成 UUID；重试复用同一个）
    rid = str(uuid.uuid4())
    body = {"batch_id": 1, "quantity": 1, "task": "示例-某公司气相色谱仪检定",
            "purpose": "Agent 示例领用", "request_id": rid}
    try:
        r1 = c.post("/api/stock/out", body)
        print("stock_out:", r1["ok"], "剩余", r1["quantity_after"])
        r2 = c.post("/api/stock/out", body, retry_request_id=rid)  # 模拟网络重试
        print("重试结果 duplicate =", r2["duplicate"])
    except RuntimeError as e:
        print("领用被业务校验拒绝（示例环境批次1可能已被使用过）：", e)

    # 5. 容器余量扣减（字符串传高精度）
    rid2 = str(uuid.uuid4())
    try:
        r = c.post("/api/stock/consume",
                   {"container_id": 1, "quantity": "5", "request_id": rid2,
                    "purpose": "Agent 示例使用 5mL"})
        print("stock_consume:", "剩余", r["quantity_after"], r["quantity_unit"])
    except RuntimeError as e:
        print("容器扣减被拒（示例容器可能已用尽/未开瓶）：", e)

    # 6. 预警与采购（只读）
    alerts = c.get("/api/alerts/overview")
    print("alert_overview: open_count =", alerts["summary"]["open_count"])
    sug = c.get("/api/purchase/suggestions", window_days=180, lead_days=90,
                safety_days=30, material_id=1)
    if sug:
        s = sug[0]
        print("purchase:", s["material_code"], s["data_status"],
              "日均", s["daily_avg"], "建议", s["suggested_qty"])
        print("  reason:", s["reason"][:80], "…")


if __name__ == "__main__":
    main()


# ---- V2.2 新增：组分与溯源示例 ----
def demo_v22(c: StdClient):
    # 多组分物质
    comp = c.get("/api/materials/5/components")
    print("082064 组分（现行）：",
          [(x["component"], x["standard_value"], x["value_unit"])
           for x in comp["current_certificate_components"]])
    print("082064 组分（历史）：",
          [(x["component"], x["standard_value"], x["value_unit"])
           for x in comp["historical_certificate_components"]])
    # 批次溯源（130066/22052 的 40 条定值，含页码/表格/提取方式）
    trace = c.get("/api/batches/29/traceability")
    v0 = trace["values"][0]
    print("22052 首条定值溯源：", v0["wavelength"], v0["temperature"],
          v0["condition_note"], v0["source_table"], v0["extraction_method"])
    # 证书完整性
    integ = c.get("/api/certificates/44/integrity")
    print("250630 证书完整性：", integ["status"], integ["size"], integ["sha_match"])
