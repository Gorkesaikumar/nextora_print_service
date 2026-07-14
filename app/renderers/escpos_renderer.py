"""ESC/POS Renderer for converting ReceiptObject data into printable binary streams."""

import logging
from typing import Any, Dict, List, Optional, Union
from app.builders.receipt_builder import ReceiptBuilder, ReceiptObject
from app.templates.receipt_templates.factory import ReceiptTemplateFactory

logger = logging.getLogger("nextora_print_service.renderers.escpos")


class EscposRenderer:
    """Converts structured ReceiptObject instances into raw ESC/POS binary payloads."""

    @classmethod
    def render(
        cls,
        receipt: Union[ReceiptObject, Dict[str, Any]],
        settings: Optional[Dict[str, Any]] = None,
    ) -> bytes:
        """Render a ReceiptObject or JSON dictionary into printable ESC/POS bytes.

        Does NOT print or queue job to hardware.
        """
        if isinstance(receipt, dict):
            receipt_obj = ReceiptBuilder.build_receipt_object(receipt, settings=settings)
        else:
            receipt_obj = receipt

        # 1. Validate receipt data
        cls.validate_receipt(receipt_obj)

        # 2. Initialize builder with configured paper width
        builder = ReceiptBuilder(paper_width_mm=receipt_obj.paper_width_mm)
        builder.init_printer()

        # 3. Retrieve target template
        template = ReceiptTemplateFactory.get_template(receipt_obj.template_name)

        # 4. Render template sections into ESC/POS buffer
        return template.render_full(receipt_obj, builder)

    @classmethod
    def validate_receipt(cls, receipt: ReceiptObject) -> List[str]:
        """Perform validation checks on structured receipt data."""
        warnings: List[str] = []

        # Validate item count
        if len(receipt.items) > 500:
            msg = f"Large receipt item count: {len(receipt.items)} items."
            logger.warning(msg)
            warnings.append(msg)

        # Validate product names and characters
        for item in receipt.items:
            if len(item.name) > 100:
                msg = f"Extremely long product name detected: '{item.name[:30]}...'"
                logger.debug(msg)
                warnings.append(msg)

        return warnings
