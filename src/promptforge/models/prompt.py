from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import String, Text, ForeignKey, Boolean, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Prompt(Base):
    __tablename__ = "prompts"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(String(500))
    content: Mapped[str] = mapped_column(Text, nullable=False)  # The prompt body

    # New Fields for Variable Metadata and Examples (JSON strings)
    arguments: Mapped[Optional[str]] = mapped_column(
        Text
    )  # JSON: { "var_name": { "default": "", "type": "text", "desc": "" } }
    examples: Mapped[Optional[str]] = mapped_column(
        Text
    )  # JSON: [ { "input": {...}, "output": "..." } ]

    group_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("groups.id", ondelete="SET NULL")
    )
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    favorite_order: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, index=True)

    # Relationships
    group: Mapped[Optional["Group"]] = relationship("Group", back_populates="prompts")
    tags: Mapped[List["Tag"]] = relationship(
        "Tag", secondary="prompt_tags", back_populates="prompts"
    )
    versions: Mapped[List["PromptVersion"]] = relationship(
        "PromptVersion", back_populates="prompt", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Prompt(title='{self.title}')>"
