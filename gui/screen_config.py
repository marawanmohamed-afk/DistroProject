"""
Screen 1: Configure & Run
Allows user to configure algorithm, dataset, execution modes, and parameters.
"""
import os
from typing import Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QGroupBox,
    QFormLayout, QComboBox, QSpinBox, QDoubleSpinBox, QCheckBox,
    QRadioButton, QButtonGroup, QPushButton, QLabel, QLineEdit,
    QFileDialog, QMessageBox, QFrame, QSizePolicy
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QFont


class ConfigScreen(QWidget):
    """Configuration screen for experiment setup."""
    
    # Signal emitted when user clicks Start with valid config
    start_experiment = Signal(dict)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._connect_signals()
        self._on_algorithm_changed()
    
    def _setup_ui(self):
        """Build the UI layout."""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        # Scroll area for form
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        
        form_widget = QWidget()
        self.form_layout = QVBoxLayout(form_widget)
        self.form_layout.setSpacing(15)
        self.form_layout.setAlignment(Qt.AlignTop)
        
        scroll.setWidget(form_widget)
        main_layout.addWidget(scroll)
        
        # ===== Algorithm Selection =====
        self.algorithm_group = self._create_algorithm_group()
        self.form_layout.addWidget(self.algorithm_group)
        
        # ===== Dataset Configuration (K-Means) =====
        self.dataset_group = self._create_dataset_group()
        self.form_layout.addWidget(self.dataset_group)
        
        # ===== Monte Carlo Parameters =====
        self.mc_group = self._create_monte_carlo_group()
        self.form_layout.addWidget(self.mc_group)
        
        # ===== Execution Modes =====
        self.modes_group = self._create_modes_group()
        self.form_layout.addWidget(self.modes_group)
        
        # ===== Parallel Parameters =====
        self.parallel_group = self._create_parallel_group()
        self.form_layout.addWidget(self.parallel_group)
        
        # ===== Run Configuration =====
        self.run_group = self._create_run_group()
        self.form_layout.addWidget(self.run_group)
        
        # ===== Action Buttons =====
        self.button_layout = QHBoxLayout()
        self.button_layout.addStretch()
        
        self.start_btn = QPushButton("Start Experiment")
        self.start_btn.setMinimumHeight(40)
        self.start_btn.setMinimumWidth(180)
        self.start_btn.setStyleSheet("""
            QPushButton {
                background-color: #2b3a55;
                color: white;
                font-weight: bold;
                font-size: 14px;
                border-radius: 6px;
                padding: 8px 24px;
            }
            QPushButton:hover { background-color: #3a4f7a; }
            QPushButton:pressed { background-color: #1e2d44; }
            QPushButton:disabled { background-color: #6a7a9a; }
        """)
        self.button_layout.addWidget(self.start_btn)
        
        self.form_layout.addLayout(self.button_layout)
        
        # Initialize parallel params state after all widgets created
        self._update_parallel_enabled()
    
    def _create_algorithm_group(self) -> QGroupBox:
        """Create algorithm selection group."""
        group = QGroupBox("Algorithm")
        group.setFont(QFont("", 10, QFont.Bold))
        layout = QFormLayout(group)
        
        self.algorithm_combo = QComboBox()
        self.algorithm_combo.addItems(["K-Means Clustering", "Monte Carlo Simulation"])
        self.algorithm_combo.setToolTip("Select the computational problem to solve")
        
        layout.addRow("Problem:", self.algorithm_combo)
        return group
    
    def _create_dataset_group(self) -> QGroupBox:
        """Create dataset configuration group (K-Means)."""
        group = QGroupBox("Dataset (K-Means)")
        group.setFont(QFont("", 10, QFont.Bold))
        layout = QFormLayout(group)
        
        # Source selection
        source_layout = QHBoxLayout()
        self.dataset_source_group = QButtonGroup()
        
        self.synthetic_radio = QRadioButton("Generate Synthetic")
        self.synthetic_radio.setChecked(True)
        self.dataset_source_group.addButton(self.synthetic_radio)
        source_layout.addWidget(self.synthetic_radio)
        
        self.load_radio = QRadioButton("Load from CSV")
        self.dataset_source_group.addButton(self.load_radio)
        source_layout.addWidget(self.load_radio)
        source_layout.addStretch()
        
        layout.addRow("Source:", source_layout)
        
        # Synthetic parameters
        self.n_samples_spin = QSpinBox()
        self.n_samples_spin.setRange(1000, 10_000_000)
        self.n_samples_spin.setValue(100_000)
        self.n_samples_spin.setSingleStep(10_000)
        self.n_samples_spin.setToolTip("Number of data points (10K - 1M recommended)")
        layout.addRow("Samples:", self.n_samples_spin)
        
        self.n_features_spin = QSpinBox()
        self.n_features_spin.setRange(2, 20)
        self.n_features_spin.setValue(2)
        layout.addRow("Features:", self.n_features_spin)
        
        self.n_clusters_spin = QSpinBox()
        self.n_clusters_spin.setRange(2, 50)
        self.n_clusters_spin.setValue(4)
        layout.addRow("True Clusters:", self.n_clusters_spin)
        
        self.spread_spin = QDoubleSpinBox()
        self.spread_spin.setRange(0.1, 10.0)
        self.spread_spin.setValue(1.0)
        self.spread_spin.setSingleStep(0.1)
        layout.addRow("Spread:", self.spread_spin)
        
        self.separation_spin = QDoubleSpinBox()
        self.separation_spin.setRange(1.0, 20.0)
        self.separation_spin.setValue(6.0)
        self.separation_spin.setSingleStep(0.5)
        layout.addRow("Separation:", self.separation_spin)
        
        # CSV load
        csv_layout = QHBoxLayout()
        self.csv_path_edit = QLineEdit()
        self.csv_path_edit.setPlaceholderText("Select CSV file...")
        self.csv_path_edit.setEnabled(False)
        csv_layout.addWidget(self.csv_path_edit)
        
        self.browse_btn = QPushButton("Browse...")
        self.browse_btn.setEnabled(False)
        self.browse_btn.clicked.connect(self._browse_csv)
        csv_layout.addWidget(self.browse_btn)
        
        layout.addRow("CSV File:", csv_layout)
        
        self.max_rows_spin = QSpinBox()
        self.max_rows_spin.setRange(0, 10_000_000)
        self.max_rows_spin.setValue(0)
        self.max_rows_spin.setSpecialValueText("All rows")
        self.max_rows_spin.setEnabled(False)
        layout.addRow("Max Rows:", self.max_rows_spin)
        
        return group
    
    def _create_monte_carlo_group(self) -> QGroupBox:
        """Create Monte Carlo parameters group."""
        group = QGroupBox("Monte Carlo Parameters")
        group.setFont(QFont("", 10, QFont.Bold))
        layout = QFormLayout(group)
        
        self.n_sims_spin = QSpinBox()
        self.n_sims_spin.setRange(10_000, 50_000_000)
        self.n_sims_spin.setValue(1_000_000)
        self.n_sims_spin.setSingleStep(100_000)
        self.n_sims_spin.setToolTip("Number of simulations (100K - 10M recommended)")
        layout.addRow("Simulations:", self.n_sims_spin)
        
        # Show portfolio info
        info_label = QLabel("Portfolio: 4 assets, correlated geometric Brownian motion")
        info_label.setStyleSheet("color: #666; font-size: 11px;")
        layout.addRow("", info_label)
        
        return group
    
    def _create_modes_group(self) -> QGroupBox:
        """Create execution mode selection group."""
        group = QGroupBox("Execution Modes")
        group.setFont(QFont("", 10, QFont.Bold))
        layout = QVBoxLayout(group)
        
        desc = QLabel("Select one or more modes to run and compare:")
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #666; margin-bottom: 8px;")
        layout.addWidget(desc)
        
        modes_layout = QHBoxLayout()
        modes_layout.setSpacing(20)
        
        self.mode_checkboxes = {}
        for mode_id, label, tooltip in [
            ("sequential", "Sequential", "Single process, baseline reference"),
            ("multicore", "Multi-core", "Python multiprocessing, multiple CPU processes"),
            ("distributed", "Distributed", "Dask LocalCluster, distributed workers"),
        ]:
            cb = QCheckBox(label)
            cb.setToolTip(tooltip)
            if mode_id == "sequential":
                cb.setChecked(True)
            self.mode_checkboxes[mode_id] = cb
            modes_layout.addWidget(cb)
        
        modes_layout.addStretch()
        layout.addLayout(modes_layout)
        
        # At least one mode required
        self.mode_checkboxes["sequential"].toggled.connect(self._validate_modes)
        self.mode_checkboxes["multicore"].toggled.connect(self._validate_modes)
        self.mode_checkboxes["distributed"].toggled.connect(self._validate_modes)
        
        return group
    
    def _create_parallel_group(self) -> QGroupBox:
        """Create parallel execution parameters group."""
        group = QGroupBox("Parallel Parameters")
        group.setFont(QFont("", 10, QFont.Bold))
        layout = QFormLayout(group)
        
        self.workers_spin = QSpinBox()
        self.workers_spin.setRange(1, 64)
        self.workers_spin.setValue(4)
        self.workers_spin.setToolTip("Number of worker processes")
        layout.addRow("Workers:", self.workers_spin)
        
        self.chunk_size_spin = QSpinBox()
        self.chunk_size_spin.setRange(100, 1_000_000)
        self.chunk_size_spin.setValue(10_000)
        self.chunk_size_spin.setSingleStep(1000)
        self.chunk_size_spin.setToolTip("Data points per task/chunk (100 - 100K)")
        layout.addRow("Chunk Size:", self.chunk_size_spin)
        
        self.scheduling_combo = QComboBox()
        self.scheduling_combo.addItems(["Dynamic", "Static", "Load Balanced"])
        self.scheduling_combo.setCurrentText("Dynamic")
        self.scheduling_combo.setToolTip(
            "Static: pre-assign tasks to workers\n"
            "Dynamic: workers pull tasks as they finish\n"
            "Load Balanced: dynamic + largest tasks first"
        )
        layout.addRow("Scheduling:", self.scheduling_combo)
        
        self.load_balanced_check = QCheckBox("Enable Load Balancing")
        self.load_balanced_check.setToolTip("Sort tasks by size (largest first) for better load distribution")
        layout.addRow("", self.load_balanced_check)
        
        return group
    
    def _create_run_group(self) -> QGroupBox:
        """Create run configuration group."""
        group = QGroupBox("Run Configuration")
        group.setFont(QFont("", 10, QFont.Bold))
        layout = QFormLayout(group)
        
        self.repetitions_spin = QSpinBox()
        self.repetitions_spin.setRange(1, 10)
        self.repetitions_spin.setValue(3)
        self.repetitions_spin.setToolTip("Number of repetitions for averaging (min 3 for report)")
        layout.addRow("Repetitions:", self.repetitions_spin)
        
        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(0, 999999)
        self.seed_spin.setValue(42)
        layout.addRow("Random Seed:", self.seed_spin)
        
        # Fault tolerance options (distributed only)
        self.kill_after_spin = QDoubleSpinBox()
        self.kill_after_spin.setRange(0, 60)
        self.kill_after_spin.setValue(0)
        self.kill_after_spin.setSuffix(" sec")
        self.kill_after_spin.setDecimals(1)
        self.kill_after_spin.setToolTip("Kill a worker after N seconds (0 = disabled, distributed only)")
        layout.addRow("Kill Worker After:", self.kill_after_spin)
        
        self.prefetch_spin = QSpinBox()
        self.prefetch_spin.setRange(1, 10)
        self.prefetch_spin.setValue(1)
        self.prefetch_spin.setToolTip("Task prefetch factor for dynamic scheduling (distributed)")
        layout.addRow("Prefetch:", self.prefetch_spin)
        
        return group
    
    def _connect_signals(self):
        """Connect UI signals."""
        self.algorithm_combo.currentTextChanged.connect(self._on_algorithm_changed)
        self.dataset_source_group.buttonToggled.connect(self._on_dataset_source_changed)
        self.browse_btn.clicked.connect(self._browse_csv)
        self.start_btn.clicked.connect(self._on_start_clicked)
        
        # Mode checkboxes affect parallel params
        for cb in self.mode_checkboxes.values():
            cb.toggled.connect(self._update_parallel_enabled)
    
    def _on_algorithm_changed(self):
        """Show/hide parameter groups based on algorithm."""
        is_kmeans = self.algorithm_combo.currentIndex() == 0
        
        self.dataset_group.setVisible(is_kmeans)
        self.mc_group.setVisible(not is_kmeans)
        
        # Adjust chunk size default based on algorithm
        if is_kmeans:
            self.chunk_size_spin.setValue(10_000)
            self.chunk_size_spin.setMaximum(1_000_000)
        else:
            self.chunk_size_spin.setValue(100_000)
            self.chunk_size_spin.setMaximum(10_000_000)
    
    def _on_dataset_source_changed(self, button, checked):
        """Enable/disable CSV controls."""
        is_csv = button == self.load_radio and checked
        self.csv_path_edit.setEnabled(is_csv)
        self.browse_btn.setEnabled(is_csv)
        self.max_rows_spin.setEnabled(is_csv)
        
        self.synthetic_radio.setEnabled(not is_csv)
        self.n_samples_spin.setEnabled(not is_csv)
        self.n_features_spin.setEnabled(not is_csv)
        self.n_clusters_spin.setEnabled(not is_csv)
        self.spread_spin.setEnabled(not is_csv)
        self.separation_spin.setEnabled(not is_csv)
    
    def _browse_csv(self):
        """Open file dialog for CSV selection."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Dataset CSV", "", "CSV Files (*.csv);;All Files (*)"
        )
        if path:
            self.csv_path_edit.setText(path)
    
    def _validate_modes(self):
        """Ensure at least one mode is selected."""
        any_checked = any(cb.isChecked() for cb in self.mode_checkboxes.values())
        self.start_btn.setEnabled(any_checked)
        self._update_parallel_enabled()
    
    def _update_parallel_enabled(self):
        """Enable parallel params only if multicore or distributed selected."""
        parallel_needed = (
            self.mode_checkboxes["multicore"].isChecked() or
            self.mode_checkboxes["distributed"].isChecked()
        )
        
        self.workers_spin.setEnabled(parallel_needed)
        self.chunk_size_spin.setEnabled(parallel_needed)
        self.scheduling_combo.setEnabled(parallel_needed)
        self.load_balanced_check.setEnabled(parallel_needed)
        
        # Guard against attributes not yet created during init
        if hasattr(self, 'kill_after_spin'):
            self.kill_after_spin.setEnabled(self.mode_checkboxes["distributed"].isChecked())
        if hasattr(self, 'prefetch_spin'):
            self.prefetch_spin.setEnabled(self.mode_checkboxes["distributed"].isChecked())
    
    def _on_start_clicked(self):
        """Validate and emit start signal with config."""
        config = self.get_config()
        
        # Validate
        if not config["execution_modes"]:
            QMessageBox.warning(self, "No Mode Selected", "Please select at least one execution mode.")
            return
        
        if config["algorithm"] == "kmeans" and config["dataset"]["source"] == "csv":
            if not config["dataset"]["path"]:
                QMessageBox.warning(self, "No CSV File", "Please select a CSV file for the dataset.")
                return
        
        self.start_experiment.emit(config)
    
    def get_config(self) -> Dict[str, Any]:
        """Build configuration dictionary from UI state."""
        # Algorithm
        algorithm = "kmeans" if self.algorithm_combo.currentIndex() == 0 else "monte_carlo"
        
        # Dataset config
        if algorithm == "kmeans":
            if self.synthetic_radio.isChecked():
                dataset_config = {
                    "source": "synthetic",
                    "n_samples": self.n_samples_spin.value(),
                    "n_features": self.n_features_spin.value(),
                    "n_clusters": self.n_clusters_spin.value(),
                    "spread": self.spread_spin.value(),
                    "separation": self.separation_spin.value(),
                    "seed": self.seed_spin.value(),
                }
            else:
                dataset_config = {
                    "source": "csv",
                    "path": self.csv_path_edit.text(),
                    "max_rows": self.max_rows_spin.value() if self.max_rows_spin.value() > 0 else None,
                }
        else:
            dataset_config = {"source": "synthetic"}  # Monte Carlo doesn't use external data
        
        # Execution modes
        execution_modes = [
            mode_id for mode_id, cb in self.mode_checkboxes.items()
            if cb.isChecked()
        ]
        
        return {
            "algorithm": algorithm,
            "dataset": dataset_config,
            "execution_modes": execution_modes,
            "k": self.n_clusters_spin.value() if algorithm == "kmeans" else 4,
            "n_sims": self.n_sims_spin.value() if algorithm == "monte_carlo" else 1_000_000,
            "workers": self.workers_spin.value(),
            "chunk_size": self.chunk_size_spin.value(),
            "scheduling": self.scheduling_combo.currentText().lower().replace(" ", "_"),
            "load_balanced": self.load_balanced_check.isChecked(),
            "repetitions": self.repetitions_spin.value(),
            "repetition": 1,  # Will be incremented per run
            "seed": self.seed_spin.value(),
            "max_iter": 100,
            "tol": 1e-4,
            "kill_after": self.kill_after_spin.value() if self.kill_after_spin.value() > 0 else None,
            "prefetch": self.prefetch_spin.value(),
        }
    
    def set_config(self, config: Dict[str, Any]):
        """Populate UI from configuration dictionary."""
        # Algorithm
        if config.get("algorithm") == "monte_carlo":
            self.algorithm_combo.setCurrentIndex(1)
        
        # Dataset
        dataset = config.get("dataset", {})
        if dataset.get("source") == "csv":
            self.load_radio.setChecked(True)
            self.csv_path_edit.setText(dataset.get("path", ""))
            self.max_rows_spin.setValue(dataset.get("max_rows", 0) or 0)
        else:
            self.synthetic_radio.setChecked(True)
            self.n_samples_spin.setValue(dataset.get("n_samples", 100_000))
            self.n_features_spin.setValue(dataset.get("n_features", 2))
            self.n_clusters_spin.setValue(dataset.get("n_clusters", 4))
            self.spread_spin.setValue(dataset.get("spread", 1.0))
            self.separation_spin.setValue(dataset.get("separation", 6.0))
        
        # Execution modes
        for mode_id, cb in self.mode_checkboxes.items():
            cb.setChecked(mode_id in config.get("execution_modes", ["sequential"]))
        
        # Parallel params
        self.workers_spin.setValue(config.get("workers", 4))
        self.chunk_size_spin.setValue(config.get("chunk_size", 10_000))
        self.scheduling_combo.setCurrentText(config.get("scheduling", "dynamic").replace("_", " ").title())
        self.load_balanced_check.setChecked(config.get("load_balanced", False))
        
        # Run config
        self.repetitions_spin.setValue(config.get("repetitions", 3))
        self.seed_spin.setValue(config.get("seed", 42))
        self.kill_after_spin.setValue(config.get("kill_after", 0) or 0)
        self.prefetch_spin.setValue(config.get("prefetch", 1))