"""
Experiment History Screen.
SQLite-backed record browser with search, algorithm/mode filtering,
detail inspection, multi-experiment comparison, and CSV/PDF/JSON export.
"""
import json
from typing import Any, Dict, List

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.database import ExperimentDatabase
from core.exporter import ReportGenerator
from gui.theme import TOKENS, get_system_fixed_font
from gui.widgets import CardFrame, make_screen_header


class HistoryScreen(QWidget):
    """Persistent experiment history screen backed by ExperimentDatabase."""

    open_in_results = Signal(list)
    compare_selected = Signal(list)
    history_changed = Signal()

    def __init__(self, db: ExperimentDatabase, parent=None):
        super().__init__(parent)
        self.db = db
        self._records: List[Dict[str, Any]] = []
        self._setup_ui()
        self.refresh()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        layout.addWidget(
            make_screen_header(
                "Experiment History",
                "Search, filter, inspect, compare, and export persisted experiment runs.",
            )
        )

        # Filter & Search Toolbar
        filter_card = CardFrame("card")
        f_layout = QHBoxLayout(filter_card)
        f_layout.setContentsMargins(12, 10, 12, 10)
        f_layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by Experiment ID, algorithm, mode, status, or date...")
        self.search_input.textChanged.connect(self.refresh)
        f_layout.addWidget(self.search_input, 2)

        f_layout.addWidget(QLabel("Algorithm:"))
        self.algo_combo = QComboBox()
        self.algo_combo.addItem("All", "all")
        self.algo_combo.addItem("K-Means Clustering", "kmeans")
        self.algo_combo.addItem("Monte Carlo Simulation", "monte_carlo")
        self.algo_combo.currentIndexChanged.connect(self.refresh)
        f_layout.addWidget(self.algo_combo)

        f_layout.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("All", "all")
        self.mode_combo.addItem("Sequential", "sequential")
        self.mode_combo.addItem("Multicore", "multicore")
        self.mode_combo.addItem("Distributed", "distributed")
        self.mode_combo.currentIndexChanged.connect(self.refresh)
        f_layout.addWidget(self.mode_combo)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.refresh)
        f_layout.addWidget(self.refresh_btn)

        layout.addWidget(filter_card)

        # Splitter: Table + Details Inspector
        splitter = QSplitter(Qt.Vertical)
        layout.addWidget(splitter, 1)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Experiment ID", "Date & Time", "Algorithm", "Execution Mode",
            "Workers", "Time (s)", "Speedup", "Efficiency", "Status"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        splitter.addWidget(self.table)

        detail_card = CardFrame("card")
        d_layout = QVBoxLayout(detail_card)
        d_layout.setContentsMargins(12, 10, 12, 10)
        d_layout.setSpacing(6)
        d_hdr = QLabel("Selected Experiment Details")
        d_hdr.setProperty("role", "section")
        d_layout.addWidget(d_hdr)

        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        self.detail_text.setFont(get_system_fixed_font())
        self.detail_text.setPlaceholderText("Select one or more rows above to inspect details, compare, or export.")
        d_layout.addWidget(self.detail_text)
        splitter.addWidget(detail_card)
        splitter.setSizes([380, 200])

        # Footer Actions
        actions = QHBoxLayout()
        actions.setSpacing(8)

        self.btn_view = QPushButton("View in Results")
        self.btn_view.setProperty("role", "primary")
        self.btn_view.setEnabled(False)
        self.btn_view.clicked.connect(self._open_selected_in_results)
        actions.addWidget(self.btn_view)

        self.btn_compare = QPushButton("Compare Selected")
        self.btn_compare.setEnabled(False)
        self.btn_compare.clicked.connect(self._compare_selected)
        actions.addWidget(self.btn_compare)

        self.btn_export_csv = QPushButton("Export CSV")
        self.btn_export_csv.clicked.connect(self._export_csv)
        actions.addWidget(self.btn_export_csv)

        self.btn_export_pdf = QPushButton("Export PDF")
        self.btn_export_pdf.clicked.connect(self._export_pdf)
        actions.addWidget(self.btn_export_pdf)

        actions.addStretch()

        self.btn_delete = QPushButton("Delete Selected")
        self.btn_delete.setProperty("role", "destructive")
        self.btn_delete.setEnabled(False)
        self.btn_delete.clicked.connect(self._delete_selected)
        actions.addWidget(self.btn_delete)

        layout.addLayout(actions)

    def refresh(self) -> None:
        self._records = self.db.list_experiments(
            algorithm=self.algo_combo.currentData(),
            execution_mode=self.mode_combo.currentData(),
            search=self.search_input.text(),
        )
        self.table.setRowCount(0)
        for rec in self._records:
            row = self.table.rowCount()
            self.table.insertRow(row)
            perf = rec.get("performance") or {}
            spd = perf.get("speedup")
            eff = perf.get("efficiency")
            t = rec.get("execution_time")
            status = rec.get("status", "unknown")

            vals = [
                rec.get("experiment_id", "-"),
                rec.get("created_at", "-"),
                rec.get("algorithm", "").replace("_", " ").title(),
                rec.get("execution_mode", "").capitalize(),
                str(rec.get("workers", 1)),
                f"{t:.4f}" if isinstance(t, (int, float)) else "N/A",
                f"{spd:.2f}x" if isinstance(spd, (int, float)) else "N/A",
                f"{eff:.2f}" if isinstance(eff, (int, float)) else "N/A",
                status.upper(),
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if col in (4, 5, 6, 7):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if col == 8:
                    color = TOKENS["success"] if status == "ok" else (TOKENS["danger"] if status == "failed" else TOKENS["warning"])
                    item.setForeground(QBrush(QColor(color)))
                self.table.setItem(row, col, item)
        self._on_selection_changed()

    def _selected_records(self) -> List[Dict[str, Any]]:
        rows = sorted({idx.row() for idx in self.table.selectionModel().selectedRows()})
        return [self._records[r] for r in rows if 0 <= r < len(self._records)]

    def _on_selection_changed(self) -> None:
        sel = self._selected_records()
        has_sel = len(sel) > 0
        self.btn_view.setEnabled(has_sel)
        self.btn_compare.setEnabled(has_sel)
        self.btn_delete.setEnabled(has_sel)

        if not sel:
            self.detail_text.clear()
            return

        rec = sel[0]
        summary_view = {
            k: rec.get(k)
            for k in (
                "experiment_id", "batch_id", "created_at", "algorithm", "execution_mode",
                "status", "workers", "chunk_size", "scheduling", "load_balanced",
                "repetition", "seed", "execution_time", "comm_overhead", "iterations",
                "completed_tasks", "failed_tasks", "performance", "correctness",
                "dataset", "params", "stats", "events",
            )
        }
        self.detail_text.setPlainText(json.dumps(summary_view, indent=2, default=str))

    def _open_selected_in_results(self) -> None:
        sel = self._selected_records()
        if sel:
            self.open_in_results.emit(sel)

    def _compare_selected(self) -> None:
        sel = self._selected_records()
        if len(sel) == 1 and sel[0].get("batch_id"):
            # Load entire batch so user immediately sees cross-mode comparison
            batch = self.db.get_batch(sel[0]["batch_id"])
            self.compare_selected.emit(batch or sel)
        elif sel:
            self.compare_selected.emit(sel)

    def _export_target_records(self) -> List[Dict[str, Any]]:
        sel = self._selected_records()
        return sel if sel else self._records

    def _export_csv(self) -> None:
        target = self._export_target_records()
        if not target:
            QMessageBox.information(self, "No Records", "No experiment records available to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "experiment_history.csv", "CSV Files (*.csv)")
        if path:
            try:
                ReportGenerator.export_csv(target, path)
                QMessageBox.information(self, "Export Complete", f"Exported {len(target)} record(s) to:\n{path}")
            except Exception as exc:
                QMessageBox.critical(self, "Export Error", str(exc))

    def _export_pdf(self) -> None:
        target = self._export_target_records()
        if not target:
            QMessageBox.information(self, "No Records", "No experiment records available to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export PDF Report", "experiment_report.pdf", "PDF Files (*.pdf)")
        if path:
            try:
                cfg = target[0].get("_config") or {}
                ReportGenerator.export_pdf(path, target, cfg)
                QMessageBox.information(self, "Export Complete", f"PDF report generated:\n{path}")
            except Exception as exc:
                QMessageBox.critical(self, "Export Error", str(exc))

    def _delete_selected(self) -> None:
        sel = self._selected_records()
        if not sel:
            return
        reply = QMessageBox.question(
            self,
            "Delete Experiments",
            f"Delete {len(sel)} selected experiment record(s) from history?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.db.delete_experiments([r["experiment_id"] for r in sel])
            self.refresh()
            self.history_changed.emit()
