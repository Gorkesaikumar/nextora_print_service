"""Hardware Abstraction Layer (HAL) printer adapters package."""

from app.adapters.base_adapter import PrinterAdapter
from app.adapters.base import BasePrinterAdapter
from app.adapters.usb_adapter import USBPrinterAdapter
from app.adapters.bluetooth_adapter import BluetoothPrinterAdapter
from app.adapters.network_adapter import NetworkPrinterAdapter
from app.adapters.windows_spooler_adapter import WindowsSpoolerAdapter
from app.adapters.escpos_adapter import EscposAdapter
from app.adapters.factory import PrinterAdapterFactory
from app.adapters.lan_escpos import LanEscposAdapter
from app.adapters.usb_escpos import USBEscposAdapter as UsbEscposAdapter
from app.adapters.windows_raw import WindowsRawAdapter

__all__ = [
    "PrinterAdapter",
    "BasePrinterAdapter",
    "USBPrinterAdapter",
    "BluetoothPrinterAdapter",
    "NetworkPrinterAdapter",
    "WindowsSpoolerAdapter",
    "EscposAdapter",
    "PrinterAdapterFactory",
    "WindowsRawAdapter",
    "LanEscposAdapter",
    "UsbEscposAdapter",
]
