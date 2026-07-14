# Nextora Print Service

Nextora Print Service is a standalone Windows REST API middleware designed to communicate with local hardware thermal printers (USB ESC/POS, Windows RAW Spoolers, and LAN Network Printers).

> **Note**: This is a completely separate project from the Django-based Nextora POS application. Its core responsibility is local hardware communication and print queue orchestration.

---

## 🏗️ Architecture & Project Structure

The project follows clean architecture principles using clear separation of concerns, Dependency Injection, and the Repository pattern:

```text
nextora-print-service/
├── app/
│   ├── api/            # REST API endpoint definitions (Health, Version, Status)
│   ├── services/       # Application domain services coordinating inspection & state
│   ├── adapters/       # Hardware printer adapters (ESC/POS, Windows RAW, LAN) [Deferred]
│   ├── builders/       # Receipt & document builders (raster, QR, barcodes) [Deferred]
│   ├── queue/          # Async print queue & worker management [Deferred]
│   ├── database/       # SQLite database manager & repository pattern implementations
│   ├── models/         # Database entities & internal domain models
│   ├── schemas/        # Request/Response Pydantic API schemas
│   ├── config/         # Configuration loaders & centralized logging configuration
│   ├── utils/          # Cross-cutting utilities and compatibility shims
│   ├── diagnostics/    # System health, runtime statistics & connectivity probes
│   ├── middleware/     # Localhost security middleware
│   └── security/       # Origin verification rules
├── assets/             # Application static assets, icons, and templates
├── logs/               # Rotating application & error log files
├── tests/              # Comprehensive automated unit tests
├── installer/          # Windows PyInstaller build specifications
├── config.json         # Runtime configuration file
├── requirements.txt    # Production Python dependencies
├── .env.example        # Environment variable override templates
├── .gitignore          # Git exclusion rules
└── main.py             # Application entrypoint
```

---

## ⚡ Features (Complete Stack: Foundation & Phases 2–5)

- **REST API Endpoints (`app/api/`)**:
  - `POST /print` — Submit thermal receipt or raw ESC/POS print jobs to the asynchronous print queue.
  - `GET /jobs` — Query recent print jobs and their lifecycle statuses (`pending`, `printing`, `completed`, `failed`).
  - `POST /jobs/cancel` — Cancel a pending print job.
  - `GET /printers` — List all discovered local/network Windows printers.
  - `POST /printers/scan` — Trigger an immediate hardware discovery scan of installed Windows printers.
  - `GET /health` — Liveness probe returning service health status.
  - `GET /version` — Version metadata and API contract version.
  - `GET /status` — Detailed runtime diagnostics including database connectivity and uptime.
- **Asynchronous Print Queue & Background Workers (`app/queue/`)**:
  - `PrintJobManager`: Manages submission, status lifecycle (`pending`, `printing`, `completed`, `failed`, `cancelled`), and cancellation of print jobs backed by SQLite.
  - `PrintQueueWorker`: Background worker thread polling SQLite queue, formatting receipts via `ReceiptBuilder`, dispatching to hardware adapters, and recording print history and error logs.
- **Receipt & Document Builders (`app/builders/`)**:
  - `ReceiptBuilder`: Fluent builder and JSON dictionary payload parser (`from_dict`) for constructing formatted thermal receipts (80mm & 58mm).
  - `RasterImageBuilder`: Converts store logos and PIL images into ESC/POS monochrome raster format (`GS v 0`).
  - `QRCodeBuilder`: Generates native ESC/POS QR code sequences or raster QR images.
  - `BarcodeBuilder`: Generates native ESC/POS 1D barcodes (`CODE128`, `CODE39`, `EAN13`, `UPCA`) or raster barcodes.
- **Hardware Printer Adapters (`app/adapters/`)**:
  - `WindowsRawAdapter`: Direct RAW spooler communication with any Windows printer queue via `win32print`.
  - `LanEscposAdapter`: TCP network socket communication (port 9100) for Ethernet/Wi-Fi ESC/POS thermal printers.
  - `UsbEscposAdapter`: Direct USB ESC/POS thermal printing interface (`python-escpos`).
  - `PrinterAdapterFactory`: Dynamic creation of hardware adapters from `PrinterProfileModel`.
- **Universal Printer Discovery & Monitoring (`app/services/`)**:
  - `PrinterDiscoveryService`: Enumerates installed Windows printers, classifies connection types (USB, LAN, Shared, Bluetooth, Virtual), and persists diagnostic status.
  - `PrinterMonitorService`: Detects newly connected and disconnected printers and tracks lifecycle changes.
- **REST API Endpoints**:
  - `GET /health` — Liveness probe returning service health status.
  - `GET /version` — Version metadata and API contract version.
  - `GET /status` — Detailed runtime diagnostics including database connectivity and uptime.
  - `GET /printers` & `POST /printers/scan` — Enumerate installed hardware printers.
  - `POST /print` & `GET /jobs` & `POST /jobs/cancel` — Submit print jobs, query queue status, or cancel pending jobs.
  - `GET /profiles`, `POST /profiles`, `POST /profiles/delete` — Create, list, and delete printer hardware profiles.
  - `POST /cash-drawer/open` — Send cash drawer kick pulse command to target printer.
  - `GET /history` & `GET /errors` — Retrieve print execution audit history and system error logs.
  - `POST /maintenance/cleanup` — Prune historical records and error logs older than configured retention days.
- **SQLite Audit & Storage Layer**:
  - Fully initialized schema covering `printer_profiles`, `discovered_printers`, `settings`, `print_jobs`, `print_history`, `error_logs`, `application_logs`.
- **Strict Localhost Security**:
  - Built-in security middleware rejecting non-localhost (`127.0.0.1`, `::1`) incoming requests with `403 Forbidden`.
- **Centralized Rotating Logging**:
  - Automatically writes structured logs (`INFO`, `WARNING`, `ERROR`, `DEBUG`) to `logs/print_service.log` and `logs/print_service_error.log`.
- **Configuration Management**:
  - Layered configuration loader combining `config.json` and environment variable overrides (`NEXTORA_PORT`, `NEXTORA_LOG_LEVEL`).

---

## 🚀 Installation & Setup

### 1. Prerequisites
- **Python 3.12+** installed on Windows.

### 2. Clone / Setup Environment
```powershell
# Navigate to the project directory
cd "d:\Nextora Print Service"

# Create a virtual environment
python -m venv venv
.\venv\Scripts\activate

# Install required dependencies
pip install -r requirements.txt
```

---

## 🖥️ Running the Service

Launch the Nextora Print Service server:

```powershell
python main.py
```

By default, the server listens on **`http://127.0.0.1:8989`**.

### Verify Service Health
Open your browser or run PowerShell `Invoke-RestMethod`:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8989/health"
Invoke-RestMethod -Uri "http://127.0.0.1:8989/status"
```

---

## 🛠️ Development Workflow & Testing

Run the automated test suite using `pytest`:

```powershell
python -m pytest tests -v
```

### Test Coverage Includes (34 Passing Tests):
- **`tests/test_health_api.py`**: Verifies `/health` and `/version` endpoints.
- **`tests/test_status_api.py`**: Verifies `/status` runtime inspection payload.
- **`tests/test_database.py`**: Validates SQLite table initialization, repository CRUD operations, and retention cleanup.
- **`tests/test_config.py`**: Validates fallback configuration loading and `config.json` parsing.
- **`tests/test_discovery_service.py`**: Validates Windows printer enumeration, connection classification, diagnostic evaluation, and printer monitoring diffs.
- **`tests/test_adapters.py`**: Validates hardware printer adapters (`WindowsRawAdapter`, `LanEscposAdapter`, `UsbEscposAdapter`) and `PrinterAdapterFactory`.
- **`tests/test_builders.py`**: Validates ESC/POS receipt construction (`ReceiptBuilder`), cash drawer kick commands, raster logo graphics (`RasterImageBuilder`), QR codes (`QRCodeBuilder`), and 1D barcodes (`BarcodeBuilder`).
- **`tests/test_queue.py`**: Validates print job lifecycle (`PrintJobManager`), SQLite queue polling, automatic retry on transient failure (`max_retries`), and history recording (`PrintQueueWorker`).
- **`tests/test_print_api.py`**: Validates REST endpoints for printer discovery, profile CRUD, print queue submission & cancellation, cash drawer pulse commands, history/error inspection, and maintenance cleanup.

---

## 🔒 Security Notes

- **Localhost Only**: The service is configured by default with `localhost_only: true` in `config.json`. Any request originating from an external network address is rejected automatically.
