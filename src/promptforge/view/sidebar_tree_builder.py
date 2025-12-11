"""Sidebar tree builder - Separates tree construction logic."""

from typing import Dict, List, Optional
from PySide6.QtWidgets import QTreeWidgetItem
from PySide6.QtCore import Qt

from promptforge.view.sidebar_nodes import SidebarNode, SidebarNodeType, _encode_node
from promptforge.models import Group, Tag, Prompt


class SidebarTreeBuilder:
    """Responsible for building QTreeWidget structure from data models.

    Separates tree construction logic from event handling and business logic.
    """

    @staticmethod
    def build_favorites_section(favorites: List[Prompt]) -> QTreeWidgetItem:
        """Build favorites root item with children."""
        fav_root = QTreeWidgetItem(["★ Favorites"])
        fav_root.setData(
            0, Qt.UserRole, _encode_node(SidebarNode(SidebarNodeType.ROOT_FAVORITES))
        )
        fav_root.setFlags(
            fav_root.flags()
            | Qt.ItemIsEnabled
            | Qt.ItemIsSelectable
            | Qt.ItemIsDropEnabled
        )

        for prompt in favorites:
            if prompt.is_favorite:
                item = QTreeWidgetItem([f"📄 {prompt.title}"])
                item.setData(
                    0,
                    Qt.UserRole,
                    _encode_node(SidebarNode(SidebarNodeType.PROMPT, prompt.id)),
                )
                item.setFlags(
                    item.flags()
                    | Qt.ItemIsSelectable
                    | Qt.ItemIsEnabled
                    | Qt.ItemIsDragEnabled
                )
                fav_root.addChild(item)

        return fav_root

    @staticmethod
    def build_groups_section(
        groups: List[Group], all_prompts: List[Prompt]
    ) -> QTreeWidgetItem:
        """Build groups root with hierarchical structure."""
        groups_root = QTreeWidgetItem(["📁 Groups"])
        groups_root.setData(
            0, Qt.UserRole, _encode_node(SidebarNode(SidebarNodeType.ROOT_GROUPS))
        )
        groups_root.setFlags(
            groups_root.flags()
            | Qt.ItemIsEnabled
            | Qt.ItemIsSelectable
            | Qt.ItemIsDropEnabled
        )

        # Create ungrouped item
        ungrouped_item = QTreeWidgetItem(["📄 Ungrouped"])
        ungrouped_item.setData(
            0, Qt.UserRole, _encode_node(SidebarNode(SidebarNodeType.UNGROUPED))
        )
        ungrouped_item.setFlags(
            ungrouped_item.flags()
            | Qt.ItemIsEnabled
            | Qt.ItemIsSelectable
            | Qt.ItemIsDropEnabled
        )
        groups_root.addChild(ungrouped_item)

        # Build group hierarchy
        group_map = {g.id: g for g in groups}
        item_map: Dict[int, QTreeWidgetItem] = {}

        # Create all group items
        for group in groups:
            item = QTreeWidgetItem([f"📂 {group.name}"])
            item.setData(
                0,
                Qt.UserRole,
                _encode_node(SidebarNode(SidebarNodeType.GROUP, group.id)),
            )
            item.setFlags(
                item.flags()
                | Qt.ItemIsSelectable
                | Qt.ItemIsEnabled
                | Qt.ItemIsDropEnabled
                | Qt.ItemIsDragEnabled
            )
            item_map[group.id] = item

        # Build hierarchy (with cycle prevention)
        for group in groups:
            parent_id = SidebarTreeBuilder._get_valid_parent_id(group, group_map)
            item = item_map[group.id]

            if parent_id and parent_id in item_map:
                item_map[parent_id].addChild(item)
            else:
                groups_root.addChild(item)

        # Add prompts to groups
        for prompt in all_prompts:
            parent_item = item_map.get(prompt.group_id, ungrouped_item)
            prompt_item = QTreeWidgetItem([f"📄 {prompt.title}"])
            prompt_item.setData(
                0,
                Qt.UserRole,
                _encode_node(SidebarNode(SidebarNodeType.PROMPT, prompt.id)),
            )
            prompt_item.setFlags(
                prompt_item.flags()
                | Qt.ItemIsSelectable
                | Qt.ItemIsEnabled
                | Qt.ItemIsDragEnabled
            )
            parent_item.addChild(prompt_item)

        return groups_root

    @staticmethod
    def build_tags_section(
        tags: List[Tag], all_prompts: List[Prompt]
    ) -> QTreeWidgetItem:
        """Build tags root with tag items and their prompts."""
        tags_root = QTreeWidgetItem(["🏷️ Tags"])
        tags_root.setData(
            0, Qt.UserRole, _encode_node(SidebarNode(SidebarNodeType.ROOT_TAGS))
        )
        tags_root.setFlags(
            tags_root.flags()
            | Qt.ItemIsEnabled
            | Qt.ItemIsSelectable
            | Qt.ItemIsDropEnabled  # Allow dropping tags here for reordering
        )

        # Sort tags by sort_order
        sorted_tags = sorted(
            tags, key=lambda t: (getattr(t, "sort_order", 0), t.name.lower())
        )

        # Calculate tag counts
        tag_counts: Dict[str, int] = {tag.name: 0 for tag in tags}
        for prompt in all_prompts:
            for tag in prompt.tags:
                if tag.name in tag_counts:
                    tag_counts[tag.name] += 1

        # Create tag items (include all tags, even with 0 count)
        tag_items: Dict[str, QTreeWidgetItem] = {}
        for tag in sorted_tags:
            count = tag_counts.get(tag.name, 0)
            label = f"🏷️ {tag.name} ({count})"
            item = QTreeWidgetItem([label])
            item.setData(
                0, Qt.UserRole, _encode_node(SidebarNode(SidebarNodeType.TAG, tag.name))
            )
            item.setFlags(
                item.flags()
                | Qt.ItemIsEnabled
                | Qt.ItemIsSelectable
                | Qt.ItemIsDropEnabled
                | Qt.ItemIsDragEnabled  # Allow dragging tags for reordering
            )
            tags_root.addChild(item)
            tag_items[tag.name] = item

        # Add prompts to tags
        for prompt in all_prompts:
            for tag in prompt.tags:
                if tag.name in tag_items:
                    tag_item = tag_items[tag.name]
                    prompt_item = QTreeWidgetItem([f"📄 {prompt.title}"])
                    prompt_item.setData(
                        0,
                        Qt.UserRole,
                        _encode_node(SidebarNode(SidebarNodeType.PROMPT, prompt.id)),
                    )
                    prompt_item.setFlags(
                        prompt_item.flags()
                        | Qt.ItemIsSelectable
                        | Qt.ItemIsEnabled
                        | Qt.ItemIsDragEnabled
                    )
                    tag_item.addChild(prompt_item)

        return tags_root

    @staticmethod
    def _get_valid_parent_id(
        group: Group, group_map: Dict[int, Group]
    ) -> Optional[int]:
        """Get valid parent ID with cycle detection."""
        parent_id = group.parent_id
        if parent_id is None or parent_id == group.id:
            return None

        visited = set()
        current = parent_id

        while current is not None and current in group_map:
            if current == group.id:
                return None  # Cycle detected
            if current in visited:
                return None  # Already visited
            visited.add(current)
            current = group_map[current].parent_id

        return parent_id if parent_id in group_map else None

    @staticmethod
    def restore_expansion_state(item: QTreeWidgetItem, expanded_nodes: Dict[str, bool]):
        """Recursively restore expansion state for item and children."""
        role = item.data(0, Qt.UserRole)
        if role:
            is_expanded = expanded_nodes.get(str(role), False)
            item.setExpanded(is_expanded)

        for i in range(item.childCount()):
            SidebarTreeBuilder.restore_expansion_state(item.child(i), expanded_nodes)

    @staticmethod
    def save_expansion_state(item: QTreeWidgetItem, state_dict: Dict[str, bool]):
        """Recursively save expansion state for item and children."""
        role = item.data(0, Qt.UserRole)
        if role:
            state_dict[str(role)] = item.isExpanded()

        for i in range(item.childCount()):
            SidebarTreeBuilder.save_expansion_state(item.child(i), state_dict)
