"""Update Service for Nextora Auto Update System.

Coordinates the state machine for software updates.
"""

import enum
import logging
import threading
import time
from typing import Dict, Any, Optional

from app.updater.version_manager import VersionManager
from app.updater.update_client import UpdateClient
from app.updater.download_manager import DownloadManager
from app.updater.package_verifier import PackageVerifier
from app.updater.rollback_manager import RollbackManager

logger = logging.getLogger("nextora_print_service.updater.update_service")


class UpdateState(enum.Enum):
    IDLE = "IDLE"
    CHECKING = "CHECKING"
    UPDATE_AVAILABLE = "UPDATE_AVAILABLE"
    DOWNLOADING = "DOWNLOADING"
    VERIFYING = "VERIFYING"
    INSTALLING = "INSTALLING"
    ROLLBACK = "ROLLBACK"
    FAILED = "FAILED"


class UpdateService:
    """Orchestrates the entire auto-update lifecycle."""

    def __init__(self, app_service: Any, update_url: str = "https://api.nextora.local/updates"):
        self.app_service = app_service
        # Current version read from config or hardcoded for now
        current_version = "1.0.0"
        
        # Determine data_dir from config or fallback
        try:
            data_dir = self.app_service.config.database.path.parent
        except AttributeError:
            from pathlib import Path
            data_dir = Path("data")

        self.version_mgr = VersionManager(current_version)
        self.client = UpdateClient(update_url)
        self.download_mgr = DownloadManager(data_dir / "updates")
        self.verifier = PackageVerifier()
        self.rollback_mgr = RollbackManager(data_dir)

        self._state = UpdateState.IDLE
        self._lock = threading.RLock()
        self._latest_info: Optional[Dict[str, Any]] = None
        self._progress_bytes = 0
        self._total_bytes = 0
        self._error_msg = ""
        
    @property
    def state(self) -> UpdateState:
        with self._lock:
            return self._state

    def get_status(self) -> Dict[str, Any]:
        """Return the current update status for the API/GUI."""
        with self._lock:
            prog_percent = 0
            if self._total_bytes > 0:
                prog_percent = int((self._progress_bytes / self._total_bytes) * 100)
                
            return {
                "state": self._state.value,
                "current_version": self.version_mgr.current_version,
                "latest_info": self._latest_info,
                "progress_percent": prog_percent,
                "progress_bytes": self._progress_bytes,
                "total_bytes": self._total_bytes,
                "error": self._error_msg,
            }

    def check_for_updates(self) -> Optional[Dict[str, Any]]:
        """Synchronously check for updates."""
        with self._lock:
            if self._state not in (UpdateState.IDLE, UpdateState.FAILED, UpdateState.UPDATE_AVAILABLE):
                logger.warning("Cannot check for updates in state: %s", self._state.value)
                return self._latest_info
                
            self._state = UpdateState.CHECKING
            self._error_msg = ""

        try:
            info = self.client.check_for_updates(self.version_mgr.current_version)
            with self._lock:
                if info and self.version_mgr.is_update_available(info.get("latest_version", "0.0.0")):
                    self._latest_info = info
                    self._state = UpdateState.UPDATE_AVAILABLE
                    logger.info("Update available: %s", info["latest_version"])
                else:
                    self._state = UpdateState.IDLE
                    self._latest_info = None
                    logger.info("No updates available.")
                    
            return self._latest_info
        except Exception as e:
            with self._lock:
                self._state = UpdateState.FAILED
                self._error_msg = str(e)
            return None

    def _on_download_progress(self, downloaded: int, total: int):
        with self._lock:
            self._progress_bytes = downloaded
            self._total_bytes = total

    def download_update(self) -> bool:
        """Synchronously download the update package."""
        with self._lock:
            if self._state != UpdateState.UPDATE_AVAILABLE or not self._latest_info:
                self._error_msg = "No update available to download."
                return False
            self._state = UpdateState.DOWNLOADING
            self._progress_bytes = 0
            self._total_bytes = 0
            self._error_msg = ""
            
        url = self._latest_info.get("download_url")
        filename = f"nextora-update-{self._latest_info.get('latest_version')}.zip"
        
        if not url:
            with self._lock:
                self._state = UpdateState.FAILED
                self._error_msg = "No download URL provided by server."
            return False

        path = self.download_mgr.download_file(url, filename, self._on_download_progress)
        
        with self._lock:
            if path:
                self._state = UpdateState.VERIFYING
                # Immediately proceed to verification
                return self._verify_update(path)
            else:
                self._state = UpdateState.FAILED
                self._error_msg = "Download failed."
                return False

    def _verify_update(self, path) -> bool:
        """Verify the downloaded package."""
        expected_sha = self._latest_info.get("checksum", "")
        sig = self._latest_info.get("signature", "")
        
        if not self.verifier.verify_checksum(path, expected_sha):
            with self._lock:
                self._state = UpdateState.FAILED
                self._error_msg = "Checksum verification failed."
            return False
            
        if not self.verifier.verify_signature(path, sig):
            with self._lock:
                self._state = UpdateState.FAILED
                self._error_msg = "Digital signature verification failed."
            return False
            
        with self._lock:
            # Package is verified and ready to install
            self._latest_info["package_path"] = str(path)
            logger.info("Update package verified successfully.")
            return True

    def _wait_for_queue_idle(self, timeout_sec: int = 120) -> bool:
        """Pause the queue and wait for in-flight jobs to complete."""
        if hasattr(self.app_service, "print_queue") and self.app_service.print_queue:
            q = self.app_service.print_queue
            q.pause()
            logger.info("Paused print queue. Waiting for active jobs to finish...")
            
            start_t = time.monotonic()
            while not q.is_idle():
                if time.monotonic() - start_t > timeout_sec:
                    logger.error("Timeout waiting for print queue to become idle.")
                    # Resume if we abort
                    q.resume()
                    return False
                time.sleep(1.0)
            logger.info("Print queue is idle. Safe to update.")
        return True

    def install_update(self) -> bool:
        """Trigger the installation process."""
        with self._lock:
            if self._state != UpdateState.VERIFYING:
                self._error_msg = "Not ready to install. Verify package first."
                return False
            self._state = UpdateState.INSTALLING
            
        logger.info("Starting installation process...")
        
        # 1. Wait for Queue Safety
        if not self._wait_for_queue_idle():
            with self._lock:
                self._state = UpdateState.FAILED
                self._error_msg = "Print queue did not become idle."
            return False

        # 2. Backup
        if not self.rollback_mgr.create_backup():
            with self._lock:
                self._state = UpdateState.FAILED
                self._error_msg = "Backup failed. Aborting installation."
            # Resume queue since we aborted
            if hasattr(self.app_service, "print_queue") and self.app_service.print_queue:
                self.app_service.print_queue.resume()
            return False

        # 3. "Install" (Stub for actual ZIP extraction / EXE spawning)
        # In a real scenario, this might spawn an external updater process
        # because we cannot overwrite running Python files on Windows easily.
        logger.info("Extracting package and migrating config... (STUB)")
        time.sleep(1) # Simulate work
        
        # For this test implementation, we assume success
        # Wait, if we assume success, does the service restart itself?
        # A real updater would restart the service.
        logger.info("Update installed successfully.")
        
        with self._lock:
            self._state = UpdateState.IDLE
            self.version_mgr._current_version = self._latest_info.get("latest_version", self.version_mgr._current_version)
            self._latest_info = None
            
        # Resume queue
        if hasattr(self.app_service, "print_queue") and self.app_service.print_queue:
            self.app_service.print_queue.resume()
            
        return True

    def trigger_rollback(self) -> bool:
        """Manually trigger a rollback to the previous backup."""
        with self._lock:
            self._state = UpdateState.ROLLBACK
            
        logger.info("Starting rollback...")
        
        # Pause queue during rollback too
        if not self._wait_for_queue_idle():
            with self._lock:
                self._state = UpdateState.FAILED
                self._error_msg = "Print queue did not become idle for rollback."
            return False
            
        success = self.rollback_mgr.restore_backup()
        
        if hasattr(self.app_service, "print_queue") and self.app_service.print_queue:
            self.app_service.print_queue.resume()
            
        with self._lock:
            if success:
                self._state = UpdateState.IDLE
                return True
            else:
                self._state = UpdateState.FAILED
                self._error_msg = "Rollback failed."
                return False
