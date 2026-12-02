"""Causal effect estimation (ATE, risk reduction, confidence intervals) for CausalTwin.

Computes interventional treatment effects using paired SCM simulation under
common random numbers and paired nonparametric bootstrap confidence intervals.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import numpy as np
import pandas as pd

from backend.causal.intervention import (
    ExogenousState,
    IndustrialSCM,
    InterventionError,
    sample_exogenous_state,
    validate_interventions,
)
from backend.data.schema import DEFAULT_SAMPLE_SIZE, DEFAULT_SEED


@dataclass(frozen=True)
class ConfidenceInterval:
    """Resampling confidence interval for a scalar interventional metric."""

    lower: float
    upper: float
    level: float
    method: str
    n_resamples: int


@dataclass(frozen=True)
class InterventionEffect:
    """Estimated causal impact of applying ``do(X = x)`` relative to baseline."""

    scenario_name: str
    model_source: str
    interventions: dict[str, float]
    n_samples: int
    seed: int
    baseline_failure_prob: float
    interventional_failure_prob: float
    baseline_expected_prob: float
    interventional_expected_prob: float
    ate: float
    risk_reduction_pct: float
    baseline_ci: ConfidenceInterval
    interventional_ci: ConfidenceInterval
    ate_ci: ConfidenceInterval
    risk_reduction_ci: ConfidenceInterval
    affected_downstream: tuple[str, ...]
    unaffected_variables: tuple[str, ...]
    downstream_mean_shifts: dict[str, float]
    unaffected_max_abs_diff: float
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class InterventionComparison:
    """Side-by-side comparison of multiple intervention scenarios on shared exogenous draws."""

    n_samples: int
    seed: int
    baseline_failure_prob: float
    effects: tuple[InterventionEffect, ...]

    def to_dataframe(self) -> pd.DataFrame:
        """Return a summary DataFrame ranked by risk reduction percentage (descending)."""
        rows = [
            {
                "scenario": eff.scenario_name,
                "interventions": ", ".join(f"{k}={v}" for k, v in eff.interventions.items()),
                "baseline_failure_prob": eff.baseline_failure_prob,
                "interventional_failure_prob": eff.interventional_failure_prob,
                "ate": eff.ate,
                "ate_ci_lower": eff.ate_ci.lower,
                "ate_ci_upper": eff.ate_ci.upper,
                "risk_reduction_pct": eff.risk_reduction_pct,
                "rr_ci_lower": eff.risk_reduction_ci.lower,
                "rr_ci_upper": eff.risk_reduction_ci.upper,
            }
            for eff in self.effects
        ]
        return pd.DataFrame(rows)


def _paired_bootstrap_cis(
    base_failure: np.ndarray,
    do_failure: np.ndarray,
    *,
    n_bootstrap: int,
    ci_level: float,
    seed: int,
) -> tuple[ConfidenceInterval, ConfidenceInterval, ConfidenceInterval, ConfidenceInterval]:
    """Compute paired percentile bootstrap CIs for baseline, interventional, ATE, and risk reduction."""
    if not isinstance(n_bootstrap, int) or isinstance(n_bootstrap, bool) or n_bootstrap < 50:
        raise InterventionError(f"n_bootstrap must be an integer >= 50, got {n_bootstrap!r}.")
    if not (0.5 <= ci_level < 1.0):
        raise InterventionError(f"ci_level must be in [0.5, 1.0), got {ci_level}.")

    n = len(base_failure)
    boot_rng = np.random.default_rng(seed + 10_007)

    base_means = np.empty(n_bootstrap, dtype=np.float64)
    do_means = np.empty(n_bootstrap, dtype=np.float64)
    ates = np.empty(n_bootstrap, dtype=np.float64)
    rr_pcts = np.empty(n_bootstrap, dtype=np.float64)

    for b in range(n_bootstrap):
        idx = boot_rng.integers(0, n, size=n)
        b_mean = float(np.mean(base_failure[idx]))
        d_mean = float(np.mean(do_failure[idx]))
        base_means[b] = b_mean
        do_means[b] = d_mean
        ates[b] = d_mean - b_mean
        rr_pcts[b] = ((b_mean - d_mean) / b_mean * 100.0) if b_mean > 0.0 else 0.0

    alpha = 1.0 - ci_level
    low_q = 100.0 * (alpha / 2.0)
    high_q = 100.0 * (1.0 - alpha / 2.0)
    method = "paired_percentile_bootstrap"

    def _make_ci(arr: np.ndarray) -> ConfidenceInterval:
        lo, hi = np.percentile(arr, [low_q, high_q])
        return ConfidenceInterval(
            lower=float(lo),
            upper=float(hi),
            level=ci_level,
            method=method,
            n_resamples=n_bootstrap,
        )

    return (
        _make_ci(base_means),
        _make_ci(do_means),
        _make_ci(ates),
        _make_ci(rr_pcts),
    )


def estimate_intervention_effect(
    interventions: Mapping[str, float],
    *,
    n_samples: int = DEFAULT_SAMPLE_SIZE,
    seed: int = DEFAULT_SEED,
    n_bootstrap: int = 500,
    ci_level: float = 0.95,
    scenario_name: str = "",
    scm: IndustrialSCM | None = None,
    exogenous_state: ExogenousState | None = None,
) -> InterventionEffect:
    r"""Estimate causal effect (ATE and risk reduction %) of ``do(interventions)`` vs baseline.

    Uses the exact same exogenous draws for baseline and intervened runs (common
    random numbers) so that unaffected upstream variables are identical and
    paired bootstrap confidence intervals reflect population + Bernoulli uncertainty.

    Definitions:
    - ``baseline_failure_prob`` = $P(F = 1)$ under the natural SCM.
    - ``interventional_failure_prob`` = $P(F = 1 \mid \text{do}(X = x))$.
    - ``ate`` = $P(F = 1 \mid \text{do}(X = x)) - P(F = 1)$ (negative values indicate reduced failure risk).
    - ``risk_reduction_pct`` = $\frac{P(F=1) - P(F=1 \mid \text{do}(X=x))}{P(F=1)} \times 100\%$.
    """
    validated = validate_interventions(interventions)
    if not validated:
        raise InterventionError("At least one intervention variable and value must be specified.")

    model = scm if scm is not None else IndustrialSCM()
    exo = (
        exogenous_state
        if exogenous_state is not None
        else sample_exogenous_state(n_samples=n_samples, seed=seed)
    )

    baseline_sim = model.simulate(exo, interventions=None)
    do_sim = model.simulate(exo, interventions=validated)

    base_f = baseline_sim.df["failure"].to_numpy(dtype=np.float64)
    do_f = do_sim.df["failure"].to_numpy(dtype=np.float64)

    base_prob = float(np.mean(base_f))
    do_prob = float(np.mean(do_f))
    ate = do_prob - base_prob
    risk_reduction_pct = ((base_prob - do_prob) / base_prob * 100.0) if base_prob > 0.0 else 0.0

    base_ci, do_ci, ate_ci, rr_ci = _paired_bootstrap_cis(
        base_f,
        do_f,
        n_bootstrap=n_bootstrap,
        ci_level=ci_level,
        seed=exo.seed,
    )

    downstream_shifts = {
        col: float(do_sim.df[col].mean() - baseline_sim.df[col].mean())
        for col in do_sim.affected_downstream
    }

    if do_sim.unaffected_variables:
        unaffected_diffs = [
            float(np.max(np.abs(do_sim.df[col].to_numpy() - baseline_sim.df[col].to_numpy())))
            for col in do_sim.unaffected_variables
        ]
        unaffected_max_diff = max(unaffected_diffs)
    else:
        unaffected_max_diff = 0.0

    label = scenario_name or "do(" + ", ".join(f"{k}={v}" for k, v in validated.items()) + ")"

    assumptions = (
        "Known structural equations from the documented synthetic Industrial SCM (model_source='reference_scm').",
        "Perfect, isolated intervention do(X=x) that replaces X's mechanism without side effects on other equations.",
        "Causal sufficiency: exogenous noise terms are independent and invariant under intervention.",
        "Paired exogenous draws (common random numbers) hold machine fleet and noise realizations fixed across baseline and intervention.",
    )
    limitations = (
        "Effects are valid only insofar as the specified structural equations match the true physical machine.",
        "Observational causal discovery alone does not identify structural equations or interventional effects.",
        "Hard constant interventions do(X=x) represent idealized setpoints; real physical actuators may exhibit control noise or partial compliance.",
        "Bootstrap confidence intervals capture finite-sample simulation uncertainty, not structural model misspecification.",
    )

    return InterventionEffect(
        scenario_name=label,
        model_source=model.model_source,
        interventions=validated,
        n_samples=exo.n_samples,
        seed=exo.seed,
        baseline_failure_prob=base_prob,
        interventional_failure_prob=do_prob,
        baseline_expected_prob=float(np.mean(baseline_sim.failure_probabilities)),
        interventional_expected_prob=float(np.mean(do_sim.failure_probabilities)),
        ate=ate,
        risk_reduction_pct=risk_reduction_pct,
        baseline_ci=base_ci,
        interventional_ci=do_ci,
        ate_ci=ate_ci,
        risk_reduction_ci=rr_ci,
        affected_downstream=do_sim.affected_downstream,
        unaffected_variables=do_sim.unaffected_variables,
        downstream_mean_shifts=downstream_shifts,
        unaffected_max_abs_diff=unaffected_max_diff,
        assumptions=assumptions,
        limitations=limitations,
    )


def compare_interventions(
    scenarios: Mapping[str, Mapping[str, float]],
    *,
    n_samples: int = DEFAULT_SAMPLE_SIZE,
    seed: int = DEFAULT_SEED,
    n_bootstrap: int = 500,
    ci_level: float = 0.95,
    scm: IndustrialSCM | None = None,
) -> InterventionComparison:
    """Compare multiple intervention scenarios on the same underlying exogenous draws.

    Returns scenarios sorted by ``risk_reduction_pct`` in descending order.
    """
    if not scenarios:
        raise InterventionError("scenarios must contain at least one named intervention.")

    model = scm if scm is not None else IndustrialSCM()
    exo = sample_exogenous_state(n_samples=n_samples, seed=seed)

    effects = [
        estimate_intervention_effect(
            interventions=spec,
            n_bootstrap=n_bootstrap,
            ci_level=ci_level,
            scenario_name=name,
            scm=model,
            exogenous_state=exo,
        )
        for name, spec in scenarios.items()
    ]
    effects.sort(key=lambda e: e.risk_reduction_pct, reverse=True)

    return InterventionComparison(
        n_samples=exo.n_samples,
        seed=exo.seed,
        baseline_failure_prob=effects[0].baseline_failure_prob,
        effects=tuple(effects),
    )


def compute_observational_conditional_failure_rate(
    df: pd.DataFrame,
    variable: str,
    target_value: float,
    tolerance: float,
) -> tuple[float, int]:
    """Compute observational ``P(failure=1 | |variable - target_value| <= tolerance)``.

    Explicitly for contrasting observational conditioning against true
    interventional ``do(variable = target_value)`` — NEVER a substitute for ``do()``.
    """
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise InterventionError("Input must be a non-empty pandas DataFrame.")
    if variable not in df.columns:
        raise InterventionError(f"Variable '{variable}' not found in DataFrame.")
    if "failure" not in df.columns:
        raise InterventionError("Column 'failure' not found in DataFrame.")
    if not np.isfinite(target_value):
        raise InterventionError(f"target_value must be finite, got {target_value}.")
    if not np.isfinite(tolerance) or tolerance <= 0:
        raise InterventionError(f"tolerance must be finite and positive, got {tolerance}.")

    subset = df.loc[(df[variable] - target_value).abs() <= tolerance, "failure"]
    if subset.empty:
        raise InterventionError(
            f"No observational rows found within |{variable} - {target_value}| <= {tolerance}."
        )
    return float(subset.mean()), int(len(subset))
