"""
Distributed Task Management Screen.
Visualizes the Task Scheduler, Load Balancer, Dask Workers (real live & recorded data),
Fault Tolerance Manager events, and task distribution across workers.
"""
from typing import Any, Dict, List

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from gui.chart_widgets import ChartWidget, style_axes
from gui.theme import TOKENS, get_system_fixed_font
from gui.widgets import CardFrame, StatCard, StatusBadge, make_screen_header


class DistributedTaskScreen(QWidget):
    """Real-time and post-run distributed task, worker, and fault-tolerance view."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._live_workers: Dict[str, Dict[str, Any]] = {}
        self._active_mode = ""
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

        self.mode_badge = StatusBadge("No Active Run", "muted")
        layout.addWidget(
            make_screen_header(
                "Distributed Task Management",
                "Inspect Task Scheduler, Load Balancer, live/recorded Dask Workers, and Fault Tolerance recovery.",
                right_widget=self.mode_badge,
            )
        )

        # 4 Architecture Component Cards
        comp_grid = QGridLayout()
        comp_grid.setSpacing(12)

        self.card_scheduler = StatCard("Task Scheduler", "Idle", "Strategy: -", TOKENS["accent"])
        self.card_balancer = StatCard("Load Balancer", "Idle", "Imbalance Ratio: -", TOKENS["primary_hover"])
        self.card_workers = StatCard("Dask / Worker Pool", "0", "Available / Alive: 0", TOKENS["success"])
        self.card_ft = StatCard("Fault Tolerance Manager", "Standby", "Rescheduled Tasks: 0", TOKENS["warning"])

        for idx, card in enumerate([
            self.card_scheduler, self.card_balancer, self.card_workers, self.card_ft
        ]):
            comp_grid.addWidget(card, 0, idx)
        layout.addLayout(comp_grid)

        # Worker Table Card
        workers_card = CardFrame("card")
        w_layout = QVBoxLayout(workers_card)
        w_layout.setContentsMargins(14, 12, 14, 12)
        w_layout.setSpacing(8)

        w_hdr = QLabel("Workers & Task Distribution (Real Execution Data)")
        w_hdr.setProperty("role", "section")
        w_layout.addWidget(w_hdr)

        self.workers_table = QTableWidget(0, 7)
        self.workers_table.setHorizontalHeaderLabels([
            "Worker ID", "Status", "Availability", "Assigned / In-Flight",
            "Completed Tasks", "Failed Tasks", "Active Time (s)"
        ])
        self.workers_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.workers_table.verticalHeader().setVisible(False)
        self.workers_table.setAlternatingRowColors(True)
        self.workers_table.setMinimumHeight(180)
        w_layout.addWidget(self.workers_table)
        layout.addWidget(workers_card)

        # Bottom split: Task distribution chart + Fault tolerance event panel
        bottom_grid = QGridLayout()
        bottom_grid.setSpacing(14)

        dist_card = CardFrame("card")
        d_layout = QVBoxLayout(dist_card)
        d_layout.setContentsMargins(12, 10, 12, 10)
        d_hdr = QLabel("Task Distribution Across Workers")
        d_hdr.setProperty("role", "section")
        d_layout.addWidget(d_hdr)
        self.chart_distribution = ChartWidget(figsize=(5.5, 3.0), show_toolbar=False)
        self.chart_distribution.setMinimumHeight(230)
        self.chart_distribution.show_empty("Run a parallel or distributed experiment to view task distribution.")
        d_layout.addWidget(self.chart_distribution, 1)
        bottom_grid.addWidget(dist_card, 0, 0)

        ft_card = CardFrame("card")
        f_layout = QVBoxLayout(ft_card)
        f_layout.setContentsMargins(14, 12, 14, 12)
        f_layout.setSpacing(8)
        f_hdr = QLabel("Fault Tolerance Manager Events")
        f_hdr.setProperty("role", "section")
        f_layout.addWidget(f_hdr)

        self.ft_summary_label = QLabel("No worker failure events recorded.")
        self.ft_summary_label.setProperty("role", "muted")
        self.ft_summary_label.setWordWrap(True)
        f_layout.addWidget(self.ft_summary_label)

        self.ft_events_list = QListWidget()
        self.ft_events_list.setFont(get_system_fixed_font())
        self.ft_events_list.setAlternatingRowColors(True)
        self.ft_events_list.setMinimumHeight(190)
        f_layout.addWidget(self.ft_events_list, 1)
        bottom_grid.addWidget(ft_card, 0, 1)

        layout.addLayout(bottom_grid)

    @Slot(dict)
    def on_run_started(self, info: Dict[str, Any]) -> None:
        self._active_mode = info.get("mode", "")
        sched = info.get("scheduling") or "sequential"
        lb = info.get("load_balanced", False)
        workers = info.get("workers", 1)

        self.mode_badge.set_level(f"Live: {self._active_mode.capitalize()}", "info")
        self.card_scheduler.set_value(
            str(sched).capitalize(),
            f"Mode: {self._active_mode.capitalize()}",
        )
        self.card_balancer.set_value(
            "Active" if lb else "Standard",
            "Largest-first dispatch" if lb else "FIFO / work-stealing",
        )
        self.card_workers.set_value(str(workers), f"Target workers: {workers}")
        self.card_ft.set_value(
            "Armed" if self._active_mode == "distributed" else "N/A",
            "Dask recovery active" if self._active_mode == "distributed" else "Distributed mode only",
        )
        self._live_workers = {}
        self.workers_table.setRowCount(0)
        self.ft_events_list.clear()
        self.ft_summary_label.setText("Monitoring live execution...")

    @Slot(dict)
    def on_progress_updated(self, metrics: Dict[str, Any]) -> None:
        workers_state = metrics.get("workers_state")
        if isinstance(workers_state, dict) and workers_state:
            self._live_workers = workers_state
            self._populate_live_workers_table(workers_state)

        for ev in metrics.get("new_events", []):
            etype = ev.get("event") or ev.get("type")
            if etype in ("worker_killed", "worker_lost", "worker_joined", "task_rescheduled", "task_failed", "kill_ignored"):
                item = QListWidgetItem(f"[t={ev.get('elapsed', ev.get('time', 0)):.2f}s] {etype}: {ev}")
                color = TOKENS["danger"] if etype in ("worker_killed", "worker_lost", "task_failed") else TOKENS["success"]
                item.setForeground(QColor(color))
                self.ft_events_list.addItem(item)

    @Slot(dict)
    def load_from_result(self, result: Dict[str, Any]) -> None:
        """Populate Distributed Task Management view from a real completed result dict."""
        if not result:
            return

        mode = result.get("execution_mode", "sequential")
        params = result.get("params") or {}
        sched = result.get("scheduling") or "sequential"
        lb = bool(result.get("load_balanced", False))
        imbalance = params.get("imbalance_ratio")
        workers = result.get("workers", 1)

        self.mode_badge.set_level(f"{mode.capitalize()} • {result.get('status', '').upper()}", "success" if result.get("status") == "ok" else "warning")
        self.card_scheduler.set_value(
            str(sched).capitalize(),
            f"Chunk: {result.get('chunk_size') or params.get('chunk_size_used', 'N/A')} | Prefetch: {params.get('prefetch', 'N/A')}",
        )
        self.card_balancer.set_value(
            "Balanced" if lb else "Unbalanced" if imbalance and imbalance > 0.1 else "Standard",
            f"Imbalance Ratio: {imbalance:.4f}" if isinstance(imbalance, (int, float)) else "Imbalance Ratio: 0.0000",
        )

        # Aggregate task counts per worker from real task_times + worker_times
        worker_times = result.get("worker_times") or {}
        task_times = result.get("task_times") or []
        per_worker_done: Dict[str, int] = {}
        per_worker_fail: Dict[str, int] = {}
        for t in task_times:
            wid = t.get("worker_id") or "unassigned"
            if t.get("status") == "ok":
                per_worker_done[wid] = per_worker_done.get(wid, 0) + 1
            else:
                per_worker_fail[wid] = per_worker_fail.get(wid, 0) + 1

        all_wids = sorted(set(list(worker_times.keys()) + list(per_worker_done.keys())))
        events = result.get("events") or []
        killed_wids = {e.get("worker_id") for e in events if e.get("type") in ("worker_killed", "worker_lost")}

        self.workers_table.setRowCount(0)
        for wid in all_wids:
            if wid == "unassigned":
                continue
            status = "lost/killed" if wid in killed_wids else "completed"
            avail = "Offline" if wid in killed_wids else "Available"
            done_cnt = per_worker_done.get(wid, 0)
            fail_cnt = per_worker_fail.get(wid, 0)
            active_sec = worker_times.get(wid, 0.0)
            self._append_worker_row(wid, status, avail, "0", str(done_cnt), str(fail_cnt), f"{active_sec:.3f}")

        alive_final = len([w for w in all_wids if w != "unassigned" and w not in killed_wids])
        self.card_workers.set_value(str(len([w for w in all_wids if w != "unassigned"]) or workers), f"Healthy workers: {alive_final}")

        # Fault tolerance summary
        ft = params.get("fault_tolerance")
        self.ft_events_list.clear()
        ft_events = [
            e for e in events
            if e.get("type") in ("worker_killed", "worker_lost", "worker_joined", "task_rescheduled", "task_failed", "kill_ignored")
        ]
        if ft:
            resched = ft.get("rescheduled_tasks", [])
            self.card_ft.set_value("Recovered" if resched else "Triggered", f"Rescheduled: {len(resched)} tasks")
            self.ft_summary_label.setText(
                f"Killed: {ft.get('killed_worker')} | Detection delay: {ft.get('detection_delay')}s | "
                f"In-flight: {ft.get('tasks_in_flight')} | Rescheduled: {resched}"
            )
        else:
            self.card_ft.set_value("No Faults", f"Failed tasks: {result.get('failed_tasks', 0)}")
            self.ft_summary_label.setText("No worker failures occurred during this run.")

        for ev in ft_events:
            item = QListWidgetItem(f"[t={ev.get('t', 0)}s] {ev.get('type')} | {ev}")
            color = TOKENS["danger"] if ev.get("type") in ("worker_killed", "worker_lost", "task_failed") else TOKENS["success"]
            item.setForeground(QColor(color))
            self.ft_events_list.addItem(item)

        self._render_distribution_chart(per_worker_done, worker_times)

    def _populate_live_workers_table(self, workers_state: Dict[str, Dict[str, Any]]) -> None:
        self.workers_table.setRowCount(0)
        alive_count = 0
        for wid in sorted(workers_state.keys()):
            info = workers_state[wid]
            status = info.get("status", "unknown")
            if status == "alive":
                alive_count += 1
            avail = "Available" if status == "alive" else "Offline"
            in_flight = info.get("in_flight", [])
            assigned = ", ".join(str(t) for t in in_flight) if in_flight else "Idle"
            self._append_worker_row(
                wid,
                status,
                avail,
                assigned,
                str(info.get("completed", 0)),
                str(info.get("failed", 0)),
                "-",
            )
        self.card_workers.set_value(str(len(workers_state)), f"Alive: {alive_count}")

    def _append_worker_row(
        self,
        wid: str,
        status: str,
        avail: str,
        assigned: str,
        completed: str,
        failed: str,
        active_time: str,
    ) -> None:
        row = self.workers_table.rowCount()
        self.workers_table.insertRow(row)
        vals = [wid, status, avail, assigned, completed, failed, active_time]
        for col, val in enumerate(vals):
            item = QTableWidgetItem(val)
            if col == 1:
                color = TOKENS["success"] if status in ("alive", "completed") else TOKENS["danger"]
                item.setForeground(QBrush(QColor(color)))
            if col in (4, 5, 6):
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.workers_table.setItem(row, col, item)

    def _render_distribution_chart(self, counts: Dict[str, int], worker_times: Dict[str, float]) -> None:
        wids = [w for w in sorted(counts.keys()) if w != "unassigned"]
        if not wids:
            self.chart_distribution.show_empty("No worker task distribution data for this run.")
            return

        def draw(fig):
            ax = fig.add_subplot(111)
            vals = [counts[w] for w in wids]
            bars = ax.bar(wids, vals, color=TOKENS["accent"], width=0.5)
            for bar, v in zip(bars, vals):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height(),
                    str(v),
                    ha="center",
                    va="bottom",
                    color=TOKENS["text"],
                    fontsize=9,
                    fontweight="bold",
                )
            style_axes(ax, xlabel="Worker ID", ylabel="Completed Tasks")
            ax.tick_params(axis="x", rotation=20)

        self.chart_distribution.draw_custom(draw)
