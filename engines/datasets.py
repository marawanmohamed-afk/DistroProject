"""Dataset generator / loader for K-Means (Monte Carlo needs no data, only n_simulations)."""
import numpy as np


def generate_blobs(n_samples, n_features=2, n_clusters=4, seed=0, spread=1.0, separation=6.0):
    """Synthetic Gaussian blobs, float64, shape (n_samples, n_features). Deterministic per seed."""
    if n_samples < n_clusters:
        raise ValueError("n_samples must be >= number of clusters.")
    rng = np.random.default_rng(seed)
    centers = rng.uniform(-1, 1, size=(n_clusters, n_features)) * separation * n_clusters / 2
    labels = rng.integers(0, n_clusters, size=n_samples)
    return centers[labels] + rng.normal(0.0, spread, size=(n_samples, n_features))


def load_csv(path, max_rows=None):
    """
    Loads a numeric CSV (optional header row). Non-numeric columns are dropped,
    rows with NaN/inf are removed. Returns float64 array (n, d).
    """
    import pandas as pd
    df = pd.read_csv(path, nrows=max_rows)
    df = df.select_dtypes(include=[np.number])
    if df.shape[1] == 0:
        raise ValueError("The CSV has no numeric columns.")
    X = df.to_numpy(dtype=np.float64)
    X = X[np.isfinite(X).all(axis=1)]
    if len(X) == 0:
        raise ValueError("The CSV has no valid numeric rows.")
    return X


def save_csv(X, path):
    np.savetxt(path, X, delimiter=",", header=",".join(f"x{i}" for i in range(X.shape[1])),
               comments="")
