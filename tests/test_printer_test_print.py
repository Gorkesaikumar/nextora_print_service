"""Unit tests for Phase 4 Communication Test Print endpoint and formatting."""

import pytest
from app import create_app
from app.models.entities import DiscoveredPrinterModel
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



def test_test_print_success_and_formatting(test_client):
    from unittest.mock import MagicMock, patch
    app_service = test_client.app.state.app_service

    # Seed an available printer
    printer = DiscoveredPrinterModel(
        printer_name="POS_TEST_PRINTER",
        driver_name="EPSON TM-T88VI",
        port_name="USB001",
        is_online=True,
    )
    app_service.discovery_service.printer_repo.save_printer(printer)

    mock_adapter = MagicMock()
    mock_adapter.print_raw.return_value = True

    with patch("app.adapters.factory.PrinterAdapterFactory.create_adapter", return_value=mock_adapter):
        resp = test_client.post("/printer/test", json={"printer_name": "POS_TEST_PRINTER"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["status"] == "SUCCESS"
        assert data["printer_name"] == "POS_TEST_PRINTER"

        content = data["test_page_content"]
        assert "--------------------------------" in content
        assert "NEXTORA PRINT ENGINE" in content
        assert "Printer Test" in content
        assert "Printer Name : POS_TEST_PRINTER" in content
        assert "Driver       : EPSON TM-T88VI" in content
        assert "Current Date :" in content
        assert "Current Time :" in content
        assert "Status : SUCCESS" in content



def test_test_print_fails_when_printer_offline(test_client):
    app_service = test_client.app.state.app_service

    # Seed an offline printer
    offline_printer = DiscoveredPrinterModel(
        printer_name="POS_OFFLINE_TEST",
        driver_name="EPSON Driver",
        port_name="USB002",
        status="Printer Offline",
        is_online=False,
    )
    app_service.discovery_service.printer_repo.save_printer(offline_printer)

    resp = test_client.post("/printer/test", json={"printer_name": "POS_OFFLINE_TEST"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is False
    assert data["status"] == "FAILED"
    assert "Printer is offline" in data["message"]
