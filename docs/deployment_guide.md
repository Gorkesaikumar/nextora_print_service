# Nextora Print Service — Deployment Guide

## Build Process Overview

```
Source Code
    │
    ▼
PyInstaller (build_service.py)       PyInstaller (build_manager.py)
    │                                        │
    ▼                                        ▼
dist/NextoraPrintService.exe    dist/NextoraPrintManager.exe
    │                                        │
    └──────────────────┬────────────────────┘
                       ▼
              Inno Setup (setup.iss)
                       │
                       ▼
          dist/NextoraPrintServiceSetup.exe
```

---

## Step-by-Step Build

### Prerequisites

```powershell
# Install build dependencies
pip install pyinstaller>=6.8.0 pywin32>=306

# Verify Inno Setup 6 is installed
iscc /?
```

### 1. Build Executables

```powershell
cd "D:\Nextora Print Service"

# Build the Windows Service executable
python installer\build_service.py

# Build the Desktop Manager executable
python installer\build_manager.py
```

Output:
```
dist/
├── NextoraPrintService.exe   (~35 MB)
└── NextoraPrintManager.exe   (~45 MB)
```

### 2. Compile Installer

```cmd
iscc installer\setup.iss
```

Output: `dist\NextoraPrintServiceSetup.exe`

---

## CI/CD Integration (GitHub Actions example)

```yaml
name: Build Installer

on:
  push:
    tags: ['v*']

jobs:
  build:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: pip install -r requirements.txt

      - name: Build Service EXE
        run: python installer/build_service.py

      - name: Build Manager EXE
        run: python installer/build_manager.py

      - name: Install Inno Setup
        run: choco install innosetup -y

      - name: Compile Installer
        run: iscc installer\setup.iss

      - name: Upload Installer
        uses: actions/upload-artifact@v4
        with:
          name: NextoraPrintServiceSetup
          path: dist\NextoraPrintServiceSetup.exe
```

---

## Enterprise / Multi-Restaurant Deployment

### Group Policy Silent Install

```powershell
# Deploy via GPO startup script
\\domain\SYSVOL\scripts\deploy_nextora.ps1

$installer = "\\fileserver\software\NextoraPrintServiceSetup.exe"
Start-Process $installer -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -Wait
```

### Configuration Management

Pre-configure `config.json` before packaging:
- Set `service_port` per restaurant (if different)
- Set `default_printer` name
- Set logging level (`INFO` for production, `DEBUG` for support)

Bundle the customised `config.json` in the installer by replacing the source file before running `iscc`.

---

## Port Customisation

If port 8989 is in use:

1. Edit `config.json` → `"service_port": 9100`
2. Update `installer/setup.iss` → `"localport=9100"`
3. Rebuild installer
4. Update Django POS setting `PRINT_ENGINE_URL = "http://127.0.0.1:9100"`

---

## Rollback Procedure

1. Stop service: `sc stop NextoraPrintService`
2. Run previous installer version (repair mode)
3. Start service: `sc start NextoraPrintService`

Configuration (`config.json`, `printer_profiles.db`) is preserved across installs.

---

## Production Checklist

- [ ] Installer built from tagged release (`git tag v1.0.0`)
- [ ] Installer tested on clean Windows 10 VM
- [ ] Service confirmed `RUNNING` in `services.msc`
- [ ] `GET /health` returns `{"status":"ok"}`
- [ ] Test print succeeds on all configured printers
- [ ] Django POS `payment_completed` signal triggers automatic receipt printing
- [ ] Reboot test: service restarts automatically
- [ ] Kill test: service recovers within 5 seconds
- [ ] Event Viewer shows no errors
- [ ] Uninstall tested: service removed, shortcuts removed, config preserved
