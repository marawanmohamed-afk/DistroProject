import numpy as np

from engines.monitoring import SystemMonitor
from engines.computational.multicore import (
    run_kmeans_multicore,
    run_monte_carlo_multicore
)


def test_kmeans_stop():

    monitor = SystemMonitor(interval=0.2)
    monitor.start()

    def callback(event):
        if event.get("event") == "task_done":
            monitor.request_stop()

    rng = np.random.default_rng(42)
    X = rng.normal(size=(200000, 2))

    result = run_kmeans_multicore(
        X,
        k=3,
        workers=2,
        chunk_size=1000,
        max_iter=20,
        progress_callback=callback,
        stop_event=monitor.stop_event
    )

    print("\nK-Means Status:", result["status"])
    print("Completed Tasks:", result["completed_tasks"])
    print("Monitoring Running:", monitor.running)

    monitor.stop()


def test_monte_carlo_stop():

    monitor = SystemMonitor(interval=0.2)
    monitor.start()

    def callback(event):
        if event.get("event") == "task_done":
            monitor.request_stop()

    result = run_monte_carlo_multicore(
        n_sims=10_000_000,
        workers=2,
        chunk_size=100_000,
        progress_callback=callback,
        stop_event=monitor.stop_event
    )

    print("\nMonte Carlo Status:", result["status"])
    print("Completed Tasks:", result["completed_tasks"])
    print("Monitoring Running:", monitor.running)

    monitor.stop()


if __name__ == "__main__":
    test_kmeans_stop()
    test_monte_carlo_stop()