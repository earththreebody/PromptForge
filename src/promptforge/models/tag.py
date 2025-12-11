from typing import List, Optional
from sqlalchemy import String, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    color: Mapped[Optional[str]] = mapped_column(String(7))  # Hex code like #FFFFFF
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    prompts: Mapped[List["Prompt"]] = relationship(
        "Prompt", secondary="prompt_tags", back_populates="tags"
    )

    def __repr__(self):
        return f"<Tag(name='{self.name}')>"


class PromptTag(Base):
    __tablename__ = "prompt_tags"

    prompt_id: Mapped[int] = mapped_column(
        ForeignKey("prompts.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[int] = mapped_column(
        ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True
    )
