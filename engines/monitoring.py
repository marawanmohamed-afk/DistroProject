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

        self.start_time = None

        self.metrics = {
            "cpu_percent": 0.0,
            "ram_percent": 0.0,
            "ram_used_mb": 0.0,
            "ram_total_mb": 0.0,
            "process_ram_mb": 0.0,
            "elapsed_time": 0.0
        }

        # Initialize CPU measurement
        psutil.cpu_percent(interval=None)

    def start(self):

        if self.running:
            return

        self.running = True
        self.start_time = time.time()

        self.stop_event.clear()

        self.monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )

        self.monitor_thread.start()

    def stop(self):

        if not self.running:
            return

        self.running = False
        self.stop_event.set()

        if self.monitor_thread is not None:
            self.monitor_thread.join(timeout=2)

    def _monitor_loop(self):

        while not self.stop_event.wait(self.interval):

            self._collect_metrics()

    def _collect_metrics(self):

        cpu = psutil.cpu_percent(interval=None)

        memory = psutil.virtual_memory()

        process = psutil.Process()

        elapsed = time.time() - self.start_time

        self.metrics = {
            "cpu_percent": cpu,

            "ram_percent": memory.percent,

            "ram_used_mb": memory.used / (1024 ** 2),

            "ram_total_mb": memory.total / (1024 ** 2),

            "process_ram_mb": process.memory_info().rss / (1024 ** 2),

            "elapsed_time": elapsed
        }

        # Send metrics to the GUI through callback
        if self.callback is not None:
            self.callback(self.metrics.copy())

    def get_metrics(self):

        return self.metrics.copy()
    
