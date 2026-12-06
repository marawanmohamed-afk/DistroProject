"""Tests for engines/scaling.py (chart 2: speedup/efficiency vs workers, chart 3: chunk size)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engines import scaling  # noqa: E402


def _rec(mode, workers, chunk, time, rep=1, n=1_000_000, k=5, sched="dynamic", status="ok"):
    return {
        "algorithm": "kmeans", "execution_mode": mode, "status": status,
        "workers": workers, "chunk_size": None if mode == "sequential" else chunk,
        "scheduling": None if mode == "sequential" else sched, "load_balanced": False,
        "repetition": rep, "seed": 42, "execution_time": time,
        "dataset": {"n_samples": n, "n_features": 2, "source": "synthetic"},
        "params": {"k": k, "tol": 1e-4, "chunk_size_used": chunk},
    }


def _sweep():
    recs = [_rec("sequential", 1, 50_000, 8.0)]
    for w, t in ((1, 8.5), (2, 4.4), (4, 2.4), (8, 1.6)):
        recs.append(_rec("multicore", w, 50_000, t))
        recs.append(_rec("distributed", w, 50_000, t * 1.5))
    return recs


def test_speedup_and_efficiency_formulas():
    _, rows = scaling.compute_scaling(_sweep())
    mc4 = next(r for r in rows if r["mode"] == "multicore" and r["workers"] == 4)
    assert abs(mc4["speedup"] - 8.0 / 2.4) < 1e-9          # S(n) = T(1) / T(n)
    assert abs(mc4["efficiency"] - (8.0 / 2.4) / 4) < 1e-9  # E(n) = S(n) / n
    assert mc4["baseline_kind"] == "sequential"


def test_repetitions_are_averaged():
    recs = _sweep() + [_rec("multicore", 4, 50_000, 3.6, rep=2)]
    _, rows = scaling.compute_scaling(recs)
    mc4 = next(r for r in rows if r["mode"] == "multicore" and r["workers"] == 4)
    assert mc4["runs"] == 2 and abs(mc4["time"] - 3.0) < 1e-9


def test_failed_runs_are_ignored():
    recs = _sweep() + [_rec("multicore", 4, 50_000, 0.001, status="failed")]
    _, rows = scaling.compute_scaling(recs)
    mc4 = next(r for r in rows if r["mode"] == "multicore" and r["workers"] == 4)
    assert mc4["runs"] == 1


def test_fallback_to_one_worker_when_no_sequential_run():
    recs = [r for r in _sweep() if r["execution_mode"] != "sequential"]
    _, rows = scaling.compute_scaling(recs)
    mc2 = next(r for r in rows if r["mode"] == "multicore" and r["workers"] == 2)
    assert abs(mc2["speedup"] - 8.5 / 4.4) < 1e-9
    assert "1 worker" in mc2["baseline_kind"]


def test_different_workloads_are_not_mixed():
    recs = _sweep() + [_rec("multicore", 4, 50_000, 99.0, n=100_000)]
    groups = scaling.list_scaling_groups(recs)
    assert len(groups) == 2
    _, rows = scaling.compute_scaling(recs, groups[0][0])      # the 4-point sweep comes first
    assert all(r["time"] < 50 for r in rows)


def test_chunk_effect_series():
    recs = [_rec("sequential", 1, 10_000, 5.0)]
    for c, t in ((100, 9.0), (1_000, 3.0), (10_000, 2.0), (50_000, 2.2)):
        recs.append(_rec("multicore", 4, c, t))
        recs.append(_rec("distributed", 4, c, t * 2))
    _, series = scaling.compute_chunk_effect(recs)
    assert [p[0] for p in series["multicore (4 workers)"]] == [100, 1_000, 10_000, 50_000]
    assert "sequential" in series


def test_plots_return_figures_and_empty_history_is_safe():
    fig2 = scaling.plot_scaling(_sweep())
    assert len(fig2.axes) == 2
    fig3 = scaling.plot_chunk_size([_rec("multicore", 4, c, 1.0) for c in (100, 1_000)])
    assert len(fig3.axes) == 1
    assert len(scaling.safe_plot_scaling([]).axes) == 1         # message figure, no exception
    assert len(scaling.safe_plot_chunk_size([]).axes) == 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
