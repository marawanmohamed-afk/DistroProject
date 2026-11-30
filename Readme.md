# Distributed Computing Project (K-Means & Monte Carlo)

## Setup
1. Create & activate a virtual environment:
   `python -m venv .venv`
   Windows: `.venv\Scripts\activate` | Linux/Mac: `source .venv/bin/activate`
2. Install dependencies:
   `pip install -r requirements.txt`

## Project Structure
- `shared/schema.py` — Standardized result dictionary & chunking helpers (DO NOT break schema keys)
- `algorithms/` — Pure NumPy math (`kmeans.py`, `monte_carlo.py`)
- `engines/computational/` — Execution engines (`sequential.py`, `multicore.py`, `distributed.py`)
- `engines/` — System monitoring (`monitoring.py`) & benchmarking/charts (`results.py`)
- `gui/` — 3-screen desktop interface (`screen_config.py`, `screen_monitor.py`, `screen_results.py`)