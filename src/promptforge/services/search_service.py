from typing import List, Optional, Tuple
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, and_
from promptforge.models import Prompt, Tag, Group
from promptforge.repository.prompt_repo import PromptRepository
from promptforge.repository.group_repo import GroupRepository


class SearchService:
    """Service for searching prompts with optimizations."""

    def __init__(self, session: Session):
        self.session = session
        self.prompt_repo = PromptRepository(session)
        self.group_repo = GroupRepository(session)
        self._last_query = None
        self._last_results = None

    def get_hierarchical_prompt_ids(self) -> List[int]:
        """Calculate prompt display order based on sidebar tree visual order.

        Uses simple DFS traversal to match the exact visual order in sidebar:
        1. Favorites (ordered by favorite_order)
        2. Groups section: Ungrouped prompts, then groups in DFS order
        3. Tags section: prompts by tag
        """
        ordered_ids = []
        seen = set()

        # === 1. Favorites (ordered by favorite_order) ===
        favorites = self.prompt_repo.list_favorites_ordered()
        for p in favorites:
            if p.id not in seen:
                ordered_ids.append(p.id)
                seen.add(p.id)

        # === 2. Groups Section ===
        # Build lookup maps
        all_prompts = self.prompt_repo.list_ordered()
        prompts_by_group = {}  # group_id -> list of prompts
        for p in all_prompts:
            gid = p.group_id
            if gid not in prompts_by_group:
                prompts_by_group[gid] = []
            prompts_by_group[gid].append(p)

        # Sort prompts within each group by sort_order
        for gid in prompts_by_group:
            prompts_by_group[gid].sort(
                key=lambda p: (
                    getattr(p, "sort_order", 0),
                    p.title.lower() if p.title else "",
                )
            )

        # Build parent -> children map for groups
        groups = self.group_repo.list_ordered()
        children_by_parent = {}  # parent_id -> list of child groups
        for g in groups:
            pid = g.parent_id
            if pid not in children_by_parent:
                children_by_parent[pid] = []
            children_by_parent[pid].append(g)

        # Sort child groups by sort_order
        for pid in children_by_parent:
            children_by_parent[pid].sort(
                key=lambda g: (
                    getattr(g, "sort_order", 0),
                    g.name.lower() if g.name else "",
                )
            )

        def dfs_collect_prompts(group_id: Optional[int]):
            """DFS traverse: properly interleave prompts and subgroups by sort_order."""
            # Get prompts and subgroups for this group
            prompts = prompts_by_group.get(group_id, [])
            subgroups = children_by_parent.get(group_id, [])

            # Create a unified list with (sort_order, type, item) tuples
            items: List[Tuple[int, str, object]] = []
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
                    if isinstance(item, Prompt) and item.id not in seen:
                        ordered_ids.append(item.id)
                        seen.add(item.id)
                else:  # item_type == "group"
                    if isinstance(item, Group):
                        dfs_collect_prompts(item.id)

        # 2a. Process ungrouped section (both prompts and root groups)
        dfs_collect_prompts(None)

        # === 3. Tags Section ===
        # Add any remaining prompts that only appear under tags
        # Note: This might be redundant if we only want prompts that are in the main tree.
        # But the original logic included them.
        # We need TagRepository or just query tags.
        # Let's use a simple query for tags since we don't have TagRepo injected.
        tags = self.session.query(Tag).all()

        for tag in tags:
            prompts_with_tag = [
                p for p in all_prompts if any(t.name == tag.name for t in p.tags)
            ]
            prompts_with_tag.sort(
                key=lambda p: (
                    getattr(p, "sort_order", 0),
                    p.title.lower() if p.title else "",
                )
            )
            for p in prompts_with_tag:
                if p.id not in seen:
                    ordered_ids.append(p.id)
                    seen.add(p.id)

        return ordered_ids

    def search_prompts(
        self,
        query: str = "",
        tags: Optional[List[str]] = None,
        group_id: Optional[int] = None,
        is_favorite: Optional[bool] = None,
        eager_load: bool = True,
    ) -> List[Prompt]:
        """Search prompts with multiple filters and optimizations.

        Args:
            query: Text search in title, content, description
            tags: List of tag names (must have all tags - AND logic)
            group_id: Filter by group (None for ungrouped)
            is_favorite: Filter favorites
            eager_load: Whether to eager load relationships

        Returns:
            List of matching prompts
        """
        # Build query key for basic caching
        query_key = (query, tuple(tags or []), group_id, is_favorite)
        if query_key == self._last_query and self._last_results:
            return self._last_results

        # Start with base query
        stmt = self.session.query(Prompt)

        # Eager load relationships to avoid N+1 queries
        if eager_load:
            stmt = stmt.options(joinedload(Prompt.tags), joinedload(Prompt.group))

        # Apply filters
        filters = []

        # Text search
        if query and query.strip():
            search_term = f"%{query.strip()}%"
            filters.append(
                or_(
                    Prompt.title.ilike(search_term),
                    Prompt.content.ilike(search_term),
                    Prompt.description.ilike(search_term),
                )
            )

        # Tag filters (AND logic - must have all tags)
        if tags:
            for tag_name in tags:
                filters.append(Prompt.tags.any(Tag.name == tag_name))

        # Group filter
        if group_id is not None:
            if group_id == "ungrouped":
                filters.append(Prompt.group_id.is_(None))
            else:
                filters.append(Prompt.group_id == group_id)

        # Favorite filter
        if is_favorite is not None:
            filters.append(Prompt.is_favorite == is_favorite)

        # Apply all filters
        if filters:
            stmt = stmt.filter(and_(*filters))

        # Order by: Favorite first, then last used, then updated
        stmt = stmt.order_by(
            Prompt.is_favorite.desc(),
            Prompt.last_used_at.desc().nullslast(),
            Prompt.updated_at.desc(),
        )

        # Execute and cache
        results = stmt.all()
        self._last_query = query_key
        self._last_results = results

        return results

    def search_by_tag(self, tag_name: str, eager_load: bool = True) -> List[Prompt]:
        """Optimized search for prompts with specific tag.

        Args:
            tag_name: Tag name to search for
            eager_load: Whether to eager load relationships

        Returns:
            List of prompts with the tag
        """
        stmt = self.session.query(Prompt).filter(Prompt.tags.any(Tag.name == tag_name))

        if eager_load:
            stmt = stmt.options(joinedload(Prompt.tags), joinedload(Prompt.group))

        stmt = stmt.order_by(Prompt.sort_order, Prompt.updated_at.desc())

        return stmt.all()

    def search_by_group(
        self, group_id: Optional[int], eager_load: bool = True
    ) -> List[Prompt]:
        """Optimized search for prompts in specific group.

        Args:
            group_id: Group ID (None for ungrouped)
            eager_load: Whether to eager load relationships

        Returns:
            List of prompts in the group
        """
        if group_id is None:
            stmt = self.session.query(Prompt).filter(Prompt.group_id.is_(None))
        else:
            stmt = self.session.query(Prompt).filter(Prompt.group_id == group_id)

        if eager_load:
            stmt = stmt.options(joinedload(Prompt.tags), joinedload(Prompt.group))

        stmt = stmt.order_by(Prompt.sort_order, Prompt.id)

        return stmt.all()

    def invalidate_cache(self):
        """Clear internal search cache."""
        self._last_query = None
        self._last_results = None
