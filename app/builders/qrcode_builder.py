"""QR Code builder for ESC/POS thermal printers."""

import logging
from typing import Optional
from app.builders.escpos_constants import GS
from app.builders.raster_builder import RasterImageBuilder

logger = logging.getLogger("nextora_print_service.builders.qrcode")


class QRCodeBuilder:
    """Generates ESC/POS native QR code commands or raster QR images."""

    @staticmethod
    def build_native_qrcode(data: str, module_size: int = 6) -> bytes:
        """Generate ESC/POS native Model 2 QR code command sequence."""
        if not data:
            return b""

        payload = data.encode("utf-8")
        data_len = len(payload) + 3

        cmd = bytearray()
        # 1. Select QR code model (Model 2): GS ( k 4 0 49 65 50 0
        cmd.extend(GS + b"(k\x04\x00\x31\x41\x32\x00")

        # 2. Set module size: GS ( k 3 0 49 67 n
        n = max(1, min(16, module_size))
        cmd.extend(GS + b"(k\x03\x00\x31\x43" + bytes([n]))

        # 3. Set error correction level (Level M = 49): GS ( k 3 0 49 69 49
        cmd.extend(GS + b"(k\x03\x00\x31\x45\x31")

        # 4. Store data in symbol storage area: GS ( k pL pH 49 80 [data]
        p_l = data_len & 0xFF
        p_h = (data_len >> 8) & 0xFF
        cmd.extend(GS + b"(k" + bytes([p_l, p_h]) + b"\x31\x50\x30" + payload)

        # 5. Print symbol data: GS ( k 3 0 49 81 m
        cmd.extend(GS + b"(k\x03\x00\x31\x51\x30")

        return bytes(cmd)

    @staticmethod
    def build_raster_qrcode(data: str, box_size: int = 6, border: int = 2) -> bytes:
        """Generate a QR code via python-qrcode library and convert to ESC/POS raster format."""
        if not data:
            return b""

        try:
            import qrcode  # type: ignore

            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_M,
                box_size=box_size,
                border=border,
            )
            qr.add_data(data)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            return RasterImageBuilder.to_raster_bytes(img, dither=False)
        except Exception as e:
            logger.error("Failed to generate raster QR code: %s", e)
            return b""
