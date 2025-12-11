from typing import List, Optional
from PySide6.QtCore import Signal, Slot
from promptforge.viewmodel.base_vm import BaseViewModel
from promptforge.viewmodel.event_bus import AppEvent
from promptforge.models import Template
from promptforge.repository.template_repo import TemplateRepository
from promptforge.services.template_service import TemplateService
from promptforge.db.session import Database


class TemplateViewModel(BaseViewModel):
    """ViewModel for Template management."""

    # Signals
    templates_changed = Signal()
    template_selected = Signal(str)  # Emits content
    error_occurred = Signal(str)

    def __init__(self, session=None):
        super().__init__()
        self._session = session if session else Database.get_session()
        self._repo = TemplateRepository(self._session)
        self._service = TemplateService(self._repo)

        self._templates: List[Template] = []
        self._current_template: Optional[Template] = None

        # Connect to EventBus
        # Assuming we might add template events later, for now we manage local state
        # If other components modify templates, we should listen to events here.

        self.refresh_templates()

    @property
    def templates(self) -> List[Template]:
        return self._templates

    @property
    def current_template(self) -> Optional[Template]:
        return self._current_template

    @Slot()
    def refresh_templates(self):
        """Refresh template list from database."""
        try:
            self._session.expire_all()
            # Previously we ensured built-in templates exist; this is removed so templates are user-managed.

            self._templates = self._repo.list()
            self.templates_changed.emit()
        except Exception as e:
            self.error_occurred.emit(f"Failed to refresh templates: {e}")

    def _ensure_builtin_templates(self):
        """Check and initialize built-in templates if missing."""
        # This logic was partly in Service, moving initialization trigger here or App startup
        # For now, we delegate to service to get default data if needed,
        # but we should persist them if they don't exist.
        # Deprecated: builtin templates initialization removed
        return

    @Slot(str, str, str)
    def create_template(self, name: str, content: str, description: str = ""):
        try:
            if self._repo.get_by_name(name):
                self.error_occurred.emit(f"Template '{name}' already exists.")
                return

            template = self._repo.create(
                name=name, content=content, description=description, is_built_in=False
            )
            self._session.commit()
            self.refresh_templates()
        except Exception as e:
            self._session.rollback()
            self.error_occurred.emit(f"Failed to create template: {e}")

    @Slot(int, str, str, str)
    def update_template(
        self, template_id: int, name: str, content: str, description: str = ""
    ):
        try:
            template = self._repo.get(template_id)
            if not template:
                self.error_occurred.emit("Template not found.")
                return

            # No built-in protection, allow updates for all templates

            # Check name uniqueness if changed
            if template.name != name and self._repo.get_by_name(name):
                self.error_occurred.emit(f"Template '{name}' already exists.")
                return

            template.name = name
            template.content = content
            template.description = description
            self._session.commit()
            self.refresh_templates()
        except Exception as e:
            self._session.rollback()
            self.error_occurred.emit(f"Failed to update template: {e}")

    @Slot(int)
    def delete_template(self, template_id: int):
        try:
            # Delegate deletion to service with optional force flag
            deleted = self._service.delete_template(template_id)
            if not deleted:
                self.error_occurred.emit(
                    "Failed to delete template: could be built-in or non-existent."
                )
                return
            # Commit and refresh
            self._session.commit()
            self.refresh_templates()
        except Exception as e:
            self._session.rollback()
            self.error_occurred.emit(f"Failed to delete template: {e}")

    @Slot(int)
    def select_template(self, template_id: int):
        self._current_template = self._repo.get(template_id)

    def extract_variables(self, content: str):
        """Expose service variable extraction via view model."""
        return self._service.extract_variables(content)

    def render_template(self, content: str, values: dict):
        """Expose service render via view model."""
        return self._service.render(content, values)
