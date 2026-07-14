"""Nextora Print Engine Desktop Application REST API Client.

Communicates ONLY with http://127.0.0.1:9100.
Never accesses the database or hardware directly.
"""

import json
import logging
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.parse
import urllib.request

logger = logging.getLogger("nextora_print_service.gui.api_client")


class NextoraApiClient:
    """Thread-safe HTTP REST Client for the Nextora Desktop Management Application."""

    def __init__(self, base_url: str = "http://127.0.0.1:9100", timeout: float = 3.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Perform HTTP request against the Nextora Print Engine REST API."""
        url = f"{self.base_url}{path}"
        if params:
            query_str = urllib.parse.urlencode(params)
            url = f"{url}?{query_str}"

        data_bytes = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data_bytes = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                if not raw:
                    return {"success": True}
                return json.loads(raw)
        except urllib.error.HTTPError as e:
            err_body = {}
            try:
                err_body = json.loads(e.read().decode("utf-8"))
            except Exception:
                err_body = {"error": f"HTTP {e.code}: {e.reason}"}
            logger.warning("API error %s %s -> %s", method, path, err_body)
            return err_body
        except Exception as e:
            logger.debug("API connection failed to %s: %s", url, e)
            return {"error": str(e), "success": False, "status": "offline"}

    # --- Dashboard / Health ---
    def get_health(self) -> Dict[str, Any]:
        return self._request("GET", "/health")

    def get_status(self) -> Dict[str, Any]:
        return self._request("GET", "/status")

    # --- Printers ---
    def get_printers(self) -> List[Dict[str, Any]]:
        res = self._request("GET", "/printers")
        return res.get("printers", []) if isinstance(res, dict) else []

    def scan_printers(self) -> Dict[str, Any]:
        return self._request("POST", "/printers/scan")

    def get_default_printer(self) -> str:
        res = self._request("GET", "/settings/printer/default")
        return res.get("default_printer", "")

    def set_default_printer(self, printer_name: str) -> Dict[str, Any]:
        return self._request("POST", "/settings/printer/default", payload={"default_printer": printer_name})

    def test_printer(self, printer_name: str) -> Dict[str, Any]:
        return self._request("POST", "/printer/test", payload={"printer": printer_name})

    def validate_printer(self, printer_name: str) -> Dict[str, Any]:
        return self._request("GET", "/printers/validate", params={"printer_name": printer_name})

    def get_printer_capabilities(self, printer_name: str) -> Dict[str, Any]:
        return self._request("GET", f"/capabilities/{urllib.parse.quote(printer_name)}")

    def list_adapters(self) -> Dict[str, Any]:
        return self._request("GET", "/adapters")

    # --- Print Queue ---
    def get_queue_jobs(self) -> List[Dict[str, Any]]:
        res = self._request("GET", "/queue/jobs")
        return res.get("jobs", []) if isinstance(res, dict) else []

    def get_queue_status(self) -> Dict[str, Any]:
        return self._request("GET", "/queue/status")

    def get_queue_statistics(self) -> Dict[str, Any]:
        return self._request("GET", "/queue/statistics")

    def get_failed_jobs(self) -> List[Dict[str, Any]]:
        res = self._request("GET", "/queue/failed")
        return res.get("failed_jobs", []) if isinstance(res, dict) else []

    def retry_job(self, job_id: str) -> Dict[str, Any]:
        return self._request("POST", f"/queue/job/{urllib.parse.quote(job_id)}/retry")

    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        return self._request("POST", f"/queue/job/{urllib.parse.quote(job_id)}/cancel")

    def delete_job(self, job_id: str) -> Dict[str, Any]:
        return self._request("DELETE", f"/queue/job/{urllib.parse.quote(job_id)}")

    # --- Print History ---
    def get_print_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        res = self._request("GET", "/print/history", params={"limit": limit})
        return res.get("history", []) if isinstance(res, dict) else []

    # --- Settings ---
    def get_settings(self) -> Dict[str, Any]:
        res = self._request("GET", "/settings/printer")
        return res if isinstance(res, dict) else {}

    def save_settings(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/settings/printer", payload=payload)

    # --- Logs & Diagnostics ---
    def get_logs(self, limit: int = 100, level: Optional[str] = None) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {"limit": limit}
        if level:
            params["level"] = level
        res = self._request("GET", "/logs", params=params)
        return res.get("logs", []) if isinstance(res, dict) else []

    def clear_logs(self) -> Dict[str, Any]:
        return self._request("POST", "/logs/clear")

    def get_diagnostics(self) -> Dict[str, Any]:
        return self._request("GET", "/diagnostics")

    def get_system_info(self) -> Dict[str, Any]:
        return self._request("GET", "/system")

    # --- Phase 13: Monitoring ---
    def get_metrics(self) -> Dict[str, Any]:
        return self._request("GET", "/metrics")

    def get_metrics_history(self, count: int = 60) -> Dict[str, Any]:
        return self._request("GET", "/metrics/history", params={"count": count})

    def get_monitoring_health(self) -> Dict[str, Any]:
        return self._request("GET", "/monitoring/health")

    def get_recovery_history(self, limit: int = 20) -> Dict[str, Any]:
        return self._request("GET", "/monitoring/recovery", params={"limit": limit})

    def trigger_recovery(self, component: str) -> Dict[str, Any]:
        return self._request("POST", "/monitoring/recovery/trigger", payload={"component": component})

    def get_printer_status(self) -> Dict[str, Any]:
        return self._request("GET", "/printers/status")

    def get_queue_health(self) -> Dict[str, Any]:
        return self._request("GET", "/queue/health")

    def export_diagnostics_zip(self) -> bytes:
        """Download diagnostic bundle ZIP as raw bytes."""
        url = f"{self.base_url}/diagnostics/export/zip"
        import urllib.request as _ur
        try:
            with _ur.urlopen(url, timeout=30) as resp:
                return resp.read()
        except Exception:
            return b""

    # --- Phase 14: Auto Updater ---
    def get_update_status(self) -> Dict[str, Any]:
        return self._request("GET", "/update/status")

    def check_for_updates(self) -> Dict[str, Any]:
        return self._request("POST", "/update/check")

    def download_update(self) -> Dict[str, Any]:
        return self._request("POST", "/update/download")

    def install_update(self) -> Dict[str, Any]:
        return self._request("POST", "/update/install")

    def rollback_update(self) -> Dict[str, Any]:
        return self._request("POST", "/update/rollback")

    # Alias used by RoutingView and other internal callers
    def _get(self, path: str) -> Dict[str, Any]:
        return self._request("GET", path)

