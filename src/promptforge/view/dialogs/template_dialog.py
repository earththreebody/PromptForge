from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QDialogButtonBox,
    QSplitter,
    QWidget,
    QMessageBox,
)
from PySide6.QtCore import Qt
from promptforge.viewmodel.template_vm import TemplateViewModel
from promptforge.db.session import Database
from promptforge.view.dialogs.variable_input_dialog import VariableInputDialog


class TemplateDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Insert Template")
        self.resize(700, 500)

        # Use ViewModel
        self.vm = TemplateViewModel()
        self.vm.error_occurred.connect(self._on_error)

        self.selected_content = None

        layout = QVBoxLayout(self)

        splitter = QSplitter(Qt.Horizontal)

        # List
        self.list_widget = QListWidget()
        self.list_widget.currentRowChanged.connect(self._on_row_changed)
        splitter.addWidget(self.list_widget)

        # Preview
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setStyleSheet("font-family: Consolas; font-size: 11px;")
        splitter.addWidget(self.preview)

        splitter.setSizes([200, 500])
        layout.addWidget(splitter)

        # Buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        # Populate
        self._refresh_list()

        if self.vm.templates:
            self.list_widget.setCurrentRow(0)

    def _refresh_list(self):
        self.list_widget.clear()
        for t in self.vm.templates:
            item = QListWidgetItem(t.name)
            item.setData(Qt.UserRole, t)  # Store full object
            self.list_widget.addItem(item)

    def _on_row_changed(self, row):
        if row >= 0:
            item = self.list_widget.item(row)
            template = item.data(Qt.UserRole)
            if template:
                self.preview.setPlainText(template.content)
                self.selected_content = template.content

    def _on_accept(self):
        """Handle acceptance with variable filling."""
        if not self.selected_content:
            self.accept()
            return

        # Check for variables
        variables = self.vm.extract_variables(self.selected_content)
        if variables:
            dialog = VariableInputDialog(variables, self)
            if dialog.exec() == QDialog.Accepted:
                values = dialog.get_values()
                # Render content
                rendered = self.vm.render_template(self.selected_content, values)
                if rendered.startswith("Error rendering"):
                    QMessageBox.warning(self, "Render Error", rendered)
                    return
                self.selected_content = rendered
                self.accept()
        else:
            self.accept()

    def _on_error(self, message):
        QMessageBox.warning(self, "Error", message)

    def get_content(self):
        return self.selected_content
