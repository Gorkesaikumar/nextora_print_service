"""Django signals for Nextora POS automatic print triggers."""

import logging
from django.conf import settings
from django.dispatch import Signal, receiver

logger = logging.getLogger("nextora_pos.printing.signals")

# Signals emitted by Nextora POS Billing/Ordering when transactions complete
payment_completed = Signal()
invoice_created = Signal()


@receiver(payment_completed)
def handle_payment_completed(sender, invoice_data=None, **kwargs):
    """Automatically trigger receipt printing when a payment completes."""
    from printing.models import PrinterAdminSetting
    from printing.services.print_service import PrintService

    auto_print = getattr(settings, "AUTO_PRINT_RECEIPT", True)
    admin_st = PrinterAdminSetting.get_settings()
    if not auto_print or not admin_st.auto_print:
        logger.info("Auto print disabled, skipping signal handler for invoice %s", (invoice_data or {}).get("number"))
        return

    if not invoice_data:
        return

    logger.info("payment_completed signal received for invoice %s -> generating print job", invoice_data.get("number"))
    service = PrintService()
    try:
        service.print_invoice(invoice_data)
    except Exception as e:
        logger.error("Error in handle_payment_completed signal handler: %s", e)
