"""Failure diagnosis and intervention recommendation utilities for CausalTwin.

Strictly separates:
1. Observational statistical associations (Spearman correlation and partial
   correlation with ``failure``) — NEVER presented as causal proof.
2. Reference-SCM causal evidence (structural failure-logit contributions and
   interventional ATE/risk-reduction estimates under ``do(X = x)``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Mapping

import numpy as np
import pandas as pd

from backend.causal.counterfactual import compute_structural_failure_logit
from backend.causal.effects import (
    InterventionComparison,
    compare_interventions,
)
from backend.causal.graph import build_reference_causal_graph
from backend.causal.intervention import _sigmoid
from backend.causal.validation import _rank_partial_correlation
from backend.data.schema import DEFAULT_FAILURE_INTERCEPT, REQUIRED_COLUMNS, validate_dataset

# Default engineering target setpoints for standardized intervention ranking
DEFAULT_RECOMMENDATION_SCENARIOS: Final[dict[str, dict[str, float]]] = {
    "Upgrade Maintenance Quality (0.95)": {"maintenance_quality": 0.95},
    "Replenish Lubrication Film (0.90)": {"lubrication_level": 0.90},
    "Reduce Operating Pressure (4.5 bar)": {"operating_pressure": 4.5},
    "Active Vibration Damping (1.5 mm/s)": {"vibration": 1.5},
    "Active Thermal Cooling (65.0 °C)": {"temperature": 65.0},
    "Combined Maintenance + Pressure Control": {
        "maintenance_quality": 0.95,
        "operating_pressure": 4.5,
    },
}

RECOMMENDATION_RATIONALE: Final[dict[str, str]] = {
    "Upgrade Maintenance Quality (0.95)": (
        "Upstream root-cause lever: improves lubrication film health and reduces mechanical "
        "vibration, propagating indirectly through temperature to lower failure probability."
    ),
    "Replenish Lubrication Film (0.90)": (
        "Intermediate physical lever: eliminates dry-friction heating and boundary-friction "
        "vibration spikes while removing direct lubricant-starvation seizure risk."
    ),
    "Reduce Operating Pressure (4.5 bar)": (
        "Exogenous load lever: lowers direct overpressure stress (>8.5 bar), reduces thermal "
        "load, and mitigates high-pressure/low-lubrication interaction wear."
    ),
    "Active Vibration Damping (1.5 mm/s)": (
        "Mid-chain mechanical intervention: cuts direct vibration fatigue risk and reduces "
        "bearing heat dissipation, though upstream wear and lubrication remain unchanged."
    ),
    "Active Thermal Cooling (65.0 °C)": (
        "Downstream symptom intervention: directly suppresses thermal overload failure risk "
        "without altering upstream vibration, lubrication degradation, or pressure load."
    ),
    "Combined Maintenance + Pressure Control": (
        "Multi-lever root-cause strategy: simultaneously improves maintenance quality and "
        "reduces process load across all upstream causal pathways."
    ),
}

RECOMMENDATION_LIMITATIONS: Final[dict[str, str]] = {
    "Upgrade Maintenance Quality (0.95)": (
        "Assumes maintenance procedures can consistently achieve a 0.95 quality score across the fleet; "
        "requires downtime scheduling and skilled technician availability."
    ),
    "Replenish Lubrication Film (0.90)": (
        "Sustaining 0.90 lubrication on older machines with worn seals requires frequent replenishment "
        "or seal replacement not modeled in this static SCM."
    ),
    "Reduce Operating Pressure (4.5 bar)": (
        "Reducing operating pressure may lower process throughput or violate downstream production "
        "requirements; economic trade-offs are outside the SCM."
    ),
    "Active Vibration Damping (1.5 mm/s)": (
        "Clamping vibration to 1.5 mm/s via external damping does not repair underlying bearing wear "
        "or lubricant depletion."
    ),
    "Active Thermal Cooling (65.0 °C)": (
        "External cooling masks thermal symptoms without resolving mechanical wear or low lubrication; "
        "idealized constant 65 °C setpoint ignores chiller capacity limits."
    ),
    "Combined Maintenance + Pressure Control": (
        "Requires coordinating both maintenance investment and process-load derating; assumes no "
        "unmodeled interaction costs or actuator compliance gaps."
    ),
}


@dataclass(frozen=True)
class FailureDriverEvidence:
    """Side-by-side observational vs. structural causal evidence for a variable."""

    variable: str
    spearman_corr_with_failure: float
    spearman_p_value: float
    partial_corr_with_failure: float
    partial_p_value: float
    is_direct_causal_parent: bool
    is_indirect_causal_ancestor: bool
    causal_role: str
    expected_polarity: str
    mechanism_summary: str
    observational_caveat: str


@dataclass(frozen=True)
class HighRiskMachineAlert:
    """High-risk machine record identified from dataset telemetry and structural risk."""

    row_index: int
    estimated_failure_prob: float
    observed_failure: int
    risk_tier: str
    primary_driver: str
    active_thresholds: tuple[str, ...]
    temperature: float
    vibration: float
    lubrication_level: float
    operating_pressure: float
    maintenance_quality: float
    machine_age: float


@dataclass(frozen=True)
class MachineDiagnosis:
    """Detailed structural failure-risk decomposition for one machine observation."""

    row_index: int | None
    model_source: str
    observed_failure: int
    estimated_failure_prob: float
    risk_tier: str
    logit_contributions: dict[str, float]
    active_thresholds: tuple[str, ...]
    primary_driver: str
    explanation: str
    uncertainty_note: str


@dataclass(frozen=True)
class FailureDiagnosisReport:
    """Dataset-level failure diagnosis distinguishing association from causal evidence."""

    sample_size: int
    failure_count: int
    failure_rate: float
    high_risk_count: int
    drivers: tuple[FailureDriverEvidence, ...]
    high_risk_alerts: tuple[HighRiskMachineAlert, ...]
    methodology_note: str


@dataclass(frozen=True)
class RankedRecommendation:
    """Ranked intervention recommendation with uncertainty and operational caveats."""

    rank: int
    scenario_name: str
    interventions: dict[str, float]
    baseline_failure_prob: float
    interventional_failure_prob: float
    ate: float
    ate_ci_lower: float
    ate_ci_upper: float
    risk_reduction_pct: float
    rr_ci_lower: float
    rr_ci_upper: float
    affected_downstream: tuple[str, ...]
    rationale: str
    operational_limitation: str


def compute_row_structural_probabilities(
    df: pd.DataFrame,
    *,
    failure_intercept: float = DEFAULT_FAILURE_INTERCEPT,
) -> np.ndarray:
    """Evaluate the deterministic reference-SCM failure probability for every row in ``df``."""
    validate_dataset(df)
    logits = compute_structural_failure_logit(
        df["temperature"].to_numpy(dtype=np.float64),
        df["vibration"].to_numpy(dtype=np.float64),
        df["operating_pressure"].to_numpy(dtype=np.float64),
        df["lubrication_level"].to_numpy(dtype=np.float64),
        df["machine_age"].to_numpy(dtype=np.float64),
        failure_intercept=failure_intercept,
    )
    return np.asarray(_sigmoid(np.asarray(logits, dtype=np.float64)), dtype=np.float64)


def _classify_risk_tier(prob: float) -> str:
    if prob >= 0.35:
        return "critical"
    if prob >= 0.15:
        return "elevated"
    return "nominal"


def _active_threshold_flags(row: Mapping[str, float]) -> tuple[str, ...]:
    flags: list[str] = []
    if row["temperature"] > 95.0:
        flags.append(f"Thermal overload ({row['temperature']:.1f} °C > 95 °C)")
    if row["vibration"] > 5.5:
        flags.append(f"High vibration ({row['vibration']:.2f} mm/s > 5.5 mm/s)")
    if row["operating_pressure"] > 8.5:
        flags.append(f"Overpressure ({row['operating_pressure']:.2f} bar > 8.5 bar)")
    if row["lubrication_level"] < 0.35:
        flags.append(f"Lubricant starvation ({row['lubrication_level']:.2f} < 0.35)")
    return tuple(flags)


def diagnose_machine(
    observation: Mapping[str, float],
    *,
    row_index: int | None = None,
    failure_intercept: float = DEFAULT_FAILURE_INTERCEPT,
) -> MachineDiagnosis:
    """Decompose the structural failure-logit contributions for a single machine."""
    temp = float(observation["temperature"])
    vib = float(observation["vibration"])
    press = float(observation["operating_pressure"])
    lub = float(observation["lubrication_level"])
    age = float(observation["machine_age"])
    maint = float(observation["maintenance_quality"])
    obs_fail = int(observation["failure"])

    contributions: dict[str, float] = {
        "temperature": float(
            0.085 * (temp - 90.0) + 0.0022 * float(np.square(max(0.0, temp - 95.0)))
        ),
        "vibration": float(
            0.45 * (vib - 4.5) + 0.08 * float(np.square(max(0.0, vib - 5.5)))
        ),
        "operating_pressure": float(0.25 * max(0.0, press - 8.5)),
        "lubrication_level": float(2.20 * max(0.0, 0.35 - lub)),
        "machine_age": float(0.05 * (age - 10.0)),
    }
    total_logit = failure_intercept + sum(contributions.values())
    est_prob = float(_sigmoid(np.asarray([total_logit], dtype=np.float64))[0])
    risk_tier = _classify_risk_tier(est_prob)
    thresholds = _active_threshold_flags(observation)

    primary_driver = max(contributions.items(), key=lambda kv: kv[1])[0]
    top_val = contributions[primary_driver]

    if top_val > 0.0:
        explanation = (
            f"Under the reference SCM, '{primary_driver}' contributes the largest positive "
            f"log-odds increase ({top_val:+.2f}) to failure risk (estimated structural P(F=1) = {est_prob:.1%}). "
        )
    else:
        explanation = (
            f"All direct failure parents are currently operating in favorable regimes "
            f"(estimated structural P(F=1) = {est_prob:.1%}). "
        )

    if maint < 0.45:
        explanation += (
            f"Low maintenance_quality ({maint:.2f}) has no direct edge to failure but acts upstream "
            "by degrading lubrication_level and increasing vibration."
        )

    uncertainty_note = (
        "Structural risk decomposition relies on the documented reference SCM equations and omits "
        "unobserved micro-fault noise (eps_F ~ N(0, 0.35^2)); actual failure is stochastic."
    )

    return MachineDiagnosis(
        row_index=row_index,
        model_source="reference_scm",
        observed_failure=obs_fail,
        estimated_failure_prob=est_prob,
        risk_tier=risk_tier,
        logit_contributions=contributions,
        active_thresholds=thresholds,
        primary_driver=primary_driver,
        explanation=explanation,
        uncertainty_note=uncertainty_note,
    )


def diagnose_failure_drivers(
    df: pd.DataFrame,
    *,
    top_k_alerts: int = 15,
    risk_threshold: float = 0.25,
) -> FailureDiagnosisReport:
    """Analyze dataset failure drivers, clearly separating association from causal evidence."""
    validate_dataset(df)
    ref_graph = build_reference_causal_graph()
    direct_parents = set(ref_graph.get_parents("failure"))
    ancestors = ref_graph.get_ancestors("failure")

    feature_cols = [c for c in REQUIRED_COLUMNS if c != "failure"]
    drivers: list[FailureDriverEvidence] = []

    for var in feature_cols:
        sp_r, sp_p = _rank_partial_correlation(df, var, "failure", [])
        others = [c for c in feature_cols if c != var]
        part_r, part_p = _rank_partial_correlation(df, var, "failure", others)

        is_direct = var in direct_parents
        is_indirect = (var in ancestors) and not is_direct

        if is_direct:
            edge = ref_graph.get_edge(var, "failure")
            role = "Direct causal parent of failure (reference DAG)"
            polarity = edge.polarity
            mech = edge.mechanism
        elif is_indirect:
            children = ", ".join(ref_graph.get_children(var))
            role = f"Indirect upstream root cause (mediated via {children})"
            polarity = "-"
            mech = (
                "No direct edge to failure; influences failure 100% indirectly through "
                f"{children} and downstream thermal/mechanical states."
            )
        else:
            role = "Non-ancestor"
            polarity = "unknown"
            mech = "No documented causal path to failure."

        caveat = (
            "Observational correlation/partial correlation is statistical association only; "
            "it can reflect confounding or mediation and does not by itself prove causation."
        )

        drivers.append(
            FailureDriverEvidence(
                variable=var,
                spearman_corr_with_failure=sp_r,
                spearman_p_value=sp_p,
                partial_corr_with_failure=part_r,
                partial_p_value=part_p,
                is_direct_causal_parent=is_direct,
                is_indirect_causal_ancestor=is_indirect,
                causal_role=role,
                expected_polarity=polarity,
                mechanism_summary=mech,
                observational_caveat=caveat,
            )
        )

    drivers.sort(key=lambda d: abs(d.partial_corr_with_failure), reverse=True)

    probs = compute_row_structural_probabilities(df)
    high_risk_mask = probs >= risk_threshold
    high_risk_indices = np.argsort(probs)[::-1]

    alerts: list[HighRiskMachineAlert] = []
    for idx in high_risk_indices[:top_k_alerts]:
        row = df.iloc[int(idx)]
        row_dict = {col: float(row[col]) for col in REQUIRED_COLUMNS}
        diag = diagnose_machine(row_dict, row_index=int(idx))
        alerts.append(
            HighRiskMachineAlert(
                row_index=int(idx),
                estimated_failure_prob=float(probs[int(idx)]),
                observed_failure=int(row["failure"]),
                risk_tier=diag.risk_tier,
                primary_driver=diag.primary_driver,
                active_thresholds=diag.active_thresholds,
                temperature=float(row["temperature"]),
                vibration=float(row["vibration"]),
                lubrication_level=float(row["lubrication_level"]),
                operating_pressure=float(row["operating_pressure"]),
                maintenance_quality=float(row["maintenance_quality"]),
                machine_age=float(row["machine_age"]),
            )
        )

    return FailureDiagnosisReport(
        sample_size=len(df),
        failure_count=int(df["failure"].sum()),
        failure_rate=float(df["failure"].mean()),
        high_risk_count=int(np.sum(high_risk_mask)),
        drivers=tuple(drivers),
        high_risk_alerts=tuple(alerts),
        methodology_note=(
            "Observational metrics (Spearman r and full-set partial r) measure statistical "
            "association in the active dataset. Causal roles and per-machine risk decompositions "
            "come from the documented reference SCM and require interventional validation."
        ),
    )


def recommend_interventions(
    *,
    scenarios: Mapping[str, Mapping[str, float]] | None = None,
    n_samples: int = 5_000,
    seed: int = 42,
    n_bootstrap: int = 300,
) -> tuple[InterventionComparison, tuple[RankedRecommendation, ...]]:
    """Rank supported ``do(X = x)`` interventions using actual SCM simulation and bootstrap CIs."""
    active_scenarios = scenarios if scenarios is not None else DEFAULT_RECOMMENDATION_SCENARIOS
    comparison = compare_interventions(
        active_scenarios,
        n_samples=n_samples,
        seed=seed,
        n_bootstrap=n_bootstrap,
    )

    ranked: list[RankedRecommendation] = []
    for rank_idx, eff in enumerate(comparison.effects, start=1):
        ranked.append(
            RankedRecommendation(
                rank=rank_idx,
                scenario_name=eff.scenario_name,
                interventions=dict(eff.interventions),
                baseline_failure_prob=eff.baseline_failure_prob,
                interventional_failure_prob=eff.interventional_failure_prob,
                ate=eff.ate,
                ate_ci_lower=eff.ate_ci.lower,
                ate_ci_upper=eff.ate_ci.upper,
                risk_reduction_pct=eff.risk_reduction_pct,
                rr_ci_lower=eff.risk_reduction_ci.lower,
                rr_ci_upper=eff.risk_reduction_ci.upper,
                affected_downstream=eff.affected_downstream,
                rationale=RECOMMENDATION_RATIONALE.get(
                    eff.scenario_name,
                    "Estimated via reference-SCM do(X=x) simulation; effectiveness depends on physical model fidelity.",
                ),
                operational_limitation=RECOMMENDATION_LIMITATIONS.get(
                    eff.scenario_name,
                    "Idealized constant intervention setpoint; real actuator dynamics, cost, and model uncertainty apply.",
                ),
            )
        )

    return comparison, tuple(ranked)
