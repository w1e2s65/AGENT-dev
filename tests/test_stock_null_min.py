# -*- coding: utf-8 -*-
"""回归测试：/api/stock 在 min_quantity 为 NULL（迁移 007 可空）时不得 500。"""
from conftest import auth_headers, make_usable_batch


def test_stock_list_null_min_quantity(client, admin):
    from app.database import SessionLocal
    from app.models import Stock

    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-NULLMIN", "B01", qty=5, min_qty=0)
    db = SessionLocal()
    db.query(Stock).filter(Stock.batch_id == bid).update({"min_quantity": None})
    db.commit()
    db.close()

    r = client.get("/api/stock", headers=h)
    assert r.status_code == 200, r.text
    rows = r.json()
    assert any(x["batch_id"] == bid and x["min_quantity"] is None for x in rows)
