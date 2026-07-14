"""Unit tests for Nextora hardware printer adapters and factory."""

import json
from unittest.mock import MagicMock, patch
import pytest
from app.adapters import (
    LanEscposAdapter,
    PrinterAdapterFactory,
    UsbEscposAdapter,
    WindowsRawAdapter,
)
from app.models.entities import PrinterProfileModel


def test_windows_raw_adapter_success():
    mock_win32 = MagicMock()
    mock_handle = MagicMock()
    mock_win32.OpenPrinter.return_value = mock_handle

    adapter = WindowsRawAdapter("EPSON TM-T88VI", win32print_module=mock_win32)
    assert not adapter.is_connected()

    assert adapter.open() is True
    assert adapter.is_connected() is True
    mock_win32.OpenPrinter.assert_called_once_with("EPSON TM-T88VI")

    payload = b"\x1b@Hello World\n"
    assert adapter.print_raw(payload, document_name="Receipt #101") is True
    mock_win32.StartDocPrinter.assert_called_once_with(
        mock_handle, 1, ("Receipt #101", None, "RAW")
    )
    mock_win32.StartPagePrinter.assert_called_once_with(mock_handle)
    mock_win32.WritePrinter.assert_called_once_with(mock_handle, payload)
    mock_win32.EndPagePrinter.assert_called_once_with(mock_handle)
    mock_win32.EndDocPrinter.assert_called_once_with(mock_handle)

    adapter.close()
    assert not adapter.is_connected()
    mock_win32.ClosePrinter.assert_called_once_with(mock_handle)


def test_windows_raw_adapter_context_manager():
    mock_win32 = MagicMock()
    mock_handle = MagicMock()
    mock_win32.OpenPrinter.return_value = mock_handle

    adapter = WindowsRawAdapter("Test Printer", win32print_module=mock_win32)
    with adapter as p:
        assert p.is_connected()
        p.print_raw(b"test")

    assert not adapter.is_connected()


def test_lan_escpos_adapter_success():
    adapter = LanEscposAdapter(host="192.168.1.100", port=9100)
    mock_sock = MagicMock()

    with patch("socket.create_connection", return_value=mock_sock) as mock_conn:
        assert adapter.open() is True
        assert adapter.is_connected() is True
        mock_conn.assert_called_once_with(("192.168.1.100", 9100), timeout=3.0)

        assert adapter.print_raw(b"\x1b@LAN Print") is True
        mock_sock.sendall.assert_called_once_with(b"\x1b@LAN Print")

        adapter.close()
        assert not adapter.is_connected()


def test_usb_escpos_adapter_injected_mock():
    mock_printer = MagicMock()
    adapter = UsbEscposAdapter(id_vendor=0x04B8, id_product=0x0E15, escpos_printer=mock_printer)

    assert adapter.open() is True
    assert adapter.is_connected() is True

    assert adapter.print_raw(b"\x1b@USB Print") is True
    mock_printer._raw.assert_called_once_with(b"\x1b@USB Print")

    adapter.close()
    assert not adapter.is_connected()


def test_printer_adapter_factory():
    raw_profile = PrinterProfileModel(
        name="WinPrinter",
        display_name="Windows Thermal",
        printer_type="windows_raw",
        port_or_path="EPSON Receipt",
    )
    raw_adapter = PrinterAdapterFactory.create_adapter(raw_profile)
    assert isinstance(raw_adapter, WindowsRawAdapter)
    assert raw_adapter.printer_name == "EPSON Receipt"

    lan_profile = PrinterProfileModel(
        name="LanPrinter",
        display_name="LAN Thermal",
        printer_type="escpos_lan",
        port_or_path="10.0.0.50:9100",
    )
    lan_adapter = PrinterAdapterFactory.create_adapter(lan_profile)
    assert isinstance(lan_adapter, LanEscposAdapter)
    assert lan_adapter.host == "10.0.0.50"
    assert lan_adapter.port == 9100

    usb_profile = PrinterProfileModel(
        name="UsbPrinter",
        display_name="USB Thermal",
        printer_type="escpos_usb",
        metadata_json=json.dumps({"id_vendor": 0x1234, "id_product": 0x5678}),
    )
    usb_adapter = PrinterAdapterFactory.create_adapter(usb_profile)
    assert isinstance(usb_adapter, UsbEscposAdapter)
    assert usb_adapter.id_vendor == 0x1234
    assert usb_adapter.id_product == 0x5678
