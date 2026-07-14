"""Repository pattern implementations for Nextora Print Service."""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union
from app.database.session import DatabaseManager
from app.models.entities import (
    ApplicationLogModel,
    AppSettingModel,
    DiscoveredPrinterModel,
    ErrorLogModel,
    PrinterProfileModel,
    PrintHistoryModel,
    PrintJobModel,
)


def _now_iso() -> str:
    """Return current timezone-aware UTC datetime ISO format."""
    return datetime.now(timezone.utc).isoformat()


class PrinterProfileRepository:
    """Repository for managing PrinterProfile entities."""

    def __init__(self, db_mgr: DatabaseManager):
        self.db_mgr = db_mgr

    def save(self, profile: PrinterProfileModel) -> None:
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                if profile.is_default:
                    conn.execute("UPDATE printer_profiles SET is_default = 0")
                conn.execute(
                    """
                    INSERT INTO printer_profiles (
                        name, display_name, printer_type, port_or_path,
                        paper_width_mm, is_default, metadata_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(name) DO UPDATE SET
                        display_name=excluded.display_name,
                        printer_type=excluded.printer_type,
                        port_or_path=excluded.port_or_path,
                        paper_width_mm=excluded.paper_width_mm,
                        is_default=excluded.is_default,
                        metadata_json=excluded.metadata_json,
                        updated_at=excluded.updated_at
                    """,
                    (
                        profile.name,
                        profile.display_name,
                        profile.printer_type,
                        profile.port_or_path,
                        profile.paper_width_mm,
                        1 if profile.is_default else 0,
                        profile.metadata_json,
                        profile.created_at,
                        _now_iso(),
                    ),
                )
        finally:
            conn.close()

    def get_by_name(self, name: str) -> Optional[PrinterProfileModel]:
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute("SELECT * FROM printer_profiles WHERE name = ?", (name,))
            row = cursor.fetchone()
            if not row:
                return None
            return PrinterProfileModel(
                name=row["name"],
                display_name=row["display_name"],
                printer_type=row["printer_type"],
                port_or_path=row["port_or_path"],
                paper_width_mm=row["paper_width_mm"],
                is_default=bool(row["is_default"]),
                metadata_json=row["metadata_json"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
        finally:
            conn.close()

    def get_default(self) -> Optional[PrinterProfileModel]:
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute("SELECT * FROM printer_profiles WHERE is_default = 1")
            row = cursor.fetchone()
            if not row:
                return None
            return PrinterProfileModel(
                name=row["name"],
                display_name=row["display_name"],
                printer_type=row["printer_type"],
                port_or_path=row["port_or_path"],
                paper_width_mm=row["paper_width_mm"],
                is_default=bool(row["is_default"]),
                metadata_json=row["metadata_json"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
        finally:
            conn.close()

    def delete(self, name: str) -> bool:
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM printer_profiles WHERE name = ?", (name,))
                return cursor.rowcount > 0
        finally:
            conn.close()

    def list_all(self) -> List[PrinterProfileModel]:
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute("SELECT * FROM printer_profiles ORDER BY name")
            rows = cursor.fetchall()
            return [
                PrinterProfileModel(
                    name=r["name"],
                    display_name=r["display_name"],
                    printer_type=r["printer_type"],
                    port_or_path=r["port_or_path"],
                    paper_width_mm=r["paper_width_mm"],
                    is_default=bool(r["is_default"]),
                    metadata_json=r["metadata_json"],
                    created_at=r["created_at"],
                    updated_at=r["updated_at"],
                )
                for r in rows
            ]
        finally:
            conn.close()


class DiscoveredPrinterRepository:
    """Repository for managing discovered Windows printers in database."""

    def __init__(self, db_mgr: DatabaseManager):
        self.db_mgr = db_mgr

    def _row_to_model(self, row: Any) -> DiscoveredPrinterModel:
        keys = row.keys()
        return DiscoveredPrinterModel(
            id=row["id"],
            printer_name=row["printer_name"],
            driver_name=row["driver_name"],
            port_name=row["port_name"],
            connection_type=row["connection_type"],
            status=row["status"],
            is_default=bool(row["is_default"]),
            is_online=bool(row["is_online"]),
            is_shared=bool(row["is_shared"]),
            is_physical=bool(row["is_physical"]) if "is_physical" in keys else True,
            is_virtual=bool(row["is_virtual"]) if "is_virtual" in keys else False,
            is_test=bool(row["is_test"]) if "is_test" in keys else False,
            is_discovered=bool(row["is_discovered"]) if "is_discovered" in keys else True,
            printer_capability=row["printer_capability"] if "printer_capability" in keys else "UNKNOWN",
            attributes=row["attributes"],
            location=row["location"],
            comment=row["comment"],
            diagnostic_message=row["diagnostic_message"],
            classification_notes=row["classification_notes"] if "classification_notes" in keys else "",
            last_seen=row["last_seen"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def save_printer(self, printer: DiscoveredPrinterModel) -> DiscoveredPrinterModel:
        """Save or update discovered printer, preventing duplicates by unique printer_name."""
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                if printer.is_default:
                    conn.execute("UPDATE discovered_printers SET is_default = 0")
                now_str = _now_iso()
                conn.execute(
                    """
                    INSERT INTO discovered_printers (
                        printer_name, driver_name, port_name, connection_type,
                        status, is_default, is_online, is_shared,
                        is_physical, is_virtual, is_test, is_discovered,
                        printer_capability, attributes,
                        location, comment, diagnostic_message, classification_notes,
                        last_seen, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(printer_name) DO UPDATE SET
                        driver_name=excluded.driver_name,
                        port_name=excluded.port_name,
                        connection_type=excluded.connection_type,
                        status=excluded.status,
                        is_default=excluded.is_default,
                        is_online=excluded.is_online,
                        is_shared=excluded.is_shared,
                        is_physical=excluded.is_physical,
                        is_virtual=excluded.is_virtual,
                        is_test=excluded.is_test,
                        is_discovered=excluded.is_discovered,
                        printer_capability=excluded.printer_capability,
                        attributes=excluded.attributes,
                        location=excluded.location,
                        comment=excluded.comment,
                        diagnostic_message=excluded.diagnostic_message,
                        classification_notes=excluded.classification_notes,
                        last_seen=excluded.last_seen,
                        updated_at=excluded.updated_at
                    """,
                    (
                        printer.printer_name,
                        printer.driver_name,
                        printer.port_name,
                        printer.connection_type,
                        printer.status,
                        1 if printer.is_default else 0,
                        1 if printer.is_online else 0,
                        1 if printer.is_shared else 0,
                        1 if printer.is_physical else 0,
                        1 if printer.is_virtual else 0,
                        1 if printer.is_test else 0,
                        1 if printer.is_discovered else 0,
                        printer.printer_capability,
                        printer.attributes,
                        printer.location,
                        printer.comment,
                        printer.diagnostic_message,
                        getattr(printer, "classification_notes", ""),
                        printer.last_seen or now_str,
                        printer.created_at or now_str,
                        now_str,
                    ),
                )
            cursor = conn.execute(
                "SELECT * FROM discovered_printers WHERE printer_name = ?",
                (printer.printer_name,),
            )
            row = cursor.fetchone()
            return self._row_to_model(row)
        finally:
            conn.close()

    def update_printer(self, printer: DiscoveredPrinterModel) -> DiscoveredPrinterModel:
        """Update existing printer record."""
        return self.save_printer(printer)

    def get_printer(self, identifier: Union[int, str]) -> Optional[DiscoveredPrinterModel]:
        """Get discovered printer by ID or printer_name."""
        conn = self.db_mgr.get_connection()
        try:
            if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
                cursor = conn.execute(
                    "SELECT * FROM discovered_printers WHERE id = ? OR printer_name = ?",
                    (int(identifier), str(identifier)),
                )
            else:
                cursor = conn.execute(
                    "SELECT * FROM discovered_printers WHERE printer_name = ?",
                    (str(identifier),),
                )
            row = cursor.fetchone()
            if not row:
                return None
            return self._row_to_model(row)
        finally:
            conn.close()

    def get_default_printer(self) -> Optional[DiscoveredPrinterModel]:
        """Return the default discovered Windows printer."""
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute("SELECT * FROM discovered_printers WHERE is_default = 1")
            row = cursor.fetchone()
            if not row:
                return None
            return self._row_to_model(row)
        finally:
            conn.close()

    def get_all_printers(self) -> List[DiscoveredPrinterModel]:
        """Return all discovered printers ordered by printer_name."""
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute("SELECT * FROM discovered_printers ORDER BY printer_name")
            return [self._row_to_model(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    def get_physical_printers(self) -> List[DiscoveredPrinterModel]:
        """Return only physical, non-virtual, non-test printers that are discovered and online."""
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute(
                "SELECT * FROM discovered_printers WHERE is_physical = 1 AND is_virtual = 0 AND is_test = 0 AND is_discovered = 1 ORDER BY printer_name"
            )
            return [self._row_to_model(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    def get_filtered_printers(
        self,
        connection_type: Optional[str] = None,
        is_online: Optional[bool] = None,
        include_virtual: bool = False,
        include_test: bool = False,
        physical_only: bool = False,
    ) -> List[DiscoveredPrinterModel]:
        """Return printers with flexible filtering."""
        conditions = []
        params: list = []

        if physical_only:
            conditions.append("is_physical = 1 AND is_virtual = 0 AND is_test = 0")
        else:
            if not include_virtual:
                conditions.append("is_virtual = 0")
            if not include_test:
                conditions.append("is_test = 0")

        if connection_type:
            conditions.append("connection_type = ?")
            params.append(connection_type)

        if is_online is not None:
            conditions.append("is_online = ?")
            params.append(1 if is_online else 0)

        where = " AND ".join(conditions) if conditions else "1=1"
        sql = f"SELECT * FROM discovered_printers WHERE {where} ORDER BY printer_name"

        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute(sql, params)
            return [self._row_to_model(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    def mark_stale_printers(self, discovered_names: List[str], now_str: str) -> int:
        """Mark printers not found in the current scan as not discovered. Returns count of marked printers."""
        if not discovered_names:
            return 0
        conn = self.db_mgr.get_connection()
        try:
            placeholders = ",".join("?" * len(discovered_names))
            with conn:
                cursor = conn.execute(
                    f"UPDATE discovered_printers SET is_discovered = 0, is_online = 0, status = 'Disconnected', diagnostic_message = 'Printer not found in Windows discovery scan', updated_at = ? WHERE printer_name NOT IN ({placeholders}) AND is_discovered = 1",
                    (now_str, *discovered_names),
                )
                return cursor.rowcount
        finally:
            conn.close()

    def delete_printer(self, printer_name: str) -> bool:
        """Delete a discovered printer by name."""
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM discovered_printers WHERE printer_name = ?", (printer_name,))
                return cursor.rowcount > 0
        finally:
            conn.close()

    def delete_stale_printers(self) -> int:
        """Delete all printers not currently discovered. Returns count."""
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM discovered_printers WHERE is_discovered = 0 AND is_test = 0")
                return cursor.rowcount
        finally:
            conn.close()


class SettingsRepository:
    """Repository for managing application key-value settings in database."""

    def __init__(self, db_mgr: DatabaseManager):
        self.db_mgr = db_mgr

    def set_value(self, key: str, value: Any, description: str = "") -> None:
        serialized = json.dumps(value) if not isinstance(value, str) else value
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO settings (key, value, description, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value=excluded.value,
                        description=excluded.description,
                        updated_at=excluded.updated_at
                    """,
                    (key, serialized, description, _now_iso()),
                )
        finally:
            conn.close()

    def get_value(self, key: str, default: Any = None) -> Any:
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = cursor.fetchone()
            if not row:
                return default
            return row["value"]
        finally:
            conn.close()

    def list_all(self) -> Dict[str, str]:
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute("SELECT key, value FROM settings")
            return {r["key"]: r["value"] for r in cursor.fetchall()}
        finally:
            conn.close()

    def delete(self, key: str) -> bool:
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                cursor = conn.execute("DELETE FROM settings WHERE key = ?", (key,))
                return cursor.rowcount > 0
        finally:
            conn.close()


class PrintJobRepository:
    """Repository for managing PrintJob entities in SQLite."""

    def __init__(self, db_mgr: DatabaseManager):
        self.db_mgr = db_mgr

    def _row_to_model(self, row) -> PrintJobModel:
        keys = row.keys()
        return PrintJobModel(
            job_id=row["job_id"],
            job_type=row["job_type"],
            printer_name=row["printer_name"],
            status=row["status"],
            priority=row["priority"] if "priority" in keys else "Medium",
            copies=row["copies"] if "copies" in keys else 1,
            retry_count=row["retry_count"] if "retry_count" in keys else 0,
            max_retries=row["max_retries"] if "max_retries" in keys else 3,
            error_message=row["error_message"] if "error_message" in keys else "",
            duration_ms=row["duration_ms"] if "duration_ms" in keys else 0,
            payload_json=row["payload_json"],
            created_at=row["created_at"],
            started_at=row["started_at"] if "started_at" in keys else "",
            finished_at=row["finished_at"] if "finished_at" in keys else "",
            scheduled_for=row["scheduled_for"] if "scheduled_for" in keys else "",
            updated_at=row["updated_at"],
        )

    def save_job(self, job: PrintJobModel) -> None:
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO print_jobs (
                        job_id, job_type, printer_name, status, priority, copies, retry_count,
                        max_retries, error_message, duration_ms, payload_json, created_at,
                        started_at, finished_at, scheduled_for, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(job_id) DO UPDATE SET
                        status=excluded.status,
                        priority=excluded.priority,
                        copies=excluded.copies,
                        retry_count=excluded.retry_count,
                        max_retries=excluded.max_retries,
                        error_message=excluded.error_message,
                        duration_ms=excluded.duration_ms,
                        payload_json=excluded.payload_json,
                        started_at=excluded.started_at,
                        finished_at=excluded.finished_at,
                        scheduled_for=excluded.scheduled_for,
                        updated_at=excluded.updated_at
                    """,
                    (
                        job.job_id,
                        job.job_type,
                        job.printer_name,
                        job.status,
                        getattr(job, "priority", "Medium"),
                        getattr(job, "copies", 1),
                        getattr(job, "retry_count", 0),
                        getattr(job, "max_retries", 3),
                        getattr(job, "error_message", ""),
                        getattr(job, "duration_ms", 0),
                        job.payload_json,
                        job.created_at,
                        getattr(job, "started_at", ""),
                        getattr(job, "finished_at", ""),
                        getattr(job, "scheduled_for", ""),
                        _now_iso(),
                    ),
                )
        finally:
            conn.close()

    def get_job(self, job_id: str) -> Optional[PrintJobModel]:
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute("SELECT * FROM print_jobs WHERE job_id = ?", (job_id,))
            row = cursor.fetchone()
            if not row:
                return None
            return self._row_to_model(row)
        finally:
            conn.close()

    def list_jobs(
        self,
        status: Optional[str] = None,
        statuses: Optional[List[str]] = None,
        limit: int = 100,
    ) -> List[PrintJobModel]:
        conn = self.db_mgr.get_connection()
        try:
            if statuses:
                placeholders = ",".join("?" * len(statuses))
                cursor = conn.execute(
                    f"SELECT * FROM print_jobs WHERE status IN ({placeholders}) ORDER BY created_at DESC LIMIT ?",
                    (*statuses, limit),
                )
            elif status:
                cursor = conn.execute(
                    "SELECT * FROM print_jobs WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status, limit),
                )
            else:
                cursor = conn.execute(
                    "SELECT * FROM print_jobs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                )
            return [self._row_to_model(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    def get_ready_jobs(self, limit: int = 20) -> List[PrintJobModel]:
        """Fetch jobs ready to execute ordered by priority and FIFO."""
        now_str = _now_iso()
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute(
                """
                SELECT * FROM print_jobs
                WHERE status IN ('queued', 'waiting', 'retrying', 'pending')
                  AND (scheduled_for = '' OR scheduled_for IS NULL OR scheduled_for <= ?)
                ORDER BY
                  CASE priority
                    WHEN 'High' THEN 1
                    WHEN 'Medium' THEN 2
                    WHEN 'Low' THEN 3
                    ELSE 2
                  END ASC,
                  created_at ASC
                LIMIT ?
                """,
                (now_str, limit),
            )
            return [self._row_to_model(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    def count_by_status(self) -> Dict[str, int]:
        """Count jobs grouped by status."""
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute("SELECT status, COUNT(*) as cnt FROM print_jobs GROUP BY status")
            counts = {
                "created": 0,
                "queued": 0,
                "waiting": 0,
                "printing": 0,
                "completed": 0,
                "failed": 0,
                "cancelled": 0,
                "retrying": 0,
            }
            for row in cursor.fetchall():
                counts[row["status"]] = row["cnt"]
            return counts
        finally:
            conn.close()

    def update_status(self, job_id: str, status: str) -> bool:
        """Update status of an existing print job."""
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                cur = conn.execute(
                    "UPDATE print_jobs SET status = ?, updated_at = ? WHERE job_id = ?",
                    (status, _now_iso(), job_id),
                )
                return cur.rowcount > 0
        finally:
            conn.close()


    def delete_job(self, job_id: str) -> bool:
        """Delete a print job by ID."""
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                cur = conn.execute("DELETE FROM print_jobs WHERE job_id = ?", (job_id,))
                return cur.rowcount > 0
        finally:
            conn.close()



class PrintHistoryRepository:
    """Repository for recording completed or failed job execution history."""

    def __init__(self, db_mgr: DatabaseManager):
        self.db_mgr = db_mgr

    def record_history(self, entry: PrintHistoryModel) -> None:
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO print_history (job_id, printer_name, status, printed_at, duration_ms, details_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry.job_id,
                        entry.printer_name,
                        entry.status,
                        entry.printed_at,
                        entry.duration_ms,
                        entry.details_json,
                    ),
                )
        finally:
            conn.close()

    def list_history(self, limit: int = 50) -> List[PrintHistoryModel]:
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute(
                "SELECT * FROM print_history ORDER BY id DESC LIMIT ?", (limit,)
            )
            return [
                PrintHistoryModel(
                    id=r["id"],
                    job_id=r["job_id"],
                    printer_name=r["printer_name"],
                    status=r["status"],
                    printed_at=r["printed_at"],
                    duration_ms=r["duration_ms"],
                    details_json=r["details_json"],
                )
                for r in cursor.fetchall()
            ]
        finally:
            conn.close()

    def cleanup_old_records(self, cutoff_iso: str) -> int:
        """Delete historical print records older than cutoff_iso timestamp."""
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                cursor = conn.execute(
                    "DELETE FROM print_history WHERE printed_at < ?", (cutoff_iso,)
                )
                return cursor.rowcount
        finally:
            conn.close()


class LogRepository:
    """Repository for persisting structured Error logs and Application logs."""

    def __init__(self, db_mgr: DatabaseManager):
        self.db_mgr = db_mgr

    def record_error(self, err: ErrorLogModel) -> None:
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO error_logs (timestamp, error_type, message, stack_trace, context_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (err.timestamp, err.error_type, err.message, err.stack_trace, err.context_json),
                )
        finally:
            conn.close()

    def record_app_log(self, app_log: ApplicationLogModel) -> None:
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO application_logs (timestamp, level, logger_name, message, details_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        app_log.timestamp,
                        app_log.level,
                        app_log.logger_name,
                        app_log.message,
                        app_log.details_json,
                    ),
                )
        finally:
            conn.close()

    def list_errors(self, limit: int = 50) -> List[ErrorLogModel]:
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute(
                "SELECT * FROM error_logs ORDER BY id DESC LIMIT ?", (limit,)
            )
            return [
                ErrorLogModel(
                    id=r["id"],
                    timestamp=r["timestamp"],
                    error_type=r["error_type"],
                    message=r["message"],
                    stack_trace=r["stack_trace"],
                    context_json=r["context_json"],
                )
                for r in cursor.fetchall()
            ]
        finally:
            conn.close()

    def list_app_logs(self, limit: int = 50) -> List[ApplicationLogModel]:
        conn = self.db_mgr.get_connection()
        try:
            cursor = conn.execute(
                "SELECT * FROM application_logs ORDER BY id DESC LIMIT ?", (limit,)
            )
            return [
                ApplicationLogModel(
                    id=r["id"],
                    timestamp=r["timestamp"],
                    level=r["level"],
                    logger_name=r["logger_name"],
                    message=r["message"],
                    details_json=r["details_json"],
                )
                for r in cursor.fetchall()
            ]
        finally:
            conn.close()

    def cleanup_old_logs(self, cutoff_iso: str) -> int:
        """Delete error and application logs older than cutoff_iso timestamp."""
        conn = self.db_mgr.get_connection()
        try:
            with conn:
                c1 = conn.execute(
                    "DELETE FROM error_logs WHERE timestamp < ?", (cutoff_iso,)
                )
                c2 = conn.execute(
                    "DELETE FROM application_logs WHERE timestamp < ?", (cutoff_iso,)
                )
                return c1.rowcount + c2.rowcount
        finally:
            conn.close()
