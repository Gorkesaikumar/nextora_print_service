# Nextora Print Service — Troubleshooting Guide

## Diagnostic Checklist

Run these commands first before diving into specific issues:

```cmd
:: 1. Check if service is running
sc query NextoraPrintService

:: 2. Test health endpoint
curl http://127.0.0.1:8989/health

:: 3. View Windows Event Log (last 20 entries)
wevtutil qe Application /c:20 /rd:true /f:text /q:"*[System[Provider[@Name='Nextora Print Service']]]"

:: 4. Check listening port
netstat -ano | findstr :8989
```

---

## Common Issues

### Service Won't Start

| Symptom | Cause | Fix |
|---------|-------|-----|
| `1053: Service did not respond` | Port 8989 in use | Change `service_port` in `config.json` and restart |
| `Access Denied` | Not running as Administrator | Right-click → Run as Administrator |
| `The system cannot find the file` | Executable missing | Reinstall or repair |
| Event Log: `Uvicorn crashed` | Python error | Check `nextora_print_service.log` |

**Steps to diagnose:**
1. Open `services.msc` → right-click **Nextora Print Service** → **Properties** → note the error code
2. Open Windows Event Viewer → **Windows Logs → Application** → filter Source = `Nextora Print Service`
3. Check log file: `%APPDATA%\Nextora\PrintService\logs\nextora_print_service.log`

---

### Printer Not Found

| Symptom | Fix |
|---------|-----|
| `GET /printers` returns empty list | Run `POST /printers/scan` to force re-discovery |
| Printer appears offline | Check Windows Printer & Scanners settings |
| USB receipt printer missing | Reconnect USB cable; install manufacturer driver |
| Network printer timeout | Ping the printer IP; check network switch |

---

### Print Jobs Stuck in Queue

```cmd
:: List pending jobs
curl http://127.0.0.1:8989/jobs

:: Cancel a stuck job
curl -X POST http://127.0.0.1:8989/jobs/cancel -d "{\"job_id\":\"<job_id>\"}"
```

Common causes:
- Printer is offline or out of paper
- Primary printer offline and no backup configured → configure a backup printer via `/stations`

---

### Desktop Manager Won't Open

1. Check system tray — the manager minimises to tray by default
2. Kill any stuck process: `taskkill /F /IM NextoraPrintManager.exe`
3. Relaunch from Start Menu → **Nextora Print Service → Nextora Print Manager**
4. Check `%APPDATA%\Nextora\PrintService\service_status.json` for current service state

---

### Django POS Not Printing

1. Confirm Print Engine is running: `curl http://127.0.0.1:8989/health`
2. Confirm Django `printing` app is in `INSTALLED_APPS`
3. Confirm `PRINT_ENGINE_URL` in Django settings matches the service port
4. Check `PrintJob` table in Django admin for `FAILED` or `PENDING` jobs
5. Run offline queue retry:

```python
from printing.services import PrintService
PrintService().process_offline_queue()
```

---

### High CPU / Memory

The watchdog polls every 30 seconds; the queue worker is event-driven (not polling).

If CPU is high:
1. Check `GET /jobs` — large job backlog?
2. Check log for repeated error loops
3. Restart service: `sc stop NextoraPrintService && sc start NextoraPrintService`

---

## Log Locations

| Log | Location |
|-----|----------|
| Application log | `%APPDATA%\Nextora\PrintService\logs\nextora_print_service.log` |
| Windows Event Log | Event Viewer → Application → Source: Nextora Print Service |
| Service status flag | `%APPDATA%\Nextora\PrintService\service_status.json` |

---

## Repair Installation

```cmd
NextoraPrintServiceSetup.exe /SILENT
```
Running the installer over an existing installation performs a repair without losing configuration.

---

## Collect Diagnostic Bundle

```powershell
# Collect all logs and config for support
$dir = "$env:TEMP\nextora_diag_$(Get-Date -Format yyyyMMdd_HHmmss)"
New-Item -ItemType Directory $dir | Out-Null
Copy-Item "$env:APPDATA\Nextora\PrintService\logs\*" $dir -ErrorAction SilentlyContinue
Copy-Item "$env:APPDATA\Nextora\PrintService\service_status.json" $dir -ErrorAction SilentlyContinue
wevtutil qe Application /c:100 /rd:true /f:text /q:"*[System[Provider[@Name='Nextora Print Service']]]" > "$dir\event_log.txt"
sc query NextoraPrintService > "$dir\service_status.txt"
netstat -ano | findstr :8989 >> "$dir\service_status.txt"
Compress-Archive -Path $dir -DestinationPath "$env:TEMP\nextora_diagnostics.zip"
Write-Host "Diagnostic bundle: $env:TEMP\nextora_diagnostics.zip"
```

Send `nextora_diagnostics.zip` to `support@nextora.app`.
