"""Django App Configuration for Nextora Printing integration."""

from django.apps import AppConfig


class PrintingConfig(AppConfig):
    name = "printing"
    verbose_name = "Nextora Print Engine Integration"

    def ready(self):
        # Connect signals
        try:
            import printing.signals.handlers  # noqa: F401
        except ImportError:
            pass
