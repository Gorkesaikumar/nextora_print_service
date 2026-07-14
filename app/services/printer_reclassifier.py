"""Printer Reclassification Service for Nextora Print Service.

Re-runs the centralized PrinterClassifier on all existing database records
to fix stale classification data (e.g., virtual printers incorrectly marked
as physical, missing is_virtual flag, etc.).

Usage:
    service = PrinterReclassificationService(printer_repo)
    result = service.reclassify_all()
    # result = {"reclassified": 5, "changes": [...]}
"""

import logging
from typing import Any, Dict, List
from app.database.repositories import DiscoveredPrinterRepository
from app.services.printer_classifier import PrinterClassifier

logger = logging.getLogger("nextora_print_service.services.reclassifier")


class PrinterReclassificationService:
    """Re-runs centralized classification on all discovered printers in database.

    This fixes stale records where is_virtual, is_physical, is_test, or
    connection_type may have been incorrectly set by older classification logic.
    """

    def __init__(self, printer_repo: DiscoveredPrinterRepository):
        self.printer_repo = printer_repo

    def reclassify_all(self) -> Dict[str, Any]:
        """Reclassify all printers in the database.

        Returns:
            dict with "reclassified" count, "total" count, and "changes" list.
        """
        all_printers = self.printer_repo.get_all_printers()
        changes: List[Dict[str, Any]] = []

        for printer in all_printers:
            classification = PrinterClassifier.classify(
                printer_name=printer.printer_name,
                driver_name=printer.driver_name,
                port_name=printer.port_name,
                attributes=printer.attributes,
                location=printer.location,
                comment=printer.comment,
            )

            # Check if classification changed
            old_values = {
                "connection_type": printer.connection_type,
                "is_physical": printer.is_physical,
                "is_virtual": printer.is_virtual,
                "is_test": printer.is_test,
                "printer_capability": printer.printer_capability,
            }

            new_values = {
                "connection_type": classification.connection_type,
                "is_physical": classification.is_physical,
                "is_virtual": classification.is_virtual,
                "is_test": classification.is_test,
                "printer_capability": classification.printer_capability,
            }

            has_changes = any(old_values[k] != new_values[k] for k in old_values)

            if has_changes:
                # Apply new classification
                printer.connection_type = classification.connection_type
                printer.is_physical = classification.is_physical
                printer.is_virtual = classification.is_virtual
                printer.is_test = classification.is_test
                printer.printer_capability = classification.printer_capability
                printer.classification_notes = classification.classification_notes
                self.printer_repo.save_printer(printer)

                field_changes = []
                for k in old_values:
                    if old_values[k] != new_values[k]:
                        field_changes.append({
                            "field": k,
                            "old": old_values[k],
                            "new": new_values[k],
                        })

                change_record = {
                    "printer_name": printer.printer_name,
                    "changes": field_changes,
                }
                changes.append(change_record)

                logger.info(
                    "Printer classification updated: %s — %s",
                    printer.printer_name,
                    "; ".join(f"{c['field']}: {c['old']} -> {c['new']}" for c in field_changes),
                )

        result = {
            "total": len(all_printers),
            "reclassified": len(changes),
            "changes": changes,
        }

        logger.info(
            "Reclassification complete: %d/%d printers updated",
            len(changes), len(all_printers),
        )

        return result
