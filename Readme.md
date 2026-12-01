# Distributed Computing Project (K-Means & Monte Carlo)

## Setup
1. Create & activate a virtual environment:
   `python -m venv .venv`
   Windows: `.venv\Scripts\activate` | Linux/Mac: `source .venv/bin/activate`
2. Install dependencies:
   `pip install -r requirements.txt`

> Always run commands from the **project root** (the folder that contains `algorithms/` and `engines/`).
> On Windows, any script that starts the engines must be guarded with `if __name__ == "__main__":`.

## Project Structure
- `shared/schema.py` — Standardized result dictionary template (DO NOT break schema keys)
- `algorithms/` — Pure NumPy math and chunking helpers (`kmeans.py` -> `make_chunks`, `process_chunk`, ...; `monte_carlo.py` -> `make_tasks`, `simulate_chunk`, `combine`)
- `engines/computational/` — Execution engines (`sequential.py`, `multicore.py`, `distributed.py`)
- `engines/` — System monitoring (`monitoring.py`) & benchmarking/charts (`results.py`)
- `gui/` — 3-screen desktop interface (`screen_config.py`, `screen_monitor.py`, `screen_results.py`)

## Execution engines
Every engine returns the same result dictionary (see `shared/schema.py`).

| Mode | K-Means | Monte Carlo |
|---|---|---|
| multicore | `run_kmeans_multicore(...)` | `run_monte_carlo_multicore(...)` |
| distributed | `run_kmeans_distributed(...)` | `run_monte_carlo_distributed(...)` |

Common parameters: `workers`, `chunk_size`, `scheduling` (`"static"` / `"dynamic"`), `load_balanced`, `seed`, `repetition`, `progress_callback`, `stop_event`.
The distributed engine also accepts `kill_event`, `kill_after` and `prefetch`.

### Scheduling
- **static**: tasks are split into one fixed block per worker before execution starts (in Dask, work stealing is turned off).
- **dynamic**: a worker gets a new task each time it becomes free.
- **load_balanced**: dynamic, biggest tasks first.

### Notes on the results
- `execution_time` includes the start-up of the pool/cluster; the start-up is also stored separately in `params["startup_time"]`.
- `params["imbalance_ratio"]`: 0 = perfectly balanced, 0.5 = the busiest worker did 50% more work than the average.
- `params["scatter_time"]` (distributed K-Means): time to copy the chunks to the workers.
- `speedup`, `efficiency` and `correctness` are left as `None` by the engines and filled by `engines/results.py`; memory and CPU by `engines/monitoring.py`.
- Monte Carlo random streams are tied to the chunks (not to the workers), so every mode gives identical statistics for the same `seed` and `chunk_size`.

### Progress callback
`progress_callback(info: dict)` is called from the engines. `info["event"]` is one of:
`task_done`, `iteration_done` (K-Means), `worker_killed`, `worker_lost`, `worker_joined`, `task_rescheduled`, `kill_ignored`.
Common keys: `progress` (0..1), `completed_tasks`, `failed_tasks`, `active_workers`, `elapsed`.

### Stop and fault tolerance
- Stop: set the `threading.Event` passed as `stop_event`.
- Kill a Dask worker during a run (Requirement 6.4): set the `threading.Event` passed as `kill_event` (needs at least 2 workers), or pass `kill_after=<seconds>`.
  One worker process is killed, Dask re-schedules its unfinished tasks on the remaining workers, and everything is logged in `result["events"]` and `result["params"]["fault_tolerance"]`.

## Quick manual tests
```
python -m engines.computational.multicore
python -m engines.computational.distributed
```
The distributed test also runs the fault-tolerance scenario and checks that the final statistics are unchanged.