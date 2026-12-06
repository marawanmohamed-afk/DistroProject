"""
Problem 3: Large-Scale Monte Carlo Simulation (Portfolio Risk).

This module contains only the Monte Carlo algorithm logic:
    1. Portfolio model configuration
    2. Single-chunk simulation
    3. Combining partial simulation results
    4. Analytical reference calculation
    5. Task creation

Execution is handled by:
    engines/computational/sequential.py
    engines/computational/multicore.py
    engines/computational/distributed.py

Benchmarking and correctness:
    engines/results.py

Resource monitoring:
    engines/monitoring.py
"""

import math
import os
import time

import numpy as np


# ----------------------------------------------------------------------
# 1. Market / Portfolio Model
# ----------------------------------------------------------------------

INITIAL_VALUE = 100_000.0

WEIGHTS = np.array([
    0.4,
    0.3,
    0.2,
    0.1
])

MU = np.array([
    0.08,
    0.10,
    0.12,
    0.05
])

SIGMA = np.array([
    0.15,
    0.20,
    0.25,
    0.08
])

CORR = np.array([
    [1.0, 0.5, 0.4, 0.1],
    [0.5, 1.0, 0.6, 0.1],
    [0.4, 0.6, 1.0, 0.2],
    [0.1, 0.1, 0.2, 1.0]
])

HORIZON = 1.0

CONFIDENCE = 0.95

TAIL = 0.01

LB_TOLERANCE = 0.10

# Cholesky decomposition for correlated random variables.
CHOL = np.linalg.cholesky(CORR)


# ----------------------------------------------------------------------
# 2. Single Task: Simulate One Chunk
# ----------------------------------------------------------------------

def simulate_chunk(task):
    """
    Simulates one chunk of Monte Carlo scenarios.

    Parameters
    ----------
    task : tuple
        (task_id, n_sims, SeedSequence)

    Returns
    -------
    dict
        Partial statistics for this chunk.
    """

    task_id, n, seed_seq = task

    start = time.time()

    # Independent random generator for this task.
    rng = np.random.default_rng(seed_seq)

    # --------------------------------------------------
    # Step 1: Generate correlated standard normal values
    # --------------------------------------------------

    z = rng.standard_normal(
        (n, len(WEIGHTS))
    ) @ CHOL.T

    # --------------------------------------------------
    # Step 2: Simulate asset growth using GBM
    # --------------------------------------------------

    growth = np.exp(
        (MU - 0.5 * SIGMA**2) * HORIZON
        + SIGMA * math.sqrt(HORIZON) * z
    )

    # --------------------------------------------------
    # Step 3: Calculate portfolio values and returns
    # --------------------------------------------------

    portfolio_values = INITIAL_VALUE * (growth @ WEIGHTS)

    returns = portfolio_values / INITIAL_VALUE - 1.0

    # --------------------------------------------------
    # Step 4: Return partial statistics
    # --------------------------------------------------

    return {
        "task_id": task_id,

        "n": n,

        "sum": float(returns.sum()),

        "sumsq": float(np.square(returns).sum()),

        "losses": int((returns < 0).sum()),

        # Preserve all returns for exact global VaR / CVaR.
        "returns_sorted": np.sort(returns),

        "min": float(returns.min()),

        "pid": os.getpid(),

        "start": start,

        "end": time.time()
    }


# ----------------------------------------------------------------------
# 3. Combine Partial Results
# ----------------------------------------------------------------------

def combine(partials, confidence=CONFIDENCE):
    """
    Combines partial results from all completed chunks.

    Calculates:
        - Mean return
        - Loss probability
        - Standard deviation
        - VaR
        - CVaR
        - Minimum return
        - Portfolio values
        - Standard error

    Uses exact global order statistics for VaR and CVaR.
    """

    if not partials:
        raise ValueError(
            "Cannot combine an empty set of simulation results."
        )

    if not 0 < confidence < 1:
        raise ValueError(
            "Confidence must be between 0 and 1."
        )

    # --------------------------------------------------
    # Step 1: Aggregate basic statistics
    # --------------------------------------------------

    n = sum(p["n"] for p in partials)

    total = sum(p["sum"] for p in partials)

    sumsq = sum(p["sumsq"] for p in partials)

    losses = sum(p["losses"] for p in partials)

    min_ret = min(p["min"] for p in partials)

    mean = total / n

    std = math.sqrt(
        max(sumsq / n - mean**2, 0.0)
    )

    # --------------------------------------------------
    # Step 2: Merge all simulated returns
    # --------------------------------------------------

    all_returns = np.concatenate([
        p["returns_sorted"] for p in partials
    ])

    # --------------------------------------------------
    # Step 3: Calculate VaR
    # --------------------------------------------------

    q_position = (1.0 - confidence) * (n - 1)

    q_low = int(math.floor(q_position))

    q_high = int(math.ceil(q_position))

    # --------------------------------------------------
    # Step 4: Calculate the worst 1% tail
    # --------------------------------------------------

    tail_count = int(math.floor(TAIL * n))

    tail_fraction = TAIL * n - tail_count

    # Required positions for exact order statistics.
    partition_indices = sorted(
        set([q_low, q_high, tail_count])
    )

    ordered = np.partition(
        all_returns,
        partition_indices
    )

    # VaR using linear interpolation.
    q_value = (
        ordered[q_low]
        + (q_position - q_low)
        * (ordered[q_high] - ordered[q_low])
    )

    var_95 = float(q_value)

    # --------------------------------------------------
    # Step 5: Calculate CVaR
    # --------------------------------------------------

    tail_sum = float(
        ordered[:tail_count].sum()
    )

    # Handle fractional tail observations.
    if tail_fraction > 0:
        tail_sum += (
            tail_fraction * float(ordered[tail_count])
        )

    cvar = tail_sum / (TAIL * n)

    # --------------------------------------------------
    # Step 6: Return final statistics
    # --------------------------------------------------

    return {

        "mean_return": round(mean, 5),

        "loss_prob": round(losses / n, 5),

        "var_95": round(var_95, 5),

        "cvar_worst_1pct": round(float(cvar), 5),

        "min_return": round(min_ret, 5),

        "mean_portfolio_value": round(
            INITIAL_VALUE * (1.0 + mean), 2
        ),

        "cvar_worst_1pct_portfolio_value": round(
            INITIAL_VALUE * (1.0 + cvar), 2
        ),

        "min_portfolio_value": round(
            INITIAL_VALUE * (1.0 + min_ret), 2
        ),

        "std_error": round(
            std / math.sqrt(n), 6
        )
    }


# ----------------------------------------------------------------------
# 4. Analytical Mean Return
# ----------------------------------------------------------------------

def analytic_mean_return():
    """
    Calculates the exact expected portfolio return.

    Used as a reference for Monte Carlo correctness testing.
    """

    return float(
        WEIGHTS @ (np.exp(MU * HORIZON) - 1.0)
    )


# ----------------------------------------------------------------------
# 5. Task Creation
# ----------------------------------------------------------------------

def make_tasks(n_sims, chunk_size, seed):
    """
    Splits the total simulations into chunks.

    Each task receives an independent random seed using
    NumPy SeedSequence.spawn().

    This ensures that all execution modes use the same
    tasks and random streams.

    Parameters
    ----------
    n_sims : int
        Total number of simulations.

    chunk_size : int
        Number of simulations per task.

    seed : int
        Main random seed.

    Returns
    -------
    list
        List of (task_id, chunk_size, SeedSequence) tuples.
    """

    if n_sims < 1:
        raise ValueError(
            "n_sims must be >= 1."
        )

    if chunk_size < 1:
        raise ValueError(
            "chunk_size must be >= 1."
        )

    n_tasks = math.ceil(
        n_sims / chunk_size
    )

    # Generate independent seeds for every task.
    seeds = np.random.SeedSequence(seed).spawn(
        n_tasks
    )

    # Calculate the actual size of every chunk.
    sizes = [
        min(
            chunk_size,
            n_sims - i * chunk_size
        )
        for i in range(n_tasks)
    ]

    # Create task tuples.
    tasks = [
        (i, sizes[i], seeds[i])
        for i in range(n_tasks)
    ]

    return tasks