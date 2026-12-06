"""
Distributed execution engine Dask LocalCluster for K-Means and Monte Carlo.
"""
import itertools
import math
import os
import threading
import time
import uuid
from contextlib import ExitStack
from multiprocessing import cpu_count

import numpy as np

from algorithms import kmeans as km
from algorithms import monte_carlo as mc
from engines.computational.multicore import _build_result, _emit, _mc_task


def _kmeans_task(chunk, centers, task_id):
    """Runs a K-Means task on a Dask worker using the provided data chunk."""
    try:
        return True, km.process_chunk(chunk, centers, task_id)
    except Exception as exc:
        return False, {"task_id": task_id, "error": repr(exc)}


def _tid(key):
    """Our keys look like '<run_id>-<task_id>'."""
    try:
        return int(str(key).rsplit("-", 1)[1])
    except Exception:
        return -1

class _Session:
    def __init__(self, workers, scheduling, load_balanced, t0, events, callback,
                 stop_event, kill_event, kill_after):
        self.workers, self.scheduling, self.load_balanced = workers, scheduling, load_balanced
        self.t0, self.events, self.callback = t0, events, callback
        self.stop_event, self.kill_event, self.kill_after = stop_event, kill_event, kill_after
        self.outstanding = set()            # futures that are still running 
        self.pid_of = {}                   
        self.alive = workers
        self.at_risk, self.victim_pid = set(), None
        self.ready_at, self._killed, self._kill_t = 0.0, False, 0.0
        self._halt = threading.Event()
        self._worker_lock = threading.Lock()
        self._worker_stats = {}

    def __enter__(self):
        import logging
        import dask
        from dask.distributed import Client, LocalCluster

        static = self.scheduling == "static" and not self.load_balanced
        self._stack = ExitStack()
        try:
            self._stack.enter_context(dask.config.set({
                "distributed.scheduler.work-stealing": not static,   
                "distributed.scheduler.allowed-failures": 5,         # re-schedules per task
            }))
            self.cluster = self._stack.enter_context(LocalCluster(
                n_workers=self.workers, threads_per_worker=1, processes=True,
                dashboard_address=None, silence_logs=logging.ERROR))
            self.client = self._stack.enter_context(Client(self.cluster))
            self.client.wait_for_workers(self.workers)
            self.pid_of = self.client.run(os.getpid)
            with self._worker_lock:
                for addr, pid in self.pid_of.items():
                    wid = f"pid-{pid}"
                    self._worker_stats[wid] = {
                        "worker_id": wid,
                        "address": str(addr),
                        "pid": pid,
                        "status": "alive",
                        "in_flight": [],
                        "completed": 0,
                        "failed": 0,
                    }
        except BaseException:
            self._stack.close()
            raise
        self.ready_at = time.perf_counter() - self.t0
        self._thread = threading.Thread(target=self._watch, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._halt.set()
        self._thread.join(timeout=3)
        self._stack.close()
        return False

    def _now(self):
        return round(time.perf_counter() - self.t0, 4)

    def snapshot(self):
        with self._worker_lock:
            return {wid: dict(info, in_flight=list(info["in_flight"]))
                    for wid, info in self._worker_stats.items()}

    def _event(self, etype, **info):
        self.events.append({"t": self._now(), "type": etype, **info})
        _emit(self.callback, event=etype, active_workers=self.alive,
              elapsed=self._now(), workers_state=self.snapshot(), **info)

    def note_completion(self, task_id, worker_id):
        """Called by the runner for every finished task: re-scheduled tasks."""
        with self._worker_lock:
            if worker_id in self._worker_stats:
                self._worker_stats[worker_id]["completed"] += 1
                if task_id in self._worker_stats[worker_id]["in_flight"]:
                    self._worker_stats[worker_id]["in_flight"].remove(task_id)
        if task_id in self.at_risk and worker_id != f"pid-{self.victim_pid}":
            self.at_risk.discard(task_id)
            self._event("task_rescheduled", task_id=task_id,
                        from_worker=f"pid-{self.victim_pid}", to_worker=worker_id)

    def _watch(self):
        known = set(self.pid_of)
        stopped = False
        while not self._halt.wait(0.2):
            try:
                if not stopped and self.stop_event is not None and self.stop_event.is_set():
                    stopped = True
                    self.client.cancel(list(self.outstanding))      
                due = (self.kill_after is not None
                       and self._now() - self.ready_at >= self.kill_after)
                asked = self.kill_event is not None and self.kill_event.is_set()
                if (due or asked) and not self._killed:
                    if self._kill_one():            # False = victim idle, try again in 0.2s
                        self._killed = True
                        if self.kill_event is not None:
                            self.kill_event.clear()

                alive = set(self.client.nthreads())
                try:
                    busy = self.client.processing()
                except Exception:
                    busy = {}
                with self._worker_lock:
                    for addr, pid in self.pid_of.items():
                        wid = f"pid-{pid}"
                        if wid in self._worker_stats and addr in alive:
                            self._worker_stats[wid]["in_flight"] = sorted(
                                _tid(k) for k in busy.get(addr, [])
                            )
                for addr in known - alive:                           #failure detected
                    wid = f"pid-{self.pid_of.get(addr)}"
                    with self._worker_lock:
                        if wid in self._worker_stats and self._worker_stats[wid]["status"] == "alive":
                            self._worker_stats[wid]["status"] = "lost"
                            self._worker_stats[wid]["in_flight"] = []
                    self._event("worker_lost", worker_id=wid,
                                detected_after=round(time.perf_counter() - self._kill_t, 3)
                                if self._kill_t else None)
                for addr in alive - known:
                    self.pid_of.update(self.client.run(os.getpid, workers=[addr]))
                    pid = self.pid_of.get(addr)
                    wid = f"pid-{pid}"
                    with self._worker_lock:
                        self._worker_stats[wid] = {
                            "worker_id": wid,
                            "address": str(addr),
                            "pid": pid,
                            "status": "alive",
                            "in_flight": sorted(_tid(k) for k in busy.get(addr, [])),
                            "completed": 0,
                            "failed": 0,
                        }
                    self._event("worker_joined", worker_id=wid)
                if alive != known:
                    self.alive, known = len(alive), alive
                _emit(self.callback, active_workers=self.alive, workers_state=self.snapshot())
            except Exception:
                pass

    def _kill_one(self):
        """Hard-kill the busiest worker process """
        import psutil
        alive = list(self.client.nthreads())
        if len(alive) < 2:
            self._event("kill_ignored", message="need at least 2 workers")
            return True
        busy = self.client.processing()
        victim = max(alive, key=lambda a: len(busy.get(a, [])))
        in_flight = sorted(_tid(k) for k in busy.get(victim, []))
        if not in_flight:
            return False                                         # nothing running yet: wait
        pid = self.pid_of.get(victim)
        for nanny in getattr(self.cluster, "workers", {}).values():
            try:
                nanny.auto_restart = False
            except Exception:
                pass
        self.at_risk, self.victim_pid = set(in_flight), pid
        self._kill_t = time.perf_counter()
        wid = f"pid-{pid}"
        with self._worker_lock:
            if wid in self._worker_stats:
                self._worker_stats[wid]["status"] = "killed"
                self._worker_stats[wid]["in_flight"] = []
        psutil.Process(pid).kill()
        self._event("worker_killed", worker_id=wid, tasks_in_flight=in_flight)
        return True


def _round(s, make_future, costs, scheduling, load_balanced, prefetch):
    from dask.distributed import as_completed

    n = len(costs)
    order = (sorted(range(n), key=lambda i: costs[i], reverse=True)
             if load_balanced else list(range(n)))

    if scheduling == "static" and not load_balanced:
        addrs = sorted(s.client.nthreads())
        block = math.ceil(n / len(addrs))
        futs = [make_future(i, workers=[addrs[pos // block]], allow_other_workers=True)
                for pos, i in enumerate(order)]
        s.outstanding.update(futs)
        yield from as_completed(futs)
        return

    window = max(1, len(s.client.nthreads()) * prefetch)
    pending = iter(order)
    first = [make_future(i) for i in itertools.islice(pending, window)]
    s.outstanding.update(first)
    ac = as_completed(first)
    for fut in ac:
        nxt = next(pending, None)
        if nxt is not None:
            f = make_future(nxt)
            s.outstanding.add(f)
            ac.add(f)
        yield fut


def _read(s, fut, stop_event=None):
    tid = _tid(fut.key)
    s.outstanding.discard(fut)

    try:
        if fut.status == "cancelled":
            if stop_event is not None and stop_event.is_set():
                return False, None, tid, True

            return False, {
                "task_id": tid,
                "error": "Future was cancelled unexpectedly"
            }, tid, False

        if fut.status == "finished":
            try:
                ok, payload = fut.result()
                return ok, payload, tid, False
            except Exception as exc:
                return False, {
                    "task_id": tid,
                    "error": repr(exc)
                }, tid, False

        try:
            err = repr(fut.exception())
        except Exception:
            err = fut.status

        return False, {
            "task_id": tid,
            "error": err
        }, tid, False

    finally:
        fut.release()
def _failure_summary(events):
    killed = next((e for e in events if e["type"] == "worker_killed"), None)
    if not killed:
        return {}
    lost = next((e for e in events if e["type"] == "worker_lost"), None)
    return {"fault_tolerance": {
        "killed_worker": killed["worker_id"],
        "tasks_in_flight": killed["tasks_in_flight"],
        "detection_delay": lost.get("detected_after") if lost else None,
        "rescheduled_tasks": [e["task_id"] for e in events if e["type"] == "task_rescheduled"],
    }}


# K-Means
def run_kmeans_distributed(X, k, workers=None, chunk_size=10_000, scheduling="dynamic",
                           load_balanced=False, seed=42, max_iter=100, tol=1e-4,
                           init_centers=None, repetition=1, source="synthetic",
                           progress_callback=None, stop_event=None,
                           kill_event=None, kill_after=None, prefetch=1):
    if len(X) == 0:
        raise ValueError("Dataset is empty.")
    if chunk_size < 1:
        raise ValueError("chunk_size must be >= 1.")
    workers = workers or cpu_count()

    chunks = km.make_chunks(X, chunk_size)
    n_chunks = len(chunks)
    costs = [len(c) for c in chunks]
    centers = (km.init_centers(X, k, seed) if init_centers is None
               else np.array(init_centers, dtype=np.float64).copy())
    data_var = float(np.mean(np.var(X, axis=0)))
    run_id = uuid.uuid4().hex[:6]

    task_times, events = [], []
    completed = failed = iterations = 0
    status, sse, startup, scatter_time = "ok", None, 0.0, 0.0
    replication_time = 0.0
    task_creation_time = 0.0
    computation_time = 0.0
    combine_time = 0.0

    t0 = time.perf_counter()
    with _Session(workers, scheduling, load_balanced, t0, events, progress_callback,
                  stop_event, kill_event, kill_after) as s:
        startup = s.ready_at
        sc_start = time.perf_counter()
        chunk_futs = s.client.scatter(chunks)           # send each chunk to the cluster ONCE
        scatter_time = time.perf_counter() - sc_start
        rp_start = time.perf_counter()
        s.client.replicate(chunk_futs)                  # copy on every worker (needed for fault tolerance)
        replication_time = time.perf_counter() - rp_start

        for it in range(1, max_iter + 1):
            base = (it - 1) * n_chunks
            def make_future(i, _base=base, _centers=centers, **place):
                nonlocal task_creation_time

                creation_start = time.perf_counter()

                future = s.client.submit(
                    _kmeans_task,
                    chunk_futs[i],
                    _centers,
                    _base + i,
                    key=f"{run_id}-{_base + i}",
                    pure=False,
                    **place
                )

                task_creation_time += time.perf_counter() - creation_start
                return future
            results, done_in_iter, failed_in_iter = [], 0, 0
            for fut in _round(s, make_future, costs, scheduling, load_balanced, prefetch):
                ok, payload, tid, cancelled = _read(s, fut, stop_event)
                if cancelled or (stop_event is not None and stop_event.is_set()):
                    status = "stopped"
                    break
                done_in_iter += 1
                if ok:
                    ti = payload["task_info"]
                    results.append(payload)
                    computation_time += ti["end"] - ti["start"]
                    completed += 1
                    s.note_completion(ti["task_id"], ti["worker_id"])
                    task_times.append({"task_id": ti["task_id"], "worker_id": ti["worker_id"],
                                       "start": round(ti["start"] - t0, 4),
                                       "end": round(ti["end"] - t0, 4), "status": "ok"})
                else:
                    failed += 1
                    failed_in_iter += 1
                    task_times.append({"task_id": tid, "worker_id": None,
                                       "start": None, "end": None, "status": "failed"})
                    events.append({"t": round(time.perf_counter() - t0, 4),
                                   "type": "task_failed", "task_id": tid,
                                   "message": payload["error"]})
                _emit(progress_callback, event="task_done", algorithm="kmeans",
                      iteration=it, max_iter=max_iter, chunks_done=done_in_iter,
                      n_chunks=n_chunks, completed_tasks=completed, failed_tasks=failed,
                      active_workers=s.alive, elapsed=time.perf_counter() - t0,
                      progress=((it - 1) + done_in_iter / n_chunks) / max_iter)

            if status == "stopped":
                break
            if failed_in_iter:
                status = "failed"
                break

            combine_start = time.perf_counter()

            results.sort(key=lambda r: r["task_info"]["task_id"])

            new_centers = km.update_centers(
                [r["partial_sums"] for r in results],
                [r["partial_counts"] for r in results],
                centers
            )

            sse = float(sum(r["partial_sse"] for r in results))

            converged = km.has_converged(
                centers, new_centers, tol, data_var
            )

            combine_time += time.perf_counter() - combine_start

            centers, iterations = new_centers, it

            _emit(progress_callback, event="iteration_done", algorithm="kmeans",
                  iteration=it, max_iter=max_iter, sse=sse, converged=converged)

            if converged:
                break
        if status == "ok":
            _emit(progress_callback, event="execution_completed",
                  algorithm="kmeans", progress=1.0,
                  completed_tasks=completed, failed_tasks=failed,
                  active_workers=s.alive)
    elapsed = time.perf_counter() - t0
    events.sort(key=lambda e: e["t"])
    res = _build_result(
        algorithm="kmeans", status=status, workers=workers, chunk_size=chunk_size,
        scheduling=scheduling, load_balanced=load_balanced, repetition=repetition, seed=seed,
        elapsed=elapsed, iterations=iterations, completed=completed, failed=failed,
        task_times=sorted(task_times, key=lambda t: t["task_id"]), events=events,
        startup=startup,
        dataset={"n_samples": int(X.shape[0]), "n_features": int(X.shape[1]), "source": source},
        params={"k": k, "max_iter": max_iter, "tol": tol, "n_chunks": n_chunks,
        "scatter_time": round(scatter_time, 4),
        "replication_time": round(replication_time, 4),
        "task_creation_time": round(task_creation_time, 4),
        "computation_time": round(computation_time, 4),
        "combine_time": round(combine_time, 4),
        "prefetch": prefetch,
        **_failure_summary(events)},
        stats={"inertia": sse, "centers": centers.tolist()} if status == "ok" else {},
    )
    res["execution_mode"] = "distributed"
    return res


# Monte Carlo
def run_monte_carlo_distributed(n_sims, workers=None, chunk_size=100_000, scheduling="dynamic",
                                load_balanced=False, seed=42, repetition=1,
                                progress_callback=None, stop_event=None,
                                kill_event=None, kill_after=None, prefetch=1):
    if n_sims < 1 or chunk_size < 1:
        raise ValueError("n_sims and chunk_size must be >= 1.")
    workers = workers or cpu_count()

    tasks = mc.make_tasks(n_sims, chunk_size, seed)
    costs = [t[1] for t in tasks]
    run_id = uuid.uuid4().hex[:6]
    partials, task_times, events = [], [], []
    failed, status, startup = 0, "ok", 0.0
    scatter_time = 0.0
    replication_time = 0.0
    task_creation_time = 0.0
    computation_time = 0.0
    combine_time = 0.0
    wall0 = time.time()
    t0 = time.perf_counter()
    with _Session(workers, scheduling, load_balanced, t0, events, progress_callback,
                  stop_event, kill_event, kill_after) as s:
        startup = s.ready_at

        def make_future(i, **place):
            nonlocal task_creation_time

            creation_start = time.perf_counter()

            future = s.client.submit(
                _mc_task,
                tasks[i],
                key=f"{run_id}-{i}",
                pure=False,
                **place
            )

            task_creation_time += time.perf_counter() - creation_start
            return future

        for fut in _round(s, make_future, costs, scheduling, load_balanced, prefetch):
            ok, payload, tid, cancelled = _read(s, fut, stop_event)
            if cancelled or (stop_event is not None and stop_event.is_set()):
                status = "stopped"
                break
            if ok:
                partials.append(payload)
                wid = f"pid-{payload['pid']}"
                computation_time += payload["end"] - payload["start"]
                s.note_completion(payload["task_id"], wid)
                task_times.append({"task_id": payload["task_id"], "worker_id": wid,
                                   "start": round(payload["start"] - wall0, 4),
                                   "end": round(payload["end"] - wall0, 4), "status": "ok"})
            else:
                failed += 1
                task_times.append({"task_id": tid, "worker_id": None,
                                   "start": None, "end": None, "status": "failed"})
                events.append({"t": round(time.perf_counter() - t0, 4), "type": "task_failed",
                               "task_id": tid, "message": payload["error"]})
            _emit(progress_callback, event="task_done", algorithm="monte_carlo",
                  completed_tasks=len(partials), failed_tasks=failed, total_tasks=len(tasks),
                  active_workers=s.alive, elapsed=time.perf_counter() - t0,
                  progress=(len(partials) + failed) / len(tasks))

        if status == "ok" and failed == 0:
            _emit(progress_callback, event="execution_completed",
                  algorithm="monte_carlo", progress=1.0,
                  completed_tasks=len(partials), failed_tasks=failed,
                  active_workers=s.alive)

        elapsed = time.perf_counter() - t0
        
    if status == "ok" and failed:
        status = "failed"
    combine_start = time.perf_counter()    
    partials.sort(key=lambda p: p["task_id"])
    stats = mc.combine(partials) if status == "ok" else {}
    combine_time += time.perf_counter() - combine_start
    elapsed = time.perf_counter() - t0
    events.sort(key=lambda e: e["t"])

    res = _build_result(
        algorithm="monte_carlo", status=status, workers=workers, chunk_size=chunk_size,
        scheduling=scheduling, load_balanced=load_balanced, repetition=repetition, seed=seed,
        elapsed=elapsed, iterations=None, completed=len(partials), failed=failed,
        task_times=sorted(task_times, key=lambda t: t["task_id"]), events=events,
        startup=startup,
        dataset={"n_simulations": n_sims, "completed_simulations": sum(p["n"] for p in partials),
                 "n_assets": len(mc.WEIGHTS)},
        params={
           "var_confidence": mc.CONFIDENCE,
           "worst_pct": mc.TAIL,
           "n_tasks": len(tasks),
           "task_creation_time": round(task_creation_time, 4),
           "computation_time": round(computation_time, 4),
           "combine_time": round(combine_time, 4),
           "prefetch": prefetch,
           **_failure_summary(events)
        },
        stats=stats,
    )
    res["execution_mode"] = "distributed"
    return res


# test 
if __name__ == "__main__":     
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(c, 1.0, size=(10_000, 2)) for c in (0, 6, 12, 18)])

    print("K-Means")
    for sched, lb in (("static", False), ("dynamic", False), ("dynamic", True)):
        r = run_kmeans_distributed(X, k=4, workers=2, chunk_size=10_000, scheduling=sched,
                                   load_balanced=lb)
        print(f"  {sched:8} lb={lb!s:5} time={r['execution_time']:.2f}s "
              f"(start-up {r['params']['startup_time']:.2f}s) iters={r['iterations']} "
              f"inertia={r['stats']['inertia']:.1f} imbalance={r['params']['imbalance_ratio']}")

    print("Monte Carlo + fault tolerance (one worker is killed 0.2s after cluster is ready)")
    normal = run_monte_carlo_distributed(1_500_000, workers=2, chunk_size=50_000)
    killed = run_monte_carlo_distributed(1_500_000, workers=2, chunk_size=50_000, kill_after=0.2)
    for e in killed["events"]:
        print("  event:", e)
    print("  status:", killed["status"], "| failed tasks:", killed["failed_tasks"],
          "| same statistics as the run without failure:", killed["stats"] == normal["stats"])