from typing import Generic, TypeVar, Type, List, Optional, Any, Dict
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from promptforge.models.base import Base

T = TypeVar("T", bound=Base)


class RepositoryError(Exception):
    """Base exception for repository errors."""

    pass


class BaseRepository(Generic[T]):
    """Base repository with improved transaction handling and error management."""

    def __init__(self, model: Type[T], session: Session):
        self.model = model
        self.session = session
        self._auto_commit = True  # Can be disabled for batch operations

    def get(self, id: Any) -> Optional[T]:
        """Get entity by ID."""
        try:
            return self.session.get(self.model, id)
        except SQLAlchemyError as e:
            raise RepositoryError(
                f"Failed to get {self.model.__name__} with id {id}: {e}"
            )

    def get_or_fail(self, id: Any) -> T:
        """Get entity by ID or raise error if not found."""
        instance = self.get(id)
        if instance is None:
            raise RepositoryError(f"{self.model.__name__} with id {id} not found")
        return instance

    def list(self, **filters) -> List[T]:
        """List all entities, optionally filtered."""
        try:
            query = self.session.query(self.model)
            if filters:
                query = query.filter_by(**filters)
            return query.all()
        except SQLAlchemyError as e:
            raise RepositoryError(f"Failed to list {self.model.__name__}: {e}")

    def create(self, **kwargs) -> T:
        """Create new entity."""
        try:
            instance = self.model(**kwargs)
            self.session.add(instance)
            if self._auto_commit:
                self.session.commit()
                self.session.refresh(instance)
            return instance
        except SQLAlchemyError as e:
            if self._auto_commit:
                self.session.rollback()
            raise RepositoryError(f"Failed to create {self.model.__name__}: {e}")

    def update(self, instance: T, **kwargs) -> T:
        """Update existing entity."""
        try:
            for key, value in kwargs.items():
                if hasattr(instance, key):
                    setattr(instance, key, value)
            self.session.add(instance)
            if self._auto_commit:
                self.session.commit()
                self.session.refresh(instance)
            return instance
        except SQLAlchemyError as e:
            if self._auto_commit:
                self.session.rollback()
            raise RepositoryError(f"Failed to update {self.model.__name__}: {e}")

    def delete(self, instance: T) -> None:
        """Delete entity."""
        try:
            self.session.delete(instance)
            if self._auto_commit:
                self.session.commit()
        except SQLAlchemyError as e:
            if self._auto_commit:
                self.session.rollback()
            raise RepositoryError(f"Failed to delete {self.model.__name__}: {e}")

    def bulk_create(self, items: List[Dict[str, Any]]) -> List[T]:
        """Create multiple entities efficiently."""
        try:
            instances = [self.model(**item) for item in items]
            self.session.bulk_save_objects(instances, return_defaults=True)
            if self._auto_commit:
                self.session.commit()
            return instances
        except SQLAlchemyError as e:
            if self._auto_commit:
                self.session.rollback()
            raise RepositoryError(f"Failed to bulk create {self.model.__name__}: {e}")

    def exists(self, id: Any) -> bool:
        """Check if entity exists by ID."""
        return self.get(id) is not None

    def count(self, **filters) -> int:
        """Count entities, optionally filtered."""
        try:
            query = self.session.query(self.model)
            if filters:
                query = query.filter_by(**filters)
            return query.count()
        except SQLAlchemyError as e:
            raise RepositoryError(f"Failed to count {self.model.__name__}: {e}")

    def flush(self):
        """Flush pending changes without committing."""
        try:
            self.session.flush()
        except SQLAlchemyError as e:
            raise RepositoryError(f"Failed to flush session: {e}")

    def commit(self):
        """Explicitly commit transaction."""
        try:
            self.session.commit()
        except SQLAlchemyError as e:
            self.session.rollback()
            raise RepositoryError(f"Failed to commit transaction: {e}")

    def rollback(self):
        """Rollback transaction."""
        self.session.rollback()
