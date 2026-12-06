"""
Main Window - DISTRIBUTED COMPUTING MANAGEMENT SYSTEM
Coordinates sidebar navigation, Application Core (ExperimentController),
and all Presentation Layer screens.
"""
import sys
from typing import Any, Dict, List

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QAction, QFont
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from core.controller import ExperimentController
from gui.screen_algorithms import AlgorithmSelectionScreen
from gui.screen_comparison import PerformanceComparisonScreen
from gui.screen_config import ConfigScreen
from gui.screen_dashboard import DashboardScreen
from gui.screen_history import HistoryScreen
from gui.screen_monitor import MonitorScreen
from gui.screen_results import ResultsScreen
from gui.screen_task_mgmt import DistributedTaskScreen
from gui.theme import TOKENS
from gui.widgets import StatusBadge


class AboutDialog(QDialog):
    """Application information dialog."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About — Distributed Computing Management System")
        self.setFixedSize(460, 320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("DISTRIBUTED COMPUTING MANAGEMENT SYSTEM")
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        title.setStyleSheet(f"color: {TOKENS['accent']};")
        layout.addWidget(title)

        info = QLabel(
            "Algorithms:\n"
            "• K-Means Clustering (Chunked Parallel Map-Reduce)\n"
            "• Monte Carlo Portfolio Risk Simulation (Correlated GBM)\n"
            "• Graph Processing (Planned / Not Implemented)\n\n"
            "Execution Engines:\n"
            "• Sequential (T1 Baseline)\n"
            "• Multiprocessing (Python Pool)\n"
            "• Dask Distributed (LocalCluster + Fault Tolerance)\n\n"
            "Built with Python, PySide6, NumPy, Pandas, Matplotlib, psutil, Dask & ReportLab."
        )
        info.setWordWrap(True)
        info.setProperty("role", "muted")
        layout.addWidget(info, 1)

        btn = QPushButton("Close")
        btn.setProperty("role", "primary")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)


class MainWindow(QMainWindow):
    """Main application window with sidebar navigation and stacked screens."""

    NAV_ITEMS = [
        ("dashboard",   "Dashboard"),
        ("algorithms",  "Algorithms"),
        ("configure",   "Configure"),
        ("monitor",     "Execution Monitor"),
        ("tasks",       "Task Management"),
        ("comparison",  "Comparison"),
        ("history",     "History"),
        ("results",     "Results & Export"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DISTRIBUTED COMPUTING MANAGEMENT SYSTEM")
        self.setMinimumSize(1240, 780)
        self.resize(1380, 860)

        self.controller = ExperimentController(parent=self)
        self._nav_buttons: Dict[str, QPushButton] = {}
        self._screens: Dict[str, QWidget] = {}

        self._setup_ui()
        self._setup_menu()
        self._setup_statusbar()
        self._connect_signals()
        self._load_initial_data()

    def _setup_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)

        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ===== Left Sidebar =====
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(238)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(14, 18, 14, 16)
        sb_layout.setSpacing(6)

        brand_title = QLabel("DISTRO COMPUTE")
        brand_title.setStyleSheet(
            f"font-size: 16px; font-weight: 800; color: {TOKENS['accent']}; letter-spacing: 0.8px;"
        )
        sb_layout.addWidget(brand_title)

        brand_sub = QLabel("Management Platform")
        brand_sub.setProperty("role", "muted")
        brand_sub.setStyleSheet("font-size: 11px; margin-bottom: 12px;")
        sb_layout.addWidget(brand_sub)

        for route, label in self.NAV_ITEMS:
            btn = QPushButton(label)
            btn.setProperty("role", "nav")
            btn.setProperty("active", "false")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _chk=False, r=route: self.navigate_to(r))
            self._nav_buttons[route] = btn
            sb_layout.addWidget(btn)

        sb_layout.addStretch()

        # Sidebar Engine Status Card
        status_card = QFrame()
        status_card.setProperty("role", "card")
        sc_layout = QVBoxLayout(status_card)
        sc_layout.setContentsMargins(12, 10, 12, 10)
        sc_layout.setSpacing(6)

        sc_hdr = QLabel("ENGINE STATUS")
        sc_hdr.setProperty("role", "muted")
        sc_hdr.setStyleSheet("font-size: 10px; font-weight: 700; letter-spacing: 0.7px;")
        sc_layout.addWidget(sc_hdr)

        self.sidebar_status_badge = StatusBadge("Cluster Idle", "success")
        sc_layout.addWidget(self.sidebar_status_badge)

        self.sidebar_host_lbl = QLabel("CPU: --% | RAM: --%")
        self.sidebar_host_lbl.setProperty("role", "muted")
        self.sidebar_host_lbl.setStyleSheet("font-size: 11px;")
        sc_layout.addWidget(self.sidebar_host_lbl)
        sb_layout.addWidget(status_card)

        root_layout.addWidget(sidebar)

        # ===== Right Content Area (Top bar + Stacked Screens) =====
        right_col = QWidget()
        right_layout = QVBoxLayout(right_col)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("TopBar")
        topbar.setFixedHeight(52)
        tb_layout = QHBoxLayout(topbar)
        tb_layout.setContentsMargins(20, 0, 20, 0)

        self.topbar_title = QLabel("DISTRIBUTED COMPUTING MANAGEMENT SYSTEM")
        self.topbar_title.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {TOKENS['text_secondary']}; letter-spacing: 0.8px;"
        )
        tb_layout.addWidget(self.topbar_title)
        tb_layout.addStretch()

        self.topbar_run_badge = StatusBadge("Ready", "info")
        tb_layout.addWidget(self.topbar_run_badge)
        right_layout.addWidget(topbar)

        self.stacked = QStackedWidget()
        right_layout.addWidget(self.stacked, 1)

        # Instantiate all screens
        self.dashboard_screen = DashboardScreen()
        self.algorithms_screen = AlgorithmSelectionScreen()
        self.config_screen = ConfigScreen()
        self.monitor_screen = MonitorScreen()
        self.tasks_screen = DistributedTaskScreen()
        self.comparison_screen = PerformanceComparisonScreen()
        self.history_screen = HistoryScreen(self.controller.db)
        self.results_screen = ResultsScreen()

        self._screens = {
            "dashboard": self.dashboard_screen,
            "algorithms": self.algorithms_screen,
            "configure": self.config_screen,
            "monitor": self.monitor_screen,
            "tasks": self.tasks_screen,
            "comparison": self.comparison_screen,
            "history": self.history_screen,
            "results": self.results_screen,
        }
        for widget in self._screens.values():
            self.stacked.addWidget(widget)

        root_layout.addWidget(right_col, 1)
        self.navigate_to("dashboard")

    def _setup_menu(self) -> None:
        menubar = self.menuBar()
        file_menu = menubar.addMenu("&File")
        exit_action = QAction("E&xit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        nav_menu = menubar.addMenu("&Navigate")
        for route, label in self.NAV_ITEMS:
            act = QAction(label, self)
            act.triggered.connect(lambda _chk=False, r=route: self.navigate_to(r))
            nav_menu.addAction(act)

        help_menu = menubar.addMenu("&Help")
        about_action = QAction("&About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _setup_statusbar(self) -> None:
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)
        self.statusbar.showMessage("Ready — Distributed Computing Management System")

    def _connect_signals(self) -> None:
        # Dashboard & Algorithm Selection -> Config
        self.dashboard_screen.quick_start_algorithm.connect(self._on_algorithm_chosen)
        self.dashboard_screen.navigate_requested.connect(self.navigate_to)
        self.algorithms_screen.algorithm_selected.connect(self._on_algorithm_chosen)

        # Config -> Start Experiment
        self.config_screen.start_experiment.connect(self._on_start_experiment)
        self.config_screen.stop_experiment.connect(self.controller.stop_experiment)
        self.controller.experiment_started.connect(self._sync_run_state)
        self.controller.batch_finished.connect(self._sync_run_state)
        self.controller.experiment_error.connect(self._sync_run_state)

        # Controller -> Monitor, Task Management, Shell, Results, History, Dashboard
        self.controller.system_telemetry.connect(self._on_system_telemetry)
        self.controller.experiment_started.connect(self.monitor_screen.on_experiment_started)
        self.controller.run_started.connect(self.monitor_screen.on_run_started)
        self.controller.run_started.connect(self.tasks_screen.on_run_started)
        self.controller.progress_updated.connect(self.monitor_screen.on_progress_updated)
        self.controller.progress_updated.connect(self.tasks_screen.on_progress_updated)
        self.controller.run_finished.connect(self.monitor_screen.on_run_finished)
        self.controller.run_finished.connect(self.tasks_screen.load_from_result)
        self.controller.batch_finished.connect(self._on_batch_finished)
        self.controller.experiment_stopped.connect(self.monitor_screen.on_experiment_stopped)
        self.controller.experiment_error.connect(self._on_experiment_error)
        self.controller.database_updated.connect(self._refresh_persisted_views)

        # Monitor controls
        self.monitor_screen.stop_requested.connect(self.controller.stop_experiment)
        self.monitor_screen.kill_worker_requested.connect(self._on_kill_worker)
        self.monitor_screen.view_results_requested.connect(lambda: self.navigate_to("results"))
        self.monitor_screen.view_tasks_requested.connect(lambda: self.navigate_to("tasks"))

        # History & Results cross-navigation
        self.history_screen.open_in_results.connect(self._on_open_history_in_results)
        self.history_screen.compare_selected.connect(self._on_compare_results)
        self.history_screen.history_changed.connect(self._refresh_persisted_views)
        self.results_screen.compare_requested.connect(self._on_compare_results)

    def _load_initial_data(self) -> None:
        self._refresh_persisted_views()
        recent = self.controller.db.list_experiments(limit=30)
        if recent:
            self.comparison_screen.set_results(recent)
            self.results_screen.set_results(recent[:10])
            parallel = [r for r in recent if r.get("execution_mode") != "sequential"]
            self.tasks_screen.load_from_result(parallel[0] if parallel else recent[0])

    @Slot(str)
    def navigate_to(self, route: str) -> None:
        if route not in self._screens:
            return
        self.stacked.setCurrentWidget(self._screens[route])
        for key, btn in self._nav_buttons.items():
            is_active = key == route
            btn.setProperty("active", "true" if is_active else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    @Slot(str)
    def _on_algorithm_chosen(self, algo_id: str) -> None:
        self.algorithms_screen.set_selected_algorithm(algo_id)
        self.config_screen.set_algorithm(algo_id)
        self.navigate_to("configure")
        self.statusbar.showMessage(f"Selected algorithm: {algo_id.replace('_', ' ').title()}")

    @Slot(dict)
    def _on_start_experiment(self, config: Dict[str, Any]) -> None:
        if self.controller.start_experiment(config):
            self.sidebar_status_badge.set_level("Executing", "warning")
            self.topbar_run_badge.set_level("Running", "warning")
            self.navigate_to("monitor")
            self.statusbar.showMessage(
                f"Running {config['algorithm']} ({', '.join(config['execution_modes'])})..."
            )

    @Slot(list)
    def _on_batch_finished(self, results: List[Dict[str, Any]]) -> None:
        self.monitor_screen.on_batch_finished(results)
        self.sidebar_status_badge.set_level("Cluster Idle", "success")
        self.topbar_run_badge.set_level("Completed", "success")

        if results:
            self.results_screen.set_results(results, self.controller._active_config)
            self.comparison_screen.set_results(results)
            par = [r for r in results if r.get("execution_mode") != "sequential"]
            self.tasks_screen.load_from_result(par[-1] if par else results[-1])

            if any(r.get("status") == "ok" for r in results):
                self.navigate_to("results")

        self.statusbar.showMessage(f"Experiment batch completed: {len(results)} run(s) stored in SQLite.")

    @Slot(str)
    def _on_experiment_error(self, message: str) -> None:
        self.monitor_screen.on_experiment_error(message)
        self.sidebar_status_badge.set_level("Error", "danger")
        self.topbar_run_badge.set_level("Error", "danger")
        self.statusbar.showMessage(f"Error: {message}")
        QMessageBox.critical(self, "Experiment Error", message)

    @Slot()
    def _on_kill_worker(self) -> None:
        if self.controller.kill_worker():
            self.statusbar.showMessage("Dask worker kill signal dispatched for fault-tolerance test.")
        else:
            self.statusbar.showMessage("No active distributed worker available to kill.")

    @Slot(dict)
    def _on_system_telemetry(self, telemetry: Dict[str, Any]) -> None:
        self.dashboard_screen.update_telemetry(telemetry)
        self.sidebar_host_lbl.setText(
            f"CPU: {telemetry['cpu_percent']:.1f}% | RAM: {telemetry['ram_percent']:.1f}%"
        )

    @Slot()
    def _refresh_persisted_views(self) -> None:
        self.dashboard_screen.refresh_summary(self.controller.get_dashboard_summary())
        self.history_screen.refresh()
        # Charts 2 and 3 and the history table on the Results screen use ALL stored runs.
        self.results_screen.set_history(self.controller.db.list_experiments())

    def _sync_run_state(self, *_args) -> None:
        """Enable Stop / disable Start on the Configure screen according to the controller."""
        self.config_screen.set_running(self.controller.is_running())

    @Slot(list)
    def _on_open_history_in_results(self, records: List[Dict[str, Any]]) -> None:
        cfg = records[0].get("_config") if records else {}
        self.results_screen.set_results(records, cfg)
        par = [r for r in records if r.get("execution_mode") != "sequential"]
        if records:
            self.tasks_screen.load_from_result(par[0] if par else records[0])
        self.navigate_to("results")

    @Slot(list)
    def _on_compare_results(self, records: List[Dict[str, Any]]) -> None:
        self.comparison_screen.set_results(records)
        self.navigate_to("comparison")

    def _show_about(self) -> None:
        AboutDialog(self).exec()

    def closeEvent(self, event) -> None:
        if self.controller.is_running():
            reply = QMessageBox.question(
                self,
                "Experiment Running",
                "An experiment is currently running. Stop execution and exit?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.No:
                event.ignore()
                return
        self.controller.shutdown()
        event.accept()


def main():
    """Application entry point (backward-compatible with gui.__init__ imports)."""
    import multiprocessing
    from PySide6.QtWidgets import QApplication
    from gui.theme import apply_theme

    multiprocessing.freeze_support()
    app = QApplication(sys.argv)
    app.setApplicationName("DISTRIBUTED COMPUTING MANAGEMENT SYSTEM")
    app.setOrganizationName("DistroProject")
    apply_theme(app)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

