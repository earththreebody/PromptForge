import shutil
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

class BackupService:
    def __init__(self, db_path: Path, backup_dir: Path):
        self.db_path = db_path
        self.backup_dir = backup_dir

    def create_backup(self) -> Optional[Path]:
        """Creates a timestamped copy of the database file."""
        if not self.db_path.exists():
            logger.warning(f"Database file not found at {self.db_path}, cannot backup.")
            return None

        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"{self.db_path.stem}_{timestamp}{self.db_path.suffix}"
            backup_path = self.backup_dir / backup_filename

            shutil.copy2(self.db_path, backup_path)
            logger.info(f"Database backup created at {backup_path}")
            
            # Cleanup old backups (Keep last 7 days roughly, or last 10 files)
            self._cleanup_old_backups()
            
            return backup_path
        except Exception as e:
            logger.error(f"Backup failed: {e}")
            return None

    def _cleanup_old_backups(self, max_files: int = 10):
        """Keep only the most recent `max_files` backups."""
        try:
            backups = sorted(self.backup_dir.glob(f"{self.db_path.stem}_*{self.db_path.suffix}"), key=lambda f: f.stat().st_mtime, reverse=True)
            
            if len(backups) > max_files:
                for old_backup in backups[max_files:]:
                    old_backup.unlink()
                    logger.info(f"Deleted old backup: {old_backup}")
        except Exception as e:
             logger.error(f"Cleanup failed: {e}")
