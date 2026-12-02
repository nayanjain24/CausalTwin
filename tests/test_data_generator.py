"""Unit tests for the CausalTwin synthetic industrial failure data generator."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.data.generator import (
    DEFAULT_SAMPLE_SIZE,
    DEFAULT_SEED,
    generate_industrial_dataset,
)
from backend.data.schema import (
    DATASET_SCHEMA,
    REQUIRED_COLUMNS,
    DatasetValidationError,
    validate_dataset,
)


def test_default_dataset_generation() -> None:
    """Generator produces a valid DataFrame with >= 10,000 rows and exact required columns."""
    df = generate_industrial_dataset()
    assert isinstance(df, pd.DataFrame)
    assert len(df) == DEFAULT_SAMPLE_SIZE
    assert len(df) >= 10_000
    assert tuple(df.columns) == REQUIRED_COLUMNS


@pytest.mark.parametrize("n_samples", [1, 50, 500, 10_000, 15_000])
def test_configurable_sample_size(n_samples: int) -> None:
    """Generator respects arbitrary valid sample sizes."""
    df = generate_industrial_dataset(n_samples=n_samples, seed=DEFAULT_SEED)
    assert len(df) == n_samples
    assert tuple(df.columns) == REQUIRED_COLUMNS


@pytest.mark.parametrize("invalid_size", [0, -1, -500])
def test_invalid_sample_size_raises_value_error(invalid_size: int) -> None:
    """Non-positive sample sizes raise ValueError."""
    with pytest.raises(ValueError, match="n_samples"):
        generate_industrial_dataset(n_samples=invalid_size)


@pytest.mark.parametrize("bad_type", [100.5, "100", True, None])
def test_non_integer_sample_size_raises_type_error(bad_type: object) -> None:
    """Non-integer sample sizes raise TypeError."""
    with pytest.raises(TypeError, match="n_samples"):
        generate_industrial_dataset(n_samples=bad_type)  # type: ignore[arg-type]


def test_reproducibility_with_same_seed() -> None:
    """Identical seeds produce bit-for-bit identical DataFrames."""
    df_a = generate_industrial_dataset(n_samples=2_000, seed=12345)
    df_b = generate_industrial_dataset(n_samples=2_000, seed=12345)
    pd.testing.assert_frame_equal(df_a, df_b)


def test_different_seeds_produce_different_datasets() -> None:
    """Distinct seeds produce distinct observations."""
    df_a = generate_industrial_dataset(n_samples=1_000, seed=1)
    df_b = generate_industrial_dataset(n_samples=1_000, seed=2)
    assert not df_a.equals(df_b)


def test_valid_value_ranges_and_dtypes() -> None:
    """All generated columns satisfy their physical bounds and dtypes."""
    df = generate_industrial_dataset(n_samples=10_000, seed=DEFAULT_SEED)
    validate_dataset(df)

    for spec in DATASET_SCHEMA:
        col = df[spec.name]
        assert col.min() >= spec.min_value
        assert col.max() <= spec.max_value
        if spec.dtype_kind == "binary":
            assert set(col.unique().tolist()).issubset({0, 1})
            assert pd.api.types.is_integer_dtype(col)
        else:
            assert pd.api.types.is_float_dtype(col)


def test_no_missing_or_infinite_values() -> None:
    """Generated dataset contains zero NaN, None, or +/-inf values."""
    df = generate_industrial_dataset(n_samples=10_000, seed=DEFAULT_SEED)
    assert not df.isna().any().any()
    numeric_array = df.to_numpy(dtype=np.float64)
    assert np.all(np.isfinite(numeric_array))


def test_failure_event_representation() -> None:
    """Failure events are uncommon yet sufficiently represented for modeling."""
    df = generate_industrial_dataset(n_samples=10_000, seed=DEFAULT_SEED)
    failure_rate = float(df["failure"].mean())
    failure_count = int(df["failure"].sum())

    # Uncommon (< 20%) yet sufficiently represented (>= 2% and >= 200 events in 10k rows)
    assert 0.02 <= failure_rate <= 0.20, f"Unexpected failure rate: {failure_rate:.4f}"
    assert failure_count >= 200
    assert failure_count < len(df)


def test_schema_validation_catches_invalid_data() -> None:
    """validate_dataset rejects missing columns, NaN, inf, and out-of-range values."""
    base_df = generate_industrial_dataset(n_samples=100, seed=7)

    # Missing column
    with pytest.raises(DatasetValidationError, match="Missing required columns"):
        validate_dataset(base_df.drop(columns=["vibration"]))

    # Missing value (NaN)
    df_nan = base_df.copy()
    df_nan.loc[0, "temperature"] = np.nan
    with pytest.raises(DatasetValidationError, match="missing"):
        validate_dataset(df_nan)

    # Infinite value
    df_inf = base_df.copy()
    df_inf.loc[0, "operating_pressure"] = np.inf
    with pytest.raises(DatasetValidationError, match="infinite"):
        validate_dataset(df_inf)

    # Out-of-range value
    df_oor = base_df.copy()
    df_oor.loc[0, "temperature"] = 999.0
    with pytest.raises(DatasetValidationError, match="outside allowed range"):
        validate_dataset(df_oor)

    # Non-binary failure value
    df_bad_fail = base_df.copy()
    df_bad_fail.loc[0, "failure"] = 2
    with pytest.raises(DatasetValidationError, match="outside allowed range|only"):
        validate_dataset(df_bad_fail)
