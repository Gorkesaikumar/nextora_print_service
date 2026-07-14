# Nextora Print Service — Installation Guide

## System Requirements

| Component | Minimum |
|-----------|---------|
| Operating System | Windows 10 / Windows Server 2019 or newer |
| CPU | Dual-core 1.5 GHz |
| RAM | 512 MB free |
| Disk Space | 200 MB |
| .NET Runtime | Not required |
| Python Runtime | Bundled (no separate install needed) |
| Privileges | Administrator (for service registration only) |

---

## Quick Install (Recommended)

1. Download **NextoraPrintServiceSetup.exe** from the releases page.
2. Right-click → **Run as Administrator**.
3. Follow the wizard:

| Step | Action |
|------|--------|
| Welcome | Read and click **Next** |
| License Agreement | Accept the EULA |
| Installation Folder | Default: `C:\Program Files\Nextora Print Service` |
| Service Configuration | Set port (default **8989**) |
| Printer Detection | The installer auto-detects installed printers |
| Test Print | Optional — verifies communication |
| Finish | Service starts automatically |

4. The **Nextora Print Manager** icon appears in your system tray.

---

## What Gets Installed

```
C:\Program Files\Nextora Print Service\
├── NextoraPrintService.exe   ← Windows Service (auto-start)
├── NextoraPrintManager.exe   ← Desktop Management Console
├── config.json               ← Runtime configuration
├── assets\                   ← Icons and resources
└── installer\                ← Post-install / uninstall helpers
```

| Component | Description |
|-----------|-------------|
| **NextoraPrintService** | FastAPI + Uvicorn engine running as Windows Service |
| **NextoraPrintManager** | System-tray desktop application |

---

## Silent / Automated Installation

```powershell
# Silent install (IT deployment / Group Policy)
NextoraPrintServiceSetup.exe /SILENT /SUPPRESSMSGBOXES /DIR="D:\Nextora"

# Fully unattended
NextoraPrintServiceSetup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
```

---

## Verifying Installation

Open **Services** (`services.msc`) and confirm **Nextora Print Service** shows:
- Status: **Running**
- Startup Type: **Automatic**

Or open a command prompt:
```cmd
sc query NextoraPrintService
```

Test the REST API:
```cmd
curl http://127.0.0.1:8989/health
```
Expected response: `{"status":"ok",...}`

---

## Upgrade

Run the new installer over the existing installation. It will:
1. Stop the running service
2. Replace executables
3. Preserve `config.json` and printer profiles
4. Restart the service

---

## Uninstall

Via **Control Panel → Apps & Features → Nextora Print Service → Uninstall**.

Or silently:
```cmd
"C:\Program Files\Nextora Print Service\unins000.exe" /SILENT
```
