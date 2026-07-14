"""Raster image builder for ESC/POS thermal printers."""

import base64
import io
import logging
from typing import Optional, Union
from PIL import Image
from app.builders.escpos_constants import GS

logger = logging.getLogger("nextora_print_service.builders.raster")


class RasterImageBuilder:
    """Converts images into ESC/POS monochrome raster command sequence (GS v 0)."""

    _IMAGE_CACHE: dict = {}

    @classmethod
    def clear_cache(cls) -> None:
        """Clear the in-memory ESC/POS raster image cache."""
        cls._IMAGE_CACHE.clear()

    @staticmethod
    def to_raster_bytes(
        image_source: Union[bytes, str, Image.Image],
        max_width_dots: int = 576,
        dither: bool = True,
    ) -> bytes:
        """Convert PIL Image, raw bytes, file path, or base64 string to ESC/POS raster command."""
        cache_key = None
        if isinstance(image_source, str):
            cache_key = f"{image_source}:{max_width_dots}:{dither}"
            if cache_key in RasterImageBuilder._IMAGE_CACHE:
                return RasterImageBuilder._IMAGE_CACHE[cache_key]

        try:
            image = RasterImageBuilder._load_image(image_source)

            if image is None:
                return b""

            # Resize proportionally to fit paper width and align to multiple of 8
            width, height = image.size
            if width > max_width_dots:
                ratio = max_width_dots / float(width)
                height = int(height * ratio)
                width = max_width_dots

            # Ensure width is divisible by 8 bytes
            width = (width // 8) * 8
            if width <= 0:
                width = 8
            image = image.resize((width, height), Image.Resampling.LANCZOS)

            # Convert to 1-bit monochrome bitmap
            mono_image = image.convert("1", dither=Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE)

            # Pack bits into raster bytes
            width_bytes = width // 8
            raster_data = bytearray()

            pixels = mono_image.load()
            for y in range(height):
                for x_byte in range(width_bytes):
                    byte_val = 0
                    for bit in range(8):
                        x = x_byte * 8 + bit
                        # In PIL '1' mode, 0 is black, 255 is white. Thermal raster: 1 is black dot.
                        pixel_val = pixels[x, y]
                        if pixel_val == 0:
                            byte_val |= 1 << (7 - bit)
                    raster_data.append(byte_val)

            # Construct GS v 0 command header
            # GS v 0 m xL xH yL yH [data]
            # m = 0 (normal mode)
            x_L = width_bytes & 0xFF
            x_H = (width_bytes >> 8) & 0xFF
            y_L = height & 0xFF
            y_H = (height >> 8) & 0xFF

            header = GS + b"v0\x00" + bytes([x_L, x_H, y_L, y_H])
            result = header + bytes(raster_data)
            if cache_key:
                RasterImageBuilder._IMAGE_CACHE[cache_key] = result
            return result


        except Exception as e:
            logger.error("Failed to convert image to ESC/POS raster format: %s", e)
            return b""

    @staticmethod
    def _load_image(source: Union[bytes, str, Image.Image]) -> Optional[Image.Image]:
        """Helper to load PIL Image from various input source types."""
        if isinstance(source, Image.Image):
            return source

        if isinstance(source, bytes):
            return Image.open(io.BytesIO(source))

        if isinstance(source, str):
            # Check if base64 data URL or encoded string
            if source.startswith("data:image"):
                try:
                    _, encoded = source.split(",", 1)
                    raw = base64.b64decode(encoded)
                    return Image.open(io.BytesIO(raw))
                except Exception:
                    pass
            # Try plain base64
            try:
                raw = base64.b64decode(source, validate=True)
                return Image.open(io.BytesIO(raw))
            except Exception:
                pass
            # Try file path
            try:
                return Image.open(source)
            except Exception as e:
                logger.error("Failed loading image from path '%s': %s", source, e)
                return None

        return None
