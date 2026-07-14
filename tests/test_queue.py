"""Unit tests for asynchronous print queue manager and background worker."""

import json
from unittest.mock import MagicMock, patch
import pytest
from app.database import (
    DatabaseManager,
    LogRepository,
    PrinterProfileRepository,
    PrintHistoryRepository,
    PrintJobRepository,
)
from app.models.entities import PrinterProfileModel
from app.queue import PrintJobManager, PrintQueueWorker


@pytest.fixture
def db_mgr(tmp_path):
    db_file = tmp_path / "test_queue.db"
    mgr = DatabaseManager(str(db_file))
    mgr.init_db()
    return mgr


def test_job_manager_lifecycle(db_mgr):
    job_repo = PrintJobRepository(db_mgr)
    manager = PrintJobManager(job_repo)

    job = manager.submit_job(
        job_type="receipt",
        printer_name="POS_Printer",
        payload={"store_name": "Test Cafe", "total": "$12.00"},
    )
    assert job.status == "pending"
    assert job.job_id.startswith("job-")

    loaded = manager.get_job(job.job_id)
    assert loaded is not None
    assert loaded.status == "pending"

    pending_list = manager.list_jobs(status="pending")
    assert len(pending_list) == 1

    assert manager.cancel_job(job.job_id) is True
    cancelled = manager.get_job(job.job_id)
    assert cancelled.status == "cancelled"


def test_queue_worker_process_jobs_success(db_mgr):
    job_repo = PrintJobRepository(db_mgr)
    history_repo = PrintHistoryRepository(db_mgr)
    printer_repo = PrinterProfileRepository(db_mgr)
    log_repo = LogRepository(db_mgr)

    manager = PrintJobManager(job_repo)
    job = manager.submit_job(
        job_type="receipt",
        printer_name="EPSON_T88",
        payload={"store_name": "Cafe Nextora", "total": "$5.00"},
    )

    worker = PrintQueueWorker(
        job_repo=job_repo,
        history_repo=history_repo,
        printer_repo=printer_repo,
        log_repo=log_repo,
    )

    mock_adapter = MagicMock()
    mock_adapter.print_raw.return_value = True

    with patch("app.queue.worker.PrinterAdapterFactory.create_adapter", return_value=mock_adapter):
        count = worker.process_pending_jobs()

    assert count == 1
    completed_job = manager.get_job(job.job_id)
    assert completed_job.status == "completed"

    mock_adapter.print_raw.assert_called_once()

    history = history_repo.list_history()
    assert len(history) == 1
    assert history[0].job_id == job.job_id
    assert history[0].status == "completed"


def test_queue_worker_process_jobs_failure(db_mgr):
    job_repo = PrintJobRepository(db_mgr)
    history_repo = PrintHistoryRepository(db_mgr)
    printer_repo = PrinterProfileRepository(db_mgr)
    log_repo = LogRepository(db_mgr)

    manager = PrintJobManager(job_repo)
    job = manager.submit_job(
        job_type="receipt",
        printer_name="Broken_Printer",
        payload={"store_name": "Cafe Nextora"},
    )

    worker = PrintQueueWorker(
        job_repo=job_repo,
        history_repo=history_repo,
        printer_repo=printer_repo,
        log_repo=log_repo,
    )

    mock_adapter = MagicMock()
    mock_adapter.print_raw.return_value = False

    with patch("app.queue.worker.PrinterAdapterFactory.create_adapter", return_value=mock_adapter):
        count = worker.process_pending_jobs()

    assert count == 1
    failed_job = manager.get_job(job.job_id)
    assert failed_job.status == "failed"

    errors = log_repo.list_errors()
    assert len(errors) == 1
    assert errors[0].error_type == "JOB_EXECUTION_FAILURE"


def test_queue_worker_job_retry(db_mgr):
    job_repo = PrintJobRepository(db_mgr)
    history_repo = PrintHistoryRepository(db_mgr)
    printer_repo = PrinterProfileRepository(db_mgr)
    log_repo = LogRepository(db_mgr)

    manager = PrintJobManager(job_repo)
    job = manager.submit_job(
        job_type="receipt",
        printer_name="Retry_Printer",
        payload={"store_name": "Cafe Nextora"},
    )

    worker = PrintQueueWorker(
        job_repo=job_repo,
        history_repo=history_repo,
        printer_repo=printer_repo,
        log_repo=log_repo,
        max_retries=1,
    )

    mock_adapter = MagicMock()
    mock_adapter.print_raw.return_value = False

    with patch("app.queue.worker.PrinterAdapterFactory.create_adapter", return_value=mock_adapter):
        # First attempt fails -> should increment retry_count and keep status pending
        count = worker.process_pending_jobs()

    assert count == 1
    retried_job = manager.get_job(job.job_id)
    assert retried_job.status == "pending"
    assert retried_job.retry_count == 1

    # Second attempt fails -> exceeds max_retries=1 -> marked failed
    with patch("app.queue.worker.PrinterAdapterFactory.create_adapter", return_value=mock_adapter):
        worker.process_pending_jobs()

    failed_job = manager.get_job(job.job_id)
    assert failed_job.status == "failed"
    assert failed_job.retry_count == 1
