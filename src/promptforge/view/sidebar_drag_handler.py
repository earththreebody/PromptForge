"""Enhanced drag-drop handler for Sidebar tree with proper integration."""

from typing import Optional, Tuple, Union
from PySide6.QtCore import Qt, QByteArray, QMimeData, QSize
from PySide6.QtWidgets import QTreeWidgetItem, QAbstractItemView, QMessageBox
from PySide6.QtGui import QDrag, QPixmap, QPainter, QColor, QFont

from promptforge.view.sidebar_nodes import SidebarNode, SidebarNodeType, _decode_node
from promptforge.view.drag_drop_manager import DragDropManager


class SidebarDragDropHandler:
    """Handles all drag-drop logic for Sidebar tree widget.

    Centralizes:
    - Drag start (mime data creation)
    - Drop validation and processing
    - Visual feedback during drag
    """

    def __init__(self, tree_widget):
        self.tree = tree_widget
        self.drag_manager = DragDropManager(tree_widget)
        self._drag_stylesheet = ""

    def start_drag(self, item: QTreeWidgetItem, supported_actions) -> bool:
        """Start drag operation for tree item.

        Returns:
            True if drag was initiated, False otherwise
        """
        if not item:
            return False

        node = _decode_node(item.data(0, Qt.UserRole))
        if not node:
            return False

        # Allow dragging groups, prompts, and tags
        if node.node_type == SidebarNodeType.GROUP:
            return self._start_group_drag(item, supported_actions)
        elif node.node_type == SidebarNodeType.PROMPT:
            return self._start_prompt_drag(node, supported_actions)
        elif node.node_type == SidebarNodeType.TAG:
            return self._start_tag_drag(node, supported_actions)

        return False

    def _start_group_drag(self, item: QTreeWidgetItem, supported_actions) -> bool:
        """Start drag for a group item."""
        # Use QTreeWidget's default drag for groups
        return False  # Let parent handle it

    def _start_tag_drag(self, node: SidebarNode, supported_actions) -> bool:
        """Start drag for a tag item.

        Returns:
            True if drag was handled
        """
        if not isinstance(node.identifier, str):
            return False

        mime = QMimeData()
        mime.setData(
            "application/x-tag-name", QByteArray(node.identifier.encode("utf-8"))
        )

        drag = QDrag(self.tree)
        drag.setMimeData(mime)

        # Set visual feedback pixmap
        pixmap = self._create_drag_pixmap(node.identifier, is_prompt=False)
        drag.setPixmap(pixmap)

        # exec() is a blocking call
        result = drag.exec(Qt.MoveAction, Qt.MoveAction)

        self.clear_visual_feedback()
        return True

    def _create_drag_pixmap(self, text: str, is_prompt: bool = True) -> QPixmap:
        """Create a visual pixmap for the drag operation."""
        # Create a pixmap for visual feedback
        icon = "📄" if is_prompt else "📂"
        display_text = f"{icon} {text}"

        # Calculate size
        font = QFont("Segoe UI", 10)
        from PySide6.QtGui import QFontMetrics

        metrics = QFontMetrics(font)
        text_width = metrics.horizontalAdvance(display_text) + 20
        text_height = metrics.height() + 10

        pixmap = QPixmap(text_width, text_height)
        pixmap.fill(QColor(60, 60, 60, 200))  # Semi-transparent dark background

        painter = QPainter(pixmap)
        painter.setFont(font)
        painter.setPen(QColor(220, 220, 220))
        painter.drawText(pixmap.rect(), Qt.AlignCenter, display_text)
        painter.end()

        return pixmap

    def _start_prompt_drag(self, node: SidebarNode, supported_actions) -> bool:
        """Start drag for a prompt item.

        Returns:
            True if drag was handled (blocks until drag completes)
        """
        if not isinstance(node.identifier, int):
            return False

        mime = QMimeData()
        mime.setData(
            "application/x-prompt-id", QByteArray(str(node.identifier).encode("utf-8"))
        )

        drag = QDrag(self.tree)
        drag.setMimeData(mime)

        # Get item text for the drag pixmap
        current_item = self.tree.currentItem()
        item_text = current_item.text(0) if current_item else "Prompt"
        # Remove emoji prefix if present
        if item_text.startswith("📄 "):
            item_text = item_text[2:]

        # Set visual feedback pixmap
        pixmap = self._create_drag_pixmap(item_text, is_prompt=True)
        drag.setPixmap(pixmap)

        # exec() is a blocking call that runs until the drag completes
        # Use MoveAction as the default action
        result = drag.exec(Qt.MoveAction, Qt.MoveAction)

        # Clear any visual feedback after drag completes
        self.clear_visual_feedback()

        return True

    def handle_drop(self, event) -> bool:
        """Handle drop event.

        Returns:
            True if drop was handled, False otherwise
        """
        try:
            if event.mimeData().hasFormat("application/x-prompt-id"):
                return self._handle_prompt_drop(event)
            elif event.mimeData().hasFormat("application/x-tag-name"):
                return self._handle_tag_drop(event)
            else:
                return self._handle_group_drop(event)

        except Exception as e:
            QMessageBox.critical(
                self.tree, "Drop Error", f"Unexpected error during drop: {e}"
            )
            return False

    def _handle_tag_drop(self, event) -> bool:
        """Handle dropping a tag item for reordering."""
        data = event.mimeData().data("application/x-tag-name")
        try:
            tag_name = data.data().decode("utf-8")
        except UnicodeDecodeError:
            QMessageBox.warning(
                self.tree, "Invalid Drop", "Dropped tag data was invalid."
            )
            return False

        target_item = self.tree.itemAt(event.pos())
        drop_pos = self.tree.dropIndicatorPosition()

        parent_node, index = self.drag_manager.get_drop_destination(
            target_item,
            drop_pos,
            SidebarNodeType.TAG,
            source_id=tag_name,
            event_pos=event.pos(),
        )

        if not parent_node:
            return False

        # Tags can only be dropped within ROOT_TAGS
        if parent_node.node_type != SidebarNodeType.ROOT_TAGS:
            return False

        self.tree.tagDropped.emit(tag_name, index)
        event.accept()
        return True

    def _handle_prompt_drop(self, event) -> bool:
        """Handle dropping a prompt item."""
        data = event.mimeData().data("application/x-prompt-id")
        try:
            prompt_id = int(data.data().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            QMessageBox.warning(
                self.tree, "Invalid Drop", "Dropped prompt data was invalid."
            )
            return False

        target_item = self.tree.itemAt(event.pos())
        drop_pos = self.tree.dropIndicatorPosition()

        parent_node, index = self.drag_manager.get_drop_destination(
            target_item,
            drop_pos,
            SidebarNodeType.PROMPT,
            source_id=prompt_id,
            event_pos=event.pos(),
        )

        if not parent_node:
            return False

        # Handle different drop targets
        if parent_node.node_type == SidebarNodeType.ROOT_FAVORITES:
            event.setDropAction(Qt.CopyAction)
            self.tree.promptDropped.emit(prompt_id, "favorite", index)
            event.accept()
            return True

        if parent_node.node_type == SidebarNodeType.TAG:
            if isinstance(parent_node.identifier, str):
                event.setDropAction(Qt.CopyAction)
                self.tree.promptDropped.emit(
                    prompt_id, f"tag:{parent_node.identifier}", index
                )
                event.accept()
                return True

        # Handle Group / Ungrouped Move
        group_id = None
        if parent_node.node_type == SidebarNodeType.GROUP:
            group_id = parent_node.identifier
        elif parent_node.node_type in {
            SidebarNodeType.UNGROUPED,
            SidebarNodeType.ROOT_GROUPS,
        }:
            group_id = None
        else:
            return False

        self.tree.promptDropped.emit(prompt_id, group_id, index)
        event.accept()
        return True

    def _handle_group_drop(self, event) -> bool:
        """Handle dropping a group item."""
        source_item = self.tree.currentItem()
        if not source_item:
            return False

        source_node = _decode_node(source_item.data(0, Qt.UserRole))
        if not source_node or source_node.node_type != SidebarNodeType.GROUP:
            return False

        target_item = self.tree.itemAt(event.pos())
        parent_node, index = self.drag_manager.get_drop_destination(
            target_item,
            self.tree.dropIndicatorPosition(),
            SidebarNodeType.GROUP,
            source_id=source_node.identifier,
        )

        if not parent_node:
            return False

        # Determine new parent ID
        new_parent_id = None
        if parent_node.node_type == SidebarNodeType.GROUP:
            new_parent_id = parent_node.identifier
        elif parent_node.node_type == SidebarNodeType.ROOT_GROUPS:
            new_parent_id = None
        else:
            # Invalid parent for a group
            return False

        # Prevent self-parenting
        if new_parent_id == source_node.identifier:
            return False

        self.tree.groupDropped.emit(source_node.identifier, new_parent_id, index)
        event.accept()
        return True

    def provide_visual_feedback(self, event, is_valid: bool):
        """Provide visual feedback during drag operation.

        For prompt and tag drags, we draw a custom drop indicator line since Qt's
        native drop indicator doesn't work with custom MIME types.
        """
        if is_valid:
            # Draw drop indicator line for prompt or tag drags
            is_prompt_drag = event.mimeData().hasFormat("application/x-prompt-id")
            is_tag_drag = event.mimeData().hasFormat("application/x-tag-name")

            if is_prompt_drag or is_tag_drag:
                target_item = self.tree.itemAt(event.pos())
                if target_item:
                    rect = self.tree.visualItemRect(target_item)
                    drop_indicator = self.tree.dropIndicatorPosition()

                    # Calculate line position based on drop indicator
                    if drop_indicator == QAbstractItemView.AboveItem:
                        line_y = rect.top()
                    elif drop_indicator == QAbstractItemView.BelowItem:
                        line_y = rect.bottom()
                    elif drop_indicator == QAbstractItemView.OnItem:
                        # Dropping ON item - highlight the whole item
                        line_y = None  # No line, use highlight instead
                    else:
                        line_y = None

                    if line_y is not None:
                        # Draw a horizontal line indicator
                        self.tree.setStyleSheet(f"""
                            QTreeWidget {{
                                background-color: #2A2A2A;
                                border: 2px solid #5C9AEF;
                            }}
                            QTreeWidget::item:selected {{
                                background-color: #3A3A3A;
                            }}
                        """)
                        # Store line position for custom painting
                        self._drop_indicator_line_y = line_y
                        self._drop_indicator_rect = rect
                        self.tree.viewport().update()
                    else:
                        # ON item - highlight with different color
                        self.tree.setStyleSheet("""
                            QTreeWidget {
                                background-color: #2A2A2A;
                                border: 2px solid #5C9AEF;
                            }
                        """)
                        self._drop_indicator_line_y = None
                else:
                    self.tree.setStyleSheet(
                        "QTreeWidget { background-color: #2A2A2A; border: 2px solid #5C9AEF; }"
                    )
                    self._drop_indicator_line_y = None
            else:
                # For groups, just use border highlight
                try:
                    self.tree.setStyleSheet(
                        "QTreeWidget { background-color: #2A2A2A; border: 2px solid #5C9AEF; }"
                    )
                except Exception:
                    pass
        else:
            try:
                self.tree.setStyleSheet(
                    "QTreeWidget { background-color: #2A2A2A; border: 2px solid #D9534F; }"
                )
            except Exception:
                pass
            self._drop_indicator_line_y = None

    def clear_visual_feedback(self):
        """Clear drag visual feedback."""
        try:
            self.tree.setStyleSheet("")
            self._drop_indicator_line_y = None
            self._drop_indicator_rect = None
            self.tree.viewport().update()
        except Exception:
            pass

    def validate_drop_target(self, event) -> bool:
        """Validate if drop is allowed at current position.

        Returns:
            True if drop is valid
        """
        target_item = self.tree.itemAt(event.pos())
        node = _decode_node(target_item.data(0, Qt.UserRole)) if target_item else None

        if event.mimeData().hasFormat("application/x-prompt-id"):
            # Prompts can be dropped on containers or near other prompts for ordering
            if node:
                # Allow dropping near prompts (above/below) for reordering
                drop_indicator = self.tree.dropIndicatorPosition()
                if node.node_type == SidebarNodeType.PROMPT:
                    # Allow dropping on prompts (above/below) for reordering
                    # Be more permissive - allow all drop positions near prompts
                    return drop_indicator != QAbstractItemView.OnViewport
                # Allow dropping into containers
                return node.node_type in {
                    SidebarNodeType.GROUP,
                    SidebarNodeType.UNGROUPED,
                    SidebarNodeType.ROOT_GROUPS,
                    SidebarNodeType.ROOT_FAVORITES,
                    SidebarNodeType.TAG,
                }
            return False

        if event.mimeData().hasFormat("application/x-tag-name"):
            # Tags can only be dropped within ROOT_TAGS or near other tags
            if node:
                drop_indicator = self.tree.dropIndicatorPosition()
                if node.node_type == SidebarNodeType.TAG:
                    # Allow dropping near tags for reordering
                    return drop_indicator != QAbstractItemView.OnViewport
                # Allow dropping on ROOT_TAGS
                return node.node_type == SidebarNodeType.ROOT_TAGS
            return False

        # For groups: prevent dropping on invalid containers
        if node:
            return node.node_type not in {
                SidebarNodeType.UNGROUPED,
                SidebarNodeType.TAG,
                SidebarNodeType.ROOT_TAGS,
                SidebarNodeType.ROOT_FAVORITES,
                SidebarNodeType.PROMPT,
            }

        return False
