# -*- coding: utf-8 -*-
"""V2.7 设备校准/检定证书上传后自动回写 next_verification_date 测试。"""
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

from conftest import auth_headers

PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"


def _create_device(client, h, name="测试仪器"):
    r = client.post("/api/devices", json={"name": name,
                                          "verification_status": "certificate_verified",
                                          "data_source": "test"}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _upload(client, h, did, cert_type, cert_no, valid_from=None, valid_to=None, is_current=1):
    params = {"cert_type": cert_type, "cert_no": cert_no}
    if valid_from is not None:
        params["valid_from"] = valid_from
    if valid_to is not None:
        params["valid_to"] = valid_to
    params["is_current"] = is_current
    r = client.post(f"/api/devices/{did}/certificates/upload",
                    files={"file": ("cert.pdf", PDF, "application/pdf")},
                    params=params, headers=h)
    return r


def _device(client, h, did):
    return client.get(f"/api/devices/{did}", headers=h).json()


def test_upload_calibration_updates_next_verification(client, admin):
    """上传校准证书（valid_to 未来）→ 自动回写 next_verification_date / last_verification_date"""
    h = auth_headers(admin["token"])
    did = _create_device(client, h)
    r = _upload(client, h, did, "calibration", "CAL-001",
                valid_from="2026-01-01", valid_to="2030-01-01")
    assert r.status_code == 200, r.text
    d = _device(client, h, did)
    assert d["next_verification_date"] == "2030-01-01"
    assert d["last_verification_date"] == "2026-01-01"


def test_upload_assessment_does_not_touch_next_verification(client, admin):
    """上传考核证书 → 只写 cert_valid_to，绝不动 next_verification_date"""
    h = auth_headers(admin["token"])
    did = _create_device(client, h)
    r = _upload(client, h, did, "assessment", "ASSESS-001",
                valid_from="2026-01-01", valid_to="2030-01-01")
    assert r.status_code == 200, r.text
    d = _device(client, h, did)
    assert d["next_verification_date"] is None
    assert d["cert_valid_to"] == "2030-01-01"


def test_multiple_calibration_take_latest(client, admin):
    """多份校准证书 → 取有效期内最晚 valid_to"""
    h = auth_headers(admin["token"])
    did = _create_device(client, h)
    assert _upload(client, h, did, "calibration", "CAL-A",
                   valid_from="2026-01-01", valid_to="2030-01-01").status_code == 200
    assert _upload(client, h, did, "calibration", "CAL-B",
                   valid_from="2026-06-01", valid_to="2031-01-01").status_code == 200
    d = _device(client, h, did)
    assert d["next_verification_date"] == "2031-01-01"
    assert d["last_verification_date"] == "2026-06-01"


def test_no_valid_to_keeps_unknown(client, admin):
    """无 valid_to → 保持 next_verification_date 为 NULL（未知）"""
    h = auth_headers(admin["token"])
    did = _create_device(client, h)
    r = _upload(client, h, did, "calibration", "CAL-NO",
                valid_from="2026-01-01", valid_to=None)
    assert r.status_code == 200, r.text
    d = _device(client, h, did)
    assert d["next_verification_date"] is None


def test_audit_recorded_with_change(client, admin):
    """审计记录：谁上传、证书编号、前后 next_verification_date 变化"""
    h = auth_headers(admin["token"])
    did = _create_device(client, h)
    assert _upload(client, h, did, "calibration", "CAL-AUD",
                   valid_from="2026-01-01", valid_to="2030-01-01").status_code == 200
    logs = client.get(f"/api/audit/logs?action=device_certificate_upload&target_type=device&target_id={did}",
                      headers=h).json()
    assert logs, "应有审计记录"
    entry = logs[0]
    assert entry["username_snapshot"] == "admin"
    assert entry["after_data"]["cert_no"] == "CAL-AUD"
    assert entry["after_data"]["next_verification_date"] == "2030-01-01"
    assert "next_verification_date" in entry["before_data"]
