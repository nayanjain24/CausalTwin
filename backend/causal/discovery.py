"""Observational Causal Discovery Engine (PC-Stable) for CausalTwin.

Implements the order-independent PC-Stable algorithm (Colombo & Maathuis, 2014)
with Meek's orientation rules (R1-R3) to estimate a Completed Partially Directed
Acyclic Graph (CPDAG) strictly from observational data.

Scientific guarantees:
- The discovery algorithm NEVER reads or receives the known reference DAG.
- Directed edges (``A --> B``) are strictly distinguished from undirected edges
  (``A --- B``) whose direction is not identifiable from observational data.
- Orientation conflicts and borderline associations are explicitly flagged as
  uncertain rather than silently forced into arbitrary directions.
- Ground-truth comparison is performed strictly post-hoc in a separate function.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Final, Literal, Mapping

import networkx as nx
import numpy as np
import pandas as pd

from backend.causal.graph import CausalEdge, CausalGraph
from backend.causal.independence import (
    SUPPORTED_TESTS,
    IndependenceTestName,
    fisher_z_test_from_corr,
    prepare_correlation_matrix,
)
from backend.causal.validation import validate_causal_graph

MIN_SAMPLE_SIZE: Final[int] = 30

# Coarse physical domain tiers (Meek, 1995 background knowledge):
# Exogenous factors (tier 0) -> coupled physical sensors (tier 1) -> terminal outcome (tier 2).
# Sensors remain in the same tier so sensor-to-sensor directions are still learned from data.
INDUSTRIAL_PHYSICAL_TIERS: Final[dict[str, int]] = {
    "machine_age": 0,
    "maintenance_quality": 0,
    "operating_pressure": 0,
    "lubrication_level": 1,
    "vibration": 1,
    "temperature": 1,
    "failure": 2,
}


class CausalDiscoveryError(ValueError):
    """Raised when causal discovery cannot proceed due to invalid or insufficient input."""


@dataclass(frozen=True)
class DiscoveryMetadata:
    """Configuration, diagnostics, and scientific assumptions of a discovery run."""

    algorithm: str
    independence_test: IndependenceTestName
    alpha: float
    max_cond_set_size: int | None
    sample_size: int
    n_variables: int
    n_independence_tests: int
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class CausalDiscoveryResult:
    """Estimated CPDAG and metadata returned by observational causal discovery.

    Note:
        ``provenance`` is always ``'estimated'`` to distinguish discovered
        structures from the known reference ground-truth graph.
    """

    provenance: Literal["estimated"]
    variables: tuple[str, ...]
    directed_edges: tuple[tuple[str, str], ...]
    undirected_edges: tuple[tuple[str, str], ...]
    uncertain_edges: tuple[tuple[str, str], ...]
    conflicted_edges: tuple[tuple[str, str], ...]
    separating_sets: dict[tuple[str, str], tuple[str, ...]]
    edge_max_pvalues: dict[tuple[str, str], float]
    directed_subgraph: CausalGraph
    metadata: DiscoveryMetadata

    def skeleton_edges(self) -> set[tuple[str, str]]:
        """Return all discovered adjacencies as canonical sorted ``(u, v)`` pairs."""
        skeleton: set[tuple[str, str]] = set()
        for u, v in self.directed_edges:
            skeleton.add((min(u, v), max(u, v)))
        for u, v in self.undirected_edges:
            skeleton.add((min(u, v), max(u, v)))
        return skeleton

    def to_ascii_summary(self) -> str:
        """Return a human-readable summary distinguishing directed, undirected, and uncertain edges."""
        uncertain_set = {(min(u, v), max(u, v)) for u, v in self.uncertain_edges}
        conflict_set = {(min(u, v), max(u, v)) for u, v in self.conflicted_edges}

        lines = [
            f"Discovered CPDAG [provenance={self.provenance}, algorithm={self.metadata.algorithm}, "
            f"test={self.metadata.independence_test}, alpha={self.metadata.alpha}, "
            f"n={self.metadata.sample_size}]",
            f"  Variables ({len(self.variables)}): {', '.join(self.variables)}",
            f"  Directed edges ({len(self.directed_edges)}):",
        ]
        if self.directed_edges:
            for u, v in self.directed_edges:
                key = (min(u, v), max(u, v))
                tag = " [borderline/uncertain]" if key in uncertain_set else ""
                lines.append(f"    {u} --> {v}{tag}")
        else:
            lines.append("    (none)")

        lines.append(f"  Undirected / unoriented edges ({len(self.undirected_edges)}):")
        if self.undirected_edges:
            for u, v in self.undirected_edges:
                key = (min(u, v), max(u, v))
                tags: list[str] = ["direction unidentifiable"]
                if key in conflict_set:
                    tags.append("orientation conflict")
                elif key in uncertain_set:
                    tags.append("borderline p-value")
                lines.append(f"    {u} --- {v} [{', '.join(tags)}]")
        else:
            lines.append("    (none)")

        return "\n".join(lines)


@dataclass(frozen=True)
class DiscoveryEvaluation:
    """Post-hoc comparison of a discovered CPDAG against a known reference DAG."""

    true_skeleton_count: int
    discovered_skeleton_count: int
    true_positive_skeleton: tuple[tuple[str, str], ...]
    false_positive_edges: tuple[tuple[str, str], ...]
    missed_edges: tuple[tuple[str, str], ...]
    skeleton_precision: float
    skeleton_recall: float
    skeleton_f1: float
    correctly_oriented_edges: tuple[tuple[str, str], ...]
    reversed_edges: tuple[tuple[str, str], ...]
    unoriented_true_edges: tuple[tuple[str, str], ...]
    orientation_accuracy: float | None
    orientation_recall: float
    total_undirected_edges: int
    total_uncertain_edges: int


def _canonical_pair(u: str, v: str) -> tuple[str, str]:
    return (u, v) if u < v else (v, u)


def _validate_discovery_input(
    df: pd.DataFrame,
    *,
    alpha: float,
    test_name: IndependenceTestName,
    max_cond_set_size: int | None,
    borderline_ratio: float = 0.1,
) -> None:
    """Validate DataFrame and hyperparameters before running PC-Stable."""
    if not isinstance(df, pd.DataFrame):
        raise CausalDiscoveryError(f"Expected a pandas DataFrame, got {type(df).__name__}.")
    if df.empty:
        raise CausalDiscoveryError("Input DataFrame is empty.")
    if df.shape[1] < 2:
        raise CausalDiscoveryError(
            f"Causal discovery requires at least 2 variables, got {df.shape[1]}."
        )
    if len(df) < MIN_SAMPLE_SIZE:
        raise CausalDiscoveryError(
            f"Insufficient observations for reliable conditional independence testing: "
            f"got {len(df)}, minimum required is {MIN_SAMPLE_SIZE}."
        )
    if not (0.0 < alpha < 1.0):
        raise CausalDiscoveryError(f"alpha must be in (0, 1), got {alpha}.")
    if not (0.0 <= borderline_ratio <= 1.0):
        raise CausalDiscoveryError(
            f"borderline_ratio must be in [0, 1], got {borderline_ratio}."
        )
    if test_name not in SUPPORTED_TESTS:
        raise CausalDiscoveryError(
            f"Unsupported independence test '{test_name}'. Choose from {SUPPORTED_TESTS}."
        )
    if max_cond_set_size is not None and max_cond_set_size < 0:
        raise CausalDiscoveryError(
            f"max_cond_set_size must be >= 0 or None, got {max_cond_set_size}."
        )

    for col in df.columns:
        if pd.api.types.is_bool_dtype(df[col]) or not pd.api.types.is_numeric_dtype(df[col]):
            raise CausalDiscoveryError(
                f"All columns must be numeric for Fisher-Z discovery; "
                f"column '{col}' has dtype '{df[col].dtype}'."
            )

    if df.isna().any().any():
        raise CausalDiscoveryError("Input DataFrame contains missing (NaN) values.")

    arr = df.to_numpy(dtype=np.float64, copy=False)
    if not np.all(np.isfinite(arr)):
        raise CausalDiscoveryError("Input DataFrame contains infinite (+/-inf) values.")


def _assumptions_and_limitations(
    test_name: IndependenceTestName,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    common_assumptions = [
        "Causal Markov condition: variables are conditionally independent of non-descendants given parents.",
        "Faithfulness: all statistical conditional independencies in the data reflect d-separation in the true DAG.",
        "Causal sufficiency: no unmeasured (hidden) confounders affect two or more observed variables.",
        "Acyclicity: the underlying data-generating process contains no directed feedback cycles.",
    ]
    if test_name == "pearson_fisher_z":
        common_assumptions.append(
            "Linear-Gaussian assumption: pearson_fisher_z assumes linear structural equations with "
            "multivariate Gaussian errors; nonlinear or binary-threshold mechanisms violate this assumption."
        )
    else:
        common_assumptions.append(
            "Monotonic rank-Gaussian approximation: spearman_fisher_z uses rank-transformed partial "
            "correlations with Fisher-Z p-values, which improves sensitivity to monotonic nonlinearities "
            "but remains approximate for interaction terms, non-monotonic functions, and binary outcomes."
        )

    limitations = (
        "Observational data can only identify a Markov equivalence class (CPDAG); undirected edges "
        "cannot be oriented without interventions, temporal ordering, or domain assumptions.",
        "Hidden confounders can induce spurious edges or incorrect v-structure orientations.",
        "Nonlinear interactions and binary thresholded outcomes (such as rare machine failures) "
        "can cause weak partial correlations to be missed or misoriented in finite samples.",
        "Finite-sample Type I and Type II errors in early skeleton tests can cascade into "
        "downstream orientation errors.",
    )
    return tuple(common_assumptions), limitations


def _creates_directed_cycle(
    directed_edges: set[tuple[str, str]],
    candidate: tuple[str, str],
) -> bool:
    """Return True if adding ``candidate = (u, v)`` creates a cycle in ``directed_edges``."""
    u, v = candidate
    if u == v:
        return True
    g = nx.DiGraph()
    g.add_edges_from(directed_edges)
    g.add_edge(u, v)
    return not nx.is_directed_acyclic_graph(g)


def discover_causal_structure(
    df: pd.DataFrame,
    *,
    alpha: float = 0.01,
    test_name: IndependenceTestName = "spearman_fisher_z",
    max_cond_set_size: int | None = None,
    borderline_ratio: float = 0.1,
    tier_order: Mapping[str, int] | None = None,
) -> CausalDiscoveryResult:
    """Estimate a causal CPDAG from observational data using PC-Stable.

    The algorithm runs in three stages:
      1. **Skeleton discovery (PC-Stable):** Iteratively tests conditional
         independence for conditioning set sizes ``l = 0, 1, 2, ...`` using
         level-fixed adjacency snapshots for order independence.
      2. **V-structure orientation:** For unshielded triples ``x - z - y`` where
         ``z`` is not in ``sepset(x, y)``, proposes ``x -> z <- y``. Conflicting
         orientations are left undirected and flagged as uncertain.
      3. **Meek rules (R1-R3):** Propagates additional identifiable orientations
         without introducing new v-structures or directed cycles.

    Args:
        df: Observational Pandas DataFrame (numeric, no NaN/inf).
        alpha: Significance threshold for conditional independence tests.
        test_name: ``'spearman_fisher_z'`` (default) or ``'pearson_fisher_z'``.
        max_cond_set_size: Optional cap on conditioning set size ``|Z|``.
        borderline_ratio: Edges whose maximum observed p-value lies in
            ``[borderline_ratio * alpha, alpha)`` are flagged as uncertain.

    Returns:
        A ``CausalDiscoveryResult`` with ``provenance='estimated'``.
    """
    _validate_discovery_input(
        df,
        alpha=alpha,
        test_name=test_name,
        max_cond_set_size=max_cond_set_size,
        borderline_ratio=borderline_ratio,
    )

    variables = tuple(str(col) for col in df.columns)
    n_samples = len(df)
    corr_matrix, col_to_idx = prepare_correlation_matrix(df, test_name=test_name)

    # 1. Initialize complete undirected skeleton
    skeleton = nx.Graph()
    skeleton.add_nodes_from(variables)
    for u, v in combinations(variables, 2):
        skeleton.add_edge(u, v)

    sepsets: dict[tuple[str, str], tuple[str, ...]] = {}
    edge_max_pvalues: dict[tuple[str, str], float] = {
        _canonical_pair(u, v): 0.0 for u, v in combinations(variables, 2)
    }
    n_tests_run = 0

    max_level = len(variables) - 2 if max_cond_set_size is None else min(max_cond_set_size, len(variables) - 2)
    level = 0

    while level <= max_level:
        # PC-Stable: freeze adjacency lists at the start of each conditioning level
        adj_snapshot = {node: sorted(skeleton.neighbors(node)) for node in variables}
        any_eligible = any(len(neighbors) - 1 >= level for neighbors in adj_snapshot.values())
        if not any_eligible:
            break

        current_edges = sorted(_canonical_pair(u, v) for u, v in skeleton.edges())
        for x, y in current_edges:
            if not skeleton.has_edge(x, y):
                continue

            # Candidate conditioning sets from both endpoints' frozen neighborhoods
            cand_sets: list[tuple[str, ...]] = []
            seen_sets: set[tuple[str, ...]] = set()
            for endpoint, other in ((x, y), (y, x)):
                adj_others = [n for n in adj_snapshot[endpoint] if n != other]
                if len(adj_others) >= level:
                    for subset in combinations(adj_others, level):
                        key_s = tuple(sorted(subset))
                        if key_s not in seen_sets:
                            seen_sets.add(key_s)
                            cand_sets.append(key_s)

            for cond_set in cand_sets:
                res = fisher_z_test_from_corr(
                    corr_matrix=corr_matrix,
                    col_to_idx=col_to_idx,
                    n_samples=n_samples,
                    var_x=x,
                    var_y=y,
                    conditioning_set=cond_set,
                    alpha=alpha,
                    test_name=test_name,
                )
                n_tests_run += 1
                pair_key = _canonical_pair(x, y)
                if res.p_value > edge_max_pvalues[pair_key]:
                    edge_max_pvalues[pair_key] = res.p_value

                if res.independent:
                    skeleton.remove_edge(x, y)
                    sepsets[pair_key] = cond_set
                    break

        level += 1

    # 2. Optional Meek (1995) background-knowledge tier constraints + V-structure orientation
    def _violates_tier(u: str, v: str) -> bool:
        if tier_order is None:
            return False
        if u in tier_order and v in tier_order:
            return int(tier_order[u]) > int(tier_order[v])
        return False

    undirected_set: set[tuple[str, str]] = {
        _canonical_pair(u, v) for u, v in skeleton.edges()
    }
    directed_set: set[tuple[str, str]] = set()
    conflicted_set: set[tuple[str, str]] = set()

    if tier_order is not None:
        for u, v in sorted(undirected_set):
            if u in tier_order and v in tier_order:
                tu, tv = int(tier_order[u]), int(tier_order[v])
                if tu < tv:
                    undirected_set.remove(_canonical_pair(u, v))
                    directed_set.add((u, v))
                elif tv < tu:
                    undirected_set.remove(_canonical_pair(u, v))
                    directed_set.add((v, u))

    proposed_orientations: set[tuple[str, str]] = set()

    for z in variables:
        neighbors = sorted(skeleton.neighbors(z))
        for x, y in combinations(neighbors, 2):
            if skeleton.has_edge(x, y):
                continue  # shielded triple
            pair_xy = _canonical_pair(x, y)
            sepset_xy = sepsets.get(pair_xy, ())
            if z not in sepset_xy:
                if not _violates_tier(x, z):
                    proposed_orientations.add((x, z))
                if not _violates_tier(y, z):
                    proposed_orientations.add((y, z))

    for u, v in sorted(proposed_orientations):
        pair = _canonical_pair(u, v)
        if (v, u) in proposed_orientations:
            # Bidirectional conflict: keep undirected and explicitly flag as conflicted/uncertain
            conflicted_set.add(pair)
        elif pair in undirected_set and not _creates_directed_cycle(directed_set, (u, v)):
            undirected_set.remove(pair)
            directed_set.add((u, v))
        elif pair in undirected_set:
            conflicted_set.add(pair)

    # 3. Meek's orientation rules (R1, R2, R3) until convergence
    def is_adjacent(a: str, b: str) -> bool:
        return skeleton.has_edge(a, b)

    def is_undirected(a: str, b: str) -> bool:
        return _canonical_pair(a, b) in undirected_set

    changed = True
    while changed:
        changed = False
        new_proposals: set[tuple[str, str]] = set()

        for u, v in sorted(undirected_set):
            if _canonical_pair(u, v) in conflicted_set:
                continue

            for a, b in ((u, v), (v, u)):
                # Rule R1: c -> a and a - b and c not adjacent to b => a -> b
                r1_triggered = any(
                    (c, a) in directed_set and not is_adjacent(c, b)
                    for c in variables
                    if c not in (a, b)
                )
                # Rule R2: a -> c and c -> b and a - b => a -> b
                r2_triggered = any(
                    (a, c) in directed_set and (c, b) in directed_set
                    for c in variables
                    if c not in (a, b)
                )
                # Rule R3: a - c, a - d, c -> b, d -> b, c not adjacent to d => a -> b
                r3_candidates = [
                    c for c in variables if c not in (a, b) and is_undirected(a, c) and (c, b) in directed_set
                ]
                r3_triggered = any(
                    not is_adjacent(c, d) for c, d in combinations(r3_candidates, 2)
                )

                if (r1_triggered or r2_triggered or r3_triggered) and not _violates_tier(a, b):
                    new_proposals.add((a, b))

        for a, b in sorted(new_proposals):
            pair = _canonical_pair(a, b)
            if (b, a) in new_proposals:
                conflicted_set.add(pair)
                continue
            if pair in undirected_set and not _creates_directed_cycle(directed_set, (a, b)):
                undirected_set.remove(pair)
                directed_set.add((a, b))
                changed = True
            elif pair in undirected_set:
                conflicted_set.add(pair)

    # Identify uncertain edges: conflicted edges + borderline surviving edges
    surviving_pairs = {_canonical_pair(u, v) for u, v in directed_set} | undirected_set
    borderline_threshold = borderline_ratio * alpha
    uncertain_set: set[tuple[str, str]] = set(conflicted_set)
    for pair in surviving_pairs:
        if edge_max_pvalues.get(pair, 0.0) >= borderline_threshold:
            uncertain_set.add(pair)

    # Build a CausalGraph for the oriented directed subgraph (provenance='estimated')
    directed_edges_sorted = tuple(sorted(directed_set))
    undirected_edges_sorted = tuple(sorted(undirected_set))
    uncertain_edges_sorted = tuple(sorted(uncertain_set))
    conflicted_edges_sorted = tuple(sorted(conflicted_set))

    directed_subgraph = CausalGraph(
        nodes=variables,
        edges=[
            CausalEdge(
                source=u,
                target=v,
                polarity="unknown",
                mechanism="Oriented by PC-Stable from observational data (subject to causal assumptions).",
                is_nonlinear=False,
            )
            for u, v in directed_edges_sorted
        ],
        name="CausalTwin Discovered Directed Subgraph (CPDAG Oriented Edges)",
        provenance="estimated",
        allow_cycles=False,
    )

    assumptions, limitations = _assumptions_and_limitations(test_name)
    algo_label = "PC-Stable (Colombo & Maathuis, 2014) + Meek R1-R3"
    if tier_order is not None:
        algo_label += " + Domain Tier Constraints"
        assumptions = assumptions + (
            "Domain tier ordering (Meek, 1995 background knowledge): edges from higher-tier "
            "outcomes to lower-tier exogenous factors are forbidden; same-tier edges remain data-driven.",
        )

    metadata = DiscoveryMetadata(
        algorithm=algo_label,
        independence_test=test_name,
        alpha=alpha,
        max_cond_set_size=max_cond_set_size,
        sample_size=n_samples,
        n_variables=len(variables),
        n_independence_tests=n_tests_run,
        assumptions=assumptions,
        limitations=limitations,
    )

    return CausalDiscoveryResult(
        provenance="estimated",
        variables=variables,
        directed_edges=directed_edges_sorted,
        undirected_edges=undirected_edges_sorted,
        uncertain_edges=uncertain_edges_sorted,
        conflicted_edges=conflicted_edges_sorted,
        separating_sets=sepsets,
        edge_max_pvalues={p: edge_max_pvalues[p] for p in sorted(surviving_pairs)},
        directed_subgraph=directed_subgraph,
        metadata=metadata,
    )


def evaluate_discovery_against_ground_truth(
    result: CausalDiscoveryResult,
    reference_graph: CausalGraph,
) -> DiscoveryEvaluation:
    """Compare an observational discovery result against a known reference DAG post-hoc.

    This function must ONLY be called after discovery is complete to audit
    skeleton recovery and edge orientation accuracy.
    """
    validate_causal_graph(reference_graph)
    true_directed = set(reference_graph.edge_tuples())
    true_skeleton = {_canonical_pair(u, v) for u, v in true_directed}
    disc_skeleton = result.skeleton_edges()

    tp_skeleton = sorted(true_skeleton & disc_skeleton)
    fp_skeleton = sorted(disc_skeleton - true_skeleton)
    missed_skeleton = sorted(true_skeleton - disc_skeleton)

    precision = len(tp_skeleton) / len(disc_skeleton) if disc_skeleton else 0.0
    recall = len(tp_skeleton) / len(true_skeleton) if true_skeleton else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0.0 else 0.0

    disc_directed = set(result.directed_edges)
    disc_undirected = set(result.undirected_edges)

    correctly_oriented: list[tuple[str, str]] = []
    reversed_edges: list[tuple[str, str]] = []
    unoriented_true: list[tuple[str, str]] = []

    for u, v in sorted(true_directed):
        pair = _canonical_pair(u, v)
        if pair not in disc_skeleton:
            continue
        if (u, v) in disc_directed:
            correctly_oriented.append((u, v))
        elif (v, u) in disc_directed:
            reversed_edges.append((v, u))
        elif pair in disc_undirected:
            unoriented_true.append(pair)

    n_oriented_tp = len(correctly_oriented) + len(reversed_edges)
    orientation_accuracy = (
        len(correctly_oriented) / n_oriented_tp if n_oriented_tp > 0 else None
    )
    orientation_recall = (
        len(correctly_oriented) / len(true_directed) if true_directed else 0.0
    )

    return DiscoveryEvaluation(
        true_skeleton_count=len(true_skeleton),
        discovered_skeleton_count=len(disc_skeleton),
        true_positive_skeleton=tuple(tp_skeleton),
        false_positive_edges=tuple(fp_skeleton),
        missed_edges=tuple(missed_skeleton),
        skeleton_precision=precision,
        skeleton_recall=recall,
        skeleton_f1=f1,
        correctly_oriented_edges=tuple(correctly_oriented),
        reversed_edges=tuple(reversed_edges),
        unoriented_true_edges=tuple(unoriented_true),
        orientation_accuracy=orientation_accuracy,
        orientation_recall=orientation_recall,
        total_undirected_edges=len(result.undirected_edges),
        total_uncertain_edges=len(result.uncertain_edges),
    )
