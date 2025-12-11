from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
from promptforge.models import Prompt, Tag
from promptforge.repository.base_repo import BaseRepository, RepositoryError


class PromptRepository(BaseRepository[Prompt]):
    def __init__(self, session: Session):
        super().__init__(Prompt, session)

    def create(self, **kwargs) -> Prompt:
        # Determine group-specific next sort_order
        group_id = kwargs.get("group_id")
        if group_id is None:
            siblings = (
                self.session.query(Prompt)
                .filter(Prompt.group_id == None)
                .order_by(Prompt.sort_order.desc())
                .all()
            )
        else:
            siblings = (
                self.session.query(Prompt)
                .filter(Prompt.group_id == group_id)
                .order_by(Prompt.sort_order.desc())
                .all()
            )
        next_order = (siblings[0].sort_order + 1) if siblings else 0
        kwargs["sort_order"] = next_order
        # Favorite order when is_favorite is set
        if kwargs.get("is_favorite"):
            favs = (
                self.session.query(Prompt)
                .filter(Prompt.is_favorite == True)
                .order_by(Prompt.favorite_order.desc())
                .all()
            )
            next_fav_order = (favs[0].favorite_order + 1) if favs else 0
            kwargs["favorite_order"] = next_fav_order
        return super().create(**kwargs)

    def search(self, query: str) -> List[Prompt]:
        """
        Search prompts by title, content, or tag name.
        """
        search_term = f"%{query}%"
        return (
            self.session.query(Prompt)
            .outerjoin(Prompt.tags)
            .filter(
                or_(
                    Prompt.title.ilike(search_term),
                    Prompt.content.ilike(search_term),
                    Tag.name.ilike(search_term),
                )
            )
            .distinct()
            .all()
        )

    def list_ordered(self) -> List[Prompt]:
        """Return prompts ordered by group_id, then sort_order, then title."""
        return (
            self.session.query(Prompt)
            .order_by(Prompt.group_id, Prompt.sort_order, Prompt.title)
            .all()
        )

    def list_favorites_ordered(self) -> List[Prompt]:
        return (
            self.session.query(Prompt)
            .filter(Prompt.is_favorite == True)
            .order_by(Prompt.favorite_order, Prompt.title)
            .all()
        )

    def reorder_prompt(self, prompt_id: int, group_id: Optional[int], new_index: int):
        """Reorder prompt within a group with optimized batch update.

        Args:
            prompt_id: ID of prompt to reorder
            group_id: Target group ID (None for ungrouped)
            new_index: Zero-based target index
        """
        try:
            # Get prompt being moved
            moved = self.get_or_fail(prompt_id)

            # Get all prompts in target group (excluding the moved one)
            query = self.session.query(Prompt).filter(Prompt.id != prompt_id)
            if group_id is None:
                query = query.filter(Prompt.group_id.is_(None))
            else:
                query = query.filter(Prompt.group_id == group_id)

            prompts = query.order_by(Prompt.sort_order, Prompt.id).all()

            # Clamp index to valid range
            new_index = max(0, min(new_index, len(prompts)))

            # Update group_id if changed
            if moved.group_id != group_id:
                moved.group_id = group_id

            # Insert into position
            prompts.insert(new_index, moved)

            # Batch update sort orders
            for i, p in enumerate(prompts):
                if p.sort_order != i:
                    p.sort_order = i
                    self.session.add(p)

            if self._auto_commit:
                self.session.commit()

        except Exception as e:
            if self._auto_commit:
                self.session.rollback()
            raise RepositoryError(f"Failed to reorder prompt: {e}")

    def reorder_favorite(self, prompt_id: int, new_index: int):
        """Reorder prompt in favorites list with optimized update.

        Args:
            prompt_id: ID of prompt to reorder
            new_index: Zero-based target index in favorites
        """
        try:
            moved = self.get_or_fail(prompt_id)

            # Ensure prompt is marked as favorite
            if not moved.is_favorite:
                moved.is_favorite = True
                moved.favorite_order = 0
                self.session.add(moved)
                if self._auto_commit:
                    self.session.flush()

            # Get all favorites except the one being moved
            favorites = (
                self.session.query(Prompt)
                .filter(Prompt.is_favorite == True, Prompt.id != prompt_id)
                .order_by(Prompt.favorite_order, Prompt.id)
                .all()
            )

            # Clamp index
            new_index = max(0, min(new_index, len(favorites)))

            # Insert into position
            favorites.insert(new_index, moved)

            # Batch update favorite orders
            for i, p in enumerate(favorites):
                if p.favorite_order != i:
                    p.favorite_order = i
                    self.session.add(p)

            if self._auto_commit:
                self.session.commit()

        except Exception as e:
            if self._auto_commit:
                self.session.rollback()
            raise RepositoryError(f"Failed to reorder favorite: {e}")
