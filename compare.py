import numpy as np
from algorithms import kmeans as km
from engines.computational.sequential import run_kmeans_sequential, run_monte_carlo_sequential
from engines.computational.multicore import run_kmeans_multicore, run_monte_carlo_multicore

if __name__ == "__main__":
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(c, 1.0, size=(10_000, 2)) for c in (0, 6, 12, 18)])
    init = km.init_centers(X, 4, 42)

    s = run_kmeans_sequential(X, 4, chunk_size=10_000, init_centers=init)
    m = run_kmeans_multicore(X, 4, workers=2, chunk_size=10_000, init_centers=init)
    print("iterations:", s["iterations"], m["iterations"])
    print("centers match:", np.allclose(s["stats"]["centers"], m["stats"]["centers"]))
    print("inertia:", s["stats"]["inertia"], m["stats"]["inertia"])

    s = run_monte_carlo_sequential(200_000, chunk_size=50_000)
    m = run_monte_carlo_multicore(200_000, workers=2, chunk_size=50_000)
    print("monte carlo identical:", s["stats"] == m["stats"])