from typing import Optional, Tuple, Union
from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QTreeWidgetItem, QAbstractItemView
from promptforge.view.sidebar_nodes import SidebarNode, SidebarNodeType, _decode_node


class DragDropManager:
    """Extracted drag/drop logic for Sidebar tree.

    The manager operates on QTreeWidget items and returns computed destinations
    for drop operations. This enables unit testing without simulating full GUI
    drag events and keeps SidebarTree focused on rendering and events.
    """

    def __init__(self, tree_widget):
        self.tree = tree_widget

    def get_drop_destination(
        self,
        target_item: Optional[QTreeWidgetItem],
        pos: QAbstractItemView.DropIndicatorPosition,
        dropped_type: SidebarNodeType,
        source_id: Optional[Union[int, str]] = None,
        event_pos: Optional[QPoint] = None,
    ) -> Tuple[Optional[SidebarNode], Optional[int]]:
        """Calculate (parent_node, index) like Sidebar._get_drop_destination did.

        This method mirrors the previous algorithm while keeping logic isolated
        and testable. We intentionally rely on _decode_node and the Sidebar node
        helpers to stay compatible.
        """
        if not target_item:
            return None, None

        node = _decode_node(target_item.data(0, Qt.UserRole)) if target_item else None
        if not node:
            return None, None

        parent_item = None
        insert_into_target = False

        if pos == QAbstractItemView.OnItem:
            if node.is_group_container() or node.node_type in {
                SidebarNodeType.ROOT_FAVORITES,
                SidebarNodeType.ROOT_TAGS,
                SidebarNodeType.TAG,
            }:
                parent_node = node
                parent_item = target_item
                insert_into_target = True
            elif node.node_type == SidebarNodeType.PROMPT:
                # When dropping ON a prompt, treat as dropping BELOW it for reordering
                # Get the parent container of the prompt
                parent_item = target_item.parent()
                parent_node = (
                    _decode_node(parent_item.data(0, Qt.UserRole))
                    if parent_item
                    else None
                )
                if not parent_node:
                    return None, None
                # Will calculate index below
            else:
                return None, None
        else:
            parent_item = target_item.parent()
            parent_node = (
                _decode_node(parent_item.data(0, Qt.UserRole)) if parent_item else None
            )

        if not parent_node:
            return None, None

        # Track if we're dropping ON a prompt (for reordering)
        dropping_on_prompt = (
            pos == QAbstractItemView.OnItem
            and node
            and node.node_type == SidebarNodeType.PROMPT
        )
        insert_before_on_prompt = False
        if dropping_on_prompt and event_pos and target_item:
            rect = self.tree.visualItemRect(target_item)
            insert_before_on_prompt = event_pos.y() - rect.top() < rect.height() / 2

        # Calculate index
        sibling_count = 0
        count = (
            parent_item.childCount() if parent_item else self.tree.topLevelItemCount()
        )
        found_target = False
        target_index = 0

        for i in range(count):
            child = parent_item.child(i) if parent_item else self.tree.topLevelItem(i)
            child_node = _decode_node(child.data(0, Qt.UserRole)) if child else None

            if (
                child_node
                and child_node.identifier == source_id
                and child_node.node_type == dropped_type
            ):
                continue

            if not insert_into_target and child is target_item:
                if dropping_on_prompt:
                    target_index = (
                        sibling_count if insert_before_on_prompt else sibling_count + 1
                    )
                elif pos == QAbstractItemView.AboveItem:
                    target_index = sibling_count
                else:
                    target_index = sibling_count + 1
                found_target = True
                break

            if child_node and child_node.node_type == dropped_type:
                sibling_count += 1

        if insert_into_target:
            return parent_node, sibling_count

        if not found_target:
            target_index = sibling_count

        return parent_node, target_index


__all__ = ["DragDropManager"]
