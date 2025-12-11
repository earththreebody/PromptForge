from typing import Dict, Any, Optional
from PySide6.QtCore import Signal, Slot
from promptforge.viewmodel.base_vm import BaseViewModel
from promptforge.models import Setting
from promptforge.db.session import Database
from promptforge.services.backup_service import BackupService
from promptforge.services.import_export_service import ImportExportService
from promptforge.config.settings import DB_PATH, BACKUP_DIR 
from pathlib import Path
from datetime import datetime
import json
import os

class SettingsViewModel(BaseViewModel):
    settingsChanged = Signal()

    def __init__(self, session=None):
        super().__init__()
        self._session = session if session else Database.get_session()
        self._settings_cache: Dict[str, Any] = {}
        self.load_settings()

    def load_settings(self):
        settings_objs = self._session.query(Setting).all()
        for s in settings_objs:
            try:
                self._settings_cache[s.key] = json.loads(s.value)
            except json.JSONDecodeError:
                self._settings_cache[s.key] = s.value

    @Slot(str, str) 
    def set_setting(self, key: str, value: Any):
        self._settings_cache[key] = value
        
        # Persist
        s = self._session.get(Setting, key)
        val_str = json.dumps(value)
        if s:
            s.value = val_str
        else:
            s = Setting(key=key, value=val_str)
            self._session.add(s)
        self._session.commit()
        
        self.settingsChanged.emit()

    def get_setting(self, key: str, default: Any = None) -> Any:
        return self._settings_cache.get(key, default)

    # --- Services ---

    @Slot()
    def trigger_backup(self) -> str:
        # Determine actual DB path. If using sqlite, get from engine or constant.
        db_path = DB_PATH
             
        backup_dir = self.get_setting("backup_dir", str(BACKUP_DIR))
        
        service = BackupService(Path(db_path), Path(backup_dir))
        result = service.create_backup()
        
        if result:
            # Update last backup time
            self.set_setting("last_backup_date", datetime.now().strftime("%Y-%m-%d"))
            return str(result)
        else:
            raise Exception("Backup failed to create file.")

    def check_and_run_auto_backup(self):
        """Runs backup if it hasn't run today."""
        last_date_str = self.get_setting("last_backup_date")
        today_str = datetime.now().strftime("%Y-%m-%d")
        
        if last_date_str != today_str:
            try:
                self.trigger_backup()
                print(f"Auto-backup completed for {today_str}")
            except Exception as e:
                print(f"Auto-backup failed: {e}")

    @Slot(str)
    def export_data(self, file_path: str):
        service = ImportExportService(self._session)
        service.export_to_json(file_path)

    @Slot(str)
    def import_data(self, file_path: str):
        service = ImportExportService(self._session)
        service.import_from_json(file_path)
