"""Barcode builder for ESC/POS thermal printers."""

import logging
from typing import Optional
from app.builders.escpos_constants import GS
from app.builders.raster_builder import RasterImageBuilder

logger = logging.getLogger("nextora_print_service.builders.barcode")


class BarcodeBuilder:
    """Generates ESC/POS native 1D barcode commands or raster barcode images."""

    BARCODE_SYSTEMS = {
        "UPCA": 65,
        "UPCE": 66,
        "EAN13": 67,
        "EAN8": 68,
        "CODE39": 69,
        "ITF": 70,
        "CODABAR": 71,
        "CODE93": 72,
        "CODE128": 73,
    }

    @staticmethod
    def build_native_barcode(
        data: str,
        barcode_type: str = "CODE128",
        height_dots: int = 64,
        width_multiplier: int = 2,
        text_position: int = 2,  # 0=No text, 1=Above, 2=Below, 3=Both
    ) -> bytes:
        """Construct native ESC/POS GS k barcode command sequence."""
        if not data:
            return b""

        system_id = BarcodeBuilder.BARCODE_SYSTEMS.get(barcode_type.upper(), 73)
        cmd = bytearray()

        # 1. Set barcode height: GS h n
        cmd.extend(GS + b"h" + bytes([max(1, min(255, height_dots))]))

        # 2. Set barcode width multiplier: GS w n (2 to 6)
        cmd.extend(GS + b"w" + bytes([max(2, min(6, width_multiplier))]))

        # 3. Set HRI character position: GS H n
        cmd.extend(GS + b"H" + bytes([max(0, min(3, text_position))]))

        # 4. Print barcode: GS k m n [data]
        payload = data.encode("ascii", errors="replace")
        if system_id == 73 and not payload.startswith(b"{"):
            # For CODE128, prepend Code Set B selector '{B' if not specified
            payload = b"{B" + payload

        cmd.extend(GS + b"k" + bytes([system_id, len(payload)]) + payload)
        return bytes(cmd)

    @staticmethod
    def build_raster_barcode(
        data: str,
        barcode_type: str = "code128",
    ) -> bytes:
        """Generate a barcode using python-barcode and convert to ESC/POS raster format."""
        if not data:
            return b""

        try:
            import barcode  # type: ignore
            from barcode.writer import ImageWriter  # type: ignore

            bc_class = barcode.get_barcode_class(barcode_type.lower())
            bc = bc_class(data, writer=ImageWriter())
            img = bc.render(
                writer_options={
                    "module_width": 0.3,
                    "module_height": 10.0,
                    "font_size": 10,
                    "text_distance": 2.0,
                    "quiet_zone": 2.0,
                }
            )
            return RasterImageBuilder.to_raster_bytes(img, dither=False)
        except Exception as e:
            logger.error("Failed to generate raster barcode: %s", e)
            return b""
