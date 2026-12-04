import numpy as np

from engines.monitoring import SystemMonitor
from engines.computational.distributed import (
    run_kmeans_distributed,
    run_monte_carlo_distributed
)


def test_kmeans_stop():

    monitor = SystemMonitor(interval=0.2)
    monitor.start()

    def callback(event):
        if event.get("event") == "task_done":
            monitor.request_stop()

    rng = np.random.default_rng(42)
    X = rng.normal(size=(200000, 2))

    try:
        result = run_kmeans_distributed(
            X,
            k=3,
            workers=2,
            chunk_size=1000,
            max_iter=20,
            progress_callback=callback,
            stop_event=monitor.stop_event,
            prefetch=1
        )

        print("\nK-Means Status:", result["status"])
        print("Completed Tasks:", result["completed_tasks"])
        print("Monitoring Running:", monitor.running)

    finally:
        monitor.stop()


def test_monte_carlo_stop():

    monitor = SystemMonitor(interval=0.2)
    monitor.start()

    def callback(event):
        if event.get("event") == "task_done":
            monitor.request_stop()

    try:
        result = run_monte_carlo_distributed(
            n_sims=10_000_000,
            workers=2,
            chunk_size=100_000,
            progress_callback=callback,
            stop_event=monitor.stop_event,
            prefetch=1
        )

        print("\nMonte Carlo Status:", result["status"])
        print("Completed Tasks:", result["completed_tasks"])
        print("Monitoring Running:", monitor.running)

    finally:
        monitor.stop()


if __name__ == "__main__":
    test_kmeans_stop()
    test_monte_carlo_stop()