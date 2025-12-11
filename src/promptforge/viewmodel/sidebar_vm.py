"""Sidebar ViewModel - Manages sidebar state and business logic."""

from typing import Optional, List, Dict, Set
from PySide6.QtCore import Signal
from promptforge.viewmodel.base_vm import BaseViewModel
from promptforge.viewmodel.event_bus import AppEvent
from promptforge.models import Group, Tag, Prompt
from promptforge.repository.group_repo import GroupRepository
from promptforge.repository.tag_repo import TagRepository
from promptforge.repository.prompt_repo import PromptRepository


class SidebarViewModel(BaseViewModel):
    """ViewModel for Sidebar component.

    Responsibilities:
    - Manage sidebar data (groups, tags, favorites)
    - Handle sidebar-specific business logic
    - Coordinate with PromptListViewModel for filtering
    """

    # Signals
    dataChanged = Signal()  # General data refresh
    expandedStateChanged = Signal(str, bool)  # node_key, is_expanded

    def __init__(self, session):
        super().__init__()
        self._session = session
        self._group_repo = GroupRepository(session)
        self._tag_repo = TagRepository(session)
        self._prompt_repo = PromptRepository(session)

        # Cached data
        self._groups: List[Group] = []
        self._tags: List[Tag] = []
        self._favorites: List[Prompt] = []
        self._ungrouped_prompts: List[Prompt] = []

        # UI State
        self._expanded_nodes: Set[str] = set()

        # Connect to EventBus
        self.event_bus.prompt_created.connect(self._on_data_changed)
        self.event_bus.prompt_updated.connect(self._on_data_changed)
        self.event_bus.prompt_deleted.connect(self._on_data_changed)
        self.event_bus.group_created.connect(self._on_data_changed)
        self.event_bus.group_updated.connect(self._on_data_changed)
        self.event_bus.group_deleted.connect(self._on_data_changed)
        self.event_bus.tag_created.connect(self._on_data_changed)
        self.event_bus.tag_updated.connect(self._on_data_changed)
        self.event_bus.tag_deleted.connect(self._on_data_changed)

        self.refresh_data()

    # --- Data Access ---

    @property
    def groups(self) -> List[Group]:
        """Get all groups in hierarchical order."""
        return self._groups

    @property
    def tags(self) -> List[Tag]:
        """Get all tags."""
        return self._tags

    @property
    def favorites(self) -> List[Prompt]:
        """Get favorite prompts ordered by favorite_order."""
        return self._favorites

    @property
    def ungrouped_prompts(self) -> List[Prompt]:
        """Get prompts without a group."""
        return self._ungrouped_prompts

    def get_tag_prompt_count(self, tag_name: str) -> int:
        """Get count of prompts with a specific tag."""
        try:
            tag = self._tag_repo.get_by_name(tag_name)
            if tag:
                return len(tag.prompts)
            return 0
        except Exception as e:
            print(f"Error getting tag count: {e}")
            return 0

    def get_group_prompts(self, group_id: int) -> List[Prompt]:
        """Get prompts belonging to a specific group."""
        return self._prompt_repo.list(group_id=group_id)

    def get_tag_prompts(self, tag_name: str) -> List[Prompt]:
        """Get prompts with a specific tag."""
        tag = self._tag_repo.get_by_name(tag_name)
        if tag:
            return list(tag.prompts)
        return []

    # --- Data Operations ---

    def refresh_data(self):
        """Refresh all sidebar data from database."""
        try:
            self._session.expire_all()
            self._groups = self._group_repo.list_ordered()
            self._tags = self._tag_repo.list_ordered()  # Use ordered list
            self._favorites = self._prompt_repo.list_favorites_ordered()
            self._ungrouped_prompts = self._prompt_repo.list(group_id=None)
            self.dataChanged.emit()
        except Exception as e:
            print(f"Error refreshing sidebar data: {e}")

    def _on_data_changed(self, *args):
        """Handle data change events from EventBus."""
        self.refresh_data()

    # --- Group Operations ---

    def create_group(
        self, name: str, parent_id: Optional[int] = None
    ) -> Optional[Group]:
        """Create a new group."""
        try:
            group = self._group_repo.create(name=name, parent_id=parent_id)
            self.refresh_data()
            return group
        except Exception as e:
            print(f"Error creating group: {e}")
            return None

    def update_group(self, group_id: int, **kwargs) -> Optional[Group]:
        """Update group properties."""
        try:
            group = self._group_repo.get_or_fail(group_id)
            self._group_repo.update(group, **kwargs)
            self.refresh_data()
            return group
        except Exception as e:
            print(f"Error updating group: {e}")
            return None

    def delete_group(self, group_id: int) -> bool:
        """Delete a group and its children."""
        try:
            group = self._group_repo.get(group_id)
            if group:
                self._group_repo.delete(group)
                self.refresh_data()
                return True
            return False
        except Exception as e:
            print(f"Error deleting group: {e}")
            return False

    def move_group(
        self, group_id: int, new_parent_id: Optional[int], index: Optional[int] = None
    ) -> bool:
        """Move a group to a new parent with cycle detection."""
        try:
            # Validate: prevent self-parenting and cycles
            if new_parent_id == group_id:
                return False

            if new_parent_id is not None:
                if self._creates_cycle(group_id, new_parent_id):
                    return False

            group = self._group_repo.get_or_fail(group_id)
            self._group_repo.update(group, parent_id=new_parent_id)

            if index is not None:
                self._group_repo.reorder_group(group_id, new_parent_id, index)

            self.refresh_data()
            return True
        except Exception as e:
            print(f"Error moving group: {e}")
            return False

    def _creates_cycle(self, group_id: int, parent_id: int) -> bool:
        """Check if setting parent_id would create a cycle."""
        group_map = {g.id: g for g in self._groups}
        current = parent_id
        visited = set()

        while current is not None and current in group_map:
            if current == group_id:
                return True
            if current in visited:
                break
            visited.add(current)
            current = group_map[current].parent_id

        return False

    # --- UI State Management ---

    def is_node_expanded(self, node_key: str) -> bool:
        """Check if a node is expanded."""
        return node_key in self._expanded_nodes

    def set_node_expanded(self, node_key: str, expanded: bool):
        """Set node expansion state."""
        if expanded:
            self._expanded_nodes.add(node_key)
        else:
            self._expanded_nodes.discard(node_key)
        self.expandedStateChanged.emit(node_key, expanded)

    def get_expanded_nodes(self) -> Set[str]:
        """Get all expanded node keys."""
        return self._expanded_nodes.copy()
