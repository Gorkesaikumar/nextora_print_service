"""Database connection and session management for Nextora Print Service.

Initializes SQLite database tables for Printer Profiles, Discovered Printers, Settings,
Print Jobs, Print History, Error Logs, and Application Logs.
"""

import os
import sqlite3
from typing import Optional


class DatabaseManager:
    """Manages SQLite database initialization, connections, and schema creation."""

    def __init__(self, db_path: Optional[str] = None):
        if not db_path:
            app_data_dir = os.path.join(os.path.expanduser("~"), ".nextora_print_service")
            os.makedirs(app_data_dir, exist_ok=True)
            db_path = os.path.join(app_data_dir, "nextora_print_service.db")

        self.db_path = db_path

    def get_connection(self) -> sqlite3.Connection:
        """Create and return a configured SQLite database connection."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        """Initialize all required tables in the SQLite database."""
        schema_sql = """
        CREATE TABLE IF NOT EXISTS printer_profiles (
            name TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            printer_type TEXT DEFAULT 'windows_raw',
            port_or_path TEXT DEFAULT '',
            paper_width_mm INTEGER DEFAULT 80,
            is_default INTEGER DEFAULT 0,
            metadata_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS discovered_printers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            printer_name TEXT UNIQUE NOT NULL,
            driver_name TEXT NOT NULL DEFAULT '',
            port_name TEXT NOT NULL DEFAULT '',
            connection_type TEXT NOT NULL DEFAULT 'Unknown',
            status TEXT NOT NULL DEFAULT 'Available',
            is_default INTEGER DEFAULT 0,
            is_online INTEGER DEFAULT 1,
            is_shared INTEGER DEFAULT 0,
            is_physical INTEGER DEFAULT 1,
            is_virtual INTEGER DEFAULT 0,
            is_test INTEGER DEFAULT 0,
            is_discovered INTEGER DEFAULT 1,
            printer_capability TEXT NOT NULL DEFAULT 'UNKNOWN',
            attributes INTEGER DEFAULT 0,
            location TEXT DEFAULT '',
            comment TEXT DEFAULT '',
            diagnostic_message TEXT DEFAULT '',
            classification_notes TEXT DEFAULT '',
            last_seen TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            description TEXT DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS print_jobs (
            job_id TEXT PRIMARY KEY,
            job_type TEXT DEFAULT 'receipt',
            printer_name TEXT DEFAULT '',
            status TEXT DEFAULT 'created',
            priority TEXT DEFAULT 'Medium',
            copies INTEGER DEFAULT 1,
            retry_count INTEGER DEFAULT 0,
            max_retries INTEGER DEFAULT 3,
            error_message TEXT DEFAULT '',
            duration_ms INTEGER DEFAULT 0,
            payload_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL,
            started_at TEXT DEFAULT '',
            finished_at TEXT DEFAULT '',
            scheduled_for TEXT DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS print_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT NOT NULL,
            printer_name TEXT DEFAULT '',
            status TEXT DEFAULT 'completed',
            printed_at TEXT NOT NULL,
            duration_ms INTEGER DEFAULT 0,
            details_json TEXT DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS error_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            error_type TEXT DEFAULT 'GENERAL',
            message TEXT NOT NULL,
            stack_trace TEXT DEFAULT '',
            context_json TEXT DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS application_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            level TEXT DEFAULT 'INFO',
            logger_name TEXT DEFAULT 'nextora_print_service',
            message TEXT NOT NULL,
            details_json TEXT DEFAULT '{}'
        );
        """

        conn = self.get_connection()
        try:
            with conn:
                conn.executescript(schema_sql)
                cols = [
                    ("retry_count", "INTEGER DEFAULT 0"),
                    ("priority", "TEXT DEFAULT 'Medium'"),
                    ("copies", "INTEGER DEFAULT 1"),
                    ("max_retries", "INTEGER DEFAULT 3"),
                    ("error_message", "TEXT DEFAULT ''"),
                    ("duration_ms", "INTEGER DEFAULT 0"),
                    ("started_at", "TEXT DEFAULT ''"),
                    ("finished_at", "TEXT DEFAULT ''"),
                    ("scheduled_for", "TEXT DEFAULT ''"),
                ]
                for col_name, col_type in cols:
                    try:
                        conn.execute(f"ALTER TABLE print_jobs ADD COLUMN {col_name} {col_type}")
                    except Exception:
                        pass

                # Add new discovered_printers columns for printer classification
                disc_cols = [
                    ("is_physical", "INTEGER DEFAULT 1"),
                    ("is_virtual", "INTEGER DEFAULT 0"),
                    ("is_test", "INTEGER DEFAULT 0"),
                    ("is_discovered", "INTEGER DEFAULT 1"),
                    ("printer_capability", "TEXT NOT NULL DEFAULT 'UNKNOWN'"),
                    ("classification_notes", "TEXT DEFAULT ''"),
                ]
                for col_name, col_type in disc_cols:
                    try:
                        conn.execute(f"ALTER TABLE discovered_printers ADD COLUMN {col_name} {col_type}")
                    except Exception:
                        pass
        finally:
            conn.close()


    def check_connection(self) -> bool:
        """Verify database connectivity."""
        try:
            conn = self.get_connection()
            with conn:
                conn.execute("SELECT 1")
            conn.close()
            return True
        except Exception:
            return False
