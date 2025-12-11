from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Text, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base

class Run(Base):
    __tablename__ = "runs"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    prompt_id: Mapped[Optional[int]] = mapped_column(ForeignKey("prompts.id", ondelete="SET NULL"))
    content_snapshot: Mapped[str] = mapped_column(Text) # The actual prompt sent (variables filled)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
