"""Unit-level Pearl 3-step counterfactual reasoning for CausalTwin.

Implements Abduction -> Action -> Prediction on the documented Industrial SCM:
  1. Abduction: Given an observed machine record (A, M, P, L, V, T, F), invert the
     continuous structural equations to recover exogenous noise terms
     (eps_L, eps_V, eps_T) and sample posterior draws of (eps_F, U_F) conditioned
     on the observed binary failure outcome F.
  2. Action: Apply graph surgery do(X = x), replacing intervened variables with
     constant setpoints and cutting incoming edges.
  3. Prediction: Propagate forward in topological order using the abducted noise
     terms and posterior (eps_F, U_F) draws to compute counterfactual sensor states
     and counterfactual failure probability with Monte Carlo uncertainty bounds.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

import numpy as np

from backend.causal.intervention import (
    IndustrialSCM,
    InterventionError,
    _sigmoid,
    validate_interventions,
)
from backend.data.schema import DEFAULT_FAILURE_INTERCEPT, REQUIRED_COLUMNS, SCHEMA_BY_NAME


@dataclass(frozen=True)
class AbductedNoise:
    """Recovered exogenous noise terms for a single observed machine instance."""

    lub_noise: float
    vib_noise: float
    temp_noise: float
    factual_structural_failure_prob: float
    boundary_censored_variables: tuple[str, ...]
    posterior_acceptance_rate: float


@dataclass(frozen=True)
class CounterfactualResult:
    """Factual vs. counterfactual comparison for a single observed machine."""

    model_source: str
    factual: dict[str, float]
    counterfactual: dict[str, float]
    sensor_deltas: dict[str, float]
    interventions: dict[str, float]
    affected_downstream: tuple[str, ...]
    unaffected_variables: tuple[str, ...]
    factual_failure: int
    factual_structural_prob: float
    counterfactual_failure_prob: float
    counterfactual_prob_ci_lower: float
    counterfactual_prob_ci_upper: float
    probability_change: float
    abducted_noise: AbductedNoise
    n_mc_samples: int
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def _compute_lub_mean(age: float, maint: float, press: float) -> float:
    return (
        0.32
        + 0.58 * maint
        - 0.14 * float(np.power(age / 20.0, 1.5))
        - 0.012 * (press - 6.0)
    )


def _compute_vib_mean(age: float, lub: float, press: float, maint: float) -> float:
    return (
        1.20
        + 2.60 * float(np.square(age / 20.0))
        + 4.80 * float(np.exp(-3.80 * lub))
        + 0.35 * (press - 4.0)
        - 1.10 * maint
        + 0.18 * (1.0 - lub) * press
    )


def _compute_temp_mean(press: float, lub: float, vib: float, age: float) -> float:
    return (
        42.0
        + 3.20 * press
        + 28.0 * float(np.square(1.0 - lub))
        + 2.80 * vib
        + 0.45 * age
        + 1.40 * (1.0 - lub) * press
    )


def compute_structural_failure_logit(
    temperature: float | np.ndarray,
    vibration: float | np.ndarray,
    operating_pressure: float | np.ndarray,
    lubrication_level: float | np.ndarray,
    machine_age: float | np.ndarray,
    *,
    failure_intercept: float = DEFAULT_FAILURE_INTERCEPT,
) -> float | np.ndarray:
    """Compute the deterministic structural failure logit (excluding eps_F)."""
    return (
        failure_intercept
        + 0.085 * (temperature - 90.0)
        + 0.0022 * np.square(np.maximum(0.0, temperature - 95.0))
        + 0.45 * (vibration - 4.5)
        + 0.08 * np.square(np.maximum(0.0, vibration - 5.5))
        + 0.25 * np.maximum(0.0, operating_pressure - 8.5)
        + 2.20 * np.maximum(0.0, 0.35 - lubrication_level)
        + 0.05 * (machine_age - 10.0)
    )


def _validate_observation(observation: Mapping[str, float]) -> dict[str, float]:
    """Validate that an observation mapping contains all required schema columns in range."""
    if not isinstance(observation, Mapping):
        raise InterventionError("observation must be a mapping of variable names to numeric values.")
    missing = [col for col in REQUIRED_COLUMNS if col not in observation]
    if missing:
        raise InterventionError(f"Observation is missing required variables: {missing}.")

    validated: dict[str, float] = {}
    for col in REQUIRED_COLUMNS:
        raw = observation[col]
        if isinstance(raw, bool) or not isinstance(raw, (int, float, np.number)):
            raise InterventionError(f"Observation value for '{col}' must be numeric.")
        val = float(raw)
        if not np.isfinite(val):
            raise InterventionError(f"Observation value for '{col}' must be finite.")
        spec = SCHEMA_BY_NAME[col]
        if not (spec.min_value <= val <= spec.max_value):
            raise InterventionError(
                f"Observation value {val} for '{col}' is outside valid range "
                f"[{spec.min_value}, {spec.max_value}]."
            )
        if col == "failure" and val not in (0.0, 1.0):
            raise InterventionError(f"Observation 'failure' must be 0 or 1, got {val}.")
        validated[col] = val
    return validated


def run_counterfactual(
    observation: Mapping[str, float],
    interventions: Mapping[str, float],
    *,
    n_mc_samples: int = 2_000,
    seed: int = 42,
    failure_intercept: float = DEFAULT_FAILURE_INTERCEPT,
) -> CounterfactualResult:
    """Run Pearl's 3-step counterfactual query on an observed machine record.

    Args:
        observation: Dict containing all 7 schema variables for one observed machine.
        interventions: Mapping ``{variable: value}`` specifying hypothetical ``do(X = x)``.
        n_mc_samples: Number of posterior Monte Carlo draws for binary outcome abduction.
        seed: Random seed for reproducible posterior sampling.
        failure_intercept: Baseline logistic intercept of the reference SCM.

    Returns:
        ``CounterfactualResult`` with factual vs. counterfactual states, abducted noise,
        and Monte Carlo 95% uncertainty interval.
    """
    obs = _validate_observation(observation)
    validated_do = validate_interventions(interventions)
    if not validated_do:
        raise InterventionError("At least one hypothetical intervention must be specified.")
    if not isinstance(n_mc_samples, int) or isinstance(n_mc_samples, bool) or n_mc_samples < 200:
        raise InterventionError(f"n_mc_samples must be an integer >= 200, got {n_mc_samples!r}.")

    scm = IndustrialSCM(failure_intercept=failure_intercept)
    rng = np.random.default_rng(seed)

    # --- Step 1: Abduction ---
    age_f = obs["machine_age"]
    maint_f = obs["maintenance_quality"]
    press_f = obs["operating_pressure"]
    lub_f = obs["lubrication_level"]
    vib_f = obs["vibration"]
    temp_f = obs["temperature"]
    fail_f = int(obs["failure"])

    lub_noise = lub_f - _compute_lub_mean(age_f, maint_f, press_f)
    vib_noise = vib_f - _compute_vib_mean(age_f, lub_f, press_f, maint_f)
    temp_noise = temp_f - _compute_temp_mean(press_f, lub_f, vib_f, age_f)

    # Detect boundary censoring where exact noise inversion is only partially identifiable
    censored: list[str] = []
    for var_name, val in (
        ("lubrication_level", lub_f),
        ("vibration", vib_f),
        ("temperature", temp_f),
    ):
        spec = SCHEMA_BY_NAME[var_name]
        if abs(val - spec.min_value) <= 1e-9 or abs(val - spec.max_value) <= 1e-9:
            censored.append(var_name)

    factual_det_logit = float(
        compute_structural_failure_logit(
            temp_f, vib_f, press_f, lub_f, age_f, failure_intercept=scm.failure_intercept
        )
    )
    # Marginal structural probability integrating over eps_F ~ N(0, 0.35^2)
    prior_eps = rng.normal(loc=0.0, scale=0.35, size=n_mc_samples)
    factual_structural_prob = float(np.mean(_sigmoid(factual_det_logit + prior_eps)))

    # Posterior importance weighting over (eps_F, U_F) given observed F = fail_f:
    # P(F = 1 | eps_F) = sigmoid(factual_det_logit + eps_F)
    # Using exact importance weights for eps_F and exact truncated uniform U_F | (F, eps_F)
    # avoids rejection-sampling starvation for rare failures while preserving exact Bayes posterior.
    n_candidates = max(n_mc_samples * 5, 10_000)
    cand_eps = rng.normal(loc=0.0, scale=0.35, size=n_candidates)
    cand_p = _sigmoid(factual_det_logit + cand_eps)
    likelihood = cand_p if fail_f == 1 else (1.0 - cand_p)
    mean_likelihood = float(np.mean(likelihood))

    weight_sum = float(np.sum(likelihood))
    if weight_sum <= 1e-15:
        weights = np.full(n_candidates, 1.0 / n_candidates, dtype=np.float64)
    else:
        weights = likelihood / weight_sum

    post_idx = rng.choice(n_candidates, size=n_mc_samples, replace=True, p=weights)
    post_eps = cand_eps[post_idx]
    post_p_factual = cand_p[post_idx]

    # Exact conditional draw of U_F | (F = fail_f, eps_F):
    # If F == 1, U_F ~ Uniform(0, p_factual); if F == 0, U_F ~ Uniform(p_factual, 1).
    u_raw = rng.random(size=n_mc_samples)
    if fail_f == 1:
        post_u = u_raw * post_p_factual
    else:
        post_u = post_p_factual + u_raw * (1.0 - post_p_factual)

    # --- Step 2 & 3: Action do(X = x) & Prediction ---
    age_cf = age_f
    maint_cf = validated_do["maintenance_quality"] if "maintenance_quality" in validated_do else maint_f
    press_cf = validated_do["operating_pressure"] if "operating_pressure" in validated_do else press_f

    if "lubrication_level" in validated_do:
        lub_cf = validated_do["lubrication_level"]
    else:
        lub_spec = SCHEMA_BY_NAME["lubrication_level"]
        lub_cf = float(np.clip(_compute_lub_mean(age_cf, maint_cf, press_cf) + lub_noise, lub_spec.min_value, lub_spec.max_value))

    if "vibration" in validated_do:
        vib_cf = validated_do["vibration"]
    else:
        vib_spec = SCHEMA_BY_NAME["vibration"]
        vib_cf = float(np.clip(_compute_vib_mean(age_cf, lub_cf, press_cf, maint_cf) + vib_noise, vib_spec.min_value, vib_spec.max_value))

    if "temperature" in validated_do:
        temp_cf = validated_do["temperature"]
    else:
        temp_spec = SCHEMA_BY_NAME["temperature"]
        temp_cf = float(np.clip(_compute_temp_mean(press_cf, lub_cf, vib_cf, age_cf) + temp_noise, temp_spec.min_value, temp_spec.max_value))

    cf_det_logit = float(
        compute_structural_failure_logit(
            temp_cf, vib_cf, press_cf, lub_cf, age_cf, failure_intercept=scm.failure_intercept
        )
    )
    cf_p_draws = _sigmoid(cf_det_logit + post_eps)
    cf_fail_draws = (post_u < cf_p_draws).astype(np.float64)

    cf_prob = float(np.mean(cf_fail_draws))
    # Wilson-like / normal-approx or bootstrap CI over posterior Monte Carlo draws
    # Using bootstrap over posterior draws for consistency with effects.py
    boot_rng = np.random.default_rng(seed + 7_919)
    n_boot = 400
    boot_means = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        b_idx = boot_rng.integers(0, n_mc_samples, size=n_mc_samples)
        boot_means[b] = float(np.mean(cf_fail_draws[b_idx]))
    ci_lo, ci_hi = np.percentile(boot_means, [2.5, 97.5])

    intervened_set = set(validated_do.keys())
    mutilated_graph = scm.build_mutilated_graph(intervened_set)
    downstream: set[str] = set()
    for var in intervened_set:
        downstream.update(mutilated_graph.get_descendants(var))
    downstream -= intervened_set
    unaffected = sorted(set(REQUIRED_COLUMNS) - intervened_set - downstream)

    cf_state: dict[str, float] = {
        "temperature": temp_cf,
        "vibration": vib_cf,
        "lubrication_level": lub_cf,
        "operating_pressure": press_cf,
        "maintenance_quality": maint_cf,
        "machine_age": age_cf,
        "failure": cf_prob,
    }
    sensor_deltas = {
        col: float(cf_state[col] - obs[col])
        for col in REQUIRED_COLUMNS
        if col != "failure"
    }

    assumptions = (
        "Exact structural equations of the documented Industrial SCM (model_source='reference_scm').",
        "Additive Gaussian exogenous noise terms (eps_L, eps_V, eps_T) are invariant under hypothetical intervention.",
        "Latent failure noise (eps_F, U_F) is sampled from its exact Bayesian posterior conditioned on observed failure outcome.",
        "Hard isolated intervention do(X = x) replaces X without altering unrelated mechanisms or upstream roots.",
    )
    limitations = (
        "Counterfactual predictions depend on structural equations that cannot be verified from observational data alone.",
        "If an observed continuous sensor sits at a physical clipping boundary, its abducted noise is boundary-censored and only partially identifiable.",
        "Monte Carlo uncertainty intervals capture posterior abduction uncertainty for the binary failure event, not structural model misspecification.",
    )

    return CounterfactualResult(
        model_source=scm.model_source,
        factual=obs,
        counterfactual=cf_state,
        sensor_deltas=sensor_deltas,
        interventions=validated_do,
        affected_downstream=tuple(sorted(downstream)),
        unaffected_variables=tuple(unaffected),
        factual_failure=fail_f,
        factual_structural_prob=factual_structural_prob,
        counterfactual_failure_prob=cf_prob,
        counterfactual_prob_ci_lower=float(ci_lo),
        counterfactual_prob_ci_upper=float(ci_hi),
        probability_change=float(cf_prob - float(fail_f)),
        abducted_noise=AbductedNoise(
            lub_noise=float(lub_noise),
            vib_noise=float(vib_noise),
            temp_noise=float(temp_noise),
            factual_structural_failure_prob=factual_structural_prob,
            boundary_censored_variables=tuple(censored),
            posterior_acceptance_rate=mean_likelihood,
        ),
        n_mc_samples=n_mc_samples,
        assumptions=assumptions,
        limitations=limitations,
    )
