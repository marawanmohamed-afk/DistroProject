"""
Algorithm Factory & Registry.
Exposes supported computational algorithms (K-Means, Monte Carlo),
clearly marks unimplemented planned algorithms (Graph Processing),
and dispatches to the real execution engines in engines/computational/.
"""
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from algorithms import monte_carlo as mc
from engines.computational.sequential import (
    run_kmeans_sequential,
    run_monte_carlo_sequential,
)
from engines.computational.multicore import (
    run_kmeans_multicore,
    run_monte_carlo_multicore,
)
from engines.computational.distributed import (
    run_kmeans_distributed,
    run_monte_carlo_distributed,
)


@dataclass(frozen=True)
class AlgorithmSpec:
    """Metadata and engine bindings for an algorithm."""

    id: str
    name: str
    short_name: str
    icon: str
    category: str
    description: str
    implemented: bool
    status_label: str
    default_chunk_size: int
    supported_params: List[str] = field(default_factory=list)
    notes: str = ""
    runners: Dict[str, Callable[..., Dict[str, Any]]] = field(default_factory=dict)


class AlgorithmFactory:
    """Registry and factory for computational algorithms and execution engines."""

    _SPECS: Dict[str, AlgorithmSpec] = {
        "kmeans": AlgorithmSpec(
            id="kmeans",
            name="K-Means Clustering",
            short_name="K-Means",
            icon="clusters",
            category="Unsupervised Learning",
            description=(
                "Partition N-dimensional numeric datasets into K clusters using "
                "chunked Euclidean distance computation, parallel partial-sum "
                "reduction, and variance-scaled convergence."
            ),
            implemented=True,
            status_label="Available",
            default_chunk_size=10_000,
            supported_params=[
                "k (clusters)",
                "max_iter",
                "tol (convergence)",
                "dataset (synthetic blobs / CSV)",
                "n_samples, n_features, spread, separation",
                "workers, chunk_size, scheduling, load_balanced, seed, repetitions",
            ],
            notes="Verified against scikit-learn variance-scaled stopping rule.",
            runners={
                "sequential": run_kmeans_sequential,
                "multicore": run_kmeans_multicore,
                "distributed": run_kmeans_distributed,
            },
        ),
        "monte_carlo": AlgorithmSpec(
            id="monte_carlo",
            name="Monte Carlo Simulation",
            short_name="Monte Carlo",
            icon="dice",
            category="Stochastic Risk Modeling",
            description=(
                "Large-scale portfolio risk simulation using 4-asset correlated "
                "geometric Brownian motion with per-chunk SeedSequence streams "
                "and exact order-statistic VaR(95%) / CVaR(1%) calculation."
            ),
            implemented=True,
            status_label="Available",
            default_chunk_size=100_000,
            supported_params=[
                "n_sims (simulations)",
                "workers, chunk_size, scheduling, load_balanced",
                "seed, repetitions",
                f"Model constants: 4 assets, horizon={mc.HORIZON}y, "
                f"VaR={int(mc.CONFIDENCE * 100)}%, CVaR worst {int(mc.TAIL * 100)}%",
            ],
            notes="Chunk-tied RNG ensures identical outputs across all execution modes.",
            runners={
                "sequential": run_monte_carlo_sequential,
                "multicore": run_monte_carlo_multicore,
                "distributed": run_monte_carlo_distributed,
            },
        ),
        "graph_processing": AlgorithmSpec(
            id="graph_processing",
            name="Graph Processing",
            short_name="Graph Processing",
            icon="graph",
            category="Graph Analytics",
            description=(
                "Distributed graph analytics (PageRank / BFS / Connected Components). "
                "Listed in the system architecture as a future computational module."
            ),
            implemented=False,
            status_label="Planned (Not Implemented)",
            default_chunk_size=10_000,
            supported_params=[],
            notes=(
                "No Graph Processing implementation exists in algorithms/ or "
                "engines/computational/ in this repository."
            ),
            runners={},
        ),
    }

    @classmethod
    def list_all(cls) -> List[AlgorithmSpec]:
        """Return all algorithm specifications (implemented + planned)."""
        return list(cls._SPECS.values())

    @classmethod
    def list_implemented(cls) -> List[AlgorithmSpec]:
        """Return only implemented algorithms."""
        return [spec for spec in cls._SPECS.values() if spec.implemented]

    @classmethod
    def get(cls, algorithm_id: str) -> AlgorithmSpec:
        """Return specification by algorithm id."""
        if algorithm_id not in cls._SPECS:
            raise ValueError(f"Unknown algorithm: {algorithm_id!r}")
        return cls._SPECS[algorithm_id]

    @classmethod
    def get_runner(cls, algorithm_id: str, execution_mode: str) -> Callable[..., Dict[str, Any]]:
        """Return the concrete engine runner function for (algorithm, mode)."""
        spec = cls.get(algorithm_id)
        if not spec.implemented:
            raise NotImplementedError(
                f"Algorithm '{spec.name}' is marked as planned and is not implemented in the backend."
            )
        if execution_mode not in spec.runners:
            raise ValueError(
                f"Unsupported execution mode {execution_mode!r} for algorithm {algorithm_id!r}"
            )
        return spec.runners[execution_mode]

    @classmethod
    def monte_carlo_model_info(cls) -> Dict[str, Any]:
        """Expose read-only model parameters from algorithms/monte_carlo.py."""
        return {
            "initial_value": mc.INITIAL_VALUE,
            "weights": mc.WEIGHTS.tolist(),
            "mu": mc.MU.tolist(),
            "sigma": mc.SIGMA.tolist(),
            "horizon": mc.HORIZON,
            "confidence": mc.CONFIDENCE,
            "tail": mc.TAIL,
        }
