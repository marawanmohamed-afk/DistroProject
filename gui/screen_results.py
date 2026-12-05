"""
Screen 3: Results
Displays charts, history table, and export options.
"""
import json
import os
from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QTableView,
    QPushButton, QFileDialog, QMessageBox, QHeaderView,
    QAbstractItemView, QGroupBox, QFormLayout, QLabel,
    QSplitter, QFrame
)
from PySide6.QtCore import Signal, Qt, QAbstractTableModel, QModelIndex, QSortFilterProxyModel
from PySide6.QtGui import QFont, QColor, QBrush

from gui.chart_widgets import ChartTabWidget, ChartWidget
from gui.theme import get_system_fixed_font
from engines.results import (
    plot_execution_time, plot_speedup, plot_efficiency, plot_worker_timeline,
    analyze_results, export_results_csv
)
from engines.report import export_json, build_pdf


class ResultsTableModel(QAbstractTableModel):
    """Table model for experiment results history."""
    
    COLUMNS = [
        ("algorithm", "Algorithm"),
        ("execution_mode", "Mode"),
        ("workers", "Workers"),
        ("chunk_size", "Chunk Size"),
        ("scheduling", "Scheduling"),
        ("load_balanced", "Load Balanced"),
        ("repetition", "Rep"),
        ("execution_time", "Time (s)"),
        ("speedup", "Speedup"),
        ("efficiency", "Efficiency"),
        ("peak_memory_mb", "Peak RAM (MB)"),
        ("cpu_percent_avg", "CPU Avg (%)"),
        ("status", "Status"),
        ("correct", "Correct"),
    ]
    
    def __init__(self, results: List[Dict[str, Any]] = None):
        super().__init__()
        self.results = results or []
    
    def rowCount(self, parent=QModelIndex()) -> int:
        return len(self.results)
    
    def columnCount(self, parent=QModelIndex()) -> int:
        return len(self.COLUMNS)
    
    def headerData(self, section: int, orientation: Qt.Orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.COLUMNS[section][1]
        return super().headerData(section, orientation, role)
    
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        
        row = index.row()
        col = index.column()
        result = self.results[row]
        key = self.COLUMNS[col][0]
        
        if role == Qt.DisplayRole:
            return self._format_value(result, key)
        
        elif role == Qt.ForegroundRole:
            return self._format_color(result, key)
        
        elif role == Qt.TextAlignmentRole:
            if key in ("workers", "chunk_size", "repetition", "execution_time", 
                       "speedup", "efficiency", "peak_memory_mb", "cpu_percent_avg"):
                return Qt.AlignRight | Qt.AlignVCenter
            return Qt.AlignLeft | Qt.AlignVCenter
        
        return None
    
    def _format_value(self, result: Dict[str, Any], key: str) -> str:
        """Format a result value for display."""
        if key == "algorithm":
            return result.get("algorithm", "").replace("_", " ").title()
        
        elif key == "execution_mode":
            return result.get("execution_mode", "").capitalize()
        
        elif key == "workers":
            workers = result.get("workers", 1)
            return str(workers) if workers > 1 else "1 (seq)"
        
        elif key == "chunk_size":
            cs = result.get("chunk_size")
            return str(cs) if cs else "N/A"
        
        elif key == "scheduling":
            sched = result.get("scheduling")
            return sched.capitalize() if sched else "N/A"
        
        elif key == "load_balanced":
            return "Yes" if result.get("load_balanced") else "No"
        
        elif key == "repetition":
            return str(result.get("repetition", 1))
        
        elif key == "execution_time":
            t = result.get("execution_time")
            return f"{t:.3f}" if t is not None else "N/A"
        
        elif key == "speedup":
            perf = result.get("performance", {})
            s = perf.get("speedup")
            return f"{s:.2f}" if s is not None else "N/A"
        
        elif key == "efficiency":
            perf = result.get("performance", {})
            e = perf.get("efficiency")
            return f"{e:.2f}" if e is not None else "N/A"
        
        elif key == "peak_memory_mb":
            perf = result.get("performance", {})
            m = perf.get("peak_memory_mb")
            return f"{m:.1f}" if m is not None else "N/A"
        
        elif key == "cpu_percent_avg":
            perf = result.get("performance", {})
            c = perf.get("cpu_percent_avg")
            return f"{c:.1f}" if c is not None else "N/A"
        
        elif key == "status":
            return result.get("status", "unknown").capitalize()
        
        elif key == "correct":
            corr = result.get("correctness", {})
            matches = corr.get("matches_sequential")
            if matches is True:
                return "Yes"
            elif matches is False:
                return "No"
            return "N/A"
        
        return "N/A"
    
    def _format_color(self, result: Dict[str, Any], key: str) -> QBrush:
        """Color code certain columns using theme semantic colors."""
        if key == "status":
            status = result.get("status", "")
            if status == "ok":
                return QBrush(QColor("#27ae60"))      # success
            elif status == "failed":
                return QBrush(QColor("#c0392b"))      # danger
            elif status == "stopped":
                return QBrush(QColor("#e67e22"))      # warning
        
        elif key == "correct":
            corr = result.get("correctness", {})
            matches = corr.get("matches_sequential")
            if matches is True:
                return QBrush(QColor("#27ae60"))      # success
            elif matches is False:
                return QBrush(QColor("#c0392b"))      # danger
        
        elif key == "speedup":
            perf = result.get("performance", {})
            s = perf.get("speedup")
            if s is not None:
                if s >= 1.5:
                    return QBrush(QColor("#27ae60"))      # success
                elif s >= 1.0:
                    return QBrush(QColor("#2980b9"))      # info
                else:
                    return QBrush(QColor("#c0392b"))      # danger
        
        return QBrush(QColor("#212529"))  # text
    
    def add_result(self, result: Dict[str, Any]):
        """Add a new result row."""
        self.beginInsertRows(QModelIndex(), len(self.results), len(self.results))
        self.results.append(result)
        self.endInsertRows()
    
    def clear_results(self):
        """Clear all results."""
        self.beginResetModel()
        self.results.clear()
        self.endResetModel()
    
    def get_all_results(self) -> List[Dict[str, Any]]:
        return self.results


class ResultsScreen(QWidget):
    """Results screen with charts, history, and export."""
    
    # Signals
    back_requested = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.results_history: List[Dict[str, Any]] = []
        self.current_config: Dict[str, Any] = {}
        
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self):
        """Build the UI layout."""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        # Header
        header_layout = QHBoxLayout()
        
        self.back_btn = QPushButton("Back to Config")
        self.back_btn.setMinimumHeight(36)
        self.back_btn.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(self.back_btn)
        
        title = QLabel("Results")
        title.setProperty("role", "heading")
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        self.summary_label = QLabel("No results yet")
        self.summary_label.setProperty("role", "muted")
        header_layout.addWidget(self.summary_label)
        
        main_layout.addLayout(header_layout)
        
        # Main tab widget
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs, 1)
        
        # Tab 1: Charts
        self.charts_tab = self._create_charts_tab()
        self.tabs.addTab(self.charts_tab, "Charts")
        
        # Tab 2: History
        self.history_tab = self._create_history_tab()
        self.tabs.addTab(self.history_tab, "History")
        
        # Tab 3: Export
        self.export_tab = self._create_export_tab()
        self.tabs.addTab(self.export_tab, "Export")
    
    def _create_charts_tab(self) -> QWidget:
        """Create charts tab with 4 sub-tabs."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.chart_tabs = QTabWidget()
        layout.addWidget(self.chart_tabs)
        
        # Chart 1: Execution Time
        self.exec_time_chart = ChartWidget(show_toolbar=True)
        self.chart_tabs.addTab(self.exec_time_chart, "Execution Time")
        
        # Chart 2: Speedup
        self.speedup_chart = ChartWidget(show_toolbar=True)
        self.chart_tabs.addTab(self.speedup_chart, "Speedup")
        
        # Chart 3: Efficiency
        self.efficiency_chart = ChartWidget(show_toolbar=True)
        self.chart_tabs.addTab(self.efficiency_chart, "Efficiency")
        
        # Chart 4: Worker Timeline - wrapped in QScrollArea (vertical first)
        self.timeline_chart = ChartWidget(show_toolbar=True)
        from PySide6.QtWidgets import QScrollArea
        timeline_scroll = QScrollArea()
        timeline_scroll.setWidgetResizable(True)
        timeline_scroll.setWidget(self.timeline_chart)
        timeline_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        timeline_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.chart_tabs.addTab(timeline_scroll, "Worker Timeline")
        
        return widget
    
    def _create_history_tab(self) -> QWidget:
        """Create history table tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Table view
        self.table_model = ResultsTableModel()
        self.proxy_model = QSortFilterProxyModel()
        self.proxy_model.setSourceModel(self.table_model)
        
        self.table_view = QTableView()
        self.table_view.setModel(self.proxy_model)
        self.table_view.setSortingEnabled(True)
        self.table_view.setAlternatingRowColors(True)
        self.table_view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_view.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table_view.horizontalHeader().setStretchLastSection(True)
        self.table_view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table_view.verticalHeader().setVisible(False)
        
        layout.addWidget(self.table_view)
        
        # Table controls
        controls_layout = QHBoxLayout()
        
        self.clear_history_btn = QPushButton("Clear History")
        self.clear_history_btn.clicked.connect(self._clear_history)
        controls_layout.addWidget(self.clear_history_btn)
        
        controls_layout.addStretch()
        
        layout.addLayout(controls_layout)
        
        return widget
    
    def _create_export_tab(self) -> QWidget:
        """Create export options tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(15)
        layout.setAlignment(Qt.AlignTop)
        
        # Export group
        export_group = QGroupBox("Export Results")
        export_layout = QFormLayout(export_group)
        export_layout.setSpacing(12)
        export_layout.setLabelAlignment(Qt.AlignRight)
        
        # Export CSV
        self.export_csv_btn = QPushButton("Export CSV")
        self.export_csv_btn.setMinimumHeight(40)
        self.export_csv_btn.setMinimumWidth(180)
        self.export_csv_btn.setToolTip("Export all results to CSV file")
        self.export_csv_btn.setEnabled(False)
        export_layout.addRow("Export CSV:", self.export_csv_btn)
        
        csv_desc = QLabel("Exports all result fields as CSV (nested objects as JSON strings)")
        csv_desc.setProperty("role", "muted")
        export_layout.addRow("", csv_desc)
        
        # Export JSON
        self.export_json_btn = QPushButton("Export JSON")
        self.export_json_btn.setMinimumHeight(40)
        self.export_json_btn.setMinimumWidth(180)
        self.export_json_btn.setToolTip("Export all results as JSON file")
        self.export_json_btn.setEnabled(False)
        export_layout.addRow("Export JSON:", self.export_json_btn)
        
        json_desc = QLabel("Exports complete result dictionaries as formatted JSON")
        json_desc.setProperty("role", "muted")
        export_layout.addRow("", json_desc)
        
        # Export PDF Report
        self.export_pdf_btn = QPushButton("Export PDF Report")
        self.export_pdf_btn.setMinimumHeight(40)
        self.export_pdf_btn.setMinimumWidth(180)
        self.export_pdf_btn.setToolTip("Generate full PDF performance report")
        self.export_pdf_btn.setEnabled(False)
        self.export_pdf_btn.setProperty("role", "primary")
        export_layout.addRow("Export PDF:", self.export_pdf_btn)
        
        pdf_desc = QLabel("Generates formatted PDF report with charts, tables, and analysis")
        pdf_desc.setProperty("role", "muted")
        export_layout.addRow("", pdf_desc)
        
        layout.addWidget(export_group)
        
        # Current config display
        config_group = QGroupBox("Current Run Configuration")
        self.config_layout = QFormLayout(config_group)
        
        self.config_labels = {}
        fixed_font = get_system_fixed_font()
        for key, label in [
            ("algorithm", "Algorithm"),
            ("execution_modes", "Modes"),
            ("workers", "Workers"),
            ("chunk_size", "Chunk Size"),
            ("scheduling", "Scheduling"),
            ("load_balanced", "Load Balanced"),
            ("repetitions", "Repetitions"),
            ("seed", "Seed"),
        ]:
            lbl = QLabel("-")
            lbl.setFont(fixed_font)
            self.config_labels[key] = lbl
            self.config_layout.addRow(f"{label}:", lbl)
        
        layout.addWidget(config_group)
        
        layout.addStretch()
        
        return widget
    
    def _connect_signals(self):
        """Connect export buttons."""
        self.export_csv_btn.clicked.connect(self._export_csv)
        self.export_json_btn.clicked.connect(self._export_json)
        self.export_pdf_btn.clicked.connect(self._export_pdf)
    
    def add_results(self, results: List[Dict[str, Any]], config: Dict[str, Any]):
        """Add new results from experiment run."""
        self.results_history.extend(results)
        self.current_config = config
        
        # Update table
        for result in results:
            self.table_model.add_result(result)
        
        # Update charts
        self._update_charts()
        
        # Update summary
        self._update_summary()
        
        # Update config display
        self._update_config_display()
        
        # Enable export buttons
        self.export_csv_btn.setEnabled(True)
        self.export_json_btn.setEnabled(True)
        self.export_pdf_btn.setEnabled(True)
    
    def _update_charts(self):
        """Refresh all charts with current history."""
        try:
            # Analyze results to fill performance/correctness
            analyzed = analyze_results(self.results_history.copy())
            
            # Execution Time chart
            fig = plot_execution_time(analyzed)
            self.exec_time_chart.update_chart(fig)
            
            # Speedup chart
            fig = plot_speedup(analyzed)
            self.speedup_chart.update_chart(fig)
            
            # Efficiency chart
            fig = plot_efficiency(analyzed)
            self.efficiency_chart.update_chart(fig)
            
            # Worker Timeline - show for first parallel result
            parallel_results = [r for r in analyzed 
                              if r.get("execution_mode") != "sequential" and r.get("status") == "ok"]
            if parallel_results:
                fig = plot_worker_timeline(parallel_results[0])
                self.timeline_chart.update_chart(fig)
            else:
                self.timeline_chart.clear()
                
        except Exception as e:
            print(f"Chart update error: {e}")
    
    def _update_summary(self):
        """Update summary label."""
        total = len(self.results_history)
        ok = sum(1 for r in self.results_history if r.get("status") == "ok")
        failed = sum(1 for r in self.results_history if r.get("status") == "failed")
        stopped = sum(1 for r in self.results_history if r.get("status") == "stopped")
        
        self.summary_label.setText(f"Total: {total}  |  OK: {ok}  |  Failed: {failed}  |  Stopped: {stopped}")
    
    def _update_config_display(self):
        """Update configuration display."""
        c = self.current_config
        
        self.config_labels["algorithm"].setText(c.get("algorithm", "").replace("_", " ").title())
        self.config_labels["execution_modes"].setText(", ".join(c.get("execution_modes", [])))
        self.config_labels["workers"].setText(str(c.get("workers", "-")))
        self.config_labels["chunk_size"].setText(str(c.get("chunk_size", "-")))
        self.config_labels["scheduling"].setText(c.get("scheduling", "-").replace("_", " ").title())
        self.config_labels["load_balanced"].setText("Yes" if c.get("load_balanced") else "No")
        self.config_labels["repetitions"].setText(str(c.get("repetitions", "-")))
        self.config_labels["seed"].setText(str(c.get("seed", "-")))
    
    def _clear_history(self):
        """Clear all history."""
        reply = QMessageBox.question(
            self, "Clear History",
            "Are you sure you want to clear all results history?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.results_history.clear()
            self.table_model.clear_results()
            self.exec_time_chart.clear()
            self.speedup_chart.clear()
            self.efficiency_chart.clear()
            self.timeline_chart.clear()
            self._update_summary()
            self.export_csv_btn.setEnabled(False)
            self.export_json_btn.setEnabled(False)
            self.export_pdf_btn.setEnabled(False)
    
    def _export_csv(self):
        """Export results to CSV."""
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", "benchmark_results.csv", "CSV Files (*.csv)"
        )
        if path:
            try:
                export_results_csv(self.results_history, path)
                QMessageBox.information(self, "Export Successful", f"Results exported to:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", f"Failed to export CSV:\n{str(e)}")
    
    def _export_json(self):
        """Export results to JSON."""
        path, _ = QFileDialog.getSaveFileName(
            self, "Export JSON", "benchmark_results.json", "JSON Files (*.json)"
        )
        if path:
            try:
                export_json(self.results_history, path)
                QMessageBox.information(self, "Export Successful", f"Results exported to:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", f"Failed to export JSON:\n{str(e)}")
    
    def _export_pdf(self):
        """Export PDF report."""
        path, _ = QFileDialog.getSaveFileName(
            self, "Export PDF Report", "performance_report.pdf", "PDF Files (*.pdf)"
        )
        if path:
            try:
                build_pdf(path, self.results_history, self.current_config)
                QMessageBox.information(self, "Export Successful", f"PDF report generated:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", f"Failed to generate PDF:\n{str(e)}")
    
    def clear_all(self):
        """Clear all results (called when starting new experiment)."""
        self.results_history.clear()
        self.table_model.clear_results()
        self.exec_time_chart.clear()
        self.speedup_chart.clear()
        self.efficiency_chart.clear()
        self.timeline_chart.clear()
        self._update_summary()
        self.export_csv_btn.setEnabled(False)
        self.export_json_btn.setEnabled(False)
        self.export_pdf_btn.setEnabled(False)
        for lbl in self.config_labels.values():
            lbl.setText("-")