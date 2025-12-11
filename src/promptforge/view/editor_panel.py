from typing import List, Dict
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QLabel,
    QPushButton,
    QFormLayout,
    QScrollArea,
    QFrame,
    QMessageBox,
    QComboBox,
    QSplitter,
)
from PySide6.QtCore import Qt
import pyperclip

from promptforge.viewmodel.editor_vm import EditorViewModel
from promptforge.view.components.tag_widget import TagEditorWidget
from promptforge.view.components.syntax_highlighter import MarkdownHighlighter
from promptforge.view.dialogs.template_manager_dialog import TemplateManagerDialog


class EditorPanel(QWidget):
    def __init__(self, view_model: EditorViewModel, parent=None):
        super().__init__(parent)
        self.vm = view_model
        self.setObjectName("EditorPanel")

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 20, 20, 20)
        self.layout.setSpacing(15)

        # -- Toolbar / Header --
        header_layout = QHBoxLayout()

        # Title Input (Styled as Heading)
        self.title_edit = QLineEdit()
        self.title_edit.setObjectName("EditorTitle")
        self.title_edit.setPlaceholderText("Untitled Prompt")
        self.title_edit.textChanged.connect(self.vm.update_title)
        header_layout.addWidget(self.title_edit, 1)

        # Actions - Single unified template button
        self.btn_templates = QPushButton("📋 Templates")
        self.btn_templates.setObjectName("SecondaryButton")
        self.btn_templates.setToolTip("Manage and insert templates")
        self.btn_templates.clicked.connect(self._open_template_manager)
        header_layout.addWidget(self.btn_templates)

        self.btn_save = QPushButton("Save")
        self.btn_save.clicked.connect(self.vm.save)
        header_layout.addWidget(self.btn_save)

        self.btn_save_as = QPushButton("Save As")
        self.btn_save_as.setObjectName("SecondaryButton")
        self.btn_save_as.clicked.connect(self.vm.save_as_new)
        header_layout.addWidget(self.btn_save_as)

        self.btn_delete = QPushButton("Delete")
        self.btn_delete.setObjectName("SecondaryButton")
        self.btn_delete.clicked.connect(self._confirm_delete)
        header_layout.addWidget(self.btn_delete)

        self.layout.addLayout(header_layout)

        # -- Tag Editor --
        self.tag_widget = TagEditorWidget()
        self.tag_widget.tagsChanged.connect(self._on_tags_changed)
        self.layout.addWidget(self.tag_widget)

        # -- Main Content Splitter --
        # Split between Editor and Variable Form/History
        content_container = QWidget()
        content_layout = QVBoxLayout(content_container)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)

        # Version Bar
        ver_layout = QHBoxLayout()
        ver_layout.addWidget(QLabel("History:"))
        self.version_combo = QComboBox()
        self.version_combo.setFixedWidth(200)
        self.version_combo.activated.connect(self._on_version_selected)
        ver_layout.addWidget(self.version_combo)
        ver_layout.addStretch()
        content_layout.addLayout(ver_layout)

        # Editor
        self.content_edit = QPlainTextEdit()
        self.content_edit.setPlaceholderText(
            "Enter prompt content here... Use {{variable}} for placeholders."
        )
        self.content_edit.setFont(self._get_monospace_font())
        # Syntax Highlighter
        self.highlighter = MarkdownHighlighter(self.content_edit.document())

        # Connect to VM
        self.content_edit.textChanged.connect(
            lambda: self.vm.update_content(self.content_edit.toPlainText())
        )
        content_layout.addWidget(self.content_edit, 2)

        # -- Bottom Panel: Variables --
        self.var_frame = QFrame()
        self.var_frame.setObjectName("VariablePanel")
        var_layout = QVBoxLayout(self.var_frame)
        var_layout.setContentsMargins(0, 10, 0, 0)

        var_header = QHBoxLayout()
        var_header.addWidget(QLabel("<b>Variables & Generation</b>"))
        var_header.addStretch()
        self.btn_generate = QPushButton("Generate & Copy")
        self.btn_generate.clicked.connect(self._generate_and_copy)
        var_header.addWidget(self.btn_generate)
        var_layout.addLayout(var_header)

        self.var_scroll = QScrollArea()
        self.var_scroll.setWidgetResizable(True)
        self.var_scroll.setFrameShape(QFrame.NoFrame)

        self.var_container = QWidget()
        self.var_form_layout = QFormLayout(self.var_container)
        self.var_scroll.setWidget(self.var_container)
        var_layout.addWidget(self.var_scroll)

        self.editor_splitter = QSplitter(Qt.Vertical)
        self.editor_splitter.addWidget(content_container)
        self.var_frame.setMinimumHeight(260)
        self.editor_splitter.addWidget(self.var_frame)
        self.editor_splitter.setStretchFactor(0, 3)
        self.editor_splitter.setStretchFactor(1, 2)
        self.editor_splitter.setHandleWidth(6)
        self.layout.addWidget(self.editor_splitter)
        self.layout.setStretchFactor(self.editor_splitter, 1)

        # -- Connect Signals --
        self.vm.promptLoaded.connect(self._on_prompt_loaded)
        self.vm.variablesDetected.connect(self._rebuild_variable_form)
        self.vm.saved.connect(self._on_saved)

        self.var_inputs: Dict[str, QLineEdit] = {}

    def _get_monospace_font(self):
        from PySide6.QtGui import QFont

        font = QFont("JetBrains Mono", 11)
        font.setStyleHint(QFont.Monospace)
        return font

    def _confirm_delete(self):
        if not self.vm.current_prompt:
            return
        confirm = QMessageBox.question(
            self,
            "Delete Prompt",
            "Are you sure you want to delete this prompt?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            self.vm.delete_current_prompt()

    def _open_template_manager(self):
        """Open the template manager dialog for CRUD operations and insertion."""
        dialog = TemplateManagerDialog(self.vm._session, self)
        # Connect the templateSelected signal to insert content
        dialog.templateSelected.connect(self._insert_template_content)
        dialog.exec()

    def _insert_template_content(self, content: str):
        """Insert template content into the editor."""
        if not content:
            return

        # Insert at cursor position or append
        cursor = self.content_edit.textCursor()
        if cursor.hasSelection():
            # Replace selection
            cursor.insertText(content)
        else:
            # Insert at cursor position
            current = self.content_edit.toPlainText()
            if not current.strip():
                # If empty, set content directly
                self.content_edit.setPlainText(content)
            else:
                # Insert at cursor with newlines
                cursor.insertText("\n" + content)

    def _on_prompt_loaded(self):
        # Update UI from VM
        self.title_edit.setText(self.vm.title)

        self.content_edit.blockSignals(True)
        self.content_edit.setPlainText(self.vm.content)
        self.content_edit.blockSignals(False)

        self.tag_widget.set_tags(self.vm.tags)

        self._update_version_list()

    def _update_version_list(self):
        self.version_combo.blockSignals(True)
        self.version_combo.clear()
        versions = self.vm.versions
        if not versions:
            self.version_combo.addItem("Current (Draft)")
            self.version_combo.setEnabled(False)
        else:
            self.version_combo.setEnabled(True)
            self.version_combo.addItem("Select Version...", None)
            for v in versions:
                dt_str = (
                    v["created_at"].strftime("%Y-%m-%d %H:%M")
                    if v["created_at"]
                    else "?"
                )
                label = f"v{v['version_num']} - {dt_str}"
                self.version_combo.addItem(label, v["version_num"])
        self.version_combo.blockSignals(False)

    def _on_version_selected(self, index):
        if index <= 0:
            return

        version_num = self.version_combo.itemData(index)
        if version_num is not None:
            confirm = QMessageBox.question(
                self,
                "Restore Version",
                f"Restore content from version {version_num}? Current changes will be overwritten unless saved.",
                QMessageBox.Yes | QMessageBox.No,
            )
            if confirm == QMessageBox.Yes:
                self.vm.restore_version(version_num)
                self.content_edit.blockSignals(True)
                self.content_edit.setPlainText(self.vm.content)
                self.content_edit.blockSignals(False)

    def _on_saved(self):
        self._update_version_list()
        # Feedback for user
        QMessageBox.information(
            self, "Saved", "Prompt saved successfully to local database."
        )

    def _on_tags_changed(self, new_tags):
        # Sync full list to VM
        # VM currently has add/remove.
        # We can optimize, but for now let's just sync.
        # Actually, TagEditorWidget emits the full new list.
        # VM has add_tag / remove_tag.
        # Let's iterate.
        current_vm_tags = set(self.vm.tags)
        target_tags = set(new_tags)

        to_remove = current_vm_tags - target_tags
        to_add = target_tags - current_vm_tags

        for t in to_remove:
            self.vm.remove_tag(t)
        for t in to_add:
            self.vm.add_tag(t)

    def _rebuild_variable_form(self, variables: List[str]):
        # Clear layout
        while self.var_form_layout.count():
            item = self.var_form_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        self.var_inputs.clear()

        if not variables:
            self.var_form_layout.addRow(QLabel("No variables detected in content."))
            return

        for var in variables:
            label = QLabel(var)
            label.setObjectName("VariableLabel")
            inp = QLineEdit()
            inp.setPlaceholderText(f"Value for {var}")
            self.var_form_layout.addRow(label, inp)
            self.var_inputs[var] = inp

    def _generate_and_copy(self):
        values = {}
        for var, inp in self.var_inputs.items():
            values[var] = inp.text()

        final_text = self.vm.generate_final_content(values)
        pyperclip.copy(final_text)

        # Feedback
        QMessageBox.information(
            self, "Generated", "Prompt generated and copied to clipboard!"
        )
