"""
Multi-core execution engine for K-Means and Monte Carlo
"""
import math
import os
import time
from multiprocessing import Pool, cpu_count

import numpy as np

from algorithms import kmeans as km
from algorithms import monte_carlo as mc

def _emit(callback, **info):
    """Send a progress event to the monitoring engine; a broken callback must never kill a run."""
    if callback is None:
        return
    try:
        callback(info)
    except Exception:
        pass

def _dispatch(pool, func, tasks, costs, workers, scheduling, load_balanced):
    if load_balanced:                                  
        order = sorted(range(len(tasks)), key=lambda i: costs[i], reverse=True)
        return pool.imap_unordered(func, [tasks[i] for i in order], chunksize=1)
    if scheduling == "static":                         
        block = math.ceil(len(tasks) / workers)
        return pool.imap_unordered(func, tasks, chunksize=block)
    return pool.imap_unordered(func, tasks, chunksize=1)  # dynamic


def _worker_times(task_times):
    wt = {}
    for t in task_times:
        if t["status"] == "ok":
            wt[t["worker_id"]] = wt.get(t["worker_id"], 0.0) + (t["end"] - t["start"])
    return {w: round(v, 4) for w, v in sorted(wt.items())}


def _imbalance(worker_times):
    if len(worker_times) <= 1:
        return 0.0
    vals = list(worker_times.values())
    mean = sum(vals) / len(vals)
    return round(max(vals) / mean - 1.0, 4) if mean > 0 else 0.0


def _comm_overhead(task_times, workers, elapsed):
    d = [t["end"] - t["start"] for t in task_times if t["status"] == "ok"]
    return round(max(elapsed - sum(d) / workers, 0.0), 4) if d else None


def _build_result(*, algorithm, status, workers, chunk_size, scheduling, load_balanced,
                  repetition, seed, elapsed, iterations, completed, failed,
                  task_times, events, startup, dataset, params, stats):
    wt = _worker_times(task_times)
    params = dict(params, startup_time=round(startup, 4), imbalance_ratio=_imbalance(wt))
    return {
        "algorithm": algorithm,
        "execution_mode": "multicore",
        "status": status,

        "workers": workers,
        "chunk_size": chunk_size,
        "scheduling": "dynamic" if load_balanced else scheduling,
        "load_balanced": load_balanced,
        "repetition": repetition,
        "seed": seed,

        "execution_time": round(elapsed, 4),
        "comm_overhead": _comm_overhead(task_times, workers, elapsed),
        "iterations": iterations,

        "completed_tasks": completed,
        "failed_tasks": failed,
        "worker_times": wt,
        "task_times": task_times,
        "events": events,

        "performance": {"speedup": None, "efficiency": None,
                        "peak_memory_mb": None, "cpu_percent_avg": None},
        "correctness": {"matches_sequential": None, "max_abs_diff": None,
                        "matches_reference": None},

        "dataset": dataset,
        "params": params,
        "stats": stats,
    }


#K-Means
_CHUNKS = None  

def _init_kmeans_worker(chunks):
    global _CHUNKS
    _CHUNKS = chunks


def _kmeans_task(args):
    """Runs in a worker. Only (task_id, chunk index, centers) travel per task."""
    task_id, chunk_idx, centers = args
    try:
        return True, km.process_chunk(_CHUNKS[chunk_idx], centers, task_id)
    except Exception as exc:
        return False, {"task_id": task_id, "worker_id": f"pid-{os.getpid()}", "error": repr(exc)}


def run_kmeans_multicore(X, k, workers=None, chunk_size=10_000, scheduling="dynamic",
                         load_balanced=False, seed=42, max_iter=100, tol=1e-4,
                         init_centers=None, repetition=1, source="synthetic",
                         progress_callback=None, stop_event=None):
    """Returns the unified result dict (see shared/schema.py)."""
    if len(X) == 0:
        raise ValueError("Dataset is empty.")
    if chunk_size < 1:
        raise ValueError("chunk_size must be >= 1.")
    workers = workers or cpu_count()

    chunks = km.make_chunks(X, chunk_size)
    n_chunks = len(chunks)
    costs = [len(c) for c in chunks]
    centers = (km.init_centers(X, k, seed) if init_centers is None
               else np.array(init_centers, dtype=np.float64).copy())
    data_var = float(np.mean(np.var(X, axis=0)))       

    task_times, events = [], []
    completed = failed = iterations = 0
    status, sse, startup = "ok", None, 0.0

    t0 = time.perf_counter()
    with Pool(workers, initializer=_init_kmeans_worker, initargs=(chunks,)) as pool:
        startup = time.perf_counter() - t0

        for it in range(1, max_iter + 1):
            tasks = [((it - 1) * n_chunks + i, i, centers) for i in range(n_chunks)]
            results, done_in_iter, failed_in_iter = [], 0, 0

            for ok, payload in _dispatch(pool, _kmeans_task, tasks, costs,
                                         workers, scheduling, load_balanced):
                if stop_event is not None and stop_event.is_set():
                    status = "stopped"
                    break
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
                    task_times.append({"task_id": payload["task_id"], "worker_id": None,
                                       "start": None, "end": None, "status": "failed"})
                    events.append({"t": round(time.perf_counter() - t0, 4),
                                   "type": "task_failed", "task_id": payload["task_id"],
                                   "message": payload["error"]})
                _emit(progress_callback, event="task_done", algorithm="kmeans",
                      iteration=it, max_iter=max_iter, chunks_done=done_in_iter,
                      n_chunks=n_chunks, completed_tasks=completed, failed_tasks=failed,
                      active_workers=workers, elapsed=time.perf_counter() - t0,
                      progress=((it - 1) + done_in_iter / n_chunks) / max_iter)

            if status == "stopped":
                break
            if failed_in_iter:                         
                status = "failed"
                break

            # sort by task id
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

    return _build_result(
        algorithm="kmeans", status=status, workers=workers, chunk_size=chunk_size,
        scheduling=scheduling, load_balanced=load_balanced, repetition=repetition, seed=seed,
        elapsed=elapsed, iterations=iterations, completed=completed, failed=failed,
        task_times=sorted(task_times, key=lambda t: t["task_id"]), events=events,
        startup=startup,
        dataset={"n_samples": int(X.shape[0]), "n_features": int(X.shape[1]), "source": source},
        params={"k": k, "max_iter": max_iter, "tol": tol, "n_chunks": n_chunks},
        stats={"inertia": sse, "centers": centers.tolist()} if status == "ok" else {},
    )

# Monte Carlo
def _mc_task(task):
    try:
        return True, mc.simulate_chunk(task)
    except Exception as exc:
        return False, {"task_id": task[0], "error": repr(exc)}


def run_monte_carlo_multicore(n_sims, workers=None, chunk_size=100_000, scheduling="dynamic",
                              load_balanced=False, seed=42, repetition=1,
                              progress_callback=None, stop_event=None):
    """Returns the unified result dict (see shared/schema.py)."""
    if n_sims < 1 or chunk_size < 1:
        raise ValueError("n_sims and chunk_size must be >= 1.")
    workers = workers or cpu_count()

    tasks = mc.make_tasks(n_sims, chunk_size, seed)    
    costs = [t[1] for t in tasks]
    partials, task_times, events = [], [], []
    failed, status, startup = 0, "ok", 0.0

    wall0 = time.time()                                
    t0 = time.perf_counter()
    with Pool(workers) as pool:
        startup = time.perf_counter() - t0
        for ok, payload in _dispatch(pool, _mc_task, tasks, costs,
                                     workers, scheduling, load_balanced):
            if stop_event is not None and stop_event.is_set():
                status = "stopped"
                break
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
                  active_workers=workers, elapsed=time.perf_counter() - t0,
                  progress=(len(partials) + failed) / len(tasks))
    elapsed = time.perf_counter() - t0

    if status == "ok" and failed:
        status = "failed"
    partials.sort(key=lambda p: p["task_id"])
    stats = mc.combine(partials) if status == "ok" else {}

    return _build_result(
        algorithm="monte_carlo", status=status, workers=workers, chunk_size=chunk_size,
        scheduling=scheduling, load_balanced=load_balanced, repetition=repetition, seed=seed,
        elapsed=elapsed, iterations=None, completed=len(partials), failed=failed,
        task_times=sorted(task_times, key=lambda t: t["task_id"]), events=events,
        startup=startup,
        dataset={"n_simulations": n_sims, "completed_simulations": sum(p["n"] for p in partials),
                 "n_assets": len(mc.WEIGHTS)},
        params={"var_confidence": mc.CONFIDENCE, "worst_pct": mc.TAIL, "n_tasks": len(tasks)},
        stats=stats,
    )


#test
if __name__ == "__main__":    
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(c, 1.0, size=(10_000, 2)) for c in (0, 6, 12, 18)])

    print("K-Means")
    for sched, lb in (("static", False), ("dynamic", False), ("dynamic", True)):
        r = run_kmeans_multicore(X, k=2, workers=4, chunk_size=30_000, scheduling=sched,
                                 load_balanced=lb)
        print(f"  {sched:8} lb={lb!s:5} time={r['execution_time']:.2f}s "
              f"iters={r['iterations']} inertia={r['stats']['inertia']:.1f} "
              f"imbalance={r['params']['imbalance_ratio']}")

    print("Monte Carlo")
    for sched, lb in (("static", False), ("dynamic", False), ("dynamic", True)):
        r = run_monte_carlo_multicore(200_000, workers=2, chunk_size=50_000,
                                      scheduling=sched, load_balanced=lb)
        print(f"  {sched:8} lb={lb!s:5} time={r['execution_time']:.2f}s "
              f"mean={r['stats']['mean_return']} var95={r['stats']['var_95']} "
              f"imbalance={r['params']['imbalance_ratio']}")