"""Versioned /api/v1/* FastAPI adapter router for CausalTwin Studio & Public Website.

Adapts the verified CausalTwin scientific modules (backend/data, backend/causal)
with persistent SQLite storage (CausalTwinStore) without duplicating scientific logic
or altering the existing /api/* contract.
"""

from __future__ import annotations

import io
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend import __version__
from backend.api.schemas import MAX_CSV_UPLOAD_CHARS, MAX_CSV_UPLOAD_ROWS
from backend.api.store import CausalTwinStore
from backend.causal.counterfactual import run_counterfactual
from backend.causal.diagnosis import (
    compute_row_structural_probabilities,
    diagnose_failure_drivers,
    recommend_interventions,
)
from backend.causal.discovery import (
    INDUSTRIAL_PHYSICAL_TIERS,
    CausalDiscoveryError,
    discover_causal_structure,
    evaluate_discovery_against_ground_truth,
)
from backend.causal.effects import (
    compare_interventions,
    compute_observational_conditional_failure_rate,
    estimate_intervention_effect,
)
from backend.causal.graph import build_reference_causal_graph
from backend.causal.independence import IndependenceTestError
from backend.causal.intervention import InterventionError, validate_interventions
from backend.causal.validation import assess_observational_structure, check_ground_truth_consistency
from backend.data.generator import generate_industrial_dataset
from backend.data.schema import (
    DATASET_SCHEMA,
    DEFAULT_FAILURE_INTERCEPT,
    DEFAULT_SEED,
    REQUIRED_COLUMNS,
    DatasetValidationError,
    validate_dataset,
)

LOGGER = logging.getLogger(__name__)

# Common aliases allowing users to upload datasets with alternative column names
COLUMN_ALIASES: dict[str, str] = {
    "pressure": "operating_pressure",
    "lubrication": "lubrication_level",
    "maintenance_status": "maintenance_quality",
    "maintenance": "maintenance_quality",
    "age": "machine_age",
    "temp": "temperature",
    "vib": "vibration",
}


class ValidateCsvV1Request(BaseModel):
    csv_content: str = Field(..., min_length=1, max_length=MAX_CSV_UPLOAD_CHARS)
    filename: str = Field(default="uploaded.csv", min_length=1, max_length=128)
    column_mapping: dict[str, str] = Field(default_factory=dict)


class CreateDatasetV1Request(BaseModel):
    mode: Literal["synthetic", "csv"] = "synthetic"
    name: str = Field(default="Industrial Fleet Dataset", min_length=1, max_length=120)
    # Synthetic options
    n_samples: int = Field(default=5_000, ge=30, le=50_000)
    seed: int = Field(default=DEFAULT_SEED)
    failure_intercept: float = Field(default=DEFAULT_FAILURE_INTERCEPT, ge=-10.0, le=10.0)
    # CSV options
    csv_content: str | None = Field(default=None, max_length=MAX_CSV_UPLOAD_CHARS)
    column_mapping: dict[str, str] = Field(default_factory=dict)


class CreateAnalysisV1Request(BaseModel):
    dataset_id: str = Field(..., min_length=1)
    title: str = Field(default="Root-Cause Failure Investigation", min_length=1, max_length=160)
    alpha: float = Field(default=0.01, gt=0.0, lt=1.0)
    test_name: Literal["spearman_fisher_z", "pearson_fisher_z"] = "spearman_fisher_z"
    use_physical_tiers: bool = Field(default=False)
    seed: int = Field(default=DEFAULT_SEED)


class RunInterventionV1Request(BaseModel):
    interventions: dict[str, float] = Field(..., min_length=1)
    scenario_name: str = Field(default="Custom Intervention", min_length=1, max_length=120)
    n_samples: int = Field(default=5_000, ge=200, le=25_000)
    n_bootstrap: int = Field(default=300, ge=50, le=2_000)
    seed: int = Field(default=DEFAULT_SEED)


class RunCounterfactualV1Request(BaseModel):
    row_index: int | None = Field(default=None, ge=0)
    observation: dict[str, float] | None = None
    interventions: dict[str, float] = Field(..., min_length=1)
    n_mc_samples: int = Field(default=2_000, ge=200, le=10_000)
    seed: int = Field(default=DEFAULT_SEED)


class SaveCausalModelV1Request(BaseModel):
    model_id: str | None = None
    name: str = Field(..., min_length=1, max_length=120)
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    assumptions: list[str] = Field(default_factory=list)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _apply_column_mapping(df: pd.DataFrame, user_mapping: dict[str, str]) -> tuple[pd.DataFrame, dict[str, str]]:
    """Apply explicit user column mapping plus safe alias mapping to canonical schema columns."""
    applied: dict[str, str] = {}
    rename_map: dict[str, str] = {}
    for src, dst in user_mapping.items():
        if src in df.columns and dst in REQUIRED_COLUMNS:
            rename_map[src] = dst
            applied[src] = dst
    for col in df.columns:
        if col not in rename_map and col not in REQUIRED_COLUMNS and col.lower() in COLUMN_ALIASES:
            target = COLUMN_ALIASES[col.lower()]
            if target not in df.columns and target not in rename_map.values():
                rename_map[col] = target
                applied[col] = target
    mapped = df.rename(columns=rename_map) if rename_map else df.copy()
    return mapped, applied


def _analyze_csv_quality(raw_df: pd.DataFrame, mapped_df: pd.DataFrame, applied_mapping: dict[str, str]) -> dict[str, Any]:
    """Produce comprehensive data-quality diagnostics for Dataset Management UI."""
    missing_by_col = {col: int(raw_df[col].isna().sum()) for col in raw_df.columns}
    dtypes_by_col = {col: str(raw_df[col].dtype) for col in raw_df.columns}
    duplicate_rows = int(raw_df.duplicated().sum())
    optional_cols = [c for c in raw_df.columns if c not in REQUIRED_COLUMNS and c not in applied_mapping]

    has_timestamp = any(c.lower() in ("timestamp", "time", "datetime", "date") for c in raw_df.columns)
    timestamp_valid = None
    if has_timestamp:
        ts_col = next(c for c in raw_df.columns if c.lower() in ("timestamp", "time", "datetime", "date"))
        parsed = pd.to_datetime(raw_df[ts_col], errors="coerce")
        timestamp_valid = bool(parsed.notna().all())

    canonical_present = [c for c in REQUIRED_COLUMNS if c in mapped_df.columns]
    canonical_missing = [c for c in REQUIRED_COLUMNS if c not in mapped_df.columns]

    valid = False
    validation_errors: list[str] = []
    if canonical_missing:
        validation_errors.append(
            f"Missing required causal schema columns: {', '.join(canonical_missing)}. Map existing columns or include them in the CSV."
        )
    else:
        try:
            validate_dataset(mapped_df[list(REQUIRED_COLUMNS)])
            valid = True
        except DatasetValidationError as exc:
            validation_errors.append(str(exc))

    failure_summary = None
    if "failure" in mapped_df.columns and pd.api.types.is_numeric_dtype(mapped_df["failure"]):
        valid_f = mapped_df["failure"].dropna()
        failure_summary = {
            "count": int((valid_f == 1).sum()),
            "rate": float((valid_f == 1).mean()) if len(valid_f) > 0 else 0.0,
            "unique_values": sorted({float(v) for v in valid_f.unique()[:10]}),
        }

    return {
        "valid": valid,
        "n_rows": int(len(raw_df)),
        "n_columns": int(len(raw_df.columns)),
        "detected_columns": list(raw_df.columns),
        "applied_mapping": applied_mapping,
        "required_present": canonical_present,
        "required_missing": canonical_missing,
        "optional_columns": optional_cols,
        "missing_values": missing_by_col,
        "total_missing": int(sum(missing_by_col.values())),
        "duplicate_rows": duplicate_rows,
        "dtypes": dtypes_by_col,
        "has_timestamp": has_timestamp,
        "timestamp_valid": timestamp_valid,
        "failure_summary": failure_summary,
        "errors": validation_errors,
    }


def _dataset_preview_records(df: pd.DataFrame, limit: int = 25) -> list[dict[str, Any]]:
    probs = compute_row_structural_probabilities(df)
    sub = df.iloc[:limit].copy()
    sub.insert(0, "row_index", np.arange(len(sub), dtype=np.int64))
    sub["estimated_risk_prob"] = probs[:limit]
    return [
        {k: (int(v) if k in ("row_index", "failure") else round(float(v), 4)) for k, v in r.items()}
        for r in sub.to_dict(orient="records")
    ]


def build_v1_router(store: CausalTwinStore) -> APIRouter:
    """Build the /api/v1/* router backed by SQLite persistence and verified causal engines."""
    router = APIRouter()

    @router.get("/health")
    def root_health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "CausalTwin API",
            "version": __version__,
            "store_counts": store.counts(),
        }

    @router.post("/api/v1/datasets/validate")
    def validate_dataset_v1(req: ValidateCsvV1Request) -> dict[str, Any]:
        if "\x00" in req.csv_content:
            raise HTTPException(status_code=400, detail="Invalid CSV content: binary or NUL bytes detected.")
        if not req.csv_content.strip():
            raise HTTPException(status_code=400, detail="Invalid CSV content: file is empty.")

        try:
            raw_df = pd.read_csv(io.StringIO(req.csv_content))
        except Exception as exc:
            LOGGER.warning("v1 CSV validate parse error: %s", exc)
            raise HTTPException(
                status_code=400,
                detail="Failed to parse CSV: ensure valid UTF-8 comma-separated text with a header row.",
            ) from exc

        if len(raw_df) > MAX_CSV_UPLOAD_ROWS:
            raise HTTPException(
                status_code=400,
                detail=f"CSV exceeds maximum supported row limit ({MAX_CSV_UPLOAD_ROWS:,} rows).",
            )

        mapped_df, applied = _apply_column_mapping(raw_df, req.column_mapping)
        quality = _analyze_csv_quality(raw_df, mapped_df, applied)
        preview = (
            raw_df.head(10).replace({np.nan: None}).to_dict(orient="records")
            if not raw_df.empty
            else []
        )
        return {
            "filename": req.filename,
            "quality": quality,
            "preview": preview,
            "required_schema": [
                {
                    "name": s.name,
                    "unit": s.unit,
                    "dtype_kind": s.dtype_kind,
                    "min_value": s.min_value,
                    "max_value": s.max_value,
                    "description": s.description,
                }
                for s in DATASET_SCHEMA
            ],
        }

    @router.post("/api/v1/datasets")
    def create_dataset_v1(req: CreateDatasetV1Request) -> dict[str, Any]:
        if req.mode == "synthetic":
            df = generate_industrial_dataset(
                n_samples=req.n_samples,
                seed=req.seed,
                failure_intercept=req.failure_intercept,
                validate=True,
            )
            quality = _analyze_csv_quality(df, df, {})
            applied_mapping: dict[str, str] = {}
            source_type = f"synthetic (seed={req.seed})"
        else:
            if not req.csv_content or not req.csv_content.strip():
                raise HTTPException(status_code=400, detail="csv_content is required when mode='csv'.")
            if "\x00" in req.csv_content:
                raise HTTPException(status_code=400, detail="Invalid CSV content: binary or NUL bytes detected.")
            try:
                raw_df = pd.read_csv(io.StringIO(req.csv_content))
            except Exception as exc:
                LOGGER.warning("v1 CSV create parse error: %s", exc)
                raise HTTPException(
                    status_code=400,
                    detail="Failed to parse CSV: ensure valid UTF-8 comma-separated text with a header row.",
                ) from exc
            if len(raw_df) > MAX_CSV_UPLOAD_ROWS:
                raise HTTPException(
                    status_code=400,
                    detail=f"CSV exceeds maximum supported row limit ({MAX_CSV_UPLOAD_ROWS:,} rows).",
                )
            mapped_df, applied_mapping = _apply_column_mapping(raw_df, req.column_mapping)
            quality = _analyze_csv_quality(raw_df, mapped_df, applied_mapping)
            if not quality["valid"]:
                raise HTTPException(status_code=400, detail="; ".join(quality["errors"]))
            df = mapped_df[list(REQUIRED_COLUMNS)].copy()
            source_type = "csv_upload"

        dataset_id = f"ds_{uuid.uuid4().hex[:10]}"
        now = _utc_now()
        store.save_dataset(
            dataset_id=dataset_id,
            name=req.name,
            source_type=source_type,
            n_rows=int(len(df)),
            failure_count=int(df["failure"].sum()),
            failure_rate=float(df["failure"].mean()),
            columns=list(df.columns),
            quality=quality,
            column_mapping=applied_mapping,
            csv_data=df.to_csv(index=False),
            created_at=now,
        )

        return {
            "dataset_id": dataset_id,
            "name": req.name,
            "source_type": source_type,
            "n_rows": int(len(df)),
            "failure_count": int(df["failure"].sum()),
            "failure_rate": float(df["failure"].mean()),
            "quality": quality,
            "preview": _dataset_preview_records(df, limit=25),
            "created_at": now,
        }

    @router.get("/api/v1/datasets")
    def list_datasets_v1() -> dict[str, Any]:
        items = store.list_datasets()
        return {"count": len(items), "datasets": items}

    @router.get("/api/v1/datasets/{dataset_id}")
    def get_dataset_v1(dataset_id: str, limit: int = Query(default=25, ge=1, le=200)) -> dict[str, Any]:
        rec = store.get_dataset(dataset_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")
        df = pd.read_csv(io.StringIO(rec["csv_data"]))
        probs = compute_row_structural_probabilities(df)
        sensor_stats = {
            col: {
                "mean": round(float(df[col].mean()), 4),
                "std": round(float(df[col].std()), 4),
                "min": round(float(df[col].min()), 4),
                "max": round(float(df[col].max()), 4),
            }
            for col in REQUIRED_COLUMNS
            if col != "failure"
        }
        return {
            "dataset_id": rec["dataset_id"],
            "name": rec["name"],
            "source_type": rec["source_type"],
            "n_rows": rec["n_rows"],
            "failure_count": rec["failure_count"],
            "failure_rate": rec["failure_rate"],
            "columns": rec["columns"],
            "quality": rec["quality"],
            "column_mapping": rec["column_mapping"],
            "sensor_stats": sensor_stats,
            "health_tiers": {
                "nominal": int(np.sum(probs < 0.15)),
                "elevated": int(np.sum((probs >= 0.15) & (probs < 0.35))),
                "critical": int(np.sum(probs >= 0.35)),
            },
            "preview": _dataset_preview_records(df, limit=limit),
            "created_at": rec["created_at"],
        }

    @router.post("/api/v1/analyses")
    def create_analysis_v1(req: CreateAnalysisV1Request) -> dict[str, Any]:
        rec = store.get_dataset(req.dataset_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Dataset '{req.dataset_id}' not found.")
        df = pd.read_csv(io.StringIO(rec["csv_data"]))

        try:
            tiers = INDUSTRIAL_PHYSICAL_TIERS if req.use_physical_tiers else None
            disc = discover_causal_structure(
                df,
                alpha=req.alpha,
                test_name=req.test_name,
                tier_order=tiers,
            )
            ref_graph = build_reference_causal_graph()
            ev = evaluate_discovery_against_ground_truth(disc, ref_graph)
            obs_screen = assess_observational_structure(df, alpha=req.alpha)
            consistency = check_ground_truth_consistency(df, ref_graph)
            diag = diagnose_failure_drivers(df, top_k_alerts=15)
            comp, ranked = recommend_interventions(
                n_samples=min(len(df), 5_000),
                seed=req.seed,
                n_bootstrap=200,
            )
        except (CausalDiscoveryError, IndependenceTestError, DatasetValidationError, InterventionError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        analysis_id = f"an_{uuid.uuid4().hex[:10]}"
        now = _utc_now()
        uncertain_pairs = {(min(u, v), max(u, v)) for u, v in disc.uncertain_edges}
        conflicted_pairs = {(min(u, v), max(u, v)) for u, v in disc.conflicted_edges}

        graph_payload = {
            "reference": {
                "provenance": ref_graph.provenance,
                "nodes": ref_graph.nodes,
                "edges": [
                    {
                        "source": e.source,
                        "target": e.target,
                        "polarity": e.polarity,
                        "mechanism": e.mechanism,
                        "is_nonlinear": e.is_nonlinear,
                    }
                    for e in ref_graph.edges
                ],
                "explanations": ref_graph.explain_all(),
            },
            "discovered": {
                "provenance": disc.provenance,
                "algorithm": disc.metadata.algorithm,
                "directed_edges": [
                    {
                        "source": u,
                        "target": v,
                        "uncertain": (min(u, v), max(u, v)) in uncertain_pairs,
                        "max_p_value": disc.edge_max_pvalues.get((min(u, v), max(u, v)), 0.0),
                    }
                    for u, v in disc.directed_edges
                ],
                "undirected_edges": [
                    {
                        "source": u,
                        "target": v,
                        "conflicted": (min(u, v), max(u, v)) in conflicted_pairs,
                        "uncertain": (min(u, v), max(u, v)) in uncertain_pairs,
                    }
                    for u, v in disc.undirected_edges
                ],
                "evaluation": {
                    "skeleton_precision": ev.skeleton_precision,
                    "skeleton_recall": ev.skeleton_recall,
                    "skeleton_f1": ev.skeleton_f1,
                    "orientation_accuracy": ev.orientation_accuracy,
                    "orientation_recall": ev.orientation_recall,
                    "false_positive_edges": [list(e) for e in ev.false_positive_edges],
                    "missed_edges": [list(e) for e in ev.missed_edges],
                },
                "assumptions": list(disc.metadata.assumptions),
                "limitations": list(disc.metadata.limitations),
            },
            "consistency": {
                "consistent_edges": sum(1 for c in consistency.edge_checks if c.status == "consistent"),
                "total_edges": len(consistency.edge_checks),
                "all_roots_approximately_independent": consistency.all_roots_approximately_independent,
            },
            "observational_disclaimer": obs_screen.disclaimer,
        }

        diagnosis_payload = {
            "sample_size": diag.sample_size,
            "failure_count": diag.failure_count,
            "failure_rate": diag.failure_rate,
            "high_risk_count": diag.high_risk_count,
            "methodology_note": diag.methodology_note,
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
                }
                for d in diag.drivers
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
                for a in diag.high_risk_alerts
            ],
        }

        recs_payload = {
            "baseline_failure_prob": comp.baseline_failure_prob,
            "items": [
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
                    "rationale": r.rationale,
                    "operational_limitation": r.operational_limitation,
                }
                for r in ranked
            ],
        }

        report_payload = {
            "executive_summary": (
                f"Investigation '{req.title}' analysed {diag.sample_size:,} machine observations "
                f"(observed failure rate {diag.failure_rate:.2%}, {diag.high_risk_count:,} high-risk units). "
                f"Observational PC-Stable discovery achieved skeleton precision {ev.skeleton_precision:.2f} "
                f"and recall {ev.skeleton_recall:.2f}. Top simulated reference-SCM intervention: "
                f"{ranked[0].scenario_name} (relative risk reduction {ranked[0].risk_reduction_pct:.1f}%)."
            ),
            "dataset_description": {
                "dataset_id": rec["dataset_id"],
                "name": rec["name"],
                "source_type": rec["source_type"],
                "n_rows": rec["n_rows"],
                "failure_rate": rec["failure_rate"],
            },
            "data_quality": rec["quality"],
            "research_question": "Why are industrial machines failing, and how do targeted interventions alter failure probability?",
            "identification_assumptions": list(disc.metadata.assumptions),
            "limitations": list(disc.metadata.limitations) + [
                "Interventional and counterfactual estimates operate on the documented synthetic reference_scm.",
                "Bootstrap and Monte Carlo CIs quantify finite-sample uncertainty, not structural model misspecification.",
            ],
            "reproducibility": {
                "analysis_id": analysis_id,
                "dataset_id": req.dataset_id,
                "software_version": __version__,
                "algorithm": disc.metadata.algorithm,
                "alpha": req.alpha,
                "test_name": req.test_name,
                "use_physical_tiers": req.use_physical_tiers,
                "seed": req.seed,
                "timestamp": now,
            },
        }

        params = {
            "alpha": req.alpha,
            "test_name": req.test_name,
            "use_physical_tiers": req.use_physical_tiers,
            "seed": req.seed,
        }

        store.save_analysis(
            analysis_id=analysis_id,
            dataset_id=req.dataset_id,
            title=req.title,
            status="completed",
            parameters=params,
            graph=graph_payload,
            diagnosis=diagnosis_payload,
            recommendations=recs_payload,
            report=report_payload,
            created_at=now,
            updated_at=now,
        )

        return store.get_analysis(analysis_id)  # type: ignore[return-value]

    @router.get("/api/v1/analyses")
    def list_analyses_v1() -> dict[str, Any]:
        items = store.list_analyses()
        return {"count": len(items), "analyses": items}

    @router.get("/api/v1/analyses/{analysis_id}")
    def get_analysis_v1(analysis_id: str) -> dict[str, Any]:
        rec = store.get_analysis(analysis_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
        rec["intervention_runs"] = store.list_intervention_runs(analysis_id)
        rec["counterfactual_runs"] = store.list_counterfactual_runs(analysis_id)
        return rec

    @router.get("/api/v1/analyses/{analysis_id}/status")
    def get_analysis_status_v1(analysis_id: str) -> dict[str, Any]:
        rec = store.get_analysis(analysis_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
        return {
            "analysis_id": rec["analysis_id"],
            "dataset_id": rec["dataset_id"],
            "status": rec["status"],
            "created_at": rec["created_at"],
            "updated_at": rec["updated_at"],
        }

    @router.get("/api/v1/analyses/{analysis_id}/graph")
    def get_analysis_graph_v1(analysis_id: str) -> dict[str, Any]:
        rec = store.get_analysis(analysis_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
        return rec["graph"]

    @router.post("/api/v1/analyses/{analysis_id}/interventions")
    def run_analysis_intervention_v1(analysis_id: str, req: RunInterventionV1Request) -> dict[str, Any]:
        rec = store.get_analysis(analysis_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
        ds = store.get_dataset(rec["dataset_id"])
        df = pd.read_csv(io.StringIO(ds["csv_data"])) if ds is not None else None

        try:
            validated = validate_interventions(req.interventions)
            eff = estimate_intervention_effect(
                validated,
                n_samples=req.n_samples,
                seed=req.seed,
                n_bootstrap=req.n_bootstrap,
                scenario_name=req.scenario_name,
            )
        except InterventionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        obs_contrast = None
        if df is not None and len(validated) == 1:
            var, val = next(iter(validated.items()))
            spec_range = next(s.max_value - s.min_value for s in DATASET_SCHEMA if s.name == var)
            tol = max(spec_range * 0.04, 0.05)
            try:
                obs_rate, obs_n = compute_observational_conditional_failure_rate(df, var, val, tol)
                obs_contrast = {
                    "variable": var,
                    "target_value": val,
                    "tolerance": round(tol, 3),
                    "observational_failure_rate": obs_rate,
                    "matching_rows": obs_n,
                }
            except InterventionError:
                obs_contrast = None

        result_payload = {
            "scenario_name": eff.scenario_name,
            "model_source": eff.model_source,
            "interventions": eff.interventions,
            "baseline_failure_prob": eff.baseline_failure_prob,
            "interventional_failure_prob": eff.interventional_failure_prob,
            "ate": eff.ate,
            "ate_ci": [eff.ate_ci.lower, eff.ate_ci.upper],
            "risk_reduction_pct": eff.risk_reduction_pct,
            "risk_reduction_ci": [eff.risk_reduction_ci.lower, eff.risk_reduction_ci.upper],
            "downstream_mean_shifts": eff.downstream_mean_shifts,
            "unaffected_max_abs_diff": eff.unaffected_max_abs_diff,
            "observational_contrast": obs_contrast,
            "assumptions": list(eff.assumptions),
            "limitations": list(eff.limitations),
        }
        run_id = f"int_{uuid.uuid4().hex[:10]}"
        now = _utc_now()
        store.save_intervention_run(
            run_id=run_id,
            analysis_id=analysis_id,
            scenario_name=req.scenario_name,
            payload=req.model_dump(),
            result=result_payload,
            created_at=now,
        )
        return {"run_id": run_id, "analysis_id": analysis_id, "created_at": now, "result": result_payload}

    @router.post("/api/v1/analyses/{analysis_id}/counterfactuals")
    def run_analysis_counterfactual_v1(analysis_id: str, req: RunCounterfactualV1Request) -> dict[str, Any]:
        rec = store.get_analysis(analysis_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")

        if req.observation is not None:
            obs = req.observation
            row_idx = req.row_index
        elif req.row_index is not None:
            ds = store.get_dataset(rec["dataset_id"])
            if ds is None:
                raise HTTPException(status_code=404, detail="Associated dataset not found.")
            df = pd.read_csv(io.StringIO(ds["csv_data"]))
            if req.row_index < 0 or req.row_index >= len(df):
                raise HTTPException(
                    status_code=404,
                    detail=f"Machine row_index {req.row_index} out of range [0, {len(df) - 1}].",
                )
            row = df.iloc[req.row_index]
            obs = {col: float(row[col]) for col in REQUIRED_COLUMNS}
            row_idx = req.row_index
        else:
            raise HTTPException(status_code=400, detail="Provide either row_index or observation.")

        try:
            cf = run_counterfactual(obs, req.interventions, n_mc_samples=req.n_mc_samples, seed=req.seed)
        except InterventionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        result_payload = {
            "row_index": row_idx,
            "model_source": cf.model_source,
            "factual": cf.factual,
            "counterfactual": cf.counterfactual,
            "sensor_deltas": cf.sensor_deltas,
            "interventions": cf.interventions,
            "factual_failure": cf.factual_failure,
            "factual_structural_prob": cf.factual_structural_prob,
            "counterfactual_failure_prob": cf.counterfactual_failure_prob,
            "counterfactual_ci_95": [cf.counterfactual_prob_ci_lower, cf.counterfactual_prob_ci_upper],
            "probability_change": cf.probability_change,
            "abducted_noise": {
                "lub_noise": cf.abducted_noise.lub_noise,
                "vib_noise": cf.abducted_noise.vib_noise,
                "temp_noise": cf.abducted_noise.temp_noise,
                "boundary_censored_variables": list(cf.abducted_noise.boundary_censored_variables),
            },
            "assumptions": list(cf.assumptions),
            "limitations": list(cf.limitations),
        }
        run_id = f"cf_{uuid.uuid4().hex[:10]}"
        now = _utc_now()
        store.save_counterfactual_run(
            run_id=run_id,
            analysis_id=analysis_id,
            row_index=row_idx,
            payload=req.model_dump(),
            result=result_payload,
            created_at=now,
        )
        return {"run_id": run_id, "analysis_id": analysis_id, "created_at": now, "result": result_payload}

    @router.get("/api/v1/analyses/{analysis_id}/report")
    def get_analysis_report_v1(analysis_id: str) -> dict[str, Any]:
        rec = store.get_analysis(analysis_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
        return {
            "analysis_id": rec["analysis_id"],
            "title": rec["title"],
            "status": rec["status"],
            "report": rec["report"],
            "causal_model": rec["graph"],
            "root_cause_evidence": rec["diagnosis"],
            "recommendations": rec["recommendations"],
            "intervention_runs": store.list_intervention_runs(analysis_id),
            "counterfactual_runs": store.list_counterfactual_runs(analysis_id),
        }

    @router.get("/api/v1/models")
    def list_causal_models_v1() -> dict[str, Any]:
        models = store.list_causal_models()
        return {"count": len(models), "models": models}

    @router.post("/api/v1/models")
    def save_causal_model_v1(req: SaveCausalModelV1Request) -> dict[str, Any]:
        model_id = req.model_id or f"mdl_{uuid.uuid4().hex[:10]}"
        now = _utc_now()
        store.save_causal_model(
            model_id=model_id,
            name=req.name,
            nodes=req.nodes,
            edges=req.edges,
            assumptions=req.assumptions,
            created_at=now,
        )
        return {"model_id": model_id, "name": req.name, "created_at": now}

    return router
