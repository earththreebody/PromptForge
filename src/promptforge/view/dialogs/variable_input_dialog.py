from typing import Dict, Set
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QDialogButtonBox,
    QLabel,
    QScrollArea,
    QWidget,
)


class VariableInputDialog(QDialog):
    """Dialog to input values for template variables."""

    def __init__(self, variables: Set[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fill Template Variables")
        self.resize(400, 300)
        self.variables = sorted(list(variables))
        self.values: Dict[str, str] = {}
        self.inputs: Dict[str, QLineEdit] = {}

        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Instructions
        layout.addWidget(QLabel("Please enter values for the following variables:"))

        # Scrollable form area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        self.form_layout = QFormLayout(scroll_content)

        for var in self.variables:
            inp = QLineEdit()
            inp.setPlaceholderText(f"Value for {var}")
            self.form_layout.addRow(f"{var}:", inp)
            self.inputs[var] = inp

        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

        # Buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        # Focus first input
        if self.variables:
            self.inputs[self.variables[0]].setFocus()

    def _on_accept(self):
        """Collect values and accept."""
        for var, inp in self.inputs.items():
            self.values[var] = inp.text()
        self.accept()

    def get_values(self) -> Dict[str, str]:
        return self.values
