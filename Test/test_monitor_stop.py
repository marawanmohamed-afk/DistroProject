import time
from engines.monitoring import SystemMonitor


def main():

    monitor = SystemMonitor(interval=0.5)

    monitor.start()

    time.sleep(1)

    # Stop computation only
    monitor.request_stop()

    print("Computation stop requested:", monitor.stop_event.is_set())
    print("Monitoring still running:", monitor.running)
    print("Monitoring thread alive:", monitor.monitor_thread.is_alive())

    time.sleep(1)

    # Stop monitoring
    monitor.stop()

    print("Monitoring stopped:", not monitor.running)


if __name__ == "__main__":
    main()