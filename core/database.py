"""
SQLite Experiment Database for persistent experiment history,
dashboard analytics, filtering, search, and cross-run comparison.
"""
import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional


DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "experiments.db",
)


class ExperimentDatabase:
    """Thread-safe SQLite repository for experiment batches and individual mode runs."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        db_dir = os.path.dirname(os.path.abspath(db_path))
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS experiments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    experiment_id TEXT NOT NULL,
                    batch_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    algorithm TEXT NOT NULL,
                    execution_mode TEXT NOT NULL,
                    workers INTEGER NOT NULL,
                    chunk_size INTEGER,
                    scheduling TEXT,
                    load_balanced INTEGER NOT NULL DEFAULT 0,
                    repetition INTEGER NOT NULL DEFAULT 1,
                    seed INTEGER,
                    execution_time REAL,
                    startup_time REAL,
                    speedup REAL,
                    efficiency REAL,
                    peak_memory_mb REAL,
                    cpu_percent_avg REAL,
                    imbalance_ratio REAL,
                    completed_tasks INTEGER DEFAULT 0,
                    failed_tasks INTEGER DEFAULT 0,
                    status TEXT NOT NULL,
                    correct_matches_seq INTEGER,
                    config_json TEXT,
                    result_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_exp_created ON experiments(created_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_exp_algo_mode ON experiments(algorithm, execution_mode)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_exp_batch ON experiments(batch_id)"
            )
            conn.commit()

    def save_batch(
        self,
        results: List[Dict[str, Any]],
        config: Optional[Dict[str, Any]] = None,
        batch_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Persist a list of unified result dicts and annotate each with metadata."""
        if not results:
            return []

        batch_id = batch_id or f"BATCH-{uuid.uuid4().hex[:8].upper()}"
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        config_json = json.dumps(config or {}, default=str)

        saved: List[Dict[str, Any]] = []
        with self._lock, self._connect() as conn:
            for idx, res in enumerate(results, start=1):
                exp_id = res.get("experiment_id") or f"EXP-{uuid.uuid4().hex[:8].upper()}"
                res_copy = dict(res)
                res_copy["experiment_id"] = exp_id
                res_copy["batch_id"] = batch_id
                res_copy["created_at"] = res.get("created_at") or created_at

                perf = res_copy.get("performance") or {}
                corr = res_copy.get("correctness") or {}
                params = res_copy.get("params") or {}

                matches_seq = corr.get("matches_sequential")
                matches_int = None if matches_seq is None else (1 if matches_seq else 0)

                conn.execute(
                    """
                    INSERT INTO experiments (
                        experiment_id, batch_id, created_at, algorithm, execution_mode,
                        workers, chunk_size, scheduling, load_balanced, repetition, seed,
                        execution_time, startup_time, speedup, efficiency,
                        peak_memory_mb, cpu_percent_avg, imbalance_ratio,
                        completed_tasks, failed_tasks, status, correct_matches_seq,
                        config_json, result_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        exp_id,
                        batch_id,
                        res_copy["created_at"],
                        res_copy.get("algorithm", "unknown"),
                        res_copy.get("execution_mode", "unknown"),
                        int(res_copy.get("workers") or 1),
                        res_copy.get("chunk_size"),
                        res_copy.get("scheduling"),
                        1 if res_copy.get("load_balanced") else 0,
                        int(res_copy.get("repetition") or 1),
                        res_copy.get("seed"),
                        res_copy.get("execution_time"),
                        params.get("startup_time"),
                        perf.get("speedup"),
                        perf.get("efficiency"),
                        perf.get("peak_memory_mb"),
                        perf.get("cpu_percent_avg"),
                        params.get("imbalance_ratio"),
                        int(res_copy.get("completed_tasks") or 0),
                        int(res_copy.get("failed_tasks") or 0),
                        res_copy.get("status", "unknown"),
                        matches_int,
                        config_json,
                        json.dumps(res_copy, default=str),
                    ),
                )
                saved.append(res_copy)
            conn.commit()
        return saved

    def list_experiments(
        self,
        algorithm: Optional[str] = None,
        execution_mode: Optional[str] = None,
        search: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Query stored experiment records ordered newest first."""
        clauses = []
        params: List[Any] = []
        if algorithm and algorithm != "all":
            clauses.append("algorithm = ?")
            params.append(algorithm)
        if execution_mode and execution_mode != "all":
            clauses.append("execution_mode = ?")
            params.append(execution_mode)
        if search:
            like = f"%{search.strip()}%"
            clauses.append(
                "(experiment_id LIKE ? OR batch_id LIKE ? OR algorithm LIKE ? "
                "OR execution_mode LIKE ? OR status LIKE ? OR created_at LIKE ?)"
            )
            params.extend([like] * 6)

        sql = "SELECT * FROM experiments"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id DESC"
        if limit is not None:
            sql += f" LIMIT {int(limit)}"

        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        records: List[Dict[str, Any]] = []
        for row in rows:
            try:
                result_dict = json.loads(row["result_json"])
            except Exception:
                result_dict = {}
            try:
                config_dict = json.loads(row["config_json"] or "{}")
            except Exception:
                config_dict = {}

            result_dict.setdefault("experiment_id", row["experiment_id"])
            result_dict.setdefault("batch_id", row["batch_id"])
            result_dict.setdefault("created_at", row["created_at"])
            result_dict["_config"] = config_dict
            result_dict["_db_id"] = row["id"]
            records.append(result_dict)
        return records

    def get_by_experiment_id(self, experiment_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM experiments WHERE experiment_id = ? LIMIT 1",
                (experiment_id,),
            ).fetchone()
        if not row:
            return None
        data = json.loads(row["result_json"])
        data["experiment_id"] = row["experiment_id"]
        data["batch_id"] = row["batch_id"]
        data["created_at"] = row["created_at"]
        data["_config"] = json.loads(row["config_json"] or "{}")
        return data

    def get_batch(self, batch_id: str) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM experiments WHERE batch_id = ? ORDER BY id ASC",
                (batch_id,),
            ).fetchall()
        out = []
        for row in rows:
            data = json.loads(row["result_json"])
            data["experiment_id"] = row["experiment_id"]
            data["batch_id"] = row["batch_id"]
            data["created_at"] = row["created_at"]
            data["_config"] = json.loads(row["config_json"] or "{}")
            out.append(data)
        return out

    def delete_experiments(self, experiment_ids: List[str]) -> int:
        if not experiment_ids:
            return 0
        placeholders = ",".join("?" for _ in experiment_ids)
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                f"DELETE FROM experiments WHERE experiment_id IN ({placeholders})",
                experiment_ids,
            )
            conn.commit()
            return cur.rowcount

    def clear_all(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM experiments")
            conn.commit()

    def get_dashboard_summary(self) -> Dict[str, Any]:
        """Compute dashboard KPIs directly from persisted experiments."""
        with self._lock, self._connect() as conn:
            agg = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN status = 'ok' THEN 1 ELSE 0 END) AS completed,
                    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed,
                    SUM(CASE WHEN status = 'stopped' THEN 1 ELSE 0 END) AS stopped,
                    AVG(CASE WHEN status = 'ok' THEN execution_time END) AS avg_time
                FROM experiments
                """
            ).fetchone()

            last_row = conn.execute(
                "SELECT * FROM experiments ORDER BY id DESC LIMIT 1"
            ).fetchone()

            algo_rows = conn.execute(
                "SELECT algorithm, COUNT(*) AS cnt FROM experiments GROUP BY algorithm"
            ).fetchall()

            mode_rows = conn.execute(
                """
                SELECT execution_mode,
                       COUNT(*) AS cnt,
                       AVG(CASE WHEN status = 'ok' THEN execution_time END) AS avg_time,
                       AVG(CASE WHEN status = 'ok' THEN speedup END) AS avg_speedup
                FROM experiments
                GROUP BY execution_mode
                """
            ).fetchall()

            recent_rows = conn.execute(
                """
                SELECT experiment_id, created_at, algorithm, execution_mode,
                       execution_time, speedup, status
                FROM experiments
                ORDER BY id DESC
                LIMIT 20
                """
            ).fetchall()

        last_exp = None
        if last_row:
            last_exp = {
                "experiment_id": last_row["experiment_id"],
                "created_at": last_row["created_at"],
                "algorithm": last_row["algorithm"],
                "execution_mode": last_row["execution_mode"],
                "workers": last_row["workers"],
                "execution_time": last_row["execution_time"],
                "speedup": last_row["speedup"],
                "status": last_row["status"],
            }

        return {
            "total_experiments": int(agg["total"] or 0),
            "completed_experiments": int(agg["completed"] or 0),
            "failed_experiments": int(agg["failed"] or 0),
            "stopped_experiments": int(agg["stopped"] or 0),
            "avg_execution_time": float(agg["avg_time"]) if agg["avg_time"] is not None else 0.0,
            "last_experiment": last_exp,
            "algorithm_counts": {r["algorithm"]: r["cnt"] for r in algo_rows},
            "mode_stats": [
                {
                    "mode": r["execution_mode"],
                    "count": r["cnt"],
                    "avg_time": r["avg_time"],
                    "avg_speedup": r["avg_speedup"],
                }
                for r in mode_rows
            ],
            "recent_history": [dict(r) for r in reversed(recent_rows)],
        }
