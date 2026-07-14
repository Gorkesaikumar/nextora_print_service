"""Update Client for communicating with the remote update server."""

import json
import logging
import urllib.request
import urllib.error
from typing import Dict, Any, Optional

logger = logging.getLogger("nextora_print_service.updater.update_client")


class UpdateClient:
    """Checks the remote update server for new releases."""

    def __init__(self, update_url: str):
        self.update_url = update_url

    def check_for_updates(self, current_version: str) -> Optional[Dict[str, Any]]:
        """
        Poll the update server.
        Returns a dictionary with release info if successful, else None.
        Expected JSON response format:
        {
            "latest_version": "1.1.0",
            "release_notes": "Added feature X.",
            "release_date": "2026-07-01",
            "required_version": "1.0.0",
            "checksum": "abc123...",
            "signature": "base64_sig...",
            "download_url": "https://update.nextora.local/downloads/1.1.0.zip"
        }
        """
        try:
            url = f"{self.update_url}?current={current_version}"
            req = urllib.request.Request(url, headers={"User-Agent": f"NextoraPrintEngine/{current_version}"})
            with urllib.request.urlopen(req, timeout=10) as response:
                if response.status == 200:
                    data = response.read().decode("utf-8")
                    return json.loads(data)
        except urllib.error.URLError as e:
            logger.warning("Update server unreachable: %s", e)
        except json.JSONDecodeError:
            logger.error("Failed to parse update server response.")
        except Exception as e:
            logger.error("Unexpected error checking for updates: %s", e)
            
        return None
