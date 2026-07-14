"""Application domain service orchestrating diagnostics, queue, and discovery access."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from app.config.settings import ServiceConfiguration
from app.database.repositories import PrinterProfileRepository, SettingsRepository
from app.diagnostics.system_info import DiagnosticsService
from app.queue.job_manager import PrintJobManager
from app.queue.worker import PrintQueueWorker
from app.schemas.common import HealthResponse, SystemStatusResponse, VersionResponse
from app.services.discovery_service import PrinterDiscoveryService


class AppService:
    """Core application service orchestrating health, diagnostics, queue, and discovery."""

    def __init__(
        self,
        config: ServiceConfiguration,
        diagnostics: DiagnosticsService,
        settings_repo: SettingsRepository,
        printer_repo: PrinterProfileRepository,
        job_manager: Optional[PrintJobManager] = None,
        queue_worker: Optional[PrintQueueWorker] = None,
        discovery_service: Optional[PrinterDiscoveryService] = None,
        history_repo: Optional[Any] = None,
        log_repo: Optional[Any] = None,
        settings_service: Optional[Any] = None,
        validation_service: Optional[Any] = None,
        profile_service: Optional[Any] = None,
        print_engine: Optional[Any] = None,
    ):
        self.config = config
        self.diagnostics = diagnostics
        self.settings_repo = settings_repo
        self.printer_repo = printer_repo
        self.job_manager = job_manager
        self.queue_worker = queue_worker
        self.discovery_service = discovery_service
        self.history_repo = history_repo
        self.log_repo = log_repo
        self.settings_service = settings_service
        self.validation_service = validation_service
        self.profile_service = profile_service

        if print_engine:
            self.print_engine = print_engine
        else:
            from app.services.print_engine import PrintEngine
            from app.services.printer_connection_service import PrinterConnectionService
            from app.services.job_executor import JobExecutor

            conn_service = PrinterConnectionService(profile_service=profile_service)
            job_exec = JobExecutor(
                connection_service=conn_service,
                job_repo=getattr(job_manager, "job_repo", None) if job_manager else None,
                history_repo=history_repo,
            )
            self.print_engine = PrintEngine(
                connection_service=conn_service,
                job_executor=job_exec,
                job_repo=getattr(job_manager, "job_repo", None) if job_manager else None,
                history_repo=history_repo,
            )

        if job_manager and getattr(job_manager, "print_queue", None):
            self.print_queue = job_manager.print_queue
        elif job_manager and getattr(job_manager, "job_repo", None):
            from app.queue.print_queue import PrintQueue
            self.print_queue = PrintQueue(job_manager.job_repo)
        else:
            self.print_queue = None

        from app.routing.routing_engine import PrintRoutingEngine
        self.routing_engine = PrintRoutingEngine()

        # ── Phase 13: Monitoring, Diagnostics & Self-Healing ──────────────────
        from app.monitoring.health_monitor import HealthMonitor
        from app.monitoring.metrics_collector import MetricsCollector
        from app.monitoring.recovery_engine import RecoveryEngine
        from app.monitoring.printer_monitor import PrinterMonitor
        from app.monitoring.diagnostics_reporter import DiagnosticsReporter
        from windows_service.event_log import event_log as _evtlog

        def _on_recovery(result):
            if result.success:
                _evtlog.log_info(f"[Recovery] {result.component}: {result.action.value} — {result.message}")
            else:
                _evtlog.log_warning(f"[Recovery FAILED] {result.component}: {result.action.value} — {result.message}")

        self.recovery_engine = RecoveryEngine(
            app_service=self,
            on_recovery=_on_recovery,
        )

        def _on_health_change(ch):
            from app.monitoring.health_monitor import HealthStatus
            if ch.status == HealthStatus.RED:
                _evtlog.log_error(f"[Health RED] {ch.component}: {ch.message}")
            elif ch.status == HealthStatus.YELLOW:
                _evtlog.log_warning(f"[Health YELLOW] {ch.component}: {ch.message}")
            self.recovery_engine.handle_health_change(ch)

        self.health_monitor = HealthMonitor(
            api_url=f"http://127.0.0.1:{config.app.service_port}",
            app_service=self,
            on_status_change=_on_health_change,
        )

        self.metrics_collector = MetricsCollector(app_service=self)

        self.printer_monitor = PrinterMonitor(
            discovery_service=discovery_service,
            on_state_change=lambda ps: _evtlog.log_info(
                f"[Printer] {ps.printer_name}: {ps.state.value} — {ps.message}"
            ),
        )

        self.diagnostics_reporter = DiagnosticsReporter(
            app_service=self,
            health_monitor=self.health_monitor,
            metrics_collector=self.metrics_collector,
            printer_monitor=self.printer_monitor,
            recovery_engine=self.recovery_engine,
        )

        # Auto-start all monitors (suppressed in test environments)
        _skip = __import__("os").environ.get("NEXTORA_SKIP_MONITORING", "").lower() in ("1", "true", "yes")
        if not _skip:
            self.health_monitor.start()
            self.metrics_collector.start()
            self.printer_monitor.start()

        # ── Phase 14: Auto Update System ──────────────────────────────────
        from app.updater.update_service import UpdateService
        self.update_service = UpdateService(app_service=self)

    def get_health(self) -> HealthResponse:
        """Return basic liveness health probe."""
        return HealthResponse(
            status="ok",
            service=self.config.app.service_name,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    def get_version(self) -> VersionResponse:
        """Return application version metadata."""
        return VersionResponse(
            version="1.0.0",
            service=self.config.app.service_name,
            api_version="v1",
        )

    def get_status(self) -> SystemStatusResponse:
        """Return comprehensive application and database status summary."""
        summary = self.diagnostics.get_system_summary(
            port=self.config.app.service_port,
            localhost_only=self.config.app.localhost_only,
        )
        return SystemStatusResponse(
            status=summary["status"],
            database_connected=summary["database_connected"],
            uptime_seconds=summary["uptime_seconds"],
            service_name=self.config.app.service_name,
            port=self.config.app.service_port,
            localhost_only=self.config.app.localhost_only,
            details={
                "log_level": self.config.logging.level,
                "auto_detect_usb": self.config.printer.auto_detect_usb,
                "worker_active": (
                    self.queue_worker._thread.is_alive()
                    if self.queue_worker and self.queue_worker._thread
                    else False
                ),
            },
        )
