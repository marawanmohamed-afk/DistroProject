import multiprocessing

from engines.monitoring import SystemMonitor
from engines.computational.distributed import run_monte_carlo_distributed


def display_metrics(data):
    print(
        f"\rCPU: {data['cpu_percent']:.1f}% | "
        f"RAM: {data['ram_percent']:.1f}% | "
        f"Progress: {data['progress']:.2%} | "
        f"Workers: {data['active_workers']}",
        end="",
        flush=True
    )


def main():
    monitor = SystemMonitor(interval=1, callback=display_metrics)

    try:
        monitor.start()

        result = run_monte_carlo_distributed(
            n_sims=1_000_000,
            workers=2,
            chunk_size=100_000,
            scheduling="dynamic",
            load_balanced=False,
            seed=42,
            kill_after=0.2,
            repetition=1,
            progress_callback=monitor.progress_callback,
            stop_event=monitor.stop_event,
            kill_event=monitor.kill_event
        )

        print("\n\nFinal Result:")
        print("Status:", result.get("status"))
        print("Completed Tasks:", result.get("completed_tasks"))
        print("Failed Tasks:", result.get("failed_tasks"))

        print("\nFault Tolerance Events:")
        for event in result.get("events", []):
            if event.get("type") in (
                "worker_killed",
                "task_rescheduled",
                "worker_lost",
                "worker_joined"
            ):
                print(event)

        print("\nFault Tolerance Summary:")
        print(
            result.get("params", {}).get(
                "fault_tolerance", "Not available"
            )
        )

    finally:
        monitor.stop()

    print("\nFinal Monitoring Metrics:")
    print(monitor.get_metrics())


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()