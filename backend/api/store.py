"""SQLite persistence store for CausalTwin datasets, investigations, interventions, and causal models."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = PROJECT_ROOT / "backend" / "storage" / "causaltwin.db"


class CausalTwinStore:
    """Thread-safe SQLite store for persisted CausalTwin Studio records."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        raw = db_path or os.environ.get("CAUSALTWIN_DB_PATH") or DEFAULT_DB_PATH
        self.db_path = str(raw)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS datasets (
                    dataset_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    n_rows INTEGER NOT NULL,
                    failure_count INTEGER NOT NULL,
                    failure_rate REAL NOT NULL,
                    columns_json TEXT NOT NULL,
                    quality_json TEXT NOT NULL,
                    column_mapping_json TEXT NOT NULL,
                    csv_data TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS analyses (
                    analysis_id TEXT PRIMARY KEY,
                    dataset_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    parameters_json TEXT NOT NULL,
                    graph_json TEXT NOT NULL,
                    diagnosis_json TEXT NOT NULL,
                    recommendations_json TEXT NOT NULL,
                    report_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS intervention_runs (
                    run_id TEXT PRIMARY KEY,
                    analysis_id TEXT NOT NULL,
                    scenario_name TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS counterfactual_runs (
                    run_id TEXT PRIMARY KEY,
                    analysis_id TEXT NOT NULL,
                    row_index INTEGER,
                    payload_json TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS causal_models (
                    model_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    nodes_json TEXT NOT NULL,
                    edges_json TEXT NOT NULL,
                    assumptions_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            self._conn.commit()

    def save_dataset(
        self,
        *,
        dataset_id: str,
        name: str,
        source_type: str,
        n_rows: int,
        failure_count: int,
        failure_rate: float,
        columns: list[str],
        quality: dict[str, Any],
        column_mapping: dict[str, str],
        csv_data: str,
        created_at: str,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO datasets (
                    dataset_id, name, source_type, n_rows, failure_count, failure_rate,
                    columns_json, quality_json, column_mapping_json, csv_data, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_id,
                    name,
                    source_type,
                    n_rows,
                    failure_count,
                    failure_rate,
                    json.dumps(columns),
                    json.dumps(quality),
                    json.dumps(column_mapping),
                    csv_data,
                    created_at,
                ),
            )
            self._conn.commit()

    def list_datasets(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT dataset_id, name, source_type, n_rows, failure_count, failure_rate,
                       columns_json, quality_json, column_mapping_json, created_at
                FROM datasets ORDER BY created_at DESC
                """
            ).fetchall()
            return [
                {
                    "dataset_id": r["dataset_id"],
                    "name": r["name"],
                    "source_type": r["source_type"],
                    "n_rows": r["n_rows"],
                    "failure_count": r["failure_count"],
                    "failure_rate": r["failure_rate"],
                    "columns": json.loads(r["columns_json"]),
                    "quality": json.loads(r["quality_json"]),
                    "column_mapping": json.loads(r["column_mapping_json"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def get_dataset(self, dataset_id: str) -> dict[str, Any] | None:
        with self._lock:
            r = self._conn.execute(
                "SELECT * FROM datasets WHERE dataset_id = ?", (dataset_id,)
            ).fetchone()
            if r is None:
                return None
            return {
                "dataset_id": r["dataset_id"],
                "name": r["name"],
                "source_type": r["source_type"],
                "n_rows": r["n_rows"],
                "failure_count": r["failure_count"],
                "failure_rate": r["failure_rate"],
                "columns": json.loads(r["columns_json"]),
                "quality": json.loads(r["quality_json"]),
                "column_mapping": json.loads(r["column_mapping_json"]),
                "csv_data": r["csv_data"],
                "created_at": r["created_at"],
            }

    def save_analysis(
        self,
        *,
        analysis_id: str,
        dataset_id: str,
        title: str,
        status: str,
        parameters: dict[str, Any],
        graph: dict[str, Any],
        diagnosis: dict[str, Any],
        recommendations: dict[str, Any],
        report: dict[str, Any],
        created_at: str,
        updated_at: str,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO analyses (
                    analysis_id, dataset_id, title, status, parameters_json, graph_json,
                    diagnosis_json, recommendations_json, report_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    analysis_id,
                    dataset_id,
                    title,
                    status,
                    json.dumps(parameters),
                    json.dumps(graph),
                    json.dumps(diagnosis),
                    json.dumps(recommendations),
                    json.dumps(report),
                    created_at,
                    updated_at,
                ),
            )
            self._conn.commit()

    def list_analyses(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT analysis_id, dataset_id, title, status, parameters_json, created_at, updated_at
                FROM analyses ORDER BY created_at DESC
                """
            ).fetchall()
            return [
                {
                    "analysis_id": r["analysis_id"],
                    "dataset_id": r["dataset_id"],
                    "title": r["title"],
                    "status": r["status"],
                    "parameters": json.loads(r["parameters_json"]),
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

    def get_analysis(self, analysis_id: str) -> dict[str, Any] | None:
        with self._lock:
            r = self._conn.execute(
                "SELECT * FROM analyses WHERE analysis_id = ?", (analysis_id,)
            ).fetchone()
            if r is None:
                return None
            return {
                "analysis_id": r["analysis_id"],
                "dataset_id": r["dataset_id"],
                "title": r["title"],
                "status": r["status"],
                "parameters": json.loads(r["parameters_json"]),
                "graph": json.loads(r["graph_json"]),
                "diagnosis": json.loads(r["diagnosis_json"]),
                "recommendations": json.loads(r["recommendations_json"]),
                "report": json.loads(r["report_json"]),
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }

    def save_intervention_run(
        self,
        *,
        run_id: str,
        analysis_id: str,
        scenario_name: str,
        payload: dict[str, Any],
        result: dict[str, Any],
        created_at: str,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO intervention_runs (run_id, analysis_id, scenario_name, payload_json, result_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (run_id, analysis_id, scenario_name, json.dumps(payload), json.dumps(result), created_at),
            )
            self._conn.commit()

    def list_intervention_runs(self, analysis_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM intervention_runs WHERE analysis_id = ? ORDER BY created_at DESC",
                (analysis_id,),
            ).fetchall()
            return [
                {
                    "run_id": r["run_id"],
                    "analysis_id": r["analysis_id"],
                    "scenario_name": r["scenario_name"],
                    "payload": json.loads(r["payload_json"]),
                    "result": json.loads(r["result_json"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def save_counterfactual_run(
        self,
        *,
        run_id: str,
        analysis_id: str,
        row_index: int | None,
        payload: dict[str, Any],
        result: dict[str, Any],
        created_at: str,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO counterfactual_runs (run_id, analysis_id, row_index, payload_json, result_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (run_id, analysis_id, row_index, json.dumps(payload), json.dumps(result), created_at),
            )
            self._conn.commit()

    def list_counterfactual_runs(self, analysis_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM counterfactual_runs WHERE analysis_id = ? ORDER BY created_at DESC",
                (analysis_id,),
            ).fetchall()
            return [
                {
                    "run_id": r["run_id"],
                    "analysis_id": r["analysis_id"],
                    "row_index": r["row_index"],
                    "payload": json.loads(r["payload_json"]),
                    "result": json.loads(r["result_json"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def save_causal_model(
        self,
        *,
        model_id: str,
        name: str,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        assumptions: list[str],
        created_at: str,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO causal_models (model_id, name, nodes_json, edges_json, assumptions_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (model_id, name, json.dumps(nodes), json.dumps(edges), json.dumps(assumptions), created_at),
            )
            self._conn.commit()

    def list_causal_models(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM causal_models ORDER BY created_at DESC"
            ).fetchall()
            return [
                {
                    "model_id": r["model_id"],
                    "name": r["name"],
                    "nodes": json.loads(r["nodes_json"]),
                    "edges": json.loads(r["edges_json"]),
                    "assumptions": json.loads(r["assumptions_json"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def counts(self) -> dict[str, int]:
        with self._lock:
            ds = self._conn.execute("SELECT COUNT(*) FROM datasets").fetchone()[0]
            an = self._conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
            iv = self._conn.execute("SELECT COUNT(*) FROM intervention_runs").fetchone()[0]
            cf = self._conn.execute("SELECT COUNT(*) FROM counterfactual_runs").fetchone()[0]
            md = self._conn.execute("SELECT COUNT(*) FROM causal_models").fetchone()[0]
            return {
                "datasets": int(ds),
                "analyses": int(an),
                "interventions": int(iv),
                "counterfactuals": int(cf),
                "causal_models": int(md),
            }
