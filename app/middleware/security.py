"""Security middleware restricting HTTP request traffic to Localhost loopback."""

import logging
from typing import Callable
from app.security.localhost import is_localhost_ip
from app.utils.compat import Request, JSONResponse

logger = logging.getLogger("nextora_print_service.security")


def LocalhostSecurityMiddleware(request: Request, call_next: Callable) -> Any:  # type: ignore
    """Middleware intercepts requests and blocks external remote origins."""
    client = getattr(request, "client", None)
    client_ip = getattr(client, "host", "127.0.0.1") if client else "127.0.0.1"

    if not is_localhost_ip(client_ip):
        logger.warning("Rejected unauthorized remote request from IP: %s", client_ip)
        return JSONResponse(
            status_code=403,
            content={
                "error": "Forbidden",
                "message": "Nextora Print Service accepts requests exclusively from Localhost (127.0.0.1).",
            },
        )

    return call_next(request)
