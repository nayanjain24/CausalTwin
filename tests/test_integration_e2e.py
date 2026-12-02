"""End-to-end integration and audit regression tests for CausalTwin.

Verifies that all implemented components connect cleanly through shared schemas
and consistent interfaces without circular imports or duplicated SCM logic:
  1. Synthetic industrial data generation & schema validation
  2. Reference causal graph construction & validation
  3. Ground-truth consistency checking & observational association screening
  4. PC-Stable observational causal discovery & post-hoc comparison
  5. Reference SCM do(X = x) interventions, ATE, risk reduction, and paired bootstrap CIs
  6. Observational vs. interventional distinction & paired exogenous noise preservation
  7. Regression tests for audit-discovered edge-case defects
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import backend.causal as causal_pkg
import backend.data as data_pkg
from backend.causal import (
    CausalDiscoveryError,
    CausalGraph,
    CycleDetectedError,
    IndustrialSCM,
    InterventionError,
    assess_observational_structure,
    build_reference_causal_graph,
    check_ground_truth_consistency,
    compare_interventions,
    compare_to_reference_graph,
    compute_observational_conditional_failure_rate,
    discover_causal_structure,
    estimate_intervention_effect,
    evaluate_discovery_against_ground_truth,
    run_conditional_independence_test,
    sample_exogenous_state,
    validate_causal_graph,
)
from backend.data import (
    REQUIRED_COLUMNS,
    DatasetValidationError,
    generate_industrial_dataset,
    validate_dataset,
)


def test_complete_end_to_end_causal_workflow() -> None:
    """Execute the full CausalTwin pipeline from data generation through intervention analysis."""
    # 1. Generate synthetic industrial machine data
    n_samples = 6_000
    seed = 42
    df = generate_industrial_dataset(n_samples=n_samples, seed=seed)
    assert len(df) == n_samples
    assert tuple(df.columns) == REQUIRED_COLUMNS

    # 2. Validate dataset schema and physical bounds
    validate_dataset(df)

    # 3. Construct and validate reference causal graph
    ref_graph = build_reference_causal_graph()
    validate_causal_graph(ref_graph, required_variables=REQUIRED_COLUMNS)
    assert ref_graph.provenance == "reference"
    assert len(ref_graph.nodes) == 7
    assert len(ref_graph.edges) == 16

    # Empirical consistency of generated data with reference DAG
    consistency = check_ground_truth_consistency(df, ref_graph)
    assert consistency.all_roots_approximately_independent
    assert all(check.direction_consistent for check in consistency.edge_checks)

    # 4. Observational screening + PC-Stable causal discovery (strictly without ground truth)
    obs_screen = assess_observational_structure(df)
    assert obs_screen.provenance == "estimated"
    assert "do not prove causation" in obs_screen.disclaimer.lower()

    discovery = discover_causal_structure(df, alpha=0.01, test_name="spearman_fisher_z")
    assert discovery.provenance == "estimated"
    assert discovery.directed_subgraph.provenance == "estimated"
    validate_causal_graph(discovery.directed_subgraph, required_variables=REQUIRED_COLUMNS)

    # 5. Compare estimated structure against ground truth via both evaluation APIs
    eval_report = evaluate_discovery_against_ground_truth(discovery, ref_graph)
    graph_comp = compare_to_reference_graph(discovery.directed_subgraph, ref_graph)

    # Cross-module consistency: matching and reversed edges must agree between both comparators
    assert set(eval_report.correctly_oriented_edges) == set(graph_comp.matching_edges)
    assert set(eval_report.reversed_edges) == set(graph_comp.reversed_edges)
    assert eval_report.skeleton_precision >= 0.85
    assert eval_report.skeleton_recall >= 0.50

    # 6. Run do(X = x) interventions on machine variables using paired exogenous noise
    scm = IndustrialSCM()
    exo = sample_exogenous_state(n_samples=n_samples, seed=seed)
    baseline_sim = scm.simulate(exo, interventions=None)
    pd.testing.assert_frame_equal(baseline_sim.df, df)

    do_maint_sim = scm.simulate(exo, interventions={"maintenance_quality": 0.95})
    assert do_maint_sim.mutilated_graph.get_parents("maintenance_quality") == []
    assert np.all(do_maint_sim.df["maintenance_quality"].to_numpy() == 0.95)
    # Non-descendant roots must remain bit-for-bit identical (paired exogenous noise)
    np.testing.assert_array_equal(
        do_maint_sim.df["machine_age"].to_numpy(),
        baseline_sim.df["machine_age"].to_numpy(),
    )
    np.testing.assert_array_equal(
        do_maint_sim.df["operating_pressure"].to_numpy(),
        baseline_sim.df["operating_pressure"].to_numpy(),
    )

    # 7. Calculate changes in failure probability, ATE, risk reduction, and bootstrap CIs
    comparison = compare_interventions(
        {
            "Cooling Override": {"temperature": 65.0},
            "High Maintenance": {"maintenance_quality": 0.95},
            "Combined Maintenance + Pressure": {
                "maintenance_quality": 0.95,
                "operating_pressure": 4.5,
            },
        },
        n_samples=n_samples,
        seed=seed,
        n_bootstrap=200,
    )
    assert len(comparison.effects) == 3
    assert comparison.baseline_failure_prob == pytest.approx(float(df["failure"].mean()))

    for eff in comparison.effects:
        assert eff.model_source == "reference_scm"
        assert eff.ate < 0.0
        assert eff.risk_reduction_pct > 0.0
        assert eff.unaffected_max_abs_diff == 0.0
        assert eff.ate_ci.lower <= eff.ate <= eff.ate_ci.upper
        assert eff.risk_reduction_ci.lower <= eff.risk_reduction_pct <= eff.risk_reduction_ci.upper
        assert len(eff.assumptions) >= 3
        assert len(eff.limitations) >= 3

    # 8. Distinguish observational conditioning from interventional do(temperature=65)
    obs_cond_rate, obs_count = compute_observational_conditional_failure_rate(
        df, "temperature", 65.0, 2.0
    )
    temp_effect = next(e for e in comparison.effects if e.scenario_name == "Cooling Override")
    assert obs_count > 50
    assert obs_cond_rate != pytest.approx(temp_effect.interventional_failure_prob, abs=1e-3)

    # 9. Verify explanations and summaries are coherent
    explanations = ref_graph.explain_all()
    assert set(explanations.keys()) == set(REQUIRED_COLUMNS)
    assert "provenance=reference" in ref_graph.to_ascii_summary()
    assert "provenance=estimated" in discovery.to_ascii_summary()


def test_single_source_of_truth_scm_and_generator_with_custom_intercept() -> None:
    """Generator and IndustrialSCM stay bit-for-bit identical even with non-default failure_intercept."""
    df_gen = generate_industrial_dataset(n_samples=1_500, seed=17, failure_intercept=-0.8)
    exo = sample_exogenous_state(n_samples=1_500, seed=17)
    scm = IndustrialSCM(failure_intercept=-0.8)
    sim = scm.simulate(exo, interventions=None)
    pd.testing.assert_frame_equal(df_gen, sim.df)


def test_package_public_exports_and_schema_alignment() -> None:
    """Public __all__ exports in backend.data and backend.causal are importable and aligned."""
    for name in data_pkg.__all__:
        assert hasattr(data_pkg, name)
    for name in causal_pkg.__all__:
        assert hasattr(causal_pkg, name)
    assert set(causal_pkg.REFERENCE_VARIABLES) == set(data_pkg.REQUIRED_COLUMNS)


def test_regression_boolean_columns_rejected_by_schema_and_discovery() -> None:
    """Boolean columns must be rejected by both validate_dataset and discover_causal_structure."""
    df = generate_industrial_dataset(n_samples=100, seed=42)
    df_bool = df.copy()
    df_bool["maintenance_quality"] = (df_bool["maintenance_quality"] > 0.5).astype(bool)

    with pytest.raises(DatasetValidationError, match="numeric"):
        validate_dataset(df_bool)

    with pytest.raises(CausalDiscoveryError, match="numeric"):
        discover_causal_structure(df_bool)


def test_regression_non_finite_failure_intercept_rejected() -> None:
    """NaN, inf, and boolean failure_intercept values must be rejected by generator and SCM."""
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="finite"):
            generate_industrial_dataset(n_samples=50, failure_intercept=bad)
        with pytest.raises(InterventionError, match="finite"):
            IndustrialSCM(failure_intercept=bad)

    with pytest.raises(TypeError, match="numeric"):
        generate_industrial_dataset(n_samples=50, failure_intercept=True)  # type: ignore[arg-type]
    with pytest.raises(InterventionError, match="numeric"):
        IndustrialSCM(failure_intercept=True)  # type: ignore[arg-type]


def test_regression_collinear_conditioning_set_in_fisher_z() -> None:
    """Collinear conditioning variables should not produce NaN or raise LinAlgError."""
    rng = np.random.default_rng(11)
    n = 500
    z1 = rng.normal(size=n)
    z2 = 2.0 * z1 + 1.0  # exact linear duplicate of z1
    x = 0.7 * z1 + rng.normal(scale=0.5, size=n)
    y = 0.7 * z1 + rng.normal(scale=0.5, size=n)
    df = pd.DataFrame({"X": x, "Y": y, "Z1": z1, "Z2": z2})

    res = run_conditional_independence_test(
        df, "X", "Y", ("Z1", "Z2"), alpha=0.01, test_name="pearson_fisher_z"
    )
    assert np.isfinite(res.partial_corr)
    assert np.isfinite(res.p_value)
    assert 0.0 <= res.p_value <= 1.0


def test_regression_discovery_and_effects_input_guards() -> None:
    """Invalid borderline_ratio, cyclic reference graph, and bad observational query inputs raise errors."""
    df = generate_industrial_dataset(n_samples=200, seed=42)

    with pytest.raises(CausalDiscoveryError, match="borderline_ratio"):
        discover_causal_structure(df, borderline_ratio=-0.1)
    with pytest.raises(CausalDiscoveryError, match="borderline_ratio"):
        discover_causal_structure(df, borderline_ratio=1.5)

    disc = discover_causal_structure(df, alpha=0.05)
    cyclic = CausalGraph(nodes=["a", "b"], edges=[("a", "b"), ("b", "a")], allow_cycles=True)
    with pytest.raises(CycleDetectedError):
        evaluate_discovery_against_ground_truth(disc, cyclic)

    with pytest.raises(InterventionError, match="failure"):
        compute_observational_conditional_failure_rate(
            df.drop(columns=["failure"]), "temperature", 75.0, 2.0
        )
    with pytest.raises(InterventionError, match="finite"):
        compute_observational_conditional_failure_rate(df, "temperature", float("nan"), 2.0)


def test_b03_unified_scm_equations_parity_across_intervention_counterfactual_and_diagnosis() -> None:
    """B-03: Authoritative SCM mean/logit functions match IndustrialSCM, counterfactual, and diagnosis exactly."""
    from backend.causal.counterfactual import run_counterfactual
    from backend.causal.diagnosis import diagnose_machine
    from backend.causal.intervention import (
        ExogenousState,
        compute_failure_logit_components,
        compute_lubrication_mean,
        compute_structural_failure_logit,
        compute_temperature_mean,
        compute_vibration_mean,
    )

    n = 10
    zeros = np.zeros(n, dtype=np.float64)
    exo_zero = ExogenousState(
        n_samples=n,
        seed=1,
        machine_age=np.linspace(2.0, 18.0, n),
        maintenance_quality=np.linspace(0.2, 0.9, n),
        operating_pressure=np.linspace(3.0, 10.0, n),
        lub_noise=zeros,
        vib_noise=zeros,
        temp_noise=zeros,
        fail_noise=zeros,
        fail_uniform=np.full(n, 0.5, dtype=np.float64),
    )
    scm = IndustrialSCM()
    sim = scm.simulate(exo_zero, interventions=None)

    expected_lub = np.clip(
        compute_lubrication_mean(exo_zero.machine_age, exo_zero.maintenance_quality, exo_zero.operating_pressure),
        0.05,
        1.0,
    )
    expected_vib = np.clip(
        compute_vibration_mean(exo_zero.machine_age, expected_lub, exo_zero.operating_pressure, exo_zero.maintenance_quality),
        0.1,
        25.0,
    )
    expected_temp = np.clip(
        compute_temperature_mean(exo_zero.operating_pressure, expected_lub, expected_vib, exo_zero.machine_age),
        20.0,
        150.0,
    )
    np.testing.assert_allclose(sim.df["lubrication_level"].to_numpy(), expected_lub, atol=1e-12)
    np.testing.assert_allclose(sim.df["vibration"].to_numpy(), expected_vib, atol=1e-12)
    np.testing.assert_allclose(sim.df["temperature"].to_numpy(), expected_temp, atol=1e-12)

    # Check logit components parity with diagnose_machine and counterfactual identity
    row = {col: float(sim.df.iloc[5][col]) for col in REQUIRED_COLUMNS}
    comps = compute_failure_logit_components(
        row["temperature"], row["vibration"], row["operating_pressure"], row["lubrication_level"], row["machine_age"]
    )
    total = float(
        compute_structural_failure_logit(
            row["temperature"], row["vibration"], row["operating_pressure"], row["lubrication_level"], row["machine_age"]
        )
    )
    assert sum(float(v) for v in comps.values()) + scm.failure_intercept == pytest.approx(total, abs=1e-12)

    diag = diagnose_machine(row)
    for k, v in comps.items():
        assert diag.logit_contributions[k] == pytest.approx(float(v), abs=1e-12)

    cf_id = run_counterfactual(row, {"lubrication_level": row["lubrication_level"]}, n_mc_samples=300, seed=42)
    assert max(abs(d) for d in cf_id.sensor_deltas.values()) < 1e-12

