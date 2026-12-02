"""Pydantic request and response schemas for the CausalTwin FastAPI service."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, Field

from backend.data.schema import DEFAULT_FAILURE_INTERCEPT, DEFAULT_SEED

MAX_CSV_UPLOAD_CHARS: Final[int] = 10_000_000  # ~10 MB UTF-8 CSV payload cap
MAX_CSV_UPLOAD_ROWS: Final[int] = 50_000


class ColumnSpecSchema(BaseModel):
    name: str
    unit: str
    dtype_kind: str
    min_value: float
    max_value: float
    description: str
    intervenable: bool


class GenerateDatasetRequest(BaseModel):
    n_samples: int = Field(default=5_000, ge=30, le=50_000)
    seed: int = Field(default=DEFAULT_SEED)
    failure_intercept: float = Field(default=DEFAULT_FAILURE_INTERCEPT, ge=-10.0, le=10.0)


class UploadCsvRequest(BaseModel):
    csv_content: str = Field(..., min_length=1, max_length=MAX_CSV_UPLOAD_CHARS)
    filename: str = Field(default="uploaded.csv", min_length=1, max_length=128)


class DiscoveryRequest(BaseModel):
    alpha: float = Field(default=0.01, gt=0.0, lt=1.0)
    test_name: Literal["spearman_fisher_z", "pearson_fisher_z"] = "spearman_fisher_z"
    max_cond_set_size: int | None = Field(default=None, ge=0, le=5)
    use_physical_tiers: bool = Field(default=False)


class InterventionRequest(BaseModel):
    interventions: dict[str, float] = Field(..., min_length=1)
    n_samples: int = Field(default=5_000, ge=200, le=25_000)
    seed: int = Field(default=DEFAULT_SEED)
    n_bootstrap: int = Field(default=300, ge=50, le=2_000)
    ci_level: float = Field(default=0.95, ge=0.5, lt=1.0)
    scenario_name: str = Field(default="Custom Intervention")


class CompareInterventionsRequest(BaseModel):
    scenarios: dict[str, dict[str, float]] | None = None
    n_samples: int = Field(default=5_000, ge=200, le=25_000)
    seed: int = Field(default=DEFAULT_SEED)
    n_bootstrap: int = Field(default=300, ge=50, le=2_000)


class CounterfactualRequest(BaseModel):
    row_index: int | None = Field(default=None, ge=0)
    observation: dict[str, float] | None = None
    interventions: dict[str, float] = Field(..., min_length=1)
    n_mc_samples: int = Field(default=2_000, ge=200, le=10_000)
    seed: int = Field(default=DEFAULT_SEED)


class RecommendationsRequest(BaseModel):
    n_samples: int = Field(default=5_000, ge=200, le=25_000)
    seed: int = Field(default=DEFAULT_SEED)
    n_bootstrap: int = Field(default=300, ge=50, le=2_000)
