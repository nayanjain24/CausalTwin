"""Synthetic industrial failure data generator for CausalTwin.

Generates reproducible, physically grounded synthetic telemetry observations by
delegating directly to the documented Structural Causal Model (``IndustrialSCM``)
so that observational data generation and interventional simulation share a single
authoritative implementation of the structural equations.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from backend.data.schema import (
    DEFAULT_FAILURE_INTERCEPT,
    DEFAULT_SAMPLE_SIZE,
    DEFAULT_SEED,
)

__all__ = [
    "DEFAULT_FAILURE_INTERCEPT",
    "DEFAULT_SAMPLE_SIZE",
    "DEFAULT_SEED",
    "GeneratorConfig",
    "_sigmoid",
    "generate_industrial_dataset",
]


def _sigmoid(x: np.ndarray) -> np.ndarray:
    """Numerically stable logistic sigmoid function."""
    clipped = np.clip(x, -60.0, 60.0)
    return 1.0 / (1.0 + np.exp(-clipped))


@dataclass(frozen=True)
class GeneratorConfig:
    """Configuration for the synthetic industrial failure data generator."""

    n_samples: int = DEFAULT_SAMPLE_SIZE
    seed: int = DEFAULT_SEED
    failure_intercept: float = DEFAULT_FAILURE_INTERCEPT
    validate: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.n_samples, int) or isinstance(self.n_samples, bool):
            raise TypeError(f"n_samples must be an integer, got {type(self.n_samples).__name__}.")
        if self.n_samples < 1:
            raise ValueError(f"n_samples must be >= 1, got {self.n_samples}.")
        if not isinstance(self.seed, int) or isinstance(self.seed, bool):
            raise TypeError(f"seed must be an integer, got {type(self.seed).__name__}.")
        if isinstance(self.failure_intercept, bool) or not isinstance(
            self.failure_intercept, (int, float, np.number)
        ):
            raise TypeError(
                f"failure_intercept must be numeric, got {type(self.failure_intercept).__name__}."
            )
        if not np.isfinite(float(self.failure_intercept)):
            raise ValueError(
                f"failure_intercept must be finite, got {self.failure_intercept}."
            )


def generate_industrial_dataset(
    n_samples: int = DEFAULT_SAMPLE_SIZE,
    seed: int = DEFAULT_SEED,
    *,
    failure_intercept: float = DEFAULT_FAILURE_INTERCEPT,
    validate: bool = True,
) -> pd.DataFrame:
    """Generate a synthetic industrial machine operation and failure dataset.

    Evaluates the baseline (non-intervened) ``IndustrialSCM`` in topological order:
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
    # Local import avoids package-level circular import when backend.causal is imported before backend.data
    from backend.causal.intervention import IndustrialSCM, sample_exogenous_state

    exo = sample_exogenous_state(n_samples=config.n_samples, seed=config.seed)
    scm = IndustrialSCM(failure_intercept=config.failure_intercept)
    return scm.simulate(exo, interventions=None, validate=config.validate).df
