"""Integration tests for the /api/v1/* persistent SQLite adapter endpoints."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.api.app import create_app
from backend.data.generator import generate_industrial_dataset
from tests.test_api_and_dashboard import _api_json


def test_v1_end_to_end_persistent_workflow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise /health, /api/v1/datasets/*, /api/v1/analyses/*, interventions, counterfactuals, report, and models."""
    db_file = tmp_path / "test_causaltwin.db"
    monkeypatch.setenv("CAUSALTWIN_DB_PATH", str(db_file))
    app = create_app()

    # 1. Root health
    st, health = _api_json(app, "GET", "/health")
    assert st == 200 and health["status"] == "ok" and health["store_counts"]["datasets"] == 0

    # 2. Validate CSV with aliased column names (pressure -> operating_pressure, lubrication -> lubrication_level)
    df = generate_industrial_dataset(n_samples=200, seed=42)
    df_alias = df.rename(columns={"operating_pressure": "pressure", "lubrication_level": "lubrication"})
    st, val = _api_json(
        app,
        "POST",
        "/api/v1/datasets/validate",
        {"csv_content": df_alias.to_csv(index=False), "filename": "aliased.csv"},
    )
    assert st == 200 and val["quality"]["valid"] is True
    assert val["quality"]["applied_mapping"]["pressure"] == "operating_pressure"

    # 3. Create synthetic dataset persisted in SQLite
    st, ds = _api_json(
        app,
        "POST",
        "/api/v1/datasets",
        {"mode": "synthetic", "name": "Test Fleet Alpha", "n_samples": 600, "seed": 42},
    )
    assert st == 200 and ds["dataset_id"].startswith("ds_")
    ds_id = ds["dataset_id"]

    # 4. List and retrieve dataset
    st, ds_list = _api_json(app, "GET", "/api/v1/datasets")
    assert st == 200 and ds_list["count"] == 1
    st, ds_detail = _api_json(app, "GET", f"/api/v1/datasets/{ds_id}")
    assert st == 200 and ds_detail["n_rows"] == 600 and len(ds_detail["preview"]) == 25

    # 5. Create & persist root-cause analysis
    st, analysis = _api_json(
        app,
        "POST",
        "/api/v1/analyses",
        {"dataset_id": ds_id, "title": "Thermal Fault Audit", "alpha": 0.01, "use_physical_tiers": True},
    )
    assert st == 200 and analysis["status"] == "completed"
    an_id = analysis["analysis_id"]

    # 6. Status & graph endpoints
    st, status_res = _api_json(app, "GET", f"/api/v1/analyses/{an_id}/status")
    assert st == 200 and status_res["status"] == "completed"
    st, graph_res = _api_json(app, "GET", f"/api/v1/analyses/{an_id}/graph")
    assert st == 200 and len(graph_res["reference"]["edges"]) == 16

    # 7. Intervention run persisted
    st, int_res = _api_json(
        app,
        "POST",
        f"/api/v1/analyses/{an_id}/interventions",
        {"interventions": {"temperature": 65.0}, "scenario_name": "Cooling 65C", "n_samples": 500, "n_bootstrap": 60},
    )
    assert st == 200 and int_res["result"]["ate"] < 0.0

    # 8. Counterfactual run persisted
    st, cf_res = _api_json(
        app,
        "POST",
        f"/api/v1/analyses/{an_id}/counterfactuals",
        {"row_index": 0, "interventions": {"lubrication_level": 0.9}, "n_mc_samples": 300},
    )
    assert st == 200 and cf_res["result"]["counterfactual"]["lubrication_level"] == 0.9

    # 9. Complete 14-section report includes persisted intervention & counterfactual runs
    st, rep = _api_json(app, "GET", f"/api/v1/analyses/{an_id}/report")
    assert st == 200 and len(rep["intervention_runs"]) == 1 and len(rep["counterfactual_runs"]) == 1
    assert rep["report"]["reproducibility"]["analysis_id"] == an_id

    # 10. Save & list custom causal model
    st, mdl = _api_json(
        app,
        "POST",
        "/api/v1/models",
        {"name": "Custom Pump DAG", "nodes": [{"id": "temperature"}], "edges": [], "assumptions": ["No hidden confounders"]},
    )
    assert st == 200 and mdl["model_id"].startswith("mdl_")
    st, mdls = _api_json(app, "GET", "/api/v1/models")
    assert st == 200 and mdls["count"] == 1
