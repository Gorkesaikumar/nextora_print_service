"""Unit tests for Phase 4 Printer Profile Management and REST API."""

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



def test_printer_profiles_multiple_roles(test_client):
    profiles_to_create = [
        {
            "name": "Receipt_Printer",
            "display_name": "Main Receipt Printer",
            "printer_type": "windows_raw",
            "port_or_path": "POS_USB1",
            "paper_width_mm": 80,
            "is_default": True,
        },
        {
            "name": "Kitchen_Printer",
            "display_name": "Kitchen LAN Printer",
            "printer_type": "escpos_lan",
            "port_or_path": "192.168.1.150:9100",
            "paper_width_mm": 80,
            "is_default": False,
        },
        {
            "name": "Bar_Printer",
            "display_name": "Bar Station Printer",
            "printer_type": "escpos_lan",
            "port_or_path": "192.168.1.151:9100",
            "paper_width_mm": 80,
            "is_default": False,
        },
        {
            "name": "Label_Printer",
            "display_name": "Takeaway Label Printer",
            "printer_type": "windows_raw",
            "port_or_path": "LABEL_USB1",
            "paper_width_mm": 58,
            "is_default": False,
        },
    ]

    for payload in profiles_to_create:
        resp = test_client.post("/printers/profile", json=payload)
        assert resp.status_code == 200
        assert resp.json()["saved"] is True

    # List all profiles
    list_resp = test_client.get("/printers/profiles")
    assert list_resp.status_code == 200
    profiles = list_resp.json()["profiles"]
    assert len(profiles) >= 4

    names = {p["name"] for p in profiles}
    assert {"Receipt_Printer", "Kitchen_Printer", "Bar_Printer", "Label_Printer"}.issubset(names)


def test_printer_profile_changes_default_printer(test_client):
    # Create non-default profile
    test_client.post(
        "/printers/profile",
        json={
            "name": "POS_First",
            "display_name": "First POS",
            "is_default": True,
        },
    )

    # Check default setting
    def_resp = test_client.get("/settings/printer/default")
    assert def_resp.status_code == 200
    assert def_resp.json()["default_printer"] == "POS_First"

    # Now create Kitchen and set as default
    test_client.post(
        "/printers/profile",
        json={
            "name": "Kitchen_New",
            "display_name": "Kitchen New",
            "is_default": True,
        },
    )

    def_resp2 = test_client.get("/settings/printer/default")
    assert def_resp2.status_code == 200
    assert def_resp2.json()["default_printer"] == "Kitchen_New"

    # Delete profile
    del_resp = test_client.delete("/printers/profile?name=Kitchen_New")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
