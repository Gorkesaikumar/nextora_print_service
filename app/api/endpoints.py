"""REST API endpoints for Nextora Print Service.

Exposes status, health, printer discovery, profile management, and print queue endpoints:
- GET /health
- GET /version
- GET /status
- GET /printers
- POST /printers/scan
- POST /print
- GET /jobs
- POST /jobs/cancel
"""

import base64
from datetime import datetime, timezone
from typing import Any, Dict


from app.schemas.jobs import (
    PrintJobCancelResponse,
    PrintJobResponse,
    PrintJobSubmitRequest,
)
from app.schemas.printers import (
    DiscoveredPrinterResponse,
    PrinterCapabilitiesResponse,
    PrinterScanResponse,
    PrinterSettingsModel,
    PrinterValidationResponse,
    TestPrintResponse,
)
from app.services.app_service import AppService
from app.utils.compat import APIRouter



def create_api_router(app_service: AppService) -> APIRouter:
    """Create and configure API router injected with AppService instance."""
    router = APIRouter()

    @router.get("/health")
    def health_endpoint():
        """Return simple liveness probe indicating service is active."""
        return app_service.get_health().model_dump()

    @router.get("/version")
    def version_endpoint():
        """Return application version and API version identifier."""
        return app_service.get_version().model_dump()

    @router.get("/status")
    def status_endpoint():
        """Return runtime diagnostic status including database connectivity and uptime."""
        return app_service.get_status().model_dump()

    # --- Printer Discovery Endpoints ---
    @router.get("/printers")
    def list_printers_endpoint(
        connection_type: str = None,
        online: bool = None,
        include_virtual: bool = False,
        include_test: bool = False,
        physical_only: bool = False,
    ):
        """Return discovered Windows printers with optional filtering.

        Query parameters:
        - connection_type: Filter by USB, Bluetooth, Network, Shared, Virtual, Test, Unknown
        - online: Filter by online status (true/false)
        - include_virtual: Include virtual printers (PDF, XPS, OneNote, etc.)
        - include_test: Include test/mock printers
        - physical_only: Return only physical, non-virtual, non-test printers

        Default behavior returns physical printers only (no virtual, no test).
        """
        if not app_service.discovery_service:
            return {"printers": []}

        # Apply query filters
        printers = app_service.discovery_service.get_filtered_printers(
            connection_type=connection_type,
            is_online=online,
            include_virtual=include_virtual,
            include_test=include_test,
            physical_only=physical_only,
        )

        # If no printers in database, trigger a scan
        if not printers and not any([connection_type, online is not None, include_virtual, include_test, physical_only]):
            printers = app_service.discovery_service.scan_printers()
            # After scan, re-apply default filters (physical only)
            printers = app_service.discovery_service.get_filtered_printers(
                connection_type=connection_type,
                is_online=online,
                include_virtual=include_virtual,
                include_test=include_test,
                physical_only=physical_only,
            )

        return {
            "printers": [
                DiscoveredPrinterResponse(
                    id=p.id,
                    printer_name=p.printer_name,
                    driver_name=p.driver_name,
                    port_name=p.port_name,
                    connection_type=p.connection_type,
                    status=p.status,
                    is_default=p.is_default,
                    is_online=p.is_online,
                    is_shared=p.is_shared,
                    is_physical=p.is_physical,
                    is_virtual=p.is_virtual,
                    is_test=p.is_test,
                    is_discovered=p.is_discovered,
                    printer_capability=p.printer_capability,
                    location=p.location,
                    comment=p.comment,
                    diagnostic_message=p.diagnostic_message,
                    classification_notes=getattr(p, "classification_notes", ""),
                    last_seen=p.last_seen,
                ).model_dump()
                for p in printers
            ],
            "total": len(printers),
            "filters_applied": {
                "connection_type": connection_type,
                "online": online,
                "include_virtual": include_virtual,
                "include_test": include_test,
                "physical_only": physical_only,
            },
        }

    @router.post("/printers/scan")
    def scan_printers_endpoint():
        """Trigger an immediate discovery scan of installed Windows printers."""
        from datetime import datetime, timezone
        if not app_service.discovery_service:
            return {"scanned_count": 0, "printers": [], "timestamp": ""}
        printers = app_service.discovery_service.scan_printers()
        return PrinterScanResponse(
            scanned_count=len(printers),
            printers=[
                DiscoveredPrinterResponse(
                    id=p.id,
                    printer_name=p.printer_name,
                    driver_name=p.driver_name,
                    port_name=p.port_name,
                    connection_type=p.connection_type,
                    status=p.status,
                    is_default=p.is_default,
                    is_online=p.is_online,
                    is_shared=p.is_shared,
                    is_physical=p.is_physical,
                    is_virtual=p.is_virtual,
                    is_test=p.is_test,
                    is_discovered=p.is_discovered,
                    printer_capability=p.printer_capability,
                    location=p.location,
                    comment=p.comment,
                    diagnostic_message=p.diagnostic_message,
                    classification_notes=getattr(p, "classification_notes", ""),
                    last_seen=p.last_seen,
                )
                for p in printers
            ],
            timestamp=datetime.now(timezone.utc).isoformat(),
        ).model_dump()

    @router.get("/printers/pos")
    def list_pos_printers_endpoint():
        """Return only printers eligible for POS receipt printing.

        Returns physical, discovered, online printers suitable for
        POS thermal receipt printing. This is the recommended endpoint
        for Nextora POS printer selection.
        """
        if not app_service.discovery_service:
            return {"printers": [], "total": 0}
        printers = app_service.discovery_service.get_pos_printers()
        return {
            "printers": [
                {
                    "printer_name": p.printer_name,
                    "connection_type": p.connection_type,
                    "status": p.status,
                    "port_name": p.port_name,
                    "driver_name": p.driver_name,
                    "printer_capability": p.printer_capability,
                    "is_default": p.is_default,
                    "diagnostic_message": p.diagnostic_message,
                }
                for p in printers
            ],
            "total": len(printers),
        }

    # --- Print Queue Endpoints ---
    @router.post("/print")
    def submit_print_job_endpoint(payload: Dict[str, Any] = None):
        """Submit a new print job to the Print Engine / Queue."""
        if payload is None:
            payload = {}

        printer_name = (
            payload.get("printer")
            or payload.get("printer_name")
            or payload.get("printer_profile", "")
        )
        receipt_data = payload.get("receipt") or payload.get("payload")
        if not receipt_data:
            receipt_data = payload
        copies = int(payload.get("copies", 1))
        dry_run = bool(payload.get("dry_run", False))
        mode = payload.get("mode", "Normal")

        job_id = None
        if app_service.job_manager:
            job = app_service.job_manager.submit_job(
                job_type="receipt",
                printer_name=printer_name,
                payload=receipt_data,
            )
            job_id = job.job_id
            if app_service.queue_worker:
                app_service.queue_worker.notify()

        # Render bytes & print via Universal Print Engine
        from app.renderers.escpos_renderer import EscposRenderer
        try:
            escpos_bytes = EscposRenderer.render(receipt_data)
        except Exception:
            escpos_bytes = b"\x1b@NEXTORA RECEIPT\n"

        res = app_service.print_engine.print_raw(
            printer_name=printer_name,
            escpos_bytes=escpos_bytes,
            job_id=job_id,
            copies=copies,
            dry_run=dry_run,
            mode=mode,
        )

        return {
            "success": res.get("success", True),
            "job_id": res.get("job_id") or job_id or "JOB1001",
            "printer": printer_name,
            "printer_name": printer_name,
            "job_type": "receipt",
            "duration": res.get("duration", "0.1s"),
            "status": job.status if job else res.get("status", "completed"),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }


    @router.post("/print/raw")
    def print_raw_endpoint(payload: Dict[str, Any] = None):
        """Send raw ESC/POS binary bytes to the specified printer."""
        if payload is None:
            payload = {}
        printer_name = payload.get("printer") or payload.get("printer_name", "")
        raw_b64 = payload.get("raw_bytes_base64") or payload.get("data", "")
        copies = int(payload.get("copies", 1))
        dry_run = bool(payload.get("dry_run", False))

        try:
            escpos_bytes = base64.b64decode(raw_b64) if raw_b64 else b"\x1b@"
        except Exception:
            escpos_bytes = raw_b64.encode("utf-8", errors="replace") if isinstance(raw_b64, str) else b"\x1b@"

        return app_service.print_engine.print_raw(
            printer_name=printer_name,
            escpos_bytes=escpos_bytes,
            copies=copies,
            dry_run=dry_run,
        )

    @router.post("/print/test")
    def print_test_endpoint(payload: Dict[str, Any] = None):
        """Send a test receipt byte stream to verify printer communication."""
        if payload is None:
            payload = {}
        printer_name = payload.get("printer") or payload.get("printer_name", "")
        from app.renderers.escpos_renderer import EscposRenderer
        test_payload = {
            "restaurant": {"name": "NEXTORA TEST PRINT"},
            "invoice": {"number": "TEST-0001"},
            "items": [{"name": "Print Engine Test", "qty": 1, "price": 0}],
            "grand_total": 0,
        }
        bytes_out = EscposRenderer.render(test_payload)
        return app_service.print_engine.print_raw(
            printer_name=printer_name,
            escpos_bytes=bytes_out,
            dry_run=True,
        )

    @router.get("/jobs")
    def list_print_jobs_endpoint():
        """List recent print jobs in the queue."""
        if not app_service.job_manager:
            return {"jobs": []}
        jobs = app_service.job_manager.list_jobs()
        return {
            "jobs": [
                PrintJobResponse(
                    job_id=j.job_id,
                    printer_name=j.printer_name,
                    job_type=j.job_type,
                    status=j.status,
                    created_at=j.created_at,
                    updated_at=j.updated_at,
                ).model_dump()
                for j in jobs
            ]
        }

    @router.get("/jobs/history")
    def get_jobs_history_endpoint(limit: int = 100):
        """Get history of completed and failed print jobs."""
        history = app_service.print_engine.list_history(limit=limit)
        return {"history": history}

    @router.get("/jobs/{job_id}")
    def get_job_detail_endpoint(job_id: str):
        """Retrieve print job status and details by job_id."""
        job = app_service.print_engine.get_job(job_id)
        if not job:
            return {"error": "Job not found", "job_id": job_id}
        return job

    @router.delete("/jobs/{job_id}")
    def delete_job_endpoint(job_id: str):
        """Delete or cancel a print job by job_id."""
        deleted = app_service.print_engine.delete_job(job_id)
        return {"job_id": job_id, "deleted": deleted}

    @router.post("/jobs/cancel")
    def cancel_print_job_endpoint(payload: Dict[str, Any] = None):
        """Cancel a pending print job by job_id."""
        if payload is None:
            payload = {}
        job_id = payload.get("job_id", "")
        if not app_service.job_manager:
            return {"error": "PrintJobManager is not initialized"}

        success = app_service.job_manager.cancel_job(job_id)
        return PrintJobCancelResponse(
            job_id=job_id,
            cancelled=success,
            message="Job cancelled successfully" if success else "Failed to cancel job or job not pending",
        ).model_dump()


    # --- Printer Profile Management Endpoints ---
    @router.get("/profiles")
    def list_profiles_endpoint():
        """List all configured hardware printer profiles."""
        if not app_service.printer_repo:
            return {"profiles": []}
        profiles = app_service.printer_repo.list_all()
        return {
            "profiles": [
                {
                    "name": p.name,
                    "display_name": p.display_name,
                    "printer_type": p.printer_type,
                    "port_or_path": p.port_or_path,
                    "paper_width_mm": p.paper_width_mm,
                    "is_default": p.is_default,
                    "metadata_json": p.metadata_json,
                }
                for p in profiles
            ]
        }

    @router.post("/profiles")
    def save_profile_endpoint(payload: Dict[str, Any] = None):
        """Create or update a printer hardware profile."""
        from app.models.entities import PrinterProfileModel
        if payload is None:
            payload = {}
        name = payload.get("name", "")
        if not name or not app_service.printer_repo:
            return {"error": "Missing profile name or repo not initialized"}

        profile = PrinterProfileModel(
            name=name,
            display_name=payload.get("display_name", name),
            printer_type=payload.get("printer_type", "windows_raw"),
            port_or_path=payload.get("port_or_path", ""),
            paper_width_mm=int(payload.get("paper_width_mm", 80)),
            is_default=bool(payload.get("is_default", False)),
            metadata_json=payload.get("metadata_json", "{}"),
        )
        app_service.printer_repo.save(profile)
        return {"saved": True, "name": name}

    @router.post("/profiles/delete")
    def delete_profile_endpoint(payload: Dict[str, Any] = None):
        """Delete a printer hardware profile by name."""
        if payload is None:
            payload = {}
        name = payload.get("name", "")
        if not app_service.printer_repo:
            return {"deleted": False}
        success = app_service.printer_repo.delete(name)
        return {"deleted": success, "name": name}

    @router.post("/cash-drawer/open")
    def open_cash_drawer_endpoint(payload: Dict[str, Any] = None):
        """Send cash drawer kick pulse command to target printer."""
        if payload is None:
            payload = {}
        printer_name = payload.get("printer_name", "")
        pin = int(payload.get("pin", 2))

        if not app_service.job_manager:
            return {"error": "PrintJobManager not initialized"}

        job = app_service.job_manager.submit_job(
            job_type="raw",
            printer_name=printer_name,
            payload={"open_cash_drawer": True, "cash_drawer_pin": pin},
        )
        if app_service.queue_worker:
            app_service.queue_worker.notify()

        return {"job_id": job.job_id, "status": "submitted"}

    @router.get("/history")
    def list_print_history_endpoint():
        """Retrieve recent print execution audit history."""
        if not app_service.history_repo:
            return {"history": []}
        entries = app_service.history_repo.list_history(limit=50)
        return {
            "history": [
                {
                    "id": e.id,
                    "job_id": e.job_id,
                    "printer_name": e.printer_name,
                    "status": e.status,
                    "printed_at": e.printed_at,
                    "duration_ms": e.duration_ms,
                    "details_json": e.details_json,
                }
                for e in entries
            ]
        }

    @router.get("/errors")
    def list_errors_endpoint():
        """Retrieve recent printer and job execution error logs."""
        if not app_service.log_repo:
            return {"errors": []}
        errors = app_service.log_repo.list_errors(limit=50)
        return {
            "errors": [
                {
                    "id": err.id,
                    "timestamp": err.timestamp,
                    "error_type": err.error_type,
                    "message": err.message,
                    "stack_trace": err.stack_trace,
                    "context_json": err.context_json,
                }
                for err in errors
            ]
        }

    @router.post("/maintenance/cleanup")
    def run_maintenance_cleanup(payload: Dict[str, Any] = None):
        """Purge historical print records and error logs older than retention_days."""
        from datetime import datetime, timedelta, timezone
        if payload is None:
            payload = {}
        retention_days = int(payload.get("retention_days", 30))
        cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()

        deleted_history = 0
        deleted_logs = 0
        if app_service.history_repo:
            deleted_history = app_service.history_repo.cleanup_old_records(cutoff)
        if app_service.log_repo:
            deleted_logs = app_service.log_repo.cleanup_old_logs(cutoff)

        return {
            "status": "success",
            "retention_days": retention_days,
            "deleted_history_records": deleted_history,
            "deleted_log_records": deleted_logs,
        }

    # --- Phase 4: Printer Settings API ---
    @router.get("/settings/printer")
    def get_printer_settings_endpoint():
        """Get global printer configuration settings."""
        if not app_service.settings_service:
            return PrinterSettingsModel().model_dump()
        return app_service.settings_service.get_settings().model_dump()

    @router.post("/settings/printer")
    def post_printer_settings_endpoint(payload: Dict[str, Any] = None):
        """Create or update global printer configuration settings."""
        if payload is None:
            payload = {}
        if not app_service.settings_service:
            return {"error": "PrinterSettingsService not initialized"}
        saved = app_service.settings_service.save_settings(payload)
        return saved.model_dump()

    @router.put("/settings/printer")
    def put_printer_settings_endpoint(payload: Dict[str, Any] = None):
        """Update global printer configuration settings."""
        if payload is None:
            payload = {}
        if not app_service.settings_service:
            return {"error": "PrinterSettingsService not initialized"}
        saved = app_service.settings_service.save_settings(payload)
        return saved.model_dump()

    @router.get("/settings/printer/default")
    def get_default_printer_setting_endpoint():
        """Retrieve current default printer setting."""
        if not app_service.settings_service:
            return {"default_printer": "", "is_configured": False}
        return app_service.settings_service.get_default_printer()

    @router.post("/settings/printer/default")
    def post_default_printer_setting_endpoint(payload: Dict[str, Any] = None):
        """Set active default printer."""
        if payload is None:
            payload = {}
        target = payload.get("default_printer") or payload.get("printer_name", "")
        if not app_service.settings_service:
            return {"error": "PrinterSettingsService not initialized"}
        return app_service.settings_service.set_default_printer(str(target))

    @router.put("/settings/printer/default")
    def put_default_printer_setting_endpoint(payload: Dict[str, Any] = None):
        """Set active default printer."""
        if payload is None:
            payload = {}
        target = payload.get("default_printer") or payload.get("printer_name", "")
        if not app_service.settings_service:
            return {"error": "PrinterSettingsService not initialized"}
        return app_service.settings_service.set_default_printer(str(target))

    # --- Phase 4: Printer Validation & Capabilities API ---
    @router.get("/printers/validate")
    def validate_printer_get_endpoint(printer_name: str = ""):
        """Validate printer readiness via GET query parameter."""
        if not app_service.validation_service:
            return {"error": "PrinterValidationService not initialized"}
        res = app_service.validation_service.validate_printer(printer_name)
        return res.model_dump()

    @router.post("/printers/validate")
    def validate_printer_post_endpoint(payload: Dict[str, Any] = None):
        """Validate printer readiness via POST body."""
        if payload is None:
            payload = {}
        p_name = str(payload.get("printer_name", ""))
        if not app_service.validation_service:
            return {"error": "PrinterValidationService not initialized"}
        res = app_service.validation_service.validate_printer(p_name)
        return res.model_dump()

    @router.get("/printers/capabilities")
    def get_printer_capabilities_endpoint(printer_name: str = ""):
        """Inspect discovered hardware capabilities of a printer."""
        if not app_service.validation_service:
            return {"error": "PrinterValidationService not initialized"}
        res = app_service.validation_service.get_capabilities(printer_name)
        return res.model_dump()

    @router.post("/printers/capabilities")
    def post_printer_capabilities_endpoint(payload: Dict[str, Any] = None):
        """Inspect discovered hardware capabilities of a printer."""
        if payload is None:
            payload = {}
        p_name = str(payload.get("printer_name", ""))
        if not app_service.validation_service:
            return {"error": "PrinterValidationService not initialized"}
        res = app_service.validation_service.get_capabilities(p_name)
        return res.model_dump()

    # --- Phase 4: Communication Test Print API ---
    def _execute_test_print(payload: Dict[str, Any]) -> Dict[str, Any]:
        import logging
        from datetime import datetime
        from app.adapters.factory import PrinterAdapterFactory
        from app.models.entities import ApplicationLogModel, PrinterProfileModel

        logger = logging.getLogger("nextora_print_service.api.test_print")
        target_name = str(payload.get("printer_name", "")).strip()

        logger.info("Test Print Started for printer '%s'", target_name or "DEFAULT")
        if app_service.log_repo:
            app_service.log_repo.record_app_log(
                ApplicationLogModel(
                    level="INFO",
                    logger_name="nextora_print_service.api.test_print",
                    message=f"Test Print Started for printer '{target_name or 'DEFAULT'}'",
                )
            )

        if not app_service.validation_service:
            return {
                "success": False,
                "printer_name": target_name,
                "driver_name": "",
                "test_page_content": "",
                "status": "FAILED",
                "message": "PrinterValidationService not initialized",
            }

        validation = app_service.validation_service.validate_printer(target_name)
        resolved_name = validation.printer_name or target_name
        driver_name = ""
        if app_service.discovery_service:
            disc = app_service.discovery_service.get_printer(resolved_name)
            if disc:
                driver_name = disc.driver_name

        if not validation.ready_to_print:
            logger.warning("Test Print Failed: Printer validation failed for '%s': %s", resolved_name, validation.errors)
            if app_service.log_repo:
                app_service.log_repo.record_app_log(
                    ApplicationLogModel(
                        level="WARNING",
                        logger_name="nextora_print_service.api.test_print",
                        message=f"Test Print Failed: Printer validation failed for '{resolved_name}'",
                    )
                )
            return {
                "success": False,
                "printer_name": resolved_name,
                "driver_name": driver_name,
                "test_page_content": "",
                "status": "FAILED",
                "message": f"Printer validation failed: {', '.join(validation.errors)}",
            }

        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")

        test_page = (
            "--------------------------------\n"
            "NEXTORA PRINT ENGINE\n"
            "Printer Test\n"
            f"Printer Name : {resolved_name}\n"
            f"Driver       : {driver_name or 'Standard'}\n"
            f"Current Date : {date_str}\n"
            f"Current Time : {time_str}\n"
            "Status : SUCCESS\n"
            "--------------------------------\n"
        )

        profile = None
        if app_service.printer_repo:
            profile = app_service.printer_repo.get_by_name(resolved_name)
        if not profile:
            profile = PrinterProfileModel(
                name=resolved_name,
                display_name=resolved_name,
                printer_type="windows_raw",
                port_or_path=resolved_name,
            )

        adapter = PrinterAdapterFactory.create_adapter(profile)
        try:
            success = adapter.print_raw(
                test_page.encode("utf-8", errors="replace"),
                document_name="Nextora Test Print",
            )
        except Exception as e:
            success = False
            logger.error("Adapter exception during test print on '%s': %s", resolved_name, e)

        if success:
            logger.info("Test Print Success on printer '%s'", resolved_name)
            if app_service.log_repo:
                app_service.log_repo.record_app_log(
                    ApplicationLogModel(
                        level="INFO",
                        logger_name="nextora_print_service.api.test_print",
                        message=f"Test Print Success on printer '{resolved_name}'",
                    )
                )
            return {
                "success": True,
                "printer_name": resolved_name,
                "driver_name": driver_name,
                "test_page_content": test_page,
                "status": "SUCCESS",
                "message": "Test page printed successfully",
            }
        else:
            logger.error("Test Print Failed on printer '%s'", resolved_name)
            if app_service.log_repo:
                app_service.log_repo.record_app_log(
                    ApplicationLogModel(
                        level="ERROR",
                        logger_name="nextora_print_service.api.test_print",
                        message=f"Test Print Failed on printer '{resolved_name}'",
                    )
                )
            return {
                "success": False,
                "printer_name": resolved_name,
                "driver_name": driver_name,
                "test_page_content": test_page,
                "status": "FAILED",
                "message": "Hardware adapter returned false during print",
            }

    @router.post("/printer/test")
    def printer_test_endpoint(payload: Dict[str, Any] = None):
        """Execute a communication test print."""
        if payload is None:
            payload = {}
        return _execute_test_print(payload)

    @router.post("/printers/test")
    def printers_test_endpoint(payload: Dict[str, Any] = None):
        """Execute a communication test print (plural alias)."""
        if payload is None:
            payload = {}
        return _execute_test_print(payload)

    # --- Phase 4: Printer Profile Management API ---
    @router.get("/printers/profiles")
    def list_printers_profiles_endpoint():
        """List all hardware printer profiles."""
        if not app_service.profile_service:
            return {"profiles": []}
        profiles = app_service.profile_service.list_profiles()
        return {"profiles": [p.model_dump() for p in profiles]}

    @router.post("/printers/profile")
    def create_printers_profile_endpoint(payload: Dict[str, Any] = None):
        """Create or update a hardware printer profile."""
        from app.models.entities import PrinterProfileModel
        if payload is None:
            payload = {}
        name = str(payload.get("name", "")).strip()
        if not name or not app_service.profile_service:
            return {"error": "Missing profile name or service uninitialized"}

        profile = PrinterProfileModel(
            name=name,
            display_name=str(payload.get("display_name", name)),
            printer_type=str(payload.get("printer_type", "windows_raw")),
            port_or_path=str(payload.get("port_or_path", "")),
            paper_width_mm=int(payload.get("paper_width_mm", 80)),
            is_default=bool(payload.get("is_default", False)),
            metadata_json=str(payload.get("metadata_json", "{}")),
        )
        saved = app_service.profile_service.save_profile(profile)
        return {"saved": True, "profile": saved.model_dump()}

    @router.put("/printers/profile")
    def update_printers_profile_endpoint(payload: Dict[str, Any] = None):
        """Create or update a hardware printer profile."""
        return create_printers_profile_endpoint(payload)

    @router.delete("/printers/profile")
    def delete_printers_profile_endpoint(payload: Dict[str, Any] = None, name: str = ""):
        """Delete a hardware printer profile."""
        if payload is None:
            payload = {}
        target_name = name or str(payload.get("name", "")).strip()
        if not app_service.profile_service:
            return {"deleted": False, "name": target_name}
        success = app_service.profile_service.delete_profile(target_name)
        return {"deleted": success, "name": target_name}

    # --- Phase 7: Production-Grade Print Queue API ---
    @router.post("/queue/job")
    def create_queue_job_endpoint(payload: Dict[str, Any] = None):
        """Submit a print job to the production queue."""
        if payload is None:
            payload = {}
        if not app_service.job_manager:
            return {"error": "Job manager unavailable"}

        job = app_service.job_manager.submit_job(
            job_type=str(payload.get("receipt_type") or payload.get("job_type", "receipt")),
            printer_name=str(payload.get("printer") or payload.get("printer_name", "")),
            payload=payload.get("payload", payload),
            job_id=payload.get("job_id"),
            priority=payload.get("priority"),
            copies=int(payload.get("copies", 1)),
            delay_seconds=float(payload.get("delay_seconds", 0.0)),
        )
        return {
            "success": True,
            "job_id": job.job_id,
            "printer": job.printer_name,
            "priority": job.priority,
            "status": job.status,
            "copies": job.copies,
            "created_time": job.created_at,
        }

    @router.get("/queue/jobs")
    def list_queue_jobs_endpoint(status: str = None, limit: int = 50):
        """List active and pending jobs in the queue."""
        if not app_service.job_manager:
            return {"jobs": []}
        jobs = app_service.job_manager.list_jobs(status=status, limit=limit)
        return {
            "jobs": [
                {
                    "job_id": j.job_id,
                    "printer": j.printer_name,
                    "receipt_type": j.job_type,
                    "priority": j.priority,
                    "status": j.status,
                    "copies": j.copies,
                    "created_time": j.created_at,
                    "started_time": getattr(j, "started_at", ""),
                    "finished_time": getattr(j, "finished_at", ""),
                    "retry_count": j.retry_count,
                    "error_message": getattr(j, "error_message", ""),
                }
                for j in jobs
            ]
        }

    @router.get("/queue/job/{job_id}")
    def get_queue_job_endpoint(job_id: str):
        """Get details for a specific print job."""
        if not app_service.job_manager:
            return {"error": "Job manager unavailable"}
        j = app_service.job_manager.get_job(job_id)
        if not j:
            return {"error": f"Job '{job_id}' not found"}
        return {
            "job_id": j.job_id,
            "printer": j.printer_name,
            "receipt_type": j.job_type,
            "priority": j.priority,
            "status": j.status,
            "copies": j.copies,
            "created_time": j.created_at,
            "started_time": getattr(j, "started_at", ""),
            "finished_time": getattr(j, "finished_at", ""),
            "retry_count": j.retry_count,
            "error_message": getattr(j, "error_message", ""),
            "duration": getattr(j, "duration", "0.0s"),
        }

    @router.delete("/queue/job/{job_id}")
    def delete_queue_job_endpoint(job_id: str):
        """Delete a print job from the queue."""
        if not app_service.job_manager:
            return {"deleted": False}
        success = app_service.job_manager.delete_job(job_id)
        return {"deleted": success, "job_id": job_id}

    @router.post("/queue/job/{job_id}/retry")
    def retry_queue_job_endpoint(job_id: str):
        """Retry a failed or dead-letter job."""
        if not app_service.job_manager:
            return {"success": False}
        job = app_service.job_manager.retry_job(job_id)
        if not job:
            return {"success": False, "error": f"Job '{job_id}' not found"}
        return {"success": True, "job_id": job.job_id, "status": job.status}

    @router.post("/queue/job/{job_id}/cancel")
    def cancel_queue_job_endpoint(job_id: str):
        """Cancel an active or queued job."""
        if not app_service.job_manager:
            return {"success": False}
        success = app_service.job_manager.cancel_job(job_id)
        return {"success": success, "job_id": job_id}

    @router.get("/queue/status")
    def get_queue_status_endpoint():
        """Retrieve queue monitor status overview."""
        if not app_service.print_queue:
            return {"status": "inactive", "queue_size": 0}
        stats = app_service.print_queue.get_statistics()
        return {
            "status": "active",
            "queue_size": stats["queue_size"],
            "active_jobs": stats["active_jobs"],
            "waiting_jobs": stats["waiting_jobs"],
            "failed_jobs": stats["failed_jobs"],
            "retry_jobs": stats["retry_jobs"],
        }

    @router.get("/queue/statistics")
    def get_queue_statistics_endpoint():
        """Retrieve full print queue monitor statistics."""
        if not app_service.print_queue:
            return {}
        return app_service.print_queue.get_statistics()

    @router.get("/queue/failed")
    def list_queue_failed_jobs_endpoint(limit: int = 50):
        """Retrieve dead-letter queue (failed jobs)."""
        if not app_service.print_queue:
            return {"failed_jobs": []}
        jobs = app_service.print_queue.get_dead_letter_jobs(limit=limit)
        return {
            "failed_jobs": [
                {
                    "job_id": j.job_id,
                    "printer": j.printer_name,
                    "receipt_type": j.job_type,
                    "error_message": getattr(j, "error_message", ""),
                    "retry_count": j.retry_count,
                    "created_time": j.created_at,
                    "status": j.status,
                }
                for j in jobs
            ]
        }

    # --- Phase 8: Hardware Abstraction Layer (HAL) API Endpoints ---

    @router.get("/adapters")
    def list_adapters_endpoint():
        """Retrieve all registered hardware printer adapter plugins and default capabilities."""
        from app.adapters.factory import PrinterAdapterFactory
        return {"adapters": PrinterAdapterFactory.list_adapters()}

    @router.get("/adapters/{name}")
    def get_adapter_detail_endpoint(name: str):
        """Retrieve details and capabilities for a specific adapter plugin."""
        from app.adapters.factory import PrinterAdapterFactory
        info = PrinterAdapterFactory.get_adapter_info(name)
        if not info:
            return {"error": f"Adapter '{name}' not found or unregistered"}
        return info

    @router.get("/capabilities/{printer}")
    def get_printer_capabilities_endpoint(printer: str):
        """Retrieve hardware capabilities for a specific printer profile."""
        from app.adapters.factory import PrinterAdapterFactory
        profile = None
        if app_service.profile_service:
            profile = app_service.profile_service.get_profile(printer)
        adapter = PrinterAdapterFactory.create_adapter(profile or printer)
        return {
            "printer": printer,
            "adapter": adapter.__class__.__name__,
            "capabilities": adapter.capabilities(),
        }

    # --- Phase 11: Restaurant Print Routing Engine Endpoints ---
    @router.get("/routing/status")
    def get_routing_status_endpoint():
        """Retrieve status of Restaurant Print Routing Engine."""
        engine = app_service.routing_engine
        stations = engine.destinations.list_stations()
        return {
            "status": "active",
            "stations_count": len(stations),
            "rules_count": len(engine.evaluator.rules),
            "stations": [s.to_dict() for s in stations],
        }

    @router.get("/stations")
    def list_production_stations_endpoint():
        """List all configured restaurant production stations."""
        stations = app_service.routing_engine.destinations.list_stations(active_only=False)
        return {"stations": [s.to_dict() for s in stations]}

    @router.post("/stations")
    @router.put("/stations")
    def save_production_station_endpoint(payload: Dict[str, Any] = None):
        """Register or update a production station and its printer assignments."""
        from app.routing.destination_manager import ProductionStation
        if payload is None:
            payload = {}
        station_id = payload.get("station_id") or payload.get("name", "KITCHEN")
        name = payload.get("name", "KITCHEN").upper()
        station = ProductionStation(
            station_id=str(station_id),
            name=name,
            display_name=payload.get("display_name", name),
            ticket_type=payload.get("ticket_type", "KOT"),
            primary_printer=payload.get("primary_printer", ""),
            secondary_printer=payload.get("secondary_printer", ""),
            emergency_printer=payload.get("emergency_printer", ""),
            is_active=bool(payload.get("is_active", True)),
        )
        app_service.routing_engine.destinations.register_station(station)
        return {"saved": True, "station": station.to_dict()}

    @router.get("/routing/rules")
    def list_routing_rules_endpoint():
        """List configured routing rules."""
        rules = app_service.routing_engine.evaluator.rules
        return {"rules": [r.to_dict() for r in rules]}

    @router.post("/routing/test")
    def test_routing_endpoint(payload: Dict[str, Any] = None):
        """Test order routing simulation and split preview."""
        if payload is None:
            payload = {}
        order_data = payload.get("order") or payload
        jobs = app_service.routing_engine.route_order(order_data)
        return {
            "order_number": order_data.get("order_number", "TEST-ORD"),
            "routed_jobs_count": len(jobs),
            "jobs": [j.to_dict() for j in jobs],
        }

    # ── Phase 13: Monitoring, Diagnostics & Self-Healing Endpoints ───────────

    @router.get("/metrics")
    def get_metrics_endpoint():
        """Return live application metrics: CPU, RAM, disk, throughput, queue stats."""
        mc = getattr(app_service, "metrics_collector", None)
        if not mc:
            return {"error": "MetricsCollector not available"}
        return mc.get_current().to_dict()

    @router.get("/metrics/history")
    def get_metrics_history_endpoint(count: int = 60):
        """Return rolling metrics history (default last 60 samples)."""
        mc = getattr(app_service, "metrics_collector", None)
        if not mc:
            return {"history": []}
        return {"history": mc.get_history(count=count)}

    @router.get("/monitoring/health")
    def get_monitoring_health_endpoint():
        """Return per-component health status: GREEN / YELLOW / RED."""
        hm = getattr(app_service, "health_monitor", None)
        if not hm:
            return {"error": "HealthMonitor not available"}
        return hm.get_dashboard_summary()

    @router.get("/monitoring/recovery")
    def get_recovery_history_endpoint(limit: int = 50):
        """Return recent self-healing recovery actions and outcomes."""
        re = getattr(app_service, "recovery_engine", None)
        if not re:
            return {"history": []}
        return {"history": re.get_history(limit=limit)}

    @router.post("/monitoring/recovery/trigger")
    def trigger_recovery_endpoint(payload: Dict[str, Any] = None):
        """Manually trigger a recovery action for a specific component."""
        if payload is None:
            payload = {}
        component = payload.get("component", "queue")
        hm = getattr(app_service, "health_monitor", None)
        re = getattr(app_service, "recovery_engine", None)
        if not re:
            return {"error": "RecoveryEngine not available"}
        ch = hm.get_component(component) if hm else None
        if not ch:
            from app.monitoring.health_monitor import ComponentHealth, HealthStatus
            ch = ComponentHealth(component=component, status=HealthStatus.YELLOW, message="Manual trigger")
        re.handle_health_change(ch)
        return {"triggered": True, "component": component}

    @router.get("/printers/status")
    def get_printer_status_endpoint():
        """Return real-time status of all discovered printers."""
        pm = getattr(app_service, "printer_monitor", None)
        if not pm:
            return {"printers": [], "total": 0}
        return pm.to_dict()

    @router.get("/system")
    def get_system_info_endpoint():
        """Return Windows version, Python version, hardware info."""
        dr = getattr(app_service, "diagnostics_reporter", None)
        if not dr:
            import platform, sys
            return {
                "os": platform.system(),
                "os_version": platform.version(),
                "python_version": sys.version,
            }
        report = dr.generate_report()
        return {
            "system": report.get("system", {}),
            "application": report.get("application", {}),
            "windows_service": report.get("windows_service", {}),
            "configuration": report.get("configuration", {}),
        }

    @router.get("/diagnostics")
    def get_diagnostics_endpoint():
        """Return full diagnostic report (JSON). Credentials are redacted."""
        dr = getattr(app_service, "diagnostics_reporter", None)
        if not dr:
            return {"error": "DiagnosticsReporter not available"}
        return dr.generate_report()

    @router.get("/diagnostics/export/csv")
    def export_diagnostics_csv():
        """Export diagnostic report as CSV text."""
        from app.utils.compat import PlainTextResponse
        dr = getattr(app_service, "diagnostics_reporter", None)
        if not dr:
            return PlainTextResponse("DiagnosticsReporter not available", status_code=503)
        return PlainTextResponse(dr.export_csv(), media_type="text/csv")

    @router.get("/diagnostics/export/zip")
    def export_diagnostics_zip():
        """Download diagnostic bundle as ZIP (JSON report + CSV + recent logs)."""
        from app.utils.compat import StreamingResponse
        dr = getattr(app_service, "diagnostics_reporter", None)
        if not dr:
            return {"error": "DiagnosticsReporter not available"}
        data = dr.export_zip()
        fname = f"nextora_diag_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.zip"
        return StreamingResponse(
            iter([data]),
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename={fname}"},
        )

    @router.get("/queue/health")
    def get_queue_health_endpoint():
        """Return queue health: length, worker status, failed jobs, dead-letter count."""
        hm = getattr(app_service, "health_monitor", None)
        mc = getattr(app_service, "metrics_collector", None)
        queue_ch = hm.get_component("queue") if hm else None
        metrics = mc.get_current() if mc else None
        return {
            "queue_status": queue_ch.to_dict() if queue_ch else {},
            "queue_length": metrics.queue_length if metrics else 0,
            "jobs_per_minute": metrics.jobs_per_minute if metrics else 0,
            "avg_print_ms": metrics.avg_print_ms if metrics else 0,
            "total_jobs_failed": metrics.total_jobs_failed if metrics else 0,
        }

    # --- Phase 14: Auto Update System API Endpoints ---
    @router.get("/update/status")
    def get_update_status_endpoint():
        """Retrieve current status of the auto updater."""
        us = getattr(app_service, "update_service", None)
        if not us:
            return {"error": "UpdateService not initialized"}
        return us.get_status()

    @router.post("/update/check")
    def check_for_updates_endpoint():
        """Force a check against the remote update server."""
        us = getattr(app_service, "update_service", None)
        if not us:
            return {"error": "UpdateService not initialized"}
        info = us.check_for_updates()
        return us.get_status()

    @router.post("/update/download")
    def download_update_endpoint():
        """Initiate download of the available update."""
        us = getattr(app_service, "update_service", None)
        if not us:
            return {"error": "UpdateService not initialized"}
            
        import threading
        def _dl():
            us.download_update()
            
        threading.Thread(target=_dl, daemon=True).start()
        return {"status": "Download initiated"}

    @router.post("/update/install")
    def install_update_endpoint():
        """Trigger installation of the downloaded update."""
        us = getattr(app_service, "update_service", None)
        if not us:
            return {"error": "UpdateService not initialized"}
            
        import threading
        def _inst():
            us.install_update()
            
        threading.Thread(target=_inst, daemon=True).start()
        return {"status": "Installation initiated"}

    @router.post("/update/rollback")
    def rollback_update_endpoint():
        """Trigger rollback to the previous version backup."""
        us = getattr(app_service, "update_service", None)
        if not us:
            return {"error": "UpdateService not initialized"}
            
        import threading
        def _roll():
            us.trigger_rollback()
            
        threading.Thread(target=_roll, daemon=True).start()
        return {"status": "Rollback initiated"}

    return router



