"""Abstract base template for receipt rendering."""

import textwrap
from abc import ABC, abstractmethod
from typing import List
from app.builders.receipt_builder import ReceiptBuilder, ReceiptObject


class BaseReceiptTemplate(ABC):
    """Base class for receipt templates with text alignment and wrapping helpers."""

    def render_full(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> bytes:
        """Execute full template rendering flow."""
        self.render_header(receipt, builder)
        self.render_metadata(receipt, builder)
        self.render_items(receipt, builder)
        self.render_totals(receipt, builder)
        self.render_footer(receipt, builder)
        builder.feed_lines(4)
        builder.cut_paper(partial=False)
        return builder.build()

    @abstractmethod
    def render_header(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        """Render store/restaurant header section."""

    @abstractmethod
    def render_metadata(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        """Render invoice/order metadata section."""

    @abstractmethod
    def render_items(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        """Render item list section."""

    @abstractmethod
    def render_totals(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        """Render financial summary section."""

    @abstractmethod
    def render_footer(self, receipt: ReceiptObject, builder: ReceiptBuilder) -> None:
        """Render footer section."""

    @staticmethod
    def wrap_text(text: str, width: int) -> List[str]:
        """Automatically wrap text to fit within column width."""
        if not text:
            return []
        cleaned = text.replace("\r", "")
        lines = []
        for line in cleaned.split("\n"):
            wrapped = textwrap.wrap(line, width=width)
            if wrapped:
                lines.extend(wrapped)
            else:
                lines.append("")
        return lines

    @staticmethod
    def format_key_value(key: str, value: str, width: int) -> str:
        """Format left-right aligned row (key on left, value on right)."""
        value_str = str(value)
        key_str = str(key)
        available = width - len(value_str)
        if available <= len(key_str):
            key_part = key_str[: max(0, available - 1)] + " "
        else:
            spaces = available - len(key_str)
            key_part = key_str + (" " * spaces)
        return f"{key_part}{value_str}"
