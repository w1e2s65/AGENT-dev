# -*- coding: utf-8 -*-
"""从前端交付的 openapi.json 生成逐接口参考文档（保证与源码一致，不编造字段）。"""
import json
import sys
from pathlib import Path

OPENAPI = Path(sys.argv[1])
OUT = Path(sys.argv[2])
spec = json.loads(OPENAPI.read_text(encoding="utf-8"))
schemas = spec.get("components", {}).get("schemas", {})

BODY_EXAMPLES = {
    "/api/auth/login": {"username": "xiaowang", "password": "op123"},
    "/api/materials": {"code": "GBW(E) 130103", "name": "无水乙醇中甲基对硫磷",
                       "standard_value": "10.3", "value_unit": "ng/µL",
                       "verification_status": "certificate_verified", "data_source": "manual"},
    "/api/batches": {"material_id": 1, "batch_no": "2506", "certification_date": "2025-04-04",
                     "expiry_date": "2027-04-03", "verification_status": "certificate_verified"},
    "/api/stock/in": {"batch_id": 1, "quantity": 3, "handled_by": "王小明",
                      "purpose": "采购到货", "request_id": "uuid-示例"},
    "/api/stock/out": {"batch_id": 1, "quantity": 1, "handled_by": "王小明",
                       "purpose": "检定领用", "task": "某公司气相色谱仪检定", "request_id": "uuid-示例"},
    "/api/stock/consume": {"container_id": 1, "quantity": "5", "purpose": "检定使用",
                           "task": "某公司液相色谱仪检定", "request_id": "uuid-示例"},
    "/api/stock/check": {"batch_id": 1, "counted_quantity": 10, "min_quantity": 2, "reason": "实际盘点"},
    "/api/stock/scrap": {"batch_id": 1, "quantity": 1, "reason": "破损报废"},
    "/api/stock/adjust": {"batch_id": 1, "new_quantity": 9, "reason": "盘点差异调整"},
    "/api/stock/convert-to-containers": {"batch_id": 1, "reason": "整瓶转容器",
                                         "capacity_per_container": "100", "quantity_unit": "mL"},
    "/api/containers": {"batch_id": 20, "container_code": "C-001", "initial_quantity": "100",
                        "quantity_unit": "mL", "status": 1},
    "/api/containers/{container_id}/open": {"reason": "检定开瓶", "opened_shelf_life_days": 30},
    "/api/projects": {"code": "JJG 700-2016", "name": "气相色谱仪检定",
                      "verification_status": "verified"},
    "/api/projects/{project_id}/materials": {"material_id": 1, "requirement_type": "required",
                                             "expected_usage": "1", "usage_unit": "瓶",
                                             "verification_status": "confirmed"},
    "/api/projects/{project_id}/devices": {"device_id": 1, "relation_role": "measurement_standard",
                                           "requirement_type": "required",
                                           "verification_status": "confirmed"},
    "/api/devices": {"name": "气相色谱仪检定装置", "device_type": "measurement_standard",
                     "metrology_code": "46116907"},
    "/api/certificates/{certificate_id}/extraction": {
        "material": {"code": "GBW(E) 130406", "name": "甲醇中胆固醇溶液标准物质",
                     "producer": "中国计量科学研究院", "category": "国家二级"},
        "batch": {"batch_no": "250630", "certification_date": "2025-06-30", "expiry_date": "2027-06-29"},
        "certificate": {"cert_version": "2.0"},
        "values": [{"standard_value": "5.00", "value_unit": "µg/mL",
                    "uncertainty": "5", "coverage_factor": "k=2"}],
        "meta": {"pack_spec": "2mL/瓶", "storage_condition": "冷藏、避光"},
    },
}

TAG_ORDER = ["系统", "登录", "用户管理", "标准物质", "批次", "库存", "容器", "证书档案",
             "检定项目", "仪器", "预警", "采购建议", "统计", "审计"]


def schema_ref(ref: str) -> str:
    return ref.rsplit("/", 1)[-1]


def render_schema_fields(name: str, depth: int = 0) -> list[str]:
    """渲染 schema 字段表（含 $ref 一层展开）。"""
    lines: list[str] = []
    s = schemas.get(name)
    if not s:
        return lines
    props = s.get("properties", {})
    req = set(s.get("required", []))
    for field, ps in props.items():
        if "$ref" in ps:
            lines.append(f"| {field} | object | {'是' if field in req else '否'} | "
                         f"结构见 {schema_ref(ps['$ref'])} | {ps.get('description', '') or ''} |")
            continue
        t = ps.get("type", "object")
        if t == "array":
            items = ps.get("items", {})
            t = "array"
            if "$ref" in items:
                t = f"array[{schema_ref(items['$ref'])}]"
        elif t == "object":
            t = "object(任意键值)"
        fmt = ""
        if ps.get("anyOf"):
            t = "number/string"
        lines.append(f"| {field} | {t} | {'是' if field in req else '否'} | "
                     f"{ps.get('description', '') or ''} | {ps.get('default', '') or ''} |")
    return lines


def gen(paths: dict) -> str:
    out: list[str] = []
    groups: dict[str, list] = {}
    for path, ops in paths.items():
        for method, op in ops.items():
            if method not in ("get", "post", "put", "delete"):
                continue
            tag = (op.get("tags") or ["其他"])[0]
            groups.setdefault(tag, []).append((path, method, op))
    for tag in TAG_ORDER:
        if tag in groups:
            out.append(f"\n## {tag}\n")
            for path, method, op in groups.pop(tag):
                out.extend(render_interface(path, method, op))
    for tag, items in groups.items():
        out.append(f"\n## {tag}\n")
        for path, method, op in items:
            out.extend(render_interface(path, method, op))
    return "\n".join(out)


def render_interface(path: str, method: str, op: dict) -> list[str]:
    L: list[str] = []
    L.append(f"### {op.get('summary', path)}\n")
    L.append(f"- **接口名称**：{op.get('summary', '')}")
    L.append(f"- **接口用途**：{op.get('description', '') or '—'}")
    L.append(f"- **方法/路径**：`{method.upper()} {path}`")
    L.append("- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）")
    L.append("- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）")
    # 参数
    params = [p for p in op.get("parameters", []) if p["in"] in ("path", "query")]
    if params:
        L.append("")
        L.append("| 参数 | 位置 | 类型 | 必填 | 说明 |")
        L.append("|---|---|---|---|---|")
        for p in params:
            sch = p.get("schema", {})
            t = sch.get("type", "string")
            if "default" in sch:
                t += f"（默认 {sch['default']}）"
            L.append(f"| {p['name']} | {p['in']} | {t} | "
                     f"{'是' if p.get('required') else '否'} | {p.get('description', '')} |")
    # Body
    if "requestBody" in op:
        content = op["requestBody"]["content"]
        for ctype, cs in content.items():
            sch = cs.get("schema", {})
            if "$ref" in sch:
                sname = schema_ref(sch["$ref"])
                L.append("")
                L.append(f"**Body 参数（`{sname}`，Content-Type: {ctype}）**：")
                L.append("")
                L.append("| 字段 | 类型 | 必填 | 含义 | 默认/取值 |")
                L.append("|---|---|---|---|---|")
                L.extend(render_schema_fields(sname))
            ex = BODY_EXAMPLES.get(path)
            if ex:
                L.append("")
                L.append("**请求示例**：")
                L.append("```json")
                L.append(json.dumps(ex, ensure_ascii=False, indent=2))
                L.append("```")
    # 响应
    resp = op.get("responses", {})
    codes = [c for c in resp if c in ("200", "201")] + [c for c in resp if c not in ("200", "201")]
    for code in codes:
        r = resp[code]
        desc = r.get("description", "")
        content = r.get("content", {})
        sname = None
        for ctype, cs in content.items():
            sch = cs.get("schema", {})
            if "$ref" in sch:
                sname = schema_ref(sch["$ref"])
        L.append(f"- **响应 {code}**：{desc}" + (f"（结构 {sname}）" if sname else ""))
    L.append("")
    return L


doc = f"""# 前端 API 详细文档（V2.1，由真实 OpenAPI 生成）

> 生成方式：从当前 FastAPI 实例导出的 `openapi.json` 自动生成，接口/字段/参数与源码一致。
> 通用约定（鉴权/幂等/枚举）见 `00_前端必读.md` 与 `04_前端字段字典.md`。
> 每个接口的字段“必填”以 Pydantic 校验为准；`request_id` 规范见必读文档。

{gen(spec['paths'])}
"""
OUT.write_text(doc, encoding="utf-8")
print("已生成：", OUT)
