# Nextora Print Service

## 1. Project Overview

Nextora Print Service is a **local Windows print engine** that serves as the printing backbone for the Nextora POS (Point of Sale) ecosystem. It handles all communication between the Nextora POS application and physical printers (thermal receipt printers, kitchen printers, barcode printers, etc.).

**Core Responsibilities:**
- Receive print jobs from Nextora POS
- Render receipt/order data into ESC/POS binary streams
- Manage a persistent print queue with retry logic
- Communicate with printers via multiple connection types (USB, Network, Bluetooth, Windows Spooler)
- Discover and manage installed Windows printers
- Provide REST API for print operations
- Run as a Windows Service for headless operation
- Route orders to multiple production stations (Kitchen, Bar, Bakery, etc.)

**Dual Integration Model:**
1. **Standalone Service Mode** — FastAPI REST API running locally on port 8989, accessible by Nextora POS via HTTP
2. **Django App Integration Mode** — A Django app (`printing/`) that can be embedded directly into the Nextora POS Django project, communicating with the print engine via HTTP client

---

## 2. Current Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Nextora POS (Django)                        │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────────────────┐  │
│  │ Invoice View │  │ KOT View     │  │ Shift Closing View       │  │
│  └──────┬──────┘  └──────┬───────┘  └───────────┬───────────────┘  │
│         │                │                      │                   │
│         └────────────────┼──────────────────────┘                   │
│                          │ Django Signals (payment_completed)       │
│                          ▼                                          │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │              printing/ Django App Module                     │   │
│  │  ┌────────────┐  ┌─────────────┐  ┌──────────────────────┐  │   │
│  │  │ PrintService│  │ReceiptService│  │ PrinterStatusService│  │   │
│  │  └─────┬──────┘  └──────┬──────┘  └──────────┬───────────┘  │   │
│  │        │                │                      │              │   │
│  │        └────────────────┼──────────────────────┘              │   │
│  │                         │                                     │   │
│  │  ┌──────────────────────▼────────────────────────────────┐   │   │
│  │  │        PrintEngineClient (HTTP Client)                │   │   │
│  │  │        POST http://127.0.0.1:8989/print               │   │   │
│  │  └──────────────────────┬────────────────────────────────┘   │   │
│  └─────────────────────────┼────────────────────────────────────┘   │
└────────────────────────────┼────────────────────────────────────────┘
                             │ HTTP (localhost)
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    Nextora Print Service (FastAPI)                  │
│                    http://127.0.0.1:8989                             │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                    API Layer (REST)                          │   │
│  │  /health  /print  /printers  /queue/*  /profiles  /routing  │   │
│  └───────────────────────────┬──────────────────────────────────┘   │
│                              │                                      │
│  ┌───────────────────────────▼──────────────────────────────────┐   │
│  │                    AppService (Orchestrator)                 │   │
│  │  ┌────────────┐  ┌──────────────┐  ┌─────────────────────┐  │   │
│  │  │ Diagnostics │  │ JobManager   │  │ DiscoveryService    │  │   │
│  │  └────────────┘  └──────┬───────┘  └─────────────────────┘  │   │
│  └─────────────────────────┼────────────────────────────────────┘   │
│                            │                                        │
│  ┌─────────────────────────▼────────────────────────────────────┐   │
│  │                  Print Queue System                          │   │
│  │  ┌──────────┐  ┌────────────┐  ┌────────────┐  ┌─────────┐  │   │
│  │  │ PrintQueue│  │RetryManager│  │PriorityMgr │  │Scheduler│  │   │
│  │  └─────┬────┘  └────────────┘  └────────────┘  └─────────┘  │   │
│  │        │                                                      │   │
│  │  ┌─────▼──────────────────────────────────────────────────┐  │   │
│  │  │         PrintQueueWorker (Background Thread)           │  │   │
│  │  └─────┬──────────────────────────────────────────────────┘  │   │
│  └────────┼─────────────────────────────────────────────────────┘   │
│           │                                                         │
│  ┌────────▼─────────────────────────────────────────────────────┐   │
│  │                  PrintEngine (Universal)                     │   │
│  │  ┌────────────────────────────────────────────────────────┐  │   │
│  │  │            PrinterConnectionService                    │  │   │
│  │  └─────────────┬──────────────────────────────────────────┘  │   │
│  └────────────────┼─────────────────────────────────────────────┘   │
│                   │                                                  │
│  ┌────────────────▼─────────────────────────────────────────────┐   │
│  │            Hardware Abstraction Layer (HAL)                  │   │
│  │  ┌──────────────┐  ┌─────────────┐  ┌───────────────────┐  │   │
│  │  │WindowsSpooler│  │USBPrinter   │  │NetworkPrinter     │  │   │
│  │  │Adapter       │  │Adapter      │  │Adapter            │  │   │
│  │  └──────────────┘  └─────────────┘  └───────────────────┘  │   │
│  │  ┌──────────────┐  ┌─────────────┐                          │   │
│  │  │Bluetooth     │  │EscposAdapter│                          │   │
│  │  │PrinterAdapter│  │(python-escpos)                         │   │
│  │  └──────────────┘  └─────────────┘                          │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │              ESC/POS Rendering Pipeline                    │    │
│  │  EscposRenderer → ReceiptTemplateFactory → ReceiptBuilder  │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │              Monitoring & Self-Healing                     │    │
│  │  HealthMonitor │ MetricsCollector │ RecoveryEngine          │    │
│  │  PrinterMonitor│ DiagnosticsReporter                       │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │              Auto Update System                            │    │
│  │  UpdateService → VersionManager → DownloadManager          │    │
│  │  PackageVerifier → RollbackManager                         │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │              Local SQLite Database                         │    │
│  │  printer_profiles │ discovered_printers │ settings         │    │
│  │  print_jobs │ print_history │ error_logs │ application_logs │    │
│  └────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         Physical Printers                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │
│  │USB Thermal│  │LAN Thermal│  │Bluetooth │  │Windows Spooler   │  │
│  │Printer    │  │Printer   │  │Printer   │  │(Any Windows Q)   │  │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. Technology Stack

### Core Dependencies
| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | >=0.111.0 | REST API framework |
| uvicorn[standard] | >=0.30.0 | ASGI HTTP server |
| pydantic | >=2.7.0 | Data validation & settings |
| sqlalchemy | >=2.0.30 | Database ORM (available but SQLite used directly) |
| python-escpos | >=3.1 | ESC/POS printer communication |
| Pillow | >=10.3.0 | Image processing for logos |
| qrcode | >=7.4.2 | QR code generation |
| python-barcode | >=0.15.1 | Barcode generation |
| pywin32 | >=306 | Windows API integration (win32print, win32service) |
| pystray | >=0.19.5 | System tray icon |
| pyinstaller | >=6.8.0 | Executable packaging |
| httpx | >=0.27.0 | HTTP client for update checks |

### Runtime Requirements
- **Python 3.8+** (3.10+ recommended)
- **Windows 10/11** (primary platform)
- **SQLite** (bundled with Python)
- **Physical printer** connected via USB, Network, or Bluetooth

---

## 4. Folder Structure

```
D:\Nextora Print Service\
├── main.py                          # Application entry point (FastAPI + Uvicorn)
├── config.json                      # Runtime configuration
├── requirements.txt                 # Python dependencies
├── pyproject.toml                   # Build system config
├── conftest.py                      # Test configuration
│
├── app/                             # Core application package
│   ├── __init__.py                  # FastAPI application factory (create_app)
│   ├── adapters/                    # Hardware Abstraction Layer (HAL)
│   │   ├── base.py / base_adapter.py  # Abstract PrinterAdapter base class
│   │   ├── factory.py               # PrinterAdapterFactory (plugin registry)
│   │   ├── windows_raw.py           # Alias for WindowsSpoolerAdapter
│   │   ├── windows_spooler_adapter.py  # Windows print spooler adapter
│   │   ├── usb_adapter.py           # Direct USB ESC/POS adapter
│   │   ├── bluetooth_adapter.py     # Bluetooth printer adapter
│   │   ├── network_adapter.py       # TCP/IP network printer adapter
│   │   ├── escpos_adapter.py        # python-escpos based adapter
│   │   ├── escpos_constants.py      # ESC/POS command constants
│   │   ├── lan_escpos.py            # LAN ESC/POS adapter
│   │   └── usb_escpos.py            # USB ESC/POS adapter
│   │
│   ├── api/                         # REST API endpoints
│   │   ├── __init__.py              # Router factory
│   │   └── endpoints.py             # All API routes (60+ endpoints)
│   │
│   ├── builders/                    # ESC/POS payload builders
│   │   ├── barcode_builder.py       # 1D barcode generation
│   │   ├── qrcode_builder.py        # QR code generation
│   │   ├── raster_builder.py        # Raster image conversion
│   │   ├── receipt_builder.py       # Fluent ESC/POS receipt builder
│   │   └── escpos_constants.py      # ESC/POS command constants
│   │
│   ├── config/                      # Configuration management
│   │   ├── settings.py              # Pydantic settings models
│   │   └── logging_config.py        # Centralized logging setup
│   │
│   ├── database/                    # SQLite database layer
│   │   ├── session.py               # DatabaseManager (connection, schema)
│   │   └── repositories.py          # Repository pattern implementations
│   │
│   ├── diagnostics/                 # System diagnostics
│   │   └── system_info.py           # DiagnosticsService (uptime, health)
│   │
│   ├── gui/                         # Desktop GUI (PyQt/Tkinter)
│   │   ├── main_window.py           # Main application window
│   │   ├── tray.py                  # System tray icon
│   │   ├── api_client.py            # API client for GUI
│   │   ├── notifications.py         # Toast notifications
│   │   └── views/                   # GUI view modules
│   │       ├── dashboard_view.py    # Main dashboard
│   │       ├── printer_manager_view.py  # Printer management
│   │       ├── settings_view.py     # Settings panel
│   │       ├── history_view.py      # Print history
│   │       ├── diagnostics_view.py  # System diagnostics
│   │       ├── log_viewer_view.py   # Log viewer
│   │       ├── queue_monitor_view.py  # Queue monitor
│   │       ├── routing_view.py      # Routing configuration
│   │       ├── about_view.py        # About dialog
│   │       └── updater_view.py      # Auto updater UI
│   │
│   ├── middleware/                   # HTTP middleware
│   │   └── security.py              # LocalhostSecurityMiddleware
│   │
│   ├── models/                      # Domain models
│   │   └── entities.py              # Pydantic data models
│   │
│   ├── monitoring/                  # System monitoring
│   │   ├── health_monitor.py        # HealthMonitor (component health)
│   │   ├── metrics_collector.py     # MetricsCollector (CPU, RAM, throughput)
│   │   ├── printer_monitor.py       # PrinterMonitor (printer states)
│   │   ├── recovery_engine.py       # RecoveryEngine (self-healing)
│   │   └── diagnostics_reporter.py  # DiagnosticsReporter (reports, CSV, ZIP)
│   │
│   ├── queue/                       # Print queue system
│   │   ├── print_queue.py           # PrintQueue (FIFO, priority, dead-letter)
│   │   ├── job_manager.py           # PrintJobManager (job lifecycle)
│   │   ├── worker.py                # PrintQueueWorker (background processing)
│   │   ├── retry_manager.py         # RetryManager (exponential backoff)
│   │   ├── priority_manager.py      # PriorityManager (High/Medium/Low)
│   │   └── scheduler.py             # DelayedQueueScheduler
│   │
│   ├── renderers/                   # Output renderers
│   │   └── escpos_renderer.py       # EscposRenderer (receipt → bytes)
│   │
│   ├── routing/                     # Restaurant print routing
│   │   ├── routing_engine.py        # PrintRoutingEngine (order splitting)
│   │   ├── destination_manager.py   # ProductionStation management
│   │   ├── printer_selector.py      # Printer selection logic
│   │   ├── rule_evaluator.py        # Routing rule evaluation
│   │   └── routing_rules.py         # RoutingRule data models
│   │
│   ├── schemas/                     # API request/response schemas
│   │   ├── common.py                # HealthResponse, VersionResponse
│   │   ├── jobs.py                  # PrintJob schemas
│   │   └── printers.py              # Printer schemas
│   │
│   ├── security/                    # Security utilities
│   │   └── localhost.py             # is_localhost_ip() check
│   │
│   ├── services/                    # Business logic services
│   │   ├── app_service.py           # AppService (main orchestrator)
│   │   ├── print_engine.py          # PrintEngine (universal print executor)
│   │   ├── printer_connection_service.py  # PrinterConnectionService
│   │   ├── job_executor.py          # JobExecutor (thread-safe execution)
│   │   ├── discovery_service.py     # PrinterDiscoveryService (Windows API)
│   │   ├── printer_profile_service.py  # PrinterProfileService
│   │   ├── printer_settings_service.py  # PrinterSettingsService
│   │   └── printer_validation_service.py  # PrinterValidationService
│   │
│   ├── templates/                   # Receipt templates
│   │   └── receipt_templates/
│   │       ├── factory.py           # ReceiptTemplateFactory
│   │       ├── base_template.py     # BaseReceiptTemplate
│   │       ├── restaurant_template.py  # Restaurant receipt
│   │       ├── cafe_template.py     # Café receipt
│   │       ├── bakery_template.py   # Bakery receipt
│   │       ├── retail_template.py   # Retail receipt
│   │       └── supermarket_template.py  # Supermarket receipt
│   │
│   ├── updater/                     # Auto update system
│   │   ├── update_service.py        # UpdateService (state machine)
│   │   ├── version_manager.py       # VersionManager (semver)
│   │   ├── update_client.py         # UpdateClient (server communication)
│   │   ├── download_manager.py      # DownloadManager (resumable downloads)
│   │   ├── package_verifier.py      # PackageVerifier (checksum, signature)
│   │   └── rollback_manager.py      # RollbackManager (backup/restore)
│   │
│   └── utils/
│       └── compat.py                # Compatibility layer (FastAPI/Pydantic fallbacks)
│
├── printing/                        # Django integration module
│   ├── apps.py                      # Django app config
│   ├── models.py                    # Django ORM models (PrintJob, AdminSettings)
│   ├── clients/
│   │   └── print_engine_client.py   # HTTP client to communicate with print engine
│   ├── services/
│   │   ├── print_service.py         # PrintService (offline queueing, retries)
│   │   ├── receipt_service.py       # ReceiptService (payload formatting)
│   │   └── printer_status_service.py  # PrinterStatusService (dashboard, history)
│   ├── views/
│   │   └── print_views.py           # Django views (print_invoice, history, reprint)
│   ├── serializers/
│   │   └── print_job_serializer.py  # PrintJob serializer
│   ├── signals/
│   │   └── handlers.py             # Django signals (auto-print on payment)
│   ├── tasks/
│   │   └── retry_tasks.py          # Background retry tasks
│   ├── urls/
│   │   └── urls.py                 # Django URL routing
│   ├── migrations/                  # Django database migrations
│   ├── exceptions/
│   │   └── exceptions.py           # PrintEngineOfflineError
│   └── utils/
│       └── payload_builder.py      # ReceiptPayloadBuilder
│
├── windows_service/                 # Windows Service integration
│   ├── service.py                   # pywin32 Windows Service wrapper
│   ├── watchdog.py                  # ServiceWatchdog (health polling)
│   ├── event_log.py                 # Windows Event Log integration
│   └── recovery.py                  # Service recovery configuration
│
├── installer/                       # Build & packaging
│   ├── build_service.py             # PyInstaller build script
│   ├── build_manager.py             # Build orchestration
│   ├── setup.iss                    # Inno Setup installer script
│   ├── post_install.py              # Post-installation tasks
│   └── uninstall_helper.py          # Uninstall cleanup
│
├── tests/                           # Test suite
│   ├── test_adapters.py
│   ├── test_builders.py
│   ├── test_config.py
│   ├── test_database.py
│   ├── test_discovery_service.py
│   ├── test_health_api.py
│   ├── test_phase*.py               # Phase-specific tests
│   ├── test_print_api.py
│   ├── test_queue.py
│   └── ...
│
├── docs/                            # Documentation
│   ├── administrator_guide.md
│   ├── deployment_guide.md
│   ├── installation_guide.md
│   └── troubleshooting_guide.md
│
└── assets/                          # Static assets (icons, etc.)
```

---

## 5. Application Entry Points

### Primary Entry Point: `main.py`
```python
# main.py
from app import create_app
app = create_app("config.json")

def main():
    config = ConfigurationLoader.load("config.json")
    uvicorn.run("main:app", host=config.app.host, port=config.app.service_port)
```

### Windows Service Entry Point: `windows_service/service.py`
```python
# Run as: python -m windows_service.service install/start/debug
class NextoraPrintWindowsService(win32serviceutil.ServiceFramework):
    _svc_name_ = "NextoraPrintService"
    _svc_start_type_ = win32service.SERVICE_AUTO_START
    
    def SvcDoRun(self):
        # Starts Uvicorn in a daemon thread
        # Starts ServiceWatchdog for health monitoring
```

### Application Factory: `app/__init__.py`
```python
def create_app(config_path="config.json") -> FastAPI:
    # 1. Load configuration
    # 2. Setup logging
    # 3. Initialize SQLite database
    # 4. Instantiate repositories
    # 5. Instantiate services (dependency injection)
    # 6. Create FastAPI instance
    # 7. Register security middleware
    # 8. Register API router
    return app
```

---

## 6. Core Modules

### AppService (Orchestrator)
The central orchestrator that connects all subsystems:
- DiagnosticsService
- PrintJobManager + PrintQueueWorker
- PrinterDiscoveryService
- PrinterSettingsService, PrinterProfileService, PrinterValidationService
- PrintEngine (Universal)
- PrintRoutingEngine (Restaurant)
- HealthMonitor, MetricsCollector, PrinterMonitor, RecoveryEngine, DiagnosticsReporter
- UpdateService

### PrintEngine (Universal)
Responsible for executing print jobs without generating receipt content:
- Receives pre-rendered ESC/POS bytes
- Delegates to JobExecutor for thread-safe execution
- Records completion/failure in database
- Never generates receipts itself

### Hardware Abstraction Layer (HAL)
Plugin-based adapter system via `PrinterAdapterFactory`:
- `WindowsSpoolerAdapter` — Uses win32print for Windows print spooler
- `USBPrinterAdapter` — Direct USB communication via pyusb
- `NetworkPrinterAdapter` — TCP/IP socket communication
- `BluetoothPrinterAdapter` — Bluetooth serial communication
- `EscposAdapter` — python-escpos based communication

### Print Queue System
Production-grade queue with:
- FIFO ordering with priority support (High/Medium/Low)
- Delayed job scheduling
- Retry with exponential backoff
- Dead-letter queue for permanently failed jobs
- Thread-safe operation with in-flight job tracking
- Pause/resume capability (used during auto-update)

### Restaurant Print Routing Engine
Splits and routes restaurant orders to production stations:
- Evaluates items against routing rules
- Groups items by target station
- Selects primary/secondary/emergency printers
- Generates separate KOT tickets per station
- Optional customer billing receipt

### Monitoring & Self-Healing
- **HealthMonitor** — Checks API, queue, database, memory, CPU, disk, printers every 30s
- **MetricsCollector** — Rolling-window metrics (CPU, RAM, jobs/min, avg print time)
- **PrinterMonitor** — Real-time printer state tracking via win32print
- **RecoveryEngine** — Automatic recovery actions (restart worker, reconnect DB, rescan printers)
- **DiagnosticsReporter** — Generates JSON/CSV/ZIP diagnostic bundles

### Auto Update System
State machine: IDLE → CHECKING → UPDATE_AVAILABLE → DOWNLOADING → VERIFYING → INSTALLING
- Semantic versioning comparison
- Resumable downloads with progress
- Checksum and digital signature verification
- Queue pause during installation
- Rollback capability

---

## 7. POS Integration

### Communication Contract

The Nextora POS communicates with the Print Service via HTTP REST API:

**Base URL:** `http://127.0.0.1:8989` (configurable via `config.json`)

### Key Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/health` | Service liveness probe |
| GET | `/version` | Service version info |
| GET | `/status` | Comprehensive status |
| POST | `/print` | Submit print job (primary) |
| POST | `/print/raw` | Send raw ESC/POS bytes |
| POST | `/print/test` | Test print verification |
| GET | `/printers` | List discovered printers |
| POST | `/printers/scan` | Trigger printer discovery |
| GET | `/profiles` | List printer profiles |
| POST | `/profiles` | Create/update printer profile |
| GET | `/queue/jobs` | List print queue jobs |
| POST | `/queue/job` | Submit job to production queue |
| GET | `/queue/status` | Queue monitor status |
| GET | `/queue/statistics` | Queue performance metrics |
| GET | `/settings/printer` | Get printer settings |
| POST | `/settings/printer` | Update printer settings |
| GET | `/routing/status` | Routing engine status |
| POST | `/routing/test` | Test order routing |
| GET | `/metrics` | System metrics |
| GET | `/monitoring/health` | Component health status |
| GET | `/diagnostics` | Full diagnostic report |

### Django Integration Module (`printing/`)

For Nextora POS Django projects, the `printing` app provides:
- **PrintService** — Orchestrates print requests with offline queueing
- **ReceiptService** — Formats invoice/shift data into canonical payloads
- **PrinterStatusService** — Dashboard status and history queries
- **PrintEngineClient** — HTTP client to communicate with the standalone service
- **Django Signals** — Auto-print on `payment_completed` signal

**Django App Configuration:**
```python
# settings.py
INSTALLED_APPS = [
    ...
    'printing',
]

# Optional settings
AUTO_PRINT_RECEIPT = True  # Auto-print on payment completion
```

### Payload Format

Print jobs accept a structured JSON payload:
```json
{
  "restaurant": {
    "name": "Restaurant Name",
    "subtitle": "Subtitle",
    "address": "123 Main St",
    "phone": "+1234567890",
    "gst": "GST123",
    "logo": "base64_encoded_image_or_path"
  },
  "invoice": {
    "number": "INV-001",
    "date": "2026-07-14",
    "time": "14:30:00"
  },
  "items": [
    {
      "name": "Item Name",
      "qty": 2,
      "price": 10.00,
      "amount": 20.00
    }
  ],
  "subtotal": 20.00,
  "tax": 2.00,
  "discount": 0.00,
  "grand_total": 22.00,
  "payment_method": "CASH",
  "footer": "Thank you for your visit!",
  "qrcode": "https://receipt.url/INV-001",
  "paper_width_mm": 80,
  "template": "restaurant"
}
```

---

## 8. Authentication & Device Identity

### Current Implementation

**Localhost-Only Security:**
- All API requests are restricted to localhost (127.0.0.1) via `LocalhostSecurityMiddleware`
- External IP addresses are rejected with HTTP 403
- Configurable via `config.json` → `app.localhost_only: true`

**No Authentication Layer:**
- No JWT, API keys, or device tokens are currently implemented
- The service relies entirely on localhost restriction for security
- This is acceptable for a local-only service but would need enhancement for network deployment

### Device Identity

**Service Identity:**
- Service name: "Nextora Print Service"
- Service version: "1.0.0" (hardcoded in multiple locations)
- Windows Service name: "NextoraPrintService"

**Configuration Storage:**
- Database path: `~/.nextora_print_service/nextora_print_service.db`
- Config file: `config.json` (application root)
- Logs: `logs/` directory
- Status flag: `%APPDATA%/Nextora/PrintService/service_status.json`

---

## 9. Printer Architecture

### Discovery Flow

1. **Windows API Enumeration** — Uses `win32print.EnumPrinters()` to list all installed printers
2. **Connection Classification** — Automatically classifies printers as USB, Bluetooth, Network, Shared, or Virtual
3. **Status Diagnosis** — Evaluates printer attributes and status flags
4. **SQLite Persistence** — Stores discovered printer metadata for offline access

### Printer Profile System

Users can create hardware profiles that define:
- `name` — Unique identifier
- `display_name` — Human-readable name
- `printer_type` — Adapter type (windows_raw, escpos_usb, escpos_lan, bluetooth)
- `port_or_path` — Connection endpoint (e.g., "USB001", "192.168.1.100:9100")
- `paper_width_mm` — Paper width (58mm or 80mm)
- `is_default` — Default printer flag
- `metadata_json` — Additional configuration (vendor/product IDs, capabilities)

### Adapter Selection Logic

```python
PrinterAdapterFactory.create_adapter(profile):
    if printer_type == "escpos_lan" → NetworkPrinterAdapter
    if printer_type == "escpos_usb" → USBPrinterAdapter
    if printer_type in registry → registered adapter
    else → WindowsSpoolerAdapter (fallback)
```

### Printer Validation

Before printing, the system validates:
- Printer exists on the host system
- Printer is online and accessible
- Driver is installed
- Port is available
- Paper is available (if detectable)

---

## 10. Print Job Lifecycle

### Complete Lifecycle

```
1. JOB CREATION
   POST /print or POST /queue/job
   → PrintJobManager.submit_job()
   → Job created in "created" status
   → Job persisted to SQLite (print_jobs table)
   → Job enqueued in PrintQueue

2. QUEUE PROCESSING
   PrintQueueWorker background thread
   → Polls PrintQueue every 0.5 seconds
   → PrintQueue.pop_next_job()
   → Job claimed (status → "printing")
   → In-flight tracking initiated

3. ESC/POS RENDERING
   EscposRenderer.render(receipt_data)
   → ReceiptBuilder.build_receipt_object()
   → ReceiptTemplateFactory.get_template()
   → Template.render_full() → ESC/POS bytes

4. HARDWARE DISPATCH
   PrintEngine.print_raw()
   → PrinterConnectionService.send_bytes()
   → PrinterAdapterFactory.create_adapter()
   → adapter.open() → adapter.print_raw() → adapter.close()

5. COPY HANDLING
   JobExecutor.execute_job()
   → Acquires printer lock (per-printer)
   → Sends ESC/POS bytes N times (copies)
   → Releases printer lock

6. SUCCESS PATH
   → Job status → "completed"
   → Duration recorded
   → Print history entry created
   → Error logs cleared

7. FAILURE PATH
   → RetryManager.compute_next_retry()
   → If retries remaining: status → "pending", retry_count++
   → If max retries exceeded: status → "failed" (Dead Letter Queue)
   → Error logged to error_logs table
   → Print history entry created

8. RETRY (Manual)
   POST /queue/job/{job_id}/retry
   → Job status → "queued", retry_count reset
   → Re-entered into queue for processing
```

### Race Condition Prevention

- **Per-Printer Locking** — `JobExecutor._printer_locks` ensures only one job prints per printer at a time
- **In-Flight Tracking** — `PrintQueue._in_flight_job_ids` prevents duplicate job execution
- **Atomic Job Claiming** — Status update to "printing" happens atomically with queue pop

### Duplicate Print Prevention

- Job IDs are UUIDs (unique)
- In-flight tracking prevents concurrent execution of same job
- Manual retry resets retry_count but preserves job_id

---

## 11. Print Queue Architecture

### Queue Types

1. **Main Queue (FIFO with Priority)** — Standard jobs processed in order
2. **Delayed Queue** — Jobs scheduled for future execution
3. **Retry Queue** — Failed jobs waiting for retry
4. **Dead Letter Queue** — Permanently failed jobs (status = "failed")

### Priority System

```
High Priority (1): Kitchen orders, bar tickets
Medium Priority (2): Standard receipts (default)
Low Priority (3): Background tasks
```

### Queue Statistics

Exposed via `/queue/status` and `/queue/statistics`:
- `queue_size` — Jobs waiting to be processed
- `active_jobs` — Jobs currently printing
- `waiting_jobs` — Delayed/retrying jobs
- `failed_jobs` — Dead letter count
- `retry_jobs` — Jobs in retry queue

### Thread Safety

- `PrintQueue._lock` (RLock) protects all queue operations
- `_in_flight_job_ids` set tracks currently executing jobs
- `_is_paused` flag for update-safe operation

---

## 12. Offline Behavior

### Current Implementation

**When Internet Disconnects:**
- Service continues operating normally (local-only)
- No external dependencies required
- All printing remains functional

**When POS Server is Unavailable:**
- Print Service continues operating (no POS server dependency)
- Jobs submitted via local API remain in queue

**When Print Service Crashes:**
- Jobs persisted in SQLite survive restart
- QueueWorker restarts on next startup
- Failed jobs marked as "pending" can be retried

**When Windows Restarts:**
- Windows Service auto-starts at boot (`SERVICE_AUTO_START`)
- SQLite database persists across restarts
- Queue resumes processing pending jobs

**When Printer is Offline:**
- Job fails with "Printer Offline" error
- RetryManager schedules retry with backoff
- After max retries, job moves to Dead Letter Queue
- User can manually retry via API

**When Printer Runs Out of Paper:**
- Detected via win32print status flags
- Printer marked as PAPER_OUT
- Jobs fail with "Paper Out" error
- Retries continue until paper is restored

**When Same Job Received Twice:**
- Job IDs are UUIDs (unique)
- Duplicate jobs are separate queue entries
- No built-in deduplication (by design — allows intentional reprints)

---

## 13. Local Data Storage

### SQLite Database

**Location:** `~/.nextora_print_service/nextora_print_service.db`

**Tables:**

| Table | Purpose |
|-------|---------|
| `printer_profiles` | Hardware printer configurations |
| `discovered_printers` | Windows-discovered printer metadata |
| `settings` | Key-value application settings |
| `print_jobs` | Active and historical print jobs |
| `print_history` | Completed/failed job audit trail |
| `error_logs` | Structured error records |
| `application_logs` | Application-level log entries |

### Data Retention

- **Print History:** Configurable via `/maintenance/cleanup` (default: 30 days)
- **Error Logs:** Configurable via `/maintenance/cleanup`
- **Application Logs:** Configurable via `/maintenance/cleanup`
- **Rotating Log Files:** 10MB max, 5 backups (`logs/print_service.log`)

### Settings Persistence

Stored in both:
1. `settings` table (SQLite) for runtime access
2. `config.json` for initial configuration

Key settings:
- `default_printer` — Active printer name
- `receipt_width_mm` — Paper width (58/80)
- `paper_type` — thermal/dot-matrix
- `character_encoding` — utf-8/latin-1
- `auto_cut_supported` — Auto-cutter flag
- `cash_drawer_supported` — Cash drawer flag

---

## 14. Background Processing

### Background Workers

1. **PrintQueueWorker** — Daemon thread processing print jobs
   - Polls every 0.5 seconds
   - Notify mechanism for immediate wake-up
   - Configurable worker count (default: 1)

2. **HealthMonitor** — Background health checking
   - Checks every 30 seconds
   - Monitors API, queue, database, memory, CPU, disk, printers

3. **MetricsCollector** — Background metrics collection
   - Collects every 15 seconds
   - Rolling 30-minute history window

4. **PrinterMonitor** — Background printer status polling
   - Checks every 30 seconds
   - Uses win32print for real-time status

5. **ServiceWatchdog** — External process health monitoring
   - Polls `/health` every 30 seconds
   - Writes status flag for Desktop Manager

### Thread Model

- **Main Thread:** Uvicorn event loop (asyncio)
- **PrintQueueWorker Thread(s):** Background job processing
- **HealthMonitor Thread:** Health checking
- **MetricsCollector Thread:** Metrics collection
- **PrinterMonitor Thread:** Printer polling
- **Recovery Threads:** On-demand recovery actions

---

## 15. Error Handling & Retry Logic

### Error Classification

Errors are classified into categories:
- `JOB_EXECUTION_FAILURE` — Print job failed
- `WIN32_ENUM_ERROR` — Windows API error
- `PRINTER_COMMUNICATION` — Hardware communication error
- `GENERAL` — Unclassified errors

### Retry Strategy

**RetryManager Configuration:**
- `max_retries`: 3 (default, configurable per worker)
- `base_delay_seconds`: 0.0 (instant retry by default)
- Exponential backoff: `delay = base * 2^(retry_count - 1)`

**Retry Flow:**
```
Job Fails → RetryManager.compute_next_retry()
  → retry_count < max_retries?
    → YES: status="pending", retry_count++, schedule for retry
    → NO: status="failed" (Dead Letter Queue)
```

**Manual Retry:**
```
POST /queue/job/{job_id}/retry
  → status="queued", retry_count=0, error_message cleared
  → Re-entered into queue
```

### Error Logging

All errors are recorded in:
1. Python logging (rotating file: `logs/print_service.log`)
2. SQLite `error_logs` table (structured)
3. SQLite `application_logs` table (audit trail)
4. Windows Event Log (when running as service)

---

## 16. Logging Architecture

### Log Levels

Configurable via `config.json` → `logging.level`:
- `DEBUG` — Verbose diagnostic information
- `INFO` — Normal operation events
- `WARNING` — Degraded operation (retries, offline)
- `ERROR` — Failures requiring attention

### Log Handlers

1. **Console Handler** — Real-time output to stdout
2. **Rotating File Handler** — `logs/print_service.log` (10MB, 5 backups)
3. **Error File Handler** — `logs/print_service_error.log` (ERROR only)
4. **Windows Event Log** — When running as Windows Service

### Log Format

```
2026-07-14 14:30:00 [INFO] [nextora_print_service.services.print_engine:45] - Print Started: Job ID 'job-abc123'
```

---

## 17. Windows Integration

### Windows Service

- **Service Name:** `NextoraPrintService`
- **Display Name:** `Nextora Print Service`
- **Start Type:** Auto Start (at boot)
- **Recovery:** Auto-restart on failure

**Installation:**
```cmd
python -m windows_service.service install
python -m windows_service.service start
```

**Debug Mode:**
```cmd
python -m windows_service.service debug
```

### System Tray

- Powered by `pystray` library
- Shows service status icon
- Context menu for quick actions
- Toast notifications for important events

### Watchdog

- Polls `/health` endpoint every 30 seconds
- Writes status to `%APPDATA%/Nextora/PrintService/service_status.json`
- Desktop Manager reads this file for live status display

### Event Log Integration

Writes structured entries to Windows Application Event Log:
- Info (Event ID 1000): Service start/stop, successful prints
- Warning (Event ID 2000): Retries, offline printers
- Error (Event ID 3000): Print failures, connection errors

### Auto Start with Windows

Configurable via:
- `config.json` → `app.start_with_windows: true`
- Windows Registry Run key
- Windows Task Scheduler (alternative)

---

## 18. Build & Packaging

### PyInstaller Build

```cmd
# Build single-file executable
python installer/build_service.py

# Output: dist/NextoraPrintService.exe
```

### Inno Setup Installer

```cmd
# Build Windows installer
# Script: installer/setup.iss
# Output: NextoraPrintService-Setup.exe
```

### Build Configuration

- **Target:** Windows x64
- **Python Version:** 3.10+
- **Bundle Dependencies:** Yes (single-file)
- **Include Config:** Yes (config.json)
- **Include Templates:** Yes (receipt templates)
- **Post-Install:** Register Windows Service, create shortcuts

---

## 19. Implemented Features

### Fully Implemented

- [x] FastAPI REST API (60+ endpoints)
- [x] SQLite database persistence
- [x] Windows printer discovery (win32print)
- [x] Printer profile management
- [x] Hardware Abstraction Layer (5 adapters)
- [x] ESC/POS rendering pipeline
- [x] Receipt templates (6 types)
- [x] Print queue with priority support
- [x] Retry logic with exponential backoff
- [x] Dead letter queue
- [x] Background queue worker
- [x] Thread-safe job execution
- [x] Localhost security middleware
- [x] Windows Service integration
- [x] Service watchdog
- [x] Windows Event Log integration
- [x] Health monitoring (7 components)
- [x] Metrics collection
- [x] Printer status monitoring
- [x] Self-healing recovery engine
- [x] Diagnostics reporter (JSON/CSV/ZIP)
- [x] Auto update system (state machine)
- [x] Semantic versioning
- [x] Resumable downloads
- [x] Package verification (checksum + signature)
- [x] Rollback capability
- [x] Restaurant print routing engine
- [x] Production station management
- [x] Routing rule evaluation
- [x] Order splitting to stations
- [x] QR code generation
- [x] Barcode generation
- [x] Raster image support
- [x] Cash drawer control
- [x] Paper cut control
- [x] 58mm and 80mm paper support
- [x] Test print verification
- [x] Print history tracking
- [x] Error logging
- [x] Configuration management
- [x] Django integration module
- [x] Auto-print on payment signal
- [x] Offline queueing in Django module
- [x] FastAPI/Pydantic/SQLAlchemy compatibility layer (app/utils/compat.py)

### Partially Implemented

- [ ] Desktop GUI (views exist in app/gui/views/, needs UI polish and data binding)
- [ ] System tray icon (basic implementation via pystray)
- [ ] Auto-update installation (download/verify complete, install is stubbed)
- [ ] Device registration with POS server
- [ ] Multi-copy printing (3-copy: customer, restaurant, kitchen)
- [ ] KOT-specific templates
- [ ] Customer receipt vs restaurant copy differentiation

### Not Implemented

- [ ] WebSocket real-time updates
- [ ] External authentication (JWT/API keys)
- [ ] Network deployment mode
- [ ] Database migrations (uses raw SQL with ALTER TABLE)
- [ ] Comprehensive unit test coverage
- [ ] CI/CD pipeline
- [ ] Docker containerization
- [ ] Prometheus/Grafana monitoring
- [ ] Audit logging compliance
- [ ] Data encryption at rest

---

## 20. Partially Implemented Features

### Desktop GUI
- View modules exist in `app/gui/views/`
- Main window structure defined
- Needs UI/UX polish and real data binding
- System tray integration basic

### Auto Update Installation
- Download and verification are complete
- Installation is stubbed (simulates work)
- Real implementation would need external updater process
- Rollback logic exists but not fully tested

### Restaurant Routing
- Core routing engine is complete
- Rule evaluation works
- Missing persistent storage for custom rules
- Missing GUI configuration interface

---

## 21. Known Issues

1. **Service version hardcoded in multiple locations** — Should be single source of truth
2. **No database migration system** — Uses ALTER TABLE with try/except
3. **GUI views incomplete** — Structure exists but not fully functional
4. **Update installation stubbed** — Downloads but doesn't actually install
5. **No WebSocket support** — Long-polling only for real-time updates
6. **Django module assumes specific settings** — May need configuration adjustments
7. **Windows-specific code not fully guarded** — Some imports fail on non-Windows

---

## 22. Technical Debt

### CRITICAL
- None currently blocking functionality

### HIGH
- Service version not centralized
- Database schema changes not versioned
- No automated test CI/CD

### MEDIUM
- Some functions are too long (e.g., `create_api_router` > 500 lines)
- Duplicate printer settings logic between services
- Hardcoded retry max (3) in multiple places

### LOW
- Import organization inconsistent
- Some type hints missing
- Docstrings incomplete in some modules

---

## 23. Security Considerations

### Current Security Measures

1. **Localhost Restriction** — API only accessible from 127.0.0.1
2. **No External Secrets** — No hardcoded credentials
3. **Log Redaction** — Diagnostic reports redact sensitive fields
4. **Atomic File Operations** — Status flag writes are atomic

### Security Weaknesses

1. **No Authentication** — Any local process can access the API
2. **No TLS** — HTTP only (acceptable for localhost)
3. **No Input Validation** — API endpoints don't validate payload structure
4. **No Rate Limiting** — API vulnerable to abuse
5. **SQLite File Permissions** — Database file not encrypted

### Recommendations

- For network deployment: Add JWT authentication
- For multi-user: Add per-user API keys
- For sensitive data: Enable SQLite encryption
- For production: Add input validation schemas

---

## 24. Important Business Rules

### Printing Rules

1. **KOT (Kitchen Order Ticket)** — Always High Priority
2. **Customer Receipt** — Medium Priority
3. **Shift Report** — Low Priority
4. **Default Paper Width** — 80mm (configurable)
5. **Default Copies** — 1 (configurable up to 3)
6. **Auto-Cut** — Enabled by default

### Routing Rules

1. **Beverages** → BAR station
2. **Bakery/Pastry** → BAKERY station
3. **Desserts** → DESSERT station
4. **All Others** → KITCHEN station (default fallback)
5. **Customer Bill** → BILLING station

**Routing Rule Evaluation Priority:**
1. Direct explicit station assignment on item (`item.station` or `item.production_station`)
2. Custom routing rules (evaluated by priority)
3. Canonical category mappings (beverages→BAR, bakery→BAKERY, desserts→DESSERT)
4. Default fallback → KITCHEN

### Retry Rules

1. **Max Retries** — 3 (configurable)
2. **Backoff** — Exponential (0s, 0s, 0s by default)
3. **Dead Letter** — After max retries exceeded
4. **Manual Retry** — Reset retry_count, requeue

### Update Rules

1. **Queue Pause** — Required before installation
2. **Backup** — Created before update
3. **Verification** — Checksum + signature required
4. **Rollback** — Available if update fails

---

## 25. Recent Implementations

### Phase 14: Auto Update System
- VersionManager with semantic versioning
- UpdateClient for server communication
- DownloadManager with resume support
- PackageVerifier (checksum + signature)
- RollbackManager (backup/restore)
- UpdateService state machine
- API endpoints for update operations

### Phase 13: Monitoring & Self-Healing
- HealthMonitor (7 components)
- MetricsCollector (CPU, RAM, throughput)
- PrinterMonitor (real-time status)
- RecoveryEngine (automatic actions)
- DiagnosticsReporter (JSON/CSV/ZIP)

### Phase 12: Windows Service
- pywin32 Windows Service wrapper
- ServiceWatchdog (health polling)
- Windows Event Log integration
- Auto-start configuration

### Phase 11: Restaurant Print Routing
- PrintRoutingEngine (order splitting)
- DestinationManager (station config)
- PrinterSelector (failover logic)
- RuleEvaluator (category routing)

### Phase 10: Desktop GUI
- Main window structure
- View modules (dashboard, printer manager, etc.)
- System tray integration
- Notification system

### Phase 9: Hardware Abstraction Layer
- PrinterAdapterFactory (plugin system)
- USB, Network, Bluetooth adapters
- WindowsSpoolerAdapter
- EscposAdapter

### Phase 8: Production Print Queue
- PrintQueue (FIFO + priority)
- RetryManager (exponential backoff)
- PriorityManager (High/Medium/Low)
- DelayedQueueScheduler
- Dead Letter Queue

### Phase 7: ESC/POS Rendering
- EscposRenderer (receipt → bytes)
- ReceiptBuilder (fluent API)
- ReceiptTemplateFactory (6 templates)
- QR code and barcode support
- Raster image support

---

## 26. Important Decisions

1. **FastAPI over Flask** — Better async support, automatic OpenAPI docs, type safety
2. **SQLite over PostgreSQL** — Zero configuration, portable, sufficient for local use
3. **Direct SQL over ORM** — More control, no migration complexity, better performance
4. **Plugin-based HAL** — Extensible for future printer types
5. **Background queue over sync printing** — Non-blocking API, retry support
6. **Localhost-only by default** — Security without complexity
7. **Django integration module** — Flexible deployment (standalone or embedded)
8. **Windows Service + Desktop GUI** — Both headless and interactive modes
9. **Receipt templates** — Customizable without code changes
10. **Auto-update with rollback** — Safe updates with recovery path

---

## 27. Current Development Status

**Version:** 1.0.0 (Alpha/Early Release)

**Completion:** ~85% of core features implemented

**Test Coverage:** Partial (unit tests exist, integration tests needed)

**Documentation:** Basic guides exist, API docs auto-generated

**Known Production Use:** None (development/testing phase)

**Stability:** Stable for basic printing operations

---

## 28. Recommended Next Steps

### CRITICAL
- [ ] Complete desktop GUI implementation
- [ ] Add comprehensive unit and integration tests
- [ ] Centralize service version to single source

### HIGH
- [ ] Add input validation for all API endpoints
- [ ] Implement real auto-update installation
- [ ] Add WebSocket support for real-time updates
- [ ] Create CI/CD pipeline

### MEDIUM
- [ ] Add rate limiting to API
- [ ] Implement database migration system
- [ ] Add KOT-specific receipt templates
- [ ] Complete 3-copy printing support
- [ ] Add printer status webhooks

### LOW
- [ ] Improve code documentation
- [ ] Add type hints throughout
- [ ] Refactor large functions
- [ ] Add Prometheus metrics endpoint
- [ ] Docker containerization

---

*Document Version: 1.0*
*Last Updated: 2026-07-14*
*Generated by: Buffy (Codebuff AI Assistant)*
