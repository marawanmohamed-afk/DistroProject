import psutil
import threading
import time


class SystemMonitor:

    def __init__(self, interval=1, callback=None):

        self.interval = interval
        self.callback = callback

        self.running = False
        self.monitor_thread = None

        self.stop_event = threading.Event()

        # Used by the distributed engine to trigger worker failure
        self.kill_event = threading.Event()

        self.start_time = None

        self.lock = threading.Lock()

        self.metrics = {
            "cpu_percent": 0.0,
            "ram_percent": 0.0,
            "ram_used_mb": 0.0,
            "ram_total_mb": 0.0,
            "process_ram_mb": 0.0,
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

    # Start monitoring
    def start(self):

        if self.running:
            return

        self.running = True
        self.start_time = time.perf_counter()

        self.stop_event.clear()
        self.kill_event.clear()

        self.monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )

        self.monitor_thread.start()

    # Stop monitoring
    def stop(self):

        if not self.running:
            return

        self.running = False
        self.stop_event.set()

        if self.monitor_thread is not None:
            self.monitor_thread.join(timeout=2)

        # Collect final CPU and RAM metrics
        if self.monitor_thread is None or not self.monitor_thread.is_alive():
            self._collect_metrics()

    # Background monitoring loop
    def _monitor_loop(self):

        while not self.stop_event.wait(self.interval):
            self._collect_metrics()

    # Collect CPU and RAM metrics
    def _collect_metrics(self):

        cpu = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()

        process = psutil.Process()

        try:
            process_ram = process.memory_info().rss / (1024 ** 2)
        except psutil.NoSuchProcess:
            process_ram = 0.0

        elapsed = time.perf_counter() - self.start_time

        with self.lock:

            self.metrics.update({
                "cpu_percent": cpu,
                "ram_percent": memory.percent,
                "ram_used_mb": memory.used / (1024 ** 2),
                "ram_total_mb": memory.total / (1024 ** 2),
                "process_ram_mb": process_ram,
                "elapsed_time": elapsed
            })

        self._notify()

    # Receive progress updates from computational engines
    def progress_callback(self, event):

        with self.lock:

            self.metrics.update(event)

            # Normalize KMeans task information
            if "total_tasks" not in event and "n_chunks" in event:

                max_iter = event.get("max_iter", 1)

                self.metrics["total_tasks"] = (
                    event["n_chunks"] * max_iter
                )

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

        
    def complete(self, result):
        """
        Mark monitoring as completed when execution finishes successfully.
        """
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

                self.metrics["current_event"] = "execution_completed"

                self.metrics["events"].append({
                    "time": time.perf_counter() - self.start_time,
                    "event": "execution_completed",
                    "progress": 1.0
                })

        self._notify()        