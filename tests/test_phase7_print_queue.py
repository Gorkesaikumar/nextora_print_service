"""Unit tests for Phase 7 Production-Grade Print Queue System."""

from datetime import datetime, timedelta, timezone
import pytest
from app import create_app
from app.database import DatabaseManager, PrintJobRepository
from app.models.entities import PrintJobModel
from app.queue import PriorityManager, PrintQueue, PrintJobManager
from app.utils.compat import TestClient


@pytest.fixture
def db_mgr(tmp_path):
    db_file = tmp_path / "test_phase7.db"
    mgr = DatabaseManager(str(db_file))
    mgr.init_db()
    return mgr


def test_priority_manager_kitchen_orders():
    """Verify kitchen orders automatically receive High Priority."""
    p1 = PriorityManager.resolve_priority(job_type="kitchen", payload={})
    assert p1 == "High"

    p2 = PriorityManager.resolve_priority(job_type="receipt", payload={"order_type": "kitchen"})
    assert p2 == "High"

    p3 = PriorityManager.resolve_priority(job_type="receipt", payload={"store": "Cafe"})
    assert p3 == "Medium"


def test_print_queue_priority_ordering(db_mgr):
    """Verify PrintQueue pops jobs ordered by priority (High -> Medium -> Low) and FIFO."""
    repo = PrintJobRepository(db_mgr)
    queue = PrintQueue(repo)

    now_str = datetime.now(timezone.utc).isoformat()

    job_low = PrintJobModel(
        job_id="job-low-1",
        job_type="receipt",
        printer_name="POS-1",
        status="pending",
        priority="Low",
        payload_json="{}",
        created_at=now_str,
        updated_at=now_str,
    )
    job_high = PrintJobModel(
        job_id="job-high-1",
        job_type="kitchen",
        printer_name="POS-1",
        status="pending",
        priority="High",
        payload_json="{}",
        created_at=now_str,
        updated_at=now_str,
    )
    job_med = PrintJobModel(
        job_id="job-med-1",
        job_type="receipt",
        printer_name="POS-1",
        status="pending",
        priority="Medium",
        payload_json="{}",
        created_at=now_str,
        updated_at=now_str,
    )

    repo.save_job(job_low)
    repo.save_job(job_high)
    repo.save_job(job_med)

    popped1 = queue.pop_next_job()
    assert popped1 is not None and popped1.job_id == "job-high-1"

    popped2 = queue.pop_next_job()
    assert popped2 is not None and popped2.job_id == "job-med-1"

    popped3 = queue.pop_next_job()
    assert popped3 is not None and popped3.job_id == "job-low-1"


def test_delayed_queue_scheduling(db_mgr):
    """Verify delayed jobs wait until scheduled_for timestamp."""
    repo = PrintJobRepository(db_mgr)
    queue = PrintQueue(repo)

    job = PrintJobModel(
        job_id="job-delayed",
        job_type="receipt",
        printer_name="POS-1",
        status="created",
        priority="Medium",
        payload_json="{}",
        created_at=datetime.now(timezone.utc).isoformat(),
        updated_at=datetime.now(timezone.utc).isoformat(),
    )

    queue.enqueue(job, delay_seconds=100.0)
    assert job.status == "waiting"

    # Should not pop before delay expires
    popped = queue.pop_next_job()
    assert popped is None


def test_dead_letter_queue_and_admin_retry(db_mgr):
    """Verify dead-letter retrieval and administrator retry functionality."""
    repo = PrintJobRepository(db_mgr)
    queue = PrintQueue(repo)

    failed_job = PrintJobModel(
        job_id="job-dlq-1",
        job_type="receipt",
        printer_name="POS-1",
        status="failed",
        priority="Medium",
        error_message="Printer offline after 3 attempts",
        payload_json="{}",
        created_at=datetime.now(timezone.utc).isoformat(),
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
    repo.save_job(failed_job)

    dlq_jobs = queue.get_dead_letter_jobs()
    assert len(dlq_jobs) == 1
    assert dlq_jobs[0].job_id == "job-dlq-1"

    # Administrator retry
    retried = queue.retry_job("job-dlq-1")
    assert retried is not None
    assert retried.status == "queued"
    assert retried.retry_count == 0


def test_queue_rest_apis(tmp_path):
    """Test full suite of Production Print Queue REST endpoints."""
    config_file = tmp_path / "config.json"
    db_file = tmp_path / "phase7_api.db"
    config_file.write_text(
        f'{{"app": {{"service_name": "Nextora Print Service", "localhost_only": false}}, "database": {{"path": "{db_file.as_posix()}"}}}}',
        encoding="utf-8",
    )

    app = create_app(str(config_file))
    client = TestClient(app)

    # Submit job
    res_post = client.post(
        "/queue/job",
        json={
            "printer": "Kitchen_EPSON",
            "job_type": "kitchen",
            "copies": 2,
            "payload": {"items": ["1x Burger", "1x Fries"]},
        },
    )
    assert res_post.status_code == 200
    data_post = res_post.json()
    assert data_post["success"] is True
    assert data_post["priority"] == "High"
    job_id = data_post["job_id"]

    # List queue jobs
    res_list = client.get("/queue/jobs")
    assert res_list.status_code == 200
    assert len(res_list.json()["jobs"]) == 1

    # Get job details
    res_get = client.get(f"/queue/job/{job_id}")
    assert res_get.status_code == 200
    assert res_get.json()["job_id"] == job_id
    assert res_get.json()["copies"] == 2

    # Get queue status overview
    res_status = client.get("/queue/status")
    assert res_status.status_code == 200
    assert res_status.json()["status"] == "active"

    # Get statistics
    res_stats = client.get("/queue/statistics")
    assert res_stats.status_code == 200
    assert "status_breakdown" in res_stats.json()

    # Cancel job
    res_cancel = client.post(f"/queue/job/{job_id}/cancel")
    assert res_cancel.status_code == 200
    assert res_cancel.json()["success"] is True

    # Delete job
    res_delete = client.delete(f"/queue/job/{job_id}")
    assert res_delete.status_code == 200
    assert res_delete.json()["deleted"] is True
