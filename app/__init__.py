"""Nextora Print Service Application Factory.

Initializes configuration, centralized logging, SQLite database, dependency injection,
security middleware, background queue workers, and API endpoints.
"""

from app.api import create_api_router
from app.config import ConfigurationLoader, setup_logging
from app.database import (
    DatabaseManager,
    DiscoveredPrinterRepository,
    LogRepository,
    PrinterProfileRepository,
    PrintHistoryRepository,
    PrintJobRepository,
    SettingsRepository,
)
from app.diagnostics import DiagnosticsService
from app.middleware import LocalhostSecurityMiddleware
from app.queue import PrintJobManager, PrintQueueWorker
from app.services import (
    AppService,
    PrinterDiscoveryService,
    PrinterProfileService,
    PrinterSettingsService,
    PrinterValidationService,
)
from app.utils.compat import FastAPI



def create_app(config_path: str = "config.json") -> FastAPI:
    """Instantiate and configure the complete Nextora Print Service FastAPI application."""
    # 1. Load configuration
    config = ConfigurationLoader.load(config_path)

    # 2. Setup centralized logging
    setup_logging(config.logging)

    # 3. Initialize database connection & tables
    db_path = config.database.path
    if not db_path and config.database.url and config.database.url.startswith("sqlite:///"):
        db_path = config.database.url[10:]
    db_mgr = DatabaseManager(db_path=db_path)
    db_mgr.init_db()


    # 4. Instantiate repositories
    settings_repo = SettingsRepository(db_mgr)
    printer_repo = PrinterProfileRepository(db_mgr)
    disc_repo = DiscoveredPrinterRepository(db_mgr)
    job_repo = PrintJobRepository(db_mgr)
    history_repo = PrintHistoryRepository(db_mgr)
    log_repo = LogRepository(db_mgr)

    # 5. Instantiate services & queue worker (Dependency Injection)
    diagnostics = DiagnosticsService(db_mgr)
    discovery_service = PrinterDiscoveryService(
        printer_repo=disc_repo, log_repo=log_repo
    )
    job_manager = PrintJobManager(job_repo=job_repo)
    queue_worker = PrintQueueWorker(
        job_repo=job_repo,
        history_repo=history_repo,
        printer_repo=printer_repo,
        log_repo=log_repo,
        print_queue=job_manager.print_queue,
    )

    settings_service = PrinterSettingsService(
        settings_repo=settings_repo,
        printer_repo=printer_repo,
        disc_repo=disc_repo,
        log_repo=log_repo,
    )
    profile_service = PrinterProfileService(
        printer_repo=printer_repo,
        settings_service=settings_service,
        log_repo=log_repo,
    )
    validation_service = PrinterValidationService(
        discovery_service=discovery_service,
        settings_service=settings_service,
        printer_repo=printer_repo,
        log_repo=log_repo,
    )

    app_service = AppService(
        config=config,
        diagnostics=diagnostics,
        settings_repo=settings_repo,
        printer_repo=printer_repo,
        job_manager=job_manager,
        queue_worker=queue_worker,
        discovery_service=discovery_service,
        history_repo=history_repo,
        log_repo=log_repo,
        settings_service=settings_service,
        validation_service=validation_service,
        profile_service=profile_service,
    )
    queue_worker.print_engine = app_service.print_engine



    # 6. Initialize FastAPI instance
    app = FastAPI(
        title=config.app.service_name,
        version="1.0.0",
        description="Nextora Print Service REST API for local hardware printer communication.",
    )

    # Attach core services to app state
    app.state.app_service = app_service
    app.state.queue_worker = queue_worker

    # 7. Register localhost security middleware if strictly enabled
    if config.app.localhost_only:
        app.middleware("http")(LocalhostSecurityMiddleware)

    # 8. Register API Router
    router = create_api_router(app_service)
    app.include_router(router)

    return app


__all__ = ["create_app"]
