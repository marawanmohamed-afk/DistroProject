"""
Real-Time Execution Monitoring Screen.
Displays live algorithm/mode/status KPIs, progress bar, 4 live Matplotlib charts
(CPU, RAM, Worker Activity, Task Execution Progress), Stop/Kill controls,
and deduplicated live event log fed by SystemMonitor.progress_callback.
"""
from collections import deque
import time
from typing import Any, Dict, List

from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from gui.chart_widgets import ChartWidget, style_axes
from gui.theme import TOKENS, get_system_fixed_font
from gui.widgets import CardFrame, StatCard, StatusBadge, make_screen_header


class MonitorScreen(QWidget):
    """Real-time execution monitoring screen."""

    stop_requested = Signal()
    kill_worker_requested = Signal()
    view_results_requested = Signal()
    view_tasks_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._start_time = 0.0
        self._current_mode = ""
        self._current_algorithm = ""
        self._is_running = False
        self._last_chart_redraw = 0.0

        self._t_samples = deque(maxlen=120)
        self._cpu_samples = deque(maxlen=120)
        self._ram_samples = deque(maxlen=120)
        self._worker_samples = deque(maxlen=120)
        self._done_samples = deque(maxlen=120)
        self._fail_samples = deque(maxlen=120)

        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.timeout.connect(self._update_elapsed_label)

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

        # Header + Action buttons
        controls = QWidget()
        controls.setStyleSheet("background: transparent;")
        c_row = QHBoxLayout(controls)
        c_row.setContentsMargins(0, 0, 0, 0)
        c_row.setSpacing(8)

        self.status_badge = StatusBadge("Idle", "muted")
        c_row.addWidget(self.status_badge)

        self.kill_btn = QPushButton("Kill Dask Worker")
        self.kill_btn.setProperty("role", "warning")
        self.kill_btn.setEnabled(False)
        self.kill_btn.clicked.connect(self.kill_worker_requested.emit)
        c_row.addWidget(self.kill_btn)

        self.stop_btn = QPushButton("Stop Experiment")
        self.stop_btn.setProperty("role", "destructive")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_requested.emit)
        c_row.addWidget(self.stop_btn)

        self.tasks_btn = QPushButton("Task Manager")
        self.tasks_btn.clicked.connect(self.view_tasks_requested.emit)
        c_row.addWidget(self.tasks_btn)

        self.results_btn = QPushButton("View Results")
        self.results_btn.setProperty("role", "primary")
        self.results_btn.setEnabled(False)
        self.results_btn.clicked.connect(self.view_results_requested.emit)
        c_row.addWidget(self.results_btn)

        layout.addWidget(
            make_screen_header(
                "Execution Monitoring",
                "Live task progress, system resource telemetry, worker activity, and fault-tolerance event stream.",
                right_widget=controls,
            )
        )

        # Top KPI strip
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(10)

        self.card_algo = StatCard("Algorithm", "-", "Waiting for run", TOKENS["accent"])
        self.card_mode = StatCard("Execution Mode", "-", "Repetition -", TOKENS["primary_hover"])
        self.card_tasks = StatCard("Tasks (Done / Total)", "0 / 0", "Failed: 0", TOKENS["success"])
        self.card_workers = StatCard("Active Workers", "0", "CPU: 0.0% | RAM: 0.0%", TOKENS["info"])
        self.card_elapsed = StatCard("Elapsed Time", "00:00:00", "Iteration: -", TOKENS["warning"])

        for idx, card in enumerate([
            self.card_algo, self.card_mode, self.card_tasks, self.card_workers, self.card_elapsed
        ]):
            kpi_grid.addWidget(card, 0, idx)
        layout.addLayout(kpi_grid)

        # Progress Bar Card
        prog_card = CardFrame("card")
        prog_layout = QVBoxLayout(prog_card)
        prog_layout.setContentsMargins(16, 12, 16, 12)
        prog_layout.setSpacing(6)

        prog_top = QHBoxLayout()
        self.progress_detail_lbl = QLabel("Idle — configure and start an experiment to monitor live execution.")
        self.progress_detail_lbl.setProperty("role", "section")
        prog_top.addWidget(self.progress_detail_lbl, 1)

        self.iter_detail_lbl = QLabel("")
        self.iter_detail_lbl.setProperty("role", "muted")
        prog_top.addWidget(self.iter_detail_lbl)
        prog_layout.addLayout(prog_top)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")
        prog_layout.addWidget(self.progress_bar)
        layout.addWidget(prog_card)

        # 2x2 Live Charts
        charts_grid = QGridLayout()
        charts_grid.setSpacing(12)
        self.chart_cpu = self._wrap_chart("Live CPU Utilization (%)", charts_grid, 0, 0)
        self.chart_ram = self._wrap_chart("Live RAM Utilization (%)", charts_grid, 0, 1)
        self.chart_workers = self._wrap_chart("Active Workers Timeline", charts_grid, 1, 0)
        self.chart_tasks = self._wrap_chart("Task Execution Progress", charts_grid, 1, 1)
        layout.addLayout(charts_grid)

        # Live Event Log Card
        log_card = CardFrame("card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(14, 12, 14, 12)
        log_layout.setSpacing(8)

        log_hdr_row = QHBoxLayout()
        log_hdr = QLabel("Live Execution Event Log")
        log_hdr.setProperty("role", "section")
        log_hdr_row.addWidget(log_hdr)
        log_hdr_row.addStretch()
        clear_log_btn = QPushButton("Clear Log")
        clear_log_btn.clicked.connect(lambda: self.events_list.clear())
        log_hdr_row.addWidget(clear_log_btn)
        log_layout.addLayout(log_hdr_row)

        self.events_list = QListWidget()
        self.events_list.setFont(get_system_fixed_font())
        self.events_list.setMinimumHeight(180)
        self.events_list.setAlternatingRowColors(True)
        log_layout.addWidget(self.events_list)
        layout.addWidget(log_card)

    def _wrap_chart(self, title: str, grid: QGridLayout, row: int, col: int) -> ChartWidget:
        card = CardFrame("card")
        vbox = QVBoxLayout(card)
        vbox.setContentsMargins(12, 10, 12, 10)
        vbox.setSpacing(6)
        lbl = QLabel(title)
        lbl.setProperty("role", "section")
        vbox.addWidget(lbl)
        cw = ChartWidget(figsize=(5.5, 2.8), show_toolbar=False)
        cw.setMinimumHeight(200)
        vbox.addWidget(cw, 1)
        grid.addWidget(card, row, col)
        return cw

    @Slot(dict)
    def on_experiment_started(self, config: Dict[str, Any]) -> None:
        self._is_running = True
        self._start_time = time.time()
        self._current_algorithm = config.get("algorithm", "kmeans")
        self._t_samples.clear()
        self._cpu_samples.clear()
        self._ram_samples.clear()
        self._worker_samples.clear()
        self._done_samples.clear()
        self._fail_samples.clear()
        self.events_list.clear()

        algo_name = self._current_algorithm.replace("_", " ").title()
        self.card_algo.set_value(algo_name, f"Seed: {config.get('seed', 42)}")
        self.card_mode.set_value("Starting...", f"Modes: {len(config.get('execution_modes', []))}")
        self.card_tasks.set_value("0 / 0", "Failed: 0")
        self.card_workers.set_value("0", "Initializing...")
        self.progress_bar.setValue(0)
        self.progress_detail_lbl.setText(f"Initializing {algo_name} experiment...")
        self.iter_detail_lbl.setText("")

        self.status_badge.set_level("Running", "info")
        self.stop_btn.setEnabled(True)
        self.results_btn.setEnabled(False)
        self.kill_btn.setEnabled(False)
        self._elapsed_timer.start(1000)

        self._append_log("Experiment started", TOKENS["accent"])

    @Slot(dict)
    def on_run_started(self, info: Dict[str, Any]) -> None:
        self._current_mode = info.get("mode", "")
        rep = info.get("repetition", 1)
        total_reps = info.get("total_repetitions", 1)
        idx = info.get("index", 0) + 1
        total_runs = info.get("total_runs", 1)

        self.card_mode.set_value(
            self._current_mode.capitalize(),
            f"Run {idx}/{total_runs} • Rep {rep}/{total_reps}",
        )
        self.progress_bar.setValue(0)
        self.progress_detail_lbl.setText(
            f"Executing {self._current_algorithm.replace('_', ' ').title()} in {self._current_mode.capitalize()} mode..."
        )
        self._append_log(
            f"Started {self._current_mode.capitalize()} (Run {idx}/{total_runs}, Rep {rep}/{total_reps})",
            TOKENS["info"],
        )
        self._t_samples.clear()
        self._cpu_samples.clear()
        self._ram_samples.clear()
        self._worker_samples.clear()
        self._done_samples.clear()
        self._fail_samples.clear()
        self._last_chart_redraw = 0.0

    @Slot(dict)
    def on_progress_updated(self, metrics: Dict[str, Any]) -> None:
        progress = float(metrics.get("progress", 0.0))
        self.progress_bar.setValue(max(0, min(100, int(progress * 100))))

        done = int(metrics.get("completed_tasks", 0))
        failed = int(metrics.get("failed_tasks", 0))
        total = int(metrics.get("total_tasks", 0))
        active_w = int(metrics.get("active_workers", 0))
        cpu = float(metrics.get("cpu_percent", 0.0))
        ram = float(metrics.get("ram_percent", 0.0))
        tree_mb = float(metrics.get("process_tree_ram_mb", 0.0))

        self.card_tasks.set_value(f"{done} / {total}", f"Failed: {failed}")
        self.card_workers.set_value(str(active_w), f"CPU: {cpu:.1f}% | RAM: {ram:.1f}% ({tree_mb:.0f} MB)")

        if self._current_algorithm == "kmeans" and "iteration" in metrics:
            it = metrics.get("iteration", "-")
            mx = metrics.get("max_iter", "-")
            sse = metrics.get("sse")
            sse_txt = f" | SSE: {sse:,.2f}" if isinstance(sse, (int, float)) else ""
            self.iter_detail_lbl.setText(f"Iteration {it}/{mx}{sse_txt}")
            self.card_elapsed.set_value(self.card_elapsed.value_label.text(), f"Iter {it}/{mx}")

        can_kill = self._is_running and self._current_mode == "distributed" and active_w >= 2
        if self.kill_btn.isEnabled() != can_kill:
            self.kill_btn.setEnabled(can_kill)

        # Record live samples
        t_val = float(metrics.get("elapsed_time", 0.0))
        self._t_samples.append(t_val)
        self._cpu_samples.append(cpu)
        self._ram_samples.append(ram)
        self._worker_samples.append(active_w)
        self._done_samples.append(done)
        self._fail_samples.append(failed)

        # Log only newly arrived events
        for ev in metrics.get("new_events", []):
            self._log_engine_event(ev)

        now = time.perf_counter()
        if now - self._last_chart_redraw >= 0.45:
            self._last_chart_redraw = now
            self._redraw_live_charts()

    @Slot(dict)
    def on_run_finished(self, result: Dict[str, Any]) -> None:
        mode = result.get("execution_mode", "?").capitalize()
        status = result.get("status", "unknown")
        t = result.get("execution_time", 0.0)
        color = TOKENS["success"] if status == "ok" else (TOKENS["danger"] if status == "failed" else TOKENS["warning"])
        self._append_log(
            f"Finished {mode}: status={status.upper()}, time={t:.3f}s, "
            f"completed={result.get('completed_tasks', 0)}, failed={result.get('failed_tasks', 0)}",
            color,
        )

    @Slot(list)
    def on_batch_finished(self, results: List[Dict[str, Any]]) -> None:
        self._is_running = False
        self._elapsed_timer.stop()
        self.stop_btn.setEnabled(False)
        self.kill_btn.setEnabled(False)
        self.results_btn.setEnabled(len(results) > 0)

        any_failed = any(r.get("status") == "failed" for r in results)
        any_stopped = any(r.get("status") == "stopped" for r in results)
        if any_stopped:
            self.status_badge.set_level("Stopped", "warning")
            self.progress_detail_lbl.setText("Experiment stopped by user.")
        elif any_failed:
            self.status_badge.set_level("Completed w/ Errors", "danger")
            self.progress_detail_lbl.setText("Experiment finished with failures; inspect Results & Logs.")
        else:
            self.status_badge.set_level("Completed", "success")
            self.progress_bar.setValue(100)
            self.progress_detail_lbl.setText(f"Batch completed ({len(results)} run(s)).")

        self._redraw_live_charts()
        self._append_log(f"Batch complete: {len(results)} run(s) saved to history.", TOKENS["success"])

    @Slot()
    def on_experiment_stopped(self) -> None:
        self.status_badge.set_level("Stopping...", "warning")
        self._append_log("Stop signal delivered to execution engine.", TOKENS["warning"])

    @Slot(str)
    def on_experiment_error(self, message: str) -> None:
        self._is_running = False
        self._elapsed_timer.stop()
        self.stop_btn.setEnabled(False)
        self.kill_btn.setEnabled(False)
        self.status_badge.set_level("Error", "danger")
        self.progress_detail_lbl.setText(f"Error: {message}")
        self._append_log(f"ERROR: {message}", TOKENS["danger"])

    def _update_elapsed_label(self) -> None:
        elapsed = max(0.0, time.time() - self._start_time)
        h = int(elapsed // 3600)
        m = int((elapsed % 3600) // 60)
        s = int(elapsed % 60)
        self.card_elapsed.set_value(f"{h:02d}:{m:02d}:{s:02d}")

    def _log_engine_event(self, ev: Dict[str, Any]) -> None:
        etype = ev.get("event") or ev.get("type") or "event"
        if etype == "task_done":
            if ev.get("algorithm") == "kmeans":
                msg = (
                    f"task_done | iter {ev.get('iteration', '?')}/{ev.get('max_iter', '?')} "
                    f"chunk {ev.get('chunks_done', '?')}/{ev.get('n_chunks', '?')} "
                    f"(done={ev.get('completed_tasks', '?')})"
                )
            else:
                msg = (
                    f"task_done | {ev.get('completed_tasks', '?')}/{ev.get('total_tasks', '?')} "
                    f"(failed={ev.get('failed_tasks', 0)})"
                )
            color = TOKENS["text_secondary"]
        elif etype == "iteration_done":
            msg = f"iteration_done | iter={ev.get('iteration')} sse={ev.get('sse', 0):.2f} converged={ev.get('converged')}"
            color = TOKENS["accent"]
        elif etype in ("worker_killed", "worker_lost", "task_failed"):
            msg = f"{etype} | worker={ev.get('worker_id', '?')} {ev}"
            color = TOKENS["danger"]
        elif etype in ("task_rescheduled", "worker_joined", "execution_completed"):
            msg = f"{etype} | { {k: v for k, v in ev.items() if k not in ('event', 'time', 'workers_state')} }"
            color = TOKENS["success"]
        else:
            msg = f"{etype} | { {k: v for k, v in ev.items() if k not in ('event', 'time', 'workers_state')} }"
            color = TOKENS["warning"]
        self._append_log(msg, color)

    def _append_log(self, text: str, color_hex: str) -> None:
        elapsed = max(0.0, time.time() - self._start_time) if self._start_time else 0.0
        h = int(elapsed // 3600)
        m = int((elapsed % 3600) // 60)
        s = int(elapsed % 60)
        item = QListWidgetItem(f"[{h:02d}:{m:02d}:{s:02d}] {text}")
        item.setForeground(QColor(color_hex))
        self.events_list.addItem(item)
        if self.events_list.count() > 500:
            self.events_list.takeItem(0)
        self.events_list.scrollToBottom()

    def _redraw_live_charts(self) -> None:
        if not self._t_samples:
            return
        ts = list(self._t_samples)

        def draw_cpu(fig):
            ax = fig.add_subplot(111)
            ys = list(self._cpu_samples)
            ax.plot(ts, ys, color=TOKENS["accent"], linewidth=2)
            ax.fill_between(ts, ys, color=TOKENS["accent"], alpha=0.18)
            ax.set_ylim(0, 105)
            style_axes(ax, xlabel="Elapsed (s)", ylabel="CPU %")

        def draw_ram(fig):
            ax = fig.add_subplot(111)
            ys = list(self._ram_samples)
            ax.plot(ts, ys, color=TOKENS["success"], linewidth=2)
            ax.fill_between(ts, ys, color=TOKENS["success"], alpha=0.18)
            ax.set_ylim(0, 105)
            style_axes(ax, xlabel="Elapsed (s)", ylabel="RAM %")

        def draw_workers(fig):
            ax = fig.add_subplot(111)
            ys = list(self._worker_samples)
            ax.step(ts, ys, where="post", color=TOKENS["warning"], linewidth=2)
            ax.set_ylim(0, max(2, max(ys) + 1))
            style_axes(ax, xlabel="Elapsed (s)", ylabel="Active Workers")

        def draw_tasks(fig):
            ax = fig.add_subplot(111)
            done = list(self._done_samples)
            fail = list(self._fail_samples)
            ax.plot(ts, done, color=TOKENS["primary_hover"], linewidth=2, label="Completed")
            if any(fail):
                ax.plot(ts, fail, color=TOKENS["danger"], linewidth=2, label="Failed")
            style_axes(ax, xlabel="Elapsed (s)", ylabel="Tasks")
            ax.legend(loc="upper left", fontsize=8)

        self.chart_cpu.draw_custom(draw_cpu)
        self.chart_ram.draw_custom(draw_ram)
        self.chart_workers.draw_custom(draw_workers)
        self.chart_tasks.draw_custom(draw_tasks)
