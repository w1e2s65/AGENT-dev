# -*- coding: utf-8 -*-
"""独立比赛演示数据库初始化脚本（v2.1）

- 目标库：stdmaterial_demo（与 stdmaterial / stdmaterial_test / stdmaterial_test_legacy 完全隔离）
- 防误操作：只允许在明确指定的演示库名上执行；--reset 仅对演示库生效，
  任何情况下都不会触碰真实业务库。
- 复用真实证书档案与关联关系（从 stdmaterial 复制 material/batch/batch_value/certificate/
  device/device_certificate/device_material/project/project_material/project_device）。
- 模拟业务数据（库存/容器/流水/演示批次/演示设备/校准日期）全部标记 data_source='demo'，
  演示日期以运行当天为基准生成（不篡改真实证书有效期）。
- 幂等：已初始化则跳过；--reset 可重建。

用法：
    python scripts/init_demo.py            # 首次初始化（已初始化则跳过）
    python scripts/init_demo.py --reset    # 重建演示库（只作用于演示库）
"""
import argparse
import os
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

import pymysql  # noqa: E402

DEMO_DB = os.getenv("STD_DEMO_DB_NAME", "stdmaterial_demo")
SOURCE_DB = os.getenv("STD_SOURCE_DB", "stdmaterial")
DB_HOST = os.getenv("STD_DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("STD_DB_PORT", "3306"))
DB_USER = os.getenv("STD_DB_USER", "root")
DB_PASSWORD = os.getenv("STD_DB_PASSWORD", "")
EXTRA_ALLOWED = {x.strip() for x in os.getenv("STD_DEMO_ALLOW_EXTRA", "").split(",") if x.strip()}
ALLOWED_DEMO_DBS = {DEMO_DB} | EXTRA_ALLOWED

# 绑定演示库后再导入 app（app.database 按 STD_DB_NAME 连接）
os.environ["STD_DB_NAME"] = DEMO_DB

from app.auth import hash_password  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import (Batch, Container, Device, Material, Project,  # noqa: E402
                        ProjectDevice, ProjectMaterial, Stock, StockLog,
                        SystemSetting, User)  # noqa: E402
from app.services.alerts import run_alert_check  # noqa: E402

COPY_TABLES = {
    "material": "id,code,name,name_en,cas_no,standard_value,value_unit,rel_uncertainty,"
                "uncertainty_note,category,producer,producer_phone,pack_spec,storage_condition,"
                "usage_note,min_sample_amount,traceability_info,hazard_note,remark,status,"
                "min_stock_quantity,min_stock_unit,purchase_unit,purchase_pack_size,"
                "opened_shelf_life_days,verification_status,data_source,updated_by,created_at,updated_at",
    "batch": "id,material_id,batch_no,certification_date,expiry_date,status,verification_status,"
             "data_source,updated_by,remark,created_at,updated_at",
    "batch_value": "id,batch_id,component,standard_value,value_unit,uncertainty,uncertainty_type,"
                   "uncertainty_unit,coverage_factor,wavelength,temperature,condition_note,source,"
                   "verification_status,value_key,created_at,updated_at",
    "certificate": "id,batch_id,cert_version,cert_no,file_path,original_filename,source_path,"
                   "file_sha256,file_size,mime_type,file_type,issued_by,issued_date,is_current,"
                   "duplicate_of_id,extraction_id,verification_status,data_source,uploaded_by,"
                   "updated_by,remark,created_at,updated_at",
    "device": "id,name,device_type,asset_no,metrology_code,model,manufacturer,serial_no,owner_unit,"
              "location,manager,verify_range,uncertainty,cert_no,cert_valid_from,cert_valid_to,"
              "verification_cycle_months,last_verification_date,next_verification_date,status,"
              "verification_status,data_source,updated_by,remark,created_at,updated_at",
    "device_certificate": "id,device_id,cert_type,cert_no,cert_version,valid_from,valid_to,file_path,"
                          "original_filename,file_sha256,issued_by,issued_date,is_current,source_path,"
                          "data_source,created_at",
    "device_material": "id,device_id,material_id,usage_note,created_at",
    "project": "id,code,name,category,description,standard_code,status,verification_status,"
               "data_source,updated_by,remark,created_at,updated_at",
    "project_material": "id,project_id,material_id,requirement_type,expected_usage,usage_unit,"
                        "concentration_requirement,usage_note,basis,verification_status,created_at,updated_at",
    "project_device": "id,project_id,device_id,relation_role,requirement_type,usage_note,basis,"
                      "verification_status,created_at,updated_at",
}


def _guard(db_name: str) -> None:
    if db_name not in ALLOWED_DEMO_DBS:
        print(f"[拒绝] 演示库防误操作保护：仅允许在 {sorted(ALLOWED_DEMO_DBS)} 上执行，"
              f"当前目标 {db_name} 不在允许列表，已中止（真实业务库不受任何影响）。")
        sys.exit(1)


def _server_conn(db: str | None = None):
    return pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER,
                           password=DB_PASSWORD, database=db, charset="utf8mb4",
                           autocommit=True)


def db_exists(db: str) -> bool:
    conn = _server_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s", (db,))
            return cur.fetchone()[0] > 0
    finally:
        conn.close()


def ensure_database(reset: bool) -> bool:
    """建库/重建；返回 True 表示本次执行了重置（需要初始化数据）。"""
    _guard(DEMO_DB)
    exists = db_exists(DEMO_DB)
    conn = _server_conn()
    try:
        if exists and not reset:
            return False
        if exists and reset:
            print(f"[演示] 重建演示库 {DEMO_DB}（仅演示库，真实库不受影响）...")
            with conn.cursor() as cur:
                cur.execute(f"DROP DATABASE IF EXISTS `{DEMO_DB}`")
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE `{DEMO_DB}` DEFAULT CHARACTER SET utf8mb4 "
                        f"DEFAULT COLLATE utf8mb4_unicode_ci")
    finally:
        conn.close()
    return True


def apply_schema() -> None:
    from migrations.migrate import split_statements
    sql = (PROJ / "schema.sql").read_text(encoding="utf-8")
    conn = _server_conn(DEMO_DB)
    try:
        with conn.cursor() as cur:
            for stmt in split_statements(sql):
                s = stmt.strip()
                if not s or s.upper().startswith("USE "):
                    continue
                cur.execute(stmt)
    finally:
        conn.close()


def copy_archive() -> dict:
    """从真实库复制证书档案与关联关系（只读源库，不修改真实库；显式列名避免列序差异）。"""
    conn = _server_conn()
    counts = {}
    try:
        with conn.cursor() as cur:
            cur.execute("SET FOREIGN_KEY_CHECKS=0")
            for t, cols in COPY_TABLES.items():
                cur.execute(
                    f"INSERT INTO `{DEMO_DB}`.`{t}` ({cols}) SELECT {cols} FROM `{SOURCE_DB}`.`{t}`"
                )
                counts[t] = cur.rowcount
            cur.execute("SET FOREIGN_KEY_CHECKS=1")
    finally:
        conn.close()
    return counts


def _today() -> date:
    return date.today()


def seed_demo() -> dict:
    """写入演示业务数据（全部 data_source='demo'，日期相对今天）。"""
    db = SessionLocal()
    t = _today()
    out = {}

    # ---- 1. 演示账号（仅演示库使用）----
    for username, pwd, real, role in (
            ("admin", "admin123", "演示管理员", 1),
            ("xiaowang", "op123", "演示操作员", 2),
            ("guest", "view123", "演示查询员", 3)):
        u = db.query(User).filter(User.username == username).first()
        if u is None:
            db.add(User(username=username, password_hash=hash_password(pwd), salt=None,
                        real_name=real, role=role, status=1, remark="演示账号（仅演示库）"))
    out["users"] = 3

    def mat(code: str) -> Material:
        return db.query(Material).filter(Material.code == code).one()

    def batch_of(code: str, batch_no: str) -> Batch:
        m = mat(code)
        return db.query(Batch).filter(Batch.material_id == m.id, Batch.batch_no == batch_no).one()

    def set_stock(code: str, batch_no: str, qty: int, min_qty: int = 0):
        b = batch_of(code, batch_no)
        s = db.query(Stock).filter(Stock.batch_id == b.id).one()
        s.quantity = qty
        s.min_quantity = min_qty
        s.quantity_status = "confirmed"
        s.data_source = "demo"
        s.updated_by = "init_demo"
        return s

    # ---- 2. 建库存卡：全部批次先“盘点为 0”（演示口径），再按场景覆盖 ----
    for b in db.query(Batch).all():
        if db.query(Stock).filter(Stock.batch_id == b.id).first() is None:
            db.add(Stock(batch_id=b.id, quantity=0, min_quantity=0,
                         quantity_status="pending_count", tracking_mode="bottle",
                         data_source="demo"))
    db.flush()
    for s in db.query(Stock).all():
        s.quantity_status = "confirmed"
        s.quantity = 0
        s.min_quantity = 0
        s.data_source = "demo"
        s.updated_by = "init_demo"

    # ---- 3. 场景数据 ----
    # 场景1/2（气相项目全部满足 + FEFO 两批次近效期优先）：
    set_stock("GBW(E) 130103", "2506", 10, 2)
    set_stock("GBW(E) 130102", "2502", 4, 2)   # 2027-03-10
    set_stock("GBW(E) 130102", "2507", 6, 2)   # 2027-10-28 → FEFO 应优先推荐 2502
    set_stock("GBW(E) 130102", "2602", 6, 2)   # 2028-03-01
    set_stock("GBW(E) 130104", "25051", 2, 3)  # 场景6：2 <= 下限3 → 低库存预警
    set_stock("GBW(E) 061662", "250173001", 2, 1)
    # 场景3（过期批次）：130102 批次 2208 已过期（2025-01-04，真实证书有效期，未篡改）
    set_stock("GBW(E) 130102", "2208", 3, 0)

    # 130101 / 082064 无真实批次 → 演示批次（明确 demo，动态有效期）
    for code, batch_no, days in (("GBW(E) 130101", "DEMO-101-001", 400),
                                 ("GBW(E) 082064", "DEMO-064-001", 300)):
        m = mat(code)
        b = db.query(Batch).filter(Batch.material_id == m.id, Batch.batch_no == batch_no).first()
        if b is None:
            b = Batch(material_id=m.id, batch_no=batch_no,
                      certification_date=t - timedelta(days=30),
                      expiry_date=t + timedelta(days=days),
                      status=1, verification_status="verified", data_source="demo",
                      remark="演示批次（动态有效期，非真实证书）")
            db.add(b)
            db.flush()
        s = db.query(Stock).filter(Stock.batch_id == b.id).first()
        if s is None:
            db.add(Stock(batch_id=b.id, quantity=5, min_quantity=0,
                         quantity_status="confirmed", data_source="demo"))
        else:
            s.quantity, s.quantity_status, s.data_source = 5, "confirmed", "demo"

    # 场景5：容器 100mL（130406 批次 26041，真实批次）
    b = batch_of("GBW(E) 130406", "26041")
    s406 = db.query(Stock).filter(Stock.batch_id == b.id).one()
    s406.tracking_mode = "container"
    s406.quantity_status = "confirmed"
    s406.data_source = "demo"
    c = db.query(Container).filter(Container.batch_id == b.id,
                                   Container.container_code == "DEMO-C-001").first()
    if c is None:
        c = Container(batch_id=b.id, container_code="DEMO-C-001",
                      initial_quantity=Decimal("100"), remaining_quantity=Decimal("100"),
                      quantity_unit="mL", status=1, quantity_status="confirmed",
                      low_quantity=Decimal("20"), data_source="demo",
                      remark="演示容器：初始100mL，使用5mL后剩余95mL（场景5）")
        db.add(c)
    s406.quantity = 1  # 容器数缓存

    # 场景4（库存不足）与场景9（设备校准过期）使用的物质：
    set_stock("GBW(E) 130247", "25001", 1, 0)   # 需要10瓶 → 库存不足
    set_stock("GBW(E) 130245", "25001", 5, 0)   # 设备过期场景：物质充足、设备阻断

    # 液相项目各物质满足（可选场景）
    set_stock("GBW(E) 130167", "26005", 5, 0)
    set_stock("GBW(E) 130168", "26003", 5, 0)
    set_stock("GBW(E) 130405", "26101", 5, 0)
    set_stock("GBW(E) 130066", "24115", 5, 0)
    set_stock("GBW09203b", "25041", 5, 0)

    # ---- 4. 项目预计用量配置（必需物质 expected_usage=1瓶）----
    for pm in db.query(ProjectMaterial).all():
        if pm.requirement_type == "required":
            pm.expected_usage = Decimal("1")
            pm.usage_unit = "瓶"
            pm.verification_status = "confirmed"
    out["project_links"] = db.query(ProjectMaterial).count()

    # ---- 5. 设备：主装置校准日期（演示模拟，标注 demo）；配套设备可选不阻断 ----
    for d in db.query(Device).filter(Device.device_type == "measurement_standard").all():
        d.last_verification_date = t - timedelta(days=90)
        d.next_verification_date = t + timedelta(days=90)
        d.verification_cycle_months = 12
        d.remark = (d.remark or "") + "；【演示】校准日期为演示模拟(demo)，非真实档案"
    # 场景9：新增“校准过期”演示装置
    dev_expired = Device(name="演示装置-校准已过期", device_type="measurement_standard",
                         asset_no="DEMO-DEV-EXP", cert_valid_from=t - timedelta(days=400),
                         cert_valid_to=t + timedelta(days=400), cert_no="DEMO-CERT",
                         last_verification_date=t - timedelta(days=400),
                         next_verification_date=t - timedelta(days=30),
                         verification_cycle_months=12, status=1,
                         verification_status="certificate_verified", data_source="demo",
                         remark="演示设备：校准有效期已过期（场景9），考核证书仍有效——两者分开判断")
    db.add(dev_expired)
    db.flush()

    # ---- 6. 演示项目：库存不足 / 设备校准过期 ----
    proj_short = db.query(Project).filter(Project.code == "DEMO-SHORT").first()
    if proj_short is None:
        proj_short = Project(code="DEMO-SHORT", name="演示任务-库存不足", category="演示",
                             status=1, verification_status="verified", data_source="demo",
                             remark="场景4：130247 库存1瓶，任务需要10瓶")
        db.add(proj_short)
        db.flush()
    m247 = mat("GBW(E) 130247")
    if not db.query(ProjectMaterial).filter(ProjectMaterial.project_id == proj_short.id,
                                            ProjectMaterial.material_id == m247.id).first():
        db.add(ProjectMaterial(project_id=proj_short.id, material_id=m247.id,
                               requirement_type="required", expected_usage=Decimal("10"),
                               usage_unit="瓶", usage_note="场景4：需要10瓶、库存1瓶",
                               basis="演示配置", verification_status="confirmed"))
    proj_devcal = db.query(Project).filter(Project.code == "DEMO-DEVCAL").first()
    if proj_devcal is None:
        proj_devcal = Project(code="DEMO-DEVCAL", name="演示任务-设备校准过期", category="演示",
                              status=1, verification_status="verified", data_source="demo",
                              remark="场景9：设备校准过期阻断任务")
        db.add(proj_devcal)
        db.flush()
    m245 = mat("GBW(E) 130245")
    if not db.query(ProjectMaterial).filter(ProjectMaterial.project_id == proj_devcal.id,
                                            ProjectMaterial.material_id == m245.id).first():
        db.add(ProjectMaterial(project_id=proj_devcal.id, material_id=m245.id,
                               requirement_type="required", expected_usage=Decimal("1"),
                               usage_unit="瓶", usage_note="场景9：物质充足，仅设备过期",
                               basis="演示配置", verification_status="confirmed"))
    if not db.query(ProjectDevice).filter(ProjectDevice.project_id == proj_devcal.id,
                                          ProjectDevice.device_id == dev_expired.id).first():
        db.add(ProjectDevice(project_id=proj_devcal.id, device_id=dev_expired.id,
                             relation_role="measurement_standard", requirement_type="required",
                             basis="演示配置", verification_status="confirmed"))

    # ---- 7. 场景7：连续历史消耗（130103 每天1瓶×60天，data_source=demo）----
    b103 = batch_of("GBW(E) 130103", "2506")
    if not db.query(StockLog).filter(StockLog.data_source == "demo",
                                     StockLog.batch_id == b103.id).first():
        # 连续 60 天，每天 1 瓶（今天起往前 59 天 → 实际统计 60 天 → 日均 1 瓶）
        for i in range(60):
            db.add(StockLog(batch_id=b103.id, change_type=2, quantity=1, quantity_unit="瓶",
                            operator_user_id=None, handled_by="演示操作员",
                            purpose="演示消耗记录", data_source="demo",
                            created_at=datetime.combine(t, datetime.min.time()) - timedelta(days=i)))
        db.add(StockLog(batch_id=b103.id, change_type=1, quantity=100, quantity_unit="瓶",
                        handled_by="演示操作员", purpose="演示期初入库", data_source="demo",
                        created_at=datetime.combine(t, datetime.min.time()) - timedelta(days=90)))
    out["consumption_logs"] = db.query(StockLog).filter(StockLog.data_source == "demo").count()

    # ---- 8. 初始化标记 + 预警 ----
    marker = db.query(SystemSetting).filter(SystemSetting.key == "demo_initialized").first()
    if marker is None:
        db.add(SystemSetting(key="demo_initialized", value={"at": t.isoformat()},
                             description="演示库初始化标记（仅演示库）"))
    db.commit()

    alert_result = run_alert_check(db, on_date=t)
    out["alerts"] = alert_result

    # ---- 汇总供文档/联调使用 ----
    out["projects"] = [
        {"id": p.id, "code": p.code, "name": p.name}
        for p in db.query(Project).order_by(Project.id).all()
    ]
    out["materials"] = [
        {"id": m.id, "code": m.code, "name": m.name}
        for m in db.query(Material).order_by(Material.id).all()
    ]
    out["batches"] = [
        {"id": b.id, "batch_no": b.batch_no, "material_id": b.material_id}
        for b in db.query(Batch).filter(Batch.data_source == "demo").order_by(Batch.id).all()
    ]
    out["containers"] = [
        {"id": c.id, "container_code": c.container_code, "batch_id": c.batch_id,
         "remaining_quantity": str(c.remaining_quantity), "quantity_unit": c.quantity_unit}
        for c in db.query(Container).order_by(Container.id).all()
    ]
    out["devices"] = [
        {"id": d.id, "name": d.name, "device_type": d.device_type,
         "next_verification_date": str(d.next_verification_date)}
        for d in db.query(Device).order_by(Device.id).all()
    ]
    db.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="独立比赛演示数据库初始化（仅演示库）")
    ap.add_argument("--reset", action="store_true", help="重建演示库（只作用于演示库）")
    ap.add_argument("--json", action="store_true", help="输出 JSON（供联调文档引用）")
    args = ap.parse_args()
    _guard(DEMO_DB)
    if not db_exists(SOURCE_DB):
        print(f"[失败] 源数据库 {SOURCE_DB} 不存在，无法复用真实证书档案。")
        return 1
    need_init = ensure_database(args.reset)
    if not need_init:
        print(f"[跳过] 演示库 {DEMO_DB} 已初始化。如需重建请执行：python scripts/init_demo.py --reset")
        return 0
    apply_schema()
    counts = copy_archive()
    result = seed_demo()
    if args.json:
        import json
        print(json.dumps(result, ensure_ascii=False, default=str, indent=1))
    else:
        print(f"== 演示库 {DEMO_DB} 初始化完成 ==")
        print("复制档案（来自真实库，只读）：", counts)
        print("演示账号：admin/xiaowang/guest（初始密码见 docs/比赛演示数据说明.md，仅演示库）")
        print("演示项目：", [(p['id'], p['code']) for p in result['projects']])
        print("演示批次（demo）：", [(b['id'], b['batch_no']) for b in result['batches']])
        print("容器：", [(c['id'], c['container_code']) for c in result['containers']])
        print("预警检查结果：", {k: v for k, v in result['alerts'].items() if k != 'resolved'})
    return 0


if __name__ == "__main__":
    sys.exit(main())
