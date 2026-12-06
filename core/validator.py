"""
Configuration Validator for experiment setups.
Validates algorithm selection, dataset settings, execution modes,
parallel parameters, and fault-tolerance inputs before execution.
"""
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List

from core.algorithm_factory import AlgorithmFactory


@dataclass
class ValidationResult:
    """Outcome of validating an experiment configuration."""

    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    summary_lines: List[str] = field(default_factory=list)


class ConfigurationValidator:
    """Validates experiment configuration dictionaries against backend constraints."""

    VALID_MODES = ("sequential", "multicore", "distributed")
    VALID_SCHEDULING = ("static", "dynamic")

    @classmethod
    def validate(cls, config: Dict[str, Any]) -> ValidationResult:
        errors: List[str] = []
        warnings: List[str] = []

        algo_id = config.get("algorithm", "")
        try:
            spec = AlgorithmFactory.get(algo_id)
            if not spec.implemented:
                errors.append(
                    f"{spec.name} is a planned feature and cannot be executed yet."
                )
        except ValueError as exc:
            errors.append(str(exc))
            spec = None

        modes = config.get("execution_modes", [])
        if not modes:
            errors.append("Select at least one execution mode.")
        else:
            invalid_modes = [m for m in modes if m not in cls.VALID_MODES]
            if invalid_modes:
                errors.append(f"Invalid execution mode(s): {', '.join(invalid_modes)}")

        workers = config.get("workers", 1)
        if not isinstance(workers, int) or workers < 1:
            errors.append("Workers must be an integer >= 1.")

        chunk_size = config.get("chunk_size", 10_000)
        if not isinstance(chunk_size, int) or chunk_size < 1:
            errors.append("Chunk size must be an integer >= 1.")

        scheduling = config.get("scheduling", "dynamic")
        if scheduling not in cls.VALID_SCHEDULING:
            errors.append("Scheduling strategy must be 'static' or 'dynamic'.")

        repetitions = config.get("repetitions", 1)
        if not isinstance(repetitions, int) or repetitions < 1:
            errors.append("Repetitions must be >= 1.")

        seed = config.get("seed", 42)
        if not isinstance(seed, int) or seed < 0:
            errors.append("Random seed must be a non-negative integer.")

        kill_after = config.get("kill_after")
        if kill_after is not None:
            if kill_after <= 0:
                errors.append("Kill worker delay must be > 0 seconds when enabled.")
            elif "distributed" not in modes:
                warnings.append("Kill Worker After only applies when Dask Distributed mode is selected.")
            elif workers < 2:
                warnings.append(
                    "Fault-tolerance worker kill requires at least 2 workers; with 1 worker it will be ignored."
                )

        if "sequential" not in modes and modes:
            warnings.append(
                "Sequential baseline is not selected; Speedup and Efficiency will be N/A unless paired later."
            )

        if algo_id == "kmeans":
            k = config.get("k", 4)
            max_iter = config.get("max_iter", 100)
            tol = config.get("tol", 1e-4)
            if not isinstance(k, int) or k < 2:
                errors.append("Number of clusters (K) must be >= 2.")
            if not isinstance(max_iter, int) or max_iter < 1:
                errors.append("Maximum iterations must be >= 1.")
            if not isinstance(tol, (int, float)) or tol <= 0:
                errors.append("Convergence tolerance must be > 0.")

            dataset = config.get("dataset", {})
            source = dataset.get("source", "synthetic")
            if source == "synthetic":
                n_samples = dataset.get("n_samples", 0)
                n_features = dataset.get("n_features", 0)
                if n_samples < max(2, k):
                    errors.append(
                        f"Synthetic sample count ({n_samples:,}) must be >= K ({k})."
                    )
                if n_features < 1:
                    errors.append("Number of features must be >= 1.")
                if chunk_size > n_samples and n_samples > 0:
                    warnings.append(
                        "Chunk size exceeds dataset samples; only 1 chunk per iteration will be created."
                    )
            elif source == "csv":
                path = (dataset.get("path") or "").strip()
                if not path:
                    errors.append("Choose a CSV file for K-Means dataset loading.")
                elif not os.path.isfile(path):
                    errors.append(f"CSV file does not exist: {path}")
            else:
                errors.append(f"Unsupported dataset source: {source!r}")

        elif algo_id == "monte_carlo":
            n_sims = config.get("n_sims", 0)
            if not isinstance(n_sims, int) or n_sims < 1:
                errors.append("Number of simulations must be >= 1.")
            if chunk_size > n_sims and n_sims > 0:
                warnings.append(
                    "Chunk size exceeds total simulations; only 1 task will be created."
                )

        summary_lines = cls.build_summary_lines(config, spec)
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            summary_lines=summary_lines,
        )

    @classmethod
    def build_summary_lines(cls, config: Dict[str, Any], spec=None) -> List[str]:
        """Format human-readable configuration summary lines."""
        algo_id = config.get("algorithm", "kmeans")
        algo_name = spec.name if spec else algo_id
        modes = ", ".join(m.capitalize() for m in config.get("execution_modes", [])) or "None"
        sched = config.get("scheduling", "dynamic").capitalize()
        lb = "Enabled" if config.get("load_balanced") else "Disabled"
        lines = [
            f"Algorithm: {algo_name}",
            f"Execution Modes: {modes}",
            f"Workers: {config.get('workers', 1)} | Chunk Size: {config.get('chunk_size', 0):,}",
            f"Scheduling: {sched} | Load Balancing: {lb}",
            f"Repetitions: {config.get('repetitions', 1)} | Seed: {config.get('seed', 42)}",
        ]
        if algo_id == "kmeans":
            ds = config.get("dataset", {})
            if ds.get("source") == "csv":
                ds_desc = f"CSV ({os.path.basename(ds.get('path', '')) or 'unset'})"
            else:
                ds_desc = (
                    f"Synthetic ({ds.get('n_samples', 0):,} pts, "
                    f"{ds.get('n_features', 2)}D, {ds.get('n_clusters', 4)} blobs)"
                )
            lines.append(
                f"K-Means: K={config.get('k', 4)}, max_iter={config.get('max_iter', 100)}, "
                f"tol={config.get('tol', 1e-4)} | Data: {ds_desc}"
            )
        elif algo_id == "monte_carlo":
            lines.append(
                f"Monte Carlo: {config.get('n_sims', 0):,} simulations (4-asset GBM)"
            )
        if config.get("kill_after"):
            lines.append(
                f"Fault Tolerance Test: kill 1 Dask worker after {config['kill_after']:.1f}s"
            )
        return lines
