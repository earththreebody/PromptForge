from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)
from PySide6.QtCore import Qt, Signal, QByteArray, QMimeData
from PySide6.QtGui import QDrag


class PromptCard(QFrame):
    # Signals to parent
    copyClicked = Signal(int)  # prompt_id
    favoriteClicked = Signal(int)  # prompt_id
    editClicked = Signal(int)  # prompt_id
    moreClicked = Signal(int)  # prompt_id
    deleteClicked = Signal(int)  # prompt_id

    def __init__(self, prompt):
        super().__init__()
        self.prompt_id = prompt.id
        self._drag_start_pos = None
        self._dragging = False

        self.setObjectName("PromptCard")
        # Use theme QSS instead of hardcoded dark styles

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)  # Add proper padding inside the card
        layout.setSpacing(6)

        # Header: Title + Edit Button
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)

        self.title_label = QLabel(prompt.title)
        self.title_label.setObjectName("CardTitle")
        self.title_label.setWordWrap(True)

        self.edit_btn = QPushButton("✏️")
        self.edit_btn.setFixedSize(24, 24)
        self.edit_btn.setFlat(True)
        self.edit_btn.setStyleSheet("font-size: 12px; background-color: transparent;")
        self.edit_btn.clicked.connect(lambda: self.editClicked.emit(self.prompt_id))
        self.edit_btn.setToolTip("Edit")

        header_layout.addWidget(self.title_label, 1)
        header_layout.addWidget(self.edit_btn)
        layout.addLayout(header_layout)

        # Tags (Simple joined string for now, could be badges)
        tags_str = " ".join([f"#{t.name}" for t in prompt.tags])
        self.tags_label = QLabel(tags_str)
        self.tags_label.setObjectName("CardTag")
        if not tags_str:
            self.tags_label.hide()  # Hide if no tags
        layout.addWidget(self.tags_label)

        # Content Preview - use elided text to prevent overflow
        preview = (
            prompt.content[:80] + "..." if len(prompt.content) > 80 else prompt.content
        )
        # Replace newlines with spaces for single-line preview
        preview = preview.replace("\n", " ").replace("\r", "")
        self.preview_label = QLabel(preview)
        self.preview_label.setObjectName("CardPreview")
        self.preview_label.setWordWrap(True)
        self.preview_label.setMinimumHeight(30)
        self.preview_label.setMaximumHeight(45)  # Limit height for ~2 lines
        layout.addWidget(self.preview_label)

        # Footer: Copy + Favorite + More Buttons
        footer_layout = QHBoxLayout()
        footer_layout.setContentsMargins(0, 4, 0, 0)  # Small top margin
        footer_layout.setSpacing(8)

        self.copy_btn = QPushButton("📋 Copy")
        self.copy_btn.setObjectName("SecondaryButton")
        self.copy_btn.setFixedHeight(26)
        self.copy_btn.setMinimumWidth(60)
        self.copy_btn.clicked.connect(lambda: self.copyClicked.emit(self.prompt_id))

        self.fav_btn = QPushButton("★" if prompt.is_favorite else "☆")
        self.fav_btn.setFixedSize(32, 32)
        self.fav_btn.setFlat(True)
        self.fav_btn.setStyleSheet(
            f"color: {'#FFD700' if prompt.is_favorite else '#888888'}; font-size: 20px; background-color: transparent; padding: 0px;"
        )
        self.fav_btn.clicked.connect(lambda: self.favoriteClicked.emit(self.prompt_id))
        self.fav_btn.setToolTip("Favorite")

        self.more_btn = QPushButton("⋯")
        self.more_btn.setFixedSize(32, 32)
        self.more_btn.setFlat(True)
        self.more_btn.setStyleSheet(
            "color: #CCCCCC; font-size: 24px; background-color: transparent; padding: 0px; font-weight: bold;"
        )
        self.more_btn.clicked.connect(lambda: self.moreClicked.emit(self.prompt_id))
        self.more_btn.setToolTip("More")

        footer_layout.addWidget(self.copy_btn)
        footer_layout.addStretch()
        footer_layout.addWidget(self.fav_btn)
        footer_layout.addWidget(self.more_btn)
        layout.addLayout(footer_layout)

        # Make the entire card clickable to select/edit
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)

    def _start_drag(self):
        """Start a drag operation for this prompt card."""
        mime = QMimeData()
        mime.setData(
            "application/x-prompt-id",
            QByteArray(str(self.prompt_id).encode("utf-8")),
        )
        drag = QDrag(self)
        drag.setMimeData(mime)
        self._dragging = True
        drag.exec(Qt.MoveAction | Qt.CopyAction)
        self._dragging = False

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and self._drag_start_pos:
            if (
                event.pos() - self._drag_start_pos
            ).manhattanLength() >= QApplication.startDragDistance():
                self._start_drag()
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        # Treat as click only if we were not dragging
        if event.button() == Qt.LeftButton and not self._dragging:
            self.editClicked.emit(self.prompt_id)
        super().mouseReleaseEvent(event)

    def update_data(self, prompt):
        self.title_label.setText(prompt.title)
        preview = (
            prompt.content[:80] + "..." if len(prompt.content) > 80 else prompt.content
        )
        # Replace newlines with spaces for single-line preview
        preview = preview.replace("\n", " ").replace("\r", "")
        self.preview_label.setText(preview)

        tags_str = " ".join([f"#{t.name}" for t in prompt.tags])
        self.tags_label.setText(tags_str)
        if tags_str:
            self.tags_label.show()
        else:
            self.tags_label.hide()

        self.fav_btn.setText("★" if prompt.is_favorite else "☆")
        self.fav_btn.setStyleSheet(
            f"color: {'#FFD700' if prompt.is_favorite else '#888888'}; font-size: 20px; background-color: transparent; padding: 0px;"
        )
