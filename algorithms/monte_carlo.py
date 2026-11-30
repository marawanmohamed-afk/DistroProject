"""
Problem 3: Large-Scale Monte Carlo Simulation (portfolio risk).

Modes: sequential | multicore | distributed
Run:   python monte_carlo_engine.py
Every experiment returns one unified result dict (see run_experiment).
"""

import json
import math
import os
import threading
import time
from multiprocessing import Pool, cpu_count

import numpy as np

try:                      # optional: CPU / memory engines
    import psutil
except ImportError:
    psutil = None

# ----------------------------------------------------------------------
# 1. Market / portfolio model (geometric Brownian motion, correlated assets)
# ----------------------------------------------------------------------
INITIAL_VALUE = 100_000.0                       # starting portfolio value
WEIGHTS = np.array([0.4, 0.3, 0.2, 0.1])        # portfolio allocation
MU      = np.array([0.08, 0.10, 0.12, 0.05])    # expected annual returns
SIGMA   = np.array([0.15, 0.20, 0.25, 0.08])    # annual volatilities
CORR    = np.array([[1.0, 0.5, 0.4, 0.1],
                    [0.5, 1.0, 0.6, 0.1],
                    [0.4, 0.6, 1.0, 0.2],
                    [0.1, 0.1, 0.2, 1.0]])
HORIZON = 1.0                                   # years
CONFIDENCE = 0.95
CHOL = np.linalg.cholesky(CORR)

TAIL = 0.01                                     # worst 1% of scenarios
LB_TOLERANCE = 0.10    # load_balanced = busiest worker within 10% of the mean worker time

# Internal mode name -> unified-schema execution_mode
MODE_LABEL = {"sequential": "sequential",
              "multiprocessing": "multicore",
              "dask": "distributed"}
# Accept either naming from callers
MODE_ALIAS = {"multicore": "multiprocessing", "distributed": "dask"}


# ----------------------------------------------------------------------
# 2. Single task: simulate one chunk and return partial statistics
# ----------------------------------------------------------------------
def simulate_chunk(task):
    """task = (task_id, n_sims, SeedSequence). Returns partial statistics."""
    task_id, n, seed_seq = task
    start = time.time()                         # wall clock: comparable across processes
    rng = np.random.default_rng(seed_seq)

    # (1) Random market scenarios: correlated standard normals
    z = rng.standard_normal((n, len(WEIGHTS))) @ CHOL.T

    # (2) Simulate asset growth, then the portfolio value for every scenario.
    # Each asset starts with INITIAL_VALUE * its portfolio weight.
    growth = np.exp((MU - 0.5 * SIGMA**2) * HORIZON + SIGMA * math.sqrt(HORIZON) * z)
    portfolio_values = INITIAL_VALUE * (growth @ WEIGHTS)
    returns = portfolio_values / INITIAL_VALUE - 1.0

    return {
        "task_id": task_id,
        "n": n,
        "sum": float(returns.sum()),
        "sumsq": float(np.square(returns).sum()),
        "losses": int((returns < 0).sum()),
        # Preserve the actual scenario returns so merged tail statistics are exact.
        "returns_sorted": np.sort(returns),
        "min": float(returns.min()),
        "pid": os.getpid(),
        "start": start,
        "end": time.time(),
    }


# ----------------------------------------------------------------------
# 3. Combine partial results into the final statistical analysis
# ----------------------------------------------------------------------
def combine(partials, confidence=CONFIDENCE):
    if not partials:
        raise ValueError("Cannot combine an empty set of simulation results.")

    n = sum(p["n"] for p in partials)
    total = sum(p["sum"] for p in partials)
    sumsq = sum(p["sumsq"] for p in partials)
    losses = sum(p["losses"] for p in partials)
    min_ret = min(p["min"] for p in partials)

    mean = total / n
    std = math.sqrt(max(sumsq / n - mean**2, 0.0))

    # Exact global order statistics: every chunk sends its sorted returns,
    # then the merged array is partitioned at the required quantile/tail ranks.
    all_returns = np.concatenate([p["returns_sorted"] for p in partials])
    q_position = (1.0 - confidence) * (n - 1)
    q_low = int(math.floor(q_position))
    q_high = int(math.ceil(q_position))
    tail_count = int(math.floor(TAIL * n))
    tail_fraction = TAIL * n - tail_count
    partition_indices = sorted(set([q_low, q_high, tail_count]))
    ordered = np.partition(all_returns, partition_indices)

    q_value = ordered[q_low] + (q_position - q_low) * (ordered[q_high] - ordered[q_low])
    var_95 = float(q_value)                     # signed return quantile (negative = loss)

    # Mean of the bottom exact 1% (fractional weight on the next order statistic
    # handles sample sizes where TAIL*n is not an integer).
    tail_sum = float(ordered[:tail_count].sum())
    if tail_fraction > 0:
        tail_sum += tail_fraction * float(ordered[tail_count])
    cvar = tail_sum / (TAIL * n)                # mean return of the worst 1%

    return {
        "mean_return": round(mean, 5),
        "loss_prob": round(losses / n, 5),
        "var_95": round(var_95, 5),
        "cvar_worst_1pct": round(float(cvar), 5),
        "min_return": round(min_ret, 5),
        "mean_portfolio_value": round(INITIAL_VALUE * (1.0 + mean), 2),
        "cvar_worst_1pct_portfolio_value": round(INITIAL_VALUE * (1.0 + cvar), 2),
        "min_portfolio_value": round(INITIAL_VALUE * (1.0 + min_ret), 2),
        "std_error": round(std / math.sqrt(n), 6),
    }


def analytic_mean_return():
    """Exact expected portfolio return, used as the correctness reference."""
    return float(WEIGHTS @ (np.exp(MU * HORIZON) - 1.0))


# ----------------------------------------------------------------------
# 4. Task creation (same tasks + seeds in every mode => comparable results)
# ----------------------------------------------------------------------
def make_tasks(n_sims, chunk_size, seed):
    n_tasks = math.ceil(n_sims / chunk_size)
    seeds = np.random.SeedSequence(seed).spawn(n_tasks)
    sizes = [min(chunk_size, n_sims - i * chunk_size) for i in range(n_tasks)]
    return [(i, sizes[i], seeds[i]) for i in range(n_tasks)]


# ----------------------------------------------------------------------
# 5. Execution modes (each returns: partial results, failed task count)
# ----------------------------------------------------------------------
def run_sequential(tasks, **_):
    return [simulate_chunk(t) for t in tasks], 0


def run_multiprocessing(tasks, workers, scheduling="dynamic", **_):
    with Pool(workers) as pool:
        if scheduling == "static":
            # tasks pre-assigned in equal blocks before execution
            per_worker = math.ceil(len(tasks) / workers)
            return pool.map(simulate_chunk, tasks, chunksize=per_worker), 0
        # dynamic: a worker takes a new task as soon as it is free
        return list(pool.imap_unordered(simulate_chunk, tasks, chunksize=1)), 0


def run_dask(tasks, workers, **_):
    from dask.distributed import Client, LocalCluster

    with LocalCluster(n_workers=workers, threads_per_worker=1, processes=True) as cluster, \
            Client(cluster) as client:
        futures = client.map(simulate_chunk, tasks, pure=False)
        results = client.gather(futures, errors="skip")   # failed tasks skipped
        return results, len(tasks) - len(results)


MODES = {"sequential": run_sequential,
         "multiprocessing": run_multiprocessing,
         "dask": run_dask}


# ----------------------------------------------------------------------
# 6. Resource monitor: peak memory (this process + children) and mean CPU %
# ----------------------------------------------------------------------
class ResourceMonitor:
    def __init__(self, interval=0.1):
        self.interval = interval
        self.peak_mem, self.cpu = 0, []
        self._stop = threading.Event()

    def _loop(self):
        proc = psutil.Process()
        while not self._stop.wait(self.interval):
            try:
                mem = proc.memory_info().rss + sum(
                    c.memory_info().rss for c in proc.children(recursive=True))
                self.peak_mem = max(self.peak_mem, mem)
                self.cpu.append(psutil.cpu_percent(None))   # system-wide %
            except psutil.Error:
                pass                                        # child exited

    def __enter__(self):
        if psutil:
            psutil.cpu_percent(None)
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *exc):
        if psutil:
            self._stop.set()
            self._thread.join()

    @property
    def memory_mb(self):
        return round(self.peak_mem / 1024**2, 1) if psutil and self.cpu else None

    @property
    def cpu_percent(self):
        return round(sum(self.cpu) / len(self.cpu), 1) if psutil and self.cpu else None


# ----------------------------------------------------------------------
# 7. Helpers for the unified result
# ----------------------------------------------------------------------
def build_task_times(partials, n_tasks, run_start, run_end):
    """One entry per task (ok ones from partials, missing ones marked failed)."""
    entries = [{
        "task_id": p["task_id"],
        "worker_id": f"pid-{p['pid']}",
        "start": round(max(p["start"] - run_start, 0.0), 4),
        "end": round(max(p["end"] - run_start, 0.0), 4),
        "status": "ok",
    } for p in partials]
    done = {p["task_id"] for p in partials}
    events = []
    for tid in range(n_tasks):
        if tid not in done:
            entries.append({"task_id": tid, "worker_id": None,
                            "start": None, "end": None, "status": "failed"})
            events.append({"t": round(run_end - run_start, 4),
                           "type": "task_failed", "task_id": tid})
    entries.sort(key=lambda e: e["task_id"])
    return entries, events


def build_worker_times(task_times):
    """Total active seconds per worker (for the load-balance check)."""
    wt = {}
    for t in task_times:
        if t["status"] == "ok":
            wt[t["worker_id"]] = wt.get(t["worker_id"], 0.0) + (t["end"] - t["start"])
    return {w: round(v, 4) for w, v in sorted(wt.items())}


def is_load_balanced(worker_times, tolerance=LB_TOLERANCE):
    """True if the busiest worker is within `tolerance` of the mean worker time."""
    if len(worker_times) <= 1:
        return True
    times = list(worker_times.values())
    mean = sum(times) / len(times)
    return bool(mean > 0 and max(times) / mean - 1.0 <= tolerance)


def estimate_comm_overhead(task_times, workers, elapsed):
    """Wall time not explained by useful compute: elapsed - (sum of task durations / workers)."""
    durations = [t["end"] - t["start"] for t in task_times if t["status"] == "ok"]
    if not durations:
        return None
    return round(max(elapsed - sum(durations) / workers, 0.0), 4)


def check_correctness(stats, baseline_stats, exact, is_baseline):
    if not stats:
        return {"matches_sequential": None, "max_abs_diff": None, "matches_reference": None}
    if is_baseline:
        matches_seq, max_diff = True, 0.0
    elif baseline_stats:
        max_diff = max(abs(stats[k] - baseline_stats[k]) for k in stats)
        matches_seq = max_diff <= 1e-5          # stats are rounded to 5-6 decimals
        max_diff = round(max_diff, 8)
    else:
        matches_seq, max_diff = None, None
    # reference = analytic mean; accept if within 3 standard errors
    matches_ref = abs(stats["mean_return"] - exact) <= 3 * stats["std_error"]
    return {"matches_sequential": matches_seq,
            "max_abs_diff": max_diff,
            "matches_reference": bool(matches_ref)}


# ----------------------------------------------------------------------
# 8. Run one experiment -> unified result dictionary
# ----------------------------------------------------------------------
def run_experiment(mode="sequential", n_sims=1_000_000, workers=None,
                   chunk_size=100_000, seed=42, scheduling="dynamic",
                   repetition=1, baseline=None):
    """
    baseline = result dict of the sequential run for the same n_sims
               (gives speedup / efficiency and matches_sequential).
    """
    mode = MODE_ALIAS.get(mode, mode)
    is_seq = mode == "sequential"
    workers = 1 if is_seq else (workers or cpu_count())
    tasks = make_tasks(n_sims, chunk_size, seed)
    sched = None if is_seq else ("dynamic" if mode == "dask" else scheduling)

    partials, failed, stats, status, events = [], 0, {}, "ok", []
    run_start = time.time()
    with ResourceMonitor() as mon:
        t0 = time.perf_counter()
        try:
            partials, failed = MODES[mode](tasks, workers=workers, scheduling=scheduling)
            partials = sorted(partials, key=lambda p: p["task_id"])
            # Never present partial-sample statistics as if all requested
            # simulations completed successfully.
            if partials and not failed:
                stats = combine(partials)
            if failed or len(partials) != len(tasks):
                status = "failed"
        except ImportError:
            raise                               # lets the caller skip missing backends
        except KeyboardInterrupt:
            status = "stopped"
        except Exception as exc:
            status = "failed"
            events.append({"t": round(time.time() - run_start, 4),
                           "type": "error", "message": repr(exc)})
        elapsed = time.perf_counter() - t0
    run_end = time.time()

    task_times, task_events = build_task_times(partials, len(tasks), run_start, run_end)
    worker_times = build_worker_times(task_times)
    events += task_events if status != "stopped" else []

    base_time = elapsed if is_seq else (baseline or {}).get("execution_time")
    base_stats = (baseline or {}).get("stats")
    speedup = base_time / elapsed if base_time and elapsed > 0 else None
    efficiency = speedup / workers if speedup is not None else None

    return {
        # ---- fixed core ----
        "algorithm": "monte_carlo",
        "execution_mode": MODE_LABEL[mode],
        "status": status,

        "workers": workers,
        "chunk_size": None if is_seq else chunk_size,
        "scheduling": sched,
        "load_balanced": is_load_balanced(worker_times),
        "repetition": repetition,
        "seed": seed,

        "execution_time": round(elapsed, 4),
        "comm_overhead": None if is_seq else estimate_comm_overhead(task_times, workers, elapsed),
        "iterations": None,

        "completed_tasks": len(partials),
        "failed_tasks": failed,
        "worker_times": worker_times,
        "task_times": task_times,
        "events": events,

        "performance": {
            "speedup": round(speedup, 2) if speedup is not None else None,
            "efficiency": round(efficiency, 2) if efficiency is not None else None,
            "peak_memory_mb": mon.memory_mb,
            "cpu_percent_avg": mon.cpu_percent,
        },
        "correctness": check_correctness(stats, base_stats, analytic_mean_return(), is_seq),

        # ---- flexible slots ----
        "dataset": {
            "n_simulations": n_sims,
            "completed_simulations": sum(p["n"] for p in partials),
            "n_assets": len(WEIGHTS),
            "initial_value": INITIAL_VALUE,
            "horizon_years": HORIZON,
        },
        "params": {
            "var_confidence": CONFIDENCE,
            "worst_pct": TAIL,
            "weights": WEIGHTS.tolist(),
            "mu": MU.tolist(),
            "sigma": SIGMA.tolist(),
            "tail_statistics_method": "exact_order_statistics",
            "n_tasks": len(tasks),
        },
        "stats": stats,
    }


# ----------------------------------------------------------------------
# 9. Required experiments: 100K / 1M / 10M simulations in all modes
# ----------------------------------------------------------------------
def run_all_experiments(sizes=(100_000, 1_000_000, 10_000_000), workers=None,
                        repetitions=3, out_file="monte_carlo_results.json"):
    exact = analytic_mean_return()
    print(f"Analytic mean return: {exact:.6f}\n")
    header = (f"{'Sims':>11} {'Mode':<12}{'Rep':>4}{'Time(s)':>8}{'Speedup':>8}{'Eff':>6}"
              f"{'Mean':>9}{'|Err|':>9}{'StdErr':>9}{'P(loss)':>9}{'VaR95':>8}{'CVaR1%':>9}")
    print(header + "\n" + "-" * len(header))

    results = []
    for n in sizes:
        for rep in range(1, repetitions + 1):
            baseline = None
            for mode in MODES:
                try:
                    r = run_experiment(mode, n, workers, repetition=rep, baseline=baseline)
                except ImportError:
                    print(f"{n:>11,} {MODE_LABEL[mode]:<12}  (not installed, skipped)")
                    continue
                if mode == "sequential":
                    baseline = r
                results.append(r)
                s, p = r["stats"], r["performance"]
                if not s:
                    print(f"{n:>11,} {r['execution_mode']:<12}{rep:>4}  status={r['status']}")
                    continue
                print(f"{n:>11,} {r['execution_mode']:<12}{rep:>4}{r['execution_time']:>8.2f}"
                      f"{p['speedup']:>8.2f}{p['efficiency']:>6.2f}{s['mean_return']:>9.5f}"
                      f"{abs(s['mean_return'] - exact):>9.5f}{s['std_error']:>9.5f}"
                      f"{s['loss_prob']:>9.4f}{s['var_95']:>8.4f}{s['cvar_worst_1pct']:>9.3f}")
            print()

    # Unified results: print the largest multicore run, save all to JSON
    shown = [r for r in results if r["execution_mode"] == "multicore"] or results
    if shown:
        print("Unified result (largest multicore run):")
        print(json.dumps(shown[-1], indent=4))
    with open(out_file, "w") as f:
        json.dump(results, f, indent=4)
    print(f"\nAll {len(results)} results saved to {out_file}")
    return results


if __name__ == "__main__":   # required for multiprocessing / Dask on Windows
    run_all_experiments()
