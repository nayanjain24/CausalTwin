"""Synthetic industrial failure data generator for CausalTwin.

Generates reproducible, physically grounded synthetic telemetry observations from
a known Structural Causal Model (SCM) documented in ``docs/CAUSAL_GROUND_TRUTH.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import numpy as np
import pandas as pd

from backend.data.schema import REQUIRED_COLUMNS, SCHEMA_BY_NAME, validate_dataset

DEFAULT_SAMPLE_SIZE: Final[int] = 10_000
DEFAULT_SEED: Final[int] = 42


@dataclass(frozen=True)
class GeneratorConfig:
    """Configuration for the synthetic industrial failure data generator."""

    n_samples: int = DEFAULT_SAMPLE_SIZE
    seed: int = DEFAULT_SEED
    failure_intercept: float = -1.65
    validate: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.n_samples, int) or isinstance(self.n_samples, bool):
            raise TypeError(f"n_samples must be an integer, got {type(self.n_samples).__name__}.")
        if self.n_samples < 1:
            raise ValueError(f"n_samples must be >= 1, got {self.n_samples}.")
        if not isinstance(self.seed, int) or isinstance(self.seed, bool):
            raise TypeError(f"seed must be an integer, got {type(self.seed).__name__}.")


def _sigmoid(x: np.ndarray) -> np.ndarray:
    """Numerically stable logistic sigmoid function."""
    clipped = np.clip(x, -60.0, 60.0)
    return 1.0 / (1.0 + np.exp(-clipped))


def generate_industrial_dataset(
    n_samples: int = DEFAULT_SAMPLE_SIZE,
    seed: int = DEFAULT_SEED,
    *,
    failure_intercept: float = -1.65,
    validate: bool = True,
) -> pd.DataFrame:
    """Generate a synthetic industrial machine operation and failure dataset.

    Causal DAG (topological order):
      1. Exogenous root variables:
         - ``machine_age`` (years)
         - ``maintenance_quality`` (0..1 score)
         - ``operating_pressure`` (bar)
      2. Intermediate physical state variables:
         - ``lubrication_level`` <- (maintenance_quality, machine_age, operating_pressure)
         - ``vibration`` <- (machine_age, lubrication_level, operating_pressure, maintenance_quality)
         - ``temperature`` <- (operating_pressure, lubrication_level, vibration, machine_age)
      3. Outcome variable:
         - ``failure`` <- (temperature, vibration, operating_pressure, lubrication_level, machine_age)

    Args:
        n_samples: Number of machine observations to generate (default: 10,000).
        seed: Random seed for reproducible generation (default: 42).
        failure_intercept: Logistic intercept controlling baseline failure rate.
        validate: Whether to run schema and range validation before returning.

    Returns:
        A validated ``pandas.DataFrame`` with columns defined in ``REQUIRED_COLUMNS``.
    """
    config = GeneratorConfig(
        n_samples=n_samples,
        seed=seed,
        failure_intercept=failure_intercept,
        validate=validate,
    )
    rng = np.random.default_rng(config.seed)
    n = config.n_samples

    # 1. Exogenous root causes
    age_spec = SCHEMA_BY_NAME["machine_age"]
    machine_age = np.clip(
        rng.beta(2.2, 2.8, size=n) * 20.0,
        age_spec.min_value,
        age_spec.max_value,
    )

    maint_spec = SCHEMA_BY_NAME["maintenance_quality"]
    maintenance_quality = np.clip(
        rng.beta(5.0, 2.2, size=n),
        maint_spec.min_value,
        maint_spec.max_value,
    )

    press_spec = SCHEMA_BY_NAME["operating_pressure"]
    operating_pressure = np.clip(
        rng.normal(loc=6.0, scale=1.6, size=n),
        press_spec.min_value,
        press_spec.max_value,
    )

    # 2. Lubrication level (nonlinear age wear + maintenance restoration + pressure depletion)
    lub_spec = SCHEMA_BY_NAME["lubrication_level"]
    lub_noise = rng.normal(loc=0.0, scale=0.06, size=n)
    lubrication_level = np.clip(
        0.32
        + 0.58 * maintenance_quality
        - 0.14 * np.power(machine_age / 20.0, 1.5)
        - 0.012 * (operating_pressure - 6.0)
        + lub_noise,
        lub_spec.min_value,
        lub_spec.max_value,
    )

    # 3. Vibration (quadratic age wear + exponential low-lubrication friction + pressure interaction)
    vib_spec = SCHEMA_BY_NAME["vibration"]
    vib_noise = rng.normal(loc=0.0, scale=0.55, size=n)
    vibration = np.clip(
        1.20
        + 2.60 * np.square(machine_age / 20.0)
        + 4.80 * np.exp(-3.80 * lubrication_level)
        + 0.35 * (operating_pressure - 4.0)
        - 1.10 * maintenance_quality
        + 0.18 * (1.0 - lubrication_level) * operating_pressure
        + vib_noise,
        vib_spec.min_value,
        vib_spec.max_value,
    )

    # 4. Temperature (pressure load + quadratic dry-friction heating + vibration heat + age cooling loss)
    temp_spec = SCHEMA_BY_NAME["temperature"]
    temp_noise = rng.normal(loc=0.0, scale=3.5, size=n)
    temperature = np.clip(
        42.0
        + 3.20 * operating_pressure
        + 28.0 * np.square(1.0 - lubrication_level)
        + 2.80 * vibration
        + 0.45 * machine_age
        + 1.40 * (1.0 - lubrication_level) * operating_pressure
        + temp_noise,
        temp_spec.min_value,
        temp_spec.max_value,
    )

    # 5. Failure event (nonlinear thermal/vibration overload + overpressure + dry seizure + fatigue)
    fail_noise = rng.normal(loc=0.0, scale=0.35, size=n)
    failure_logit = (
        config.failure_intercept
        + 0.085 * (temperature - 90.0)
        + 0.0022 * np.square(np.maximum(0.0, temperature - 95.0))
        + 0.45 * (vibration - 4.5)
        + 0.08 * np.square(np.maximum(0.0, vibration - 5.5))
        + 0.25 * np.maximum(0.0, operating_pressure - 8.5)
        + 2.20 * np.maximum(0.0, 0.35 - lubrication_level)
        + 0.05 * (machine_age - 10.0)
        + fail_noise
    )
    failure_prob = _sigmoid(failure_logit)
    failure = (rng.random(size=n) < failure_prob).astype(np.int64)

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

    if config.validate:
        validate_dataset(df)

    return df
