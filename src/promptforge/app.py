import sys
from PySide6.QtWidgets import QApplication
from promptforge.view.main_window import MainWindow
from promptforge.db.session import Database


def main():
    # 1. Initialize DB
    Database.initialize()

    # 2. Setup Application
    app = QApplication(sys.argv)

    # 3. Create Main Window
    window = MainWindow()
    window.show()

    # 4. Run Loop
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
