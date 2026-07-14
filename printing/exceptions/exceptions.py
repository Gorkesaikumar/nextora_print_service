"""Custom exceptions for Nextora POS Printing App."""


class PrintEngineError(Exception):
    """Base exception for Print Engine integration errors."""
    pass


class PrintEngineOfflineError(PrintEngineError):
    """Raised when the Nextora Print Engine service is offline or unreachable."""
    pass


class PrintJobTimeoutError(PrintEngineError):
    """Raised when a print job request exceeds the configured timeout."""
    pass


class PrinterAuthenticationError(PrintEngineError):
    """Raised when API key or token authentication with the Print Engine fails."""
    pass
