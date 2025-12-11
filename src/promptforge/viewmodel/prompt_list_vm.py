from typing import List, Optional
from PySide6.QtCore import Signal, Slot, Property
from promptforge.viewmodel.base_vm import BaseViewModel
from promptforge.viewmodel.event_bus import AppEvent
from promptforge.services.search_service import SearchService
from promptforge.repository.group_repo import GroupRepository
from promptforge.repository.prompt_repo import PromptRepository
from promptforge.repository.tag_repo import TagRepository
from promptforge.models import Prompt, Group, Tag
from promptforge.db.session import Database


class PromptListViewModel(BaseViewModel):
    # Signals
    promptsChanged = Signal()
    groupsChanged = Signal()
    tagsChanged = Signal()
    errorOccurred = Signal(str, str)  # title, message

    def __init__(self, session=None):
        super().__init__()
        self._session = session if session else Database.get_session()
        self._search_service = SearchService(self._session)
        self._group_repo = GroupRepository(self._session)
        self._prompt_repo = PromptRepository(self._session)
        self._tag_repo = TagRepository(self._session)

        self._prompts: List[Prompt] = []
        self._groups: List[Group] = []
        self._tags: List[Tag] = []

        # Filter States
        self._search_query = ""
        self._selected_group_id: Optional[int] = None
        self._selected_tag: Optional[str] = None
        self._filter_favorites_only: bool = False
        self._filter_tagged_only: bool = False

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

        self.load_initial_data()

    def _on_data_changed(self, *args):
        """Handle data change events from EventBus."""
        self.refresh_prompts()

    def load_initial_data(self):
        self._refresh_groups()
        # Sanitize group relationships to prevent cycles and self-parenting stored in DB.
        self._group_repo.sanitize_hierarchy()
        self._refresh_tags()
        self.refresh_prompts()

    def _refresh_groups(self):
        self._groups = self._group_repo.list_ordered()
        self.groupsChanged.emit()

    def _refresh_tags(self):
        self._tags = self._tag_repo.list()
        self.tagsChanged.emit()

    def _get_hierarchical_prompt_order(self) -> List[int]:
        """Calculate prompt display order based on sidebar tree visual order.

        Uses simple DFS traversal to match the exact visual order in sidebar:
        1. Favorites (ordered by favorite_order)
        2. Groups section: Ungrouped prompts, then groups in DFS order
        3. Tags section: prompts by tag

        The key insight: DON'T use complex interleaving logic.
        Just traverse the tree in visual order and collect prompts as we see them.
        """
        return self._search_service.get_hierarchical_prompt_ids()

    def _get_group_hierarchical_order(self, group_id: int) -> List[int]:
        """Get hierarchical order of prompts for a specific group and its descendants.

        This is used when viewing a specific group to maintain proper DFS order.

        CRITICAL: Prompts and subgroups within the same parent should be INTERLEAVED
        based on their sort_order, not processed separately!
        """
        ordered_ids = []
        seen = set()

        # Build lookup maps
        all_prompts = self._prompt_repo.list_ordered()
        prompts_by_group = {}
        for p in all_prompts:
            gid = p.group_id
            if gid not in prompts_by_group:
                prompts_by_group[gid] = []
            prompts_by_group[gid].append(p)

        # Build parent -> children map for groups
        children_by_parent = {}
        for g in self._groups:
            pid = g.parent_id
            if pid not in children_by_parent:
                children_by_parent[pid] = []
            children_by_parent[pid].append(g)

        def dfs_collect(gid: int):
            """DFS from given group, properly interleaving prompts and subgroups."""
            # Get prompts and subgroups for this group
            prompts = prompts_by_group.get(gid, [])
            subgroups = children_by_parent.get(gid, [])

            # Create a unified list with (sort_order, type, item) tuples
            items = []
            for p in prompts:
                items.append((getattr(p, "sort_order", 0), "prompt", p))
            for g in subgroups:
                items.append((getattr(g, "sort_order", 0), "group", g))

            # Sort by sort_order, then by type (prompts before groups with same order)
            items.sort(
                key=lambda x: (
                    x[0],
                    x[1] != "prompt",
                    x[2].title.lower()
                    if x[1] == "prompt" and hasattr(x[2], "title") and x[2].title
                    else x[2].name.lower()
                    if hasattr(x[2], "name") and x[2].name
                    else "",
                )
            )

            # Process items in sorted order
            for sort_order, item_type, item in items:
                if item_type == "prompt":
                    if item.id not in seen:
                        ordered_ids.append(item.id)
                        seen.add(item.id)
                else:  # item_type == "group"
                    dfs_collect(item.id)

        dfs_collect(group_id)
        return ordered_ids

    def _get_tag_prompt_order(self, tag_name: str) -> List[int]:
        """Get order of prompts for a specific tag.

        CRITICAL: Tag下的prompts应该保持它们在树形结构中的层级顺序！
        不能简单地按全局sort_order排序，否则会打乱层级关系。

        解决方案：先获取全局的hierarchical order，然后过滤出带这个tag的prompts。
        """
        # Get the full hierarchical order (respects tree structure)
        hierarchical_order = self._get_hierarchical_prompt_order()

        # Get all prompts with this tag
        all_prompts = self._prompt_repo.list_ordered()
        prompts_with_tag_ids = set(
            p.id for p in all_prompts if any(t.name == tag_name for t in p.tags)
        )

        # Filter hierarchical order to only include prompts with this tag
        return [pid for pid in hierarchical_order if pid in prompts_with_tag_ids]

    @Slot()
    def refresh_prompts(self):
        """Refresh prompts using optimized SearchService."""
        try:
            # Ensure we see the latest data
            self._session.expire_all()

            # Refresh groups and tags to ensure sorting logic has latest hierarchy
            # This is critical because sidebar drag-drop updates DB but not this VM's cache
            self._refresh_groups()
            self._refresh_tags()

            # Handle special case: ungrouped filter
            if self._selected_group_id == "ungrouped":
                # Get only prompts without a group
                results = self._search_service.search_prompts(
                    query=self._search_query,
                    group_id=None,  # Explicitly filter for None group
                    is_favorite=None,
                    eager_load=True,
                )
                # Filter to ensure group_id is actually None
                results = [p for p in results if p.group_id is None]
                # Sort by sort_order
                results = sorted(
                    results,
                    key=lambda p: (
                        getattr(p, "sort_order", 0),
                        p.title.lower() if p.title else "",
                    ),
                )

            # Handle group filter with recursive descendants
            elif self._selected_group_id is not None and isinstance(
                self._selected_group_id, int
            ):
                # Get group and all its descendants
                group_ids = [self._selected_group_id]
                descendants = self._group_repo.get_descendants(self._selected_group_id)
                group_ids.extend([d.id for d in descendants])

                # Get prompts from all these groups
                results = []
                for gid in group_ids:
                    group_prompts = self._search_service.search_prompts(
                        query=self._search_query,
                        group_id=gid,
                        eager_load=True,
                    )
                    results.extend(group_prompts)

                # Remove duplicates by prompt id
                seen = set()
                unique_results = []
                for p in results:
                    if p.id not in seen:
                        seen.add(p.id)
                        unique_results.append(p)
                results = unique_results

                # Use hierarchical order for this group (DFS order)
                hierarchical_order = self._get_group_hierarchical_order(
                    self._selected_group_id
                )
                order_map = {pid: idx for idx, pid in enumerate(hierarchical_order)}
                results = sorted(
                    results, key=lambda p: order_map.get(p.id, len(hierarchical_order))
                )

            # Handle tag filter
            elif self._selected_tag:
                results = self._search_service.search_prompts(
                    query=self._search_query,
                    tags=[self._selected_tag],
                    eager_load=True,
                )
                # Use tag-specific order
                tag_order = self._get_tag_prompt_order(self._selected_tag)
                order_map = {pid: idx for idx, pid in enumerate(tag_order)}
                results = sorted(
                    results, key=lambda p: order_map.get(p.id, len(tag_order))
                )

            # Handle favorites filter
            elif self._filter_favorites_only:
                results = self._search_service.search_prompts(
                    query=self._search_query,
                    is_favorite=True,
                    eager_load=True,
                )
                # Order by favorite_order
                results = sorted(
                    results,
                    key=lambda p: (
                        getattr(p, "favorite_order", 0),
                        p.title.lower() if p.title else "",
                    ),
                )

            # Handle tagged-only filter
            elif self._filter_tagged_only:
                results = self._search_service.search_prompts(
                    query=self._search_query,
                    eager_load=True,
                )
                results = [p for p in results if p.tags]
                results = sorted(
                    results, key=lambda p: p.title.lower() if p.title else ""
                )

            else:
                # No specific filter - show all and use hierarchical order
                results = self._search_service.search_prompts(
                    query=self._search_query,
                    eager_load=True,
                )

                if not self._search_query:
                    # Use full hierarchical order when no search
                    hierarchical_order = self._get_hierarchical_prompt_order()
                    order_map = {pid: idx for idx, pid in enumerate(hierarchical_order)}
                    results = sorted(
                        results,
                        key=lambda p: order_map.get(p.id, len(hierarchical_order)),
                    )
                else:
                    # When searching, sort by title
                    results = sorted(
                        results, key=lambda p: p.title.lower() if p.title else ""
                    )

            self._prompts = results
            self.promptsChanged.emit()

        except Exception as e:
            print(f"Error refreshing prompts: {e}")
            import traceback

            traceback.print_exc()
            self._prompts = []
            self.promptsChanged.emit()

    # --- Properties ---

    @property
    def prompts(self) -> List[Prompt]:
        return self._prompts

    @property
    def groups(self) -> List[Group]:
        return self._groups

    @property
    def tags(self) -> List[Tag]:
        return self._tags

    @property
    def selected_group_id(self):
        return self._selected_group_id

    @selected_group_id.setter
    def selected_group_id(self, value):
        if self._selected_group_id != value:
            self._selected_group_id = value
            self.refresh_prompts()

    # --- Actions ---

    @Slot(str)
    def set_search_query(self, query: str):
        if self._search_query != query:
            self._search_query = query
            self.refresh_prompts()

    @Slot(int)  # ID, pass -1 or None to clear
    def set_group_filter(self, group_id: Optional[int]):
        if group_id == -1:
            group_id = None

        self._filter_favorites_only = (
            False  # Clear fav filter when explicit group selected
        )
        self._filter_tagged_only = False
        self._selected_tag = None

        if self._selected_group_id != group_id:
            self._selected_group_id = group_id
            self.refresh_prompts()

    @Slot(str)
    def set_tag_filter(self, tag_name: Optional[str]):
        # Clicking a tag
        self._selected_group_id = None  # Clear group filter
        self._filter_favorites_only = False
        self._filter_tagged_only = False

        if self._selected_tag != tag_name:
            self._selected_tag = tag_name
            self.refresh_prompts()

    @Slot()
    def show_favorites_only(self):
        self._selected_group_id = None
        self._selected_tag = None
        self._filter_favorites_only = True
        self._filter_tagged_only = False
        self.refresh_prompts()

    @Slot()
    def show_all(self):
        """Show all prompts."""
        self._selected_group_id = None
        self._selected_tag = None
        self._filter_favorites_only = False
        self._filter_tagged_only = False
        self.refresh_prompts()

    def show_ungrouped(self):
        """Show only prompts that are not in any group."""
        self._selected_group_id = "ungrouped"
        self._selected_tag = None
        self._filter_favorites_only = False
        self._filter_tagged_only = False
        self.refresh_prompts()

    @Slot()
    def show_tagged_only(self):
        """Show only prompts that have at least one tag."""
        self._selected_group_id = None
        self._selected_tag = None
        self._filter_favorites_only = False
        self._filter_tagged_only = True
        self.refresh_prompts()

    @Slot(int)
    def toggle_favorite(self, prompt_id: int):
        prompt = self._prompt_repo.get(prompt_id)
        if prompt:
            prompt.is_favorite = not prompt.is_favorite
            self._prompt_repo.update(prompt)  # Persist
            # Trigger refresh for both prompts and groups (sidebar favorites section)
            self.refresh_prompts()
            self.groupsChanged.emit()  # Trigger sidebar refresh

    @Slot(int)
    def add_to_favorites(self, prompt_id: int):
        """Set prompt as favorite (idempotent)."""
        prompt = self._prompt_repo.get(prompt_id)
        if prompt and not prompt.is_favorite:
            prompt.is_favorite = True
            self._prompt_repo.update(prompt)
            self._refresh_tags()
            self.refresh_prompts()
            self.groupsChanged.emit()  # Trigger sidebar refresh

    def set_favorite_position(self, prompt_id: int, index: Optional[int]):
        """Reorder a prompt within favorites list."""
        if index is None:
            return
        try:
            self._prompt_repo.reorder_favorite(prompt_id, index)
            self.refresh_prompts()
            self.groupsChanged.emit()  # Trigger sidebar refresh to show new order
        except Exception as e:
            print(f"Failed to reorder favorites: {e}")
            import traceback

            traceback.print_exc()
            self.errorOccurred.emit(
                "Reorder Failed", f"Failed to reorder favorites: {e}"
            )
            self.refresh_prompts()  # Refresh to restore correct state

    @Slot(int, str)
    def add_tag_to_prompt(self, prompt_id: int, tag_name: str):
        """Add or create a tag, attach it to prompt (idempotent)."""
        prompt = self._prompt_repo.get(prompt_id)
        if not prompt:
            return

        tag = self._tag_repo.get_by_name(tag_name)
        if not tag:
            tag = self._tag_repo.create(name=tag_name)

        # Avoid duplicates
        if tag not in prompt.tags:
            prompt.tags.append(tag)
            self._prompt_repo.update(prompt)
            self._refresh_tags()
            self.refresh_prompts()
            self.tagsChanged.emit()  # Ensure sidebar refresh

    def get_all_prompts(self):
        """Return all prompts (DB list). Used by UI tree building."""
        return self._prompt_repo.list_ordered()

    def get_favorite_prompts_ordered(self):
        return self._prompt_repo.list_favorites_ordered()

    def get_prompt(self, prompt_id: int) -> Optional[Prompt]:
        return self._prompt_repo.get(prompt_id)

    def delete_prompt(self, prompt_id: int):
        prompt = self._prompt_repo.get(prompt_id)
        if prompt:
            self._prompt_repo.delete(prompt)
            self.refresh_prompts()
            self.groupsChanged.emit()  # Trigger sidebar refresh

    # --- Group Management (Deprecated - Use SidebarViewModel) ---
    # These methods are kept for backward compatibility with old tests
    # New code should use SidebarViewModel for group operations

    def notify_group_deleted(self, group_id: int):
        """Called by SidebarViewModel when a group is deleted.

        This allows PromptListViewModel to clear filter if needed.
        """
        if self._selected_group_id == group_id:
            self.set_group_filter(None)
        self._refresh_groups()

    def move_prompt_to_group(
        self, prompt_id: int, group_id: Optional[int], index: Optional[int] = None
    ):
        prompt = self._prompt_repo.get(prompt_id)
        if not prompt:
            return

        original_group = prompt.group_id
        prompt.group_id = group_id
        # If index is provided, update ordering in repository
        if index is not None:
            try:
                self._prompt_repo.reorder_prompt(prompt_id, group_id, index)
            except Exception as e:
                print(f"Failed to reorder prompt: {e}")
        else:
            # Otherwise, just update and rely on default last position
            self._prompt_repo.update(prompt)

        # Refresh lists to reflect group change and new ordering
        self.refresh_prompts()
        self.groupsChanged.emit()  # Trigger sidebar refresh
