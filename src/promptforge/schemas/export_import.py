from datetime import datetime, timezone
from typing import List, Optional
from pydantic import BaseModel, Field

class TagSchema(BaseModel):
    name: str
    color: Optional[str] = None

class PromptVersionSchema(BaseModel):
    version_num: int
    content: str
    comment: Optional[str] = None
    created_at: datetime

class PromptSchema(BaseModel):
    title: str
    content: str
    description: Optional[str] = None
    is_favorite: bool = False
    tags: List[str] = []
    versions: List[PromptVersionSchema] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

class GroupSchema(BaseModel):
    name: str
    description: Optional[str] = None
    prompts: List[PromptSchema] = []
    subgroups: List["GroupSchema"] = []

class ExportData(BaseModel):
    version: str = "1.0"
    exported_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    groups: List[GroupSchema] = []
    ungrouped_prompts: List[PromptSchema] = []
    all_tags: List[TagSchema] = []