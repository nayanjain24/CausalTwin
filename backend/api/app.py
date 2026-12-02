"""FastAPI service layer for CausalTwin.

Connects the interactive dashboard and external clients directly to the real
data generation, validation, causal graph, PC-Stable discovery, reference-SCM
intervention, Pearl 3-step counterfactual, and failure diagnosis modules.
"""

from __future__ import annotations

import io
import logging
import os
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from backend import __version__
from backend.api.schemas import (
    MAX_CSV_UPLOAD_ROWS,
    ColumnSpecSchema,
    CompareInterventionsRequest,
    CounterfactualRequest,
    DiscoveryRequest,
    GenerateDatasetRequest,
    InterventionRequest,
    RecommendationsRequest,
    UploadCsvRequest,
)
from backend.api.store import CausalTwinStore
from backend.api.v1 import build_v1_router
from backend.causal.counterfactual import run_counterfactual
from backend.causal.diagnosis import (
    DEFAULT_RECOMMENDATION_SCENARIOS,
    compute_row_structural_probabilities,
    diagnose_failure_drivers,
    diagnose_machine,
    recommend_interventions,
)
from backend.causal.discovery import (
    INDUSTRIAL_PHYSICAL_TIERS,
    CausalDiscoveryError,
    discover_causal_structure,
    evaluate_discovery_against_ground_truth,
)
from backend.experiments.demos import DEMO_SCENARIOS, run_demo_scenarios
from backend.causal.effects import (
    compare_interventions,
    compute_observational_conditional_failure_rate,
    estimate_intervention_effect,
)
from backend.causal.graph import CausalGraph, build_reference_causal_graph
from backend.causal.independence import IndependenceTestError
from backend.causal.intervention import (
    INTERVENABLE_VARIABLES,
    IndustrialSCM,
    InterventionError,
    validate_interventions,
)
from backend.causal.validation import (
    assess_observational_structure,
    check_ground_truth_consistency,
)
from backend.data.generator import generate_industrial_dataset
from backend.data.schema import (
    DATASET_SCHEMA,
    REQUIRED_COLUMNS,
    DatasetValidationError,
    validate_dataset,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
LOGGER = logging.getLogger(__name__)

DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:3000",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://localhost:5173",
)


def _get_allowed_origins() -> list[str]:
    """Return configured CORS origins from ``CAUSALTWIN_CORS_ORIGINS`` or local defaults."""
    raw = os.environ.get("CAUSALTWIN_CORS_ORIGINS", "").strip()
    if raw:
        origins = [item.strip() for item in raw.split(",") if item.strip()]
        if origins:
            return origins
    return list(DEFAULT_CORS_ORIGINS)


def _sanitize_filename(filename: str) -> str:
    """Return a safe basename restricted to [A-Za-z0-9._-] without path traversal."""
    base = Path(filename.replace("\\", "/")).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned[:128] if cleaned else "uploaded.csv"


@dataclass(frozen=True)
class SessionSnapshot:
    """Immutable point-in-time view of ``SessionState`` for thread-safe request handling."""

    df: pd.DataFrame | None
    source_label: str | None
    seed: int | None
    loaded_at: str | None
    last_discovery_at: str | None
    last_intervention_at: str | None
    last_counterfactual_at: str | None


@dataclass
class SessionState:
    """Thread-safe in-memory active dataset and analysis timestamps (single-worker mode)."""

    df: pd.DataFrame | None = None
    source_label: str | None = None
    seed: int | None = None
    loaded_at: str | None = None
    last_discovery_at: str | None = None
    last_intervention_at: str | None = None
    last_counterfactual_at: str | None = None
    extra_notes: dict[str, Any] = field(default_factory=dict)
    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False, compare=False)

    def snapshot(self) -> SessionSnapshot:
        """Capture an atomic, consistent point-in-time snapshot of session state."""
        with self._lock:
            return SessionSnapshot(
                df=self.df,
                source_label=self.source_label,
                seed=self.seed,
                loaded_at=self.loaded_at,
                last_discovery_at=self.last_discovery_at,
                last_intervention_at=self.last_intervention_at,
                last_counterfactual_at=self.last_counterfactual_at,
            )

    def set_dataset(
        self,
        df: pd.DataFrame,
        *,
        source_label: str,
        seed: int | None,
        loaded_at: str,
    ) -> SessionSnapshot:
        """Atomically replace the active dataset and its metadata."""
        with self._lock:
            self.df = df
            self.source_label = source_label
            self.seed = seed
            self.loaded_at = loaded_at
            return self.snapshot()

    def mark_timestamp(
        self,
        field_name: Literal["last_discovery_at", "last_intervention_at", "last_counterfactual_at"],
        timestamp: str,
    ) -> None:
        """Atomically update an analysis timestamp."""
        with self._lock:
            setattr(self, field_name, timestamp)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _dataset_summary(df: pd.DataFrame, source_label: str, loaded_at: str, seed: int | None) -> dict[str, Any]:
    probs = compute_row_structural_probabilities(df)
    high_risk_count = int(np.sum(probs >= 0.25))
    critical_count = int(np.sum(probs >= 0.35))
    elevated_count = int(np.sum((probs >= 0.15) & (probs < 0.35)))
    nominal_count = int(np.sum(probs < 0.15))

    return {
        "has_dataset": True,
        "source_label": source_label,
        "seed": seed,
        "loaded_at": loaded_at,
        "n_samples": int(len(df)),
        "failure_count": int(df["failure"].sum()),
        "failure_rate": float(df["failure"].mean()),
        "high_risk_count": high_risk_count,
        "health_tiers": {
            "nominal": nominal_count,
            "elevated": elevated_count,
            "critical": critical_count,
        },
        "sensor_means": {
            col: float(df[col].mean()) for col in REQUIRED_COLUMNS if col != "failure"
        },
        "sensor_stds": {
            col: float(df[col].std()) for col in REQUIRED_COLUMNS if col != "failure"
        },
    }


def _preview_rows(df: pd.DataFrame, *, offset: int = 0, limit: int = 50, only_failures: bool = False) -> dict[str, Any]:
    probs = compute_row_structural_probabilities(df)
    enriched = df.copy()
    enriched.insert(0, "row_index", np.arange(len(df), dtype=np.int64))
    enriched["estimated_risk_prob"] = probs

    if only_failures:
        enriched = enriched.loc[enriched["failure"] == 1]

    total = int(len(enriched))
    page = enriched.iloc[offset : offset + limit]
    records = [
        {
            k: (int(v) if k in ("row_index", "failure") else round(float(v), 4))
            for k, v in row.items()
        }
        for row in page.to_dict(orient="records")
    ]
    return {
        "total_rows": total,
        "offset": offset,
        "limit": limit,
        "rows": records,
    }


def _serialize_effect(eff: Any) -> dict[str, Any]:
    return {
        "scenario_name": eff.scenario_name,
        "model_source": eff.model_source,
        "interventions": eff.interventions,
        "n_samples": eff.n_samples,
        "seed": eff.seed,
        "baseline_failure_prob": eff.baseline_failure_prob,
        "interventional_failure_prob": eff.interventional_failure_prob,
        "baseline_expected_prob": eff.baseline_expected_prob,
        "interventional_expected_prob": eff.interventional_expected_prob,
        "ate": eff.ate,
        "risk_reduction_pct": eff.risk_reduction_pct,
        "baseline_ci": {
            "lower": eff.baseline_ci.lower,
            "upper": eff.baseline_ci.upper,
            "level": eff.baseline_ci.level,
            "method": eff.baseline_ci.method,
            "n_resamples": eff.baseline_ci.n_resamples,
        },
        "interventional_ci": {
            "lower": eff.interventional_ci.lower,
            "upper": eff.interventional_ci.upper,
            "level": eff.interventional_ci.level,
            "method": eff.interventional_ci.method,
            "n_resamples": eff.interventional_ci.n_resamples,
        },
        "ate_ci": {
            "lower": eff.ate_ci.lower,
            "upper": eff.ate_ci.upper,
            "level": eff.ate_ci.level,
            "method": eff.ate_ci.method,
            "n_resamples": eff.ate_ci.n_resamples,
        },
        "risk_reduction_ci": {
            "lower": eff.risk_reduction_ci.lower,
            "upper": eff.risk_reduction_ci.upper,
            "level": eff.risk_reduction_ci.level,
            "method": eff.risk_reduction_ci.method,
            "n_resamples": eff.risk_reduction_ci.n_resamples,
        },
        "affected_downstream": list(eff.affected_downstream),
        "unaffected_variables": list(eff.unaffected_variables),
        "downstream_mean_shifts": eff.downstream_mean_shifts,
        "unaffected_max_abs_diff": eff.unaffected_max_abs_diff,
        "assumptions": list(eff.assumptions),
        "limitations": list(eff.limitations),
    }


def _require_dataset(state: SessionState) -> pd.DataFrame:
    snap = state.snapshot()
    if snap.df is None:
        raise HTTPException(
            status_code=400,
            detail="No dataset loaded. Generate a synthetic dataset or upload a validated CSV in Data Analysis first.",
        )
    return snap.df


def create_app() -> FastAPI:
    """Create and configure the CausalTwin FastAPI application."""
    app = FastAPI(
        title="CausalTwin API",
        description="Industrial Causal Failure Analysis, Discovery, Intervention & Counterfactual API",
        version=__version__,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_get_allowed_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    state = SessionState()
    app.state.session = state
    store = CausalTwinStore()
    app.state.store = store
    app.include_router(build_v1_router(store))

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        snap = state.snapshot()
        return {
            "status": "ok",
            "service": "CausalTwin API",
            "version": __version__,
            "has_dataset": snap.df is not None,
            "dataset_rows": int(len(snap.df)) if snap.df is not None else 0,
            "source_label": snap.source_label,
            "loaded_at": snap.loaded_at,
            "last_discovery_at": snap.last_discovery_at,
            "last_intervention_at": snap.last_intervention_at,
            "last_counterfactual_at": snap.last_counterfactual_at,
        }

    @app.get("/api/schema")
    def get_schema() -> dict[str, Any]:
        columns = [
            ColumnSpecSchema(
                name=spec.name,
                unit=spec.unit,
                dtype_kind=spec.dtype_kind,
                min_value=spec.min_value,
                max_value=spec.max_value,
                description=spec.description,
                intervenable=(spec.name in INTERVENABLE_VARIABLES),
            ).model_dump()
            for spec in DATASET_SCHEMA
        ]
        return {
            "columns": columns,
            "required_columns": list(REQUIRED_COLUMNS),
            "intervenable_variables": list(INTERVENABLE_VARIABLES),
        }

    @app.get("/api/overview")
    def get_overview() -> dict[str, Any]:
        snap = state.snapshot()
        if snap.df is None:
            return {
                "has_dataset": False,
                "message": "No dataset loaded yet. Generate a synthetic fleet or upload a CSV dataset to begin analysis.",
                "analysis_status": {
                    "dataset_loaded": False,
                    "last_discovery_at": snap.last_discovery_at,
                    "last_intervention_at": snap.last_intervention_at,
                    "last_counterfactual_at": snap.last_counterfactual_at,
                },
            }

        summary = _dataset_summary(
            snap.df,
            snap.source_label or "active_dataset",
            snap.loaded_at or _utc_now(),
            snap.seed,
        )
        diag = diagnose_failure_drivers(snap.df, top_k_alerts=10)
        summary["high_risk_alerts"] = [
            {
                "row_index": a.row_index,
                "estimated_failure_prob": a.estimated_failure_prob,
                "observed_failure": a.observed_failure,
                "risk_tier": a.risk_tier,
                "primary_driver": a.primary_driver,
                "active_thresholds": list(a.active_thresholds),
                "temperature": a.temperature,
                "vibration": a.vibration,
                "lubrication_level": a.lubrication_level,
                "operating_pressure": a.operating_pressure,
                "maintenance_quality": a.maintenance_quality,
                "machine_age": a.machine_age,
            }
            for a in diag.high_risk_alerts
        ]
        summary["analysis_status"] = {
            "dataset_loaded": True,
            "source_label": snap.source_label,
            "loaded_at": snap.loaded_at,
            "last_discovery_at": snap.last_discovery_at,
            "last_intervention_at": snap.last_intervention_at,
            "last_counterfactual_at": snap.last_counterfactual_at,
        }
        return summary

    @app.post("/api/data/generate")
    def generate_data(req: GenerateDatasetRequest) -> dict[str, Any]:
        try:
            df = generate_industrial_dataset(
                n_samples=req.n_samples,
                seed=req.seed,
                failure_intercept=req.failure_intercept,
                validate=True,
            )
        except (ValueError, TypeError, DatasetValidationError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        now = _utc_now()
        source_label = f"Synthetic Industrial SCM (n={req.n_samples}, seed={req.seed})"
        state.set_dataset(df, source_label=source_label, seed=req.seed, loaded_at=now)

        return {
            "status": "validated",
            "summary": _dataset_summary(df, source_label, now, req.seed),
            "preview": _preview_rows(df, offset=0, limit=25),
        }

    @app.post("/api/data/upload")
    def upload_csv(req: UploadCsvRequest) -> dict[str, Any]:
        if "\x00" in req.csv_content:
            raise HTTPException(
                status_code=400,
                detail="Invalid CSV content: binary or NUL bytes are not supported.",
            )
        if not req.csv_content.strip():
            raise HTTPException(
                status_code=400,
                detail="Invalid CSV content: file is empty.",
            )

        try:
            df = pd.read_csv(io.StringIO(req.csv_content))
        except Exception as exc:
            LOGGER.warning("CSV upload parse error: %s", exc)
            raise HTTPException(
                status_code=400,
                detail="Failed to parse CSV: ensure the file is valid UTF-8 comma-separated text with a header row.",
            ) from exc

        if len(df) > MAX_CSV_UPLOAD_ROWS:
            raise HTTPException(
                status_code=400,
                detail=f"Dataset exceeds maximum supported row limit ({MAX_CSV_UPLOAD_ROWS:,} rows).",
            )

        # Reorder columns if all required columns are present in a different order
        if set(df.columns) == set(REQUIRED_COLUMNS):
            df = df[list(REQUIRED_COLUMNS)]

        try:
            validate_dataset(df)
        except DatasetValidationError as exc:
            raise HTTPException(status_code=400, detail=f"Dataset validation failed: {exc}") from exc

        safe_name = _sanitize_filename(req.filename)
        now = _utc_now()
        source_label = f"Uploaded CSV ({safe_name}, n={len(df)})"
        state.set_dataset(df, source_label=source_label, seed=None, loaded_at=now)

        return {
            "status": "validated",
            "summary": _dataset_summary(df, source_label, now, None),
            "preview": _preview_rows(df, offset=0, limit=25),
        }

    @app.get("/api/data/preview")
    def preview_data(
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=25, ge=1, le=200),
        only_failures: bool = Query(default=False),
    ) -> dict[str, Any]:
        df = _require_dataset(state)
        return _preview_rows(df, offset=offset, limit=limit, only_failures=only_failures)

    @app.get("/api/data/export")
    def export_data_csv() -> PlainTextResponse:
        df = _require_dataset(state)
        csv_text = df.to_csv(index=False)
        return PlainTextResponse(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="causaltwin_dataset.csv"'},
        )

    @app.get("/api/demos")
    def get_live_demos(
        n_samples: int = Query(default=2_000, ge=200, le=10_000),
        seed: int = Query(default=42),
    ) -> dict[str, Any]:
        scenarios = run_demo_scenarios(
            n_samples=n_samples,
            seed=seed,
            n_bootstrap=150,
            n_mc_samples=1_000,
        )
        return {
            "count": len(scenarios),
            "scenario_ids": [s["id"] for s in DEMO_SCENARIOS],
            "scenarios": scenarios,
        }

    @app.get("/api/graph/reference")
    def get_reference_graph() -> dict[str, Any]:
        graph: CausalGraph = build_reference_causal_graph()
        explanations = graph.explain_all()
        consistency_data = None
        snap = state.snapshot()
        if snap.df is not None:
            report = check_ground_truth_consistency(snap.df, graph)
            consistency_data = {
                "sample_size": report.sample_size,
                "all_roots_approximately_independent": report.all_roots_approximately_independent,
                "consistent_edges": sum(1 for c in report.edge_checks if c.status == "consistent"),
                "total_edges": len(report.edge_checks),
            }

        return {
            "name": graph.name,
            "provenance": graph.provenance,
            "is_dag": graph.is_dag(),
            "nodes": graph.nodes,
            "root_nodes": graph.get_root_nodes(),
            "sink_nodes": graph.get_sink_nodes(),
            "topological_order": graph.topological_order(),
            "edges": [
                {
                    "source": e.source,
                    "target": e.target,
                    "polarity": e.polarity,
                    "mechanism": e.mechanism,
                    "is_nonlinear": e.is_nonlinear,
                }
                for e in graph.edges
            ],
            "explanations": explanations,
            "consistency": consistency_data,
        }

    @app.post("/api/graph/discover")
    def run_discovery(req: DiscoveryRequest) -> dict[str, Any]:
        df = _require_dataset(state)
        try:
            tiers = INDUSTRIAL_PHYSICAL_TIERS if req.use_physical_tiers else None
            result = discover_causal_structure(
                df,
                alpha=req.alpha,
                test_name=req.test_name,
                max_cond_set_size=req.max_cond_set_size,
                tier_order=tiers,
            )
            ref_graph = build_reference_causal_graph()
            evaluation = evaluate_discovery_against_ground_truth(result, ref_graph)
            obs_screen = assess_observational_structure(df, alpha=req.alpha)
        except (CausalDiscoveryError, IndependenceTestError, DatasetValidationError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        state.mark_timestamp("last_discovery_at", _utc_now())
        uncertain_pairs = {(min(u, v), max(u, v)) for u, v in result.uncertain_edges}
        conflicted_pairs = {(min(u, v), max(u, v)) for u, v in result.conflicted_edges}

        return {
            "provenance": result.provenance,
            "variables": list(result.variables),
            "directed_edges": [
                {
                    "source": u,
                    "target": v,
                    "uncertain": (min(u, v), max(u, v)) in uncertain_pairs,
                    "max_p_value": result.edge_max_pvalues.get((min(u, v), max(u, v)), 0.0),
                }
                for u, v in result.directed_edges
            ],
            "undirected_edges": [
                {
                    "source": u,
                    "target": v,
                    "conflicted": (min(u, v), max(u, v)) in conflicted_pairs,
                    "uncertain": (min(u, v), max(u, v)) in uncertain_pairs,
                    "max_p_value": result.edge_max_pvalues.get((min(u, v), max(u, v)), 0.0),
                }
                for u, v in result.undirected_edges
            ],
            "uncertain_edges": [list(p) for p in result.uncertain_edges],
            "conflicted_edges": [list(p) for p in result.conflicted_edges],
            "metadata": {
                "algorithm": result.metadata.algorithm,
                "independence_test": result.metadata.independence_test,
                "alpha": result.metadata.alpha,
                "sample_size": result.metadata.sample_size,
                "n_independence_tests": result.metadata.n_independence_tests,
                "assumptions": list(result.metadata.assumptions),
                "limitations": list(result.metadata.limitations),
            },
            "evaluation_against_reference": {
                "true_skeleton_count": evaluation.true_skeleton_count,
                "discovered_skeleton_count": evaluation.discovered_skeleton_count,
                "skeleton_precision": evaluation.skeleton_precision,
                "skeleton_recall": evaluation.skeleton_recall,
                "skeleton_f1": evaluation.skeleton_f1,
                "orientation_accuracy": evaluation.orientation_accuracy,
                "orientation_recall": evaluation.orientation_recall,
                "correctly_oriented_edges": [list(e) for e in evaluation.correctly_oriented_edges],
                "reversed_edges": [list(e) for e in evaluation.reversed_edges],
                "unoriented_true_edges": [list(e) for e in evaluation.unoriented_true_edges],
                "false_positive_edges": [list(e) for e in evaluation.false_positive_edges],
                "missed_edges": [list(e) for e in evaluation.missed_edges],
            },
            "observational_screening_disclaimer": obs_screen.disclaimer,
        }

    @app.get("/api/diagnosis")
    def get_diagnosis(top_k: int = Query(default=15, ge=1, le=50)) -> dict[str, Any]:
        df = _require_dataset(state)
        report = diagnose_failure_drivers(df, top_k_alerts=top_k)
        return {
            "sample_size": report.sample_size,
            "failure_count": report.failure_count,
            "failure_rate": report.failure_rate,
            "high_risk_count": report.high_risk_count,
            "methodology_note": report.methodology_note,
            "drivers": [
                {
                    "variable": d.variable,
                    "spearman_corr_with_failure": d.spearman_corr_with_failure,
                    "spearman_p_value": d.spearman_p_value,
                    "partial_corr_with_failure": d.partial_corr_with_failure,
                    "partial_p_value": d.partial_p_value,
                    "is_direct_causal_parent": d.is_direct_causal_parent,
                    "is_indirect_causal_ancestor": d.is_indirect_causal_ancestor,
                    "causal_role": d.causal_role,
                    "expected_polarity": d.expected_polarity,
                    "mechanism_summary": d.mechanism_summary,
                    "observational_caveat": d.observational_caveat,
                }
                for d in report.drivers
            ],
            "high_risk_alerts": [
                {
                    "row_index": a.row_index,
                    "estimated_failure_prob": a.estimated_failure_prob,
                    "observed_failure": a.observed_failure,
                    "risk_tier": a.risk_tier,
                    "primary_driver": a.primary_driver,
                    "active_thresholds": list(a.active_thresholds),
                    "temperature": a.temperature,
                    "vibration": a.vibration,
                    "lubrication_level": a.lubrication_level,
                    "operating_pressure": a.operating_pressure,
                    "maintenance_quality": a.maintenance_quality,
                    "machine_age": a.machine_age,
                }
                for a in report.high_risk_alerts
            ],
        }

    @app.get("/api/diagnosis/machine/{row_index}")
    def get_machine_diagnosis(row_index: int) -> dict[str, Any]:
        df = _require_dataset(state)
        if row_index < 0 or row_index >= len(df):
            raise HTTPException(
                status_code=404,
                detail=f"Machine row_index {row_index} out of range [0, {len(df) - 1}].",
            )
        row = df.iloc[row_index]
        obs = {col: float(row[col]) for col in REQUIRED_COLUMNS}
        diag = diagnose_machine(obs, row_index=row_index)
        return {
            "row_index": diag.row_index,
            "model_source": diag.model_source,
            "observation": obs,
            "observed_failure": diag.observed_failure,
            "estimated_failure_prob": diag.estimated_failure_prob,
            "risk_tier": diag.risk_tier,
            "logit_contributions": diag.logit_contributions,
            "active_thresholds": list(diag.active_thresholds),
            "primary_driver": diag.primary_driver,
            "explanation": diag.explanation,
            "uncertainty_note": diag.uncertainty_note,
        }

    @app.post("/api/interventions/simulate")
    def simulate_intervention(req: InterventionRequest) -> dict[str, Any]:
        try:
            validated = validate_interventions(req.interventions)
            effect = estimate_intervention_effect(
                validated,
                n_samples=req.n_samples,
                seed=req.seed,
                n_bootstrap=req.n_bootstrap,
                ci_level=req.ci_level,
                scenario_name=req.scenario_name,
            )
            scm = IndustrialSCM()
            mutilated = scm.build_mutilated_graph(set(validated.keys()))
        except InterventionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        # Optional observational contrast for single-variable interventions if dataset is loaded
        observational_contrast = None
        snap = state.snapshot()
        if snap.df is not None and len(validated) == 1:
            var, val = next(iter(validated.items()))
            spec_range = next(s.max_value - s.min_value for s in DATASET_SCHEMA if s.name == var)
            tol = max(spec_range * 0.04, 0.05)
            try:
                obs_rate, obs_n = compute_observational_conditional_failure_rate(
                    snap.df, var, val, tol
                )
                observational_contrast = {
                    "variable": var,
                    "target_value": val,
                    "tolerance": round(tol, 3),
                    "observational_failure_rate": obs_rate,
                    "matching_rows": obs_n,
                    "note": (
                        "Observational conditioning P(F=1 | X ≈ x) reflects natural confounding "
                        "and is NOT equivalent to interventional P(F=1 | do(X = x))."
                    ),
                }
            except InterventionError:
                observational_contrast = None

        state.mark_timestamp("last_intervention_at", _utc_now())
        payload = _serialize_effect(effect)
        payload["mutilated_edges"] = [[e.source, e.target] for e in mutilated.edges]
        payload["observational_contrast"] = observational_contrast
        return payload

    @app.post("/api/interventions/compare")
    def compare_intervention_scenarios(req: CompareInterventionsRequest) -> dict[str, Any]:
        scenarios = (
            DEFAULT_RECOMMENDATION_SCENARIOS
            if req.scenarios is None
            else req.scenarios
        )
        try:
            comp = compare_interventions(
                scenarios,
                n_samples=req.n_samples,
                seed=req.seed,
                n_bootstrap=req.n_bootstrap,
            )
        except InterventionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        state.mark_timestamp("last_intervention_at", _utc_now())
        return {
            "n_samples": comp.n_samples,
            "seed": comp.seed,
            "baseline_failure_prob": comp.baseline_failure_prob,
            "effects": [_serialize_effect(e) for e in comp.effects],
        }

    @app.post("/api/counterfactual")
    def compute_counterfactual(req: CounterfactualRequest) -> dict[str, Any]:
        if req.observation is not None:
            obs = req.observation
            row_idx = req.row_index
        elif req.row_index is not None:
            df = _require_dataset(state)
            if req.row_index < 0 or req.row_index >= len(df):
                raise HTTPException(
                    status_code=404,
                    detail=f"Machine row_index {req.row_index} out of range [0, {len(df) - 1}].",
                )
            row = df.iloc[req.row_index]
            obs = {col: float(row[col]) for col in REQUIRED_COLUMNS}
            row_idx = req.row_index
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide either row_index (from active dataset) or an explicit observation payload.",
            )

        try:
            cf = run_counterfactual(
                obs,
                req.interventions,
                n_mc_samples=req.n_mc_samples,
                seed=req.seed,
            )
        except InterventionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        state.mark_timestamp("last_counterfactual_at", _utc_now())
        return {
            "row_index": row_idx,
            "model_source": cf.model_source,
            "factual": cf.factual,
            "counterfactual": cf.counterfactual,
            "sensor_deltas": cf.sensor_deltas,
            "interventions": cf.interventions,
            "affected_downstream": list(cf.affected_downstream),
            "unaffected_variables": list(cf.unaffected_variables),
            "factual_failure": cf.factual_failure,
            "factual_structural_prob": cf.factual_structural_prob,
            "counterfactual_failure_prob": cf.counterfactual_failure_prob,
            "counterfactual_prob_ci_lower": cf.counterfactual_prob_ci_lower,
            "counterfactual_prob_ci_upper": cf.counterfactual_prob_ci_upper,
            "probability_change": cf.probability_change,
            "abducted_noise": {
                "lub_noise": cf.abducted_noise.lub_noise,
                "vib_noise": cf.abducted_noise.vib_noise,
                "temp_noise": cf.abducted_noise.temp_noise,
                "factual_structural_failure_prob": cf.abducted_noise.factual_structural_failure_prob,
                "boundary_censored_variables": list(cf.abducted_noise.boundary_censored_variables),
                "posterior_acceptance_rate": cf.abducted_noise.posterior_acceptance_rate,
            },
            "n_mc_samples": cf.n_mc_samples,
            "assumptions": list(cf.assumptions),
            "limitations": list(cf.limitations),
        }

    @app.post("/api/recommendations")
    def get_recommendations(req: RecommendationsRequest) -> dict[str, Any]:
        try:
            comp, ranked = recommend_interventions(
                n_samples=req.n_samples,
                seed=req.seed,
                n_bootstrap=req.n_bootstrap,
            )
        except InterventionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return {
            "model_source": "reference_scm",
            "n_samples": comp.n_samples,
            "seed": comp.seed,
            "baseline_failure_prob": comp.baseline_failure_prob,
            "caveat": (
                "Rankings reflect idealized do(X = x) simulations under the documented synthetic "
                "reference SCM. They do not account for implementation cost, downtime, or "
                "structural model misspecification and should not be treated as established field facts."
            ),
            "recommendations": [
                {
                    "rank": r.rank,
                    "scenario_name": r.scenario_name,
                    "interventions": r.interventions,
                    "baseline_failure_prob": r.baseline_failure_prob,
                    "interventional_failure_prob": r.interventional_failure_prob,
                    "ate": r.ate,
                    "ate_ci_lower": r.ate_ci_lower,
                    "ate_ci_upper": r.ate_ci_upper,
                    "risk_reduction_pct": r.risk_reduction_pct,
                    "rr_ci_lower": r.rr_ci_lower,
                    "rr_ci_upper": r.rr_ci_upper,
                    "affected_downstream": list(r.affected_downstream),
                    "rationale": r.rationale,
                    "operational_limitation": r.operational_limitation,
                }
                for r in ranked
            ],
        }

    # Serve dashboard static files when present (mounted last so /api/* takes precedence)
    if DASHBOARD_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(DASHBOARD_DIR), html=True), name="dashboard")

    return app


app = create_app()
