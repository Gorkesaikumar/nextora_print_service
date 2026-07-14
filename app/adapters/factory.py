"""Hardware Abstraction Layer Printer Adapter Factory with Plugin Architecture."""

import logging
from typing import Any, Dict, Optional, Type
from app.adapters.base_adapter import PrinterAdapter
from app.adapters.usb_adapter import USBPrinterAdapter
from app.adapters.bluetooth_adapter import BluetoothPrinterAdapter
from app.adapters.network_adapter import NetworkPrinterAdapter
from app.adapters.windows_spooler_adapter import WindowsSpoolerAdapter
from app.adapters.escpos_adapter import EscposAdapter
from app.models.entities import PrinterProfileModel

logger = logging.getLogger("nextora_print_service.adapters.factory")


class PrinterAdapterFactory:
    """Dynamic Adapter Factory with extensible Plugin Architecture for Phase 8 HAL."""

    _REGISTRY: Dict[str, Type[PrinterAdapter]] = {}

    @classmethod
    def register_adapter(cls, printer_type: str, adapter_class: Type[PrinterAdapter]) -> None:
        """Register a new printer hardware adapter type dynamically (Plugin Architecture)."""
        cls._REGISTRY[printer_type.lower()] = adapter_class
        logger.info("Registered adapter plugin '%s' -> %s", printer_type.lower(), adapter_class.__name__)

    @classmethod
    def create_adapter(cls, profile: Any) -> PrinterAdapter:
        """Instantiate hardware adapter matching printer_type in profile."""
        import json

        if isinstance(profile, str):
            profile = PrinterProfileModel(
                name=profile,
                display_name=profile,
                printer_type="windows_spooler",
                port_or_path=profile,
            )

        printer_type = (getattr(profile, "printer_type", None) or "windows_spooler").lower()

        if printer_type == "escpos_lan":
            target = getattr(profile, "port_or_path", "") or "127.0.0.1:9100"
            if ":" in target:
                host, port_str = target.split(":", 1)
                port = int(port_str) if port_str.isdigit() else 9100
            else:
                host = target
                port = 9100
            return NetworkPrinterAdapter(name=getattr(profile, "name", "LAN Printer"), profile=profile, host=host, port=port)

        if printer_type == "escpos_usb":
            metadata = {}
            if getattr(profile, "metadata_json", None):
                try:
                    metadata = json.loads(profile.metadata_json)
                except Exception:
                    metadata = {}
            vid = int(metadata.get("id_vendor", 0x04B8))
            pid = int(metadata.get("id_product", 0x0E15))
            return USBPrinterAdapter(
                name=getattr(profile, "name", "USB Printer"),
                profile=profile,
                vendor_id=vid,
                product_id=pid,
                id_vendor=vid,
                id_product=pid,
            )

        # Look up in plugin registry
        adapter_cls = cls._REGISTRY.get(printer_type)
        if adapter_cls:
            return adapter_cls(name=getattr(profile, "name", "Printer"), profile=profile)

        logger.warning(
            "Unsupported or unregistered printer_type '%s', defaulting to WindowsSpoolerAdapter",
            printer_type,
        )
        return WindowsSpoolerAdapter(name=getattr(profile, "name", "Printer"), profile=profile)


    @classmethod
    def list_adapters(cls) -> Dict[str, Dict[str, Any]]:
        """Return all registered adapter types and their capabilities."""
        out = {}
        for p_type, cls_type in cls._REGISTRY.items():
            dummy = cls_type(name=p_type)
            out[p_type] = {
                "adapter_class": cls_type.__name__,
                "capabilities": dummy.capabilities(),
            }
        return out

    @classmethod
    def get_adapter_info(cls, adapter_type: str) -> Optional[Dict[str, Any]]:
        """Return information and capabilities for a specific registered adapter type."""
        adapter_cls = cls._REGISTRY.get(adapter_type.lower())
        if not adapter_cls:
            return None
        dummy = adapter_cls(name=adapter_type.lower())
        return {
            "adapter_type": adapter_type.lower(),
            "adapter_class": adapter_cls.__name__,
            "capabilities": dummy.capabilities(),
        }


# Register default Phase 8 Hardware Adapters
PrinterAdapterFactory.register_adapter("usb", USBPrinterAdapter)
PrinterAdapterFactory.register_adapter("escpos_usb", USBPrinterAdapter)
PrinterAdapterFactory.register_adapter("bluetooth", BluetoothPrinterAdapter)
PrinterAdapterFactory.register_adapter("network", NetworkPrinterAdapter)
PrinterAdapterFactory.register_adapter("lan", NetworkPrinterAdapter)
PrinterAdapterFactory.register_adapter("escpos_lan", NetworkPrinterAdapter)
PrinterAdapterFactory.register_adapter("windows_spooler", WindowsSpoolerAdapter)
PrinterAdapterFactory.register_adapter("windows_raw", WindowsSpoolerAdapter)
PrinterAdapterFactory.register_adapter("escpos", EscposAdapter)
