"""Reproducible benchmarking suite for CausalTwin (Milestone 7).

Evaluates:
  1. Causal graph recovery (precision, recall, F1, orientation accuracy, multi-seed stability, sample-size scaling)
  2. Intervention-effect estimation accuracy and 95% bootstrap CI empirical coverage
  3. Counterfactual axiom consistency (identity, upstream invariance, monotonicity)
  4. Failure prediction & calibration performance (strictly separated from causal discovery)
  5. Runtime performance at n = 1,000, 10,000, and 50,000 observations plus API latencies

Run directly:
    .venv/bin/python -m backend.experiments.benchmarks
"""

from __future__ import annotations

import asyncio
import json
import platform
import time
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlsplit

import numpy as np
from scipy import stats

from backend.api.app import create_app
from backend.causal.counterfactual import run_counterfactual
from backend.causal.diagnosis import compute_row_structural_probabilities
from backend.causal.discovery import (
    discover_causal_structure,
    evaluate_discovery_against_ground_truth,
)
from backend.causal.effects import estimate_intervention_effect
from backend.causal.graph import build_reference_causal_graph
from backend.causal.intervention import IndustrialSCM, sample_exogenous_state
from backend.data.generator import generate_industrial_dataset
from backend.data.schema import REQUIRED_COLUMNS


@dataclass(frozen=True)
class DiscoveryBenchmarkRow:
    n_samples: int
    seed: int
    test_name: str
    alpha: float
    discovered_edges: int
    tp: int
    fp: int
    missed: int
    precision: float
    recall: float
    f1: float
    orientation_accuracy: float | None
    orientation_recall: float
    undirected_edges: int
    uncertain_edges: int
    runtime_ms: float


@dataclass(frozen=True)
class CoverageBenchmarkRow:
    variable: str
    value: float
    true_ate: float
    mean_estimated_ate: float
    bias: float
    rmse: float
    empirical_ci_coverage: float
    mean_ci_width: float
    n_trials: int
    n_samples: int


@dataclass(frozen=True)
class CounterfactualConsistencySummary:
    n_tested: int
    identity_max_sensor_error: float
    identity_outcome_exact_rate: float
    upstream_max_error: float
    beneficial_mean_prob_delta: float
    adverse_mean_prob_delta: float


@dataclass(frozen=True)
class PredictionMetrics:
    n_samples: int
    failure_rate: float
    roc_auc: float
    pr_auc: float
    brier_score: float
    log_loss: float
    ece_10bin: float
    precision_at_050: float
    recall_at_050: float
    f1_at_050: float
    precision_at_025: float
    recall_at_025: float
    f1_at_025: float


def benchmark_causal_discovery(
    sample_sizes: tuple[int, ...] = (1_000, 10_000, 50_000),
    seeds: tuple[int, ...] = (42, 101, 202, 303, 404),
    alpha: float = 0.01,
) -> list[DiscoveryBenchmarkRow]:
    """Benchmark PC-Stable causal graph recovery across sample sizes, seeds, and tests."""
    ref_graph = build_reference_causal_graph()
    rows: list[DiscoveryBenchmarkRow] = []

    # 1. Sample-size scaling on seed=42 for both tests
    for n in sample_sizes:
        df = generate_industrial_dataset(n_samples=n, seed=42)
        for test_name in ("spearman_fisher_z", "pearson_fisher_z"):
            t0 = time.perf_counter()
            res = discover_causal_structure(df, alpha=alpha, test_name=test_name)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            ev = evaluate_discovery_against_ground_truth(res, ref_graph)
            rows.append(
                DiscoveryBenchmarkRow(
                    n_samples=n,
                    seed=42,
                    test_name=test_name,
                    alpha=alpha,
                    discovered_edges=ev.discovered_skeleton_count,
                    tp=len(ev.true_positive_skeleton),
                    fp=len(ev.false_positive_edges),
                    missed=len(ev.missed_edges),
                    precision=ev.skeleton_precision,
                    recall=ev.skeleton_recall,
                    f1=ev.skeleton_f1,
                    orientation_accuracy=ev.orientation_accuracy,
                    orientation_recall=ev.orientation_recall,
                    undirected_edges=ev.total_undirected_edges,
                    uncertain_edges=ev.total_uncertain_edges,
                    runtime_ms=elapsed_ms,
                )
            )

    # 2. Multi-seed stability at n=10,000 for spearman_fisher_z (skip seed=42 already recorded)
    for seed in seeds:
        if seed == 42:
            continue
        df = generate_industrial_dataset(n_samples=10_000, seed=seed)
        t0 = time.perf_counter()
        res = discover_causal_structure(df, alpha=alpha, test_name="spearman_fisher_z")
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        ev = evaluate_discovery_against_ground_truth(res, ref_graph)
        rows.append(
            DiscoveryBenchmarkRow(
                n_samples=10_000,
                seed=seed,
                test_name="spearman_fisher_z",
                alpha=alpha,
                discovered_edges=ev.discovered_skeleton_count,
                tp=len(ev.true_positive_skeleton),
                fp=len(ev.false_positive_edges),
                missed=len(ev.missed_edges),
                precision=ev.skeleton_precision,
                recall=ev.skeleton_recall,
                f1=ev.skeleton_f1,
                orientation_accuracy=ev.orientation_accuracy,
                orientation_recall=ev.orientation_recall,
                undirected_edges=ev.total_undirected_edges,
                uncertain_edges=ev.total_uncertain_edges,
                runtime_ms=elapsed_ms,
            )
        )

    return rows


def benchmark_intervention_and_ci_coverage(
    *,
    n_trials: int = 30,
    n_samples: int = 2_000,
    n_bootstrap: int = 200,
    reference_n: int = 200_000,
) -> list[CoverageBenchmarkRow]:
    """Measure ATE estimation bias, RMSE, and empirical 95% paired bootstrap CI coverage."""
    scm = IndustrialSCM()
    ref_exo = sample_exogenous_state(n_samples=reference_n, seed=999_999)
    ref_base = scm.simulate(ref_exo, interventions=None, validate=False)
    ref_base_prob = float(np.mean(ref_base.failure_probabilities))

    targets = (
        ("temperature", 65.0),
        ("lubrication_level", 0.90),
        ("vibration", 1.5),
        ("operating_pressure", 4.5),
        ("maintenance_quality", 0.95),
    )

    results: list[CoverageBenchmarkRow] = []
    for var, val in targets:
        ref_do = scm.simulate(ref_exo, interventions={var: val}, validate=False)
        true_ate = float(np.mean(ref_do.failure_probabilities) - ref_base_prob)

        ates: list[float] = []
        covered = 0
        widths: list[float] = []

        for trial in range(n_trials):
            eff = estimate_intervention_effect(
                {var: val},
                n_samples=n_samples,
                seed=1_000 + trial,
                n_bootstrap=n_bootstrap,
                ci_level=0.95,
                scm=scm,
            )
            ates.append(eff.ate)
            widths.append(eff.ate_ci.upper - eff.ate_ci.lower)
            if eff.ate_ci.lower <= true_ate <= eff.ate_ci.upper:
                covered += 1

        ate_arr = np.asarray(ates, dtype=np.float64)
        mean_est = float(np.mean(ate_arr))
        bias = mean_est - true_ate
        rmse = float(np.sqrt(np.mean(np.square(ate_arr - true_ate))))

        results.append(
            CoverageBenchmarkRow(
                variable=var,
                value=val,
                true_ate=true_ate,
                mean_estimated_ate=mean_est,
                bias=bias,
                rmse=rmse,
                empirical_ci_coverage=covered / n_trials,
                mean_ci_width=float(np.mean(widths)),
                n_trials=n_trials,
                n_samples=n_samples,
            )
        )

    return results


def benchmark_counterfactual_consistency(
    *,
    n_machines: int = 30,
    seed: int = 42,
) -> CounterfactualConsistencySummary:
    """Verify Pearl counterfactual identity, upstream invariance, and monotonicity."""
    df = generate_industrial_dataset(n_samples=2_000, seed=seed)
    # Mix of failed and non-failed machines
    failed = df.loc[df["failure"] == 1].head(n_machines // 2)
    normal = df.loc[df["failure"] == 0].head(n_machines - len(failed))
    sample = list(failed.to_dict(orient="records")) + list(normal.to_dict(orient="records"))

    max_id_err = 0.0
    exact_outcomes = 0
    max_upstream_err = 0.0
    beneficial_deltas: list[float] = []
    adverse_deltas: list[float] = []

    for i, row in enumerate(sample):
        obs = {col: float(row[col]) for col in REQUIRED_COLUMNS}
        # 1. Identity axiom: do(lubrication_level = observed lubrication_level)
        cf_id = run_counterfactual(
            obs,
            {"lubrication_level": obs["lubrication_level"]},
            n_mc_samples=500,
            seed=seed + i,
        )
        sensor_err = max(abs(v) for v in cf_id.sensor_deltas.values())
        max_id_err = max(max_id_err, sensor_err)
        if abs(cf_id.counterfactual_failure_prob - float(cf_id.factual_failure)) < 1e-9:
            exact_outcomes += 1

        # 2. Beneficial intervention: do(temperature = 55.0)
        cf_good = run_counterfactual(
            obs,
            {"temperature": 55.0},
            n_mc_samples=500,
            seed=seed + i,
        )
        for uvar in cf_good.unaffected_variables:
            if uvar != "failure":
                max_upstream_err = max(max_upstream_err, abs(cf_good.sensor_deltas[uvar]))
        beneficial_deltas.append(cf_good.counterfactual_failure_prob - float(cf_good.factual_failure))

        # 3. Adverse intervention: do(temperature = 130.0)
        cf_bad = run_counterfactual(
            obs,
            {"temperature": 130.0},
            n_mc_samples=500,
            seed=seed + i,
        )
        adverse_deltas.append(cf_bad.counterfactual_failure_prob - float(cf_bad.factual_failure))

    return CounterfactualConsistencySummary(
        n_tested=len(sample),
        identity_max_sensor_error=max_id_err,
        identity_outcome_exact_rate=exact_outcomes / len(sample),
        upstream_max_error=max_upstream_err,
        beneficial_mean_prob_delta=float(np.mean(beneficial_deltas)),
        adverse_mean_prob_delta=float(np.mean(adverse_deltas)),
    )


def benchmark_failure_prediction(
    *,
    n_samples: int = 10_000,
    seed: int = 2026,
) -> PredictionMetrics:
    """Evaluate structural failure probability prediction & calibration (separate from discovery)."""
    df = generate_industrial_dataset(n_samples=n_samples, seed=seed)
    y_true = df["failure"].to_numpy(dtype=np.int64)
    y_prob = compute_row_structural_probabilities(df)

    # Exact ROC-AUC via Mann-Whitney U rank statistic
    pos_mask = y_true == 1
    n_pos = int(np.sum(pos_mask))
    n_neg = len(y_true) - n_pos
    ranks = stats.rankdata(y_prob)
    roc_auc = float((np.sum(ranks[pos_mask]) - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))

    # Exact Average Precision (PR-AUC)
    order = np.argsort(-y_prob)
    y_sorted = y_true[order]
    tp_cum = np.cumsum(y_sorted)
    prec_curve = tp_cum / np.arange(1, len(y_sorted) + 1)
    pr_auc = float(np.sum(prec_curve[y_sorted == 1]) / n_pos)

    # Brier score & log loss
    brier = float(np.mean(np.square(y_prob - y_true)))
    eps = 1e-12
    p_clip = np.clip(y_prob, eps, 1.0 - eps)
    log_loss = float(-np.mean(y_true * np.log(p_clip) + (1 - y_true) * np.log(1.0 - p_clip)))

    # 10-bin Expected Calibration Error (ECE)
    bins = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for b_idx in range(10):
        in_bin = (y_prob >= bins[b_idx]) & (y_prob < bins[b_idx + 1] if b_idx < 9 else y_prob <= 1.0)
        count = int(np.sum(in_bin))
        if count > 0:
            ece += (count / len(y_true)) * abs(float(np.mean(y_true[in_bin])) - float(np.mean(y_prob[in_bin])))

    def _prf(threshold: float) -> tuple[float, float, float]:
        pred = (y_prob >= threshold).astype(np.int64)
        tp = int(np.sum((pred == 1) & (y_true == 1)))
        fp = int(np.sum((pred == 1) & (y_true == 0)))
        fn = int(np.sum((pred == 0) & (y_true == 1)))
        p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
        return p, r, f1

    p50, r50, f50 = _prf(0.50)
    p25, r25, f25 = _prf(0.25)

    return PredictionMetrics(
        n_samples=n_samples,
        failure_rate=float(np.mean(y_true)),
        roc_auc=roc_auc,
        pr_auc=pr_auc,
        brier_score=brier,
        log_loss=log_loss,
        ece_10bin=ece,
        precision_at_050=p50,
        recall_at_050=r50,
        f1_at_050=f50,
        precision_at_025=p25,
        recall_at_025=r25,
        f1_at_025=f25,
    )


def _asgi_timed_request(
    app: Any,
    method: str,
    url_path: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, float, int]:
    """Time an in-process ASGI request and return (status_code, elapsed_ms, payload_bytes)."""
    parsed = urlsplit(url_path)
    body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else b""
    headers = [(b"host", b"testserver")]
    if payload is not None:
        headers.append((b"content-type", b"application/json"))
        headers.append((b"content-length", str(len(body_bytes)).encode("ascii")))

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
    status_code = 500
    chunks: list[bytes] = []

    async def receive() -> dict[str, Any]:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body_bytes, "more_body": False}
        await done_event.wait()
        return {"type": "http.disconnect"}

    async def send(message: dict[str, Any]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = int(message["status"])
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))
            if not message.get("more_body", False):
                done_event.set()

    t0 = time.perf_counter()
    asyncio.run(app(scope, receive, send))
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return status_code, elapsed_ms, sum(len(c) for c in chunks)


def benchmark_performance() -> dict[str, Any]:
    """Measure runtime performance across dataset sizes (1k, 10k, 50k) and API endpoints."""
    scaling: list[dict[str, Any]] = []
    for n in (1_000, 10_000, 50_000):
        t0 = time.perf_counter()
        df = generate_industrial_dataset(n_samples=n, seed=42)
        gen_ms = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        discover_causal_structure(df, alpha=0.01, test_name="spearman_fisher_z")
        disc_ms = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        estimate_intervention_effect(
            {"lubrication_level": 0.90},
            n_samples=n,
            seed=42,
            n_bootstrap=300,
        )
        int_ms = (time.perf_counter() - t0) * 1000.0

        scaling.append(
            {
                "n_samples": n,
                "generation_ms": round(gen_ms, 2),
                "discovery_ms": round(disc_ms, 2),
                "intervention_bootstrap300_ms": round(int_ms, 2),
            }
        )

    # Counterfactual execution timing (unit-level)
    df_small = generate_industrial_dataset(n_samples=500, seed=42)
    row = df_small.loc[df_small["failure"] == 1].iloc[0]
    obs = {col: float(row[col]) for col in REQUIRED_COLUMNS}
    cf_times: list[float] = []
    for i in range(10):
        t0 = time.perf_counter()
        run_counterfactual(obs, {"lubrication_level": 0.95}, n_mc_samples=2_000, seed=42 + i)
        cf_times.append((time.perf_counter() - t0) * 1000.0)

    # API & Dashboard asset timings (in-process ASGI)
    app = create_app()
    api_timings: list[dict[str, Any]] = []
    requests_to_time = [
        ("GET", "/", None),
        ("GET", "/styles.css", None),
        ("GET", "/app.js", None),
        ("GET", "/api/health", None),
        ("POST", "/api/data/generate", {"n_samples": 10_000, "seed": 42}),
        ("GET", "/api/overview", None),
        ("GET", "/api/graph/reference", None),
        ("POST", "/api/graph/discover", {"alpha": 0.01, "test_name": "spearman_fisher_z"}),
        ("GET", "/api/diagnosis", None),
        ("POST", "/api/interventions/simulate", {"interventions": {"temperature": 65.0}, "n_samples": 5_000, "n_bootstrap": 300}),
        ("POST", "/api/counterfactual", {"row_index": 0, "interventions": {"lubrication_level": 0.90}, "n_mc_samples": 2_000}),
        ("POST", "/api/recommendations", {"n_samples": 5_000, "n_bootstrap": 300}),
    ]
    for method, path, payload in requests_to_time:
        code, ms, nbytes = _asgi_timed_request(app, method, path, payload)
        api_timings.append(
            {
                "endpoint": f"{method} {path}",
                "status": code,
                "elapsed_ms": round(ms, 2),
                "response_bytes": nbytes,
            }
        )

    return {
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "scaling": scaling,
        "counterfactual_mc2000_mean_ms": round(float(np.mean(cf_times)), 2),
        "counterfactual_mc2000_p95_ms": round(float(np.percentile(cf_times, 95)), 2),
        "api_timings": api_timings,
    }


def run_all_benchmarks() -> dict[str, Any]:
    """Run the complete CausalTwin benchmark suite and return structured JSON-serializable results."""
    discovery = [asdict(r) for r in benchmark_causal_discovery()]
    coverage = [asdict(r) for r in benchmark_intervention_and_ci_coverage()]
    cf_consistency = asdict(benchmark_counterfactual_consistency())
    prediction = asdict(benchmark_failure_prediction())
    performance = benchmark_performance()

    return {
        "discovery": discovery,
        "intervention_coverage": coverage,
        "counterfactual_consistency": cf_consistency,
        "prediction": prediction,
        "performance": performance,
    }


if __name__ == "__main__":
    print(json.dumps(run_all_benchmarks(), indent=2))
