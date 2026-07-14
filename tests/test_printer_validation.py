"""Unit tests for Phase 4 Printer Validation and Capability Detection."""

from unittest.mock import MagicMock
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



def test_printer_validation_ready_printer(test_client):
    app_service = test_client.app.state.app_service

    # Seed a ready discovered printer
    ready_printer = DiscoveredPrinterModel(
        printer_name="EPSON_POS",
        driver_name="EPSON TM-T88VI Receipt",
        port_name="USB001",
        connection_type="USB",
        status="Available",
        is_online=True,
    )
    app_service.discovery_service.printer_repo.save_printer(ready_printer)

    resp = test_client.get("/printers/validate?printer_name=EPSON_POS")
    assert resp.status_code == 200
    data = resp.json()
    assert data["printer_name"] == "EPSON_POS"
    assert data["printer_exists"] is True
    assert data["is_online"] is True
    assert data["driver_installed"] is True
    assert data["port_available"] is True
    assert data["ready_to_print"] is True
    assert data["status"] == "Ready"


def test_printer_validation_offline_and_error_states(test_client):
    app_service = test_client.app.state.app_service

    # Seed an offline printer
    offline_printer = DiscoveredPrinterModel(
        printer_name="OFFLINE_POS",
        driver_name="EPSON Driver",
        port_name="USB002",
        status="Printer Offline",
        is_online=False,
    )
    app_service.discovery_service.printer_repo.save_printer(offline_printer)

    resp = test_client.post("/printers/validate", json={"printer_name": "OFFLINE_POS"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["ready_to_print"] is False
    assert data["is_online"] is False
    assert data["status"] == "Printer Offline"
    assert len(data["errors"]) > 0

    # Seed paper out state
    paper_out_printer = DiscoveredPrinterModel(
        printer_name="PAPER_OUT_POS",
        driver_name="EPSON Driver",
        port_name="USB003",
        status="Paper Out",
        is_online=True,
    )
    app_service.discovery_service.printer_repo.save_printer(paper_out_printer)

    resp_paper = test_client.get("/printers/validate?printer_name=PAPER_OUT_POS")
    assert resp_paper.status_code == 200
    data_paper = resp_paper.json()
    assert data_paper["ready_to_print"] is False
    assert data_paper["paper_available"] is False
    assert data_paper["status"] == "Paper Out"


def test_printer_capabilities_detection(test_client):
    app_service = test_client.app.state.app_service

    # Seed printer
    printer = DiscoveredPrinterModel(
        printer_name="BIXOLON_POS",
        driver_name="BIXOLON SRP-330II",
        port_name="IP_192.168.1.100",
        connection_type="Network",
        is_online=True,
    )
    app_service.discovery_service.printer_repo.save_printer(printer)

    resp = test_client.get("/printers/capabilities?printer_name=BIXOLON_POS")
    assert resp.status_code == 200
    data = resp.json()
    assert data["printer_name"] == "BIXOLON_POS"
    assert data["supports_escpos"] is True
    assert data["supports_auto_cut"] is True
    assert data["supports_cash_drawer"] is True
    assert data["paper_width_mm"] in (58, 80)
    assert data["driver_version"] == "BIXOLON SRP-330II"
    assert data["connection_type"] == "Network"
