"""
compare.py - run K-Means and Monte Carlo in all three modes on the same data and
check that sequential, multicore and distributed agree.

Put this file in the project root (next to algorithms/ and engines/) and run:
    py compare.py
"""
import numpy as np

from algorithms import kmeans as km
from engines.computational.sequential import run_kmeans_sequential, run_monte_carlo_sequential
from engines.computational.multicore import run_kmeans_multicore, run_monte_carlo_multicore
from engines.computational.distributed import run_kmeans_distributed, run_monte_carlo_distributed

WORKERS = 2          # used by multicore and distributed (sequential is always 1)


def safe_run(label, fn, *args, **kwargs):
    """Run one engine; if it cannot run (e.g. Dask not installed) report it and go on."""
    try:
        return fn(*args, **kwargs)
    except Exception as exc:
        print(f"  [{label}] could not run: {exc!r}")
        return None


def compare_kmeans():
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(c, 1.0, size=(10_000, 2)) for c in (0, 6, 12, 18)])
    k, chunk = 4, 10_000
    init = km.init_centers(X, k, 42)               # same starting centers for every mode

    runs = {
        "sequential":  safe_run("sequential", run_kmeans_sequential, X, k,
                                chunk_size=chunk, init_centers=init),
        "multicore":   safe_run("multicore", run_kmeans_multicore, X, k, workers=WORKERS,
                                chunk_size=chunk, init_centers=init),
        "distributed": safe_run("distributed", run_kmeans_distributed, X, k, workers=WORKERS,
                                chunk_size=chunk, init_centers=init),
    }

    print("\nK-Means (40,000 points, k=4)")
    print(f"  {'mode':<12}{'status':<8}{'time(s)':>8}{'iters':>7}{'inertia':>20}  centers vs sequential")
    ref = runs["sequential"]
    all_ok = ref is not None
    for mode, r in runs.items():
        if r is None:
            all_ok = False
            print(f"  {mode:<12}not run")
            continue
        same = (np.allclose(r["stats"]["centers"], ref["stats"]["centers"])
                and r["iterations"] == ref["iterations"]) if ref and r["stats"] else False
        if mode != "sequential":
            all_ok &= bool(same)
        label = "(reference)" if mode == "sequential" else ("match" if same else "DIFFERENT")
        print(f"  {mode:<12}{r['status']:<8}{r['execution_time']:>8.2f}{str(r['iterations']):>7}"
              f"{r['stats'].get('inertia', float('nan')):>20.8f}  {label}")
    return all_ok


def compare_monte_carlo():
    n, chunk = 200_000, 50_000

    runs = {
        "sequential":  safe_run("sequential", run_monte_carlo_sequential, n, chunk_size=chunk),
        "multicore":   safe_run("multicore", run_monte_carlo_multicore, n, workers=WORKERS,
                                chunk_size=chunk),
        "distributed": safe_run("distributed", run_monte_carlo_distributed, n, workers=WORKERS,
                                chunk_size=chunk),
    }

    print("\nMonte Carlo (200,000 simulations)")
    print(f"  {'mode':<12}{'status':<8}{'time(s)':>8}{'mean':>10}{'var95':>10}{'cvar1%':>10}  stats vs sequential")
    ref = runs["sequential"]
    all_ok = ref is not None
    for mode, r in runs.items():
        if r is None:
            all_ok = False
            print(f"  {mode:<12}not run")
            continue
        s = r["stats"]
        same = bool(ref and s and s == ref["stats"])
        if mode != "sequential":
            all_ok &= same
        label = "(reference)" if mode == "sequential" else ("identical" if same else "DIFFERENT")
        print(f"  {mode:<12}{r['status']:<8}{r['execution_time']:>8.2f}"
              f"{s.get('mean_return', float('nan')):>10.5f}{s.get('var_95', float('nan')):>10.5f}"
              f"{s.get('cvar_worst_1pct', float('nan')):>10.5f}  {label}")
    return all_ok


if __name__ == "__main__":      # required on Windows (multiprocessing / Dask start new processes)
    ok_km = compare_kmeans()
    ok_mc = compare_monte_carlo()
    print("\nRESULT:", "all three modes agree" if (ok_km and ok_mc)
          else "something differs or did not run - see above")
