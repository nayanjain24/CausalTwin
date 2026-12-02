"""Tests for Pearl 3-step counterfactuals, failure diagnosis, FastAPI endpoints, and dashboard serving."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from urllib.parse import urlsplit

import pytest

from backend.api.app import create_app
from backend.causal.counterfactual import run_counterfactual
from backend.causal.diagnosis import (
    diagnose_failure_drivers,
    diagnose_machine,
    recommend_interventions,
)
from backend.causal.intervention import InterventionError
from backend.data.generator import generate_industrial_dataset
from backend.data.schema import REQUIRED_COLUMNS


def _asgi_request(
    app: Any,
    method: str,
    url_path: str,
    payload: dict[str, Any] | None = None,
    extra_headers: list[tuple[bytes, bytes]] | None = None,
) -> tuple[int, bytes, dict[str, str]]:
    """Invoke a FastAPI ASGI app in-process without requiring httpx or socket binding."""
    parsed = urlsplit(url_path)
    body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else b""
    headers = [(b"host", b"testserver")]
    if payload is not None:
        headers.append((b"content-type", b"application/json"))
        headers.append((b"content-length", str(len(body_bytes)).encode("ascii")))
    if extra_headers:
        headers.extend(extra_headers)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": parsed.path,
        "raw_path": parsed.path.encode("ascii"),
        "query_string": parsed.query.encode("ascii"),
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent = False
    done_event = asyncio.Event()

    async def receive() -> dict[str, Any]:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body_bytes, "more_body": False}
        await done_event.wait()
        return {"type": "http.disconnect"}

    status_code = 500
    resp_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def send(message: dict[str, Any]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = int(message["status"])
            for k, v in message.get("headers", []):
                resp_headers[k.decode("latin-1").lower()] = v.decode("latin-1")
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))
            if not message.get("more_body", False):
                done_event.set()

    asyncio.run(app(scope, receive, send))
    return status_code, b"".join(chunks), resp_headers


def _api_json(
    app: Any,
    method: str,
    url_path: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    status, raw, _ = _asgi_request(app, method, url_path, payload)
    return status, (json.loads(raw.decode("utf-8")) if raw else {})


def test_pearl_counterfactual_abduction_action_prediction() -> None:
    """Counterfactual preserves abducted noise, keeps upstream invariant, and shifts downstream."""
    df = generate_industrial_dataset(n_samples=1_000, seed=42)
    failed_row = df.loc[df["failure"] == 1].iloc[0]
    obs = {col: float(failed_row[col]) for col in REQUIRED_COLUMNS}

    cf = run_counterfactual(obs, {"lubrication_level": 0.95}, n_mc_samples=1_000, seed=42)
    assert cf.model_source == "reference_scm"
    assert cf.factual_failure == 1
    assert cf.counterfactual["lubrication_level"] == 0.95
    # Upstream roots must remain unchanged
    for col in ("machine_age", "maintenance_quality", "operating_pressure"):
        assert cf.sensor_deltas[col] == 0.0
        assert col in cf.unaffected_variables
    # Uncertainty interval is properly ordered
    assert 0.0 <= cf.counterfactual_prob_ci_lower <= cf.counterfactual_failure_prob <= cf.counterfactual_prob_ci_upper <= 1.0

    # Invalid counterfactual inputs raise InterventionError
    with pytest.raises(InterventionError):
        run_counterfactual(obs, {"temperature": 999.0})
    with pytest.raises(InterventionError):
        run_counterfactual(obs, {})


def test_failure_diagnosis_and_recommendations() -> None:
    """Diagnosis distinguishes observational vs causal evidence and recommendations rank interventions."""
    df = generate_industrial_dataset(n_samples=1_500, seed=42)
    report = diagnose_failure_drivers(df, top_k_alerts=5)
    assert report.sample_size == 1_500
    assert len(report.drivers) == 6
    assert len(report.high_risk_alerts) == 5

    maint_driver = next(d for d in report.drivers if d.variable == "maintenance_quality")
    assert not maint_driver.is_direct_causal_parent
    assert maint_driver.is_indirect_causal_ancestor

    row0 = {col: float(df.iloc[0][col]) for col in REQUIRED_COLUMNS}
    diag0 = diagnose_machine(row0, row_index=0)
    assert set(diag0.logit_contributions.keys()) == {
        "temperature",
        "vibration",
        "operating_pressure",
        "lubrication_level",
        "machine_age",
    }

    _, ranked = recommend_interventions(n_samples=1_000, seed=42, n_bootstrap=100)
    assert len(ranked) == 6
    assert [r.rank for r in ranked] == [1, 2, 3, 4, 5, 6]
    assert ranked[0].risk_reduction_pct >= ranked[-1].risk_reduction_pct


def test_api_and_dashboard_end_to_end() -> None:
    """Verify dashboard assets and every API endpoint through the real FastAPI ASGI stack."""
    app = create_app()

    # 1. Dashboard static assets load
    for path in ("/", "/styles.css", "/app.js"):
        status, body, _ = _asgi_request(app, "GET", path)
        assert status == 200
        assert len(body) > 100

    # 2. Health, schema, and empty overview state
    status, health = _api_json(app, "GET", "/api/health")
    assert status == 200 and health["status"] == "ok" and not health["has_dataset"]

    status, schema = _api_json(app, "GET", "/api/schema")
    assert status == 200 and len(schema["columns"]) == 7

    status, ov_empty = _api_json(app, "GET", "/api/overview")
    assert status == 200 and not ov_empty["has_dataset"]

    # 3. Generate synthetic dataset
    status, gen = _api_json(
        app,
        "POST",
        "/api/data/generate",
        {"n_samples": 1_000, "seed": 42, "failure_intercept": -1.65},
    )
    assert status == 200 and gen["status"] == "validated"
    assert gen["summary"]["n_samples"] == 1_000

    # 4. Overview populated & preview works
    status, ov = _api_json(app, "GET", "/api/overview")
    assert status == 200 and ov["has_dataset"] and len(ov["high_risk_alerts"]) > 0

    status, prev = _api_json(app, "GET", "/api/data/preview?offset=0&limit=10")
    assert status == 200 and len(prev["rows"]) == 10

    # 5. CSV upload validation (invalid CSV rejected with 400)
    status, err = _api_json(
        app,
        "POST",
        "/api/data/upload",
        {"csv_content": "temperature,vibration\n50.0,2.0\n", "filename": "bad.csv"},
    )
    assert status == 400 and "Missing required columns" in err["detail"]

    # 6. Reference graph & PC-Stable observational discovery
    status, ref = _api_json(app, "GET", "/api/graph/reference")
    assert status == 200 and ref["provenance"] == "reference" and len(ref["edges"]) == 16

    status, disc = _api_json(
        app,
        "POST",
        "/api/graph/discover",
        {"alpha": 0.01, "test_name": "spearman_fisher_z"},
    )
    assert status == 200 and disc["provenance"] == "estimated"
    assert "evaluation_against_reference" in disc

    # 7. Failure diagnosis & per-machine diagnosis
    status, diag = _api_json(app, "GET", "/api/diagnosis")
    assert status == 200 and len(diag["drivers"]) == 6

    top_row = diag["high_risk_alerts"][0]["row_index"]
    status, mdiag = _api_json(app, "GET", f"/api/diagnosis/machine/{top_row}")
    assert status == 200 and mdiag["row_index"] == top_row

    status, _ = _api_json(app, "GET", "/api/diagnosis/machine/999999")
    assert status == 404

    # 8. Intervention simulation & invalid input rejection
    status, eff = _api_json(
        app,
        "POST",
        "/api/interventions/simulate",
        {"interventions": {"temperature": 65.0}, "n_samples": 1_000, "n_bootstrap": 100, "seed": 42},
    )
    assert status == 200 and eff["ate"] < 0.0 and eff["unaffected_max_abs_diff"] == 0.0

    status, bad_int = _api_json(
        app,
        "POST",
        "/api/interventions/simulate",
        {"interventions": {"temperature": 999.0}, "n_samples": 1_000, "n_bootstrap": 100},
    )
    assert status == 400 and "outside valid physical range" in bad_int["detail"]

    status, comp = _api_json(
        app,
        "POST",
        "/api/interventions/compare",
        {"n_samples": 1_000, "n_bootstrap": 100, "seed": 42},
    )
    assert status == 200 and len(comp["effects"]) == 6

    # 9. Counterfactual endpoint
    status, cf = _api_json(
        app,
        "POST",
        "/api/counterfactual",
        {"row_index": top_row, "interventions": {"lubrication_level": 0.95}, "n_mc_samples": 500},
    )
    assert status == 200 and cf["row_index"] == top_row
    assert cf["counterfactual"]["lubrication_level"] == 0.95

    # 10. Recommendations endpoint
    status, recs = _api_json(
        app,
        "POST",
        "/api/recommendations",
        {"n_samples": 1_000, "n_bootstrap": 100, "seed": 42},
    )
    assert status == 200 and len(recs["recommendations"]) == 6

    # 11. CSV export -> re-upload round-trip
    exp_status, csv_bytes, exp_headers = _asgi_request(app, "GET", "/api/data/export")
    assert exp_status == 200
    assert "text/csv" in exp_headers.get("content-type", "")
    csv_text = csv_bytes.decode("utf-8")
    up_status, up_res = _api_json(
        app,
        "POST",
        "/api/data/upload",
        {"csv_content": csv_text, "filename": "roundtrip.csv"},
    )
    assert up_status == 200 and up_res["summary"]["n_samples"] == 1_000

    # 12. Tier-constrained PC-Stable discovery via API
    status, disc_tiered = _api_json(
        app,
        "POST",
        "/api/graph/discover",
        {"alpha": 0.01, "test_name": "spearman_fisher_z", "use_physical_tiers": True},
    )
    assert status == 200 and "Domain Tier Constraints" in disc_tiered["metadata"]["algorithm"]
    for edge in disc_tiered["directed_edges"]:
        assert edge["source"] != "failure", f"Forbidden backward edge from failure: {edge}"

    # 13. Live demos endpoint & multi-variable counterfactual
    status, demos = _api_json(app, "GET", "/api/demos?n_samples=500&seed=42")
    assert status == 200 and demos["count"] == 3
    s3 = demos["scenarios"][2]
    status, cf_multi = _api_json(
        app,
        "POST",
        "/api/counterfactual",
        {
            "observation": s3["initial_condition"],
            "interventions": {"maintenance_quality": 0.95, "operating_pressure": 4.5},
            "n_mc_samples": 500,
        },
    )
    assert status == 200
    assert cf_multi["counterfactual"]["maintenance_quality"] == 0.95
    assert cf_multi["counterfactual"]["operating_pressure"] == 4.5
    assert cf_multi["counterfactual_failure_prob"] < cf_multi["factual_structural_prob"]


def test_tier_constrained_discovery_preserves_skeleton_and_prevents_backward_edges() -> None:
    """Meek physical tier constraints never add/remove skeleton edges and forbid outcome->sensor reversals."""
    from backend.causal.discovery import (
        INDUSTRIAL_PHYSICAL_TIERS,
        discover_causal_structure,
        evaluate_discovery_against_ground_truth,
    )
    from backend.causal.graph import build_reference_causal_graph

    df = generate_industrial_dataset(n_samples=10_000, seed=42)
    ref = build_reference_causal_graph()

    unconstrained = discover_causal_structure(df, alpha=0.01, test_name="spearman_fisher_z")
    tiered = discover_causal_structure(
        df,
        alpha=0.01,
        test_name="spearman_fisher_z",
        tier_order=INDUSTRIAL_PHYSICAL_TIERS,
    )

    # Skeleton must be strictly identical (background knowledge never fabricates edges)
    assert tiered.skeleton_edges() == unconstrained.skeleton_edges()
    # Zero backward-in-tier directed edges
    for u, v in tiered.directed_edges:
        assert INDUSTRIAL_PHYSICAL_TIERS[u] <= INDUSTRIAL_PHYSICAL_TIERS[v]

    ev_unc = evaluate_discovery_against_ground_truth(unconstrained, ref)
    ev_tier = evaluate_discovery_against_ground_truth(tiered, ref)
    assert ev_tier.orientation_accuracy is not None and ev_unc.orientation_accuracy is not None
    assert ev_tier.orientation_accuracy >= ev_unc.orientation_accuracy


def test_b01_cors_allows_local_and_configured_origins_and_blocks_untrusted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """B-01: Default CORS allows local dev origins, handles OPTIONS preflight, and rejects untrusted origins."""
    monkeypatch.delenv("CAUSALTWIN_CORS_ORIGINS", raising=False)
    app = create_app()

    # Allowed local origin + OPTIONS preflight
    status, _, headers = _asgi_request(
        app,
        "OPTIONS",
        "/api/health",
        extra_headers=[
            (b"origin", b"http://127.0.0.1:3000"),
            (b"access-control-request-method", b"POST"),
            (b"access-control-request-headers", b"Content-Type"),
        ],
    )
    assert status == 200
    assert headers.get("access-control-allow-origin") == "http://127.0.0.1:3000"

    # Disallowed arbitrary external origin must not receive ACAO header
    status_bad, _, headers_bad = _asgi_request(
        app,
        "GET",
        "/api/health",
        extra_headers=[(b"origin", b"https://untrusted.example")],
    )
    assert status_bad == 200
    assert "access-control-allow-origin" not in headers_bad

    # Custom configured origin via CAUSALTWIN_CORS_ORIGINS
    monkeypatch.setenv("CAUSALTWIN_CORS_ORIGINS", "https://demo.internal.example")
    custom_app = create_app()
    status_cfg, _, headers_cfg = _asgi_request(
        custom_app,
        "GET",
        "/api/health",
        extra_headers=[(b"origin", b"https://demo.internal.example")],
    )
    assert status_cfg == 200
    assert headers_cfg.get("access-control-allow-origin") == "https://demo.internal.example"


def test_b02_csv_upload_security_limits_and_sanitized_errors() -> None:
    """B-02: CSV upload rejects oversized, empty, NUL-byte, malformed, and path-traversal payloads safely."""
    from backend.api.schemas import MAX_CSV_UPLOAD_CHARS

    app = create_app()

    # 1. Empty / whitespace-only CSV -> 422 / 400
    st_empty, _ = _api_json(app, "POST", "/api/data/upload", {"csv_content": ""})
    assert st_empty == 422
    st_ws, err_ws = _api_json(app, "POST", "/api/data/upload", {"csv_content": "   \n  "})
    assert st_ws == 400 and "empty" in err_ws["detail"].lower()

    # 2. NUL byte / binary content -> 400
    st_nul, err_nul = _api_json(app, "POST", "/api/data/upload", {"csv_content": "a,b\n1\x00,2\n"})
    assert st_nul == 400 and "nul" in err_nul["detail"].lower()

    # 3. Oversized payload (> MAX_CSV_UPLOAD_CHARS) -> 422 before pandas parses
    st_big, _ = _api_json(
        app,
        "POST",
        "/api/data/upload",
        {"csv_content": "a" * (MAX_CSV_UPLOAD_CHARS + 10)},
    )
    assert st_big == 422

    # 4. Malformed CSV returns sanitized error without leaking pandas internals
    st_mal, err_mal = _api_json(
        app,
        "POST",
        "/api/data/upload",
        {"csv_content": 'temperature,vibration\n"unclosed quote,1,2,3\n4,5'},
    )
    assert st_mal == 400
    assert "Failed to parse CSV:" in err_mal["detail"]
    assert "ParserError" not in err_mal["detail"] and "Error tokenizing" not in err_mal["detail"]

    # 5. Path-traversal filename sanitized in source_label on valid upload
    df_valid = generate_industrial_dataset(n_samples=50, seed=42)
    st_ok, res_ok = _api_json(
        app,
        "POST",
        "/api/data/upload",
        {"csv_content": df_valid.to_csv(index=False), "filename": "../../etc/evil.csv"},
    )
    assert st_ok == 200
    assert ".." not in res_ok["summary"]["source_label"]
    assert "/" not in res_ok["summary"]["source_label"]
    assert "evil.csv" in res_ok["summary"]["source_label"]


def test_b04_session_state_thread_safety_and_counterfactual_repeatability() -> None:
    """B-04: Concurrent requests see consistent SessionSnapshots and counterfactuals are repeatable."""
    from concurrent.futures import ThreadPoolExecutor

    app = create_app()
    st, _ = _api_json(app, "POST", "/api/data/generate", {"n_samples": 300, "seed": 42})
    assert st == 200

    # Repeatability of identical counterfactual requests
    st1, cf1 = _api_json(
        app,
        "POST",
        "/api/counterfactual",
        {"row_index": 0, "interventions": {"lubrication_level": 0.9}, "n_mc_samples": 400, "seed": 42},
    )
    st2, cf2 = _api_json(
        app,
        "POST",
        "/api/counterfactual",
        {"row_index": 0, "interventions": {"lubrication_level": 0.9}, "n_mc_samples": 400, "seed": 42},
    )
    assert st1 == 200 and st2 == 200
    assert cf1["counterfactual_failure_prob"] == cf2["counterfactual_failure_prob"]
    assert cf1["sensor_deltas"] == cf2["sensor_deltas"]

    # Concurrent mixed reads/writes across 8 threads must produce zero 500s or torn source_label/n_samples
    def worker(idx: int) -> None:
        if idx % 3 == 0:
            n = 200 if (idx % 2 == 0) else 350
            code, body = _api_json(app, "POST", "/api/data/generate", {"n_samples": n, "seed": 42 + idx})
            assert code == 200
            assert f"n={n}" in body["summary"]["source_label"]
        elif idx % 3 == 1:
            code, body = _api_json(app, "GET", "/api/health")
            assert code == 200
            if body["has_dataset"]:
                assert f"n={body['dataset_rows']}" in body["source_label"]
        else:
            code, body = _api_json(
                app,
                "POST",
                "/api/counterfactual",
                {"row_index": 0, "interventions": {"temperature": 65.0}, "n_mc_samples": 300, "seed": 42},
            )
            assert code == 200 and body["counterfactual"]["temperature"] == 65.0

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(worker, range(24)))


