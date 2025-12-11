"""Refactored Sidebar component with improved architecture."""

from typing import Optional
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QTreeWidget,
    QTreeWidgetItem,
    QPushButton,
    QHBoxLayout,
    QMenu,
    QMessageBox,
    QAbstractItemView,
    QStyle,
    QStyleOptionViewItem,
)
from PySide6.QtCore import Qt, Signal, QPoint, QRect
from PySide6.QtGui import QPainter, QColor, QPen

from promptforge.viewmodel.sidebar_vm import SidebarViewModel
from promptforge.viewmodel.prompt_list_vm import PromptListViewModel
from promptforge.viewmodel.settings_vm import SettingsViewModel
from promptforge.view.sidebar_tree_builder import SidebarTreeBuilder
from promptforge.view.sidebar_nodes import (
    SidebarNode,
    SidebarNodeType,
    _encode_node,
    _decode_node,
)
from promptforge.view.dialogs.group_dialog import GroupDialog
from promptforge.view.settings_dialog import SettingsDialog


class SidebarTreeWidget(QTreeWidget):
    """Tree widget with drag-drop support for prompts and groups."""

    # Signals
    promptDropped = Signal(int, object, object)  # prompt_id, group_id, index
    groupDropped = Signal(int, object, object)  # group_id, parent_id, index
    tagDropped = Signal(str, int)  # tag_name, index

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        # Import drag handler after tree is initialized
        from promptforge.view.sidebar_drag_handler import SidebarDragDropHandler

        self.drag_handler = SidebarDragDropHandler(self)
        # Backward compatibility alias for tests
        self._drag_drop_manager = self.drag_handler

    def _setup_ui(self):
        """Configure tree widget appearance and behavior."""
        self.setAcceptDrops(True)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setHeaderHidden(True)
        self.setIndentation(15)
        self.setItemsExpandable(True)
        self.setAnimated(True)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDropIndicatorShown(True)
        self.setRootIsDecorated(True)
        self.setSortingEnabled(False)
        self.setDragDropOverwriteMode(False)
        self.setExpandsOnDoubleClick(False)

        # Custom drop indicator state
        self._custom_drop_line_y = None
        self._custom_drop_rect = None

    def paintEvent(self, event):
        """Override to draw custom drop indicator line for prompt drags."""
        super().paintEvent(event)

        # Draw custom drop indicator line if set by drag handler
        if hasattr(self, "drag_handler") and hasattr(
            self.drag_handler, "_drop_indicator_line_y"
        ):
            line_y = self.drag_handler._drop_indicator_line_y
            if line_y is not None and hasattr(
                self.drag_handler, "_drop_indicator_rect"
            ):
                rect = self.drag_handler._drop_indicator_rect
                painter = QPainter(self.viewport())
                painter.setRenderHint(QPainter.Antialiasing)

                # Draw a prominent blue line
                pen = QPen(QColor("#5C9AEF"))
                pen.setWidth(3)
                painter.setPen(pen)

                # Draw line across the full width with some padding
                x_start = rect.left() + 5
                x_end = self.viewport().width() - 10
                painter.drawLine(x_start, line_y, x_end, line_y)

                # Draw small arrows/dots at the ends for visibility
                painter.setBrush(QColor("#5C9AEF"))
                painter.drawEllipse(x_start - 3, line_y - 3, 6, 6)
                painter.drawEllipse(x_end - 3, line_y - 3, 6, 6)

                painter.end()

    def get_node_from_item(
        self, item: Optional[QTreeWidgetItem]
    ) -> Optional[SidebarNode]:
        """Extract SidebarNode from tree item."""
        if not item:
            return None
        return _decode_node(item.data(0, Qt.UserRole))

    # Override drag-drop event handlers
    def startDrag(self, supportedActions):
        """Initiate drag operation using handler."""
        current_item = self.currentItem()
        if self.drag_handler.start_drag(current_item, supportedActions):
            return
        # Fall back to default behavior for groups
        super().startDrag(supportedActions)

    def dragEnterEvent(self, event):
        """Handle drag enter with visual feedback."""
        if event.mimeData().hasFormat("application/x-prompt-id"):
            self.drag_handler.provide_visual_feedback(event, True)
            event.setDropAction(Qt.MoveAction)
            event.acceptProposedAction()
        elif event.mimeData().hasFormat("application/x-tag-name"):
            self.drag_handler.provide_visual_feedback(event, True)
            event.setDropAction(Qt.MoveAction)
            event.acceptProposedAction()
        else:
            is_valid = self.drag_handler.validate_drop_target(event)
            self.drag_handler.provide_visual_feedback(event, is_valid)
            super().dragEnterEvent(event)
            if is_valid:
                event.setDropAction(Qt.MoveAction)
                event.acceptProposedAction()
            else:
                event.ignore()

    def dragMoveEvent(self, event):
        """Handle drag move with validation."""
        # For custom prompt drag, we need to call super() first to get the drop indicator,
        # then validate and potentially reject
        if event.mimeData().hasFormat("application/x-prompt-id"):
            # Call super first to let Qt calculate drop indicator position
            super().dragMoveEvent(event)

            is_valid = self.drag_handler.validate_drop_target(event)
            self.drag_handler.provide_visual_feedback(event, is_valid)

            # Trigger repaint for custom drop indicator line
            self.viewport().update()

            if is_valid:
                event.setDropAction(Qt.MoveAction)
                event.acceptProposedAction()
            else:
                event.ignore()
            return

        # For tag drag - similar handling
        if event.mimeData().hasFormat("application/x-tag-name"):
            super().dragMoveEvent(event)

            is_valid = self.drag_handler.validate_drop_target(event)
            self.drag_handler.provide_visual_feedback(event, is_valid)
            self.viewport().update()

            if is_valid:
                event.setDropAction(Qt.MoveAction)
                event.acceptProposedAction()
            else:
                event.ignore()
            return

        # For groups, use default Qt behavior
        is_valid = self.drag_handler.validate_drop_target(event)
        self.drag_handler.provide_visual_feedback(event, is_valid)

        if is_valid:
            event.accept()
            super().dragMoveEvent(event)
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        """Clear visual feedback on drag leave."""
        self.drag_handler.clear_visual_feedback()
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        """Handle drop using handler."""
        # Handle custom prompt drag ourselves
        if event.mimeData().hasFormat("application/x-prompt-id"):
            if self.drag_handler.handle_drop(event):
                self.drag_handler.clear_visual_feedback()
                event.setDropAction(Qt.MoveAction)
                event.accept()
                return
            else:
                event.ignore()
                return

        # Handle tag drag
        if event.mimeData().hasFormat("application/x-tag-name"):
            if self.drag_handler.handle_drop(event):
                self.drag_handler.clear_visual_feedback()
                event.setDropAction(Qt.MoveAction)
                event.accept()
                return
            else:
                event.ignore()
                return

        # For groups, try our handler first then fall back to default
        if self.drag_handler.handle_drop(event):
            self.drag_handler.clear_visual_feedback()
            return

        # Fall back to default for groups
        super().dropEvent(event)


class SidebarWidget(QWidget):
    """Main sidebar component with improved separation of concerns.

    Responsibilities:
    - Display sidebar UI (tree, buttons)
    - Handle user interactions
    - Delegate business logic to ViewModels
    - Coordinate with PromptListViewModel for filtering
    """

    # Signals
    newPromptClicked = Signal(object)  # group_id or None
    promptSelected = Signal(int)  # prompt_id

    def __init__(
        self,
        sidebar_vm: SidebarViewModel,
        list_vm: PromptListViewModel,
        settings_vm: SettingsViewModel,
        parent=None,
    ):
        super().__init__(parent)
        self.sidebar_vm = sidebar_vm
        self.list_vm = list_vm
        self.settings_vm = settings_vm

        self.setObjectName("Sidebar")
        self.setFixedWidth(250)

        self._setup_ui()
        self._connect_signals()
        self.refresh()

    def _setup_ui(self):
        """Setup UI layout and components."""
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)

        # Header with action buttons
        self._create_header()

        # Tree widget
        self.tree = SidebarTreeWidget()
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.layout.addWidget(self.tree)

        # Footer with settings
        self._create_footer()

    def _create_header(self):
        """Create header with action buttons."""
        header = QWidget()
        header.setObjectName("Header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(10, 8, 10, 8)
        header_layout.setSpacing(8)

        self.btn_all = QPushButton("All")
        self.btn_all.setObjectName("SecondaryButton")
        self.btn_all.setToolTip("Show all prompts")
        header_layout.addWidget(self.btn_all, 1)

        self.btn_new_prompt = QPushButton("+ Prompt")
        self.btn_new_prompt.setObjectName("SecondaryButton")
        self.btn_new_prompt.setToolTip("Create New Prompt")
        header_layout.addWidget(self.btn_new_prompt)

        self.btn_add_group = QPushButton("+ Group")
        self.btn_add_group.setObjectName("SecondaryButton")
        self.btn_add_group.setToolTip("Add Group")
        header_layout.addWidget(self.btn_add_group)

        self.layout.addWidget(header)

    def _create_footer(self):
        """Create footer with settings button."""
        footer_layout = QHBoxLayout()
        footer_layout.setContentsMargins(10, 10, 10, 10)

        self.btn_settings = QPushButton("Settings")
        self.btn_settings.setObjectName("SecondaryButton")
        footer_layout.addWidget(self.btn_settings)

        self.layout.addLayout(footer_layout)

    def _connect_signals(self):
        """Connect signals and slots."""
        # Button clicks
        self.btn_all.clicked.connect(self.list_vm.show_all)
        self.btn_new_prompt.clicked.connect(self._on_new_prompt_clicked)
        self.btn_add_group.clicked.connect(lambda: self._show_group_dialog())
        self.btn_settings.clicked.connect(self._open_settings)

        # Tree events
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)

        # Drag-drop events
        self.tree.promptDropped.connect(self._on_prompt_dropped)
        self.tree.groupDropped.connect(self._on_group_dropped)
        self.tree.tagDropped.connect(self._on_tag_dropped)

        # ViewModel signals
        self.sidebar_vm.dataChanged.connect(self.refresh)
        self.list_vm.promptsChanged.connect(self.refresh)
        self.list_vm.groupsChanged.connect(self._on_list_vm_changed)
        self.list_vm.tagsChanged.connect(self._on_list_vm_changed)
        self.list_vm.errorOccurred.connect(self._show_error_message)

    def refresh(self):
        """Rebuild tree from ViewModel data."""
        # Save expansion state
        expansion_state = {}
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            SidebarTreeBuilder.save_expansion_state(item, expansion_state)

        # Check if this is first time (initial load)
        is_initial_load = len(expansion_state) == 0

        # Clear and rebuild
        self.tree.clear()

        # Get fresh data
        all_prompts = self.list_vm.get_all_prompts()

        # Build sections
        fav_item = SidebarTreeBuilder.build_favorites_section(self.sidebar_vm.favorites)
        groups_item = SidebarTreeBuilder.build_groups_section(
            self.sidebar_vm.groups, all_prompts
        )
        tags_item = SidebarTreeBuilder.build_tags_section(
            self.sidebar_vm.tags, all_prompts
        )

        # Add to tree
        self.tree.addTopLevelItem(fav_item)
        self.tree.addTopLevelItem(groups_item)
        self.tree.addTopLevelItem(tags_item)

        # Set default expansion only on initial load
        if is_initial_load:
            groups_item.setExpanded(True)
        else:
            # Restore saved expansion state
            for i in range(self.tree.topLevelItemCount()):
                item = self.tree.topLevelItem(i)
                SidebarTreeBuilder.restore_expansion_state(item, expansion_state)

    def _on_list_vm_changed(self):
        """Handle list_vm data changes - refresh sidebar_vm data then UI."""
        self.sidebar_vm.refresh_data()
        self.refresh()

    def _on_item_clicked(self, item: QTreeWidgetItem, column: int):
        """Handle tree item click."""
        node = self.tree.get_node_from_item(item)
        if not node:
            return

        # Handle different node types
        if node.node_type == SidebarNodeType.ROOT_GROUPS:
            self.list_vm.show_all()

        elif node.node_type == SidebarNodeType.ROOT_TAGS:
            self.list_vm.show_tagged_only()

        elif node.node_type == SidebarNodeType.ROOT_FAVORITES:
            self.list_vm.show_favorites_only()

        elif node.node_type == SidebarNodeType.UNGROUPED:
            self.list_vm.show_ungrouped()

        elif node.node_type == SidebarNodeType.GROUP and isinstance(
            node.identifier, int
        ):
            self.list_vm.set_group_filter(node.identifier)

        elif node.node_type == SidebarNodeType.TAG and isinstance(node.identifier, str):
            self.list_vm.set_tag_filter(node.identifier)

        elif node.node_type == SidebarNodeType.PROMPT and isinstance(
            node.identifier, int
        ):
            self._handle_prompt_click(item, node)

    def _handle_prompt_click(self, item: QTreeWidgetItem, node: SidebarNode):
        """Handle click on a prompt item."""
        parent_item = item.parent()
        parent_node = self.tree.get_node_from_item(parent_item)

        # Set appropriate filter based on context
        if parent_node:
            if parent_node.node_type == SidebarNodeType.ROOT_FAVORITES:
                self.list_vm.show_favorites_only()
            elif parent_node.node_type == SidebarNodeType.TAG:
                if isinstance(parent_node.identifier, str):
                    self.list_vm.set_tag_filter(parent_node.identifier)
            elif parent_node.node_type in {
                SidebarNodeType.GROUP,
                SidebarNodeType.UNGROUPED,
            }:
                prompt = self.list_vm.get_prompt(node.identifier)
                if prompt:
                    if prompt.group_id is not None:
                        self.list_vm.set_group_filter(prompt.group_id)
                    else:
                        self.list_vm.show_ungrouped()

        self.promptSelected.emit(node.identifier)

    def _on_new_prompt_clicked(self):
        """Handle new prompt button click."""
        selected_item = self.tree.currentItem()
        node = self.tree.get_node_from_item(selected_item)

        group_id = None
        if node:
            if node.node_type == SidebarNodeType.GROUP and isinstance(
                node.identifier, int
            ):
                group_id = node.identifier
            elif node.node_type == SidebarNodeType.UNGROUPED:
                group_id = None

        self.newPromptClicked.emit(group_id)

    def _show_context_menu(self, position: QPoint):
        """Show context menu for tree item."""
        item = self.tree.itemAt(position)
        if not item:
            self._show_root_context_menu(position)
            return

        node = self.tree.get_node_from_item(item)
        if not node:
            return

        # Delegate to specific handlers
        if node.node_type == SidebarNodeType.ROOT_FAVORITES:
            self._show_favorites_context_menu(item, position)
        elif node.node_type == SidebarNodeType.ROOT_GROUPS:
            self._show_groups_root_context_menu(item, position)
        elif node.node_type == SidebarNodeType.ROOT_TAGS:
            self._show_tags_root_context_menu(item, position)
        elif node.node_type == SidebarNodeType.TAG:
            self._show_tag_context_menu(node, item, position)
        elif node.node_type == SidebarNodeType.UNGROUPED:
            self._show_ungrouped_context_menu(position)
        elif node.node_type == SidebarNodeType.GROUP:
            self._show_group_context_menu(node, position)
        elif node.node_type == SidebarNodeType.PROMPT:
            self._show_prompt_context_menu(node, item, position)

    def _show_root_context_menu(self, position: QPoint):
        """Show context menu for empty area."""
        menu = QMenu()
        action = menu.addAction("Add Root Group")
        selected = menu.exec(self.tree.mapToGlobal(position))
        if selected == action:
            self._show_group_dialog()

    def _show_favorites_context_menu(self, item: QTreeWidgetItem, position: QPoint):
        """Show context menu for favorites root."""
        menu = QMenu()
        sort_action = menu.addAction("Sort Favorites")
        clear_action = menu.addAction("Clear Favorites")

        selected = menu.exec(self.tree.mapToGlobal(position))
        if selected == sort_action:
            self._sort_children_by_title(item)
        elif selected == clear_action:
            self._clear_all_favorites()

    def _show_groups_root_context_menu(self, item: QTreeWidgetItem, position: QPoint):
        """Show context menu for groups root."""
        menu = QMenu()
        sort_action = menu.addAction("Sort Groups")
        add_action = menu.addAction("Add Root Group")

        selected = menu.exec(self.tree.mapToGlobal(position))
        if selected == sort_action:
            self._sort_root_groups()
        elif selected == add_action:
            self._show_group_dialog()

    def _show_tags_root_context_menu(self, item: QTreeWidgetItem, position: QPoint):
        """Show context menu for tags root."""
        menu = QMenu()
        sort_action = menu.addAction("Sort Tags")

        selected = menu.exec(self.tree.mapToGlobal(position))
        if selected == sort_action:
            self._sort_children_by_title(item)

    def _show_tag_context_menu(
        self, node: SidebarNode, item: QTreeWidgetItem, position: QPoint
    ):
        """Show context menu for a specific tag."""
        if not isinstance(node.identifier, str):
            return

        tag_name = node.identifier
        menu = QMenu()
        sort_action = menu.addAction("Sort Prompts")
        menu.addSeparator()
        rename_action = menu.addAction("Rename Tag")
        delete_action = menu.addAction("Delete Tag")

        selected = menu.exec(self.tree.mapToGlobal(position))

        if selected == sort_action:
            self._sort_children_by_title(item)
        elif selected == rename_action:
            self._rename_tag(tag_name)
        elif selected == delete_action:
            self._delete_tag(tag_name)

    def _show_ungrouped_context_menu(self, position: QPoint):
        """Show context menu for ungrouped section."""
        menu = QMenu()
        add_action = menu.addAction("Add Prompt to Ungrouped")

        selected = menu.exec(self.tree.mapToGlobal(position))
        if selected == add_action:
            self.newPromptClicked.emit(None)

    def _show_group_context_menu(self, node: SidebarNode, position: QPoint):
        """Show context menu for group."""
        if not isinstance(node.identifier, int):
            return

        menu = QMenu()
        rename_action = menu.addAction("Rename")
        delete_action = menu.addAction("Delete")
        menu.addSeparator()
        sort_action = menu.addAction("Sort Subgroups")
        add_sub_action = menu.addAction("Add Subgroup")
        add_prompt_action = menu.addAction("Add Prompt to Group")

        selected = menu.exec(self.tree.mapToGlobal(position))

        if selected == rename_action:
            self._rename_group(node.identifier)
        elif selected == delete_action:
            self._delete_group(node.identifier)
        elif selected == sort_action:
            self._sort_subgroups(node.identifier)
        elif selected == add_sub_action:
            self._show_group_dialog(parent_id=node.identifier)
        elif selected == add_prompt_action:
            self.newPromptClicked.emit(node.identifier)

    def _show_prompt_context_menu(
        self, node: SidebarNode, item: QTreeWidgetItem, position: QPoint
    ):
        """Show context menu for prompt."""
        if not isinstance(node.identifier, int):
            return

        prompt = self.list_vm.get_prompt(node.identifier)
        if not prompt:
            return

        # Check if prompt is under a tag (for untag option)
        parent_item = item.parent()
        parent_node = self.tree.get_node_from_item(parent_item)
        is_under_tag = parent_node and parent_node.node_type == SidebarNodeType.TAG
        tag_name = parent_node.identifier if is_under_tag else None

        menu = QMenu()
        show_action = menu.addAction("Open")
        fav_label = "Unfavorite" if prompt.is_favorite else "Add to Favorites"
        fav_action = menu.addAction(fav_label)

        # Add untag option if prompt is under a tag
        untag_action = None
        if is_under_tag and isinstance(tag_name, str):
            menu.addSeparator()
            untag_action = menu.addAction(f"Remove '{tag_name}' Tag")

        menu.addSeparator()
        delete_action = menu.addAction("Delete")

        selected = menu.exec(self.tree.mapToGlobal(position))

        if selected == show_action:
            self.promptSelected.emit(node.identifier)
        elif selected == fav_action:
            self.list_vm.toggle_favorite(node.identifier)
        elif selected == untag_action and tag_name:
            self._remove_tag_from_prompt(node.identifier, tag_name)
        elif selected == delete_action:
            self._delete_prompt(node.identifier)

    def _remove_tag_from_prompt(self, prompt_id: int, tag_name: str):
        """Remove a tag from a prompt."""
        try:
            prompt = self.list_vm.get_prompt(prompt_id)
            if not prompt:
                return

            # Find and remove the tag
            tag_to_remove = None
            for tag in prompt.tags:
                if tag.name == tag_name:
                    tag_to_remove = tag
                    break

            if tag_to_remove:
                prompt.tags.remove(tag_to_remove)
                self.list_vm._prompt_repo.update(prompt)
                self.list_vm._refresh_tags()
                self.list_vm.refresh_prompts()
                self.sidebar_vm.refresh_data()
                self.refresh()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to remove tag: {e}")

    def _show_group_dialog(self, parent_id: Optional[int] = None):
        """Show dialog to create/edit group."""
        title = "New Subgroup" if parent_id else "New Group"
        dialog = GroupDialog(self, title=title)
        if dialog.exec():
            self.sidebar_vm.create_group(dialog.get_name(), parent_id)
            # Notify list_vm to refresh groups
            self.list_vm._refresh_groups()

    def _rename_group(self, group_id: int):
        """Show dialog to rename group."""
        # Get current name
        group = self.sidebar_vm._group_repo.get(group_id)
        if not group:
            return

        dialog = GroupDialog(self, title="Rename Group", default_name=group.name)
        if dialog.exec():
            self.sidebar_vm.update_group(group_id, name=dialog.get_name())
            # Notify list_vm to refresh groups
            self.list_vm._refresh_groups()

    def _delete_group(self, group_id: int):
        """Delete group with confirmation."""
        group = self.sidebar_vm._group_repo.get(group_id)
        if not group:
            return

        confirm = QMessageBox.question(
            self,
            "Delete Group",
            f"Are you sure you want to delete group '{group.name}'?\n"
            "All subgroups will be deleted. Prompts will be ungrouped.",
            QMessageBox.Yes | QMessageBox.No,
        )

        if confirm == QMessageBox.Yes:
            self.sidebar_vm.delete_group(group_id)
            # Notify list_vm to clear filter if needed
            self.list_vm.notify_group_deleted(group_id)

    def _sort_subgroups(self, group_id: int):
        """Sort all direct subgroups of a group alphabetically."""
        try:
            # Get all direct children of this group
            group_repo = self.sidebar_vm._group_repo
            subgroups = group_repo.get_children(group_id)

            if len(subgroups) <= 1:
                # Nothing to sort
                return

            # Sort subgroups alphabetically by name
            sorted_groups = sorted(subgroups, key=lambda g: g.name.lower())

            # Update sort_order for each group
            for index, group in enumerate(sorted_groups):
                group_repo.reorder_group(group.id, group_id, index)

            # Refresh the sidebar to reflect changes
            self.sidebar_vm.refresh_data()
            self.refresh()

            QMessageBox.information(
                self,
                "Sort Complete",
                f"Sorted {len(sorted_groups)} subgroup(s) alphabetically.",
            )

        except Exception as e:
            QMessageBox.warning(self, "Sort Failed", f"Failed to sort subgroups: {e}")

    def _sort_root_groups(self):
        """Sort all root-level groups alphabetically."""
        try:
            # Get all root groups (parent_id is None)
            group_repo = self.sidebar_vm._group_repo
            root_groups = [g for g in self.sidebar_vm.groups if g.parent_id is None]

            if len(root_groups) <= 1:
                # Nothing to sort
                return

            # Sort groups alphabetically by name
            sorted_groups = sorted(root_groups, key=lambda g: g.name.lower())

            # Update sort_order for each group
            for index, group in enumerate(sorted_groups):
                group_repo.reorder_group(group.id, None, index)

            # Refresh the sidebar to reflect changes
            self.sidebar_vm.refresh_data()
            self.refresh()

            QMessageBox.information(
                self,
                "Sort Complete",
                f"Sorted {len(sorted_groups)} root group(s) alphabetically.",
            )

        except Exception as e:
            QMessageBox.warning(self, "Sort Failed", f"Failed to sort groups: {e}")

    def _rename_tag(self, old_tag_name: str):
        """Rename a tag."""
        from PySide6.QtWidgets import QInputDialog

        new_name, ok = QInputDialog.getText(
            self, "Rename Tag", "Enter new tag name:", text=old_tag_name
        )

        if ok and new_name and new_name.strip():
            new_name = new_name.strip()
            if new_name != old_tag_name:
                try:
                    tag_repo = self.sidebar_vm._tag_repo
                    tag = tag_repo.get_by_name(old_tag_name)
                    if tag:
                        tag_repo.update(tag, name=new_name)
                        self.list_vm._refresh_tags()
                        self.sidebar_vm.refresh_data()
                        self.refresh()
                except Exception as e:
                    QMessageBox.warning(
                        self, "Rename Failed", f"Failed to rename tag: {e}"
                    )

    def _delete_tag(self, tag_name: str):
        """Delete a tag with confirmation."""
        confirm = QMessageBox.question(
            self,
            "Delete Tag",
            f"Are you sure you want to delete tag '{tag_name}'?\n"
            "It will be removed from all prompts.",
            QMessageBox.Yes | QMessageBox.No,
        )

        if confirm == QMessageBox.Yes:
            try:
                tag_repo = self.sidebar_vm._tag_repo
                tag = tag_repo.get_by_name(tag_name)
                if tag:
                    # Count affected prompts
                    affected_count = len(tag.prompts) if hasattr(tag, "prompts") else 0

                    tag_repo.delete(tag)

                    # Complete refresh of all related data
                    self.list_vm._refresh_tags()
                    self.list_vm.refresh_prompts()  # Critical: refresh prompt list!
                    self.sidebar_vm.refresh_data()
                    self.refresh()

                    # Clear filter if viewing deleted tag
                    if self.list_vm._selected_tag == tag_name:
                        self.list_vm.show_all()

                    QMessageBox.information(
                        self,
                        "Tag Deleted",
                        f"Tag '{tag_name}' deleted. {affected_count} prompt(s) were updated.",
                    )
            except Exception as e:
                QMessageBox.warning(self, "Delete Failed", f"Failed to delete tag: {e}")

    def _delete_prompt(self, prompt_id: int):
        """Delete prompt with confirmation."""
        confirm = QMessageBox.question(
            self,
            "Delete Prompt",
            "Are you sure you want to delete this prompt?",
            QMessageBox.Yes | QMessageBox.No,
        )

        if confirm == QMessageBox.Yes:
            self.list_vm.delete_prompt(prompt_id)

    def _clear_all_favorites(self):
        """Clear all favorites."""
        for prompt in self.sidebar_vm.favorites:
            self.list_vm.toggle_favorite(prompt.id)

    def _sort_children_by_title(self, parent_item: QTreeWidgetItem):
        """Sort children of an item alphabetically."""
        children = [parent_item.child(i) for i in range(parent_item.childCount())]

        def key_fn(item: QTreeWidgetItem):
            text = item.text(0)
            parts = text.split(" ", 1)
            return parts[1] if len(parts) > 1 else parts[0]

        children.sort(key=key_fn)

        for child in children:
            parent_item.removeChild(child)
        for child in children:
            parent_item.addChild(child)

    def _open_settings(self):
        """Open settings dialog."""
        dialog = SettingsDialog(self.settings_vm, self)
        dialog.exec()

    def _show_error_message(self, title: str, message: str):
        """Display error message to user."""
        QMessageBox.warning(self, title, message)

    def _on_prompt_dropped(self, prompt_id: int, target, index):
        """Handle prompt drop event.

        Args:
            prompt_id: ID of dropped prompt
            target: Target location (group_id, "favorite", "tag:tagname")
            index: Position index in target
        """
        try:
            if target == "favorite":
                # Reorder within favorites
                # First ensure prompt is a favorite
                prompt = self.list_vm.get_prompt(prompt_id)
                if prompt and not prompt.is_favorite:
                    self.list_vm.add_to_favorites(prompt_id)
                # Then reorder
                if index is not None:
                    self.list_vm.set_favorite_position(prompt_id, index)
                # Refresh sidebar to show updated order
                self.sidebar_vm.refresh_data()
                self.refresh()

            elif isinstance(target, str) and target.startswith("tag:"):
                # Add tag to prompt
                tag_name = target[4:]  # Remove "tag:" prefix
                self.list_vm.add_tag_to_prompt(prompt_id, tag_name)

            else:
                # Move to group (target is group_id or None)
                group_id = target if isinstance(target, int) else None
                self.list_vm.move_prompt_to_group(prompt_id, group_id, index)

        except Exception as e:
            print(f"Error handling prompt drop: {e}")
            import traceback

            traceback.print_exc()

    def _on_group_dropped(self, group_id: int, parent_id, index):
        """Handle group drop event.

        Args:
            group_id: ID of dropped group
            parent_id: New parent group ID (or None for root)
            index: Position index among siblings
        """
        try:
            self.sidebar_vm.move_group(group_id, parent_id, index)
        except Exception as e:
            print(f"Error handling group drop: {e}")

    def _on_tag_dropped(self, tag_name: str, index: int):
        """Handle tag drop event for reordering.

        Args:
            tag_name: Name of dropped tag
            index: New position index
        """
        try:
            tag_repo = self.sidebar_vm._tag_repo
            tag = tag_repo.get_by_name(tag_name)
            if tag:
                tag_repo.reorder_tag(tag.id, index)
                self.sidebar_vm.refresh_data()
                self.list_vm._refresh_tags()
                self.refresh()
        except Exception as e:
            print(f"Error handling tag drop: {e}")


# Keep backward compatibility alias
Sidebar = SidebarWidget
