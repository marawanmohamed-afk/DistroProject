import psutil
import threading
import time


class SystemMonitor:

    def __init__(self, interval=1, callback=None):

        self.interval = interval
        self.callback = callback

        self.running = False
        self.monitor_thread = None

        # Stops the computational execution
        self.stop_event = threading.Event()

        # Stops only the monitoring thread
        self.monitor_stop_event = threading.Event()

        # Used by the distributed engine to trigger worker failure
        self.kill_event = threading.Event()

        self.start_time = None
        self.lock = threading.Lock()

        # CPU and memory tracking
        self.cpu_samples_sum = 0.0
        self.cpu_samples_count = 0
        self.peak_memory_mb = 0.0

        self.metrics = {
            "cpu_percent": 0.0,
            "cpu_percent_avg": 0.0,
            "ram_percent": 0.0,
            "ram_used_mb": 0.0,
            "ram_total_mb": 0.0,
            "process_ram_mb": 0.0,
            "process_tree_ram_mb": 0.0,
            "peak_memory_mb": 0.0,
            "elapsed_time": 0.0,
            "active_workers": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "total_tasks": 0,
            "progress": 0.0,
            "current_event": None,
            "events": []
        }

        psutil.cpu_percent(interval=None)

    # Start monitoring and prepare execution events
    def start(self):

        if self.running:
            return

        self.running = True
        self.start_time = time.perf_counter()

        # Reset CPU and memory tracking
        self.cpu_samples_sum = 0.0
        self.cpu_samples_count = 0
        self.peak_memory_mb = 0.0

        # Reset metrics for a new execution
        with self.lock:

            self.metrics = {
                "cpu_percent": 0.0,
                "cpu_percent_avg": 0.0,
                "ram_percent": 0.0,
                "ram_used_mb": 0.0,
                "ram_total_mb": 0.0,
                "process_ram_mb": 0.0,
                "process_tree_ram_mb": 0.0,
                "peak_memory_mb": 0.0,
                "elapsed_time": 0.0,
                "active_workers": 0,
                "completed_tasks": 0,
                "failed_tasks": 0,
                "total_tasks": 0,
                "progress": 0.0,
                "current_event": None,
                "events": []
            }

        self.stop_event.clear()
        self.monitor_stop_event.clear()
        self.kill_event.clear()

        self.monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )

        self.monitor_thread.start()

    # Request computational execution to stop
    def request_stop(self):

        self.stop_event.set()

    # Stop monitoring thread only
    def stop(self):

        if not self.running:
            return

        self.running = False
        self.monitor_stop_event.set()

        if self.monitor_thread is not None:
            self.monitor_thread.join(timeout=2)

        if self.monitor_thread is None or not self.monitor_thread.is_alive():
            self._collect_metrics()

    # Background monitoring loop
    def _monitor_loop(self):

        while not self.monitor_stop_event.wait(self.interval):
            self._collect_metrics()

    # Get memory usage of the main process and its child processes
    def _get_process_tree_memory(self):

        process = psutil.Process()

        total_memory = 0.0
        main_process_memory = 0.0

        try:

            main_process_memory = (
                process.memory_info().rss / (1024 ** 2)
            )

            total_memory += main_process_memory

            children = process.children(recursive=True)

            for child in children:

                try:
                    total_memory += (
                        child.memory_info().rss / (1024 ** 2)
                    )

                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

        return main_process_memory, total_memory

    # Collect CPU and RAM metrics
    def _collect_metrics(self):

        cpu = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()

        process_ram, process_tree_ram = self._get_process_tree_memory()

        elapsed = time.perf_counter() - self.start_time

        with self.lock:

            # Calculate average CPU usage
            self.cpu_samples_sum += cpu
            self.cpu_samples_count += 1

            cpu_avg = (
                self.cpu_samples_sum / self.cpu_samples_count
                if self.cpu_samples_count > 0 else 0.0
            )

            # Track peak memory usage
            self.peak_memory_mb = max(
                self.peak_memory_mb,
                process_tree_ram
            )

            self.metrics.update({

                "cpu_percent": cpu,
                "cpu_percent_avg": cpu_avg,

                "ram_percent": memory.percent,
                "ram_used_mb": memory.used / (1024 ** 2),
                "ram_total_mb": memory.total / (1024 ** 2),

                "process_ram_mb": process_ram,
                "process_tree_ram_mb": process_tree_ram,
                "peak_memory_mb": self.peak_memory_mb,

                "elapsed_time": elapsed
            })

        self._notify()

    # Receive progress updates from computational engines
    def progress_callback(self, event):

        with self.lock:

            self.metrics.update(event)

            # Update total tasks for Monte Carlo
            if "total_tasks" in event:

                self.metrics["total_tasks"] = event["total_tasks"]

            # Update maximum possible tasks for K-Means
            elif "n_chunks" in event:

                max_iter = event.get("max_iter", 1)

                self.metrics["total_tasks"] = (
                    event["n_chunks"] * max_iter
                )

            # Update actual task count when execution completes
            if event.get("event") == "execution_completed":

                completed = event.get(
                    "completed_tasks",
                    self.metrics["completed_tasks"]
                )

                failed = event.get(
                    "failed_tasks",
                    self.metrics["failed_tasks"]
                )

                self.metrics["total_tasks"] = completed + failed

            # Record execution events
            if "event" in event:

                self.metrics["current_event"] = event["event"]

                self.metrics["events"].append({
                    "time": time.perf_counter() - self.start_time,
                    **event
                })

        self._notify()

    # Trigger worker failure in distributed execution
    def request_worker_kill(self):

        self.kill_event.set()

    # Notify GUI through callback
    def _notify(self):

        if self.callback is not None:

            data = self.get_metrics()

            try:
                self.callback(data)
            except Exception:
                pass

    # Return a safe copy of monitoring data
    def get_metrics(self):

        with self.lock:

            data = self.metrics.copy()
            data["events"] = self.metrics["events"].copy()

            return data

    # Mark monitoring as completed
    def complete(self, result):

        with self.lock:

            if result.get("status") == "ok":

                self.metrics["progress"] = 1.0

                self.metrics["completed_tasks"] = result.get(
                    "completed_tasks",
                    self.metrics["completed_tasks"]
                )

                self.metrics["failed_tasks"] = result.get(
                    "failed_tasks",
                    self.metrics["failed_tasks"]
                )

                self.metrics["total_tasks"] = (
                    self.metrics["completed_tasks"]
                    + self.metrics["failed_tasks"]
                )

                self.metrics["current_event"] = "execution_completed"

                self.metrics["events"].append({
                    "time": time.perf_counter() - self.start_time,
                    "event": "execution_completed",
                    "progress": 1.0
                })

        self._notify()
