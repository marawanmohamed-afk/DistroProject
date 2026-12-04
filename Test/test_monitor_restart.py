from engines.monitoring import SystemMonitor


def test_monitor_restart():

    monitor = SystemMonitor(interval=0.1)

    # First execution
    monitor.start()

    monitor.progress_callback({
        "event": "task_done",
        "completed_tasks": 5,
        "total_tasks": 10,
        "progress": 0.5
    })

    print("First Run:")
    print(monitor.get_metrics()["completed_tasks"])
    print(monitor.get_metrics()["progress"])

    monitor.stop()

    # Second execution using the same monitor
    monitor.start()

    metrics = monitor.get_metrics()

    print("\nSecond Run:")
    print("Completed Tasks:", metrics["completed_tasks"])
    print("Progress:", metrics["progress"])
    print("Events:", metrics["events"])

    assert metrics["completed_tasks"] == 0
    assert metrics["progress"] == 0.0
    assert metrics["events"] == []

    monitor.stop()

    print("\nMonitoring restart test passed!")


if __name__ == "__main__":
    test_monitor_restart()