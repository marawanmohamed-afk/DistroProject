"""
Performance Comparison Screen.
Compares Sequential, Multiprocessing, and Dask Distributed execution modes
using metrics computed by engines/results.py (speedup, efficiency, execution time,
startup time, CPU usage, memory usage, workers, load imbalance).
"""
from typing import Any, Dict, List

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from engines.results import analyze_results, plot_efficiency, plot_execution_time, plot_speedup
from gui.chart_widgets import ChartWidget, style_axes
from gui.theme import TOKENS
from gui.widgets import CardFrame, StatusBadge, make_screen_header


class PerformanceComparisonScreen(QWidget):
    """Side-by-side comparison across Sequential, Multiprocessing, and Dask Distributed."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._all_results: List[Dict[str, Any]] = []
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
        layout.setSpacing(14)
        scroll.setWidget(container)

        # Header + algorithm filter
        filter_bar = QWidget()
        filter_bar.setStyleSheet("background: transparent;")
        f_row = QHBoxLayout(filter_bar)
        f_row.setContentsMargins(0, 0, 0, 0)
        f_row.setSpacing(8)
        f_row.addWidget(QLabel("Algorithm:"))
        self.algo_filter = QComboBox()
        self.algo_filter.addItem("All Algorithms", "all")
        self.algo_filter.addItem("K-Means Clustering", "kmeans")
        self.algo_filter.addItem("Monte Carlo Simulation", "monte_carlo")
        self.algo_filter.currentIndexChanged.connect(self._refresh_view)
        f_row.addWidget(self.algo_filter)

        layout.addWidget(
            make_screen_header(
                "Performance Comparison",
                "Compare Sequential, Multiprocessing, and Dask Distributed execution using engines/results.py metrics.",
                right_widget=filter_bar,
            )
        )

        # Best Performing Mode Callout Banner
        self.best_banner = CardFrame("card_elevated")
        b_layout = QHBoxLayout(self.best_banner)
        b_layout.setContentsMargins(16, 12, 16, 12)
        b_layout.setSpacing(12)

        b_text = QVBoxLayout()
        b_hdr = QLabel("BEST PERFORMING EXECUTION MODE")
        b_hdr.setProperty("role", "muted")
        b_hdr.setStyleSheet("font-size: 11px; font-weight: 700; letter-spacing: 0.6px;")
        b_text.addWidget(b_hdr)

        self.best_mode_label = QLabel("Run experiments or select records from Experiment History to compare execution modes.")
        self.best_mode_label.setWordWrap(True)
        self.best_mode_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        b_text.addWidget(self.best_mode_label)
        b_layout.addLayout(b_text, 1)

        self.best_badge = StatusBadge("No Data", "muted")
        b_layout.addWidget(self.best_badge)
        layout.addWidget(self.best_banner)

        # Comparison Table
        tbl_card = CardFrame("card")
        t_layout = QVBoxLayout(tbl_card)
        t_layout.setContentsMargins(14, 12, 14, 12)
        t_layout.setSpacing(8)

        t_hdr = QLabel("Execution Mode Metrics Table")
        t_hdr.setProperty("role", "section")
        t_layout.addWidget(t_hdr)

        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels([
            "Algorithm", "Execution Mode", "Workers", "Exec Time (s)",
            "Startup Time (s)", "Speedup", "Efficiency",
            "CPU Avg (%)", "Peak RAM (MB)", "Load Imbalance"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(180)
        t_layout.addWidget(self.table)
        layout.addWidget(tbl_card)

        # Charts Grid: Bar Charts + Line Charts
        charts_grid = QGridLayout()
        charts_grid.setSpacing(14)

        self.chart_time_bar = self._wrap_chart("Execution Time & Startup Overhead (Bar)", charts_grid, 0, 0)
        self.chart_speedup_bar = self._wrap_chart("Speedup & Efficiency (Bar)", charts_grid, 0, 1)
        self.chart_time_line = self._wrap_chart("Execution Time Across Modes (Line)", charts_grid, 1, 0)
        self.chart_resources_bar = self._wrap_chart("CPU (%) & Peak Memory (MB) Comparison", charts_grid, 1, 1)

        layout.addLayout(charts_grid)

    def _wrap_chart(self, title: str, grid: QGridLayout, row: int, col: int) -> ChartWidget:
        card = CardFrame("card")
        vbox = QVBoxLayout(card)
        vbox.setContentsMargins(12, 10, 12, 10)
        lbl = QLabel(title)
        lbl.setProperty("role", "section")
        vbox.addWidget(lbl)
        cw = ChartWidget(figsize=(5.5, 3.2), show_toolbar=True)
        cw.setMinimumHeight(250)
        cw.show_empty("No comparison results loaded.")
        vbox.addWidget(cw, 1)
        grid.addWidget(card, row, col)
        return cw

    def set_results(self, results: List[Dict[str, Any]]) -> None:
        """Load a list of result dicts (from latest batch or History selection)."""
        self._all_results = [dict(r) for r in (results or [])]
        if self._all_results:
            analyze_results(self._all_results)
        self._refresh_view()

    def _refresh_view(self) -> None:
        algo_choice = self.algo_filter.currentData()
        filtered = [
            r for r in self._all_results
            if r.get("status") == "ok" and (algo_choice == "all" or r.get("algorithm") == algo_choice)
        ]

        if not filtered:
            self.table.setRowCount(0)
            self.best_mode_label.setText("No successful runs match the selected filter.")
            self.best_badge.set_level("No Data", "muted")
            for cw in (self.chart_time_bar, self.chart_speedup_bar, self.chart_time_line, self.chart_resources_bar):
                cw.show_empty("No completed runs to compare.")
            return

        # Populate detailed comparison table
        self.table.setRowCount(0)
        for r in filtered:
            perf = r.get("performance") or {}
            params = r.get("params") or {}
            row = self.table.rowCount()
            self.table.insertRow(row)

            startup = params.get("startup_time")
            spd = perf.get("speedup")
            eff = perf.get("efficiency")
            cpu = perf.get("cpu_percent_avg")
            ram = perf.get("peak_memory_mb")
            imb = params.get("imbalance_ratio")

            vals = [
                r.get("algorithm", "").replace("_", " ").title(),
                r.get("execution_mode", "").capitalize(),
                str(r.get("workers", 1)),
                f"{r.get('execution_time', 0.0):.4f}",
                f"{startup:.4f}" if isinstance(startup, (int, float)) else "0.0000",
                f"{spd:.2f}x" if isinstance(spd, (int, float)) else "N/A",
                f"{eff:.2f}" if isinstance(eff, (int, float)) else "N/A",
                f"{cpu:.1f}" if isinstance(cpu, (int, float)) else "N/A",
                f"{ram:.1f}" if isinstance(ram, (int, float)) else "N/A",
                f"{imb:.4f}" if isinstance(imb, (int, float)) else "0.0000",
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if col >= 2:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row, col, item)

        # Determine best-performing mode based on actual fastest execution time
        best = min(filtered, key=lambda r: float(r.get("execution_time") or float("inf")))
        best_spd = (best.get("performance") or {}).get("speedup")
        best_eff = (best.get("performance") or {}).get("efficiency")
        spd_txt = f" | Speedup: {best_spd:.2f}x" if isinstance(best_spd, (int, float)) else ""
        eff_txt = f" | Efficiency: {best_eff:.2f}" if isinstance(best_eff, (int, float)) else ""
        self.best_mode_label.setText(
            f"{best.get('execution_mode', '').capitalize()} ({best.get('algorithm', '').replace('_', ' ').title()}, "
            f"{best.get('workers', 1)} workers) — {best.get('execution_time', 0.0):.3f}s{spd_txt}{eff_txt}"
        )
        self.best_badge.set_level(best.get("execution_mode", "").upper(), "success")

        # Aggregate per mode for clean charts
        modes_order = [m for m in ("sequential", "multicore", "distributed") if any(r.get("execution_mode") == m for r in filtered)]
        avg_exec = [
            float(np.mean([r["execution_time"] for r in filtered if r.get("execution_mode") == m]))
            for m in modes_order
        ]
        avg_startup = [
            float(np.mean([(r.get("params") or {}).get("startup_time") or 0.0 for r in filtered if r.get("execution_mode") == m]))
            for m in modes_order
        ]
        avg_spd = [
            float(np.mean([(r.get("performance") or {}).get("speedup") or 0.0 for r in filtered if r.get("execution_mode") == m]))
            for m in modes_order
        ]
        avg_eff = [
            float(np.mean([(r.get("performance") or {}).get("efficiency") or 0.0 for r in filtered if r.get("execution_mode") == m]))
            for m in modes_order
        ]
        avg_cpu = [
            float(np.mean([(r.get("performance") or {}).get("cpu_percent_avg") or 0.0 for r in filtered if r.get("execution_mode") == m]))
            for m in modes_order
        ]
        avg_ram = [
            float(np.mean([(r.get("performance") or {}).get("peak_memory_mb") or 0.0 for r in filtered if r.get("execution_mode") == m]))
            for m in modes_order
        ]

        labels = [m.capitalize() for m in modes_order]
        x = np.arange(len(labels))
        width = 0.36

        def draw_time_bar(fig):
            ax = fig.add_subplot(111)
            ax.bar(x - width / 2, avg_exec, width, label="Total Time (s)", color=TOKENS["accent"])
            ax.bar(x + width / 2, avg_startup, width, label="Startup Time (s)", color=TOKENS["warning"])
            ax.set_xticks(x)
            ax.set_xticklabels(labels)
            style_axes(ax, ylabel="Seconds")
            ax.legend(fontsize=8)

        self.chart_time_bar.draw_custom(draw_time_bar)

        if any(avg_spd) or any(avg_eff):
            def draw_spd_bar(fig):
                ax = fig.add_subplot(111)
                ax.bar(x - width / 2, avg_spd, width, label="Speedup (x)", color=TOKENS["success"])
                ax.bar(x + width / 2, avg_eff, width, label="Efficiency", color=TOKENS["primary_hover"])
                ax.axhline(1.0, color=TOKENS["text_muted"], linestyle="--", linewidth=1)
                ax.set_xticks(x)
                ax.set_xticklabels(labels)
                style_axes(ax, ylabel="Ratio")
                ax.legend(fontsize=8)

            self.chart_speedup_bar.draw_custom(draw_spd_bar)
        else:
            self.chart_speedup_bar.show_empty("Run Sequential alongside parallel modes to compute Speedup & Efficiency.")

        # Line chart via engines/results.py
        try:
            fig_line = plot_execution_time(filtered)
            self.chart_time_line.update_chart(fig_line)
        except Exception:
            self.chart_time_line.show_empty("Unable to render execution time line chart.")

        def draw_res_bar(fig):
            ax = fig.add_subplot(111)
            ax2 = ax.twinx()
            b1 = ax.bar(x - width / 2, avg_cpu, width, label="CPU Avg (%)", color=TOKENS["info"])
            b2 = ax2.bar(x + width / 2, avg_ram, width, label="Peak RAM (MB)", color=TOKENS["chart_series"][4])
            ax.set_xticks(x)
            ax.set_xticklabels(labels)
            style_axes(ax, ylabel="CPU (%)")
            ax2.set_ylabel("Peak RAM (MB)", color=TOKENS["text_secondary"], fontsize=9)
            ax2.tick_params(colors=TOKENS["text_secondary"], labelsize=8.5)
            for spine in ax2.spines.values():
                spine.set_color(TOKENS["border_bright"])
            lines = [b1, b2]
            lbls = ["CPU Avg (%)", "Peak RAM (MB)"]
            ax.legend(lines, lbls, loc="upper right", fontsize=8)

        self.chart_resources_bar.draw_custom(draw_res_bar)
