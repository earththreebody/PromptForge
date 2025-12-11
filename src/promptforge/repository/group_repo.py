from typing import Optional, List
from sqlalchemy.orm import Session
from promptforge.models import Group
from promptforge.repository.base_repo import BaseRepository, RepositoryError


class GroupRepository(BaseRepository[Group]):
    """Repository for Group entities with hierarchical ordering."""

    def __init__(self, session: Session):
        super().__init__(Group, session)

    def create(self, **kwargs) -> Group:
        """Create group with auto-calculated sort_order."""
        parent_id = kwargs.get("parent_id")

        # Calculate next sort order among siblings
        query = self.session.query(Group)
        if parent_id is None:
            query = query.filter(Group.parent_id.is_(None))
        else:
            query = query.filter(Group.parent_id == parent_id)

        last_sibling = query.order_by(Group.sort_order.desc()).first()
        kwargs["sort_order"] = (last_sibling.sort_order + 1) if last_sibling else 0

        return super().create(**kwargs)

    def reorder_group(self, group_id: int, parent_id: Optional[int], new_index: int):
        """Reorder group within siblings with optimized batch update.

        Args:
            group_id: ID of group to reorder
            parent_id: Parent group ID (None for root level)
            new_index: Zero-based target index among siblings
        """
        try:
            moved = self.get_or_fail(group_id)

            # Prevent setting self as parent (should be handled by caller but validate here)
            if parent_id == group_id:
                raise RepositoryError("Cannot set group as its own parent")

            # Get siblings (excluding the moved group)
            query = self.session.query(Group).filter(Group.id != group_id)
            if parent_id is None:
                query = query.filter(Group.parent_id.is_(None))
            else:
                query = query.filter(Group.parent_id == parent_id)

            siblings = query.order_by(Group.sort_order, Group.id).all()

            # Clamp index
            new_index = max(0, min(new_index, len(siblings)))

            # Update parent if changed
            if moved.parent_id != parent_id:
                moved.parent_id = parent_id

            # Insert into position
            siblings.insert(new_index, moved)

            # Batch update sort orders
            for i, g in enumerate(siblings):
                if g.sort_order != i:
                    g.sort_order = i
                    self.session.add(g)

            if self._auto_commit:
                self.session.commit()

        except Exception as e:
            if self._auto_commit:
                self.session.rollback()
            raise RepositoryError(f"Failed to reorder group: {e}")

    def list_ordered(self) -> List[Group]:
        """Return groups in hierarchical order (depth-first traversal).

        Groups are ordered by:
        1. Hierarchy level (parents before children)
        2. sort_order among siblings
        3. id as tiebreaker
        """

        def collect_recursive(parent_id: Optional[int] = None) -> List[Group]:
            """Recursively collect groups in hierarchical order."""
            # Get children of this parent
            query = self.session.query(Group)
            if parent_id is None:
                query = query.filter(Group.parent_id.is_(None))
            else:
                query = query.filter(Group.parent_id == parent_id)

            children = query.order_by(Group.sort_order, Group.id).all()

            # Collect this level and recurse into children
            result = []
            for child in children:
                result.append(child)
                result.extend(collect_recursive(child.id))

            return result

        return collect_recursive(None)

    def sanitize_hierarchy(self):
        """Fixes invalid group parent relationships in DB.

        Walks all groups and resets parent_id to None when cycles are detected.
        """
        groups = self.list()
        if not groups:
            return

        for g in groups:
            if g.parent_id is None:
                continue

            # Check for self-parent
            if g.parent_id == g.id:
                self.update(g, parent_id=None)
                continue

            # Check for cycles
            if self.has_cycle(g.id, g.parent_id):
                self.update(g, parent_id=None)

    def get_children(self, parent_id: Optional[int]) -> List[Group]:
        """Get direct children of a group."""
        query = self.session.query(Group)
        if parent_id is None:
            query = query.filter(Group.parent_id.is_(None))
        else:
            query = query.filter(Group.parent_id == parent_id)

        return query.order_by(Group.sort_order, Group.id).all()

    def get_descendants(self, group_id: int) -> List[Group]:
        """Get all descendants of a group (recursive)."""

        def collect_descendants(gid: int) -> List[Group]:
            children = self.get_children(gid)
            result = list(children)
            for child in children:
                result.extend(collect_descendants(child.id))
            return result

        return collect_descendants(group_id)

    def has_cycle(self, group_id: int, new_parent_id: Optional[int]) -> bool:
        """Check if setting new_parent_id would create a cycle.

        Args:
            group_id: Group to check
            new_parent_id: Proposed new parent

        Returns:
            True if cycle would be created
        """
        if new_parent_id is None:
            return False

        if new_parent_id == group_id:
            return True

        # Walk up the parent chain
        current_id = new_parent_id
        visited = set()

        while current_id is not None:
            if current_id == group_id:
                return True

            if current_id in visited:
                # Already visited, infinite loop detected
                break

            visited.add(current_id)
            parent = self.get(current_id)
            current_id = parent.parent_id if parent else None

        return False
