"""Hardware Abstraction Layer (HAL) base adapter compatibility module."""

from app.adapters.base_adapter import PrinterAdapter

# Backward compatibility alias
BasePrinterAdapter = PrinterAdapter

__all__ = ["PrinterAdapter", "BasePrinterAdapter"]
