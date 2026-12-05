"""Entry point for the Distributed Computing Benchmark application."""
import sys
from PySide6.QtWidgets import QApplication

from gui.main_window import MainWindow
from gui.theme import apply_theme


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Distributed Computing Benchmark")
    app.setOrganizationName("DistroProject")
    
    # Apply forced light theme (Fusion + palette + QSS)
    apply_theme(app)
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()