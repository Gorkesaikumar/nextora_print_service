"""Unit tests for Nextora Print Service discovery and print queue API endpoints."""

from unittest.mock import MagicMock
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



def test_printers_scan_and_list_endpoints(test_client):
    mock_win32 = MagicMock()
    mock_win32.PRINTER_ENUM_LOCAL = 2
    mock_win32.PRINTER_ENUM_CONNECTIONS = 4
    mock_win32.GetDefaultPrinter.return_value = "POS Thermal 80mm"
    mock_win32.EnumPrinters.return_value = [
        {
            "pPrinterName": "POS Thermal 80mm",
            "pDriverName": "Generic / Text Only",
            "pPortName": "USB001",
            "pLocation": "",
            "pComment": "",
            "Attributes": 0,
            "Status": 0,
        }
    ]

    # Inject mock win32print module into discovery service
    test_client.app.state.app_service.discovery_service._win32print = mock_win32

    scan_resp = test_client.post("/printers/scan")
    assert scan_resp.status_code == 200
    scan_data = scan_resp.json()
    assert scan_data["scanned_count"] == 1
    assert len(scan_data["printers"]) == 1
    assert scan_data["printers"][0]["printer_name"] == "POS Thermal 80mm"

    list_resp = test_client.get("/printers")
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert len(list_data["printers"]) == 1


def test_print_job_submission_and_query(test_client):
    payload = {
        "printer_name": "POS_Cafe",
        "job_type": "receipt",
        "payload": {
            "store_name": "Nextora Cafe",
            "total": "$15.50",
        },
    }

    resp = test_client.post("/print", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "job_id" in data
    assert data["status"] in ("pending", "printing", "completed")
    job_id = data["job_id"]

    jobs_resp = test_client.get("/jobs")
    assert jobs_resp.status_code == 200
    jobs_data = jobs_resp.json()
    job_ids = [j["job_id"] for j in jobs_data["jobs"]]
    assert job_id in job_ids


def test_cancel_print_job_endpoint(test_client):
    # Submit job directly through manager so worker doesn't process immediately
    app = test_client.app
    job = app.state.app_service.job_manager.submit_job(
        job_type="receipt",
        printer_name="POS_Cafe",
        payload={"store_name": "Nextora Cafe"},
    )

    cancel_resp = test_client.post("/jobs/cancel", json={"job_id": job.job_id})
    assert cancel_resp.status_code == 200
    cancel_data = cancel_resp.json()
    assert cancel_data["cancelled"] is True


def test_profile_crud_endpoints(test_client):
    payload = {
        "name": "EPSON_Kitchen",
        "display_name": "Kitchen LAN Printer",
        "printer_type": "lan_escpos",
        "port_or_path": "192.168.1.150:9100",
        "paper_width_mm": 80,
        "is_default": True,
    }
    save_resp = test_client.post("/profiles", json=payload)
    assert save_resp.status_code == 200
    assert save_resp.json()["saved"] is True

    list_resp = test_client.get("/profiles")
    assert list_resp.status_code == 200
    profiles = list_resp.json()["profiles"]
    assert any(p["name"] == "EPSON_Kitchen" for p in profiles)

    del_resp = test_client.post("/profiles/delete", json={"name": "EPSON_Kitchen"})
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True


def test_cash_drawer_endpoint(test_client):
    resp = test_client.post(
        "/cash-drawer/open", json={"printer_name": "POS_Cafe", "pin": 2}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "submitted"
    assert "job_id" in data


def test_history_and_errors_endpoints(test_client):
    h_resp = test_client.get("/history")
    assert h_resp.status_code == 200
    assert "history" in h_resp.json()

    e_resp = test_client.get("/errors")
    assert e_resp.status_code == 200
    assert "errors" in e_resp.json()


def test_maintenance_cleanup_endpoint(test_client):
    resp = test_client.post("/maintenance/cleanup", json={"retention_days": 15})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["retention_days"] == 15


