from typing import List
from sqlalchemy.orm import Session
from promptforge.models import Tag
from promptforge.repository.base_repo import BaseRepository, RepositoryError


class TagRepository(BaseRepository[Tag]):
    def __init__(self, session: Session):
        super().__init__(Tag, session)

    def get_by_name(self, name: str) -> Tag | None:
        return self.session.query(Tag).filter(Tag.name == name).first()

    def list(self) -> List[Tag]:
        """List all tags."""
        return self.session.query(Tag).all()

    def list_ordered(self) -> List[Tag]:
        """List all tags ordered by sort_order."""
        return self.session.query(Tag).order_by(Tag.sort_order, Tag.name).all()

    def create(self, **kwargs) -> Tag:
        """Create a new tag with auto-incremented sort_order."""
        # Get next sort_order
        tags = self.session.query(Tag).order_by(Tag.sort_order.desc()).all()
        next_order = (tags[0].sort_order + 1) if tags else 0
        kwargs.setdefault("sort_order", next_order)
        return super().create(**kwargs)

    def reorder_tag(self, tag_id: int, new_index: int):
        """Reorder a tag with optimized batch update.

        Args:
            tag_id: ID of tag to reorder
            new_index: Zero-based target index
        """
        try:
            moved = self.get_or_fail(tag_id)

            # Get all tags except the one being moved
            tags = (
                self.session.query(Tag)
                .filter(Tag.id != tag_id)
                .order_by(Tag.sort_order, Tag.id)
                .all()
            )

            # Clamp index
            new_index = max(0, min(new_index, len(tags)))

            # Insert into position
            tags.insert(new_index, moved)

            # Batch update sort orders
            for i, t in enumerate(tags):
                if t.sort_order != i:
                    t.sort_order = i
                    self.session.add(t)

            if self._auto_commit:
                self.session.commit()

        except Exception as e:
            if self._auto_commit:
                self.session.rollback()
            raise RepositoryError(f"Failed to reorder tag: {e}")
