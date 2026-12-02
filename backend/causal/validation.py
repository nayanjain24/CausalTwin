"""DAG validation and observational structure assessment for CausalTwin.

This module strictly separates:
1. Structural DAG validation (acyclicity, variable completeness, graph comparison).
2. Observational structure assessment from data alone, where correlations and
   partial associations are NEVER claimed to prove causation and unidentifiable
   edge directions are explicitly marked as uncertain.
3. Ground-truth consistency checks comparing observational data against the
   documented reference DAG.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, Literal

import numpy as np
import pandas as pd
from scipy import stats

from backend.causal.graph import CausalGraph, CausalGraphError, CycleDetectedError
from backend.data.schema import REQUIRED_COLUMNS, validate_dataset

PairStatus = Literal[
    "adjacent_direction_uncertain",
    "uncertain",
    "no_direct_link_detected",
]


@dataclass(frozen=True)
class GraphComparison:
    """Structural comparison between a candidate directed graph and a reference DAG."""

    matching_edges: tuple[tuple[str, str], ...]
    missing_edges: tuple[tuple[str, str], ...]
    extra_edges: tuple[tuple[str, str], ...]
    reversed_edges: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class PairAssessment:
    """Observational association assessment for an unordered pair of variables."""

    var_a: str
    var_b: str
    spearman_r: float
    spearman_p: float
    partial_r: float
    partial_p: float
    status: PairStatus
    note: str


@dataclass(frozen=True)
class ObservationalStructureAssessment:
    """Result of data-driven observational structure assessment.

    Note:
        This object represents an *observational estimate* (``provenance='estimated'``),
        not the known reference graph. Observational partial associations cannot
        by themselves prove causal direction.
    """

    provenance: Literal["estimated"]
    sample_size: int
    variables: tuple[str, ...]
    alpha: float
    min_partial_corr: float
    pair_assessments: tuple[PairAssessment, ...]
    undirected_edges: tuple[tuple[str, str], ...]
    uncertain_pairs: tuple[tuple[str, str], ...]
    disclaimer: str


@dataclass(frozen=True)
class EdgeConsistencyCheck:
    """Empirical check of a single known reference edge against observational data."""

    source: str
    target: str
    expected_polarity: str
    partial_r: float
    partial_p: float
    direction_consistent: bool
    status: Literal["consistent", "weak_or_uncertain", "sign_mismatch"]


@dataclass(frozen=True)
class GroundTruthConsistencyReport:
    """Report checking whether observational data aligns with the known reference DAG."""

    sample_size: int
    edge_checks: tuple[EdgeConsistencyCheck, ...]
    root_independence_checks: tuple[PairAssessment, ...]
    all_roots_approximately_independent: bool


def validate_causal_graph(
    graph: CausalGraph,
    *,
    required_variables: Iterable[str] | None = None,
) -> None:
    """Validate that a ``CausalGraph`` is a non-empty DAG with required variables.

    Raises:
        CausalGraphError: If the graph is empty or missing required variables.
        CycleDetectedError: If the graph contains any directed cycle.
    """
    if not isinstance(graph, CausalGraph):
        raise CausalGraphError(f"Expected a CausalGraph instance, got {type(graph).__name__}.")

    if not graph.nodes:
        raise CausalGraphError("CausalGraph must contain at least one variable node.")

    if graph.has_cycle():
        cycles = graph.find_cycles()
        raise CycleDetectedError(f"Graph '{graph.name}' is not a DAG; cycles detected: {cycles}.")

    if required_variables is not None:
        expected = set(required_variables)
        actual = set(graph.nodes)
        missing = expected - actual
        if missing:
            raise CausalGraphError(
                f"Graph '{graph.name}' is missing required variables: {sorted(missing)}."
            )


def compare_to_reference_graph(
    candidate: CausalGraph,
    reference: CausalGraph,
) -> GraphComparison:
    """Compare directed edges of ``candidate`` against ``reference``."""
    cand_edges = set(candidate.edge_tuples())
    ref_edges = set(reference.edge_tuples())

    matching = sorted(cand_edges & ref_edges)
    reversed_edges = sorted((u, v) for (u, v) in (cand_edges - ref_edges) if (v, u) in ref_edges)
    reversed_set = set(reversed_edges)
    reversed_ref_counterparts = {(v, u) for (u, v) in reversed_set}

    missing = sorted((ref_edges - cand_edges) - reversed_ref_counterparts)
    extra = sorted((cand_edges - ref_edges) - reversed_set)

    return GraphComparison(
        matching_edges=tuple(matching),
        missing_edges=tuple(missing),
        extra_edges=tuple(extra),
        reversed_edges=tuple(reversed_edges),
    )


def _rank_partial_correlation(
    df: pd.DataFrame,
    var_a: str,
    var_b: str,
    conditioning_vars: list[str],
) -> tuple[float, float]:
    """Compute Spearman rank partial correlation and two-sided p-value.

    Rank-transforming all variables prior to OLS residualization provides a
    nonparametric partial association estimate that remains sensitive to
    monotonic nonlinear relationships.
    """
    n = len(df)
    k = len(conditioning_vars)
    if n <= k + 3:
        return 0.0, 1.0

    x = stats.rankdata(df[var_a].to_numpy(dtype=np.float64))
    y = stats.rankdata(df[var_b].to_numpy(dtype=np.float64))

    if float(np.ptp(x)) <= 1e-12 or float(np.ptp(y)) <= 1e-12:
        return 0.0, 1.0

    if k == 0:
        res = stats.spearmanr(x, y)
        r = float(res.statistic) if np.isfinite(res.statistic) else 0.0
        p = float(res.pvalue) if np.isfinite(res.pvalue) else 1.0
        return r, p

    z_cols = [stats.rankdata(df[col].to_numpy(dtype=np.float64)) for col in conditioning_vars]
    z_matrix = np.column_stack([np.ones(n, dtype=np.float64), *z_cols])

    coef_x, _, _, _ = np.linalg.lstsq(z_matrix, x, rcond=None)
    coef_y, _, _, _ = np.linalg.lstsq(z_matrix, y, rcond=None)
    resid_x = x - z_matrix @ coef_x
    resid_y = y - z_matrix @ coef_y

    denom = float(np.linalg.norm(resid_x) * np.linalg.norm(resid_y))
    if denom <= 1e-12:
        return 0.0, 1.0

    r = float(np.clip(np.dot(resid_x, resid_y) / denom, -1.0, 1.0))
    dof = n - k - 2
    if abs(r) >= 1.0 - 1e-12:
        p = 0.0
    else:
        t_stat = r * np.sqrt(dof / (1.0 - r * r))
        p = float(2.0 * stats.t.sf(abs(t_stat), df=dof))

    return r, p


def assess_observational_structure(
    df: pd.DataFrame,
    *,
    alpha: float = 0.01,
    min_partial_corr: float = 0.05,
    uncertain_band: float = 0.02,
) -> ObservationalStructureAssessment:
    """Assess undirected observational associations from data without inventing causal direction.

    For each variable pair ``(A, B)``, this function computes:
    - Marginal Spearman correlation ``spearman_r`` (and p-value).
    - Full-set rank partial correlation ``partial_r`` conditioning on all other variables.

    Classification rules:
    - ``adjacent_direction_uncertain``: Statistically significant partial association
      (``partial_p < alpha``) with ``|partial_r| >= min_partial_corr``. The edge
      direction is explicitly marked uncertain because observational correlation
      alone does not establish causal direction.
    - ``uncertain``: Borderline partial association (statistically significant but
      within ``[uncertain_band, min_partial_corr)``), or strong marginal correlation
      that weakens substantially under conditioning (possible mediation or collider bias).
    - ``no_direct_link_detected``: Weak and/or insignificant partial association.
    """
    validate_dataset(df)
    variables = tuple(col for col in REQUIRED_COLUMNS if col in df.columns)

    pair_results: list[PairAssessment] = []
    undirected_edges: list[tuple[str, str]] = []
    uncertain_pairs: list[tuple[str, str]] = []

    for var_a, var_b in combinations(variables, 2):
        others = [v for v in variables if v not in (var_a, var_b)]
        sp_r, sp_p = _rank_partial_correlation(df, var_a, var_b, [])
        part_r, part_p = _rank_partial_correlation(df, var_a, var_b, others)

        abs_part = abs(part_r)
        abs_sp = abs(sp_r)

        if sp_p >= alpha and abs_sp < min_partial_corr and part_p < alpha and abs_part >= min_partial_corr:
            status: PairStatus = "uncertain"
            note = (
                "Marginally independent but associated when conditioning on all other "
                "variables; suggests potential collider bias rather than a direct link."
            )
            uncertain_pairs.append((var_a, var_b))
        elif part_p < alpha and abs_part >= min_partial_corr:
            status = "adjacent_direction_uncertain"
            note = (
                "Observational partial association detected; direction is uncertain "
                "from observational data alone (correlation does not prove causation)."
            )
            undirected_edges.append((var_a, var_b))
        elif (part_p < alpha and abs_part >= uncertain_band) or (
            sp_p < alpha and abs_sp >= 0.10 and abs_part < min_partial_corr
        ):
            status = "uncertain"
            note = (
                "Uncertain direct link: association is either borderline or changes "
                "substantially when conditioning on other variables (possible mediation "
                "or collider effect)."
            )
            uncertain_pairs.append((var_a, var_b))
        else:
            status = "no_direct_link_detected"
            note = "No reliable direct observational association detected."

        pair_results.append(
            PairAssessment(
                var_a=var_a,
                var_b=var_b,
                spearman_r=sp_r,
                spearman_p=sp_p,
                partial_r=part_r,
                partial_p=part_p,
                status=status,
                note=note,
            )
        )

    disclaimer = (
        "This assessment is estimated strictly from observational data. "
        "Statistical correlation and partial correlation do not prove causation "
        "or edge orientation; unoriented and borderline relationships are reported as uncertain."
    )

    return ObservationalStructureAssessment(
        provenance="estimated",
        sample_size=len(df),
        variables=variables,
        alpha=alpha,
        min_partial_corr=min_partial_corr,
        pair_assessments=tuple(pair_results),
        undirected_edges=tuple(undirected_edges),
        uncertain_pairs=tuple(uncertain_pairs),
        disclaimer=disclaimer,
    )


def check_ground_truth_consistency(
    df: pd.DataFrame,
    reference_graph: CausalGraph,
    *,
    alpha: float = 0.01,
    min_partial_corr: float = 0.03,
    root_independence_threshold: float = 0.05,
) -> GroundTruthConsistencyReport:
    """Verify that observational data is consistent with the known reference DAG.

    For each directed edge ``source -> target`` in ``reference_graph``, computes
    the rank partial correlation controlling for the other parents of ``target``
    (valid backdoor/parent adjustment set in a DAG without hidden confounders),
    and checks whether the sign matches the documented physical polarity.

    Also checks that exogenous root variables are approximately mutually independent.
    """
    validate_dataset(df)
    validate_causal_graph(reference_graph, required_variables=REQUIRED_COLUMNS)

    edge_checks: list[EdgeConsistencyCheck] = []
    for edge in reference_graph.edges:
        other_parents = [p for p in reference_graph.get_parents(edge.target) if p != edge.source]
        part_r, part_p = _rank_partial_correlation(df, edge.source, edge.target, other_parents)

        if edge.polarity == "+":
            sign_ok = part_r > 0
        elif edge.polarity == "-":
            sign_ok = part_r < 0
        else:
            sign_ok = True

        if part_p < alpha and abs(part_r) >= min_partial_corr:
            status: Literal["consistent", "weak_or_uncertain", "sign_mismatch"] = (
                "consistent" if sign_ok else "sign_mismatch"
            )
        else:
            status = "weak_or_uncertain"

        edge_checks.append(
            EdgeConsistencyCheck(
                source=edge.source,
                target=edge.target,
                expected_polarity=edge.polarity,
                partial_r=part_r,
                partial_p=part_p,
                direction_consistent=sign_ok,
                status=status,
            )
        )

    roots = reference_graph.get_root_nodes()
    root_checks: list[PairAssessment] = []
    all_roots_ok = True
    for r_a, r_b in combinations(roots, 2):
        sp_r, sp_p = _rank_partial_correlation(df, r_a, r_b, [])
        is_indep = abs(sp_r) < root_independence_threshold
        if not is_indep:
            all_roots_ok = False
        root_checks.append(
            PairAssessment(
                var_a=r_a,
                var_b=r_b,
                spearman_r=sp_r,
                spearman_p=sp_p,
                partial_r=sp_r,
                partial_p=sp_p,
                status="no_direct_link_detected" if is_indep else "uncertain",
                note=(
                    "Exogenous root pair is approximately independent."
                    if is_indep
                    else "Unexpected correlation observed between exogenous roots."
                ),
            )
        )

    return GroundTruthConsistencyReport(
        sample_size=len(df),
        edge_checks=tuple(edge_checks),
        root_independence_checks=tuple(root_checks),
        all_roots_approximately_independent=all_roots_ok,
    )
