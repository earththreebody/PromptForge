from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QPushButton, QLineEdit
)
from PySide6.QtCore import Qt, Signal

class TagChip(QWidget):
    removed = Signal(str)

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.text = text
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(4)
        
        # Style
        self.setObjectName("TagChip")
        self.setStyleSheet("""
            #TagChip {
                background-color: #0E639C;
                border-radius: 3px;
            }
            QLabel { color: white; font-weight: bold; font-size: 11px; background: transparent; }
            QPushButton { border: none; color: #EEE; font-weight: bold; padding: 0px; background: transparent; }
            QPushButton:hover { color: #FFCCCC; }
        """)
        
        lbl = QLabel(text)
        layout.addWidget(lbl)
        
        btn_close = QPushButton("×")
        btn_close.setFixedSize(12, 12)
        btn_close.clicked.connect(lambda: self.removed.emit(self.text))
        layout.addWidget(btn_close)

class TagEditorWidget(QWidget):
    tagsChanged = Signal(list) # emits list of strings

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tags = []
        
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(5)
        self.layout.setAlignment(Qt.AlignLeft)
        
        # Container for chips
        self.chips_container = QWidget()
        self.chips_layout = QHBoxLayout(self.chips_container)
        self.chips_layout.setContentsMargins(0, 0, 0, 0)
        self.chips_layout.setSpacing(5)
        self.layout.addWidget(self.chips_container)
        
        # Input
        self.input = QLineEdit()
        self.input.setPlaceholderText("+ Tag (Enter)")
        self.input.setFixedWidth(100)
        self.input.setStyleSheet("border: 1px dashed #555; background: transparent; padding: 2px;")
        self.input.returnPressed.connect(self._add_tag_from_input)
        self.layout.addWidget(self.input)
        
        self.layout.addStretch()

    def set_tags(self, tags: list[str]):
        self.tags = list(tags) # copy
        self._refresh_chips()

    def _refresh_chips(self):
        # Clear old chips
        while self.chips_layout.count():
            item = self.chips_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        for t in self.tags:
            chip = TagChip(t)
            chip.removed.connect(self._remove_tag)
            self.chips_layout.addWidget(chip)

    def _add_tag_from_input(self):
        text = self.input.text().strip()
        if text and text not in self.tags:
            self.tags.append(text)
            self._refresh_chips()
            self.tagsChanged.emit(self.tags)
        self.input.clear()

    def _remove_tag(self, text):
        if text in self.tags:
            self.tags.remove(text)
            self._refresh_chips()
            self.tagsChanged.emit(self.tags)
