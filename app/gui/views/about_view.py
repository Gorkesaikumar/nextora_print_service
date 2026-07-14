"""About View for Nextora Print Engine Desktop Application."""

from typing import Any, Dict


class AboutView:
    """About dialog metrics and metadata."""

    def get_info(self) -> Dict[str, Any]:
        return {
            "app_name": "Nextora Print Engine",
            "version": "2.4.0",
            "developer": "Nextora POS Systems",
            "license": "Commercial Enterprise",
            "website": "https://nextora.io",
            "support": "support@nextora.io",
            "copyright": "© 2026 Nextora Print Systems. All rights reserved.",
        }
