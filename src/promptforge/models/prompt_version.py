from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Text, ForeignKey, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base

class PromptVersion(Base):
    __tablename__ = "prompt_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    prompt_id: Mapped[int] = mapped_column(ForeignKey("prompts.id", ondelete="CASCADE"))
    version_num: Mapped[int] = mapped_column(Integer, nullable=False)
    
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Snapshot of metadata as well
    arguments: Mapped[Optional[str]] = mapped_column(Text) 
    examples: Mapped[Optional[str]] = mapped_column(Text)

    comment: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    prompt: Mapped["Prompt"] = relationship("Prompt", back_populates="versions")

    def __repr__(self):
        return f"<PromptVersion(prompt_id={self.prompt_id}, v={self.version_num})>"
