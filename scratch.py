result = {
    # ---- fixed core: same keys, same meaning, for every problem ----
    "algorithm": "kmeans",          # "kmeans" | "monte_carlo"
    "execution_mode": "multicore",  # "sequential" | "multicore" | "distributed"
    "status": "ok",                 # "ok" | "stopped" | "failed"

    "workers": 4,                   # 1 for sequential
    "chunk_size": 10000,            # None for sequential
    "scheduling": "dynamic",        # "static" | "dynamic" | None (for sequential)
    "load_balanced": False,         # True | False (for Requirement 6.2 comparison)
    "repetition": 1,                # 1, 2, 3...
    "seed": 42,

    "execution_time": 3.52,         # total wall-clock seconds
    "comm_overhead": 0.61,          # estimated seconds, or None
    "iterations": 37,               # int for kmeans, None for monte_carlo

    "completed_tasks": 40,
    "failed_tasks": 0,
    "worker_times": {               # total active seconds per worker (for load balance check)
        "pid-4312": 0.88,
        "pid-4313": 0.91,
    },
    "task_times": [                 # for the Worker Timeline Gantt chart
        {"task_id": 0, "worker_id": "pid-4312", "start": 0.10, "end": 0.52, "status": "ok"},
    ],
    "events": [],                   # e.g., {"t": 2.31, "type": "worker_lost", "worker_id": "..."}

    "performance": {
        "speedup": None,            # T_1 / T_n (filled by the results engine)
        "efficiency": None,         # speedup / workers (filled by the results engine)
        "peak_memory_mb": None,     # filled by the monitoring engine
        "cpu_percent_avg": None,    # filled by the monitoring engine
    },
    "correctness": {
        "matches_sequential": None, # True | False
        "max_abs_diff": None,       # float
        "matches_reference": None,  # True | False (vs. scikit-learn for kmeans)
    },

    # ---- flexible slots: contents depend on the problem ----
    "dataset": {
        # For kmeans:      {"n_samples": 1000000, "n_features": 2, "source": "synthetic"}
        # For monte_carlo: {"n_simulations": 10000000, "n_assets": 3}
    },
    "params": {
        # For kmeans:      {"k": 5, "max_iter": 100, "tol": 1e-4}
        # For monte_carlo: {"var_confidence": 0.95, "worst_pct": 0.01}
    },
    "stats": {
        # For kmeans:      {"inertia": 12450.8, "centers": [[1.2, 3.4], ...]}
        # For monte_carlo: {"mean_return": 0.082, "loss_prob": 0.14, "var_95": -0.12, "cvar_worst_1pct": -0.21}
    },
}