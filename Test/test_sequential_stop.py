import numpy as np

from engines.monitoring import SystemMonitor
from engines.computational.sequential import (
    run_kmeans_sequential,
    run_monte_carlo_sequential
)


def test_kmeans_stop():

    monitor = SystemMonitor(interval=0.2)
    monitor.start()

    def callback(event):
        if event.get("event") == "task_done":
            monitor.request_stop()

    rng = np.random.default_rng(42)
    X = rng.normal(size=(10000, 2))

    result = run_kmeans_sequential(
        X,
        k=3,
        chunk_size=1000,
        max_iter=10,
        stop_event=monitor.stop_event,
        progress_callback=callback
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

    result = run_monte_carlo_sequential(
        n_sims=1_000_000,
        chunk_size=100_000,
        stop_event=monitor.stop_event,
        progress_callback=callback
    )

    print("\nMonte Carlo Status:", result["status"])
    print("Completed Tasks:", result["completed_tasks"])
    print("Monitoring Running:", monitor.running)

    monitor.stop()


if __name__ == "__main__":
    test_kmeans_stop()
    test_monte_carlo_stop()