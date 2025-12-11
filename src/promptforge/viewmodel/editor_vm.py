import re
from datetime import datetime, timezone
from typing import List, Dict, Optional, Set
from PySide6.QtCore import Signal, Slot
from promptforge.viewmodel.base_vm import BaseViewModel
from promptforge.viewmodel.event_bus import AppEvent
from promptforge.models import Prompt, Tag, PromptVersion, Run
from promptforge.repository.prompt_repo import PromptRepository
from promptforge.repository.tag_repo import TagRepository
from promptforge.db.session import Database


class EditorViewModel(BaseViewModel):
    # Signals
    promptLoaded = Signal()
    saved = Signal()
    contentChanged = Signal()
    variablesDetected = Signal(list)  # list of variable names

    def __init__(self, session=None):
        super().__init__()
        self._session = session if session else Database.get_session()
        self._prompt_repo = PromptRepository(self._session)
        self._tag_repo = TagRepository(self._session)

        self._current_prompt: Optional[Prompt] = None

        # Form State
        self._title = ""
        self._content = ""
        self._description = ""
        self._tags: List[str] = []  # tag names
        self._group_id = None  # For new prompts

        self._detected_variables: Set[str] = set()
        self._is_dirty = False

    # --- Properties ---

    @property
    def current_prompt(self):
        return self._current_prompt

    @property
    def title(self):
        return self._title

    @property
    def content(self):
        return self._content

    @property
    def description(self):
        return self._description

    @property
    def tags(self):
        return self._tags

    @property
    def is_dirty(self):
        return self._is_dirty

    @property
    def versions(self) -> List[Dict]:
        """Return list of versions for current prompt."""
        if not self._current_prompt:
            return []
        # Return simplified dicts for UI
        # Sort by version_num desc
        sorted_versions = sorted(
            self._current_prompt.versions, key=lambda v: v.version_num, reverse=True
        )
        return [
            {
                "version_num": v.version_num,
                "created_at": v.created_at,
                "content": v.content,
                "comment": v.comment,
            }
            for v in sorted_versions
        ]

    # --- Actions ---

    @Slot(int)
    def restore_version(self, version_num: int):
        """Restore content from a specific version number."""
        if not self._current_prompt:
            return

        target = next(
            (v for v in self._current_prompt.versions if v.version_num == version_num),
            None,
        )
        if target:
            self.update_content(target.content)
            # We treat this as a change, user must click save to commit it as a NEW version or overwrite.

    @Slot(int)
    def load_prompt(self, prompt_id: int):
        self._current_prompt = self._prompt_repo.get(prompt_id)
        if self._current_prompt:
            self._title = self._current_prompt.title
            self._content = self._current_prompt.content
            self._description = self._current_prompt.description or ""
            self._tags = [t.name for t in self._current_prompt.tags]

            self._parse_variables()
            self._is_dirty = False
            self.promptLoaded.emit()

    @Slot(int)
    def create_new_prompt(self, group_id=None):
        self._current_prompt = None
        self._title = ""
        self._content = ""
        self._description = ""
        self._tags = []  # tag names
        self._group_id = group_id  # Store for later use when saving

        self._detected_variables = set()
        self._is_dirty = False
        self.promptLoaded.emit()

    @Slot()
    def save_as_new(self):
        """Save current content as a new prompt (Save As) with improved transaction handling."""
        if not self._title or not self._title.strip():
            print("Error: Title is empty, cannot save as new.")
            return

        try:
            # Disable auto-commit
            self._prompt_repo._auto_commit = False
            self._tag_repo._auto_commit = False

            # Generate new title
            new_title = f"{self._title.strip()} (Copy)"

            # Get or create tags
            tag_objects = []
            for t_name in self._tags:
                if not t_name.strip():
                    continue
                tag = self._tag_repo.get_by_name(t_name)
                if not tag:
                    tag = self._tag_repo.create(name=t_name)
                tag_objects.append(tag)

            # Create new prompt
            new_prompt = self._prompt_repo.create(
                title=new_title,
                content=self._content,
                description=self._description.strip() if self._description else "",
                group_id=self._group_id,
            )
            new_prompt.tags = tag_objects
            self._session.flush()

            # Create initial version
            initial_version = PromptVersion(
                prompt_id=new_prompt.id,
                version_num=1,
                content=self._content,
                comment="Copy from original",
            )
            self._session.add(initial_version)

            # Commit changes
            self._session.commit()

            # Update state to new prompt
            self._current_prompt = new_prompt
            self._title = new_title
            self._is_dirty = False

            self.saved.emit()
            self.promptLoaded.emit()

        except Exception as e:
            self._session.rollback()
            print(f"Error saving as new prompt: {e}")

        finally:
            # Re-enable auto-commit
            self._prompt_repo._auto_commit = True
            self._tag_repo._auto_commit = True

    @Slot()
    def delete_current_prompt(self):
        """Delete the currently loaded prompt."""
        if self._current_prompt:
            self._prompt_repo.delete(self._current_prompt)
            self.create_new_prompt()  # Reset to blank
            self.saved.emit()  # Trigger list refresh

    @Slot(str)
    def update_content(self, new_content: str):
        if self._content != new_content:
            self._content = new_content
            self._is_dirty = True
            self._parse_variables()
            self.contentChanged.emit()

    @Slot(str)
    def update_title(self, new_title: str):
        if self._title != new_title:
            self._title = new_title
            self._is_dirty = True

    @Slot(str)
    def add_tag(self, tag_name: str):
        if tag_name not in self._tags:
            self._tags.append(tag_name)
            self._is_dirty = True

    @Slot(str)
    def remove_tag(self, tag_name: str):
        if tag_name in self._tags:
            self._tags.remove(tag_name)
            self._is_dirty = True

    @Slot()
    def save(self):
        """Save current prompt with improved transaction management."""
        # Validation
        if not self._title or not self._title.strip():
            print("Error: Title is empty, cannot save.")
            return

        try:
            # Disable auto-commit for batch operations
            self._prompt_repo._auto_commit = False
            self._tag_repo._auto_commit = False

            # Get or create tags
            tag_objects = []
            for t_name in self._tags:
                if not t_name.strip():
                    continue
                tag = self._tag_repo.get_by_name(t_name)
                if not tag:
                    tag = self._tag_repo.create(name=t_name)
                tag_objects.append(tag)

            if self._current_prompt:
                # Update existing prompt
                self._update_existing_prompt(tag_objects)
            else:
                # Create new prompt
                self._create_new_prompt(tag_objects)

            # Commit all changes
            self._session.commit()

            self._is_dirty = False
            self.saved.emit()

            # Emit EventBus event
            if self._current_prompt:
                self.event_bus.emit_event(AppEvent.PROMPT_UPDATED, self._current_prompt)
            else:
                # This case should be handled in _create_new_prompt where we have the new object
                pass

        except Exception as e:
            self._session.rollback()
            print(f"Error saving prompt: {e}")

        finally:
            # Re-enable auto-commit
            self._prompt_repo._auto_commit = True
            self._tag_repo._auto_commit = True

    def _update_existing_prompt(self, tag_objects):
        """Update existing prompt and create version snapshot."""
        # Update prompt fields
        self._current_prompt.title = self._title.strip()
        self._current_prompt.content = self._content
        self._current_prompt.description = (
            self._description.strip() if self._description else ""
        )
        self._current_prompt.tags = tag_objects

        self._session.add(self._current_prompt)
        self._session.flush()

        # Create version snapshot (only if content changed from last version)
        should_create_version = True
        if self._current_prompt.versions:
            last_version = max(
                self._current_prompt.versions, key=lambda v: v.version_num
            )
            if last_version.content == self._content:
                should_create_version = False

        if should_create_version:
            last_version_num = 0
            if self._current_prompt.versions:
                last_version_num = max(
                    v.version_num for v in self._current_prompt.versions
                )

            new_version = PromptVersion(
                prompt_id=self._current_prompt.id,
                version_num=last_version_num + 1,
                content=self._content,
                comment="",  # Could add comment support later
            )
            self._session.add(new_version)

    def _create_new_prompt(self, tag_objects):
        """Create new prompt with initial version."""
        new_prompt = self._prompt_repo.create(
            title=self._title.strip(),
            content=self._content,
            description=self._description.strip() if self._description else "",
            group_id=self._group_id,
        )
        new_prompt.tags = tag_objects
        self._session.flush()

        # Create initial version
        initial_version = PromptVersion(
            prompt_id=new_prompt.id,
            version_num=1,
            content=self._content,
            comment="Initial version",
        )
        self._session.add(initial_version)

        # Update internal state
        self._current_prompt = new_prompt
        self._group_id = None

        self.event_bus.emit_event(AppEvent.PROMPT_CREATED, new_prompt)

    def _parse_variables(self):
        # Regex to find {{variable_name}}
        # Allows alphanumeric and underscores.
        pattern = r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}"
        matches = re.findall(pattern, self._content)
        unique_vars = sorted(list(set(matches)))

        if set(unique_vars) != self._detected_variables:
            self._detected_variables = set(unique_vars)
            self.variablesDetected.emit(unique_vars)

    def generate_final_content(self, values: Dict[str, str]) -> str:
        """
        Replaces variables in content with provided values.
        Records a Run entry and updates last_used_at.
        """
        result = self._content
        for var, val in values.items():
            # Replace {{ var }} with flexibility on whitespace
            pattern = r"\{\{\s*" + re.escape(var) + r"\s*\}\}"
            result = re.sub(pattern, val, result)

        # Record Run
        if self._current_prompt:
            run = Run(prompt_id=self._current_prompt.id, content_snapshot=result)
            self._session.add(run)

            # Update last_used_at
            self._current_prompt.last_used_at = datetime.now(timezone.utc)

            self._session.commit()

        return result
