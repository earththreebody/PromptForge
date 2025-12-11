from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QListWidget,
    QListWidgetItem,
    QLineEdit,
    QMessageBox,
    QAbstractItemView,
    QMenu,
    QHBoxLayout,
)
from PySide6.QtCore import Qt, Signal, QSize, QMimeData, QByteArray, QPoint
from PySide6.QtGui import QDrag, QCursor
import pyperclip

from promptforge.viewmodel.prompt_list_vm import PromptListViewModel
from promptforge.view.components.prompt_card import PromptCard


class DraggableListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setSelectionMode(QListWidget.SingleSelection)

    def startDrag(self, supportedActions):
        item = self.currentItem()
        if not item:
            return

        prompt_id = item.data(Qt.UserRole)

        # Create Mime Data
        mime = QMimeData()
        mime.setData(
            "application/x-prompt-id", QByteArray(str(prompt_id).encode("utf-8"))
        )

        drag = QDrag(self)
        drag.setMimeData(mime)

        # Optional: set Pixmap for drag
        # drag.setPixmap(...)

        drag.exec(Qt.MoveAction | Qt.CopyAction)


class PromptList(QWidget):
    promptSelected = Signal(int)  # Emits prompt_id

    def __init__(self, view_model: PromptListViewModel, parent=None):
        super().__init__(parent)
        self.vm = view_model
        self.setObjectName("PromptListPanel")

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)

        # -- Search Bar --
        self.search_container = QWidget()
        self.search_container.setObjectName("Header")
        search_layout = QHBoxLayout(self.search_container)
        search_layout.setContentsMargins(10, 10, 10, 10)
        search_layout.setSpacing(8)

        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Search prompts (title, tag, content)...")
        self.search_bar.setClearButtonEnabled(True)
        self.search_bar.textChanged.connect(self.vm.set_search_query)
        search_layout.addWidget(self.search_bar, 1)

        self.layout.addWidget(self.search_container)

        # -- List Widget --
        self.list_widget = DraggableListWidget()
        self.list_widget.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list_widget.setSpacing(4)
        self.list_widget.setObjectName("PromptListWidget")
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_context_menu)

        # Connect item click to selection
        self.list_widget.itemClicked.connect(self._on_item_clicked)

        self.layout.addWidget(self.list_widget)

        # -- Connect Signals --
        self.vm.promptsChanged.connect(self.refresh)

        # Initial
        self.refresh()

    def refresh(self):
        self.list_widget.clear()
        # Use prompts directly from VM as they are already sorted correctly
        prompts = self.vm.prompts

        for p in prompts:
            try:
                item = QListWidgetItem()
                # Increased height to accommodate better layout with proper padding
                item.setSizeHint(QSize(0, 150))
                item.setData(Qt.UserRole, p.id)

                self.list_widget.addItem(item)

                # Create Card
                card = PromptCard(p)

                # Connect Card Signals
                # Note: copyClicked emits prompt_id (int), so we use _copy_prompt_by_id
                card.copyClicked.connect(self._copy_prompt_by_id)
                card.favoriteClicked.connect(self.vm.toggle_favorite)
                card.editClicked.connect(self.promptSelected.emit)
                card.moreClicked.connect(self._show_context_menu_by_id)

                self.list_widget.setItemWidget(item, card)
            except Exception as e:
                print(f"Error rendering prompt card for ID {p.id}: {e}")

    def _on_item_clicked(self, item):
        prompt_id = item.data(Qt.UserRole)
        self.promptSelected.emit(prompt_id)

    def _copy_prompt_by_id(self, prompt_id):
        """Copy prompt content to clipboard by prompt_id."""
        prompt = self.vm.get_prompt(prompt_id)
        if prompt:
            pyperclip.copy(prompt.content)
            print(f"Copied prompt: {prompt.title}")

    def _copy_prompt(self, prompt):
        """Copy prompt content to clipboard (legacy method)."""
        pyperclip.copy(prompt.content)
        print(f"Copied prompt: {prompt.title}")

    def _confirm_delete(self, prompt_id):
        confirm = QMessageBox.question(
            self,
            "Delete Prompt",
            "Are you sure you want to delete this prompt?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            self.vm.delete_prompt(prompt_id)

    def _show_context_menu_by_id(self, prompt_id):
        # Programmatically show menu at cursor position
        self._build_and_show_menu(prompt_id, QCursor.pos())

    def _show_context_menu(self, position: QPoint):
        item = self.list_widget.itemAt(position)
        if not item:
            return

        prompt_id = item.data(Qt.UserRole)
        self._build_and_show_menu(prompt_id, self.list_widget.mapToGlobal(position))

    def _build_and_show_menu(self, prompt_id, global_pos):
        # Find prompt object from VM list to get details if needed
        prompt = next((p for p in self.vm.prompts if p.id == prompt_id), None)
        if not prompt:
            return

        menu = QMenu()
        action_copy = menu.addAction("Copy Content")
        action_fav = menu.addAction("Unfavorite" if prompt.is_favorite else "Favorite")
        menu.addSeparator()
        action_edit = menu.addAction("Edit")
        menu.addSeparator()
        action_delete = menu.addAction("Delete")

        action = menu.exec(global_pos)

        if action == action_copy:
            self._copy_prompt(prompt)
        elif action == action_fav:
            self.vm.toggle_favorite(prompt_id)
        elif action == action_edit:
            self.promptSelected.emit(prompt_id)
        elif action == action_delete:
            self._confirm_delete(prompt_id)

        # Refresh the list to reflect changes
        self.refresh()
