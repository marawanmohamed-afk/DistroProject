"""
Screen 2: Live Monitor
Displays real-time progress, system metrics, and events during experiment execution.
"""
import time
from typing import Dict, Any, List, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QFormLayout,
    QProgressBar, QLabel, QPushButton, QListWidget, QListWidgetItem,
    QSplitter, QFrame, QSizePolicy
)
from PySide6.QtCore import Signal, Slot, Qt, QTimer
from PySide6.QtGui import QFont, QColor, QFontDatabase

from gui.theme import get_system_fixed_font


class MetricLabel(QLabel):
    """Label that displays a metric with value and unit."""
    
    def __init__(self, title: str, unit: str = "", parent=None, format_spec: str = ".2f"):
        super().__init__(parent)
        self.title = title
        self.unit = unit
        self.value = 0.0
        self.format_spec = format_spec
        self._update_text()
        
        self.setObjectName("MetricLabel")
        self.setFont(get_system_fixed_font())
        self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.setMinimumWidth(120)
    
    def set_value(self, value: float):
        self.value = value
        self._update_text()
    
    def _update_text(self):
        val = self.value
        if self.format_spec == "d":
            val = int(val)
        if self.unit:
            self.setText(f"{val:{self.format_spec}} {self.unit}")
        else:
            self.setText(f"{val:{self.format_spec}}")


class MonitorScreen(QWidget):
    """Live monitoring screen during experiment execution."""
    
    # Signals
    stop_requested = Signal()
    kill_worker_requested = Signal()
    back_requested = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_mode = ""
        self.mode_index = 0
        self.total_modes = 0
        self.start_time = 0
        self.elapsed_timer = QTimer()
        self.elapsed_timer.timeout.connect(self._update_elapsed)
        
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self):
        """Build the UI layout."""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        # Header with mode info
        header_layout = QHBoxLayout()
        
        self.mode_label = QLabel("Ready")
        self.mode_label.setProperty("role", "heading")
        header_layout.addWidget(self.mode_label)
        
        header_layout.addStretch()
        
        main_layout.addLayout(header_layout)
        
        # Main content splitter
        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter, 1)
        
        # Left panel: Metrics
        left_widget = self._create_metrics_panel()
        splitter.addWidget(left_widget)
        
        # Right panel: Progress + Events
        right_widget = self._create_progress_panel()
        splitter.addWidget(right_widget)
        
        splitter.setSizes([400, 500])
        
        # Control buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        self.stop_btn = QPushButton("Stop Experiment")
        self.stop_btn.setMinimumHeight(36)
        self.stop_btn.setProperty("role", "destructive")
        button_layout.addWidget(self.stop_btn)
        
        self.kill_worker_btn = QPushButton("Kill Worker (Distributed)")
        self.kill_worker_btn.setMinimumHeight(36)
        self.kill_worker_btn.setEnabled(False)
        self.kill_worker_btn.setProperty("role", "warning")
        button_layout.addWidget(self.kill_worker_btn)
        
        self.back_btn = QPushButton("Back to Config")
        self.back_btn.setMinimumHeight(36)
        self.back_btn.setEnabled(False)
        button_layout.addWidget(self.back_btn)
        
        main_layout.addLayout(button_layout)
    
    def _create_metrics_panel(self) -> QWidget:
        """Create left panel with system metrics."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        # Progress bar
        progress_group = QGroupBox("Progress")
        progress_layout = QVBoxLayout(progress_group)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%p%")
        self.progress_bar.setMinimumHeight(28)
        progress_layout.addWidget(self.progress_bar)
        
        self.iteration_label = QLabel("Waiting to start...")
        self.iteration_label.setAlignment(Qt.AlignCenter)
        self.iteration_label.setProperty("role", "muted")
        progress_layout.addWidget(self.iteration_label)
        
        layout.addWidget(progress_group)
        
        # System metrics
        sys_group = QGroupBox("System Resources")
        sys_layout = QFormLayout(sys_group)
        
        self.cpu_current = MetricLabel("CPU Current", "%")
        self.cpu_avg = MetricLabel("CPU Average", "%")
        sys_layout.addRow("CPU Current (%):", self.cpu_current)
        sys_layout.addRow("CPU Average (%):", self.cpu_avg)
        
        self.ram_percent = MetricLabel("RAM Usage", "%")
        self.ram_used = MetricLabel("RAM Used", "MB")
        self.ram_peak = MetricLabel("Peak RAM", "MB")
        sys_layout.addRow("RAM Usage (%):", self.ram_percent)
        sys_layout.addRow("RAM Used (MB):", self.ram_used)
        sys_layout.addRow("Peak RAM (MB):", self.ram_peak)
        
        layout.addWidget(sys_group)
        
        # Worker/Task metrics
        worker_group = QGroupBox("Workers && Tasks")
        worker_layout = QFormLayout(worker_group)
        
        self.active_workers = MetricLabel("Active Workers", "", format_spec="d")
        self.completed_tasks = MetricLabel("Completed Tasks", "", format_spec="d")
        self.failed_tasks = MetricLabel("Failed Tasks", "", format_spec="d")
        self.total_tasks = MetricLabel("Total Tasks", "", format_spec="d")
        
        worker_layout.addRow("Active:", self.active_workers)
        worker_layout.addRow("Completed:", self.completed_tasks)
        worker_layout.addRow("Failed:", self.failed_tasks)
        worker_layout.addRow("Total:", self.total_tasks)
        
        layout.addWidget(worker_group)
        
        # Time
        time_group = QGroupBox("Time")
        time_layout = QFormLayout(time_group)
        
        self.elapsed_label = QLabel("00:00:00")
        elapsed_font = get_system_fixed_font()
        elapsed_font.setPointSize(14)
        elapsed_font.setBold(True)
        self.elapsed_label.setFont(elapsed_font)
        self.elapsed_label.setAlignment(Qt.AlignRight)
        time_layout.addRow("Elapsed:", self.elapsed_label)
        
        layout.addWidget(time_group)
        
        layout.addStretch()
        return widget
    
    def _create_progress_panel(self) -> QWidget:
        """Create right panel with detailed progress and events log."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        # Current iteration details
        self.iter_group = QGroupBox("Current Iteration")
        iter_layout = QFormLayout(self.iter_group)
        
        self.current_iter = QLabel("-")
        self.max_iter = QLabel("-")
        self.chunks_done = QLabel("-")
        self.total_chunks = QLabel("-")
        self.sse_label = QLabel("-")
        self.converged_label = QLabel("-")
        
        iter_layout.addRow("Iteration:", self.current_iter)
        iter_layout.addRow("Max Iterations:", self.max_iter)
        iter_layout.addRow("Chunks Done:", self.chunks_done)
        iter_layout.addRow("Total Chunks:", self.total_chunks)
        iter_layout.addRow("SSE (Inertia):", self.sse_label)
        iter_layout.addRow("Converged:", self.converged_label)
        
        layout.addWidget(self.iter_group)
        
        # Events log
        events_group = QGroupBox("Events Log")
        events_layout = QVBoxLayout(events_group)
        
        self.events_list = QListWidget()
        events_font = get_system_fixed_font()
        events_font.setPointSize(9)
        self.events_list.setFont(events_font)
        self.events_list.setAlternatingRowColors(True)
        self.events_list.setObjectName("events_list")
        events_layout.addWidget(self.events_list)
        
        layout.addWidget(events_group, 1)
        
        return widget
    
    def _connect_signals(self):
        """Connect button signals."""
        self.stop_btn.clicked.connect(self.stop_requested.emit)
        self.kill_worker_btn.clicked.connect(self.kill_worker_requested.emit)
        self.back_btn.clicked.connect(self.back_requested.emit)
    
    def start_monitoring(self, modes: List[str], algorithm: str = "kmeans"):
        """Start monitoring for a new experiment run."""
        self.total_modes = len(modes)
        self.mode_index = 0
        self.current_mode = modes[0] if modes else ""
        self.current_algorithm = algorithm
        self.start_time = time.time()
        
        self._reset_metrics()
        self._update_mode_display()
        
        # Hide iteration group for Monte Carlo (no iterations)
        is_kmeans = (algorithm == "kmeans")
        self.iter_group.setVisible(is_kmeans)
        
        self.elapsed_timer.start(1000)  # Update every second
        
        self.stop_btn.setEnabled(True)
        self.back_btn.setEnabled(False)
    
    def stop_monitoring(self):
        """Stop monitoring."""
        self.elapsed_timer.stop()
        self.stop_btn.setEnabled(False)
        self.kill_worker_btn.setEnabled(False)
        self.back_btn.setEnabled(True)
    
    def set_mode(self, mode: str, index: int, total: int):
        """Update current mode being executed."""
        self.current_mode = mode
        self.mode_index = index
        self.total_modes = total
        self._update_mode_display()
        self._reset_mode_metrics()
        self._add_event(f"Mode started: {mode.capitalize()} ({index + 1}/{total})")
    
    def _update_mode_display(self):
        """Update mode label in header."""
        if self.total_modes > 1:
            self.mode_label.setText(f"Running: {self.current_mode.capitalize()} ({self.mode_index + 1}/{self.total_modes})")
        else:
            self.mode_label.setText(f"Running: {self.current_mode.capitalize()}")
    
    def _reset_metrics(self):
        """Reset all metrics to zero."""
        self.progress_bar.setValue(0)
        self.iteration_label.setText("Initializing...")
        
        self.cpu_current.set_value(0)
        self.cpu_avg.set_value(0)
        self.ram_percent.set_value(0)
        self.ram_used.set_value(0)
        self.ram_peak.set_value(0)
        
        self.active_workers.set_value(0)
        self.completed_tasks.set_value(0)
        self.failed_tasks.set_value(0)
        self.total_tasks.set_value(0)
        
        self.current_iter.setText("-")
        self.max_iter.setText("-")
        self.chunks_done.setText("-")
        self.total_chunks.setText("-")
        self.sse_label.setText("-")
        self.converged_label.setText("-")
        
        self.events_list.clear()
    
    def _reset_mode_metrics(self):
        """Reset metrics for new mode (keep elapsed time)."""
        self.progress_bar.setValue(0)
        self.iteration_label.setText("Starting...")
        
        self.completed_tasks.set_value(0)
        self.failed_tasks.set_value(0)
    
    def _update_elapsed(self):
        """Update elapsed time display."""
        elapsed = time.time() - self.start_time
        hours = int(elapsed // 3600)
        minutes = int((elapsed % 3600) // 60)
        seconds = int(elapsed % 60)
        self.elapsed_label.setText(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
    
    @Slot(dict)
    def update_metrics(self, metrics: Dict[str, Any]):
        """Update all metrics from SystemMonitor data."""
        # Progress (only progress bar, not duplicate label in header)
        progress = metrics.get("progress", 0)
        self.progress_bar.setValue(int(progress * 100))
        
        # CPU
        self.cpu_current.set_value(metrics.get("cpu_percent", 0))
        self.cpu_avg.set_value(metrics.get("cpu_percent_avg", 0))
        
        # RAM
        self.ram_percent.set_value(metrics.get("ram_percent", 0))
        self.ram_used.set_value(metrics.get("ram_used_mb", 0))
        self.ram_peak.set_value(metrics.get("peak_memory_mb", 0))
        
        # Workers & Tasks
        self.active_workers.set_value(metrics.get("active_workers", 0))
        self.completed_tasks.set_value(metrics.get("completed_tasks", 0))
        self.failed_tasks.set_value(metrics.get("failed_tasks", 0))
        self.total_tasks.set_value(metrics.get("total_tasks", 0))
        
        # Iteration info (K-Means)
        if "iteration" in metrics:
            self.current_iter.setText(str(metrics["iteration"]))
        if "max_iter" in metrics:
            self.max_iter.setText(str(metrics["max_iter"]))
        if "chunks_done" in metrics:
            self.chunks_done.setText(str(metrics["chunks_done"]))
        if "n_chunks" in metrics:
            self.total_chunks.setText(str(metrics["n_chunks"]))
        if "sse" in metrics:
            self.sse_label.setText(f"{metrics['sse']:.2f}")
        if "converged" in metrics:
            self.converged_label.setText("Yes" if metrics["converged"] else "No")
        
        # Task-based progress label (Monte Carlo)
        if "total_tasks" in metrics and metrics["total_tasks"] > 0:
            done = metrics.get("completed_tasks", 0) + metrics.get("failed_tasks", 0)
            self.iteration_label.setText(f"Tasks: {done}/{metrics['total_tasks']}")
        
        # Events
        current_event = metrics.get("current_event")
        if current_event:
            self._add_event(current_event, metrics)
        
        # Enable kill worker button for distributed mode (only change if value differs)
        should_enable = (
            self.current_mode == "distributed" and metrics.get("active_workers", 0) >= 2
        )
        if self.kill_worker_btn.isEnabled() != should_enable:
            self.kill_worker_btn.setEnabled(should_enable)
    
    def _add_event(self, event_type: str, metrics: Dict[str, Any] = None):
        """Add event to log with timestamp."""
        elapsed = time.time() - self.start_time
        hours = int(elapsed // 3600)
        minutes = int((elapsed % 3600) // 60)
        seconds = int(elapsed % 60)
        timestamp = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        
        # Format event message - human readable
        if event_type == "task_done":
            algo = metrics.get("algorithm", "")
            if algo == "kmeans":
                msg = f"Task completed (Iteration {metrics.get('iteration', '?')}/{metrics.get('max_iter', '?')}, Chunk {metrics.get('chunks_done', '?')}/{metrics.get('n_chunks', '?')})"
            else:
                msg = f"Task completed (Tasks {metrics.get('completed_tasks', '?')}/{metrics.get('total_tasks', '?')})"
        elif event_type == "iteration_done":
            msg = f"Iteration completed (SSE: {metrics.get('sse', 0):.2f}, Converged: {metrics.get('converged', False)})"
        elif event_type == "worker_killed":
            msg = f"Worker killed (Worker: {metrics.get('worker_id', '?')}, Tasks in flight: {metrics.get('tasks_in_flight', [])})"
        elif event_type == "worker_lost":
            msg = f"Worker lost (Worker: {metrics.get('worker_id', '?')}, Detection delay: {metrics.get('detected_after', '?')}s)"
        elif event_type == "task_rescheduled":
            msg = f"Task rescheduled (Task {metrics.get('task_id', '?')} moved from {metrics.get('from_worker', '?')} to {metrics.get('to_worker', '?')})"
        elif event_type == "execution_completed":
            msg = f"Execution completed (Completed: {metrics.get('completed_tasks', '?')}, Failed: {metrics.get('failed_tasks', '?')})"
        else:
            msg = event_type
        
        msg = f"[{timestamp}] {msg}"
        
        item = QListWidgetItem(msg)
        
        # Color code events using theme semantic colors (via foreground role)
        if "killed" in event_type or "lost" in event_type or "failed" in event_type:
            item.setForeground(QColor("#c0392b"))  # danger
        elif "rescheduled" in event_type or "joined" in event_type:
            item.setForeground(QColor("#27ae60"))  # success
        elif "completed" in event_type:
            item.setForeground(QColor("#2980b9"))  # info
        
        self.events_list.addItem(item)
        
        # Cap at 500 items
        if self.events_list.count() > 500:
            self.events_list.takeItem(0)
        
        self.events_list.scrollToBottom()
    
    def experiment_completed(self, results: List[Dict[str, Any]]):
        """Called when all modes complete."""
        self.elapsed_timer.stop()
        self.progress_bar.setValue(100)
        self.iteration_label.setText("All modes completed")
        self.mode_label.setText("Completed")
        
        self._add_event("All modes completed")
        
        self.stop_btn.setEnabled(False)
        self.kill_worker_btn.setEnabled(False)
        self.back_btn.setEnabled(True)
    
    def experiment_stopped(self):
        """Called when user stops experiment."""
        self.elapsed_timer.stop()
        self.iteration_label.setText("Stopped by user")
        self.mode_label.setText("Stopped")
        self._add_event("Experiment stopped by user")
        
        self.stop_btn.setEnabled(False)
        self.kill_worker_btn.setEnabled(False)
        self.back_btn.setEnabled(True)
    
    def experiment_error(self, error: str):
        """Called when experiment fails."""
        self.elapsed_timer.stop()
        self.iteration_label.setText(f"Error: {error}")
        self.mode_label.setText(f"Error: {error}")
        self._add_event(f"ERROR: {error}")
        
        self.stop_btn.setEnabled(False)
        self.kill_worker_btn.setEnabled(False)
        self.back_btn.setEnabled(True)