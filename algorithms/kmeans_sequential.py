import time
import numpy as np
from sklearn.datasets import make_blobs
from sklearn.cluster import KMeans as SklearnKMeans

from kmeans_core import init_centers, process_chunk, update_centers, has_converged


def run_kmeans_sequential(
    X: np.ndarray,
    k: int = 5,
    max_iter: int = 100,
    tol: float = 1e-4,
    seed: int = 42,
    repetition: int = 1,
    dataset_source: str = "synthetic",
) -> dict:
    """Runs K-Means sequentially in one process and returns the standardized result dict."""
    t0 = time.perf_counter()
    centers = init_centers(X, k, seed)

    task_times = []
    worker_times = {}
    inertia = 0.0
    iterations = 0
    status = "ok"

    data_var = float(np.mean(np.var(X, axis=0)))

    for it in range(1, max_iter + 1):
        iterations = it
        out = process_chunk(X, centers, task_id=it - 1)

        # Normalize task start/end timestamps relative to the start of the run (t0)
        t_info = out["task_info"]
        t_info["start"] = round(t_info["start"] - t0, 6)
        t_info["end"] = round(t_info["end"] - t0, 6)
        task_times.append(t_info)

        wid = t_info["worker_id"]
        worker_times[wid] = round(worker_times.get(wid, 0.0) + (t_info["end"] - t_info["start"]), 6)

        inertia = out["partial_sse"]
        new_centers = update_centers([out["partial_sums"]], [out["partial_counts"]], centers)

        if has_converged(centers, new_centers, tol, data_var):
            centers = new_centers
            break

        centers = new_centers

    total_time = time.perf_counter() - t0

    return {
        "algorithm": "kmeans",
        "execution_mode": "sequential",
        "status": status,
        "workers": 1,
        "chunk_size": None,
        "scheduling": None,
        "load_balanced": False,
        "repetition": repetition,
        "seed": seed,
        "execution_time": round(total_time, 6),
        "comm_overhead": 0.0,
        "iterations": iterations,
        "completed_tasks": len(task_times),
        "failed_tasks": 0,
        "worker_times": worker_times,
        "task_times": task_times,
        "events": [],
        "performance": {
            "speedup": 1.0,
            "efficiency": 1.0,
            "peak_memory_mb": None,
            "cpu_percent_avg": None,
        },
        "correctness": {
            "matches_sequential": True,
            "max_abs_diff": 0.0,
            "matches_reference": None,
        },
        "dataset": {
            "n_samples": len(X),
            "n_features": X.shape[1],
            "source": dataset_source,
        },
        "params": {
            "k": k,
            "max_iter": max_iter,
            "tol": tol,
        },
        "stats": {
            "inertia": inertia,
            "centers": centers.tolist(),
        },
    }


# --- Sanity Check against Scikit-Learn ---
if __name__ == "__main__":
    X_test, _ = make_blobs(n_samples=10_000, centers=5, n_features=2, random_state=42)
    res = run_kmeans_sequential(X_test, k=5, seed=42)

    # Start sklearn from the exact same initial centers for a 1-to-1 comparison
    start_c = init_centers(X_test, k=5, seed=42)
    sk = SklearnKMeans(n_clusters=5, init=start_c, n_init=1, max_iter=100, tol=1e-4).fit(X_test)

    our_centers = np.array(res["stats"]["centers"])
    diff = float(np.max(np.abs(our_centers - sk.cluster_centers_)))
    res["correctness"]["max_abs_diff"] = diff
    res["correctness"]["matches_reference"] = bool(diff < 1e-4)

    print(f"Time: {res['execution_time']}s | Iterations: {res['iterations']}")
    print(f"Our Inertia: {res['stats']['inertia']:.2f} | Sklearn Inertia: {sk.inertia_:.2f}")
    print(f"Max Center Diff: {diff:.8f} | Matches Sklearn: {res['correctness']['matches_reference']}")