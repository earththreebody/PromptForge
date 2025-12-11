"""Template Manager Dialog - Full CRUD functionality for templates."""

from typing import Optional
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QPlainTextEdit,
    QSplitter,
    QWidget,
    QLabel,
    QLineEdit,
    QMessageBox,
    QMenu,
)
from PySide6.QtCore import Qt, Signal
from promptforge.viewmodel.template_vm import TemplateViewModel
from promptforge.models import Template
from promptforge.view.dialogs.variable_input_dialog import VariableInputDialog


class TemplateManagerDialog(QDialog):
    """Dialog for managing templates with full CRUD operations."""

    templateSelected = Signal(str)  # Emits template content when selected for insertion

    def __init__(self, session=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Template Manager")
        self.resize(900, 600)

        # Use ViewModel
        self.vm = TemplateViewModel(session=session)

        self.current_template: Optional[Template] = None
        self.selected_content = None

        self._setup_ui()
        self._connect_signals()

        # Initial load
        self._refresh_list()

    def _setup_ui(self):
        """Setup the UI layout."""
        layout = QVBoxLayout(self)

        # Header with buttons
        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 10)

        header_label = QLabel("<b>Template Manager</b>")
        header_layout.addWidget(header_label)
        header_layout.addStretch()

        self.btn_new = QPushButton("+ New Template")
        self.btn_new.setObjectName("PrimaryButton")
        header_layout.addWidget(self.btn_new)

        layout.addWidget(header)

        # Main content: splitter with list and editor
        splitter = QSplitter(Qt.Horizontal)

        # Left: Template list
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)

        list_label = QLabel("Templates:")
        left_layout.addWidget(list_label)

        self.list_widget = QListWidget()
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_context_menu)
        left_layout.addWidget(self.list_widget)

        splitter.addWidget(left_panel)

        # Right: Template editor
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)

        # Name field
        name_container = QWidget()
        name_layout = QHBoxLayout(name_container)
        name_layout.setContentsMargins(0, 0, 0, 0)
        name_layout.addWidget(QLabel("Name:"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Template name...")
        name_layout.addWidget(self.name_edit, 1)
        right_layout.addWidget(name_container)

        # Description field
        desc_container = QWidget()
        desc_layout = QHBoxLayout(desc_container)
        desc_layout.setContentsMargins(0, 0, 0, 0)
        desc_layout.addWidget(QLabel("Description:"))
        self.desc_edit = QLineEdit()
        self.desc_edit.setPlaceholderText("Optional description...")
        desc_layout.addWidget(self.desc_edit, 1)
        right_layout.addWidget(desc_container)

        # Content editor
        right_layout.addWidget(QLabel("Content:"))
        self.content_edit = QPlainTextEdit()
        self.content_edit.setPlaceholderText(
            "Enter Jinja2 template content...\nExample: Hello {{name}}!"
        )
        self.content_edit.setStyleSheet(
            "font-family: Consolas, Monaco, monospace; font-size: 11px;"
        )
        right_layout.addWidget(self.content_edit)

        # Variables preview
        right_layout.addWidget(QLabel("Detected Variables:"))
        self.variables_display = QLineEdit()
        self.variables_display.setReadOnly(True)
        self.variables_display.setPlaceholderText(
            "Variables will be detected from content..."
        )
        right_layout.addWidget(self.variables_display)

        # Action buttons
        btn_container = QWidget()
        btn_layout = QHBoxLayout(btn_container)
        btn_layout.setContentsMargins(0, 10, 0, 0)
        btn_layout.addStretch()

        self.btn_save = QPushButton("Save Template")
        self.btn_save.setObjectName("PrimaryButton")
        self.btn_save.setEnabled(False)
        btn_layout.addWidget(self.btn_save)

        self.btn_delete = QPushButton("Delete")
        self.btn_delete.setEnabled(False)
        btn_layout.addWidget(self.btn_delete)

        right_layout.addWidget(btn_container)

        splitter.addWidget(right_panel)
        splitter.setSizes([250, 650])

        layout.addWidget(splitter)

        # Bottom buttons
        bottom_buttons = QWidget()
        bottom_layout = QHBoxLayout(bottom_buttons)
        bottom_layout.setContentsMargins(0, 10, 0, 0)
        bottom_layout.addStretch()

        self.btn_insert = QPushButton("Insert Selected")
        self.btn_insert.setObjectName("PrimaryButton")
        self.btn_insert.setEnabled(False)
        bottom_layout.addWidget(self.btn_insert)

        self.btn_close = QPushButton("Close")
        bottom_layout.addWidget(self.btn_close)

        layout.addWidget(bottom_buttons)

    def _connect_signals(self):
        """Connect signals and slots."""
        self.list_widget.currentRowChanged.connect(self._on_template_selected)
        self.btn_new.clicked.connect(self._create_new_template)
        self.btn_save.clicked.connect(self._save_template)
        self.btn_delete.clicked.connect(self._delete_template)
        self.btn_insert.clicked.connect(self._insert_selected)
        self.btn_close.clicked.connect(self.reject)
        self.content_edit.textChanged.connect(self._on_content_changed)
        self.name_edit.textChanged.connect(self._on_name_changed)

        # VM Signals
        self.vm.templates_changed.connect(self._refresh_list)
        self.vm.error_occurred.connect(self._on_error)

    def _refresh_list(self):
        """Refresh the template list."""
        self.list_widget.clear()
        templates = self.vm.templates

        for template in templates:
            item = QListWidgetItem(template.name)
            item.setData(Qt.UserRole, template)
            self.list_widget.addItem(item)

        if templates:
            self.list_widget.setCurrentRow(0)

    def _on_template_selected(self, row):
        """Handle template selection."""
        if row < 0:
            self._clear_editor()
            return

        item = self.list_widget.item(row)
        template = item.data(Qt.UserRole)

        if template:
            self.vm.select_template(template.id)
            self.current_template = template
            self.name_edit.setText(template.name)
            self.desc_edit.setText(template.description or "")
            self.content_edit.setPlainText(template.content)

            # Enable editing and saving for all templates (no built-in protection)
            self.name_edit.setReadOnly(False)
            self.desc_edit.setReadOnly(False)
            self.content_edit.setReadOnly(False)
            self.btn_save.setEnabled(True)
            # Allow delete for both custom and built-in templates (with confirmation for built-in)
            self.btn_delete.setEnabled(True)
            self.btn_insert.setEnabled(True)

            self._update_variables_display()

    def _clear_editor(self):
        """Clear the editor fields."""
        self.current_template = None
        self.name_edit.clear()
        self.desc_edit.clear()
        self.content_edit.clear()
        self.variables_display.clear()
        self.btn_save.setEnabled(False)
        self.btn_delete.setEnabled(False)
        self.btn_insert.setEnabled(False)

    def _on_content_changed(self):
        """Handle content changes."""
        self._update_variables_display()
        if self.current_template:
            self.btn_save.setEnabled(True)
        elif self.current_template is None and self.name_edit.text().strip():
            # Enable save for new template if name is also present
            self.btn_save.setEnabled(True)

    def _on_name_changed(self):
        """Handle name changes."""
        if self.current_template:
            self.btn_save.setEnabled(True)
        elif self.current_template is None and self.name_edit.text().strip():
            # Enable save for new template
            self.btn_save.setEnabled(True)

    def _update_variables_display(self):
        """Update the variables display based on content."""
        # We can still use service for utility functions like extract_variables
        # Or move this logic to VM if we want pure VM
        # For now, accessing service via VM is acceptable or direct utility
        content = self.content_edit.toPlainText()
        variables = self.vm.extract_variables(content)
        if variables:
            self.variables_display.setText(", ".join(sorted(variables)))
        else:
            self.variables_display.clear()

    def _create_new_template(self):
        """Create a new template."""
        self.current_template = None
        self.name_edit.clear()
        self.desc_edit.clear()
        self.content_edit.clear()
        self.variables_display.clear()

        self.name_edit.setReadOnly(False)
        self.desc_edit.setReadOnly(False)
        self.content_edit.setReadOnly(False)
        self.btn_save.setEnabled(True)
        self.btn_delete.setEnabled(False)
        self.btn_insert.setEnabled(False)

        self.name_edit.setFocus()

    def _save_template(self):
        """Save the current template."""
        name = self.name_edit.text().strip()
        content = self.content_edit.toPlainText()
        description = self.desc_edit.text().strip()

        if not name:
            QMessageBox.warning(self, "Invalid Name", "Template name cannot be empty.")
            return

        if not content:
            QMessageBox.warning(
                self, "Invalid Content", "Template content cannot be empty."
            )
            return

        if self.current_template:
            # Update existing
            self.vm.update_template(
                self.current_template.id,
                name=name,
                content=content,
                description=description if description else "",
            )
        else:
            # Create new
            self.vm.create_template(
                name=name,
                content=content,
                description=description if description else "",
            )

    def _delete_template(self):
        """Delete the current template."""
        if not self.current_template:
            return

        confirm = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Are you sure you want to delete template '{self.current_template.name}'?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            # Delete the template (no special protection for built-in templates)
            self.vm.delete_template(self.current_template.id)
            self._clear_editor()

    def _insert_selected(self):
        """Insert the selected template."""
        if self.current_template:
            content = self.content_edit.toPlainText()

            # Check for variables
            variables = self.vm.extract_variables(content)
            if variables:
                dialog = VariableInputDialog(variables, self)
                if dialog.exec() == QDialog.Accepted:
                    values = dialog.get_values()
                    # Render content
                    rendered = self.vm.render_template(content, values)
                    if rendered.startswith("Error rendering"):
                        QMessageBox.warning(self, "Render Error", rendered)
                        return
                    self.selected_content = rendered
                    self.templateSelected.emit(self.selected_content)
                    self.accept()
            else:
                self.selected_content = content
                self.templateSelected.emit(self.selected_content)
                self.accept()

    def _on_error(self, message):
        QMessageBox.critical(self, "Error", message)

    def _show_context_menu(self, position):
        """Show context menu for template list."""
        item = self.list_widget.itemAt(position)
        if not item:
            return

        template = item.data(Qt.UserRole)
        if not template:
            return

        menu = QMenu()

        # Rename allowed for all templates
        rename_action = menu.addAction("Rename")
        duplicate_action = menu.addAction("Duplicate")
        menu.addSeparator()
        delete_action = menu.addAction("Delete")

        action = menu.exec(self.list_widget.mapToGlobal(position))

        if action == rename_action:
            self._rename_template(template)
        elif action == duplicate_action:
            self._duplicate_template(template)
        elif action == delete_action:
            self.current_template = template
            self._delete_template()

    def _rename_template(self, template: Template):
        """Rename a template."""
        # This requires a dialog, could be moved to VM but UI logic is fine here
        from PySide6.QtWidgets import QInputDialog

        new_name, ok = QInputDialog.getText(
            self, "Rename Template", "Enter new name:", text=template.name
        )

        if ok and new_name.strip():
            self.vm.update_template(
                template.id,
                name=new_name.strip(),
                content=template.content,
                description=template.description or "",
            )

    def _duplicate_template(self, template: Template):
        """Duplicate a template."""
        new_name = f"{template.name} (Copy)"
        self.vm.create_template(
            name=new_name,
            content=template.content,
            description=template.description or "",
        )

    def get_content(self):
        """Get the selected template content."""
        return self.selected_content
