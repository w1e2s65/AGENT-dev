from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from app.database import SessionLocal
from app.models import StockLog, Material
from conftest import auth_headers, make_usable_batch

@pytest.mark.parametrize("target,unit,total", [("支","支",60),("盒","盒",60),("瓶","盒",0),("mL","µL",Decimal("0.06"))])
def test_purchase_units(client, admin, target, unit, total):
    h = auth_headers(admin["token"])
    mid, bid = make_usable_batch(client, h, "T-PUR-REVIEW", "B001", qty=0)
    with SessionLocal() as db:
        db.get(Material, mid).purchase_unit = target
        for day in range(30):
            db.add(StockLog(batch_id=bid, change_type=2, quantity=2, quantity_unit=unit,
                            data_source="operation", created_at=datetime.now()-timedelta(days=day)))
        db.commit()
    resp = client.get(f"/api/purchase/suggestions?material_id={mid}", headers=h)
    assert resp.status_code == 200, resp.text
    row = resp.json()[0]
    assert Decimal(str(row["used_in_window"])) == total
    if not total:
        assert row["data_status"] == "incomplete_units"
        assert Decimal(str(row["suggested_qty"])) == 0
