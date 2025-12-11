from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QSplitter,
    QApplication,
)
from PySide6.QtCore import Qt, QTimer

from promptforge.viewmodel.prompt_list_vm import PromptListViewModel
from promptforge.viewmodel.editor_vm import EditorViewModel
from promptforge.viewmodel.settings_vm import SettingsViewModel
from promptforge.viewmodel.sidebar_vm import SidebarViewModel
from promptforge.view.sidebar_refactored import SidebarWidget
from promptforge.view.prompt_list import PromptList
from promptforge.view.editor_panel import EditorPanel
from promptforge.db.session import Database


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PromptForge")
        self.resize(1200, 800)

        # Use shared scoped session for all ViewModels to ensure data consistency
        self.session = Database.get_scoped_session()

        # -- ViewModels with shared session --
        self.list_vm = PromptListViewModel(session=self.session)
        self.editor_vm = EditorViewModel(session=self.session)
        self.settings_vm = SettingsViewModel(session=self.session)
        self.sidebar_vm = SidebarViewModel(session=self.session)

        # Create central widget and layout
        # -- Central Widget --
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Creating main splitter and components
        # -- Main Content Area --
        main_splitter = QSplitter(Qt.Horizontal)
        main_splitter.setHandleWidth(1)

        # 1. Sidebar (Left Navigation) - Refactored with proper separation
        self.sidebar = SidebarWidget(self.sidebar_vm, self.list_vm, self.settings_vm)
        self.sidebar.setFixedWidth(240)
        main_splitter.addWidget(self.sidebar)

        # 2. Right Main Area (Search + Prompt List)
        self.right_main_area = QWidget()
        # right_main_area created
        right_layout = QVBoxLayout(self.right_main_area)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # 2.1 Search + Prompt List
        self.prompt_list = PromptList(self.list_vm)
        # prompt_list created
        right_layout.addWidget(self.prompt_list)

        main_splitter.addWidget(self.right_main_area)

        # 3. Editor Side Panel (Collapsible)
        self.editor = EditorPanel(self.editor_vm)
        # editor panel created
        main_splitter.addWidget(self.editor)

        # Set Initial Sizes
        main_splitter.setSizes([240, 960, 0])  # 初始隐藏编辑器
        main_splitter.setCollapsible(0, True)  # Sidebar collapsible
        main_splitter.setCollapsible(1, False)  # Main area not collapsible
        main_splitter.setCollapsible(2, True)  # Editor collapsible

        main_layout.addWidget(main_splitter)

        # Connecting signals
        # -- Connect View Interactions --
        self.sidebar.newPromptClicked.connect(self._on_new_prompt_clicked)
        self.prompt_list.promptSelected.connect(self._on_prompt_selected)
        self.sidebar.promptSelected.connect(self._on_prompt_selected)
        self.settings_vm.settingsChanged.connect(self._load_stylesheet)

        # Status Bar Update
        self.list_vm.promptsChanged.connect(self._update_status_bar)

        # Setup status bar and stylesheet
        # -- Status Bar --
        self.status_bar = self.statusBar()
        self.status_bar.showMessage("Ready")
        self.last_saved_str = "Never"

        # -- Load Style --
        self._load_stylesheet()

        # Initial status update & schedule backup
        # Initial status update
        self._update_status_bar()

        # -- Startup Tasks --
        QTimer.singleShot(1000, self.settings_vm.check_and_run_auto_backup)

    def closeEvent(self, event):
        """Clean up resources on window close."""
        Database.close_scoped_session()
        event.accept()

    def _on_prompt_selected(self, prompt_id):
        self.editor_vm.load_prompt(prompt_id)
        self.status_bar.showMessage(f"Loaded prompt ID: {prompt_id}")

        # Show editor panel when a prompt is selected
        main_splitter = self.centralWidget().findChild(QSplitter)
        if main_splitter:
            sizes = main_splitter.sizes()
            if sizes[2] == 0:  # Editor is collapsed
                total_width = sum(sizes)
                main_splitter.setSizes([240, total_width * 0.6, total_width * 0.4])

    def _update_status_bar(self):
        count = len(self.list_vm.prompts)
        self.status_bar.showMessage(
            f"Total Prompts: {count} | Last Saved: {self.last_saved_str}"
        )

    def _on_new_prompt_clicked(self, group_id):
        """Handle new prompt creation with optional group_id."""
        self.editor_vm.create_new_prompt(group_id)

        # Show editor panel
        main_splitter = self.centralWidget().findChild(QSplitter)
        if main_splitter:
            sizes = main_splitter.sizes()
            if sizes[2] == 0:  # Editor is collapsed
                total_width = sum(sizes)
                main_splitter.setSizes([240, total_width * 0.6, total_width * 0.4])

    def _load_stylesheet(self):
        # Load from assets/style.qss
        from pathlib import Path

        theme = self.settings_vm.get_setting("theme", "Dark")
        filename = "style_light.qss" if theme == "Light" else "style.qss"

        # Go up one level from 'view' to 'promptforge'
        style_path = Path(__file__).parent.parent / "assets" / filename
        if style_path.exists():
            with open(style_path, "r") as f:
                self.setStyleSheet(f.read())
        else:
            self.setStyleSheet("")
