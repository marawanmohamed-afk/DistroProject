"""
History-based charts required by the project description (section 2.C):

  Chart 2 - Speedup and efficiency against the number of workers
  Chart 3 - Effect of chunk size on total execution time

Both charts compare SEVERAL experiments (e.g. the same workload run with 1, 2,
4 and 8 workers), so they are built from stored experiment records (the SQLite
history) and not from the single batch that just finished.

No Qt in this module: it only returns Matplotlib Figure objects, so it can be
unit-tested without a display.

Definitions (project PDF, section 7):
    S(n) = T(1) / T(n)        E(n) = S(n) / n
T(1) is the SEQUENTIAL time of the same workload. If the history has no
sequential run for the workload, the same mode's 1-worker run is used instead.
"""
from collections import defaultdict
from statistics import mean

from matplotlib.figure import Figure

PARALLEL_MODES = ("multicore", "distributed")
MODE_STYLE = {
    "sequential": {"marker": "s", "linestyle": "--"},
    "multicore": {"marker": "o", "linestyle": "-"},
    "distributed": {"marker": "^", "linestyle": "-"},
}


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _ok(records):
    return [
        r for r in records or []
        if r.get("status") == "ok"
        and isinstance(r.get("execution_time"), (int, float))
        and r["execution_time"] > 0
    ]


def _chunk_of(r):
    """Chunk size of a record (sequential stores it in params.chunk_size_used)."""
    return r.get("chunk_size") or (r.get("params") or {}).get("chunk_size_used")


def workload_key(r):
    """Identifies 'the same problem' regardless of mode, workers or chunk size."""
    ds = r.get("dataset") or {}
    p = r.get("params") or {}
    if r.get("algorithm") == "kmeans":
        return ("kmeans", ds.get("n_samples"), ds.get("n_features"),
                p.get("k"), p.get("tol"), r.get("seed"))
    return ("monte_carlo", ds.get("n_simulations"), ds.get("n_assets"), r.get("seed"))


def workload_label(key):
    if key[0] == "kmeans":
        _, n, d, k, _tol, seed = key
        return f"K-Means: {n or 0:,} pts, {d}D, K={k}, seed {seed}"
    _, n, assets, seed = key
    return f"Monte Carlo: {n or 0:,} simulations, {assets} assets, seed {seed}"


def _sched_label(sched, lb):
    return f"{sched or 'n/a'}{' + load balancing' if lb else ''}"


def _fmt_int(v):
    return f"{v:,}" if isinstance(v, int) else str(v)


# ----------------------------------------------------------------------
# Selectors: what can the user choose to plot?
# ----------------------------------------------------------------------
def list_scaling_groups(records):
    """
    [(group_key, label, n_distinct_worker_counts)] for chart 2.
    A group = one workload + chunk size + scheduling + load balancing,
    i.e. everything fixed except the number of workers.
    """
    groups = defaultdict(set)
    for r in _ok(records):
        if r.get("execution_mode") in PARALLEL_MODES:
            key = (workload_key(r), _chunk_of(r), r.get("scheduling"), bool(r.get("load_balanced")))
            groups[key].add(int(r.get("workers") or 1))
    out = []
    for key, workers in groups.items():
        wl, chunk, sched, lb = key
        label = (f"{workload_label(wl)} | chunk {_fmt_int(chunk)} | "
                 f"{_sched_label(sched, lb)} | workers {sorted(workers)}")
        out.append((key, label, len(workers)))
    out.sort(key=lambda g: (-g[2], g[1]))          # most worker counts first
    return out


def list_chunk_groups(records):
    """
    [(group_key, label, n_distinct_chunk_sizes)] for chart 3.
    A group = one workload + workers + scheduling + load balancing,
    i.e. everything fixed except the chunk size.
    """
    groups = defaultdict(set)
    for r in _ok(records):
        if r.get("execution_mode") in PARALLEL_MODES and _chunk_of(r):
            key = (workload_key(r), int(r.get("workers") or 1),
                   r.get("scheduling"), bool(r.get("load_balanced")))
            groups[key].add(_chunk_of(r))
    out = []
    for key, chunks in groups.items():
        wl, workers, sched, lb = key
        label = (f"{workload_label(wl)} | {workers} workers | "
                 f"{_sched_label(sched, lb)} | chunks {sorted(chunks)}")
        out.append((key, label, len(chunks)))
    out.sort(key=lambda g: (-g[2], g[1]))
    return out


def _empty_figure(message):
    fig = Figure(figsize=(8, 4))
    ax = fig.add_subplot(111)
    ax.axis("off")
    ax.text(0.5, 0.5, message, ha="center", va="center", wrap=True, fontsize=11)
    return fig


# ----------------------------------------------------------------------
# Chart 2: speedup + efficiency vs number of workers
# ----------------------------------------------------------------------
def compute_scaling(records, group_key=None):
    """
    Returns (group_key, rows) where rows is a list of dicts:
      {mode, workers, time, speedup, efficiency, runs, baseline, baseline_kind}
    Raises ValueError when nothing can be computed.
    """
    groups = list_scaling_groups(records)
    if not groups:
        raise ValueError("No successful multicore/distributed runs in the history.")
    if group_key is None:
        group_key = groups[0][0]
    workload, chunk, sched, lb = group_key
    ok = _ok(records)

    # T(1): sequential time of the same workload (prefer the same chunk size).
    seq = [r for r in ok if r.get("execution_mode") == "sequential" and workload_key(r) == workload]
    seq_same_chunk = [r for r in seq if _chunk_of(r) == chunk]
    seq_used = seq_same_chunk or seq
    seq_time = mean(r["execution_time"] for r in seq_used) if seq_used else None

    runs = [
        r for r in ok
        if r.get("execution_mode") in PARALLEL_MODES
        and workload_key(r) == workload
        and _chunk_of(r) == chunk
        and r.get("scheduling") == sched
        and bool(r.get("load_balanced")) == lb
    ]
    by_point = defaultdict(list)
    for r in runs:
        by_point[(r["execution_mode"], int(r.get("workers") or 1))].append(r["execution_time"])

    rows = []
    for (mode, w), times in sorted(by_point.items()):
        t = mean(times)
        if seq_time is not None:
            base, kind = seq_time, "sequential"
        else:                                   # fall back to this mode's 1-worker run
            one = by_point.get((mode, 1))
            base, kind = (mean(one), f"{mode} with 1 worker") if one else (None, None)
        if base is None:
            continue
        s = base / t
        rows.append({"mode": mode, "workers": w, "time": t, "speedup": s,
                     "efficiency": s / w, "runs": len(times),
                     "baseline": base, "baseline_kind": kind})
    if not rows:
        raise ValueError("No sequential baseline (or 1-worker run) found for this workload. "
                         "Run Sequential together with the parallel modes.")
    return group_key, rows


def plot_scaling(records, group_key=None):
    """Figure with two panels: speedup vs workers and efficiency vs workers."""
    group_key, rows = compute_scaling(records, group_key)
    workload, chunk, sched, lb = group_key

    fig = Figure(figsize=(10, 4.5), dpi=100)
    ax_s, ax_e = fig.subplots(1, 2)

    all_workers = sorted({r["workers"] for r in rows})
    for mode in PARALLEL_MODES:
        pts = sorted((r for r in rows if r["mode"] == mode), key=lambda r: r["workers"])
        if not pts:
            continue
        xs = [p["workers"] for p in pts]
        style = MODE_STYLE[mode]
        ax_s.plot(xs, [p["speedup"] for p in pts], label=mode, **style)
        ax_e.plot(xs, [p["efficiency"] for p in pts], label=mode, **style)

    top = max(all_workers + [max(r["speedup"] for r in rows)])
    ax_s.plot([1, max(all_workers)], [1, max(all_workers)], color="gray",
              linestyle=":", label="ideal (S = n)")
    ax_s.axhline(1.0, color="gray", linewidth=0.8, alpha=0.6)
    ax_e.axhline(1.0, color="gray", linestyle=":", label="ideal (E = 1)")

    for ax, title, ylabel in ((ax_s, "Speedup  S(n) = T(1) / T(n)", "Speedup"),
                              (ax_e, "Parallel efficiency  E(n) = S(n) / n", "Efficiency")):
        ax.set_title(title)
        ax.set_xlabel("Number of workers")
        ax.set_ylabel(ylabel)
        ax.set_xticks(all_workers)
        ax.legend()
        ax.grid(True, alpha=0.3)
    ax_s.set_ylim(0, top * 1.1)
    ax_e.set_ylim(0, max(1.1, max(r["efficiency"] for r in rows) * 1.1))

    kind = rows[0]["baseline_kind"]
    fig.suptitle(
        f"{workload_label(workload)} | chunk {_fmt_int(chunk)} | {_sched_label(sched, lb)}\n"
        f"T(1) = {rows[0]['baseline']:.3f}s ({kind}); each point = mean of repeated runs",
        fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.92),pad=1.5)
    return fig


# ----------------------------------------------------------------------
# Chart 3: total execution time vs chunk size
# ----------------------------------------------------------------------
def compute_chunk_effect(records, group_key=None):
    """
    Returns (group_key, series) where series = {label: [(chunk_size, mean_time, runs), ...]}.
    The sequential time for each chunk size of the same workload is added too.
    """
    groups = list_chunk_groups(records)
    if not groups:
        raise ValueError("No successful multicore/distributed runs in the history.")
    if group_key is None:
        group_key = groups[0][0]
    workload, workers, sched, lb = group_key
    ok = _ok(records)

    series = {}
    for mode in PARALLEL_MODES:
        by_chunk = defaultdict(list)
        for r in ok:
            if (r.get("execution_mode") == mode and workload_key(r) == workload
                    and int(r.get("workers") or 1) == workers
                    and r.get("scheduling") == sched
                    and bool(r.get("load_balanced")) == lb and _chunk_of(r)):
                by_chunk[_chunk_of(r)].append(r["execution_time"])
        if by_chunk:
            series[f"{mode} ({workers} workers)"] = [
                (c, mean(t), len(t)) for c, t in sorted(by_chunk.items())]

    seq_by_chunk = defaultdict(list)
    for r in ok:
        if r.get("execution_mode") == "sequential" and workload_key(r) == workload and _chunk_of(r):
            seq_by_chunk[_chunk_of(r)].append(r["execution_time"])
    if seq_by_chunk:
        series["sequential"] = [(c, mean(t), len(t)) for c, t in sorted(seq_by_chunk.items())]
    return group_key, series


def plot_chunk_size(records, group_key=None):
    """Figure: total execution time against chunk size (log x axis)."""
    group_key, series = compute_chunk_effect(records, group_key)
    workload, workers, sched, lb = group_key

    fig = Figure(figsize=(10, 5.5))
    ax = fig.add_subplot(111)
    for label, pts in series.items():
        mode = label.split(" ")[0]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], label=label,
                **MODE_STYLE.get(mode, {"marker": "o"}))
    all_chunks = sorted({p[0] for pts in series.values() for p in pts})
    ax.set_xscale("log")
    ax.set_xticks(all_chunks)
    ax.set_xticklabels([f"{c:,}" for c in all_chunks], rotation=30)
    ax.minorticks_off()
    ax.set_xlabel("Chunk size (points / simulations per task, log scale)")
    ax.set_ylabel("Total execution time (s)")
    ax.set_title(
        f"Effect of chunk size on execution time\n"
        f"{workload_label(workload)} | {workers} workers | {_sched_label(sched, lb)}",
        fontsize=10)
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    return fig


# ----------------------------------------------------------------------
# Safe wrappers for the GUI: always return a Figure
# ----------------------------------------------------------------------
def safe_plot_scaling(records, group_key=None):
    try:
        return plot_scaling(records, group_key)
    except ValueError as exc:
        return _empty_figure(str(exc))


def safe_plot_chunk_size(records, group_key=None):
    try:
        return plot_chunk_size(records, group_key)
    except ValueError as exc:
        return _empty_figure(str(exc))
