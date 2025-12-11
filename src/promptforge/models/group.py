from typing import List, Optional
from sqlalchemy import String, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255))
    parent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE")
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    # Relationships
    children: Mapped[List["Group"]] = relationship(
        "Group", back_populates="parent", cascade="all, delete-orphan"
    )
    parent: Mapped[Optional["Group"]] = relationship(
        "Group", back_populates="children", remote_side=[id]
    )
    prompts: Mapped[List["Prompt"]] = relationship("Prompt", back_populates="group")

    def __repr__(self):
        return f"<Group(name='{self.name}')>"
