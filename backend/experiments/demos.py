"""Reproducible demonstration scenarios for CausalTwin hackathon evaluation.

All outputs are computed live through the actual diagnosis, intervention, and
Pearl 3-step counterfactual engines — nothing is hardcoded.

Run directly:
    .venv/bin/python -m backend.experiments.demos
"""

from __future__ import annotations

import json
from typing import Any, Final

from backend.causal.counterfactual import run_counterfactual
from backend.causal.diagnosis import diagnose_machine
from backend.causal.effects import compare_interventions

DEMO_SCENARIOS: Final[tuple[dict[str, Any], ...]] = (
    {
        "id": "scenario_1_thermal_degradation",
        "title": "Scenario 1: High-Temperature Machine Degradation",
        "description": (
            "An aging hydraulic compressor experiencing severe thermal overload (114.0 °C) "
            "under elevated pressure (8.8 bar) with moderate lubrication degradation."
        ),
        "observation": {
            "temperature": 114.0,
            "vibration": 4.9,
            "lubrication_level": 0.44,
            "operating_pressure": 8.8,
            "maintenance_quality": 0.52,
            "machine_age": 14.5,
            "failure": 1,
        },
        "intervention_comparison": {
            "Active Cooling (65 °C)": {"temperature": 65.0},
            "Reduce Pressure (4.5 bar)": {"operating_pressure": 4.5},
            "Replenish Lubrication (0.90)": {"lubrication_level": 0.90},
        },
        "counterfactual_intervention": {"temperature": 65.0},
    },
    {
        "id": "scenario_2_lubrication_vibration",
        "title": "Scenario 2: Poor Lubrication and Increased Vibration",
        "description": (
            "A mid-life rotating pump suffering from neglected maintenance (0.18), "
            "severe lubricant starvation (0.22), and resulting boundary-friction vibration (7.4 mm/s)."
        ),
        "observation": {
            "temperature": 98.5,
            "vibration": 7.4,
            "lubrication_level": 0.22,
            "operating_pressure": 6.6,
            "maintenance_quality": 0.18,
            "machine_age": 9.2,
            "failure": 1,
        },
        "intervention_comparison": {
            "Replenish Lubrication (0.90)": {"lubrication_level": 0.90},
            "Upgrade Maintenance (0.95)": {"maintenance_quality": 0.95},
            "Active Vibration Damping (1.5 mm/s)": {"vibration": 1.5},
        },
        "counterfactual_intervention": {"lubrication_level": 0.90},
    },
    {
        "id": "scenario_3_multi_factor_compound",
        "title": "Scenario 3: Multi-Factor Compounding Stress",
        "description": (
            "An older unit (16.5 yr) under simultaneous overpressure (10.2 bar), poor maintenance (0.25), "
            "low lubrication (0.30), high vibration (6.8 mm/s), and thermal overload (109.0 °C), "
            "requiring comparison of single-lever vs. combined interventions."
        ),
        "observation": {
            "temperature": 109.0,
            "vibration": 6.8,
            "lubrication_level": 0.30,
            "operating_pressure": 10.2,
            "maintenance_quality": 0.25,
            "machine_age": 16.5,
            "failure": 1,
        },
        "intervention_comparison": {
            "Combined Maintenance + Pressure": {
                "maintenance_quality": 0.95,
                "operating_pressure": 4.5,
            },
            "Active Cooling Only (65 °C)": {"temperature": 65.0},
            "Pressure Derating Only (4.5 bar)": {"operating_pressure": 4.5},
            "Lubrication Only (0.90)": {"lubrication_level": 0.90},
        },
        "counterfactual_intervention": {
            "maintenance_quality": 0.95,
            "operating_pressure": 4.5,
        },
    },
)


def run_demo_scenarios(
    *,
    n_samples: int = 5_000,
    seed: int = 42,
    n_bootstrap: int = 300,
    n_mc_samples: int = 2_000,
) -> list[dict[str, Any]]:
    """Execute all three demonstration scenarios live and return structured results."""
    outputs: list[dict[str, Any]] = []

    for spec in DEMO_SCENARIOS:
        obs = spec["observation"]
        diag = diagnose_machine(obs)
        comp = compare_interventions(
            spec["intervention_comparison"],
            n_samples=n_samples,
            seed=seed,
            n_bootstrap=n_bootstrap,
        )
        cf = run_counterfactual(
            obs,
            spec["counterfactual_intervention"],
            n_mc_samples=n_mc_samples,
            seed=seed,
        )

        outputs.append(
            {
                "id": spec["id"],
                "title": spec["title"],
                "description": spec["description"],
                "initial_condition": obs,
                "diagnosis": {
                    "estimated_failure_prob": round(diag.estimated_failure_prob, 4),
                    "risk_tier": diag.risk_tier,
                    "primary_driver": diag.primary_driver,
                    "active_thresholds": list(diag.active_thresholds),
                    "logit_contributions": {k: round(v, 4) for k, v in diag.logit_contributions.items()},
                    "explanation": diag.explanation,
                    "uncertainty_note": diag.uncertainty_note,
                },
                "intervention_comparison": [
                    {
                        "scenario": e.scenario_name,
                        "interventions": e.interventions,
                        "baseline_failure_prob": round(e.baseline_failure_prob, 4),
                        "interventional_failure_prob": round(e.interventional_failure_prob, 4),
                        "ate": round(e.ate, 4),
                        "ate_ci_95": [round(e.ate_ci.lower, 4), round(e.ate_ci.upper, 4)],
                        "risk_reduction_pct": round(e.risk_reduction_pct, 2),
                        "rr_ci_95": [
                            round(e.risk_reduction_ci.lower, 2),
                            round(e.risk_reduction_ci.upper, 2),
                        ],
                    }
                    for e in comp.effects
                ],
                "counterfactual": {
                    "interventions": cf.interventions,
                    "factual_failure": cf.factual_failure,
                    "factual_structural_prob": round(cf.factual_structural_prob, 4),
                    "counterfactual_failure_prob": round(cf.counterfactual_failure_prob, 4),
                    "counterfactual_ci_95": [
                        round(cf.counterfactual_prob_ci_lower, 4),
                        round(cf.counterfactual_prob_ci_upper, 4),
                    ],
                    "counterfactual_sensors": {
                        k: round(v, 3) for k, v in cf.counterfactual.items() if k != "failure"
                    },
                    "sensor_deltas": {k: round(v, 3) for k, v in cf.sensor_deltas.items()},
                    "abducted_noise": {
                        "lub_noise": round(cf.abducted_noise.lub_noise, 4),
                        "vib_noise": round(cf.abducted_noise.vib_noise, 4),
                        "temp_noise": round(cf.abducted_noise.temp_noise, 4),
                        "boundary_censored": list(cf.abducted_noise.boundary_censored_variables),
                    },
                },
            }
        )

    return outputs


if __name__ == "__main__":
    print(json.dumps(run_demo_scenarios(), indent=2))
