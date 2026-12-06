"""
Experiment Controller & Execution Engine Integration Layer.
Coordinates background QThread execution, repetition loops, SystemMonitor wiring,
results analysis (engines/results.py), SQLite persistence, and live system telemetry.
"""
import copy
import uuid
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot
import psutil

from algorithms.kmeans import init_centers
from core.algorithm_factory import AlgorithmFactory
from core.database import ExperimentDatabase
from core.validator import ConfigurationValidator
from engines.datasets import generate_blobs, load_csv
from engines.monitoring import SystemMonitor
from engines.results import add_monitoring_metrics, analyze_results, calculate_performance


class ExecutionWorker(QObject):
    """Background worker executing configured modes across repetitions."""

    progress = Signal(dict)
    run_started = Signal(dict)       # {"mode": str, "repetition": int, "total_repetitions": int, "index": int, "total_runs": int}
    run_finished = Signal(dict)      # Single analyzed result dict
    all_finished = Signal(list)      # All analyzed results for the batch
    error = Signal(str)

    def __init__(self, config: Dict[str, Any]):
        super().__init__()
        self.config = copy.deepcopy(config)
        self._stop_requested = False
        self._current_monitor: Optional[SystemMonitor] = None
        self._results: List[Dict[str, Any]] = []
        self._last_event_count = 0

    def request_stop(self) -> None:
        self._stop_requested = True
        if self._current_monitor is not None:
            self._current_monitor.request_stop()

    def request_worker_kill(self) -> bool:
        if self._current_monitor is not None:
            self._current_monitor.request_worker_kill()
            return True
        return False

    @Slot()
    def run(self) -> None:
        try:
            self._results = []
            algorithm = self.config["algorithm"]
            modes = list(self.config.get("execution_modes", []))
            repetitions = int(self.config.get("repetitions", 1))

            if not modes:
                self.error.emit("No execution modes selected.")
                return

            # Ensure sequential runs first within each repetition so baselines exist before parallel modes
            ordered_modes = sorted(
                modes,
                key=lambda m: (0 if m == "sequential" else (1 if m == "multicore" else 2)),
            )

            X = None
            shared_init_centers = None
            if algorithm == "kmeans":
                X = self._prepare_kmeans_dataset()
                if X is None:
                    return
                shared_init_centers = init_centers(
                    X, int(self.config.get("k", 4)), int(self.config.get("seed", 42))
                )

            total_runs = repetitions * len(ordered_modes)
            run_index = 0
            baselines_by_rep: Dict[int, Dict[str, Any]] = {}

            for rep in range(1, repetitions + 1):
                if self._stop_requested:
                    break

                for mode in ordered_modes:
                    if self._stop_requested:
                        break

                    run_index += 1
                    self.run_started.emit({
                        "mode": mode,
                        "repetition": rep,
                        "total_repetitions": repetitions,
                        "index": run_index - 1,
                        "total_runs": total_runs,
                        "algorithm": algorithm,
                        "workers": 1 if mode == "sequential" else int(self.config.get("workers", 4)),
                        "scheduling": None if mode == "sequential" else self.config.get("scheduling", "dynamic"),
                        "load_balanced": False if mode == "sequential" else bool(self.config.get("load_balanced", False)),
                    })

                    result = self._execute_single_run(
                        algorithm=algorithm,
                        mode=mode,
                        repetition=rep,
                        X=X,
                        init_centers_arr=shared_init_centers,
                    )

                    if result.get("execution_mode") == "sequential" and result.get("status") == "ok":
                        baselines_by_rep[rep] = result

                    # Analyze immediately against current repetition's baseline
                    baseline = baselines_by_rep.get(rep)
                    if baseline is not None:
                        calculate_performance(result, baseline)
                    analyze_results(self._results + [result])

                    self._results.append(result)
                    self.run_finished.emit(result)

            # Final pass over full batch using engines/results.py
            if self._results:
                analyze_results(self._results)

            self.all_finished.emit(self._results)
        except Exception as exc:
            self.error.emit(f"Experiment execution error: {exc}")

    def _prepare_kmeans_dataset(self):
        try:
            ds = self.config.get("dataset", {})
            source = ds.get("source", "synthetic")
            if source == "synthetic":
                return generate_blobs(
                    n_samples=int(ds.get("n_samples", 100_000)),
                    n_features=int(ds.get("n_features", 2)),
                    n_clusters=int(ds.get("n_clusters", 4)),
                    seed=int(self.config.get("seed", 42)),
                    spread=float(ds.get("spread", 1.0)),
                    separation=float(ds.get("separation", 6.0)),
                )
            path = ds.get("path", "")
            max_rows = ds.get("max_rows")
            return load_csv(path, max_rows=max_rows)
        except Exception as exc:
            self.error.emit(f"Dataset preparation failed: {exc}")
            return None

    def _execute_single_run(
        self,
        *,
        algorithm: str,
        mode: str,
        repetition: int,
        X,
        init_centers_arr,
    ) -> Dict[str, Any]:
        self._last_event_count = 0
        monitor = SystemMonitor(interval=0.5, callback=self._on_monitor_update)
        self._current_monitor = monitor
        monitor.start()

        try:
            runner_fn = AlgorithmFactory.get_runner(algorithm, mode)
            kwargs: Dict[str, Any] = {
                "workers": int(self.config.get("workers", 4)),
                "chunk_size": int(self.config.get("chunk_size", 10_000)),
                "scheduling": self.config.get("scheduling", "dynamic"),
                "load_balanced": bool(self.config.get("load_balanced", False)),
                "seed": int(self.config.get("seed", 42)),
                "repetition": repetition,
                "progress_callback": monitor.progress_callback,
                "stop_event": monitor.stop_event,
            }

            if mode == "distributed":
                kwargs["kill_event"] = monitor.kill_event
                kwargs["kill_after"] = self.config.get("kill_after")
                kwargs["prefetch"] = int(self.config.get("prefetch", 1))

            if algorithm == "kmeans":
                kwargs.update({
                    "X": X,
                    "k": int(self.config.get("k", 4)),
                    "max_iter": int(self.config.get("max_iter", 100)),
                    "tol": float(self.config.get("tol", 1e-4)),
                    "init_centers": init_centers_arr,
                    "source": self.config.get("dataset", {}).get("source", "synthetic"),
                })
                result = runner_fn(**kwargs)
            else:
                result = runner_fn(n_sims=int(self.config.get("n_sims", 1_000_000)), **kwargs)
        except ImportError as exc:
            result = self._build_error_result(
                algorithm=algorithm,
                mode=mode,
                repetition=repetition,
                message=f"Missing dependency: {exc}. Install requirements from requirements.txt.",
            )
        except Exception as exc:
            result = self._build_error_result(
                algorithm=algorithm,
                mode=mode,
                repetition=repetition,
                message=str(exc),
            )
        finally:
            monitor.stop()
            self._current_monitor = None

        monitor.complete(result)
        add_monitoring_metrics(result, monitor.get_metrics())
        return result

    def _build_error_result(
        self,
        *,
        algorithm: str,
        mode: str,
        repetition: int,
        message: str,
    ) -> Dict[str, Any]:
        return {
            "algorithm": algorithm,
            "execution_mode": mode,
            "status": "failed",
            "workers": 1 if mode == "sequential" else int(self.config.get("workers", 4)),
            "chunk_size": None if mode == "sequential" else int(self.config.get("chunk_size", 10_000)),
            "scheduling": None if mode == "sequential" else self.config.get("scheduling", "dynamic"),
            "load_balanced": False if mode == "sequential" else bool(self.config.get("load_balanced", False)),
            "repetition": repetition,
            "seed": int(self.config.get("seed", 42)),
            "execution_time": 0.0,
            "comm_overhead": None,
            "iterations": None,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "worker_times": {},
            "task_times": [],
            "events": [{"t": 0.0, "type": "error", "message": message}],
            "performance": {
                "speedup": None,
                "efficiency": None,
                "peak_memory_mb": None,
                "cpu_percent_avg": None,
            },
            "correctness": {
                "matches_sequential": None,
                "max_abs_diff": None,
                "matches_reference": None,
            },
            "dataset": self.config.get("dataset", {}),
            "params": {"error": message},
            "stats": {},
            "error": message,
        }

    def _on_monitor_update(self, metrics: Dict[str, Any]) -> None:
        """Attach only newly appended events so timer ticks never re-log stale events."""
        events = metrics.get("events", [])
        new_events = events[self._last_event_count:]
        self._last_event_count = len(events)
        payload = dict(metrics)
        payload["new_events"] = new_events
        self.progress.emit(payload)


class ExperimentController(QObject):
    """
    Central Application Core controller connecting GUI screens, ConfigurationValidator,
    ExecutionWorker, ExperimentDatabase, and live psutil host telemetry.
    """

    experiment_started = Signal(dict)
    run_started = Signal(dict)
    progress_updated = Signal(dict)
    run_finished = Signal(dict)
    batch_finished = Signal(list)
    experiment_stopped = Signal()
    experiment_error = Signal(str)
    system_telemetry = Signal(dict)
    database_updated = Signal()

    def __init__(self, db: Optional[ExperimentDatabase] = None, parent=None):
        super().__init__(parent)
        self.db = db or ExperimentDatabase()
        self._thread: Optional[QThread] = None
        self._worker: Optional[ExecutionWorker] = None
        self._active_config: Dict[str, Any] = {}
        self._active_batch_id: Optional[str] = None
        self._running = False
        self._stop_requested = False
        self._pending_results: Optional[List[Dict[str, Any]]] = None
        self._pending_error: Optional[str] = None

        # Prime psutil cpu_percent
        psutil.cpu_percent(interval=None)
        self._telemetry_timer = QTimer(self)
        self._telemetry_timer.timeout.connect(self._emit_system_telemetry)
        self._telemetry_timer.start(1500)

    def is_running(self) -> bool:
        return self._running

    def get_dashboard_summary(self) -> Dict[str, Any]:
        summary = self.db.get_dashboard_summary()
        summary["running_experiments"] = 1 if self._running else 0
        mem = psutil.virtual_memory()
        summary["cpu_percent"] = psutil.cpu_percent(interval=None)
        summary["ram_percent"] = mem.percent
        summary["ram_used_gb"] = mem.used / (1024 ** 3)
        summary["ram_total_gb"] = mem.total / (1024 ** 3)
        summary["available_workers"] = psutil.cpu_count(logical=True) or 1
        summary["physical_cores"] = psutil.cpu_count(logical=False) or 1
        return summary

    def start_experiment(self, config: Dict[str, Any]) -> bool:
        if self._running:
            self.experiment_error.emit("An experiment is already running.")
            return False

        validation = ConfigurationValidator.validate(config)
        if not validation.is_valid:
            self.experiment_error.emit("\n".join(validation.errors))
            return False

        self._active_config = copy.deepcopy(config)
        self._active_batch_id = f"BATCH-{uuid.uuid4().hex[:8].upper()}"
        self._running = True
        self._stop_requested = False
        self._pending_results = None
        self._pending_error = None

        thread = QThread()
        worker = ExecutionWorker(self._active_config)
        self._thread = thread
        self._worker = worker
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.run_started.connect(self.run_started)
        worker.progress.connect(self.progress_updated)
        worker.run_finished.connect(self.run_finished)
        worker.all_finished.connect(self._on_worker_finished)
        worker.error.connect(self._on_worker_error)
        worker.all_finished.connect(thread.quit)
        worker.error.connect(thread.quit)
        thread.finished.connect(lambda t=thread, w=worker: self._on_thread_finished(t, w))

        self.experiment_started.emit(self._active_config)
        thread.start()
        return True

    def stop_experiment(self) -> None:
        if self._worker is not None and self._running:
            self._stop_requested = True
            self._worker.request_stop()

    def kill_worker(self) -> bool:
        if self._worker is not None and self._running:
            return self._worker.request_worker_kill()
        return False

    @Slot(list)
    def _on_worker_finished(self, results: List[Dict[str, Any]]) -> None:
        self._pending_results = self.db.save_batch(
            results, config=self._active_config, batch_id=self._active_batch_id
        )

    @Slot(str)
    def _on_worker_error(self, message: str) -> None:
        self._pending_error = message

    def _on_thread_finished(self, thread: QThread, worker: ExecutionWorker) -> None:
        worker.deleteLater()
        thread.deleteLater()
        if self._thread is thread:
            self._worker = None
            self._thread = None
            self._running = False

        pending_error = self._pending_error
        pending_results = self._pending_results
        self._pending_error = None
        self._pending_results = None

        if pending_error is not None:
            self.experiment_error.emit(pending_error)
            return

        if pending_results is not None:
            self.database_updated.emit()
            if self._stop_requested:
                self.experiment_stopped.emit()
            self.batch_finished.emit(pending_results)

    @Slot()
    def _emit_system_telemetry(self) -> None:
        mem = psutil.virtual_memory()
        self.system_telemetry.emit({
            "cpu_percent": psutil.cpu_percent(interval=None),
            "ram_percent": mem.percent,
            "ram_used_mb": mem.used / (1024 ** 2),
            "ram_total_mb": mem.total / (1024 ** 2),
            "available_workers": psutil.cpu_count(logical=True) or 1,
            "running_experiments": 1 if self._running else 0,
        })

    def shutdown(self) -> None:
        self._telemetry_timer.stop()
        if self._running and self._worker is not None:
            self._worker.request_stop()
        if self._thread is not None and self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(3000)
