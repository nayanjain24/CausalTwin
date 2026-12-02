"""Schema definitions and validation utilities for CausalTwin industrial telemetry datasets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ColumnSpec:
    """Metadata and valid domain specification for a dataset column."""

    name: str
    unit: str
    dtype_kind: str  # "float" or "binary"
    min_value: float
    max_value: float
    description: str


DATASET_SCHEMA: Final[tuple[ColumnSpec, ...]] = (
    ColumnSpec(
        name="temperature",
        unit="degC",
        dtype_kind="float",
        min_value=20.0,
        max_value=150.0,
        description="Operating housing/bearing temperature in degrees Celsius.",
    ),
    ColumnSpec(
        name="vibration",
        unit="mm/s",
        dtype_kind="float",
        min_value=0.1,
        max_value=25.0,
        description="RMS vibration velocity in millimeters per second.",
    ),
    ColumnSpec(
        name="lubrication_level",
        unit="ratio",
        dtype_kind="float",
        min_value=0.05,
        max_value=1.0,
        description="Normalized lubrication film and reservoir health index (0.05 to 1.0).",
    ),
    ColumnSpec(
        name="operating_pressure",
        unit="bar",
        dtype_kind="float",
        min_value=1.0,
        max_value=12.0,
        description="Operating hydraulic/process pressure in bar.",
    ),
    ColumnSpec(
        name="maintenance_quality",
        unit="score",
        dtype_kind="float",
        min_value=0.0,
        max_value=1.0,
        description="Normalized maintenance execution quality score (0.0 to 1.0).",
    ),
    ColumnSpec(
        name="machine_age",
        unit="years",
        dtype_kind="float",
        min_value=0.0,
        max_value=20.0,
        description="Machine service age in years.",
    ),
    ColumnSpec(
        name="failure",
        unit="binary",
        dtype_kind="binary",
        min_value=0.0,
        max_value=1.0,
        description="Binary failure event indicator (0 = normal operation, 1 = failure).",
    ),
)

REQUIRED_COLUMNS: Final[tuple[str, ...]] = tuple(spec.name for spec in DATASET_SCHEMA)
SCHEMA_BY_NAME: Final[dict[str, ColumnSpec]] = {spec.name: spec for spec in DATASET_SCHEMA}
DEFAULT_SAMPLE_SIZE: Final[int] = 10_000
DEFAULT_SEED: Final[int] = 42
DEFAULT_FAILURE_INTERCEPT: Final[float] = -1.65


def _sigmoid(x: np.ndarray) -> np.ndarray:
    """Numerically stable logistic sigmoid function."""
    clipped = np.clip(x, -60.0, 60.0)
    return 1.0 / (1.0 + np.exp(-clipped))


class DatasetValidationError(ValueError):
    """Raised when an industrial telemetry DataFrame violates the CausalTwin schema."""


def validate_dataset(df: pd.DataFrame) -> None:
    """Validate that a DataFrame conforms to the CausalTwin industrial dataset schema.

    Checks performed:
    - Input is a non-empty Pandas DataFrame.
    - All required columns are present and no unexpected columns exist.
    - No missing (NaN/None) or infinite (+/-inf) values exist.
    - All columns are numeric and within their physically valid ranges.
    - The ``failure`` column contains only binary integer values {0, 1}.

    Raises:
        DatasetValidationError: If any validation check fails.
    """
    if not isinstance(df, pd.DataFrame):
        raise DatasetValidationError(f"Expected a pandas DataFrame, got {type(df).__name__}.")

    if df.empty:
        raise DatasetValidationError("Dataset must contain at least one observation.")

    actual_cols = set(df.columns)
    expected_cols = set(REQUIRED_COLUMNS)
    missing_cols = expected_cols - actual_cols
    extra_cols = actual_cols - expected_cols

    if missing_cols:
        raise DatasetValidationError(f"Missing required columns: {sorted(missing_cols)}")
    if extra_cols:
        raise DatasetValidationError(f"Unexpected columns present: {sorted(extra_cols)}")

    for spec in DATASET_SCHEMA:
        series = df[spec.name]

        if pd.api.types.is_bool_dtype(series) or not pd.api.types.is_numeric_dtype(series):
            raise DatasetValidationError(
                f"Column '{spec.name}' must be numeric, got dtype '{series.dtype}'."
            )

        if series.isna().any():
            raise DatasetValidationError(f"Column '{spec.name}' contains missing (NaN) values.")

        values = series.to_numpy(dtype=np.float64, copy=False)
        if not np.all(np.isfinite(values)):
            raise DatasetValidationError(f"Column '{spec.name}' contains infinite values.")

        col_min = float(np.min(values))
        col_max = float(np.max(values))
        if col_min < spec.min_value or col_max > spec.max_value:
            raise DatasetValidationError(
                f"Column '{spec.name}' values [{col_min}, {col_max}] fall outside "
                f"allowed range [{spec.min_value}, {spec.max_value}]."
            )

        if spec.dtype_kind == "binary":
            if not pd.api.types.is_integer_dtype(series):
                raise DatasetValidationError(
                    f"Binary column '{spec.name}' must have an integer dtype, got '{series.dtype}'."
                )
            unique_vals = set(series.unique().tolist())
            if not unique_vals.issubset({0, 1}):
                raise DatasetValidationError(
                    f"Binary column '{spec.name}' must contain only {{0, 1}}, found {sorted(unique_vals)}."
                )
