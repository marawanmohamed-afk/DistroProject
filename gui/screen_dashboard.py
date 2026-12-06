"""
Main Dashboard Screen.
Displays real-time system telemetry, persisted experiment KPIs,
last experiment summary, 4 analytical charts, and quick actions.
"""
from collections import deque
from typing import Any, Dict

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from gui.chart_widgets import ChartWidget, style_axes
from gui.theme import TOKENS
from gui.widgets import CardFrame, StatCard, StatusBadge, make_screen_header


class DashboardScreen(QWidget):
    """Overview dashboard backed by ExperimentDatabase and live psutil telemetry."""

    quick_start_algorithm = Signal(str)     # "kmeans" | "monte_carlo"
    navigate_requested = Signal(str)        # route key: "algorithms" | "configure" | "history" | "comparison"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cpu_history = deque(maxlen=40)
        self._ram_history = deque(maxlen=40)
        self._last_summary: Dict[str, Any] = {}
        self._setup_ui()

    def _setup_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 18, 20, 20)
        layout.setSpacing(16)
        scroll.setWidget(container)

        # Header + Quick Action buttons
        quick_bar = QWidget()
        quick_bar.setStyleSheet("background: transparent;")
        q_layout = QHBoxLayout(quick_bar)
        q_layout.setContentsMargins(0, 0, 0, 0)
        q_layout.setSpacing(8)

        self.btn_new_kmeans = QPushButton("+ New K-Means")
        self.btn_new_kmeans.setProperty("role", "primary")
        self.btn_new_kmeans.clicked.connect(lambda: self.quick_start_algorithm.emit("kmeans"))
        q_layout.addWidget(self.btn_new_kmeans)

        self.btn_new_mc = QPushButton("+ New Monte Carlo")
        self.btn_new_mc.clicked.connect(lambda: self.quick_start_algorithm.emit("monte_carlo"))
        q_layout.addWidget(self.btn_new_mc)

        self.btn_configure = QPushButton("Configure Experiment")
        self.btn_configure.clicked.connect(lambda: self.navigate_requested.emit("configure"))
        q_layout.addWidget(self.btn_configure)

        layout.addWidget(
            make_screen_header(
                "System Dashboard",
                "Real-time cluster resources, experiment throughput, and historical performance insights.",
                right_widget=quick_bar,
            )
        )

        # KPI Cards (2 rows x 4 columns)
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)

        self.card_total = StatCard("Total Experiments", "0", "Stored in SQLite", TOKENS["accent"])
        self.card_completed = StatCard("Completed", "0", "Successful runs", TOKENS["success"])
        self.card_running = StatCard("Running Now", "0", "Active executions", TOKENS["warning"])
        self.card_avg_time = StatCard("Avg Execution Time", "0.00 s", "Across OK runs", TOKENS["primary_hover"])

        self.card_cpu = StatCard("CPU Usage", "0.0 %", "Host utilization", TOKENS["accent"])
        self.card_ram = StatCard("RAM Usage", "0.0 %", "System memory", TOKENS["info"])
        self.card_workers = StatCard("Available Workers", "1", "Logical CPU cores", TOKENS["success"])
        self.card_last = StatCard("Last Experiment", "None", "No runs recorded yet", TOKENS["text_secondary"])

        cards = [
            self.card_total, self.card_completed, self.card_running, self.card_avg_time,
            self.card_cpu, self.card_ram, self.card_workers, self.card_last,
        ]
        for idx, card in enumerate(cards):
            kpi_grid.addWidget(card, idx // 4, idx % 4)
        layout.addLayout(kpi_grid)

        # Last Experiment Detail Banner
        self.last_banner = CardFrame("card_elevated")
        banner_layout = QHBoxLayout(self.last_banner)
        banner_layout.setContentsMargins(16, 12, 16, 12)
        banner_layout.setSpacing(16)

        last_text_col = QVBoxLayout()
        last_text_col.setSpacing(3)
        lbl_hdr = QLabel("LATEST EXPERIMENT DETAILS")
        lbl_hdr.setProperty("role", "muted")
        lbl_hdr.setStyleSheet("font-size: 11px; font-weight: 700; letter-spacing: 0.6px;")
        last_text_col.addWidget(lbl_hdr)

        self.last_detail_label = QLabel("No experiments executed yet. Start a K-Means or Monte Carlo run to populate analytics.")
        self.last_detail_label.setWordWrap(True)
        last_text_col.addWidget(self.last_detail_label)
        banner_layout.addLayout(last_text_col, 1)

        self.last_status_badge = StatusBadge("No Runs", "muted")
        banner_layout.addWidget(self.last_status_badge)

        self.btn_view_history = QPushButton("Open History")
        self.btn_view_history.clicked.connect(lambda: self.navigate_requested.emit("history"))
        banner_layout.addWidget(self.btn_view_history)

        self.btn_compare = QPushButton("Compare Modes")
        self.btn_compare.clicked.connect(lambda: self.navigate_requested.emit("comparison"))
        banner_layout.addWidget(self.btn_compare)

        layout.addWidget(self.last_banner)

        # 2x2 Charts Grid
        charts_grid = QGridLayout()
        charts_grid.setSpacing(14)

        self.chart_history = self._wrap_chart("Execution History (Recent Runs)", charts_grid, 0, 0)
        self.chart_algo = self._wrap_chart("Algorithm Usage Distribution", charts_grid, 0, 1)
        self.chart_modes = self._wrap_chart("Execution Mode Comparison (Avg Time)", charts_grid, 1, 0)
        self.chart_resources = self._wrap_chart("Live System Resource Utilization", charts_grid, 1, 1)

        layout.addLayout(charts_grid, 1)

    def _wrap_chart(self, title: str, grid: QGridLayout, row: int, col: int) -> ChartWidget:
        card = CardFrame("card")
        vbox = QVBoxLayout(card)
        vbox.setContentsMargins(12, 10, 12, 10)
        vbox.setSpacing(6)
        hdr = QLabel(title)
        hdr.setProperty("role", "section")
        vbox.addWidget(hdr)

        chart = ChartWidget(figsize=(5.5, 3.2), show_toolbar=False)
        chart.setMinimumHeight(230)
        vbox.addWidget(chart, 1)
        grid.addWidget(card, row, col)
        return chart

    def refresh_summary(self, summary: Dict[str, Any]) -> None:
        """Update KPI cards, last-experiment card, and historical charts."""
        self._last_summary = summary

        total = summary.get("total_experiments", 0)
        completed = summary.get("completed_experiments", 0)
        failed = summary.get("failed_experiments", 0)
        running = summary.get("running_experiments", 0)
        avg_time = summary.get("avg_execution_time", 0.0)

        self.card_total.set_value(str(total), f"Failed: {failed} | Stopped: {summary.get('stopped_experiments', 0)}")
        self.card_completed.set_value(str(completed), f"{(completed / total * 100):.0f}% success rate" if total else "No runs yet")
        self.card_running.set_value(str(running), "Executing batch" if running else "Cluster idle")
        self.card_avg_time.set_value(f"{avg_time:.2f} s", "Mean wall-clock time")

        self.card_cpu.set_value(f"{summary.get('cpu_percent', 0.0):.1f} %")
        self.card_ram.set_value(
            f"{summary.get('ram_percent', 0.0):.1f} %",
            f"{summary.get('ram_used_gb', 0.0):.1f} / {summary.get('ram_total_gb', 0.0):.1f} GB",
        )
        self.card_workers.set_value(
            str(summary.get("available_workers", 1)),
            f"{summary.get('physical_cores', 1)} physical cores",
        )

        last = summary.get("last_experiment")
        if last:
            algo = last["algorithm"].replace("_", " ").title()
            mode = last["execution_mode"].capitalize()
            t = last.get("execution_time")
            t_str = f"{t:.3f}s" if t is not None else "N/A"
            spd = last.get("speedup")
            spd_str = f"{spd:.2f}x" if spd is not None else "N/A"
            self.card_last.set_value(algo, f"{mode} • {t_str} • {last['created_at']}")
            self.last_detail_label.setText(
                f"ID: {last['experiment_id']}  |  Algorithm: {algo}  |  Mode: {mode}  |  "
                f"Workers: {last['workers']}  |  Time: {t_str}  |  Speedup: {spd_str}  |  "
                f"Timestamp: {last['created_at']}"
            )
            status = last.get("status", "unknown")
            level = "success" if status == "ok" else ("danger" if status == "failed" else "warning")
            self.last_status_badge.set_level(status.upper(), level)
        else:
            self.card_last.set_value("None", "No runs recorded yet")
            self.last_status_badge.set_level("No Runs", "muted")

        self._render_history_chart(summary.get("recent_history", []))
        self._render_algo_chart(summary.get("algorithm_counts", {}))
        self._render_mode_chart(summary.get("mode_stats", []))

    @Slot(dict)
    def update_telemetry(self, telemetry: Dict[str, Any]) -> None:
        """Update live CPU/RAM KPIs and rolling utilization chart."""
        cpu = float(telemetry.get("cpu_percent", 0.0))
        ram = float(telemetry.get("ram_percent", 0.0))
        used_gb = telemetry.get("ram_used_mb", 0.0) / 1024.0
        total_gb = telemetry.get("ram_total_mb", 0.0) / 1024.0
        running = int(telemetry.get("running_experiments", 0))

        self.card_cpu.set_value(f"{cpu:.1f} %")
        self.card_ram.set_value(f"{ram:.1f} %", f"{used_gb:.1f} / {total_gb:.1f} GB")
        self.card_workers.set_value(str(telemetry.get("available_workers", 1)))
        self.card_running.set_value(str(running), "Executing batch" if running else "Cluster idle")

        self._cpu_history.append(cpu)
        self._ram_history.append(ram)
        self._render_resource_chart()

    def _render_history_chart(self, recent: list) -> None:
        if not recent:
            self.chart_history.show_empty("Run an experiment to see execution history.")
            return

        def draw(fig):
            ax = fig.add_subplot(111)
            xs = list(range(1, len(recent) + 1))
            ys = [r.get("execution_time") or 0.0 for r in recent]
            ax.plot(xs, ys, marker="o", linewidth=2, color=TOKENS["accent"], label="Execution Time (s)")
            ax.fill_between(xs, ys, color=TOKENS["accent"], alpha=0.15)
            style_axes(ax, xlabel="Recent Run #", ylabel="Time (s)")
            ax.legend(loc="upper right", fontsize=8)

        self.chart_history.draw_custom(draw)

    def _render_algo_chart(self, counts: Dict[str, int]) -> None:
        if not counts:
            self.chart_algo.show_empty("No algorithm executions recorded yet.")
            return

        def draw(fig):
            ax = fig.add_subplot(111)
            names = [k.replace("_", " ").title() for k in counts.keys()]
            vals = list(counts.values())
            colors = [TOKENS["chart_series"][i % len(TOKENS["chart_series"])] for i in range(len(names))]
            bars = ax.bar(names, vals, color=colors, width=0.5)
            for bar, val in zip(bars, vals):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height(),
                    str(val),
                    ha="center",
                    va="bottom",
                    color=TOKENS["text"],
                    fontsize=9,
                    fontweight="bold",
                )
            style_axes(ax, ylabel="Experiment Runs")

        self.chart_algo.draw_custom(draw)

    def _render_mode_chart(self, mode_stats: list) -> None:
        valid = [m for m in mode_stats if m.get("avg_time") is not None]
        if not valid:
            self.chart_modes.show_empty("Complete at least one run to compare modes.")
            return

        def draw(fig):
            ax = fig.add_subplot(111)
            modes = [m["mode"].capitalize() for m in valid]
            times = [m["avg_time"] for m in valid]
            colors = [TOKENS["chart_series"][i % len(TOKENS["chart_series"])] for i in range(len(modes))]
            bars = ax.bar(modes, times, color=colors, width=0.5)
            for bar, t in zip(bars, times):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height(),
                    f"{t:.2f}s",
                    ha="center",
                    va="bottom",
                    color=TOKENS["text"],
                    fontsize=9,
                    fontweight="bold",
                )
            style_axes(ax, ylabel="Avg Time (s)")

        self.chart_modes.draw_custom(draw)

    def _render_resource_chart(self) -> None:
        if not self._cpu_history:
            return

        def draw(fig):
            ax = fig.add_subplot(111)
            xs = list(range(len(self._cpu_history)))
            ax.plot(xs, list(self._cpu_history), color=TOKENS["accent"], linewidth=2, label="CPU %")
            ax.plot(xs, list(self._ram_history), color=TOKENS["success"], linewidth=2, label="RAM %")
            ax.set_ylim(0, 105)
            style_axes(ax, xlabel="Samples", ylabel="Utilization (%)")
            ax.legend(loc="upper left", fontsize=8)

        self.chart_resources.draw_custom(draw)
