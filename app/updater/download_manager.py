"""Download Manager for Nextora Auto Update System.

Handles resumable downloads and progress reporting.
"""

import logging
import urllib.request
import urllib.error
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger("nextora_print_service.updater.download_manager")


class DownloadManager:
    """Safely downloads update packages with resumable support."""

    def __init__(self, download_dir: Path):
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self._cancel_requested = False

    def cancel_download(self):
        self._cancel_requested = True

    def download_file(
        self,
        url: str,
        target_filename: str,
        on_progress: Optional[Callable[[int, int], None]] = None,
        max_retries: int = 3
    ) -> Optional[Path]:
        """
        Download a file with resume support.
        on_progress is called with (downloaded_bytes, total_bytes).
        Returns the path to the downloaded file, or None if failed.
        """
        self._cancel_requested = False
        target_path = self.download_dir / target_filename
        part_path = self.download_dir / f"{target_filename}.part"

        for attempt in range(1, max_retries + 1):
            if self._cancel_requested:
                logger.info("Download cancelled.")
                return None

            try:
                # Check existing size for resume
                existing_size = part_path.stat().st_size if part_path.exists() else 0
                
                req = urllib.request.Request(url)
                if existing_size > 0:
                    req.add_header("Range", f"bytes={existing_size}-")

                with urllib.request.urlopen(req, timeout=15) as response:
                    total_size = int(response.headers.get("Content-Length", 0))
                    
                    if response.status == 206:
                        # Partial content, resuming
                        total_size += existing_size
                        mode = "ab"
                        logger.info("Resuming download from %d bytes", existing_size)
                    elif response.status == 200:
                        # Full content
                        existing_size = 0
                        mode = "wb"
                        logger.info("Starting new download, total size: %d", total_size)
                    else:
                        logger.error("Unexpected HTTP status: %d", response.status)
                        return None

                    with open(part_path, mode) as f:
                        downloaded = existing_size
                        if on_progress:
                            on_progress(downloaded, total_size)
                            
                        while True:
                            if self._cancel_requested:
                                logger.info("Download cancelled during stream.")
                                return None
                                
                            chunk = response.read(8192)
                            if not chunk:
                                break
                                
                            f.write(chunk)
                            downloaded += len(chunk)
                            if on_progress:
                                on_progress(downloaded, total_size)

                # Download complete
                part_path.rename(target_path)
                logger.info("Download complete: %s", target_path)
                return target_path

            except urllib.error.URLError as e:
                logger.warning("Download attempt %d failed: %s", attempt, e)
                if attempt == max_retries:
                    logger.error("Max retries reached. Download failed.")
                    return None
            except Exception as e:
                logger.error("Unexpected error during download: %s", e)
                return None
                
        return None
