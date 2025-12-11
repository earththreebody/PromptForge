from typing import List, Optional
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
    QPushButton, QDialogButtonBox, QMessageBox, QTabWidget,
    QWidget, QFormLayout, QFileDialog, QComboBox
)
from promptforge.viewmodel.settings_vm import SettingsViewModel

class SettingsDialog(QDialog):
    def __init__(self, settings_vm: SettingsViewModel, parent=None):
        super().__init__(parent)
        self.vm = settings_vm
        self.setWindowTitle("Settings & Tools")
        self.setFixedWidth(500)
        
        self.layout = QVBoxLayout(self)
        
        self.tabs = QTabWidget()
        self.layout.addWidget(self.tabs)
        
        self._init_general_tab()
        self._init_data_tab()
        
        # Bottom Buttons
        self.buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.buttons.rejected.connect(self.reject)
        self.layout.addWidget(self.buttons)

    def _init_general_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)
        
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"]) # Assuming we support both eventually
        self.theme_combo.setCurrentText(self.vm.get_setting("theme", "Dark"))
        self.theme_combo.currentTextChanged.connect(lambda t: self.vm.set_setting("theme", t))
        
        layout.addRow("Theme:", self.theme_combo)
        
        self.tabs.addTab(tab, "General")

    def _init_data_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Backup
        backup_group = QWidget()
        backup_layout = QVBoxLayout(backup_group)
        backup_layout.addWidget(QLabel("<b>Backup</b>"))
        
        btn_backup = QPushButton("Create Backup Now")
        btn_backup.clicked.connect(self._create_backup)
        backup_layout.addWidget(btn_backup)
        
        layout.addWidget(backup_group)
        
        # Import / Export
        io_group = QWidget()
        io_layout = QVBoxLayout(io_group)
        io_layout.addWidget(QLabel("<b>Import / Export</b>"))
        
        hbox = QHBoxLayout()
        btn_export = QPushButton("Export JSON")
        btn_export.clicked.connect(self._export_data)
        
        btn_import = QPushButton("Import JSON")
        btn_import.clicked.connect(self._import_data)
        
        hbox.addWidget(btn_export)
        hbox.addWidget(btn_import)
        io_layout.addLayout(hbox)
        
        layout.addWidget(io_group)
        layout.addStretch()
        
        self.tabs.addTab(tab, "Data Management")

    def _create_backup(self):
        # Trigger VM backup logic
        try:
            path = self.vm.trigger_backup()
            QMessageBox.information(self, "Backup Success", f"Backup created at:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Backup Failed", str(e))

    def _export_data(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Export Data", "", "JSON Files (*.json)")
        if file_path:
            try:
                self.vm.export_data(file_path)
                QMessageBox.information(self, "Export Success", "Data exported successfully.")
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", str(e))

    def _import_data(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Import Data", "", "JSON Files (*.json)")
        if file_path:
            confirm = QMessageBox.warning(
                self, "Confirm Import", 
                "Importing will merge data. Duplicate tags will be skipped. \nProceed?",
                QMessageBox.Yes | QMessageBox.No
            )
            if confirm == QMessageBox.Yes:
                try:
                    self.vm.import_data(file_path)
                    QMessageBox.information(self, "Import Success", "Data imported successfully.")
                except Exception as e:
                    QMessageBox.critical(self, "Import Failed", str(e))
