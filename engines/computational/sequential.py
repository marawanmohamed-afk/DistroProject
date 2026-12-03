"""
Sequential execution engine (T1 baseline) for K-Means and Monte Carlo.

One process, plain loops, no Pool / Dask. It follows the same conventions as
multicore.py and distributed.py (same signatures, same task ids, same progress
events, same unified result dict built by multicore._build_result), so the GUI,
monitoring and results engines can call every mode in the same way.

Left as None on purpose (filled elsewhere):
  speedup / efficiency / correctness      -> engines/results.py
  peak_memory_mb / cpu_percent_avg        -> engines/monitoring.py
"""
import time

import numpy as np

from algorithms import kmeans as km
from algorithms import monte_carlo as mc
from engines.computational.multicore import _build_result, _emit, _mc_task


def _kmeans_task(chunk, centers, task_id):
    """Same contract as the multicore / distributed K-Means tasks: (ok, payload)."""
    try:
        return True, km.process_chunk(chunk, centers, task_id)
    except Exception as exc:
        return False, {"task_id": task_id, "error": repr(exc)}


def _as_sequential(res, chunk_size_used):
    """Adjust the shared result builder's output to the schema's sequential values."""
    res["execution_mode"] = "sequential"
    res["comm_overhead"] = None            # no communication in one process
    res["chunk_size"] = None               # schema: None for sequential
    res["params"]["chunk_size_used"] = chunk_size_used
    return res


# ----------------------------------------------------------------------
# K-Means
# ----------------------------------------------------------------------
def run_kmeans_sequential(X, k, workers=None, chunk_size=10_000, scheduling=None,
                          load_balanced=False, seed=42, max_iter=100, tol=1e-4,
                          init_centers=None, repetition=1, source="synthetic",
                          progress_callback=None, stop_event=None, **_):
    """
    Returns the unified result dict (see shared/schema.py).
    workers / scheduling / load_balanced are accepted so every engine can be
    called with the same kwargs; they are ignored (workers is always 1).
    """
    if len(X) == 0:
        raise ValueError("Dataset is empty.")
    if chunk_size < 1:
        raise ValueError("chunk_size must be >= 1.")

    chunks = km.make_chunks(X, chunk_size)
    n_chunks = len(chunks)
    centers = (km.init_centers(X, k, seed) if init_centers is None
               else np.array(init_centers, dtype=np.float64).copy())
    data_var = float(np.mean(np.var(X, axis=0)))

    task_times, events = [], []
    completed = failed = iterations = 0
    status, sse = "ok", None

    t0 = time.perf_counter()
    for it in range(1, max_iter + 1):
        results, done_in_iter, failed_in_iter = [], 0, 0

        for i, chunk in enumerate(chunks):
            if stop_event is not None and stop_event.is_set():
                status = "stopped"
                break
            task_id = (it - 1) * n_chunks + i
            ok, payload = _kmeans_task(chunk, centers, task_id)
            done_in_iter += 1
            if ok:
                ti = payload["task_info"]
                results.append(payload)
                completed += 1
                task_times.append({"task_id": ti["task_id"], "worker_id": ti["worker_id"],
                                   "start": round(ti["start"] - t0, 4),
                                   "end": round(ti["end"] - t0, 4), "status": "ok"})
            else:
                failed += 1
                failed_in_iter += 1
                task_times.append({"task_id": task_id, "worker_id": None,
                                   "start": None, "end": None, "status": "failed"})
                events.append({"t": round(time.perf_counter() - t0, 4),
                               "type": "task_failed", "task_id": task_id,
                               "message": payload["error"]})
            _emit(progress_callback, event="task_done", algorithm="kmeans",
                  iteration=it, max_iter=max_iter, chunks_done=done_in_iter,
                  n_chunks=n_chunks, completed_tasks=completed, failed_tasks=failed,
                  active_workers=1, elapsed=time.perf_counter() - t0,
                  progress=((it - 1) + done_in_iter / n_chunks) / max_iter)

        if status == "stopped":
            break
        if failed_in_iter:
            status = "failed"
            break

        results.sort(key=lambda r: r["task_info"]["task_id"])
        new_centers = km.update_centers([r["partial_sums"] for r in results],
                                        [r["partial_counts"] for r in results], centers)
        sse = float(sum(r["partial_sse"] for r in results))
        converged = km.has_converged(centers, new_centers, tol, data_var)
        centers, iterations = new_centers, it
        _emit(progress_callback, event="iteration_done", algorithm="kmeans",
              iteration=it, max_iter=max_iter, sse=sse, converged=converged)
        if converged:
            break
    elapsed = time.perf_counter() - t0

    res = _build_result(
        algorithm="kmeans", status=status, workers=1, chunk_size=None,
        scheduling=None, load_balanced=False, repetition=repetition, seed=seed,
        elapsed=elapsed, iterations=iterations, completed=completed, failed=failed,
        task_times=sorted(task_times, key=lambda t: t["task_id"]), events=events,
        startup=0.0,
        dataset={"n_samples": int(X.shape[0]), "n_features": int(X.shape[1]), "source": source},
        params={"k": k, "max_iter": max_iter, "tol": tol, "n_chunks": n_chunks},
        stats={"inertia": sse, "centers": centers.tolist()} if status == "ok" else {},
    )
    return _as_sequential(res, chunk_size)


# ----------------------------------------------------------------------
# Monte Carlo
# ----------------------------------------------------------------------
def run_monte_carlo_sequential(n_sims, workers=None, chunk_size=100_000, scheduling=None,
                               load_balanced=False, seed=42, repetition=1,
                               progress_callback=None, stop_event=None, **_):
    """Returns the unified result dict (see shared/schema.py)."""
    if n_sims < 1 or chunk_size < 1:
        raise ValueError("n_sims and chunk_size must be >= 1.")

    tasks = mc.make_tasks(n_sims, chunk_size, seed)      # same chunks + seeds as every mode
    partials, task_times, events = [], [], []
    failed, status = 0, "ok"

    wall0 = time.time()                                  # simulate_chunk uses time.time()
    t0 = time.perf_counter()
    for task in tasks:
        if stop_event is not None and stop_event.is_set():
            status = "stopped"
            break
        ok, payload = _mc_task(task)
        if ok:
            partials.append(payload)
            task_times.append({"task_id": payload["task_id"],
                               "worker_id": f"pid-{payload['pid']}",
                               "start": round(payload["start"] - wall0, 4),
                               "end": round(payload["end"] - wall0, 4), "status": "ok"})
        else:
            failed += 1
            task_times.append({"task_id": payload["task_id"], "worker_id": None,
                               "start": None, "end": None, "status": "failed"})
            events.append({"t": round(time.perf_counter() - t0, 4), "type": "task_failed",
                           "task_id": payload["task_id"], "message": payload["error"]})
        _emit(progress_callback, event="task_done", algorithm="monte_carlo",
              completed_tasks=len(partials), failed_tasks=failed, total_tasks=len(tasks),
              active_workers=1, elapsed=time.perf_counter() - t0,
              progress=(len(partials) + failed) / len(tasks))
    elapsed = time.perf_counter() - t0

    if status == "ok" and failed:
        status = "failed"
    partials.sort(key=lambda p: p["task_id"])
    stats = mc.combine(partials) if status == "ok" else {}

    res = _build_result(
        algorithm="monte_carlo", status=status, workers=1, chunk_size=None,
        scheduling=None, load_balanced=False, repetition=repetition, seed=seed,
        elapsed=elapsed, iterations=None, completed=len(partials), failed=failed,
        task_times=sorted(task_times, key=lambda t: t["task_id"]), events=events,
        startup=0.0,
        dataset={"n_simulations": n_sims, "completed_simulations": sum(p["n"] for p in partials),
                 "n_assets": len(mc.WEIGHTS)},
        params={"var_confidence": mc.CONFIDENCE, "worst_pct": mc.TAIL, "n_tasks": len(tasks)},
        stats=stats,
    )
    return _as_sequential(res, chunk_size)


# test
if __name__ == "__main__":
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(c, 1.0, size=(10_000, 2)) for c in (0, 6, 12, 18)])

    print("K-Means")
    r = run_kmeans_sequential(X, k=4, chunk_size=10_000)
    print(f"  time={r['execution_time']:.2f}s iters={r['iterations']} "
          f"inertia={r['stats']['inertia']:.1f} status={r['status']}")

    print("Monte Carlo")
    r = run_monte_carlo_sequential(200_000, chunk_size=50_000)
    print(f"  time={r['execution_time']:.2f}s mean={r['stats']['mean_return']} "
          f"var95={r['stats']['var_95']} status={r['status']}")
