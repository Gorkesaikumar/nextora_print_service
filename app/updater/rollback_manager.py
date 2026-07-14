"""Rollback Manager for Nextora Auto Update System.

Handles snapshot backups of configuration and database, and restoring them.
"""

import shutil
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("nextora_print_service.updater.rollback_manager")


class RollbackManager:
    """Manages backups of critical files to allow rolling back after failed updates."""

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.backup_dir = self.data_dir / "backups" / "latest_rollback"
        
    def create_backup(self) -> bool:
        """Create a backup of the current state before an update."""
        try:
            if self.backup_dir.exists():
                shutil.rmtree(self.backup_dir)
            self.backup_dir.mkdir(parents=True)

            # Backup database
            db_path = self.data_dir / "nextora.db"
            if db_path.exists():
                shutil.copy2(db_path, self.backup_dir / "nextora.db")
                logger.info("Backed up database.")

            # Backup config
            config_path = self.data_dir / "config.json"
            if config_path.exists():
                shutil.copy2(config_path, self.backup_dir / "config.json")
                logger.info("Backed up config.")

            return True
        except Exception as e:
            logger.error("Failed to create backup: %s", e)
            return False

    def restore_backup(self) -> bool:
        """Restore the state from the backup dir."""
        if not self.backup_dir.exists():
            logger.error("No backup found to restore.")
            return False

        try:
            # Restore database
            db_backup = self.backup_dir / "nextora.db"
            db_target = self.data_dir / "nextora.db"
            if db_backup.exists():
                shutil.copy2(db_backup, db_target)
                logger.info("Restored database.")

            # Restore config
            config_backup = self.backup_dir / "config.json"
            config_target = self.data_dir / "config.json"
            if config_backup.exists():
                shutil.copy2(config_backup, config_target)
                logger.info("Restored config.")

            return True
        except Exception as e:
            logger.error("Failed to restore backup: %s", e)
            return False
