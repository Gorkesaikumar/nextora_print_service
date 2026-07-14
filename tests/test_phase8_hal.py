"""Unit tests for Phase 8 Hardware Abstraction Layer (HAL)."""

from typing import Any, Dict
import pytest
from app import create_app
from app.adapters import (
    PrinterAdapter,
    PrinterAdapterFactory,
    USBPrinterAdapter,
    BluetoothPrinterAdapter,
    NetworkPrinterAdapter,
    WindowsSpoolerAdapter,
    EscposAdapter,
)
from app.models.entities import PrinterProfileModel
from app.services.print_engine import PrintEngine
from app.utils.compat import TestClient


def test_every_adapter_capabilities_and_lifecycle():
    """Verify each HAL adapter exposes required capabilities and connects/disconnects cleanly."""
    adapters = [
        USBPrinterAdapter(name="Test-USB"),
        BluetoothPrinterAdapter(name="Test-BT", mac_address="00:11:22:33:44:55"),
        NetworkPrinterAdapter(name="Test-LAN", host="localhost", port=9100),
        WindowsSpoolerAdapter(name="TestPrinter"),
        EscposAdapter(name="Test-ESCPOS"),
    ]

    required_keys = {
        "supports_qr",
        "supports_barcode",
        "supports_logo",
        "supports_auto_cut",
        "supports_cash_drawer",
        "supports_unicode",
        "paper_width",
    }

    for adapter in adapters:
        caps = adapter.capabilities()
        assert required_keys.issubset(caps.keys()), f"Adapter {adapter} missing capability keys"

        assert adapter.connect() is True
        assert adapter.is_connected() is True

        st = adapter.status()
        assert st["name"] == adapter.name
        assert st["connected"] is True

        adapter.disconnect()
        assert adapter.is_connected() is False


def test_plugin_architecture_dynamic_registration():
    """Verify dynamic registration of custom hardware adapters without modifying existing engine/factory code."""

    class CustomCloudPrinterAdapter(PrinterAdapter):
        def connect(self) -> bool:
            self._connected = True
            return True

        def disconnect(self) -> None:
            self._connected = False

        def print(self, data: bytes, document_name: str = "Nextora Print Job") -> bool:
            return True

        def capabilities(self) -> Dict[str, Any]:
            return {
                "supports_qr": True,
                "supports_barcode": True,
                "supports_logo": True,
                "supports_auto_cut": False,
                "supports_cash_drawer": False,
                "supports_unicode": True,
                "paper_width": 58,
            }

    PrinterAdapterFactory.register_adapter("cloud_iot", CustomCloudPrinterAdapter)

    profile = PrinterProfileModel(
        name="IoT-POS-1",
        display_name="Cloud IoT Printer",
        printer_type="cloud_iot",
    )
    adapter = PrinterAdapterFactory.create_adapter(profile)
    assert isinstance(adapter, CustomCloudPrinterAdapter)
    assert adapter.capabilities()["paper_width"] == 58


def test_print_engine_hardware_decoupled():
    """Verify PrintEngine works without knowing underlying hardware printer type."""
    engine = PrintEngine()
    result = engine.print_raw(
        printer_name="Virtual_Printer",
        escpos_bytes=b"\x1b@Decoupled Print\n",
        job_id="job-hal-1",
    )
    assert result["success"] is True
    assert result["job_id"] == "job-hal-1"


def test_hal_api_endpoints(tmp_path):
    """Test Phase 8 HAL REST endpoints."""
    config_file = tmp_path / "config.json"
    db_file = tmp_path / "hal_test.db"
    config_file.write_text(
        f'{{"app": {{"service_name": "Nextora Print Service", "localhost_only": false}}, "database": {{"path": "{db_file.as_posix()}"}}}}',
        encoding="utf-8",
    )

    app = create_app(str(config_file))
    client = TestClient(app)

    # 1. GET /adapters
    res_list = client.get("/adapters")
    assert res_list.status_code == 200
    data_list = res_list.json()
    assert "usb" in data_list["adapters"]
    assert "bluetooth" in data_list["adapters"]
    assert "network" in data_list["adapters"]

    # 2. GET /adapters/{name}
    res_bt = client.get("/adapters/bluetooth")
    assert res_bt.status_code == 200
    assert res_bt.json()["adapter_class"] == "BluetoothPrinterAdapter"

    # 3. GET /capabilities/{printer}
    res_caps = client.get("/capabilities/POS_Cafe")
    assert res_caps.status_code == 200
    data_caps = res_caps.json()
    assert data_caps["printer"] == "POS_Cafe"
    assert "capabilities" in data_caps
    assert "paper_width" in data_caps["capabilities"]
