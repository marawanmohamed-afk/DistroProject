"""
Experiment worker for running computations in a separate thread.
Handles K-Means and Monte Carlo experiments across sequential, multicore, and distributed modes.
"""
import time
import threading
from typing import List, Dict, Any, Optional

from PySide6.QtCore import QObject, Signal, Slot, QThread

from engines.monitoring import SystemMonitor
from engines.datasets import generate_blobs, load_csv
from engines.computational.sequential import (
    run_kmeans_sequential,
    run_monte_carlo_sequential
)
from engines.computational.multicore import (
    run_kmeans_multicore,
    run_monte_carlo_multicore
)
from engines.computational.distributed import (
    run_kmeans_distributed,
    run_monte_carlo_distributed
)


class ExperimentWorker(QObject):
    """
    Runs experiments in a background thread.
    Emits signals for progress, mode changes, and completion.
    """
    
    # Signals
    progress = Signal(dict)           # Live metrics from SystemMonitor
    mode_started = Signal(str)        # Current mode: "sequential", "multicore", "distributed"
    mode_finished = Signal(dict)      # Single result dict for completed mode
    all_finished = Signal(list)       # All results for this run
    error = Signal(str)               # Error message
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__()
        self.config = config
        self._stop_requested = False
        self._current_monitor: Optional[SystemMonitor] = None
        self._results: List[Dict[str, Any]] = []
        
    def request_stop(self):
        """Request the current experiment to stop."""
        self._stop_requested = True
        if self._current_monitor:
            self._current_monitor.request_stop()
    
    @Slot()
    def run(self):
        """Main entry point - runs all selected modes sequentially."""
        try:
            self._results = []
            selected_modes = self.config.get("execution_modes", [])
            
            if not selected_modes:
                self.error.emit("No execution modes selected")
                return
            
            # Prepare dataset/tasks based on algorithm
            if self.config["algorithm"] == "kmeans":
                X = self._prepare_kmeans_dataset()
                if X is None:
                    return
                self._run_kmeans_modes(X, selected_modes)
            else:
                self._run_monte_carlo_modes(selected_modes)
            
            self.all_finished.emit(self._results)
            
        except Exception as e:
            self.error.emit(f"Experiment failed: {str(e)}")
    
    def _prepare_kmeans_dataset(self):
        """Generate or load K-Means dataset."""
        try:
            dataset_config = self.config.get("dataset", {})
            source = dataset_config.get("source", "synthetic")
            
            if source == "synthetic":
                n_samples = dataset_config.get("n_samples", 100000)
                n_features = dataset_config.get("n_features", 2)
                n_clusters = dataset_config.get("n_clusters", 4)
                seed = dataset_config.get("seed", 42)
                spread = dataset_config.get("spread", 1.0)
                separation = dataset_config.get("separation", 6.0)
                
                X = generate_blobs(
                    n_samples=n_samples,
                    n_features=n_features,
                    n_clusters=n_clusters,
                    seed=seed,
                    spread=spread,
                    separation=separation
                )
            else:
                path = dataset_config.get("path", "")
                if not path:
                    self.error.emit("No CSV path provided for dataset loading")
                    return None
                max_rows = dataset_config.get("max_rows")
                X = load_csv(path, max_rows=max_rows)
            
            return X
        except Exception as e:
            self.error.emit(f"Dataset preparation failed: {str(e)}")
            return None
    
    def _run_kmeans_modes(self, X, selected_modes: List[str]):
        """Run K-Means for each selected mode."""
        base_params = {
            "X": X,
            "k": self.config.get("k", 4),
            "workers": self.config.get("workers", 4),
            "chunk_size": self.config.get("chunk_size", 10000),
            "scheduling": self.config.get("scheduling", "dynamic"),
            "load_balanced": self.config.get("load_balanced", False),
            "seed": self.config.get("seed", 42),
            "max_iter": self.config.get("max_iter", 100),
            "tol": self.config.get("tol", 1e-4),
            "repetition": 1,
            "source": self.config.get("dataset", {}).get("source", "synthetic"),
        }
        
        # Use same initial centers for all modes
        from algorithms.kmeans import init_centers
        init_centers_arr = init_centers(X, base_params["k"], base_params["seed"])
        base_params["init_centers"] = init_centers_arr
        
        mode_functions = {
            "sequential": run_kmeans_sequential,
            "multicore": run_kmeans_multicore,
            "distributed": run_kmeans_distributed,
        }
        
        for i, mode in enumerate(selected_modes):
            if self._stop_requested:
                break
                
            self.mode_started.emit(mode)
            
            monitor = SystemMonitor(interval=0.5, callback=self._on_progress)
            self._current_monitor = monitor
            monitor.start()
            
            # Add mode-specific params
            params = base_params.copy()
            params["progress_callback"] = monitor.progress_callback
            params["stop_event"] = monitor.stop_event
            
            if mode == "distributed":
                params["kill_event"] = monitor.kill_event
                params["kill_after"] = self.config.get("kill_after")
                params["prefetch"] = self.config.get("prefetch", 1)
            
            if self.config.get("repetitions", 1) > 1:
                # For multiple repetitions, we run sequentially and average
                # But the engines already support repetition parameter
                pass
            
            try:
                func = mode_functions[mode]
                result = func(**params)
            except ImportError as e:
                if "dask" in str(e).lower():
                    result = {
                        "algorithm": "kmeans",
                        "execution_mode": mode,
                        "status": "failed",
                        "error": "Dask not installed. Install with: pip install dask[complete]"
                    }
                else:
                    raise
            except Exception as e:
                result = {
                    "algorithm": "kmeans",
                    "execution_mode": mode,
                    "status": "failed",
                    "error": str(e)
                }
            
            monitor.complete(result)
            monitor.stop()
            self._current_monitor = None
            
            # Add repetition info
            if isinstance(result, dict):
                result["repetition"] = self.config.get("repetition", 1)
            
            self._results.append(result)
            self.mode_finished.emit(result)
            
            if self._stop_requested:
                break
    
    def _run_monte_carlo_modes(self, selected_modes: List[str]):
        """Run Monte Carlo for each selected mode."""
        base_params = {
            "n_sims": self.config.get("n_sims", 1000000),
            "workers": self.config.get("workers", 4),
            "chunk_size": self.config.get("chunk_size", 100000),
            "scheduling": self.config.get("scheduling", "dynamic"),
            "load_balanced": self.config.get("load_balanced", False),
            "seed": self.config.get("seed", 42),
            "repetition": 1,
        }
        
        mode_functions = {
            "sequential": run_monte_carlo_sequential,
            "multicore": run_monte_carlo_multicore,
            "distributed": run_monte_carlo_distributed,
        }
        
        for i, mode in enumerate(selected_modes):
            if self._stop_requested:
                break
                
            self.mode_started.emit(mode)
            
            monitor = SystemMonitor(interval=0.5, callback=self._on_progress)
            self._current_monitor = monitor
            monitor.start()
            
            params = base_params.copy()
            params["progress_callback"] = monitor.progress_callback
            params["stop_event"] = monitor.stop_event
            
            if mode == "distributed":
                params["kill_event"] = monitor.kill_event
                params["kill_after"] = self.config.get("kill_after")
                params["prefetch"] = self.config.get("prefetch", 1)
            
            try:
                func = mode_functions[mode]
                result = func(**params)
            except ImportError as e:
                if "dask" in str(e).lower():
                    result = {
                        "algorithm": "monte_carlo",
                        "execution_mode": mode,
                        "status": "failed",
                        "error": "Dask not installed. Install with: pip install dask[complete]"
                    }
                else:
                    raise
            except Exception as e:
                result = {
                    "algorithm": "monte_carlo",
                    "execution_mode": mode,
                    "status": "failed",
                    "error": str(e)
                }
            
            monitor.complete(result)
            monitor.stop()
            self._current_monitor = None
            
            if isinstance(result, dict):
                result["repetition"] = self.config.get("repetition", 1)
            
            self._results.append(result)
            self.mode_finished.emit(result)
            
            if self._stop_requested:
                break
    
    def _on_progress(self, info: dict):
        """Forward progress updates from SystemMonitor to GUI."""
        self.progress.emit(info)


class ExperimentRunner:
    """Helper to manage QThread and ExperimentWorker lifecycle."""
    
    def __init__(self):
        self.thread: Optional[QThread] = None
        self.worker: Optional[ExperimentWorker] = None
    
    def start(self, config: Dict[str, Any]) -> ExperimentWorker:
        """Start experiment in background thread."""
        self.thread = QThread()
        self.worker = ExperimentWorker(config)
        self.worker.moveToThread(self.thread)
        
        self.thread.started.connect(self.worker.run)
        self.worker.all_finished.connect(self.thread.quit)
        self.worker.all_finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)
        
        self.thread.start()
        return self.worker
    
    def stop(self):
        """Request stop and wait for thread."""
        if self.worker:
            self.worker.request_stop()
        if self.thread and self.thread.isRunning():
            self.thread.quit()
            self.thread.wait(3000)
    
    def is_running(self) -> bool:
        return self.thread is not None and self.thread.isRunning()

    def request_worker_kill(self) -> bool:
        """Delegate kill request to worker's monitor. Returns True if request was sent."""
        if self.worker and self.worker._current_monitor:
            self.worker._current_monitor.request_worker_kill()
            return True
        return False