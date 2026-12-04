import numpy as np
import threading

from engines.monitoring import SystemMonitor
from engines.computational.distributed import run_kmeans_distributed


def display_metrics(metrics):
    print(
        f"CPU: {metrics['cpu_percent']}% | "
        f"RAM: {metrics['ram_percent']}% | "
        f"Progress: {metrics['progress']:.2f} | "
        f"Workers: {metrics['active_workers']}"
    )


if __name__ == "__main__":

    rng = np.random.default_rng(42)
    X = rng.random((1000, 2))

    monitor = SystemMonitor(interval=1, callback=display_metrics)

    # Separate user stop signal from worker-kill signal
    stop_event = threading.Event()

    monitor.start()

    kill_timer = threading.Timer(
        4,
        monitor.request_worker_kill
    )
    kill_timer.start()

    try:
        result = run_kmeans_distributed(
            X,
            k=4,
            workers=2,
            chunk_size=50,
            max_iter=30,
            progress_callback=monitor.progress_callback,
            stop_event=stop_event,
            kill_event=monitor.kill_event
        )

        monitor.complete(result)

        print("\nFinal Result:")
        print("Status:", result["status"])
        print("Completed Tasks:", result["completed_tasks"])
        print("Failed Tasks:", result["failed_tasks"])
        print("Iterations:", result["iterations"])

        print("\nFault Tolerance Events:")
        for event in result["events"]:
            if event["type"] in (
                "worker_killed",
                "worker_lost",
                "worker_joined",
                "task_rescheduled",
                "task_failed"
            ):
                print(event)

        print("\nFault Tolerance Summary:")
        print(result.get("params", {}).get("fault_tolerance", "Not available"))

        print("\nFinal Monitoring Metrics:")
        print(monitor.get_metrics())

    finally:
        kill_timer.cancel()
        monitor.stop()