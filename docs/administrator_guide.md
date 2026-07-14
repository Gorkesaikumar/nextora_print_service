# Nextora Print Service — Administrator Guide

## Service Management

### Start / Stop / Restart (GUI)
Open `services.msc` → find **Nextora Print Service** → right-click.

### Start / Stop / Restart (CLI — requires Administrator)
```cmd
sc start NextoraPrintService
sc stop  NextoraPrintService
sc query NextoraPrintService
```

### View Windows Event Log
```powershell
Get-EventLog -LogName Application -Source "Nextora Print Service" -Newest 50
```

---

## Configuration (`config.json`)

Located at: `C:\Program Files\Nextora Print Service\config.json`

```json
{
  "app": {
    "service_name": "Nextora Print Service",
    "service_port": 8989,
    "host": "127.0.0.1",
    "localhost_only": true,
    "start_with_windows": true
  },
  "logging": {
    "level": "INFO",
    "log_dir": "logs",
    "max_bytes": 10485760,
    "backup_count": 5
  },
  "printer": {
    "default_printer": null,
    "auto_detect_usb": true,
    "default_paper_width_mm": 80,
    "hardware_poll_interval_sec": 30
  }
}
```

After editing, restart the service for changes to take effect.

---

## REST API Reference

Base URL: `http://127.0.0.1:8989`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Service liveness probe |
| GET | `/status` | Diagnostic status |
| GET | `/printers` | List discovered printers |
| POST | `/printers/scan` | Trigger printer discovery |
| POST | `/print` | Submit print job |
| GET | `/jobs` | List queued jobs |
| GET | `/routing/status` | Routing engine status |
| GET | `/stations` | Production stations |
| POST | `/stations` | Register/update station |
| GET | `/routing/rules` | Configured routing rules |
| POST | `/routing/test` | Simulate order routing |

---

## Printer Profiles

Printer profiles define hardware connections for each station.

### Add Profile (via API)
```bash
curl -X POST http://127.0.0.1:8989/profiles \
  -H "Content-Type: application/json" \
  -d '{
    "name": "POS_Kitchen",
    "display_name": "Kitchen Printer",
    "printer_type": "windows_raw",
    "port_or_path": "\\\\SERVER\\KitchenPrinter",
    "paper_width_mm": 80,
    "is_default": false
  }'
```

---

## Production Station Routing

Configure which printer receives Kitchen / Bar / Bakery tickets:

```bash
curl -X POST http://127.0.0.1:8989/stations \
  -H "Content-Type: application/json" \
  -d '{
    "name": "KITCHEN",
    "display_name": "Hot Kitchen",
    "primary_printer": "POS_Kitchen",
    "secondary_printer": "POS_Kitchen_Backup",
    "emergency_printer": "POS_Receipt"
  }'
```

---

## Crash Recovery

The service is configured to automatically restart after a crash:

| Failure | Action | Delay |
|---------|--------|-------|
| 1st crash | Restart | 5 seconds |
| 2nd crash | Restart | 30 seconds |
| 3rd crash | Restart | 60 seconds |
| After 24 h | Counter reset | — |

View the Windows Event Log for crash details.

---

## Log Files

Logs are written to: `%APPDATA%\Nextora\PrintService\logs\`

| File | Contents |
|------|----------|
| `nextora_print_service.log` | Main application log (rotated at 10 MB) |

---

## Security

- The API binds to `127.0.0.1` only (localhost-only) by default.
- The Windows Firewall rule only allows connections from `127.0.0.1`.
- API key authentication is required for all `/print` requests from the Django POS.
