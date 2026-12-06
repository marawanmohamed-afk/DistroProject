"""
Experiment Configuration Screen.
Supports algorithm-specific dynamic parameters (K-Means & Monte Carlo),
all 3 execution modes (Sequential, Multiprocessing, Dask Distributed),
scheduling/load-balancing, live ConfigurationValidator feedback,
configuration summary, and reset controls.
"""
from typing import Any, Dict, List

import psutil
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from core.algorithm_factory import AlgorithmFactory
from core.validator import ConfigurationValidator
from gui.theme import TOKENS, get_system_fixed_font
from gui.widgets import CardFrame, StatusBadge, make_screen_header


class ConfigScreen(QWidget):
    """Interactive experiment configuration screen."""

    start_experiment = Signal(dict)
    stop_experiment = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = False
        self._setup_ui()
        self._connect_signals()
        self.reset_defaults()

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 18, 20, 16)
        main_layout.setSpacing(12)

        main_layout.addWidget(
            make_screen_header(
                "Experiment Configuration",
                "Configure computational parameters, execution engines, scheduling strategy, and fault-tolerance options.",
            )
        )

        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter, 1)

        # Left side: Scrollable parameter form
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        form_container = QWidget()
        self.form_layout = QVBoxLayout(form_container)
        self.form_layout.setContentsMargins(0, 0, 10, 0)
        self.form_layout.setSpacing(12)
        scroll.setWidget(form_container)
        splitter.addWidget(scroll)

        self.algorithm_group = self._create_algorithm_group()
        self.form_layout.addWidget(self.algorithm_group)

        self.kmeans_group = self._create_kmeans_group()
        self.form_layout.addWidget(self.kmeans_group)

        self.mc_group = self._create_monte_carlo_group()
        self.form_layout.addWidget(self.mc_group)

        self.modes_group = self._create_modes_group()
        self.form_layout.addWidget(self.modes_group)

        self.parallel_group = self._create_parallel_group()
        self.form_layout.addWidget(self.parallel_group)

        self.run_group = self._create_run_group()
        self.form_layout.addWidget(self.run_group)
        self.form_layout.addStretch()

        # Right side: Live Configuration Summary & Validation
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(12)

        summary_card = CardFrame("card")
        s_layout = QVBoxLayout(summary_card)
        s_layout.setContentsMargins(16, 16, 16, 16)
        s_layout.setSpacing(10)

        hdr_row = QHBoxLayout()
        hdr_lbl = QLabel("Configuration Summary")
        hdr_lbl.setProperty("role", "section")
        hdr_row.addWidget(hdr_lbl)
        hdr_row.addStretch()
        self.valid_badge = StatusBadge("Valid", "success")
        hdr_row.addWidget(self.valid_badge)
        s_layout.addLayout(hdr_row)

        self.summary_label = QLabel("")
        self.summary_label.setFont(get_system_fixed_font())
        self.summary_label.setWordWrap(True)
        self.summary_label.setStyleSheet(
            f"background-color: {TOKENS['surface_alt']}; border: 1px solid {TOKENS['border']}; "
            "border-radius: 8px; padding: 12px; line-height: 1.5;"
        )
        s_layout.addWidget(self.summary_label)

        self.validation_label = QLabel("")
        self.validation_label.setWordWrap(True)
        s_layout.addWidget(self.validation_label)

        right_layout.addWidget(summary_card)

        # Quick presets card
        preset_card = CardFrame("card")
        p_layout = QVBoxLayout(preset_card)
        p_layout.setContentsMargins(16, 14, 16, 14)
        p_layout.setSpacing(8)
        p_hdr = QLabel("Quick Execution Presets")
        p_hdr.setProperty("role", "section")
        p_layout.addWidget(p_hdr)

        self.btn_preset_compare = QPushButton("Benchmark All 3 Modes (Seq + Multicore + Dask)")
        self.btn_preset_compare.clicked.connect(self._preset_all_modes)
        p_layout.addWidget(self.btn_preset_compare)

        self.btn_preset_ft = QPushButton("Dask Fault Tolerance Demo (Kill Worker @ 0.5s)")
        self.btn_preset_ft.clicked.connect(self._preset_fault_tolerance)
        p_layout.addWidget(self.btn_preset_ft)

        right_layout.addWidget(preset_card)
        right_layout.addStretch()

        splitter.addWidget(right_panel)
        splitter.setSizes([640, 360])

        # Bottom action bar
        footer = QHBoxLayout()
        self.reset_btn = QPushButton("Reset Configuration")
        self.reset_btn.setMinimumHeight(40)
        footer.addWidget(self.reset_btn)

        footer.addStretch()

        self.start_btn = QPushButton("Start Experiment")
        self.start_btn.setMinimumHeight(42)
        self.start_btn.setMinimumWidth(200)
        self.start_btn.setProperty("role", "primary")

        self.stop_btn = QPushButton("Stop Experiment")
        self.stop_btn.setMinimumHeight(42)
        self.stop_btn.setMinimumWidth(160)
        self.stop_btn.setProperty("role", "destructive")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setToolTip("Stop the running experiment (enabled only while one is running).")

        footer.addWidget(self.stop_btn)
        footer.addWidget(self.start_btn)
        main_layout.addLayout(footer)

    def _create_algorithm_group(self) -> QGroupBox:
        group = QGroupBox("1. Computational Algorithm")
        layout = QFormLayout(group)
        self.algorithm_combo = QComboBox()
        for spec in AlgorithmFactory.list_implemented():
            self.algorithm_combo.addItem(spec.name, spec.id)
        layout.addRow("Algorithm:", self.algorithm_combo)
        return group

    def _create_kmeans_group(self) -> QGroupBox:
        group = QGroupBox("2. K-Means Clustering Parameters & Dataset")
        layout = QFormLayout(group)

        self.k_spin = QSpinBox()
        self.k_spin.setRange(2, 100)
        self.k_spin.setValue(4)
        layout.addRow("Clusters (K):", self.k_spin)

        self.max_iter_spin = QSpinBox()
        self.max_iter_spin.setRange(1, 1000)
        self.max_iter_spin.setValue(100)
        layout.addRow("Max Iterations:", self.max_iter_spin)

        self.tol_spin = QDoubleSpinBox()
        self.tol_spin.setDecimals(6)
        self.tol_spin.setRange(1e-6, 1.0)
        self.tol_spin.setSingleStep(1e-4)
        self.tol_spin.setValue(1e-4)
        layout.addRow("Convergence Tol:", self.tol_spin)

        source_row = QHBoxLayout()
        self.dataset_source_group = QButtonGroup(self)
        self.synthetic_radio = QRadioButton("Synthetic Gaussian Blobs")
        self.load_radio = QRadioButton("Load Numeric CSV")
        self.synthetic_radio.setChecked(True)
        self.dataset_source_group.addButton(self.synthetic_radio)
        self.dataset_source_group.addButton(self.load_radio)
        source_row.addWidget(self.synthetic_radio)
        source_row.addWidget(self.load_radio)
        source_row.addStretch()
        layout.addRow("Dataset Source:", source_row)

        self.n_samples_spin = QSpinBox()
        self.n_samples_spin.setRange(100, 10_000_000)
        self.n_samples_spin.setSingleStep(10_000)
        self.n_samples_spin.setValue(100_000)
        layout.addRow("Samples:", self.n_samples_spin)

        self.n_features_spin = QSpinBox()
        self.n_features_spin.setRange(1, 50)
        self.n_features_spin.setValue(2)
        layout.addRow("Features:", self.n_features_spin)

        self.n_clusters_gen_spin = QSpinBox()
        self.n_clusters_gen_spin.setRange(2, 100)
        self.n_clusters_gen_spin.setValue(4)
        layout.addRow("Synthetic Blobs:", self.n_clusters_gen_spin)

        self.spread_spin = QDoubleSpinBox()
        self.spread_spin.setRange(0.1, 20.0)
        self.spread_spin.setSingleStep(0.1)
        self.spread_spin.setValue(1.0)
        layout.addRow("Blob Spread:", self.spread_spin)

        self.separation_spin = QDoubleSpinBox()
        self.separation_spin.setRange(1.0, 50.0)
        self.separation_spin.setSingleStep(0.5)
        self.separation_spin.setValue(6.0)
        layout.addRow("Blob Separation:", self.separation_spin)

        csv_row = QHBoxLayout()
        self.csv_path_edit = QLineEdit()
        self.csv_path_edit.setPlaceholderText("Select a CSV file with numeric columns...")
        self.browse_btn = QPushButton("Browse...")
        csv_row.addWidget(self.csv_path_edit, 1)
        csv_row.addWidget(self.browse_btn)
        layout.addRow("CSV Path:", csv_row)

        self.max_rows_spin = QSpinBox()
        self.max_rows_spin.setRange(0, 10_000_000)
        self.max_rows_spin.setSpecialValueText("All rows")
        self.max_rows_spin.setValue(0)
        layout.addRow("Max CSV Rows:", self.max_rows_spin)

        return group

    def _create_monte_carlo_group(self) -> QGroupBox:
        group = QGroupBox("2. Monte Carlo Simulation Parameters")
        layout = QFormLayout(group)

        self.n_sims_spin = QSpinBox()
        self.n_sims_spin.setRange(1_000, 50_000_000)
        self.n_sims_spin.setSingleStep(100_000)
        self.n_sims_spin.setValue(1_000_000)
        layout.addRow("Simulations:", self.n_sims_spin)

        info = AlgorithmFactory.monte_carlo_model_info()
        model_lbl = QLabel(
            f"4-Asset Correlated GBM | Initial=${info['initial_value']:,.0f} | "
            f"Weights={info['weights']} | Horizon={info['horizon']}y | "
            f"VaR={int(info['confidence']*100)}% | CVaR={int(info['tail']*100)}%"
        )
        model_lbl.setProperty("role", "muted")
        model_lbl.setWordWrap(True)
        layout.addRow("Portfolio Model:", model_lbl)
        return group

    def _create_modes_group(self) -> QGroupBox:
        group = QGroupBox("3. Execution Modes")
        layout = QVBoxLayout(group)

        hint = QLabel("Select one or more execution engines (selecting Sequential enables Speedup & Efficiency comparison):")
        hint.setProperty("role", "muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        row = QHBoxLayout()
        row.setSpacing(20)
        self.mode_checkboxes: Dict[str, QCheckBox] = {}
        for mode_id, label, tip in [
            ("sequential", "Sequential", "Single-process T1 baseline"),
            ("multicore", "Multiprocessing", "Python multiprocessing.Pool parallel workers"),
            ("distributed", "Dask Distributed", "Dask LocalCluster distributed workers & fault tolerance"),
        ]:
            cb = QCheckBox(label)
            cb.setToolTip(tip)
            self.mode_checkboxes[mode_id] = cb
            row.addWidget(cb)
        row.addStretch()
        layout.addLayout(row)
        return group

    def _create_parallel_group(self) -> QGroupBox:
        group = QGroupBox("4. Parallel Execution & Scheduling")
        layout = QFormLayout(group)

        default_workers = max(2, min(4, psutil.cpu_count(logical=True) or 4))
        self.workers_spin = QSpinBox()
        self.workers_spin.setRange(1, 64)
        self.workers_spin.setValue(default_workers)
        layout.addRow("Number of Workers:", self.workers_spin)

        self.chunk_size_spin = QSpinBox()
        self.chunk_size_spin.setRange(100, 10_000_000)
        self.chunk_size_spin.setSingleStep(5_000)
        self.chunk_size_spin.setValue(10_000)
        layout.addRow("Chunk Size:", self.chunk_size_spin)

        self.scheduling_combo = QComboBox()
        self.scheduling_combo.addItem("Dynamic", "dynamic")
        self.scheduling_combo.addItem("Static", "static")
        layout.addRow("Scheduling Strategy:", self.scheduling_combo)

        self.load_balanced_check = QCheckBox("Enable Load Balancing (largest tasks first)")
        layout.addRow("Load Balancing:", self.load_balanced_check)

        return group

    def _create_run_group(self) -> QGroupBox:
        group = QGroupBox("5. Experiment Control & Fault Tolerance")
        layout = QFormLayout(group)

        self.repetitions_spin = QSpinBox()
        self.repetitions_spin.setRange(1, 10)
        self.repetitions_spin.setValue(1)
        layout.addRow("Repetitions:", self.repetitions_spin)

        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(0, 999_999)
        self.seed_spin.setValue(42)
        layout.addRow("Random Seed:", self.seed_spin)

        self.kill_after_spin = QDoubleSpinBox()
        self.kill_after_spin.setRange(0.0, 120.0)
        self.kill_after_spin.setDecimals(1)
        self.kill_after_spin.setSingleStep(0.5)
        self.kill_after_spin.setSuffix(" s")
        self.kill_after_spin.setSpecialValueText("Disabled (0.0 s)")
        layout.addRow("Auto-Kill Dask Worker:", self.kill_after_spin)

        self.prefetch_spin = QSpinBox()
        self.prefetch_spin.setRange(1, 16)
        self.prefetch_spin.setValue(1)
        layout.addRow("Dask Prefetch Factor:", self.prefetch_spin)

        return group

    def _connect_signals(self) -> None:
        self.algorithm_combo.currentIndexChanged.connect(self._on_algorithm_changed)
        self.dataset_source_group.buttonToggled.connect(self._on_dataset_source_changed)
        self.browse_btn.clicked.connect(self._browse_csv)
        self.reset_btn.clicked.connect(self.reset_defaults)
        self.start_btn.clicked.connect(self._on_start_clicked)
        self.stop_btn.clicked.connect(self.stop_experiment.emit)

        for cb in self.mode_checkboxes.values():
            cb.toggled.connect(self._on_any_change)

        for widget in (
            self.k_spin, self.max_iter_spin, self.tol_spin,
            self.n_samples_spin, self.n_features_spin, self.n_clusters_gen_spin,
            self.spread_spin, self.separation_spin, self.max_rows_spin,
            self.n_sims_spin, self.workers_spin, self.chunk_size_spin,
            self.repetitions_spin, self.seed_spin, self.kill_after_spin,
            self.prefetch_spin,
        ):
            widget.valueChanged.connect(self._on_any_change)

        self.csv_path_edit.textChanged.connect(self._on_any_change)
        self.scheduling_combo.currentIndexChanged.connect(self._on_any_change)
        self.load_balanced_check.toggled.connect(self._on_any_change)

    def set_algorithm(self, algo_id: str) -> None:
        idx = self.algorithm_combo.findData(algo_id)
        if idx >= 0:
            self.algorithm_combo.setCurrentIndex(idx)

    def reset_defaults(self) -> None:
        algo_id = self.algorithm_combo.currentData() or "kmeans"
        self.k_spin.setValue(4)
        self.max_iter_spin.setValue(100)
        self.tol_spin.setValue(1e-4)
        self.synthetic_radio.setChecked(True)
        self.n_samples_spin.setValue(100_000)
        self.n_features_spin.setValue(2)
        self.n_clusters_gen_spin.setValue(4)
        self.spread_spin.setValue(1.0)
        self.separation_spin.setValue(6.0)
        self.csv_path_edit.clear()
        self.max_rows_spin.setValue(0)
        self.n_sims_spin.setValue(1_000_000)

        self.mode_checkboxes["sequential"].setChecked(True)
        self.mode_checkboxes["multicore"].setChecked(True)
        self.mode_checkboxes["distributed"].setChecked(False)

        self.workers_spin.setValue(max(2, min(4, psutil.cpu_count(logical=True) or 4)))
        self.chunk_size_spin.setValue(10_000 if algo_id == "kmeans" else 100_000)
        self.scheduling_combo.setCurrentIndex(0)
        self.load_balanced_check.setChecked(False)
        self.repetitions_spin.setValue(1)
        self.seed_spin.setValue(42)
        self.kill_after_spin.setValue(0.0)
        self.prefetch_spin.setValue(1)
        self._on_algorithm_changed()
        self._on_dataset_source_changed()
        self._on_any_change()

    def _preset_all_modes(self) -> None:
        for cb in self.mode_checkboxes.values():
            cb.setChecked(True)
        self.kill_after_spin.setValue(0.0)
        self._on_any_change()

    def _preset_fault_tolerance(self) -> None:
        self.mode_checkboxes["sequential"].setChecked(False)
        self.mode_checkboxes["multicore"].setChecked(False)
        self.mode_checkboxes["distributed"].setChecked(True)
        if self.workers_spin.value() < 2:
            self.workers_spin.setValue(2)
        self.kill_after_spin.setValue(0.5)
        if self.algorithm_combo.currentData() == "monte_carlo":
            self.n_sims_spin.setValue(2_000_000)
            self.chunk_size_spin.setValue(50_000)
        else:
            self.n_samples_spin.setValue(150_000)
            self.chunk_size_spin.setValue(10_000)
        self._on_any_change()

    def _on_algorithm_changed(self) -> None:
        algo_id = self.algorithm_combo.currentData()
        is_km = algo_id == "kmeans"
        self.kmeans_group.setVisible(is_km)
        self.mc_group.setVisible(not is_km)
        if is_km and self.chunk_size_spin.value() == 100_000:
            self.chunk_size_spin.setValue(10_000)
        elif not is_km and self.chunk_size_spin.value() == 10_000:
            self.chunk_size_spin.setValue(100_000)
        self._on_any_change()

    def _on_dataset_source_changed(self, *_args) -> None:
        is_csv = self.load_radio.isChecked()
        self.csv_path_edit.setEnabled(is_csv)
        self.browse_btn.setEnabled(is_csv)
        self.max_rows_spin.setEnabled(is_csv)
        for w in (
            self.n_samples_spin, self.n_features_spin,
            self.n_clusters_gen_spin, self.spread_spin, self.separation_spin,
        ):
            w.setEnabled(not is_csv)
        self._on_any_change()

    def _browse_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Dataset CSV", "", "CSV Files (*.csv);;All Files (*)"
        )
        if path:
            self.csv_path_edit.setText(path)

    def _on_any_change(self, *_args) -> None:
        parallel_needed = (
            self.mode_checkboxes["multicore"].isChecked()
            or self.mode_checkboxes["distributed"].isChecked()
        )
        dist_needed = self.mode_checkboxes["distributed"].isChecked()

        self.workers_spin.setEnabled(parallel_needed)
        self.scheduling_combo.setEnabled(parallel_needed)
        self.load_balanced_check.setEnabled(parallel_needed)
        self.kill_after_spin.setEnabled(dist_needed)
        self.prefetch_spin.setEnabled(dist_needed)

        cfg = self.get_config()
        val = ConfigurationValidator.validate(cfg)
        self.summary_label.setText("\n".join(val.summary_lines))

        if not val.is_valid:
            self.valid_badge.set_level("Invalid", "danger")
            msgs = [f"• {e}" for e in val.errors] + [f"! {w}" for w in val.warnings]
            self.validation_label.setStyleSheet(f"color: {TOKENS['danger']}; font-size: 12px;")
            self.validation_label.setText("\n".join(msgs))
            self.start_btn.setEnabled(False)
        elif val.warnings:
            self.valid_badge.set_level("Valid (Note)", "warning")
            self.validation_label.setStyleSheet(f"color: {TOKENS['warning']}; font-size: 12px;")
            self.validation_label.setText("\n".join(f"! {w}" for w in val.warnings))
            self.start_btn.setEnabled(True)
        else:
            self.valid_badge.set_level("Ready", "success")
            self.validation_label.setStyleSheet(f"color: {TOKENS['success']}; font-size: 12px;")
            self.validation_label.setText("Configuration validated and ready to execute.")
            self.start_btn.setEnabled(True)

        if self._running:
            self.start_btn.setEnabled(False)

    def set_running(self, running: bool) -> None:
        """Called by the main window: Stop is only usable while an experiment is running."""
        self._running = bool(running)
        self.stop_btn.setEnabled(self._running)
        if self._running:
            self.start_btn.setEnabled(False)
        else:
            self._on_any_change()

    def _on_start_clicked(self) -> None:
        cfg = self.get_config()
        val = ConfigurationValidator.validate(cfg)
        if not val.is_valid:
            QMessageBox.warning(self, "Invalid Configuration", "\n".join(val.errors))
            return
        self.start_experiment.emit(cfg)

    def get_config(self) -> Dict[str, Any]:
        algo_id = self.algorithm_combo.currentData() or "kmeans"
        if algo_id == "kmeans":
            if self.synthetic_radio.isChecked():
                dataset = {
                    "source": "synthetic",
                    "n_samples": self.n_samples_spin.value(),
                    "n_features": self.n_features_spin.value(),
                    "n_clusters": self.n_clusters_gen_spin.value(),
                    "spread": self.spread_spin.value(),
                    "separation": self.separation_spin.value(),
                }
            else:
                dataset = {
                    "source": "csv",
                    "path": self.csv_path_edit.text().strip(),
                    "max_rows": self.max_rows_spin.value() if self.max_rows_spin.value() > 0 else None,
                }
        else:
            dataset = {"source": "synthetic"}

        modes: List[str] = [
            mode_id for mode_id, cb in self.mode_checkboxes.items() if cb.isChecked()
        ]

        return {
            "algorithm": algo_id,
            "dataset": dataset,
            "execution_modes": modes,
            "k": self.k_spin.value(),
            "max_iter": self.max_iter_spin.value(),
            "tol": self.tol_spin.value(),
            "n_sims": self.n_sims_spin.value(),
            "workers": self.workers_spin.value(),
            "chunk_size": self.chunk_size_spin.value(),
            "scheduling": self.scheduling_combo.currentData() or "dynamic",
            "load_balanced": self.load_balanced_check.isChecked(),
            "repetitions": self.repetitions_spin.value(),
            "seed": self.seed_spin.value(),
            "kill_after": self.kill_after_spin.value() if self.kill_after_spin.value() > 0 else None,
            "prefetch": self.prefetch_spin.value(),
        }
