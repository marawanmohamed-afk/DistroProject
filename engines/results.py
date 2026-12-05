"""
results.py
Benchmarking, correctness validation, charts and CSV export.
"""

import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from scipy.optimize import linear_sum_assignment


# ============================================================
# 1. PERFORMANCE METRICS
# ============================================================

def calculate_performance(result, baseline=None):
    """
    Calculate speedup and efficiency using a sequential baseline.
    """

    performance = result.setdefault("performance", {
        "speedup": None,
        "efficiency": None,
        "peak_memory_mb": None,
        "cpu_percent_avg": None,
    })

    if result.get("status") != "ok":
        return performance

    # Sequential execution is the baseline.
    if result.get("execution_mode") == "sequential":
        performance["speedup"] = 1.0
        performance["efficiency"] = 1.0
        return performance

    if not isinstance(baseline, dict):
        return performance

    if baseline.get("status") != "ok":
        return performance

    try:
        baseline_time = float(baseline["execution_time"])
        current_time = float(result["execution_time"])
        workers = float(result["workers"])

    except (KeyError, TypeError, ValueError):
        return performance

    # Validate all values before calculating.
    if not all(np.isfinite(v) for v in (
        baseline_time,
        current_time,
        workers
    )):
        return performance

    if baseline_time <= 0 or current_time <= 0 or workers <= 0:
        return performance

    speedup = baseline_time / current_time
    efficiency = speedup / workers

    if not np.isfinite(speedup) or not np.isfinite(efficiency):
        return performance

    performance["speedup"] = round(speedup, 4)
    performance["efficiency"] = round(efficiency, 4)

    return performance

def add_monitoring_metrics(result, metrics):
    """
    Add CPU and memory metrics collected by SystemMonitor.
    """

    if not isinstance(metrics, dict):
        return result

    if result.get("performance") is None:
        result["performance"] = {}

    result["performance"]["peak_memory_mb"] = metrics.get(
        "peak_memory_mb"
    )

    result["performance"]["cpu_percent_avg"] = metrics.get(
        "cpu_percent_avg"
    )

    return result

# ============================================================
# 2. K-MEANS CORRECTNESS
# ============================================================

def compare_kmeans_stats(stats, baseline_stats, tolerance=1e-5):
    """
    Compare K-Means results while accounting for different
    cluster ordering using Hungarian matching.
    """

    if not isinstance(stats, dict) or not isinstance(baseline_stats, dict):
        return None, None

    if "centers" not in stats or "centers" not in baseline_stats:
        return None, None

    if "inertia" not in stats or "inertia" not in baseline_stats:
        return None, None

    try:
        centers = np.asarray(stats["centers"], dtype=float)
        reference_centers = np.asarray(
            baseline_stats["centers"], dtype=float
        )

        inertia = float(stats["inertia"])
        reference_inertia = float(baseline_stats["inertia"])

    except (TypeError, ValueError):
        return None, None

    if centers.shape != reference_centers.shape:
        return False, None

    if centers.ndim != 2 or centers.size == 0:
        return False, None

    if not np.all(np.isfinite(centers)):
        return False, None

    if not np.all(np.isfinite(reference_centers)):
        return False, None

    if not np.isfinite(inertia) or not np.isfinite(reference_inertia):
        return False, None

    # Calculate pairwise distances between cluster centers.
    distances = np.linalg.norm(
        centers[:, np.newaxis, :] -
        reference_centers[np.newaxis, :, :],
        axis=2
    )

    # Match clusters regardless of their ordering.
    rows, cols = linear_sum_assignment(distances)

    matched_centers = centers[rows]
    expected_centers = reference_centers[cols]

    center_diff = float(
        np.max(np.abs(matched_centers - expected_centers))
    )

    inertia_diff = abs(inertia - reference_inertia)

    max_diff = max(center_diff, inertia_diff)

    matches = max_diff <= tolerance

    return bool(matches), round(max_diff, 8)
# ============================================================
# 3. MONTE CARLO CORRECTNESS
# ============================================================

def compare_monte_carlo_stats(stats, baseline_stats, tolerance=1e-5):
    """
    Compare Monte Carlo results using all expected statistical metrics.
    """

    if not isinstance(stats, dict) or not isinstance(baseline_stats, dict):
        return None, None

    required_metrics = [
        "mean_return",
        "loss_prob",
        "var_95",
        "cvar_worst_1pct",
        "min_return",
        "mean_portfolio_value",
        "cvar_worst_1pct_portfolio_value",
        "min_portfolio_value",
        "std_error"
    ]

    # Ensure all expected metrics exist in both results.
    if not all(
        key in stats and key in baseline_stats
        for key in required_metrics
    ):
        return None, None

    try:
        differences = []

        for key in required_metrics:

            value = float(stats[key])
            baseline_value = float(baseline_stats[key])

            if not np.isfinite(value) or not np.isfinite(baseline_value):
                return None, None

            differences.append(abs(value - baseline_value))

    except (TypeError, ValueError):
        return None, None

    max_diff = max(differences)

    matches = max_diff <= tolerance

    return bool(matches), round(max_diff, 8)
# ============================================================
# 4. ANALYTICAL REFERENCE
# ============================================================

def check_reference(result):
    """
    Check Monte Carlo mean return against its analytical value.
    """

    if result.get("algorithm") != "monte_carlo":
        return None

    stats = result.get("stats")

    if not isinstance(stats, dict):
        return None

    try:
        from algorithms.monte_carlo import analytic_mean_return

        exact_mean = float(analytic_mean_return())
        mean = float(stats["mean_return"])
        std_error = float(stats["std_error"])

    except (ImportError, KeyError, TypeError, ValueError):
        return None

    # Validate numerical values.
    if not all(np.isfinite(value) for value in (
        exact_mean,
        mean,
        std_error
    )):
        return None

    if std_error < 0:
        return None

    # Allow a difference within three standard errors.
    return bool(abs(mean - exact_mean) <= 3 * std_error)

# ============================================================
# 5. GENERAL CORRECTNESS VALIDATION
# ============================================================

def check_correctness(result, baseline=None, tolerance=1e-5):
    """
    Validate a result against its sequential baseline.
    """

    correctness = result.setdefault("correctness", {
        "matches_sequential": None,
        "max_abs_diff": None,
        "matches_reference": None,
    })

    if result.get("status") != "ok":
        return correctness

    correctness["matches_reference"] = check_reference(result)

    if result.get("execution_mode") == "sequential":
        correctness["matches_sequential"] = True
        correctness["max_abs_diff"] = 0.0
        return correctness

    if not baseline or baseline.get("status") != "ok":
        return correctness

    if result.get("algorithm") != baseline.get("algorithm"):
        return correctness

    algorithm = result.get("algorithm")

    if algorithm == "kmeans":
        matches, max_diff = compare_kmeans_stats(
            result.get("stats"),
            baseline.get("stats"),
            tolerance
        )

    elif algorithm == "monte_carlo":
        matches, max_diff = compare_monte_carlo_stats(
            result.get("stats"),
            baseline.get("stats"),
            tolerance
        )

    else:
        return correctness

    correctness["matches_sequential"] = matches
    correctness["max_abs_diff"] = max_diff

    return correctness


# ============================================================
# 6. PROCESS ALL RESULTS
# ============================================================

def analyze_results(results, tolerance=1e-5):
    """
    Fill performance and correctness fields for all results.

    Returns the same list after updating its result dictionaries.
    """

    # Find sequential baselines.
    baselines = {}

    for result in results:
        if (
            result.get("execution_mode") == "sequential"
            and result.get("status") == "ok"
        ):
            key = (
                result.get("algorithm"),
                result.get("seed"),
                result.get("repetition"),
                json.dumps(result.get("dataset", {}), sort_keys=True),
            )

            baselines[key] = result

    # Process all results.
    for result in results:

        key = (
            result.get("algorithm"),
            result.get("seed"),
            result.get("repetition"),
            json.dumps(result.get("dataset", {}), sort_keys=True),
        )

        baseline = baselines.get(key)

        calculate_performance(result, baseline)

        check_correctness(
            result,
            baseline,
            tolerance
        )

    return results


# ============================================================
# 7. CSV EXPORT
# ============================================================

def export_results_csv(results, filename="benchmark_results.csv"):
    """
    Export result dictionaries to CSV.
    Nested dictionaries and lists are stored as JSON strings.
    """

    if not results:
        raise ValueError("No results available for export.")

    rows = []

    for result in results:
        row = {}

        for key, value in result.items():

            if isinstance(value, (dict, list)):
                row[key] = json.dumps(value, default=str)

            else:
                row[key] = value

        rows.append(row)

    df = pd.DataFrame(rows)

    df.to_csv(filename, index=False)

    return filename


# ============================================================
# 8. EXECUTION TIME CHART
# ============================================================

def plot_execution_time(results):
    valid = [
        r for r in results
        if r.get("status") == "ok"
    ]

    if not valid:
        raise ValueError("No successful results to plot.")

    fig, ax = plt.subplots(figsize=(10, 5))

    for algorithm in sorted(set(r["algorithm"] for r in valid)):

        selected = [
            r for r in valid
            if r["algorithm"] == algorithm
        ]

        modes = [r["execution_mode"] for r in selected]
        times = [r["execution_time"] for r in selected]

        ax.plot(modes, times, marker="o", label=algorithm)

    ax.set_title("Execution Time Comparison")
    ax.set_xlabel("Execution Mode")
    ax.set_ylabel("Execution Time (seconds)")
    ax.legend()
    ax.grid(True, alpha=0.3)

    fig.tight_layout()

    return fig


# ============================================================
# 9. SPEEDUP CHART
# ============================================================

def plot_speedup(results):
    valid = [
        r for r in results
        if r.get("status") == "ok"
        and r.get("performance", {}).get("speedup") is not None
    ]

    if not valid:
        raise ValueError("No speedup data available.")

    fig, ax = plt.subplots(figsize=(10, 5))

    labels = [
        f"{r['algorithm']}\n{r['execution_mode']}"
        for r in valid
    ]

    values = [
        r["performance"]["speedup"]
        for r in valid
    ]

    ax.bar(labels, values)

    ax.axhline(1, linestyle="--", label="Sequential baseline")

    ax.set_title("Speedup Comparison")
    ax.set_ylabel("Speedup")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()

    return fig


# ============================================================
# 10. EFFICIENCY CHART
# ============================================================

def plot_efficiency(results):
    valid = [
        r for r in results
        if r.get("status") == "ok"
        and r.get("execution_mode") != "sequential"
        and r.get("performance", {}).get("efficiency") is not None
    ]

    if not valid:
        raise ValueError("No efficiency data available.")

    fig, ax = plt.subplots(figsize=(10, 5))

    labels = [
        f"{r['algorithm']}\n{r['execution_mode']}"
        for r in valid
    ]

    values = [
        r["performance"]["efficiency"]
        for r in valid
    ]

    ax.bar(labels, values)

    ax.set_title("Parallel Efficiency")
    ax.set_ylabel("Efficiency")
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()

    return fig


# ============================================================
# 11. WORKER TIMELINE / GANTT CHART
# ============================================================

def plot_worker_timeline(result):
    """
    Display task execution intervals for each worker.
    """

    tasks = []

    for task in result.get("task_times", []):
        if (
            task.get("status") != "ok"
            or task.get("start") is None
            or task.get("end") is None
            or task.get("worker_id") is None
        ):
            continue

        start = float(task["start"])
        end = float(task["end"])

        if not np.isfinite(start) or not np.isfinite(end):
            continue

        if end < start:
            continue

        tasks.append({
            **task,
            "start": start,
            "end": end
        })

    if not tasks:
        raise ValueError("No task timing information available.")

    workers = sorted(set(t["worker_id"] for t in tasks))

    worker_positions = {
        worker: index for index, worker in enumerate(workers)
    }

    first_start = min(task["start"] for task in tasks)

    fig, ax = plt.subplots(figsize=(12, max(4, len(workers) * 0.7)))

    for task in tasks:
        worker = task["worker_id"]
        start = task["start"] - first_start
        duration = task["end"] - task["start"]

        position = worker_positions[worker]

        ax.barh(
            position,
            duration,
            left=start,
            height=0.5
        )

    ax.set_yticks(range(len(workers)))
    ax.set_yticklabels(workers)

    ax.set_title(
        f"Worker Timeline - {result.get('algorithm', 'Unknown')} "
        f"({result.get('execution_mode', 'Unknown')})"
    )

    ax.set_xlabel("Elapsed Time (seconds)")
    ax.set_ylabel("Worker")
    ax.grid(axis="x", alpha=0.3)

    fig.tight_layout()

    return fig


# ============================================================
# 12. PLOT FUNCTIONS FOR PDF REPORT (save to file)
# ============================================================

def plot_time(results, save_path=None):
    """
    Plot execution time chart, optionally save to file.
    Compatible with report.py interface.
    """
    fig = plot_execution_time(results)
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close(fig)
        return save_path
    return fig


def plot_gantt(result, save_path=None):
    """
    Plot worker timeline (Gantt) chart, optionally save to file.
    Compatible with report.py interface.
    """
    fig = plot_worker_timeline(result)
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close(fig)
        return save_path
    return fig


def plot_worker_times(result, save_path=None):
    """
    Plot worker load balance chart (bar chart of worker times).
    """
    worker_times = result.get("worker_times", {})
    
    if not worker_times:
        raise ValueError("No worker timing information available.")
    
    workers = list(worker_times.keys())
    times = [worker_times[w] for w in workers]
    
    fig, ax = plt.subplots(figsize=(10, 5))
    
    bars = ax.bar(range(len(workers)), times, color='steelblue', alpha=0.7)
    ax.set_xticks(range(len(workers)))
    ax.set_xticklabels(workers, rotation=45, ha='right')
    ax.set_ylabel("Active Time (seconds)")
    ax.set_title(
        f"Worker Load Balance - {result.get('algorithm', 'Unknown')} "
        f"({result.get('execution_mode', 'Unknown')})"
    )
    ax.grid(axis="y", alpha=0.3)
    
    # Add value labels on bars
    for bar, time_val in zip(bars, times):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                f'{time_val:.2f}', ha='center', va='bottom', fontsize=9)
    
    fig.tight_layout()
    
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close(fig)
        return save_path
    return fig


def summarize(results):
    """
    Create summary table data for PDF report.
    Returns list of dicts with flattened result data.
    """
    summary = []
    
    for r in results:
        if r.get("status") != "ok":
            continue
            
        perf = r.get("performance", {})
        corr = r.get("correctness", {})
        
        summary.append({
            "mode": r.get("execution_mode", "unknown"),
            "workers": r.get("workers", 1),
            "scheduling": r.get("scheduling", "N/A"),
            "load_balanced": r.get("load_balanced", False),
            "ok_runs": 1,
            "time": r.get("execution_time"),
            "speedup": perf.get("speedup"),
            "efficiency": perf.get("efficiency"),
            "peak_mem_mb": perf.get("peak_memory_mb"),
            "cpu_avg": perf.get("cpu_percent_avg"),
            "correct": corr.get("matches_sequential"),
        })
    
    return summary