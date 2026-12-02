"""Conditional independence testing utilities for CausalTwin causal discovery.

Provides two Fisher-Z conditional independence tests:
1. ``pearson_fisher_z``: Classic linear-Gaussian partial correlation test
   (assumes linear structural equations and multivariate Gaussian noise).
2. ``spearman_fisher_z``: Rank-transformed partial correlation Fisher-Z test
   (more robust to monotonic nonlinearities, though still approximate for
   non-monotonic, interaction-heavy, or binary thresholded mechanisms).

Statistical independence tests on observational data cannot prove causation
and are subject to finite-sample Type I / Type II errors.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal, Sequence

import numpy as np
import pandas as pd
from scipy import stats

IndependenceTestName = Literal["spearman_fisher_z", "pearson_fisher_z"]

SUPPORTED_TESTS: Final[tuple[IndependenceTestName, ...]] = (
    "spearman_fisher_z",
    "pearson_fisher_z",
)


class IndependenceTestError(ValueError):
    """Raised when conditional independence testing receives invalid inputs."""


@dataclass(frozen=True)
class IndependenceTestResult:
    """Outcome of a single conditional independence test ``X _||_ Y | Z``."""

    var_x: str
    var_y: str
    conditioning_set: tuple[str, ...]
    statistic: float
    partial_corr: float
    p_value: float
    alpha: float
    independent: bool
    test_name: IndependenceTestName


def prepare_correlation_matrix(
    df: pd.DataFrame,
    *,
    test_name: IndependenceTestName = "spearman_fisher_z",
) -> tuple[np.ndarray, dict[str, int]]:
    """Precompute a full variable correlation matrix for fast partial correlation queries.

    For ``pearson_fisher_z``, computes the Pearson correlation matrix directly.
    For ``spearman_fisher_z``, applies rank transformation to each column first,
    then computes the Pearson correlation of ranks (Spearman rank correlation).

    Args:
        df: Validated numeric Pandas DataFrame with at least 2 columns and no NaN/inf.
        test_name: Independence test variant.

    Returns:
        ``(corr_matrix, col_index_map)`` where ``corr_matrix`` is ``(d, d)`` float64.
    """
    if test_name not in SUPPORTED_TESTS:
        raise IndependenceTestError(
            f"Unsupported independence test '{test_name}'. Expected one of {SUPPORTED_TESTS}."
        )

    columns = list(df.columns)
    data = df.to_numpy(dtype=np.float64, copy=True)

    if test_name == "spearman_fisher_z":
        for j in range(data.shape[1]):
            data[:, j] = stats.rankdata(data[:, j])

    # Check for zero-variance (constant) columns
    stds = np.std(data, axis=0)
    zero_var_cols = [columns[j] for j, s in enumerate(stds) if s <= 1e-12]
    if zero_var_cols:
        raise IndependenceTestError(
            f"Constant (zero-variance) columns cannot be tested for independence: {zero_var_cols}."
        )

    corr = np.corrcoef(data, rowvar=False)
    corr = np.atleast_2d(corr).astype(np.float64)
    # Symmetrize and clamp numerical drift
    corr = 0.5 * (corr + corr.T)
    np.fill_diagonal(corr, 1.0)
    corr = np.clip(corr, -1.0, 1.0)

    col_to_idx = {col: idx for idx, col in enumerate(columns)}
    return corr, col_to_idx


def fisher_z_test_from_corr(
    corr_matrix: np.ndarray,
    col_to_idx: dict[str, int],
    n_samples: int,
    var_x: str,
    var_y: str,
    conditioning_set: Sequence[str] = (),
    *,
    alpha: float = 0.01,
    test_name: IndependenceTestName = "spearman_fisher_z",
) -> IndependenceTestResult:
    """Run a Fisher-Z conditional independence test using a precomputed correlation matrix.

    Uses the precision-matrix (inverse sub-correlation matrix) identity:
    for subset ``S = [x, y, *Z]``, the partial correlation between ``x`` and ``y``
    given ``Z`` is ``r_{xy|Z} = -P_{01} / sqrt(P_{00} * P_{11})`` where ``P = R_S^{-1}``.

    The Fisher-Z statistic is:
        ``z = sqrt(n - |Z| - 3) * 0.5 * ln((1 + r) / (1 - r))``
    which is approximately standard normal under the null hypothesis of
    conditional independence (exact for multivariate Gaussian data; asymptotic
    approximation for rank-transformed data).
    """
    if not (0.0 < alpha < 1.0):
        raise IndependenceTestError(f"Significance level alpha must be in (0, 1), got {alpha}.")
    if var_x == var_y:
        raise IndependenceTestError(f"Cannot test independence of variable '{var_x}' with itself.")
    if var_x not in col_to_idx or var_y not in col_to_idx:
        raise IndependenceTestError(f"Variables '{var_x}' or '{var_y}' not found in dataset.")

    cond_tuple = tuple(sorted(set(conditioning_set)))
    if var_x in cond_tuple or var_y in cond_tuple:
        raise IndependenceTestError("Conditioning set cannot contain var_x or var_y.")

    k = len(cond_tuple)
    dof = n_samples - k - 3
    if dof < 1:
        raise IndependenceTestError(
            f"Insufficient sample size ({n_samples}) for conditioning set of size {k} "
            f"(requires n >= {k + 4})."
        )

    ix = col_to_idx[var_x]
    iy = col_to_idx[var_y]

    if k == 0:
        r = float(corr_matrix[ix, iy])
    else:
        sub_indices = [ix, iy] + [col_to_idx[z] for z in cond_tuple]
        sub_corr = corr_matrix[np.ix_(sub_indices, sub_indices)]
        # Use pseudoinverse fallback if singular or ill-conditioned due to collinearity
        if np.linalg.cond(sub_corr) > 1e12:
            precision = np.linalg.pinv(sub_corr)
        else:
            try:
                precision = np.linalg.inv(sub_corr)
            except np.linalg.LinAlgError:
                precision = np.linalg.pinv(sub_corr)

        diag_prod = float(precision[0, 0] * precision[1, 1])
        if not np.isfinite(diag_prod) or diag_prod <= 1e-18:
            r = 0.0
        else:
            r = float(-precision[0, 1] / np.sqrt(diag_prod))

    r = float(np.clip(r, -1.0 + 1e-12, 1.0 - 1e-12))
    z_stat = float(np.sqrt(dof) * np.arctanh(r))
    p_value = float(2.0 * stats.norm.sf(abs(z_stat)))

    return IndependenceTestResult(
        var_x=var_x,
        var_y=var_y,
        conditioning_set=cond_tuple,
        statistic=z_stat,
        partial_corr=r,
        p_value=p_value,
        alpha=alpha,
        independent=(p_value >= alpha),
        test_name=test_name,
    )


def run_conditional_independence_test(
    df: pd.DataFrame,
    var_x: str,
    var_y: str,
    conditioning_set: Sequence[str] = (),
    *,
    alpha: float = 0.01,
    test_name: IndependenceTestName = "spearman_fisher_z",
) -> IndependenceTestResult:
    """Convenience wrapper to run a single conditional independence test on a DataFrame."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise IndependenceTestError("Input must be a non-empty pandas DataFrame.")
    corr_matrix, col_to_idx = prepare_correlation_matrix(df, test_name=test_name)
    return fisher_z_test_from_corr(
        corr_matrix=corr_matrix,
        col_to_idx=col_to_idx,
        n_samples=len(df),
        var_x=var_x,
        var_y=var_y,
        conditioning_set=conditioning_set,
        alpha=alpha,
        test_name=test_name,
    )
