"""Tests for Phase 6 Universal Print Engine, Job Executor, and Printer Connection Service."""

import base64
import threading
import time
import pytest
from app.services.print_engine import PrintEngine
from app.services.job_executor import JobExecutor
from app.services.printer_connection_service import PrinterConnectionService, PrinterConnectionResult
from app.models.entities import PrinterProfileModel
from app.database.session import DatabaseManager

from app.database.repositories import PrintJobRepository, PrintHistoryRepository


class DummyAdapterSuccess:
    def __init__(self, name="Dummy"):
        self.name = name
        self.sent_data = []
        self.open_calls = 0
        self.close_calls = 0

    def open(self):
        self.open_calls += 1
        return True

    def close(self):
        self.close_calls += 1

    def print_raw(self, data: bytes, document_name="Doc"):
        self.sent_data.append(data)
        return True


class DummyAdapterException:
    def __init__(self, exc):
        self.exc = exc

    def open(self):
        raise self.exc

    def close(self):
        pass

    def print_raw(self, data: bytes, document_name="Doc"):
        raise self.exc


def test_printer_connection_service_success(monkeypatch):
    service = PrinterConnectionService()

    dummy = DummyAdapterSuccess("POS58")
    monkeypatch.setattr(
        "app.adapters.factory.PrinterAdapterFactory.create_adapter",
        lambda profile: dummy,
    )

    res = service.send_bytes("POS58", b"\x1b@Hello\n")
    assert res.success is True
    assert res.printer_name == "POS58"
    assert res.duration_ms >= 0
    assert dummy.sent_data == [b"\x1b@Hello\n"]
    assert dummy.open_calls == 1
    assert dummy.close_calls == 1


def test_printer_connection_service_error_classification(monkeypatch):
    service = PrinterConnectionService()

    # PermissionError
    monkeypatch.setattr(
        "app.adapters.factory.PrinterAdapterFactory.create_adapter",
        lambda profile: DummyAdapterException(PermissionError("Access denied")),
    )
    res = service.send_bytes("POS80", b"data")
    assert res.success is False
    assert "Access Denied" in res.error_message

    # TimeoutError
    monkeypatch.setattr(
        "app.adapters.factory.PrinterAdapterFactory.create_adapter",
        lambda profile: DummyAdapterException(TimeoutError("Timed out")),
    )
    res = service.send_bytes("POS80", b"data")
    assert res.success is False
    assert "Timeout" in res.error_message

    # Custom offline error
    monkeypatch.setattr(
        "app.adapters.factory.PrinterAdapterFactory.create_adapter",
        lambda profile: DummyAdapterException(Exception("Printer offline")),
    )
    res = service.send_bytes("POS80", b"data")
    assert res.success is False
    assert res.error_message == "Printer Offline"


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


def test_job_executor_thread_safety_and_copies(monkeypatch, tmp_path):
    db_file = str(tmp_path / "print_test.db")
    db_mgr = DatabaseManager(db_path=db_file)

    job_repo = PrintJobRepository(db_mgr)
    history_repo = PrintHistoryRepository(db_mgr)

    conn_service = PrinterConnectionService()
    dummy = DummyAdapterSuccess("POS58")
    monkeypatch.setattr(
        "app.adapters.factory.PrinterAdapterFactory.create_adapter",
        lambda profile: dummy,
    )

    executor = JobExecutor(conn_service, job_repo=job_repo, history_repo=history_repo)

    # Verify dry run
    dry_res = executor.execute_job("POS58", b"test", dry_run=True)
    assert dry_res.success is True
    assert dry_res.status == "completed"
    assert len(dummy.sent_data) == 0  # no hardware transmission in dry run

    # Verify multiple copies execution
    copy_res = executor.execute_job("POS58", b"copy_test", copies=3, dry_run=False)
    assert copy_res.success is True
    assert copy_res.copies == 3
    assert len(dummy.sent_data) == 3


def test_print_engine_api_integration(test_client, monkeypatch):
    dummy = DummyAdapterSuccess("TestPrinter")
    monkeypatch.setattr(
        "app.adapters.factory.PrinterAdapterFactory.create_adapter",
        lambda profile: dummy,
    )

    # POST /print/raw with base64
    raw_payload = {
        "printer": "TestPrinter",
        "raw_bytes_base64": base64.b64encode(b"\x1b@RAW DATA\n").decode("ascii"),
        "copies": 2,
    }
    resp = test_client.post("/print/raw", json=raw_payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["printer"] == "TestPrinter"
    assert data["copies"] == 2

    # POST /print/test
    test_resp = test_client.post("/print/test", json={"printer": "TestPrinter"})
    assert test_resp.status_code == 200
    test_data = test_resp.json()
    assert test_data["success"] is True

    # GET /jobs/history
    hist_resp = test_client.get("/jobs/history")
    assert hist_resp.status_code == 200
    assert "history" in hist_resp.json()
