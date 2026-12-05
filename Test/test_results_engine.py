import numpy as np
import matplotlib.pyplot as plt

from algorithms import kmeans as km

from engines.computational.sequential import (
    run_kmeans_sequential,
    run_monte_carlo_sequential
)

from engines.computational.multicore import (
    run_kmeans_multicore,
    run_monte_carlo_multicore
)

from engines.computational.distributed import (
    run_kmeans_distributed,
    run_monte_carlo_distributed
)

from engines.monitoring import SystemMonitor

from engines.results import (
    analyze_results,
    add_monitoring_metrics,
    export_results_csv,
    plot_execution_time,
    plot_speedup,
    plot_efficiency,
    plot_worker_timeline
)


def run_monitored(function, *args, **kwargs):

    monitor = SystemMonitor(interval=0.1)

    monitor.start()

    try:
        result = function(
            *args,
            progress_callback=monitor.progress_callback,
            **kwargs
        )

    finally:
        monitor.stop()

    monitor.complete(result)

    metrics = monitor.get_metrics()

    add_monitoring_metrics(result, metrics)

    return result


def main():

    results = []
    workers = 2

    # ---------------- K-MEANS ----------------

    rng = np.random.default_rng(0)

    X = np.vstack([
        rng.normal(c, 1.0, size=(2000, 2))
        for c in (0, 6, 12, 18)
    ])

    k = 4
    chunk = 2000
    init = km.init_centers(X, k, 42)

    print("Running K-Means...")

    results.append(
        run_monitored(
            run_kmeans_sequential,
            X, k,
            chunk_size=chunk,
            init_centers=init
        )
    )

    results.append(
        run_monitored(
            run_kmeans_multicore,
            X, k,
            workers=workers,
            chunk_size=chunk,
            init_centers=init
        )
    )

    results.append(
        run_monitored(
            run_kmeans_distributed,
            X, k,
            workers=workers,
            chunk_size=chunk,
            init_centers=init
        )
    )

    # ---------------- MONTE CARLO ----------------

    print("\nRunning Monte Carlo...")

    n = 20000
    chunk = 5000

    results.append(
        run_monitored(
            run_monte_carlo_sequential,
            n,
            chunk_size=chunk,
            seed=42
        )
    )

    results.append(
        run_monitored(
            run_monte_carlo_multicore,
            n,
            workers=workers,
            chunk_size=chunk,
            seed=42
        )
    )

    results.append(
        run_monitored(
            run_monte_carlo_distributed,
            n,
            workers=workers,
            chunk_size=chunk,
            seed=42
        )
    )

    # ---------------- MONTE CARLO STATS ----------------

    print("\nMonte Carlo Sequential Stats:")
    print(results[3]["stats"])

    # ---------------- ANALYSIS ----------------

    print("\nAnalyzing results...")

    analyze_results(results)

    print("\nSequential Params:")
    print(results[0]["params"])

    for r in results:

        print("\n", r["algorithm"], "-", r["execution_mode"])
        print("Status:", r["status"])
        print("Execution Time:", r["execution_time"], "seconds")
        print("Performance:", r["performance"])
        print("Correctness:", r["correctness"])

    # ---------------- CSV EXPORT ----------------

    print("\nExporting results to CSV...")

    export_results_csv(
        results,
        filename="benchmark_results.csv"
    )

    print("CSV exported successfully!")

    # ---------------- CHARTS ----------------

    print("\nGenerating charts...")

    charts = {
        "execution_time": plot_execution_time(results),
        "speedup": plot_speedup(results),
        "efficiency": plot_efficiency(results)
    }

    for name, fig in charts.items():

        fig.savefig(f"{name}.png")

        print(f"{name}.png generated successfully!")

        plt.close(fig)

    # ---------------- WORKER TIMELINE ----------------

    print("\nGenerating worker timeline charts...")

    for r in results:

        fig = plot_worker_timeline(r)

        filename = (
            f"worker_timeline_"
            f"{r['algorithm']}_"
            f"{r['execution_mode']}.png"
        )

        fig.savefig(filename)

        print(f"{filename} generated successfully!")

        plt.close(fig)

    print("\nTest completed.")


if __name__ == "__main__":
    main()