import time

from engines.monitoring import SystemMonitor


def display_metrics(metrics):

    print(
        f"CPU: {metrics['cpu_percent']:.2f}% | "
        f"CPU Average: {metrics['cpu_percent_avg']:.2f}% | "
        f"Process RAM: {metrics['process_ram_mb']:.2f} MB | "
        f"Process Tree RAM: {metrics['process_tree_ram_mb']:.2f} MB | "
        f"Peak RAM: {metrics['peak_memory_mb']:.2f} MB"
    )


monitor = SystemMonitor(interval=0.5, callback=display_metrics)

monitor.start()

try:
    for _ in range(10):
        sum(i * i for i in range(1_000_000))
        time.sleep(0.5)

finally:
    monitor.stop()

print("\nFinal Metrics:")

metrics = monitor.get_metrics()

for key in [
    "cpu_percent",
    "cpu_percent_avg",
    "process_ram_mb",
    "process_tree_ram_mb",
    "peak_memory_mb",
    "elapsed_time"
]:
    print(f"{key}: {metrics[key]}")

assert metrics["cpu_percent_avg"] >= 0
assert metrics["process_tree_ram_mb"] >= metrics["process_ram_mb"]
assert metrics["peak_memory_mb"] >= metrics["process_tree_ram_mb"]

print("\nMonitoring metrics test passed!")
