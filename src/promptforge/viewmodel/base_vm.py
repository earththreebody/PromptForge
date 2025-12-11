from PySide6.QtCore import QObject
from promptforge.viewmodel.event_bus import EventBus


class BaseViewModel(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.event_bus = EventBus()
