"""REST Client for Nextora POS communicating with the Nextora Print Engine."""

import json
import logging
import time
from typing import Any, Dict, Optional
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from printing.exceptions import (
    PrintEngineError,
    PrintEngineOfflineError,
    PrinterAuthenticationError,
    PrintJobTimeoutError,
)

logger = logging.getLogger("nextora_pos.printing.client")


class PrintEngineClient:
    """REST client connecting Django Nextora POS to the Nextora Print Engine."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        api_key: Optional[str] = None,
    ):
        self.base_url = (
            base_url
            or getattr(settings, "PRINT_ENGINE_URL", "http://127.0.0.1:9100")
        ).rstrip("/")
        self.timeout = timeout or float(getattr(settings, "PRINT_ENGINE_TIMEOUT", 5.0))
        self.api_key = api_key or getattr(settings, "PRINT_ENGINE_API_KEY", "nextora-secure-key")

    def _headers(self) -> Dict[str, str]:
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-API-Key": self.api_key,
        }

    def _request(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        retries: int = 2,
    ) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        data_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None

        for attempt in range(retries + 1):
            req = urllib.request.Request(url, data=data_bytes, headers=self._headers(), method=method.upper())
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw) if raw else {"success": True}
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    raise PrinterAuthenticationError(f"Authentication failed with Print Engine: HTTP {e.code}")
                try:
                    err_body = json.loads(e.read().decode("utf-8"))
                except Exception:
                    err_body = {"error": f"HTTP {e.code}: {e.reason}"}
                logger.warning("PrintEngineClient HTTPError %s -> %s", path, err_body)
                return {"success": False, "error": err_body.get("error", str(e))}
            except (TimeoutError, urllib.error.URLError) as e:
                if "timed out" in str(e).lower() or isinstance(e, TimeoutError):
                    if attempt == retries:
                        raise PrintJobTimeoutError(f"Print Engine request timed out after {self.timeout}s: {e}")
                if attempt == retries:
                    logger.error("Print Engine offline or unreachable at %s: %s", url, e)
                    raise PrintEngineOfflineError(f"Print Engine offline at {self.base_url}: {e}")
                time.sleep(0.2 * (2 ** attempt))

        raise PrintEngineOfflineError("Print Engine communication failed after retries")

    def health_check(self) -> Dict[str, Any]:
        """Check if Nextora Print Engine is online and healthy."""
        return self._request("GET", "/health", retries=1)

    def get_printer_status(self, printer_name: str) -> Dict[str, Any]:
        """Query specific printer hardware validation status."""
        path = f"/printers/validate?printer_name={urllib.parse.quote(printer_name)}"
        return self._request("GET", path, retries=1)

    def send_print_job(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Submit a structured receipt JSON payload to POST /print."""
        logger.info("Submitting print job to Print Engine: invoice=%s", payload.get("invoice", {}).get("number"))
        return self._request("POST", "/print", payload=payload, retries=1)

    def check_job_status(self, job_id: str) -> Dict[str, Any]:
        """Check queue or status of a specific print job."""
        return self._request("GET", "/queue/status")
