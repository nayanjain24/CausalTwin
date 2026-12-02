"""Robustness, edge-case, benchmark, and demonstration scenario tests for CausalTwin."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.api.app import create_app
from backend.causal.counterfactual import run_counterfactual
from backend.causal.diagnosis import diagnose_failure_drivers, diagnose_machine
from backend.causal.discovery import CausalDiscoveryError, discover_causal_structure
from backend.causal.effects import estimate_intervention_effect
from backend.causal.independence import IndependenceTestError
from backend.causal.intervention import IndustrialSCM, InterventionError
from backend.data.generator import generate_industrial_dataset
from backend.data.schema import REQUIRED_COLUMNS, DatasetValidationError, validate_dataset
from backend.experiments.benchmarks import (
    benchmark_counterfactual_consistency,
    benchmark_failure_prediction,
)
from backend.experiments.demos import run_demo_scenarios
from tests.test_api_and_dashboard import _api_json


def test_robustness_no_failure_dataset() -> None:
    """No-failure datasets (all 0s) are handled cleanly by diagnosis/SCM and rejected honestly by PC discovery."""
    df = generate_industrial_dataset(n_samples=300, seed=42, failure_intercept=-10.0)
    # Force guaranteed zero-failure dataset
    df["failure"] = np.zeros(len(df), dtype=np.int64)
    validate_dataset(df)

    # Diagnosis must return finite metrics without NaN or crashes
    diag = diagnose_failure_drivers(df, top_k_alerts=5)
    assert diag.failure_count == 0
    assert diag.failure_rate == 0.0
    for d in diag.drivers:
        assert np.isfinite(d.spearman_corr_with_failure)
        assert np.isfinite(d.partial_corr_with_failure)

    # Discovery must honestly reject constant zero-variance failure column
    with pytest.raises(IndependenceTestError, match="Constant"):
        discover_causal_structure(df)

    # Intervention engine handles zero-failure baseline without division by zero
    eff = estimate_intervention_effect(
        {"temperature": 65.0},
        n_samples=300,
        seed=42,
        n_bootstrap=60,
        scm=IndustrialSCM(failure_intercept=-15.0),
    )
    assert np.isfinite(eff.ate)
    assert np.isfinite(eff.risk_reduction_pct)


def test_robustness_class_imbalance_extremes() -> None:
    """Rare-failure (~1%) and high-failure (~80%+) regimes remain numerically stable."""
    df_rare = generate_industrial_dataset(n_samples=2_000, seed=42, failure_intercept=-4.0)
    df_heavy = generate_industrial_dataset(n_samples=2_000, seed=42, failure_intercept=2.0)

    assert 0.0 < float(df_rare["failure"].mean()) < 0.05
    assert float(df_heavy["failure"].mean()) > 0.50

    for df in (df_rare, df_heavy):
        validate_dataset(df)
        diag = diagnose_failure_drivers(df, top_k_alerts=5)
        assert all(np.isfinite(d.partial_corr_with_failure) for d in diag.drivers)


def test_robustness_extreme_machine_conditions_and_boundary_censoring() -> None:
    """Extreme physical boundary conditions stay finite and flag boundary censoring in counterfactuals."""
    extreme_hot = {
        "temperature": 150.0,
        "vibration": 25.0,
        "lubrication_level": 0.05,
        "operating_pressure": 12.0,
        "maintenance_quality": 0.0,
        "machine_age": 20.0,
        "failure": 1,
    }
    diag = diagnose_machine(extreme_hot)
    assert 0.0 <= diag.estimated_failure_prob <= 1.0
    assert diag.risk_tier == "critical"
    assert len(diag.active_thresholds) == 4

    cf = run_counterfactual(extreme_hot, {"temperature": 60.0}, n_mc_samples=400, seed=42)
    assert np.isfinite(cf.counterfactual_failure_prob)
    assert set(cf.abducted_noise.boundary_censored_variables) == {
        "lubrication_level",
        "vibration",
        "temperature",
    }

    # Unlikely observation (failure=0 despite extreme overload) must not divide by zero
    extreme_unlikely = dict(extreme_hot, failure=0)
    cf_unlikely = run_counterfactual(extreme_unlikely, {"temperature": 60.0}, n_mc_samples=400, seed=42)
    assert 0.0 <= cf_unlikely.counterfactual_failure_prob <= 1.0


def test_robustness_small_datasets_and_missing_values() -> None:
    """Small datasets (<30 rows) and NaN/corrupt inputs raise clear domain errors."""
    df_tiny = generate_industrial_dataset(n_samples=10, seed=42)
    validate_dataset(df_tiny)
    with pytest.raises(CausalDiscoveryError, match="Insufficient observations"):
        discover_causal_structure(df_tiny)

    df_bad = df_tiny.copy()
    df_bad.loc[2, "lubrication_level"] = np.nan
    with pytest.raises(DatasetValidationError, match="missing"):
        validate_dataset(df_bad)


def test_robustness_api_error_handling_before_dataset_and_invalid_payloads() -> None:
    """API returns clean 400/404/422 errors for missing dataset, bad CSV, empty scenarios, and bad interventions."""
    app = create_app()

    # Endpoints requiring an active dataset return 400 cleanly
    for method, path, body in (
        ("GET", "/api/data/preview", None),
        ("GET", "/api/diagnosis", None),
        ("GET", "/api/diagnosis/machine/0", None),
        ("POST", "/api/graph/discover", {"alpha": 0.01, "test_name": "spearman_fisher_z"}),
        ("POST", "/api/counterfactual", {"row_index": 0, "interventions": {"temperature": 65.0}}),
    ):
        status, err = _api_json(app, method, path, body)
        assert status == 400 and "No dataset loaded" in err["detail"]

    # Corrupt CSV with NaN rejected with 400
    cols = ",".join(REQUIRED_COLUMNS)
    nan_csv = f"{cols}\n80.0,3.0,0.7,6.0,0.8,5.0,0\n,3.0,0.7,6.0,0.8,5.0,1\n"
    status, err = _api_json(app, "POST", "/api/data/upload", {"csv_content": nan_csv, "filename": "nan.csv"})
    assert status == 400 and "missing" in err["detail"].lower()

    # Explicit empty scenarios dict rejected with 400
    status, err = _api_json(app, "POST", "/api/interventions/compare", {"scenarios": {}})
    assert status == 400

    # Non-intervenable variable rejected with 400
    status, err = _api_json(
        app,
        "POST",
        "/api/interventions/simulate",
        {"interventions": {"machine_age": 2.0}},
    )
    assert status == 400 and "Unsupported intervention variable" in err["detail"]


def test_benchmarks_and_demo_scenarios_reproducible() -> None:
    """Counterfactual consistency benchmark, prediction benchmark, and 3 demo scenarios run cleanly."""
    cf_bench = benchmark_counterfactual_consistency(n_machines=12, seed=42)
    assert cf_bench.identity_max_sensor_error < 1e-9
    assert cf_bench.identity_outcome_exact_rate == 1.0
    assert cf_bench.upstream_max_error == 0.0
    assert cf_bench.beneficial_mean_prob_delta < 0.0
    assert cf_bench.adverse_mean_prob_delta > 0.0

    pred_bench = benchmark_failure_prediction(n_samples=3_000, seed=42)
    assert 0.70 <= pred_bench.roc_auc <= 1.0
    assert 0.0 <= pred_bench.brier_score <= 0.25
    assert 0.0 <= pred_bench.ece_10bin <= 0.10

    demos = run_demo_scenarios(n_samples=1_000, seed=42, n_bootstrap=100, n_mc_samples=500)
    assert len(demos) == 3
    for d in demos:
        assert d["diagnosis"]["estimated_failure_prob"] > 0.25
        assert len(d["intervention_comparison"]) >= 3
        assert d["counterfactual"]["counterfactual_failure_prob"] < d["counterfactual"]["factual_failure"]
