"""
Main Window - Distributed Computing Benchmark Application
Coordinates all three screens and experiment execution.
"""
import sys
from typing import List, Dict, Any

from PySide6.QtWidgets import (
    QMainWindow, QStackedWidget, QMenuBar, QStatusBar,
    QMessageBox, QDialog, QVBoxLayout, QLabel, QPushButton
)
from PySide6.QtCore import Qt, Slot, QTimer
from PySide6.QtGui import QAction, QIcon

from gui.screen_config import ConfigScreen
from gui.screen_monitor import MonitorScreen
from gui.screen_results import ResultsScreen
from gui.workers import ExperimentRunner


class AboutDialog(QDialog):
    """About dialog."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About")
        self.setFixedSize(400, 300)
        
        layout = QVBoxLayout(self)
        
        title = QLabel("Distributed Computing Benchmark")
        title.setAlignment(Qt.AlignCenter)
        title.setFont(QFont(title.font().family(), 16))
        layout.addWidget(title)
        
        info = QLabel("""
K-Means Clustering & Monte Carlo Simulation

Execution Modes:
• Sequential (baseline)
• Multi-core (multiprocessing)
• Distributed (Dask)

Features:
• Live monitoring with system metrics
• Fault tolerance demonstration
• Performance charts & comparison
• CSV/JSON/PDF export

Built with Python, PySide6, NumPy, Dask, Matplotlib
        """)
        info.setAlignment(Qt.AlignCenter)
        info.setWordWrap(True)
        layout.addWidget(info)
        
        btn = QPushButton("Close")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("Distributed Computing Benchmark")
        self.setMinimumSize(1000, 700)
        
        self.experiment_runner = ExperimentRunner()
        self.current_config: Dict[str, Any] = {}
        self.current_mode_index = 0
        self.selected_modes: List[str] = []
        
        self._setup_ui()
        self._setup_menu()
        self._setup_statusbar()
        self._connect_signals()
    
    def _setup_ui(self):
        """Setup main UI with stacked widget for screens."""
        self.stacked = QStackedWidget()
        self.setCentralWidget(self.stacked)
        
        # Screen 1: Configure
        self.config_screen = ConfigScreen()
        self.stacked.addWidget(self.config_screen)
        
        # Screen 2: Monitor
        self.monitor_screen = MonitorScreen()
        self.stacked.addWidget(self.monitor_screen)
        
        # Screen 3: Results
        self.results_screen = ResultsScreen()
        self.stacked.addWidget(self.results_screen)
        
        # Start at config screen
        self.stacked.setCurrentWidget(self.config_screen)
    
    def _setup_menu(self):
        """Create menu bar."""
        menubar = self.menuBar()
        
        # File menu
        file_menu = menubar.addMenu("&File")
        
        exit_action = QAction("E&xit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # View menu
        view_menu = menubar.addMenu("&View")
        
        config_action = QAction("&Configure", self)
        config_action.triggered.connect(lambda: self.stacked.setCurrentWidget(self.config_screen))
        view_menu.addAction(config_action)
        
        monitor_action = QAction("&Monitor", self)
        monitor_action.triggered.connect(lambda: self.stacked.setCurrentWidget(self.monitor_screen))
        view_menu.addAction(monitor_action)
        
        results_action = QAction("&Results", self)
        results_action.triggered.connect(lambda: self.stacked.setCurrentWidget(self.results_screen))
        view_menu.addAction(results_action)
        
        # Help menu
        help_menu = menubar.addMenu("&Help")
        
        about_action = QAction("&About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _setup_statusbar(self):
        """Create status bar."""
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)
        self.statusbar.showMessage("Ready")
    
    def _connect_signals(self):
        """Connect all signals between components."""
        # Config screen -> start experiment
        self.config_screen.start_experiment.connect(self._on_start_experiment)
        
        # Monitor screen controls
        self.monitor_screen.stop_requested.connect(self._on_stop_requested)
        self.monitor_screen.kill_worker_requested.connect(self._on_kill_worker)
        self.monitor_screen.back_requested.connect(self._on_back_to_config)
        
        # Results screen
        self.results_screen.back_requested.connect(self._on_back_to_config)
    
    @Slot(dict)
    def _on_start_experiment(self, config: Dict[str, Any]):
        """Handle start experiment request."""
        self.current_config = config
        self.selected_modes = config.get("execution_modes", [])
        
        if not self.selected_modes:
            QMessageBox.warning(self, "No Modes", "Please select at least one execution mode.")
            return
        
        # Clear previous results
        self.results_screen.clear_all()
        
        # Switch to monitor screen
        self.stacked.setCurrentWidget(self.monitor_screen)
        algorithm = config.get("algorithm", "kmeans")
        self.monitor_screen.start_monitoring(self.selected_modes, algorithm)
        
        # Start experiment in background thread
        worker = self.experiment_runner.start(config)
        
        # Connect worker signals after worker is created
        worker.progress.connect(self.monitor_screen.update_metrics)
        worker.mode_started.connect(self._on_mode_started)
        worker.mode_finished.connect(self._on_mode_finished)
        worker.all_finished.connect(self._on_all_finished)
        worker.error.connect(self._on_experiment_error)
        
        self.statusbar.showMessage(f"Running experiment: {', '.join(self.selected_modes)}")
    
    @Slot(str)
    def _on_mode_started(self, mode: str):
        """Handle mode start."""
        self.current_mode_index = self.selected_modes.index(mode) if mode in self.selected_modes else 0
        self.monitor_screen.set_mode(mode, self.current_mode_index, len(self.selected_modes))
        self.statusbar.showMessage(f"Running: {mode.capitalize()} ({self.current_mode_index + 1}/{len(self.selected_modes)})")
    
    @Slot(dict)
    def _on_mode_finished(self, result: Dict[str, Any]):
        """Handle single mode completion."""
        # Add repetition info
        result["repetition"] = self.current_mode_index + 1
        
        # Store for final results
        pass  # Results collected in all_finished
    
    @Slot(list)
    def _on_all_finished(self, results: List[Dict[str, Any]]):
        """Handle all modes completed."""
        # Add results to results screen
        self.results_screen.add_results(results, self.current_config)
        
        # Update monitor
        self.monitor_screen.experiment_completed(results)
        
        # Switch to results screen
        self.stacked.setCurrentWidget(self.results_screen)
        
        self.statusbar.showMessage(f"Experiment completed: {len(results)} modes run")
    
    @Slot(str)
    def _on_experiment_error(self, error: str):
        """Handle experiment error."""
        self.monitor_screen.experiment_error(error)
        self.statusbar.showMessage(f"Error: {error}")
        
        QMessageBox.critical(self, "Experiment Error", error)
    
    @Slot()
    def _on_stop_requested(self):
        """Handle stop button."""
        self.experiment_runner.stop()
        self.monitor_screen.experiment_stopped()
        self.statusbar.showMessage("Experiment stopped by user")
    
    @Slot()
    def _on_kill_worker(self):
        """Handle kill worker button."""
        if self.experiment_runner.request_worker_kill():
            self.statusbar.showMessage("Worker kill requested")
        else:
            self.statusbar.showMessage("Kill worker: no active distributed run")
    
    @Slot()
    def _on_back_to_config(self):
        """Return to config screen."""
        self.stacked.setCurrentWidget(self.config_screen)
        self.statusbar.showMessage("Ready")
    
    def _show_about(self):
        """Show about dialog."""
        dialog = AboutDialog(self)
        dialog.exec()
    
    def closeEvent(self, event):
        """Handle window close."""
        if self.experiment_runner.is_running():
            reply = QMessageBox.question(
                self, "Experiment Running",
                "An experiment is still running. Stop and exit?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.experiment_runner.stop()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


def main():
    """Application entry point (kept for backward compatibility; theme applied in root main.py)."""
    from PySide6.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    app.setApplicationName("Distributed Computing Benchmark")
    app.setOrganizationName("DistroProject")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()