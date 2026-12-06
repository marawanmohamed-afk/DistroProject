"""
Results & Visualization Screen.
Displays final algorithm output (K-Means & Monte Carlo), execution statistics,
performance metrics, resource utilization, worker statistics, fault-tolerance events,
interactive Matplotlib charts, and CSV / PDF / JSON export.
"""
import json
from typing import Any, Dict, List

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.exporter import ReportGenerator
from engines.results import (
    analyze_results,
    plot_efficiency,
    plot_execution_time,
    plot_speedup,
    plot_worker_timeline,
    plot_worker_times,
)
from engines.scaling import (
    list_chunk_groups,
    list_scaling_groups,
    safe_plot_chunk_size,
    safe_plot_scaling,
)
from gui.chart_widgets import ChartWidget, style_axes
from gui.theme import TOKENS, get_system_fixed_font
from gui.widgets import CardFrame, StatCard, make_screen_header


class ResultsScreen(QWidget):
    """Results, algorithm visualization, worker telemetry, and export screen."""

    compare_requested = Signal(list)
    new_experiment_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._results: List[Dict[str, Any]] = []
        self._config: Dict[str, Any] = {}
        self._history: List[Dict[str, Any]] = []
        self._scaling_groups: list = []
        self._chunk_groups: list = []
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
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        scroll.setWidget(container)

        # Header + Export toolbar
        actions = QWidget()
        actions.setStyleSheet("background: transparent;")
        a_row = QHBoxLayout(actions)
        a_row.setContentsMargins(0, 0, 0, 0)
        a_row.setSpacing(8)

        self.run_selector = QComboBox()
        self.run_selector.setMinimumWidth(230)
        self.run_selector.currentIndexChanged.connect(self._on_selected_run_changed)
        a_row.addWidget(self.run_selector)

        self.btn_compare = QPushButton("Open Comparison")
        self.btn_compare.setEnabled(False)
        self.btn_compare.clicked.connect(lambda: self.compare_requested.emit(self._results))
        a_row.addWidget(self.btn_compare)

        self.btn_csv = QPushButton("Export CSV")
        self.btn_csv.setEnabled(False)
        self.btn_csv.clicked.connect(self._export_csv)
        a_row.addWidget(self.btn_csv)

        self.btn_json = QPushButton("Export JSON")
        self.btn_json.setEnabled(False)
        self.btn_json.clicked.connect(self._export_json)
        a_row.addWidget(self.btn_json)

        self.btn_pdf = QPushButton("Export PDF")
        self.btn_pdf.setProperty("role", "primary")
        self.btn_pdf.setEnabled(False)
        self.btn_pdf.clicked.connect(self._export_pdf)
        a_row.addWidget(self.btn_pdf)

        layout.addWidget(
            make_screen_header(
                "Results & Visualization",
                "Inspect final algorithm outputs, performance metrics, worker timelines, and export reports.",
                right_widget=actions,
            )
        )

        # KPI Summary Row
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)
        self.card_exec = StatCard("Execution Time", "-", "Startup: -", TOKENS["accent"])
        self.card_perf = StatCard("Speedup / Efficiency", "-", "vs Sequential baseline", TOKENS["success"])
        self.card_res = StatCard("CPU / Peak RAM", "-", "SystemMonitor telemetry", TOKENS["info"])
        self.card_tasks = StatCard("Tasks & Correctness", "-", "Schema validation", TOKENS["warning"])
        for i, c in enumerate([self.card_exec, self.card_perf, self.card_res, self.card_tasks]):
            kpi_grid.addWidget(c, 0, i)
        layout.addLayout(kpi_grid)

        # Sub-tabs for Output, Charts, Workers & Faults, Raw Summary
        self.tabs = QTabWidget()
        self.tabs.setMinimumHeight(600)
        layout.addWidget(self.tabs, 1)

        self.output_tab = self._create_output_tab()
        self.tabs.addTab(self.output_tab, "Algorithm Output & Insights")

        self.charts_tab = self._create_charts_tab()
        self.tabs.addTab(self.charts_tab, "Performance & Worker Charts")

        self.workers_tab = self._create_workers_faults_tab()
        self.tabs.addTab(self.workers_tab, "Worker Stats & Fault Tolerance")

        self.history_tab = self._create_history_tab()
        self.tabs.addTab(self.history_tab, "Experiment History")

    def _create_output_tab(self) -> QWidget:
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setSpacing(12)

        # Left: Final Algorithm Output table + correctness/execution stats
        left_card = CardFrame("card")
        l_layout = QVBoxLayout(left_card)
        l_layout.setContentsMargins(12, 10, 12, 10)
        l_hdr = QLabel("Final Algorithm Output & Execution Statistics")
        l_hdr.setProperty("role", "section")
        l_layout.addWidget(l_hdr)

        self.output_table = QTableWidget(0, 2)
        self.output_table.setHorizontalHeaderLabels(["Metric / Output Field", "Value"])
        self.output_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.output_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.output_table.verticalHeader().setVisible(False)
        self.output_table.setAlternatingRowColors(True)
        l_layout.addWidget(self.output_table, 1)
        grid.addWidget(left_card, 0, 0)

        # Right: Algorithm Visualization (K-Means centers / Monte Carlo risk profile)
        right_card = CardFrame("card")
        r_layout = QVBoxLayout(right_card)
        r_layout.setContentsMargins(12, 10, 12, 10)
        r_hdr = QLabel("Algorithm Output Visualization")
        r_hdr.setProperty("role", "section")
        r_layout.addWidget(r_hdr)

        self.algo_chart = ChartWidget(figsize=(5.5, 4.0), show_toolbar=True)
        self.algo_chart.show_empty("Run an experiment or load a record from History.")
        r_layout.addWidget(self.algo_chart, 1)
        grid.addWidget(right_card, 0, 1)
        return w

    def _create_charts_tab(self) -> QWidget:
        w = QWidget()
        vbox = QVBoxLayout(w)
        vbox.setContentsMargins(8, 8, 8, 8)
        self.chart_tabs = QTabWidget()
        vbox.addWidget(self.chart_tabs)

        # Chart 1: execution time of the three modes (this batch)
        self.chart_time = ChartWidget(show_toolbar=True)
        # Chart 4: worker timeline of the selected run
        self.chart_gantt = ChartWidget(show_toolbar=True)
        self.chart_balance = ChartWidget(show_toolbar=True)
        # Per-batch bar charts (kept for quick single-batch inspection)
        self.chart_speedup = ChartWidget(show_toolbar=True)
        self.chart_eff = ChartWidget(show_toolbar=True)

        # Chart 2: speedup & efficiency vs number of workers (from history)
        self.scaling_combo = QComboBox()
        self.scaling_combo.currentIndexChanged.connect(self._on_scaling_group_changed)
        self.chart_scaling = ChartWidget(show_toolbar=True)
        scaling_tab = self._history_chart_tab(
            "Workload (from history):", self.scaling_combo, self.chart_scaling,
            "Run the same experiment with 1, 2, 4, 8 workers (Sequential + parallel modes ticked) "
            "to get the curve.",
        )

        # Chart 3: effect of chunk size on total execution time (from history)
        self.chunk_combo = QComboBox()
        self.chunk_combo.currentIndexChanged.connect(self._on_chunk_group_changed)
        self.chart_chunk = ChartWidget(show_toolbar=True)
        chunk_tab = self._history_chart_tab(
            "Workload (from history):", self.chunk_combo, self.chart_chunk,
            "Run the same experiment with several chunk sizes (e.g. 100, 1,000, 10,000, 50,000).",
        )

        self.chart_tabs.addTab(self.chart_time, "1. Execution Time")
        self.chart_tabs.addTab(scaling_tab, "2. Speedup & Efficiency vs Workers")
        self.chart_tabs.addTab(chunk_tab, "3. Chunk Size vs Time")
        self.chart_tabs.addTab(self.chart_gantt, "4. Worker Timeline (Gantt)")
        self.chart_tabs.addTab(self.chart_balance, "Worker Load Balance")
        self.chart_tabs.addTab(self.chart_speedup, "Speedup (this batch)")
        self.chart_tabs.addTab(self.chart_eff, "Efficiency (this batch)")
        return w

    def _history_chart_tab(self, label: str, combo: QComboBox, chart: ChartWidget, hint: str) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(4, 4, 4, 4)
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(40)
        row.addWidget(combo, 1)
        lay.addLayout(row)
        hint_lbl = QLabel(hint)
        hint_lbl.setWordWrap(True)
        hint_lbl.setProperty("role", "section")
        lay.addWidget(hint_lbl)
        lay.addWidget(chart, 1)
        return tab

    def _create_history_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)
        self.history_info_lbl = QLabel("History of past experiments (newest first, latest 200 runs).")
        self.history_info_lbl.setProperty("role", "section")
        lay.addWidget(self.history_info_lbl)
        self.history_headers = [
            "Date", "Batch", "Algorithm", "Mode", "Workers", "Chunk", "Scheduling", "LB",
            "Rep", "Time (s)", "Speedup", "Efficiency", "Status", "Matches Seq",
        ]
        self.history_table = QTableWidget(0, len(self.history_headers))
        self.history_table.setHorizontalHeaderLabels(self.history_headers)
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.history_table.setSelectionBehavior(QTableWidget.SelectRows)
        lay.addWidget(self.history_table, 1)
        return w

    def _create_workers_faults_tab(self) -> QWidget:
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setSpacing(12)

        w_card = CardFrame("card")
        wl = QVBoxLayout(w_card)
        wl.setContentsMargins(12, 10, 12, 10)
        wh = QLabel("Worker Active Times & Task Breakdown")
        wh.setProperty("role", "section")
        wl.addWidget(wh)
        self.worker_stats_table = QTableWidget(0, 4)
        self.worker_stats_table.setHorizontalHeaderLabels(["Worker ID", "Tasks Completed", "Tasks Failed", "Active Time (s)"])
        self.worker_stats_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.worker_stats_table.verticalHeader().setVisible(False)
        self.worker_stats_table.setAlternatingRowColors(True)
        wl.addWidget(self.worker_stats_table)
        grid.addWidget(w_card, 0, 0)

        f_card = CardFrame("card")
        fl = QVBoxLayout(f_card)
        fl.setContentsMargins(12, 10, 12, 10)
        fh = QLabel("Events & Fault-Tolerance Log")
        fh.setProperty("role", "section")
        fl.addWidget(fh)
        self.fault_events_list = QListWidget()
        self.fault_events_list.setFont(get_system_fixed_font())
        self.fault_events_list.setAlternatingRowColors(True)
        fl.addWidget(self.fault_events_list)
        grid.addWidget(f_card, 0, 1)
        return w

    # ------------------------------------------------------------------
    # History-based charts (2 and 3) and history table
    # ------------------------------------------------------------------
    def set_history(self, records: List[Dict[str, Any]]) -> None:
        """Receive ALL stored experiments (SQLite history) and refresh charts 2, 3 and the table."""
        self._history = list(records or [])
        self._populate_history_table()

        self._scaling_groups = list_scaling_groups(self._history)
        self.scaling_combo.blockSignals(True)
        self.scaling_combo.clear()
        for i, (_key, label, _n) in enumerate(self._scaling_groups):
            self.scaling_combo.addItem(label, i)
        self.scaling_combo.blockSignals(False)
        self._on_scaling_group_changed(self.scaling_combo.currentIndex())

        self._chunk_groups = list_chunk_groups(self._history)
        self.chunk_combo.blockSignals(True)
        self.chunk_combo.clear()
        for i, (_key, label, _n) in enumerate(self._chunk_groups):
            self.chunk_combo.addItem(label, i)
        self.chunk_combo.blockSignals(False)
        self._on_chunk_group_changed(self.chunk_combo.currentIndex())

    def _on_scaling_group_changed(self, combo_idx: int) -> None:
        key = self._scaling_groups[combo_idx][0] if 0 <= combo_idx < len(self._scaling_groups) else None
        try:
            self.chart_scaling.update_chart(safe_plot_scaling(self._history, key))
        except Exception as exc:
            self.chart_scaling.show_empty(f"Could not draw the chart: {exc}")

    def _on_chunk_group_changed(self, combo_idx: int) -> None:
        key = self._chunk_groups[combo_idx][0] if 0 <= combo_idx < len(self._chunk_groups) else None
        try:
            self.chart_chunk.update_chart(safe_plot_chunk_size(self._history, key))
        except Exception as exc:
            self.chart_chunk.show_empty(f"Could not draw the chart: {exc}")

    def _populate_history_table(self) -> None:
        rows = self._history[:200]
        self.history_table.setRowCount(0)

        def fmt(v, spec=None):
            if v is None:
                return "-"
            try:
                return format(v, spec) if spec else str(v)
            except (TypeError, ValueError):
                return str(v)

        for r in rows:
            perf = r.get("performance") or {}
            corr = r.get("correctness") or {}
            chunk = r.get("chunk_size") or (r.get("params") or {}).get("chunk_size_used")
            matches = corr.get("matches_sequential")
            values = [
                str(r.get("created_at", "")),
                str(r.get("batch_id", "")),
                str(r.get("algorithm", "")).replace("_", " ").title(),
                str(r.get("execution_mode", "")).capitalize(),
                fmt(r.get("workers")),
                fmt(chunk, ","),
                str(r.get("scheduling") or "-"),
                "yes" if r.get("load_balanced") else "no",
                fmt(r.get("repetition")),
                fmt(r.get("execution_time"), ".4f"),
                fmt(perf.get("speedup"), ".2f"),
                fmt(perf.get("efficiency"), ".2f"),
                str(r.get("status", "")).upper(),
                "-" if matches is None else ("yes" if matches else "NO"),
            ]
            row = self.history_table.rowCount()
            self.history_table.insertRow(row)
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                if col >= 4:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.history_table.setItem(row, col, item)
        self.history_info_lbl.setText(
            f"History of past experiments (newest first): showing {len(rows)} of {len(self._history)} runs."
        )

    def set_results(self, results: List[Dict[str, Any]], config: Dict[str, Any] = None) -> None:
        self._results = [dict(r) for r in (results or [])]
        self._config = dict(config or {})
        if self._results:
            analyze_results(self._results)

        has_data = len(self._results) > 0
        self.btn_compare.setEnabled(has_data)
        self.btn_csv.setEnabled(has_data)
        self.btn_json.setEnabled(has_data)
        self.btn_pdf.setEnabled(has_data)

        self.run_selector.blockSignals(True)
        self.run_selector.clear()
        for idx, r in enumerate(self._results):
            label = (
                f"#{idx + 1}: {r.get('algorithm', '').replace('_', ' ').title()} | "
                f"{r.get('execution_mode', '').capitalize()} ({r.get('workers', 1)}w, rep {r.get('repetition', 1)}) "
                f"[{r.get('status', '').upper()}]"
            )
            self.run_selector.addItem(label, idx)
        self.run_selector.blockSignals(False)

        self._update_batch_charts()
        if self._results:
            self.run_selector.setCurrentIndex(0)
            self._render_selected_run(self._results[0])

    def _on_selected_run_changed(self, combo_idx: int) -> None:
        if 0 <= combo_idx < len(self._results):
            self._render_selected_run(self._results[combo_idx])

    def _render_selected_run(self, r: Dict[str, Any]) -> None:
        perf = r.get("performance") or {}
        corr = r.get("correctness") or {}
        params = r.get("params") or {}
        stats = r.get("stats") or {}

        exec_t = r.get("execution_time")
        startup_t = params.get("startup_time")
        self.card_exec.set_value(
            f"{exec_t:.4f} s" if isinstance(exec_t, (int, float)) else "N/A",
            f"Startup: {startup_t:.4f}s | Comm: {r.get('comm_overhead')}s" if startup_t is not None else f"Status: {r.get('status')}",
        )

        spd = perf.get("speedup")
        eff = perf.get("efficiency")
        self.card_perf.set_value(
            f"{spd:.2f}x" if isinstance(spd, (int, float)) else "N/A",
            f"Efficiency: {eff:.2f}" if isinstance(eff, (int, float)) else "Run Sequential for baseline",
        )

        cpu = perf.get("cpu_percent_avg")
        ram = perf.get("peak_memory_mb")
        self.card_res.set_value(
            f"{cpu:.1f}% CPU" if isinstance(cpu, (int, float)) else "N/A",
            f"Peak RAM: {ram:.1f} MB" if isinstance(ram, (int, float)) else "Peak RAM: N/A",
        )

        matches = corr.get("matches_sequential")
        corr_txt = "Matches Seq" if matches is True else ("Differs" if matches is False else "N/A")
        self.card_tasks.set_value(
            f"{r.get('completed_tasks', 0)} OK / {r.get('failed_tasks', 0)} Fail",
            f"Correctness: {corr_txt}",
        )

        # Populate Output & Execution Stats table
        self.output_table.setRowCount(0)
        rows_data = [
            ("Algorithm", r.get("algorithm", "").replace("_", " ").title()),
            ("Execution Mode", r.get("execution_mode", "").capitalize()),
            ("Status", r.get("status", "").upper()),
            ("Workers", str(r.get("workers", 1))),
            ("Chunk Size", str(r.get("chunk_size") or params.get("chunk_size_used", "N/A"))),
            ("Scheduling", str(r.get("scheduling") or "N/A")),
            ("Load Balanced", "Yes" if r.get("load_balanced") else "No"),
            ("Imbalance Ratio", str(params.get("imbalance_ratio", "N/A"))),
            ("Iterations", str(r.get("iterations")) if r.get("iterations") is not None else "N/A"),
            ("Matches Sequential", corr_txt),
            ("Matches Analytic Reference", str(corr.get("matches_reference"))),
        ]
        for k, v in stats.items():
            if k == "centers" and isinstance(v, list):
                preview = ", ".join(f"[{', '.join(f'{c:.3f}' for c in row)}]" for row in v[:6])
                if len(v) > 6:
                    preview += f" ... (+{len(v) - 6} more)"
                rows_data.append(("Cluster Centers", preview))
            else:
                rows_data.append((f"Output: {k}", str(v)))

        if "fault_tolerance" in params:
            rows_data.append(("Fault Tolerance", json.dumps(params["fault_tolerance"])))

        for k, v in rows_data:
            row = self.output_table.rowCount()
            self.output_table.insertRow(row)
            self.output_table.setItem(row, 0, QTableWidgetItem(k))
            self.output_table.setItem(row, 1, QTableWidgetItem(v))

        self._render_algo_output_chart(r)
        self._render_run_worker_charts(r)
        self._populate_worker_and_fault_tabs(r)

    def _render_algo_output_chart(self, r: Dict[str, Any]) -> None:
        stats = r.get("stats") or {}
        if not stats:
            self.algo_chart.show_empty("No algorithm output available (run did not succeed).")
            return

        if r.get("algorithm") == "kmeans" and "centers" in stats:
            centers = np.asarray(stats["centers"], dtype=float)
            if centers.ndim == 2 and centers.shape[1] >= 2:
                def draw_km(fig):
                    ax = fig.add_subplot(111)
                    ax.scatter(
                        centers[:, 0], centers[:, 1],
                        s=160, c=TOKENS["accent"], edgecolors="#ffffff", linewidths=1.5, zorder=3,
                    )
                    for idx, (cx, cy) in enumerate(centers[:, :2]):
                        ax.annotate(f"C{idx}", (cx, cy), textcoords="offset points", xytext=(6, 6), color=TOKENS["text"], fontsize=9, fontweight="bold")
                    style_axes(ax, title=f"K-Means Cluster Centers (Inertia={stats.get('inertia', 0):,.1f})", xlabel="Feature 0", ylabel="Feature 1")
                self.algo_chart.draw_custom(draw_km)
                return

        if r.get("algorithm") == "monte_carlo" and "var_95" in stats:
            def draw_mc(fig):
                ax = fig.add_subplot(111)
                labels = ["Mean Return", "VaR (95%)", "CVaR (1%)", "Min Return"]
                vals = [
                    stats.get("mean_return", 0.0) * 100,
                    stats.get("var_95", 0.0) * 100,
                    stats.get("cvar_worst_1pct", 0.0) * 100,
                    stats.get("min_return", 0.0) * 100,
                ]
                colors = [TOKENS["success"], TOKENS["warning"], TOKENS["danger"], "#be123c"]
                bars = ax.bar(labels, vals, color=colors, width=0.5)
                ax.axhline(0.0, color=TOKENS["text_muted"], linewidth=1)
                for bar, val in zip(bars, vals):
                    va = "bottom" if val >= 0 else "top"
                    ax.text(bar.get_x() + bar.get_width() / 2, val, f"{val:.2f}%", ha="center", va=va, color=TOKENS["text"], fontsize=9, fontweight="bold")
                style_axes(ax, title="Portfolio Return & Tail Risk Profile (%)", ylabel="Return (%)")
            self.algo_chart.draw_custom(draw_mc)
            return

        self.algo_chart.show_empty("Output chart unavailable for this result format.")

    def _update_batch_charts(self) -> None:
        ok = [r for r in self._results if r.get("status") == "ok"]
        if not ok:
            for cw in (self.chart_time, self.chart_speedup, self.chart_eff):
                cw.show_empty("No completed runs to plot.")
            return

        try:
            self.chart_time.update_chart(plot_execution_time(self._results))
        except Exception:
            self.chart_time.show_empty("Not enough data for execution time chart.")

        try:
            self.chart_speedup.update_chart(plot_speedup(self._results))
        except Exception:
            self.chart_speedup.show_empty("Run Sequential mode alongside parallel modes to plot speedup.")

        try:
            self.chart_eff.update_chart(plot_efficiency(self._results))
        except Exception:
            self.chart_eff.show_empty("Run parallel modes with Sequential baseline to plot efficiency.")

    def _render_run_worker_charts(self, r: Dict[str, Any]) -> None:
        try:
            self.chart_gantt.update_chart(plot_worker_timeline(r))
        except Exception:
            self.chart_gantt.show_empty("No task timeline data for this run.")

        try:
            self.chart_balance.update_chart(plot_worker_times(r))
        except Exception:
            self.chart_balance.show_empty("No worker timing breakdown for this run.")

    def _populate_worker_and_fault_tabs(self, r: Dict[str, Any]) -> None:
        worker_times = r.get("worker_times") or {}
        task_times = r.get("task_times") or []
        done_cnt: Dict[str, int] = {}
        fail_cnt: Dict[str, int] = {}
        for t in task_times:
            wid = t.get("worker_id") or "unassigned"
            if t.get("status") == "ok":
                done_cnt[wid] = done_cnt.get(wid, 0) + 1
            else:
                fail_cnt[wid] = fail_cnt.get(wid, 0) + 1

        self.worker_stats_table.setRowCount(0)
        for wid in sorted(set(list(worker_times.keys()) + list(done_cnt.keys()))):
            row = self.worker_stats_table.rowCount()
            self.worker_stats_table.insertRow(row)
            vals = [
                wid,
                str(done_cnt.get(wid, 0)),
                str(fail_cnt.get(wid, 0)),
                f"{worker_times.get(wid, 0.0):.4f}",
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if col > 0:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.worker_stats_table.setItem(row, col, item)

        self.fault_events_list.clear()
        events = r.get("events") or []
        if not events:
            self.fault_events_list.addItem("No failure or fault-tolerance events recorded for this run.")
        else:
            for ev in events:
                etype = ev.get("type", "event")
                item = QListWidgetItem(f"[t={ev.get('t', 0)}s] {etype}: {ev}")
                if etype in ("worker_killed", "worker_lost", "task_failed", "error"):
                    item.setForeground(QBrush(QColor(TOKENS["danger"])))
                elif etype in ("task_rescheduled", "worker_joined"):
                    item.setForeground(QBrush(QColor(TOKENS["success"])))
                self.fault_events_list.addItem(item)

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "benchmark_results.csv", "CSV Files (*.csv)")
        if path:
            try:
                ReportGenerator.export_csv(self._results, path)
                QMessageBox.information(self, "Export Complete", f"CSV exported to:\n{path}")
            except Exception as exc:
                QMessageBox.critical(self, "Export Failed", str(exc))

    def _export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export JSON", "benchmark_results.json", "JSON Files (*.json)")
        if path:
            try:
                ReportGenerator.export_json(self._results, path)
                QMessageBox.information(self, "Export Complete", f"JSON exported to:\n{path}")
            except Exception as exc:
                QMessageBox.critical(self, "Export Failed", str(exc))

    def _export_pdf(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export PDF Report", "performance_report.pdf", "PDF Files (*.pdf)")
        if path:
            try:
                ReportGenerator.export_pdf(path, self._results, self._config)
                QMessageBox.information(self, "Export Complete", f"PDF report generated:\n{path}")
            except Exception as exc:
                QMessageBox.critical(self, "Export Failed", str(exc))
