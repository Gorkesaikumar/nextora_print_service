"""Unit tests for PrinterDiscoveryService and PrinterMonitorService."""

import pytest
from unittest.mock import MagicMock
from app.database import DatabaseManager
from app.database.repositories import DiscoveredPrinterRepository, LogRepository
from app.services.discovery_service import PrinterDiscoveryService
from app.services.printer_monitor import PrinterMonitorService


@pytest.fixture
def db_mgr(tmp_path):
    db_file = tmp_path / "test_disc.db"
    mgr = DatabaseManager(str(db_file))
    mgr.init_db()
    return mgr


@pytest.fixture
def printer_repo(db_mgr):
    return DiscoveredPrinterRepository(db_mgr)


@pytest.fixture
def log_repo(db_mgr):
    return LogRepository(db_mgr)


def test_classify_connection_type():
    classify = PrinterDiscoveryService.classify_connection_type

    assert classify("USB001") == "USB"
    assert classify("\\\\server\\ReceiptPrinter") == "Shared"
    assert classify("LPT1:", attributes=0x0008) == "Shared"
    assert classify("BTHENUM\\{00001101}") == "Bluetooth"
    assert classify("PORTPROMPT:") == "Virtual"
    assert classify("PDF") == "Virtual"
    assert classify("IP_192.168.1.100") == "Network"
    assert classify("192.168.1.50") == "Network"
    assert classify("LPT1:") == "Unknown"


def test_diagnose_printer_status():
    diagnose = PrinterDiscoveryService.diagnose_printer_status

    status, msg = diagnose(attributes=0x0400, is_online=True)
    assert status == "Offline"

    status, msg = diagnose(attributes=0, status_flags=0x00000002, is_online=True)
    assert status == "Error"

    status, msg = diagnose(attributes=0, status_flags=0x00000001, is_online=True)
    assert status == "Paused"

    status, msg = diagnose(attributes=0, status_flags=0, is_online=True)
    assert status == "Available"


def test_scan_printers_with_mock_win32print(printer_repo, log_repo):
    mock_win32 = MagicMock()
    mock_win32.PRINTER_ENUM_LOCAL = 2
    mock_win32.PRINTER_ENUM_CONNECTIONS = 4
    mock_win32.GetDefaultPrinter.return_value = "EPSON TM-T88VI"
    mock_win32.EnumPrinters.return_value = [
        {
            "pPrinterName": "EPSON TM-T88VI",
            "pDriverName": "EPSON Advanced Printer Driver 5",
            "pPortName": "USB001",
            "pLocation": "Counter 1",
            "pComment": "Receipt Printer",
            "Attributes": 0,
            "Status": 0,
        },
        {
            "pPrinterName": "Kitchen Printer",
            "pDriverName": "Generic Text Only",
            "pPortName": "IP_192.168.1.200",
            "pLocation": "Kitchen",
            "pComment": "",
            "Attributes": 0,
            "Status": 0,
        },
    ]

    service = PrinterDiscoveryService(
        printer_repo=printer_repo,
        log_repo=log_repo,
        win32print_module=mock_win32,
    )

    printers = service.scan_printers()
    assert len(printers) == 2

    epson = next(p for p in printers if p.printer_name == "EPSON TM-T88VI")
    assert epson.connection_type == "USB"
    assert epson.status == "Available"
    assert epson.is_default is True

    kitchen = next(p for p in printers if p.printer_name == "Kitchen Printer")
    assert kitchen.connection_type == "Network"
    assert kitchen.is_default is False

    # Verify database persistence
    saved_all = printer_repo.get_all_printers()
    assert len(saved_all) == 2


def test_printer_monitor_refresh(printer_repo, log_repo):
    mock_win32 = MagicMock()
    mock_win32.PRINTER_ENUM_LOCAL = 2
    mock_win32.PRINTER_ENUM_CONNECTIONS = 4
    mock_win32.GetDefaultPrinter.return_value = "Printer A"
    mock_win32.EnumPrinters.return_value = [
        {"pPrinterName": "Printer A", "pPortName": "USB001", "Attributes": 0, "Status": 0},
    ]

    service = PrinterDiscoveryService(
        printer_repo=printer_repo,
        log_repo=log_repo,
        win32print_module=mock_win32,
    )
    monitor = PrinterMonitorService(discovery_service=service)

    # First refresh discovers Printer A
    result1 = monitor.refresh_printers()
    assert result1["scanned_count"] == 1
    assert result1["new_printers"] == ["Printer A"]
    assert result1["removed_printers"] == []

    # Second refresh adds Printer B and removes Printer A
    mock_win32.EnumPrinters.return_value = [
        {"pPrinterName": "Printer B", "pPortName": "USB002", "Attributes": 0, "Status": 0},
    ]
    result2 = monitor.refresh_printers()
    assert result2["new_printers"] == ["Printer B"]
    assert result2["removed_printers"] == ["Printer A"]
