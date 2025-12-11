"""Event bus for application-wide event coordination."""

from typing import Dict, List, Callable, Any
from PySide6.QtCore import QObject, Signal
from enum import Enum, auto


class AppEvent(Enum):
    """Application-wide event types."""

    # Data events
    PROMPT_CREATED = auto()
    PROMPT_UPDATED = auto()
    PROMPT_DELETED = auto()
    GROUP_CREATED = auto()
    GROUP_UPDATED = auto()
    GROUP_DELETED = auto()
    TAG_CREATED = auto()
    TAG_UPDATED = auto()
    TAG_DELETED = auto()

    # UI events
    PROMPT_SELECTED = auto()
    GROUP_SELECTED = auto()
    TAG_SELECTED = auto()
    FILTER_CHANGED = auto()

    # System events
    SETTINGS_CHANGED = auto()
    BACKUP_COMPLETED = auto()
    ERROR_OCCURRED = auto()


class EventBus(QObject):
    """Central event bus for coordinating application events.

    Provides a decoupled way for components to communicate without
    direct dependencies. Uses Qt signals for thread-safe event delivery.
    """

    # Define signals for each event type
    prompt_created = Signal(object)  # Prompt
    prompt_updated = Signal(object)  # Prompt
    prompt_deleted = Signal(int)  # prompt_id

    group_created = Signal(object)  # Group
    group_updated = Signal(object)  # Group
    group_deleted = Signal(int)  # group_id

    tag_created = Signal(object)  # Tag
    tag_updated = Signal(object)  # Tag
    tag_deleted = Signal(str)  # tag_name

    prompt_selected = Signal(int)  # prompt_id
    group_selected = Signal(int)  # group_id
    tag_selected = Signal(str)  # tag_name
    filter_changed = Signal()

    settings_changed = Signal(dict)  # settings dict
    backup_completed = Signal(str)  # backup_path
    error_occurred = Signal(str, str)  # error_type, message

    _instance = None

    def __new__(cls):
        """Singleton pattern for global event bus."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, "_initialized"):
            super().__init__()
            self._initialized = True
            self._event_map = self._build_event_map()

    def _build_event_map(self) -> Dict[AppEvent, Signal]:
        """Map event types to their corresponding signals."""
        return {
            AppEvent.PROMPT_CREATED: self.prompt_created,
            AppEvent.PROMPT_UPDATED: self.prompt_updated,
            AppEvent.PROMPT_DELETED: self.prompt_deleted,
            AppEvent.GROUP_CREATED: self.group_created,
            AppEvent.GROUP_UPDATED: self.group_updated,
            AppEvent.GROUP_DELETED: self.group_deleted,
            AppEvent.TAG_CREATED: self.tag_created,
            AppEvent.TAG_UPDATED: self.tag_updated,
            AppEvent.TAG_DELETED: self.tag_deleted,
            AppEvent.PROMPT_SELECTED: self.prompt_selected,
            AppEvent.GROUP_SELECTED: self.group_selected,
            AppEvent.TAG_SELECTED: self.tag_selected,
            AppEvent.FILTER_CHANGED: self.filter_changed,
            AppEvent.SETTINGS_CHANGED: self.settings_changed,
            AppEvent.BACKUP_COMPLETED: self.backup_completed,
            AppEvent.ERROR_OCCURRED: self.error_occurred,
        }

    def emit_event(self, event: AppEvent, *args, **kwargs):
        """Emit an event with optional data.

        Args:
            event: The event type to emit
            *args: Positional arguments to pass to signal
            **kwargs: Keyword arguments (not used for Qt signals but kept for flexibility)
        """
        signal = self._event_map.get(event)
        if signal:
            signal.emit(*args)
        else:
            print(f"Warning: Unknown event type: {event}")

    def subscribe(self, event: AppEvent, callback: Callable):
        """Subscribe to an event.

        Args:
            event: The event type to subscribe to
            callback: Function to call when event is emitted
        """
        signal = self._event_map.get(event)
        if signal:
            signal.connect(callback)
        else:
            print(f"Warning: Unknown event type: {event}")

    def unsubscribe(self, event: AppEvent, callback: Callable):
        """Unsubscribe from an event.

        Args:
            event: The event type to unsubscribe from
            callback: Function to disconnect
        """
        signal = self._event_map.get(event)
        if signal:
            try:
                signal.disconnect(callback)
            except TypeError:
                # Signal wasn't connected
                pass
        else:
            print(f"Warning: Unknown event type: {event}")


# Global event bus instance
event_bus = EventBus()
