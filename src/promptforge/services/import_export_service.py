import json
import shutil
from pathlib import Path
from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session
from promptforge.models import Prompt, Group, Tag, PromptVersion
from promptforge.schemas.export_import import ExportData, GroupSchema, PromptSchema, TagSchema, PromptVersionSchema
from promptforge.repository.prompt_repo import PromptRepository
from promptforge.repository.group_repo import GroupRepository
from promptforge.repository.tag_repo import TagRepository

class ImportExportService:
    def __init__(self, session: Session):
        self.session = session
        self.prompt_repo = PromptRepository(session)
        self.group_repo = GroupRepository(session)
        self.tag_repo = TagRepository(session)

    def export_to_json(self, file_path: str | Path):
        """Export the entire database to a JSON file."""
        data = self._build_export_data()
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(data.model_dump_json(indent=2))

    def _build_export_data(self) -> ExportData:
        # Fetch all tags
        all_tags = [TagSchema(name=t.name, color=t.color) for t in self.tag_repo.list()]
        
        # Fetch root groups (recursive build)
        root_groups = self.session.query(Group).filter(Group.parent_id == None).all()
        group_schemas = [self._group_to_schema(g) for g in root_groups]

        # Fetch ungrouped prompts
        ungrouped = self.session.query(Prompt).filter(Prompt.group_id == None).all()
        prompt_schemas = [self._prompt_to_schema(p) for p in ungrouped]

        return ExportData(
            groups=group_schemas,
            ungrouped_prompts=prompt_schemas,
            all_tags=all_tags
        )

    def _group_to_schema(self, group: Group) -> GroupSchema:
        return GroupSchema(
            name=group.name,
            description=group.description,
            prompts=[self._prompt_to_schema(p) for p in group.prompts],
            subgroups=[self._group_to_schema(sg) for sg in group.children]
        )

    def _prompt_to_schema(self, prompt: Prompt) -> PromptSchema:
        return PromptSchema(
            title=prompt.title,
            content=prompt.content,
            description=prompt.description,
            is_favorite=prompt.is_favorite,
            tags=[t.name for t in prompt.tags],
            versions=[
                PromptVersionSchema(
                    version_num=v.version_num,
                    content=v.content,
                    comment=v.comment,
                    created_at=v.created_at
                ) for v in prompt.versions
            ],
            created_at=prompt.created_at,
            updated_at=prompt.updated_at
        )

    def import_from_json(self, file_path: str | Path):
        """Import data from a JSON file. 
        Strategy: 
        - Merge tags (if exists, skip)
        - Merge Groups (by name at same level)
        - Import Prompts (if title exists in same group, maybe skip or rename? Let's just create new for now to avoid accidental overwrites, or maybe update if identical.
        Decided Strategy: 'Smart Merge'
        - Tags: Get or Create
        - Groups: Get or Create by path
        - Prompts: Create always (maybe append (Imported) to title if conflict?) -> For simplicity V1, just create.
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            raw_data = json.load(f)
            
        data = ExportData.model_validate(raw_data)
        
        # 1. Import Tags
        for tag_schema in data.all_tags:
            self._get_or_create_tag(tag_schema.name, tag_schema.color)
            
        # 2. Import Root Groups
        for group_schema in data.groups:
            self._import_group(group_schema, parent_id=None)
            
        # 3. Import Ungrouped Prompts
        for prompt_schema in data.ungrouped_prompts:
            self._create_prompt_from_schema(prompt_schema, group_id=None)
            
        self.session.commit()

    def _get_or_create_tag(self, name: str, color: Optional[str] = None) -> Tag:
        tag = self.tag_repo.get_by_name(name)
        if not tag:
            tag = self.tag_repo.create(name=name, color=color)
        return tag

    def _import_group(self, group_schema: GroupSchema, parent_id: Optional[int]):
        # Check if group exists under this parent
        existing_group = self.session.query(Group).filter(
            Group.name == group_schema.name,
            Group.parent_id == parent_id
        ).first()

        if existing_group:
            group_id = existing_group.id
        else:
            new_group = self.group_repo.create(
                name=group_schema.name,
                description=group_schema.description,
                parent_id=parent_id
            )
            group_id = new_group.id

        # Import prompts in this group
        for p in group_schema.prompts:
            self._create_prompt_from_schema(p, group_id=group_id)

        # Recurse for subgroups
        for sg in group_schema.subgroups:
            self._import_group(sg, parent_id=group_id)

    def _create_prompt_from_schema(self, schema: PromptSchema, group_id: Optional[int]):
        # Create Prompt
        prompt = self.prompt_repo.create(
            title=schema.title,
            content=schema.content,
            description=schema.description,
            is_favorite=schema.is_favorite,
            group_id=group_id,
            # Handle timestamps if we want to preserve them, might need to manually set after init because default is now()
        )
        # Manually set timestamps if provided
        if schema.created_at:
            prompt.created_at = schema.created_at
        if schema.updated_at:
            prompt.updated_at = schema.updated_at

        # Link Tags
        for tag_name in schema.tags:
            tag = self._get_or_create_tag(tag_name)
            if tag not in prompt.tags:
                prompt.tags.append(tag)

        # Create Versions
        for v_schema in schema.versions:
            # Check duplication? 
            # Simply add them
            version = PromptVersion(
                prompt_id=prompt.id,
                version_num=v_schema.version_num,
                content=v_schema.content,
                comment=v_schema.comment,
                created_at=v_schema.created_at
            )
            self.session.add(version)
        
        self.session.flush() # Ensure IDs generated
