from typing import Optional
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
    QPushButton, QDialogButtonBox, QMessageBox
)

class GroupDialog(QDialog):
    def __init__(self, parent=None, title="New Group", default_name=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedWidth(300)
        
        layout = QVBoxLayout(self)
        
        layout.addWidget(QLabel("Group Name:"))
        self.name_edit = QLineEdit(default_name)
        layout.addWidget(self.name_edit)
        
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self._validate_and_accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        
    def _validate_and_accept(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation Error", "Group name cannot be empty.")
            return
        self.accept()

    def get_name(self) -> str:
        return self.name_edit.text().strip()
