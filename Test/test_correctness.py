"""Correctness tests required by section 8 of the project spec (K-Means + Monte Carlo)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pytest
from sklearn.cluster import KMeans

from algorithms import kmeans as km
from engines.datasets import generate_blobs
from engines.computational.sequential import run_kmeans_sequential, run_monte_carlo_sequential
from engines.computational.multicore import run_kmeans_multicore, run_monte_carlo_multicore
from engines.computational.distributed import run_kmeans_distributed, run_monte_carlo_distributed


def _centers(r):
    return np.array(r["stats"]["centers"])


def test_kmeans_three_modes_same_and_match_sklearn():
    X = generate_blobs(50_003, 2, 4, seed=1)           # 50,003 does not divide evenly
    c0 = km.init_centers(X, 4, 42)
    seq = run_kmeans_sequential(X, 4, chunk_size=7_777, init_centers=c0)
    mc = run_kmeans_multicore(X, 4, workers=2, chunk_size=7_777, init_centers=c0)
    dk = run_kmeans_distributed(X, 4, workers=2, chunk_size=7_777, init_centers=c0)
    assert seq["iterations"] == mc["iterations"] == dk["iterations"]
    np.testing.assert_allclose(_centers(mc), _centers(seq), atol=1e-9)
    np.testing.assert_allclose(_centers(dk), _centers(seq), atol=1e-9)
    sk = KMeans(4, init=c0, n_init=1, algorithm="lloyd", max_iter=100, tol=1e-4).fit(X)
    assert sk.n_iter_ == seq["iterations"]
    np.testing.assert_allclose(_centers(seq), sk.cluster_centers_, atol=1e-6)


@pytest.mark.parametrize("n,chunk", [(10, 3), (1001, 1000), (5, 1000), (100_000, 33_333)])
def test_chunks_lose_and_duplicate_nothing(n, chunk):
    X = np.arange(n * 2, dtype=float).reshape(n, 2)
    chunks = km.make_chunks(X, chunk)
    assert sum(len(c) for c in chunks) == n
    assert np.array_equal(np.vstack(chunks), X)


def test_kmeans_counts_every_point_once():
    X = generate_blobs(10_001, 2, 3, seed=2)
    c0 = km.init_centers(X, 3, 1)
    total = sum(km.process_chunk(c, c0)["partial_counts"].sum() for c in km.make_chunks(X, 999))
    assert total == len(X)


@pytest.mark.parametrize("workers,chunk", [(1, 50_000), (8, 50_000), (4, 1_000)])
def test_monte_carlo_modes_identical(workers, chunk):
    n = 200_001
    seq = run_monte_carlo_sequential(n, chunk_size=chunk)
    mc = run_monte_carlo_multicore(n, workers=workers, chunk_size=chunk)
    dk = run_monte_carlo_distributed(n, workers=min(workers, 4), chunk_size=chunk)
    assert seq["stats"] == mc["stats"] == dk["stats"]
    assert seq["dataset"]["completed_simulations"] == n


def test_monte_carlo_tiny_and_large():
    assert run_monte_carlo_sequential(1, chunk_size=10)["status"] == "ok"
    assert run_monte_carlo_multicore(3, workers=4, chunk_size=10)["status"] == "ok"
    r = run_monte_carlo_multicore(10_000_000, workers=2, chunk_size=500_000)
    assert r["status"] == "ok" and r["dataset"]["completed_simulations"] == 10_000_000


def test_fault_tolerance_kmeans_dask():
    """Kill a BUSY worker mid-run: tasks get rescheduled and the result is unchanged."""
    X = generate_blobs(1_000_000, 2, 5, seed=1)
    c0 = km.init_centers(X, 5, 42)
    base = run_kmeans_distributed(X, 5, workers=3, chunk_size=10_000, init_centers=c0)
    hit = run_kmeans_distributed(X, 5, workers=3, chunk_size=10_000, init_centers=c0,
                                 kill_after=1.0)
    killed = [e for e in hit["events"] if e["type"] == "worker_killed"]
    assert killed and killed[0]["tasks_in_flight"], "kill must hit a worker that is running tasks"
    assert any(e["type"] == "worker_lost" for e in hit["events"])
    assert any(e["type"] == "task_rescheduled" for e in hit["events"])
    assert hit["status"] == "ok" and hit["failed_tasks"] == 0
    assert hit["iterations"] == base["iterations"]
    np.testing.assert_allclose(_centers(hit), _centers(base), atol=1e-9)