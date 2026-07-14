"""Unit tests for Phase 4 Printer Settings management and API endpoints."""

import pytest
from app import create_app
from app.utils.compat import TestClient


@pytest.fixture
def test_client(tmp_path):
    db_path = (tmp_path / "test.db").as_posix()
    config_file = tmp_path / "test_config.json"
    config_file.write_text(
        f'{{"app": {{"service_name": "Nextora Test", "localhost_only": false}}, "database": {{"url": "sqlite:///{db_path}"}}}}',
        encoding="utf-8",
    )
    app = create_app(str(config_file))
    return TestClient(app)



def test_printer_settings_crud_api(test_client):
    # 1. Get initial settings
    resp = test_client.get("/settings/printer")
    assert resp.status_code == 200
    data = resp.json()
    assert data["receipt_width_mm"] in (58, 80)
    assert data["copies"] >= 1

    # 2. Update settings via POST
    payload = {
        "default_printer": "EPSON_TM_T88VI",
        "receipt_width_mm": 58,
        "paper_type": "thermal",
        "character_encoding": "cp437",
        "auto_cut_supported": True,
        "cash_drawer_supported": True,
        "logo_enabled": True,
        "copies": 2,
    }
    post_resp = test_client.post("/settings/printer", json=payload)
    assert post_resp.status_code == 200
    post_data = post_resp.json()
    assert post_data["default_printer"] == "EPSON_TM_T88VI"
    assert post_data["receipt_width_mm"] == 58
    assert post_data["character_encoding"] == "cp437"
    assert post_data["logo_enabled"] is True
    assert post_data["copies"] == 2
    assert "updated_at" in post_data

    # 3. Verify settings via GET
    get_resp = test_client.get("/settings/printer")
    assert get_resp.status_code == 200
    get_data = get_resp.json()
    assert get_data["default_printer"] == "EPSON_TM_T88VI"
    assert get_data["receipt_width_mm"] == 58

    # 4. Update via PUT
    put_resp = test_client.put("/settings/printer", json={"receipt_width_mm": 80})
    assert put_resp.status_code == 200
    assert put_resp.json()["receipt_width_mm"] == 80


def test_default_printer_selection_api(test_client):
    # 1. Set default printer
    resp = test_client.post(
        "/settings/printer/default", json={"default_printer": "Kitchen_Printer"}
    )
    assert resp.status_code == 200
    assert resp.json()["default_printer"] == "Kitchen_Printer"

    # 2. Get default printer
    get_resp = test_client.get("/settings/printer/default")
    assert get_resp.status_code == 200
    assert get_resp.json()["default_printer"] == "Kitchen_Printer"
    assert get_resp.json()["is_configured"] is True
