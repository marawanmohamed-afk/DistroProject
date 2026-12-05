# Distributed Processing: Final Project

## 1. Overview

Each team builds a Python desktop application that solves one large computational problem in three ways (**sequential**, **multi-core**, and **distributed**) and measures which are faster, and why.

| Item | Requirement |
| :--- | :--- |
| **Programming language** | Python or Java, but Python is preferred |
| **Team size** | Min of 5 up to 10 students |
| **Problems** | Each team selects one of the three problems in sections 3 to 5 |
| **Duration** | 10 days |

The application must let the user:
* Load a dataset or generate a synthetic one.
* Choose the execution mode, the number of workers, and the chunk size.
* Start and stop an experiment and follow its progress live.
* Compare the performance of the three modes with charts.
* Export the results as CSV.

---

## 2. Application Components

The application has four parts: a **computational engine**, a **monitoring engine**, a **results engine**, and a **graphical interface**.

### A. Computational Engine
The engine must run the selected problem in three execution modes:

| Mode | Name | How it runs |
| :--- | :--- | :--- |
| **1** | **Sequential** | One process, no parallel execution. This is the reference result. |
| **2** | **Multi-core** | Python `multiprocessing`: the work is split into chunks that run on several CPU processes. |
| **3** | **Distributed** | Dask Distributed: the work is split into tasks that run on Dask workers. A `LocalCluster` on one machine is accepted. |

All three modes must produce the same results (see Section 8).

### B. Monitoring Engine
While an experiment runs, the engine must collect:
* Execution time (total, and per task).
* CPU usage and RAM usage.
* Number of active workers.
* Number of completed tasks and failed tasks.

> **Note:** Communication overhead does not need to be measured live. Estimate it in the report (see Section 7).

### C. Results Engine
The application must produce four charts:
1. **Execution time** of the three modes.
2. **Speedup and efficiency** against the number of workers.
3. **Effect of chunk size** on total execution time.
4. **Worker timeline:** which worker ran which task, and when. This chart shows worker utilization and load balance.

### D. Graphical Interface
The interface has three screens. It may be built with Tkinter, PyQt, or Streamlit.

| Screen | Contents |
| :--- | :--- |
| **1. Configure & Run** | Problem parameters, dataset (load or generate), execution mode, number of workers, chunk size, scheduling type, number of repetitions, random seed, Start and Stop buttons |
| **2. Live Monitor** | Progress bar, current mode, active workers, completed and failed tasks, CPU and RAM usage, elapsed time |
| **3. Results** | The four charts, a history table of past experiments, export to CSV |

* The interface must stay responsive while a computation is running.
* **Bonus:** Generate a PDF performance report from the Results screen.

---

## 3. Problem 1: Large-Scale K-Means Clustering

Implement K-Means clustering yourself and run it on datasets of up to $1,000,000$ points.

### The Algorithm
1. Generate or load a dataset of numerical points.
2. Initialize $K$ cluster centers.
3. Compute the distance between every point and every center.
4. Assign each point to its nearest center.
5. Compute the new centers.
6. Repeat steps 3 to 5 until the centers stop changing or a maximum number of iterations is reached.

> **Constraint:** NumPy may be used for the arithmetic. The K-Means algorithm itself must be written by the team. Scikit-learn may be used only to check the results.

### The Three Modes
* **Sequential:** Process all points in one process.
* **Multi-core:** Split the dataset into chunks. Each worker assigns the points of its chunk to the nearest center and returns partial sums (sum of points and count per cluster). The main process combines the partial sums to compute the new centers.
* **Distributed:** Distribute the chunks across Dask workers, collect their partial sums, and combine them to update the centers.

All three modes must start from the same initial centers.

### Required Experiments
* Datasets of $10,000$, $100,000$, and $1,000,000$ points.
* At least three values of $K$.
* Different numbers of workers.
* Compare execution time and clustering quality (for example, the sum of squared distances to the centers).
* Compare the number of iterations needed to converge.

---

## 4. Problem 2: Large-Scale Graph Processing

Build a graph analysis engine that runs three algorithms on large networks (for example social, transport, or communication networks).

### The Algorithms
1. **BFS and shortest paths:** Graphs are unweighted, so a BFS from a source node gives the shortest distance from that source to every other node. Run BFS from many source nodes.
2. **PageRank:** Iterate until the ranks stop changing or a maximum number of iterations is reached.
3. **Degree centrality** of every node.

> **Constraint:** The algorithms must be written by the team. NetworkX may be used to generate graphs and to check the results, but not to compute them.

### The Three Modes
* **Sequential:** Run each algorithm in one process.
* **Multi-core:**
  * Divide the source nodes of the BFS searches among the workers.
  * Split the nodes into chunks for PageRank: in each iteration, every worker computes the contributions of its chunk, then the main process combines them before the next iteration.
  * Split the nodes into chunks for degree centrality.
* **Distributed:** Run the same computations on Dask workers. In PageRank, the workers must receive the updated ranks at every iteration.

### Required Experiments
* Graphs with different numbers of nodes and edges.
* Compare execution times of the three modes.
* Study the effect of graph density.
* Estimate the communication overhead, especially in PageRank, where data is exchanged at every iteration.
* Explain why algorithms with dependencies (such as the levels of one BFS search, or the iterations of PageRank) are harder to parallelize.

---

## 5. Problem 3: Large-Scale Monte Carlo Simulation

Build a simulation engine that runs up to $10,000,000$ independent simulations of an investment portfolio and estimates its risk.

### The Operations
1. Generate random market scenarios for a portfolio of at least three assets.
2. Simulate the portfolio value in each scenario.
3. Compute the average portfolio return.
4. Compute the probability of a financial loss.
5. Compute the Value at Risk (VaR), for example at the $95\%$ level.
6. Estimate the worst-case outcomes, for example the average of the worst $1\%$ of scenarios.

### The Three Modes
* **Sequential:** Run all simulations in one process.
* **Multi-core:** Divide the simulations among several processes. Each process runs its share and returns partial results.
* **Distributed:** Divide the simulations among Dask workers and combine their results into the final statistics.

**Two points to handle:**
* **Random seeds:** Each worker must use its own independent random stream (for example with NumPy's `SeedSequence.spawn`). If all workers use the same seed, they simulate the same scenarios and the statistics are wrong.
* **Combining results:** An average can be combined from partial sums, but VaR and the worst-case outcomes need a percentile of all results. Decide what each worker must return so the final values are correct.

### Required Experiments
* Run $100,000$, $1,000,000$, and $10,000,000$ simulations.
* Compare execution times of the three modes.
* Compare the statistical results of the three modes.
* Show how the number of simulations affects the accuracy of the estimates.

---

## 6. Advanced Requirements

These four requirements study how the work is divided and what happens when something goes wrong.

### 6.1 Task Scheduling
Implement and compare two scheduling approaches:
* **Static scheduling:** All tasks are assigned to workers before execution starts.
* **Dynamic scheduling:** A worker receives a new task each time it becomes free.

Compare the execution times and explain the difference.

### 6.2 Load Balancing
* Measure the execution time of each worker.
* Identify any imbalance (workers that sit idle while one is still working).
* Implement a load-balancing strategy.
* Compare performance before and after, using the worker timeline chart.

### 6.3 Chunk Size
The user must be able to change the chunk size, for example $100$, $1,000$, $10,000$, and $50,000$ data points (or simulations, or nodes) per chunk. Study how chunk size affects:
* Task creation overhead.
* Communication overhead.
* Worker utilization.
* Total execution time.
* Memory consumption.

### 6.4 Fault Tolerance (Dask Mode)
Demonstrate this scenario in the Dask mode:
1. Start a distributed computation.
2. Stop one worker while it is running.
3. Detect the failure.
4. Show that the unfinished tasks are rescheduled on the remaining workers.
5. Let the computation finish and check that the result is still correct.
6. Show the failure and the recovery in the Live Monitor screen.

In the report, explain what happens when a worker fails and which tasks can be recovered.

---

## 7. Performance Evaluation

Evaluate every experiment with the six measures below. Repeat each run at least $3$ times and report the average.

With $T_{1}$ the sequential time and $T_{n}$ the time with $n$ workers:
* **Speedup:** $S(n) = T_{1} / T_{n}$
* **Efficiency:** $E(n) = S(n) / n$

| Measure | What to report |
| :--- | :--- |
| **Execution time** | Total time of each mode, for each dataset size |
| **Speedup** | $S(n)$ for each number of workers |
| **Parallel efficiency** | $E(n)$ for each number of workers ($1.0 =$ perfect) |
| **Scalability** | How speedup changes as the number of workers and the dataset size grow |
| **Communication overhead** | An estimate of the time spent sending data and collecting results, compared with the time spent computing |
| **Memory consumption** | Peak RAM usage of each mode |

---

## 8. Testing and Correctness

A faster result is worthless if it is wrong: the multi-core and distributed modes must give the same results as the sequential mode.

### Checks for Each Problem

| Problem | Required checks |
| :--- | :--- |
| **K-Means** | Starting from the same initial centers, all three modes give the same final centers and the same number of iterations. The centers match scikit-learn's `KMeans` run with the same initial centers. |
| **Graph processing** | BFS distances and degree centrality are identical in all three modes. PageRank values agree within a small tolerance (for example $10^{-6}$) and match NetworkX's `pagerank`. |
| **Monte Carlo** | All three modes give the same statistics: identical if the random streams are tied to the chunks rather than to the workers, otherwise within the expected statistical error. |

### Checks for All Problems
* A chunk size that does not divide the data evenly: no data point is lost or counted twice.
* One worker, and more workers than chunks.
* The very small and the largest dataset sizes.
* After the fault-tolerance scenario (Section 6.4), the final result is still correct.

Include a table of the tests and their results in the final report.

---

## 9. Final Report

The report is at most **15 pages** (appendices not counted) and follows this outline:
1. **Cover page:** Project title, chosen problem, team members.
2. **Introduction:** The problem and why it needs parallel processing.
3. **System design:** How the work is divided into chunks or tasks in each mode, and how the partial results are combined. Include a diagram of the application's components.
4. **Experimental setup:** The machine used (CPU model, logical and physical cores, RAM), Python and library versions, dataset sizes and parameters.
5. **Results:** The four charts and the tables of measurements.
6. **Analysis:**
   * Why the speedup is not perfect (overhead, load imbalance, the parts that cannot be parallelized).
   * Multi-core vs. distributed: which was faster, and why.
   * The effects of chunk size, scheduling, and load balancing.
   * What happened in the fault-tolerance scenario.
7. **Testing:** The table of tests and their results (Section 8).
8. **Conclusion:** The main findings and the limitations of the work.

---

## 10. Deliverables

Each team submits three things:

| Deliverable | Contents |
| :--- | :--- |
| **Source code** | The full application in a repository or a zip file, with a `README` explaining how to install and run it, and a `requirements.txt` file |
| **Final report** | One PDF following Section 9 |
| **Live demo** | Run the application during the discussion: all three modes, the four charts, and the fault-tolerance scenario |