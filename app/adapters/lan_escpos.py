"""LAN ESC/POS adapter compatibility module."""

from app.adapters.network_adapter import NetworkPrinterAdapter

LanEscposAdapter = NetworkPrinterAdapter

__all__ = ["NetworkPrinterAdapter", "LanEscposAdapter"]
