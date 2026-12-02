"""Unit and scientific validation tests for the CausalTwin Causal Intervention Engine."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.causal.effects import (
    compare_interventions,
    compute_observational_conditional_failure_rate,
    estimate_intervention_effect,
)
from backend.causal.intervention import (
    INTERVENABLE_VARIABLES,
    IndustrialSCM,
    InterventionError,
    InterventionSpec,
    sample_exogenous_state,
)
from backend.data.generator import generate_industrial_dataset


def test_baseline_scm_reproduces_synthetic_generator_bit_for_bit() -> None:
    """Baseline SCM simulation with no interventions matches generate_industrial_dataset exactly."""
    df_gen = generate_industrial_dataset(n_samples=2_000, seed=42)
    scm = IndustrialSCM()
    exo = sample_exogenous_state(n_samples=2_000, seed=42)
    sim = scm.simulate(exo, interventions=None)

    pd.testing.assert_frame_equal(sim.df, df_gen)
    assert sim.applied_interventions == {}
    assert sim.model_source == "reference_scm"


def test_do_operator_replaces_equation_and_preserves_upstream() -> None:
    """do(X=x) fixes X to constant x, cuts incoming edges, recomputes downstream, leaves upstream intact."""
    scm = IndustrialSCM()
    exo = sample_exogenous_state(n_samples=3_000, seed=42)
    base = scm.simulate(exo, interventions=None)

    # Intervene on lubrication_level = 0.90
    do_lub = scm.simulate(exo, interventions={"lubrication_level": 0.90})

    # 1. Intervened variable is strictly replaced with constant value
    assert np.all(do_lub.df["lubrication_level"].to_numpy() == 0.90)

    # 2. Mutilated graph has zero incoming edges to lubrication_level
    assert do_lub.mutilated_graph.get_parents("lubrication_level") == []

    # 3. Upstream/unaffected variables are bit-for-bit identical to baseline
    for col in ("machine_age", "maintenance_quality", "operating_pressure"):
        assert col in do_lub.unaffected_variables
        np.testing.assert_array_equal(
            do_lub.df[col].to_numpy(),
            base.df[col].to_numpy(),
        )

    # 4. Downstream variables (vibration, temperature) respond to higher lubrication (decrease on average)
    assert set(do_lub.affected_downstream) == {"vibration", "temperature", "failure"}
    assert do_lub.df["vibration"].mean() < base.df["vibration"].mean()
    assert do_lub.df["temperature"].mean() < base.df["temperature"].mean()


def test_do_temperature_does_not_affect_upstream_sensors() -> None:
    """Intervening on temperature leaves lubrication, vibration, pressure, maintenance, and age unchanged."""
    scm = IndustrialSCM()
    exo = sample_exogenous_state(n_samples=2_000, seed=99)
    base = scm.simulate(exo, interventions=None)
    do_temp = scm.simulate(exo, interventions={"temperature": 65.0})

    assert np.all(do_temp.df["temperature"].to_numpy() == 65.0)
    assert do_temp.affected_downstream == ("failure",)
    for col in ("machine_age", "maintenance_quality", "operating_pressure", "lubrication_level", "vibration"):
        np.testing.assert_array_equal(do_temp.df[col].to_numpy(), base.df[col].to_numpy())


def test_do_maintenance_quality_propagates_through_full_chain() -> None:
    """Intervening on maintenance_quality propagates through lubrication -> vibration -> temperature -> failure."""
    effect = estimate_intervention_effect(
        {"maintenance_quality": 0.95},
        n_samples=10_000,
        seed=42,
        n_bootstrap=200,
    )
    assert set(effect.affected_downstream) == {
        "lubrication_level",
        "vibration",
        "temperature",
        "failure",
    }
    assert effect.unaffected_max_abs_diff == 0.0
    assert effect.downstream_mean_shifts["lubrication_level"] > 0.0
    assert effect.downstream_mean_shifts["vibration"] < 0.0
    assert effect.downstream_mean_shifts["temperature"] < 0.0
    assert effect.ate < 0.0
    assert effect.risk_reduction_pct > 0.0


def test_adverse_intervention_increases_failure_risk() -> None:
    """Degrading lubrication or raising temperature increases failure probability (positive ATE)."""
    eff_hot = estimate_intervention_effect(
        {"temperature": 120.0},
        n_samples=5_000,
        seed=42,
        n_bootstrap=200,
    )
    assert eff_hot.interventional_failure_prob > eff_hot.baseline_failure_prob
    assert eff_hot.ate > 0.0
    assert eff_hot.risk_reduction_pct < 0.0


def test_effect_reproducibility_and_valid_confidence_intervals() -> None:
    """Identical seeds yield identical ATE and CIs; all CIs are finite and properly ordered."""
    eff_a = estimate_intervention_effect(
        {"vibration": 1.5},
        n_samples=5_000,
        seed=77,
        n_bootstrap=300,
        ci_level=0.95,
    )
    eff_b = estimate_intervention_effect(
        {"vibration": 1.5},
        n_samples=5_000,
        seed=77,
        n_bootstrap=300,
        ci_level=0.95,
    )
    assert eff_a.ate == eff_b.ate
    assert eff_a.ate_ci == eff_b.ate_ci
    assert eff_a.risk_reduction_ci == eff_b.risk_reduction_ci

    for ci, point in (
        (eff_a.baseline_ci, eff_a.baseline_failure_prob),
        (eff_a.interventional_ci, eff_a.interventional_failure_prob),
        (eff_a.ate_ci, eff_a.ate),
        (eff_a.risk_reduction_ci, eff_a.risk_reduction_pct),
    ):
        assert np.isfinite(ci.lower) and np.isfinite(ci.upper)
        assert ci.lower <= point <= ci.upper
        assert ci.level == 0.95
        assert ci.n_resamples == 300


def test_compare_interventions_ranks_and_shares_baseline() -> None:
    """compare_interventions evaluates all scenarios on identical exogenous draws and ranks by risk reduction."""
    scenarios = {
        "Lower Temperature": {"temperature": 65.0},
        "Improve Lubrication": {"lubrication_level": 0.90},
        "Reduce Vibration": {"vibration": 1.5},
        "Improve Maintenance": {"maintenance_quality": 0.95},
    }
    comp = compare_interventions(scenarios, n_samples=5_000, seed=42, n_bootstrap=200)

    assert len(comp.effects) == 4
    # All scenarios must share the exact same baseline failure probability
    for eff in comp.effects:
        assert eff.baseline_failure_prob == comp.baseline_failure_prob
        assert eff.unaffected_max_abs_diff == 0.0

    # Ranked descending by risk_reduction_pct
    rr_values = [e.risk_reduction_pct for e in comp.effects]
    assert rr_values == sorted(rr_values, reverse=True)

    summary_df = comp.to_dataframe()
    assert len(summary_df) == 4
    assert "risk_reduction_pct" in summary_df.columns
    assert "ate" in summary_df.columns


def test_observational_conditioning_differs_from_interventional_do() -> None:
    """Verify do(temperature=65) produces a distinct estimate from observational filtering P(F=1|T≈65)."""
    df = generate_industrial_dataset(n_samples=10_000, seed=42)
    obs_rate, count = compute_observational_conditional_failure_rate(df, "temperature", 65.0, 2.0)
    eff = estimate_intervention_effect({"temperature": 65.0}, n_samples=10_000, seed=42, n_bootstrap=200)

    assert count > 100
    assert obs_rate != pytest.approx(eff.interventional_failure_prob, abs=1e-3)


def test_intervention_validation_rejects_invalid_inputs() -> None:
    """Unsupported variables, out-of-range values, NaN/inf, and empty interventions raise InterventionError."""
    # All 5 supported variables should validate cleanly
    for var, val in (
        ("temperature", 75.0),
        ("vibration", 2.0),
        ("lubrication_level", 0.8),
        ("operating_pressure", 5.5),
        ("maintenance_quality", 0.9),
    ):
        assert var in INTERVENABLE_VARIABLES
        spec = InterventionSpec(var, val)
        assert spec.value == val

    # Unsupported variables (machine_age, failure, unknown)
    for bad_var in ("machine_age", "failure", "unknown_sensor"):
        with pytest.raises(InterventionError, match="Unsupported intervention variable"):
            InterventionSpec(bad_var, 1.0)

    # Out of physical bounds
    with pytest.raises(InterventionError, match="outside valid physical range"):
        InterventionSpec("temperature", 250.0)
    with pytest.raises(InterventionError, match="outside valid physical range"):
        InterventionSpec("lubrication_level", 1.5)

    # Non-finite or boolean values
    with pytest.raises(InterventionError, match="finite"):
        InterventionSpec("vibration", float("nan"))
    with pytest.raises(InterventionError, match="numeric"):
        InterventionSpec("maintenance_quality", True)  # type: ignore[arg-type]

    # Empty intervention dict
    with pytest.raises(InterventionError, match="At least one intervention"):
        estimate_intervention_effect({})
