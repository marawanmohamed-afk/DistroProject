import os
import time
import numpy as np


def make_chunks(X: np.ndarray, chunk_size: int) -> list[np.ndarray]:
    """Splits the dataset into slices without dropping or duplicating any points."""
    return [X[i : i + chunk_size] for i in range(0, len(X), chunk_size)]


def init_centers(X: np.ndarray, k: int, seed: int) -> np.ndarray:
    """Picks K starting points using a fixed random seed so all modes start identically."""
    rng = np.random.default_rng(seed)
    indices = rng.choice(len(X), size=k, replace=False)
    return X[indices].copy()


def process_chunk(chunk: np.ndarray, centers: np.ndarray, task_id: int = 0) -> dict:
    """
    Runs one chunk against the current centers.
    Returns partial sums, counts, SSE (inertia), and task timing info.
    """
    start_t = time.perf_counter()
    worker_id = f"pid-{os.getpid()}"

    # 1. Measure squared Euclidean distance from every point in chunk to every center
    # chunk shape: (N, D), centers shape: (K, D) -> diffs shape: (N, K, D)
    diffs = chunk[:, np.newaxis, :] - centers[np.newaxis, :, :]
    sq_dists = np.sum(diffs ** 2, axis=2)  # shape: (N, K)
    euq_distance = np.sqrt(sq_dists)  # shape: (N, K)
    labels = np.argmin(euq_distance, axis=1)

    # 2. Assign each point to its closest center
    min_sq_dists = sq_dists[np.arange(len(chunk)), labels]
    partial_sse = float(np.sum(min_sq_dists))

    # 3. Compute partial sum of coordinates and count per cluster
    k, n_features = centers.shape
    partial_sums = np.zeros((k, n_features), dtype=np.float64)
    partial_counts = np.zeros(k, dtype=np.int64)

    for cluster_idx in range(k):
        mask = (labels == cluster_idx)
        partial_counts[cluster_idx] = np.sum(mask)
        if partial_counts[cluster_idx] > 0:
            partial_sums[cluster_idx] = np.sum(chunk[mask], axis=0)

    end_t = time.perf_counter()

    return {
        "partial_sums": partial_sums,
        "partial_counts": partial_counts,
        "partial_sse": partial_sse,
        "task_info": {
            "task_id": task_id,
            "worker_id": worker_id,
            "start": start_t,
            "end": end_t,
            "status": "ok",
        },
    }


def update_centers(
    partial_sums_list: list[np.ndarray],
    partial_counts_list: list[np.ndarray],
    old_centers: np.ndarray,
) -> np.ndarray:
    """Combines partial sums and counts from all workers to calculate new centers."""
    total_sums = np.sum(partial_sums_list, axis=0)
    total_counts = np.sum(partial_counts_list, axis=0)

    new_centers = old_centers.copy()
    for cluster_idx in range(len(old_centers)):
        if total_counts[cluster_idx] > 0:
            new_centers[cluster_idx] = total_sums[cluster_idx] / total_counts[cluster_idx]

    return new_centers


def has_converged(
    old_centers: np.ndarray,
    new_centers: np.ndarray,
    tol: float = 1e-4,
    data_var: float = 1.0,
) -> bool:
    """Matches scikit-learn's exact variance-scaled stopping rule."""
    squared_shift = float(np.sum((new_centers - old_centers) ** 2))
    return bool(squared_shift <= tol * data_var)