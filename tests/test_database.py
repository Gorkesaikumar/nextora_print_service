"""Unit tests for SQLite database initialization and repositories."""

import os
import tempfile
from app.database import (
    DatabaseManager,
    DiscoveredPrinterRepository,
    LogRepository,
    PrinterProfileRepository,
    PrintHistoryRepository,
    PrintJobRepository,
    SettingsRepository,
)
from app.models.entities import (
    DiscoveredPrinterModel,
    ErrorLogModel,
    PrinterProfileModel,
    PrintHistoryModel,
    PrintJobModel,
)


def test_database_initialization():
    """Verify all tables are initialized correctly in a clean SQLite database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        db = DatabaseManager(db_path=db_path)
        db.init_db()

        assert os.path.exists(db_path)
        assert db.check_connection() is True

        conn = db.get_connection()
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        table_names = [row["name"] for row in cursor.fetchall()]
        conn.close()

        required_tables = {
            "printer_profiles",
            "settings",
            "print_jobs",
            "print_history",
            "error_logs",
            "application_logs",
        }
        assert required_tables.issubset(set(table_names))


def test_repositories_crud():
    """Verify saving and retrieving profiles, settings, jobs, history, and logs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        db = DatabaseManager(db_path=db_path)
        db.init_db()

        # Settings
        settings_repo = SettingsRepository(db)
        settings_repo.set_value("test_key", "test_val")
        assert settings_repo.get_value("test_key") == "test_val"

        # Printer profiles
        printer_repo = PrinterProfileRepository(db)
        profile = PrinterProfileModel(
            name="Thermal_USB",
            display_name="POS Thermal 80mm",
            printer_type="escpos_usb",
            paper_width_mm=80,
            is_default=True,
        )
        printer_repo.save(profile)
        printers = printer_repo.list_all()
        assert len(printers) == 1
        assert printers[0].name == "Thermal_USB"
        assert printer_repo.get_default().name == "Thermal_USB"

        # Print jobs repository
        job_repo = PrintJobRepository(db)
        job = PrintJobModel(
            job_id="job-101",
            job_type="receipt",
            printer_name="Thermal_USB",
            status="pending",
        )
        job_repo.save_job(job)
        loaded_job = job_repo.get_job("job-101")
        assert loaded_job is not None
        assert loaded_job.job_id == "job-101"
        assert len(job_repo.list_jobs()) == 1

        # Print history repository
        history_repo = PrintHistoryRepository(db)
        history_entry = PrintHistoryModel(
            job_id="job-101",
            printer_name="Thermal_USB",
            status="completed",
            duration_ms=150,
        )
        history_repo.record_history(history_entry)
        assert len(history_repo.list_history()) == 1

        # Error logs
        log_repo = LogRepository(db)
        log_repo.record_error(
            ErrorLogModel(
                message="Sample test error",
                error_type="TEST",
            )
        )
        assert len(log_repo.list_errors()) == 1

        # Discovered printers
        disc_repo = DiscoveredPrinterRepository(db)
        disc_printer = DiscoveredPrinterModel(
            printer_name="POS_Thermal_1",
            driver_name="EPSON Driver",
            port_name="USB001",
            connection_type="USB",
            status="Available",
            is_default=True,
        )
        disc_repo.save_printer(disc_printer)
        loaded_disc = disc_repo.get_printer("POS_Thermal_1")
        assert loaded_disc is not None
        assert loaded_disc.connection_type == "USB"
        assert len(disc_repo.get_all_printers()) == 1


def test_retention_cleanup():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_retention.db")
        db = DatabaseManager(db_path=db_path)
        db.init_db()

        history_repo = PrintHistoryRepository(db)
        log_repo = LogRepository(db)

        old_entry = PrintHistoryModel(
            job_id="job-old",
            printed_at="2020-01-01T00:00:00+00:00",
        )
        new_entry = PrintHistoryModel(
            job_id="job-new",
            printed_at="2030-01-01T00:00:00+00:00",
        )
        history_repo.record_history(old_entry)
        history_repo.record_history(new_entry)

        old_err = ErrorLogModel(
            timestamp="2020-01-01T00:00:00+00:00",
            message="Old error",
        )
        log_repo.record_error(old_err)

        deleted_records = history_repo.cleanup_old_records("2025-01-01T00:00:00+00:00")
        assert deleted_records == 1
        assert len(history_repo.list_history()) == 1

        deleted_logs = log_repo.cleanup_old_logs("2025-01-01T00:00:00+00:00")
        assert deleted_logs == 1
        assert len(log_repo.list_errors()) == 0

