"""Structural Causal Model (SCM) and do-operator intervention engine for CausalTwin.

Implements Pearl's ``do(X = x)`` graph-surgery semantics on the documented
industrial failure Structural Causal Model (``docs/CAUSAL_GROUND_TRUTH.md``):
- Incoming causal edges to any intervened variable ``X`` are removed (mutilated DAG).
- The structural equation for ``X`` is replaced by the constant intervention value ``x``.
- All downstream descendants of ``X`` are recomputed in topological order using
  the same underlying exogenous random draws (common random numbers).
- Upstream and non-descendant variables remain untouched.

Important scientific distinction:
- This module operates on the documented synthetic reference SCM
  (``model_source='reference_scm'``), NOT on an observationally discovered graph.
- Observational discovery alone does not supply structural equations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Mapping

import numpy as np
import pandas as pd

from backend.causal.graph import CausalGraph, build_reference_causal_graph
from backend.data.schema import (
    DEFAULT_FAILURE_INTERCEPT,
    DEFAULT_SAMPLE_SIZE,
    DEFAULT_SEED,
    REQUIRED_COLUMNS,
    SCHEMA_BY_NAME,
    _sigmoid,
    validate_dataset,
)

INTERVENABLE_VARIABLES: Final[tuple[str, ...]] = (
    "temperature",
    "vibration",
    "lubrication_level",
    "operating_pressure",
    "maintenance_quality",
)


def compute_lubrication_mean(
    machine_age: float | np.ndarray,
    maintenance_quality: float | np.ndarray,
    operating_pressure: float | np.ndarray,
) -> float | np.ndarray:
    """Authoritative deterministic mean equation for ``lubrication_level``."""
    return (
        0.32
        + 0.58 * maintenance_quality
        - 0.14 * np.power(machine_age / 20.0, 1.5)
        - 0.012 * (operating_pressure - 6.0)
    )


def compute_vibration_mean(
    machine_age: float | np.ndarray,
    lubrication_level: float | np.ndarray,
    operating_pressure: float | np.ndarray,
    maintenance_quality: float | np.ndarray,
) -> float | np.ndarray:
    """Authoritative deterministic mean equation for ``vibration``."""
    return (
        1.20
        + 2.60 * np.square(machine_age / 20.0)
        + 4.80 * np.exp(-3.80 * lubrication_level)
        + 0.35 * (operating_pressure - 4.0)
        - 1.10 * maintenance_quality
        + 0.18 * (1.0 - lubrication_level) * operating_pressure
    )


def compute_temperature_mean(
    operating_pressure: float | np.ndarray,
    lubrication_level: float | np.ndarray,
    vibration: float | np.ndarray,
    machine_age: float | np.ndarray,
) -> float | np.ndarray:
    """Authoritative deterministic mean equation for ``temperature``."""
    return (
        42.0
        + 3.20 * operating_pressure
        + 28.0 * np.square(1.0 - lubrication_level)
        + 2.80 * vibration
        + 0.45 * machine_age
        + 1.40 * (1.0 - lubrication_level) * operating_pressure
    )


def compute_failure_logit_components(
    temperature: float | np.ndarray,
    vibration: float | np.ndarray,
    operating_pressure: float | np.ndarray,
    lubrication_level: float | np.ndarray,
    machine_age: float | np.ndarray,
) -> dict[str, float | np.ndarray]:
    """Authoritative per-parent structural failure-logit contributions."""
    return {
        "temperature": (
            0.085 * (temperature - 90.0)
            + 0.0022 * np.square(np.maximum(0.0, temperature - 95.0))
        ),
        "vibration": (
            0.45 * (vibration - 4.5)
            + 0.08 * np.square(np.maximum(0.0, vibration - 5.5))
        ),
        "operating_pressure": 0.25 * np.maximum(0.0, operating_pressure - 8.5),
        "lubrication_level": 2.20 * np.maximum(0.0, 0.35 - lubrication_level),
        "machine_age": 0.05 * (machine_age - 10.0),
    }


def compute_structural_failure_logit(
    temperature: float | np.ndarray,
    vibration: float | np.ndarray,
    operating_pressure: float | np.ndarray,
    lubrication_level: float | np.ndarray,
    machine_age: float | np.ndarray,
    *,
    failure_intercept: float = DEFAULT_FAILURE_INTERCEPT,
) -> float | np.ndarray:
    """Authoritative deterministic structural failure logit (excluding ``eps_F``)."""
    terms = compute_failure_logit_components(
        temperature, vibration, operating_pressure, lubrication_level, machine_age
    )
    return (
        failure_intercept
        + terms["temperature"]
        + terms["vibration"]
        + terms["operating_pressure"]
        + terms["lubrication_level"]
        + terms["machine_age"]
    )


class InterventionError(ValueError):
    """Raised when an intervention specification or SCM simulation input is invalid."""


@dataclass(frozen=True)
class InterventionSpec:
    """Validated specification for a single ``do(variable = value)`` intervention."""

    variable: str
    value: float

    def __post_init__(self) -> None:
        validate_intervention_value(self.variable, self.value)


@dataclass(frozen=True)
class ExogenousState:
    """Shared exogenous random draws enabling paired baseline vs. intervention simulation."""

    n_samples: int
    seed: int
    machine_age: np.ndarray
    maintenance_quality: np.ndarray
    operating_pressure: np.ndarray
    lub_noise: np.ndarray
    vib_noise: np.ndarray
    temp_noise: np.ndarray
    fail_noise: np.ndarray
    fail_uniform: np.ndarray


@dataclass(frozen=True)
class SimulationResult:
    """Output of simulating the Industrial SCM under baseline or ``do(X = x)``."""

    model_source: str
    df: pd.DataFrame
    failure_probabilities: np.ndarray
    applied_interventions: dict[str, float]
    affected_downstream: tuple[str, ...]
    unaffected_variables: tuple[str, ...]
    mutilated_graph: CausalGraph


def validate_intervention_value(variable: str, value: float) -> float:
    """Validate that ``variable`` is intervenable and ``value`` is finite and in-range."""
    if not isinstance(variable, str) or variable not in INTERVENABLE_VARIABLES:
        raise InterventionError(
            f"Unsupported intervention variable '{variable}'. "
            f"Supported variables: {INTERVENABLE_VARIABLES}."
        )
    if isinstance(value, bool) or not isinstance(value, (int, float, np.number)):
        raise InterventionError(
            f"Intervention value for '{variable}' must be numeric, got {type(value).__name__}."
        )
    numeric_val = float(value)
    if not np.isfinite(numeric_val):
        raise InterventionError(
            f"Intervention value for '{variable}' must be finite, got {value}."
        )
    spec = SCHEMA_BY_NAME[variable]
    if not (spec.min_value <= numeric_val <= spec.max_value):
        raise InterventionError(
            f"Intervention value {numeric_val} for '{variable}' is outside valid physical "
            f"range [{spec.min_value}, {spec.max_value}] ({spec.unit})."
        )
    return numeric_val


def validate_interventions(interventions: Mapping[str, float] | None) -> dict[str, float]:
    """Validate a mapping of ``{variable: value}`` interventions."""
    if interventions is None:
        return {}
    if not isinstance(interventions, Mapping):
        raise InterventionError(
            f"interventions must be a mapping of {{variable: value}}, got {type(interventions).__name__}."
        )
    return {var: validate_intervention_value(var, val) for var, val in interventions.items()}


def sample_exogenous_state(
    n_samples: int = DEFAULT_SAMPLE_SIZE,
    seed: int = DEFAULT_SEED,
) -> ExogenousState:
    """Draw exogenous roots and independent structural noise terms reproducibly.

    The RNG draw order matches ``backend.data.generator.generate_industrial_dataset``
    exactly so that baseline SCM simulation with no interventions reproduces the
    synthetic dataset bit-for-bit.
    """
    if not isinstance(n_samples, int) or isinstance(n_samples, bool) or n_samples < 1:
        raise InterventionError(f"n_samples must be a positive integer, got {n_samples!r}.")
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise InterventionError(f"seed must be an integer, got {seed!r}.")

    rng = np.random.default_rng(seed)

    age_spec = SCHEMA_BY_NAME["machine_age"]
    machine_age = np.clip(
        rng.beta(2.2, 2.8, size=n_samples) * 20.0,
        age_spec.min_value,
        age_spec.max_value,
    )

    maint_spec = SCHEMA_BY_NAME["maintenance_quality"]
    maintenance_quality = np.clip(
        rng.beta(5.0, 2.2, size=n_samples),
        maint_spec.min_value,
        maint_spec.max_value,
    )

    press_spec = SCHEMA_BY_NAME["operating_pressure"]
    operating_pressure = np.clip(
        rng.normal(loc=6.0, scale=1.6, size=n_samples),
        press_spec.min_value,
        press_spec.max_value,
    )

    lub_noise = rng.normal(loc=0.0, scale=0.06, size=n_samples)
    vib_noise = rng.normal(loc=0.0, scale=0.55, size=n_samples)
    temp_noise = rng.normal(loc=0.0, scale=3.5, size=n_samples)
    fail_noise = rng.normal(loc=0.0, scale=0.35, size=n_samples)
    fail_uniform = rng.random(size=n_samples)

    return ExogenousState(
        n_samples=n_samples,
        seed=seed,
        machine_age=machine_age,
        maintenance_quality=maintenance_quality,
        operating_pressure=operating_pressure,
        lub_noise=lub_noise,
        vib_noise=vib_noise,
        temp_noise=temp_noise,
        fail_noise=fail_noise,
        fail_uniform=fail_uniform,
    )


class IndustrialSCM:
    """Reference Structural Causal Model supporting exact ``do(X = x)`` interventions."""

    model_source: Final[str] = "reference_scm"

    def __init__(self, *, failure_intercept: float = DEFAULT_FAILURE_INTERCEPT) -> None:
        if isinstance(failure_intercept, bool) or not isinstance(
            failure_intercept, (int, float, np.number)
        ):
            raise InterventionError(
                f"failure_intercept must be numeric, got {type(failure_intercept).__name__}."
            )
        intercept_val = float(failure_intercept)
        if not np.isfinite(intercept_val):
            raise InterventionError(
                f"failure_intercept must be finite, got {failure_intercept}."
            )
        self.failure_intercept = intercept_val
        self.reference_graph: CausalGraph = build_reference_causal_graph()

    def build_mutilated_graph(self, intervened_vars: set[str]) -> CausalGraph:
        """Construct the post-surgery DAG with all incoming edges to intervened nodes removed."""
        surviving_edges = [
            edge for edge in self.reference_graph.edges if edge.target not in intervened_vars
        ]
        label = (
            f"Mutilated Industrial DAG do({', '.join(sorted(intervened_vars))})"
            if intervened_vars
            else "Baseline Industrial Reference DAG"
        )
        return CausalGraph(
            nodes=self.reference_graph.nodes,
            edges=surviving_edges,
            name=label,
            provenance="reference",
            allow_cycles=False,
        )

    def simulate(
        self,
        exogenous_state: ExogenousState,
        interventions: Mapping[str, float] | None = None,
        *,
        validate: bool = True,
    ) -> SimulationResult:
        """Evaluate the SCM in topological order under optional ``do(X = x)`` interventions.

        Args:
            exogenous_state: Pre-sampled exogenous roots and noise terms.
            interventions: Optional mapping ``{variable: value}`` specifying ``do(X = x)``.
            validate: Whether to run dataset schema validation on the simulated output.

        Returns:
            ``SimulationResult`` containing the simulated DataFrame, structural
            failure probabilities, affected/unaffected variables, and mutilated DAG.
        """
        validated = validate_interventions(interventions)
        n = exogenous_state.n_samples

        # 1. Exogenous roots (machine_age is never intervened on)
        machine_age = exogenous_state.machine_age.copy()

        if "maintenance_quality" in validated:
            maintenance_quality = np.full(n, validated["maintenance_quality"], dtype=np.float64)
        else:
            maintenance_quality = exogenous_state.maintenance_quality.copy()

        if "operating_pressure" in validated:
            operating_pressure = np.full(n, validated["operating_pressure"], dtype=np.float64)
        else:
            operating_pressure = exogenous_state.operating_pressure.copy()

        # 2. Lubrication level
        if "lubrication_level" in validated:
            lubrication_level = np.full(n, validated["lubrication_level"], dtype=np.float64)
        else:
            lub_spec = SCHEMA_BY_NAME["lubrication_level"]
            lubrication_level = np.clip(
                compute_lubrication_mean(machine_age, maintenance_quality, operating_pressure)
                + exogenous_state.lub_noise,
                lub_spec.min_value,
                lub_spec.max_value,
            )

        # 3. Vibration
        if "vibration" in validated:
            vibration = np.full(n, validated["vibration"], dtype=np.float64)
        else:
            vib_spec = SCHEMA_BY_NAME["vibration"]
            vibration = np.clip(
                compute_vibration_mean(
                    machine_age, lubrication_level, operating_pressure, maintenance_quality
                )
                + exogenous_state.vib_noise,
                vib_spec.min_value,
                vib_spec.max_value,
            )

        # 4. Temperature
        if "temperature" in validated:
            temperature = np.full(n, validated["temperature"], dtype=np.float64)
        else:
            temp_spec = SCHEMA_BY_NAME["temperature"]
            temperature = np.clip(
                compute_temperature_mean(
                    operating_pressure, lubrication_level, vibration, machine_age
                )
                + exogenous_state.temp_noise,
                temp_spec.min_value,
                temp_spec.max_value,
            )

        # 5. Failure probability & binary outcome
        failure_logit = (
            compute_structural_failure_logit(
                temperature,
                vibration,
                operating_pressure,
                lubrication_level,
                machine_age,
                failure_intercept=self.failure_intercept,
            )
            + exogenous_state.fail_noise
        )
        failure_prob = _sigmoid(failure_logit)
        failure = (exogenous_state.fail_uniform < failure_prob).astype(np.int64)

        df = pd.DataFrame(
            {
                "temperature": temperature,
                "vibration": vibration,
                "lubrication_level": lubrication_level,
                "operating_pressure": operating_pressure,
                "maintenance_quality": maintenance_quality,
                "machine_age": machine_age,
                "failure": failure,
            },
            columns=list(REQUIRED_COLUMNS),
        )

        if validate:
            validate_dataset(df)

        intervened_set = set(validated.keys())
        mutilated_graph = self.build_mutilated_graph(intervened_set)

        downstream: set[str] = set()
        for var in intervened_set:
            downstream.update(mutilated_graph.get_descendants(var))
        downstream -= intervened_set

        unaffected = sorted(
            set(REQUIRED_COLUMNS) - intervened_set - downstream
        )

        return SimulationResult(
            model_source=self.model_source,
            df=df,
            failure_probabilities=failure_prob,
            applied_interventions=validated,
            affected_downstream=tuple(sorted(downstream)),
            unaffected_variables=tuple(unaffected),
            mutilated_graph=mutilated_graph,
        )

    def apply_do(
        self,
        interventions: Mapping[str, float],
        *,
        n_samples: int = DEFAULT_SAMPLE_SIZE,
        seed: int = DEFAULT_SEED,
    ) -> SimulationResult:
        """Convenience method to sample exogenous state and apply ``do(interventions)``."""
        exo = sample_exogenous_state(n_samples=n_samples, seed=seed)
        return self.simulate(exo, interventions=interventions)
