"""Industrial telemetry schema, validation, and synthetic data generation for CausalTwin."""

from backend.data.generator import (
    DEFAULT_FAILURE_INTERCEPT,
    DEFAULT_SAMPLE_SIZE,
    DEFAULT_SEED,
    GeneratorConfig,
    generate_industrial_dataset,
)
from backend.data.schema import (
    DATASET_SCHEMA,
    REQUIRED_COLUMNS,
    SCHEMA_BY_NAME,
    ColumnSpec,
    DatasetValidationError,
    validate_dataset,
)

__all__ = [
    "ColumnSpec",
    "DATASET_SCHEMA",
    "DEFAULT_FAILURE_INTERCEPT",
    "DEFAULT_SAMPLE_SIZE",
    "DEFAULT_SEED",
    "DatasetValidationError",
    "GeneratorConfig",
    "REQUIRED_COLUMNS",
    "SCHEMA_BY_NAME",
    "generate_industrial_dataset",
    "validate_dataset",
]
