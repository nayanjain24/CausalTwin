"""Unit and validation tests for the CausalTwin Causal Discovery Engine."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.causal.discovery import (
    CausalDiscoveryError,
    discover_causal_structure,
    evaluate_discovery_against_ground_truth,
)
from backend.causal.graph import build_reference_causal_graph
from backend.causal.independence import (
    IndependenceTestError,
    run_conditional_independence_test,
)
from backend.data.generator import generate_industrial_dataset


def test_conditional_independence_chain_and_collider() -> None:
    """Verify Fisher-Z correctly distinguishes a mediated chain from a collider."""
    rng = np.random.default_rng(123)
    n = 3_000

    # Chain: X -> Z -> Y
    x = rng.normal(size=n)
    z = 0.8 * x + rng.normal(scale=0.5, size=n)
    y = 0.8 * z + rng.normal(scale=0.5, size=n)
    df_chain = pd.DataFrame({"X": x, "Z": z, "Y": y})

    marginal = run_conditional_independence_test(df_chain, "X", "Y", (), alpha=0.01)
    conditioned = run_conditional_independence_test(df_chain, "X", "Y", ("Z",), alpha=0.01)
    assert not marginal.independent
    assert conditioned.independent

    # Collider: A -> C <- B
    a = rng.normal(size=n)
    b = rng.normal(size=n)
    c = 0.8 * a + 0.8 * b + rng.normal(scale=0.5, size=n)
    df_collider = pd.DataFrame({"A": a, "B": b, "C": c})

    marg_ab = run_conditional_independence_test(df_collider, "A", "B", (), alpha=0.01)
    cond_ab_c = run_conditional_independence_test(df_collider, "A", "B", ("C",), alpha=0.01)
    assert marg_ab.independent
    assert not cond_ab_c.independent


def test_independence_test_rejects_constant_columns_and_bad_alpha() -> None:
    """Constant columns and out-of-bounds alpha raise IndependenceTestError."""
    df = pd.DataFrame({"a": np.ones(50), "b": np.arange(50, dtype=float)})
    with pytest.raises(IndependenceTestError, match="Constant"):
        run_conditional_independence_test(df, "a", "b")

    df_valid = pd.DataFrame({"a": np.arange(50, dtype=float), "b": np.arange(50, dtype=float) * 2 + 1})
    with pytest.raises(IndependenceTestError, match="alpha"):
        run_conditional_independence_test(df_valid, "a", "b", alpha=1.5)


def test_pc_recovers_exact_v_structure_and_leaves_chain_undirected() -> None:
    """On linear-Gaussian data, PC orients a v-structure and leaves a Markov-equivalent chain undirected."""
    rng = np.random.default_rng(7)
    n = 4_000

    # V-structure: A -> C <- B -> D (Meek R1 should also orient C -> D)
    a = rng.normal(size=n)
    b = rng.normal(size=n)
    c = 0.7 * a + 0.7 * b + rng.normal(scale=0.5, size=n)
    d = 0.8 * c + rng.normal(scale=0.5, size=n)
    df_v = pd.DataFrame({"A": a, "B": b, "C": c, "D": d})

    res_v = discover_causal_structure(df_v, alpha=0.01, test_name="pearson_fisher_z")
    assert set(res_v.directed_edges) == {("A", "C"), ("B", "C"), ("C", "D")}
    assert res_v.undirected_edges == ()

    # Chain: X -> Y -> Z (Markov equivalent to X <- Y <- Z and X <- Y -> Z: no v-structure)
    x = rng.normal(size=n)
    y = 0.8 * x + rng.normal(scale=0.5, size=n)
    z = 0.8 * y + rng.normal(scale=0.5, size=n)
    df_chain = pd.DataFrame({"X": x, "Y": y, "Z": z})

    res_chain = discover_causal_structure(df_chain, alpha=0.01, test_name="pearson_fisher_z")
    assert res_chain.directed_edges == ()
    assert set(res_chain.undirected_edges) == {("X", "Y"), ("Y", "Z")}


def test_pc_on_industrial_dataset_provenance_and_edge_disjointness() -> None:
    """Discovery on CausalTwin dataset returns provenance='estimated' and disjoint edge sets."""
    df = generate_industrial_dataset(n_samples=10_000, seed=42)
    result = discover_causal_structure(df, alpha=0.01, test_name="spearman_fisher_z")

    assert result.provenance == "estimated"
    assert result.directed_subgraph.provenance == "estimated"
    assert result.directed_subgraph.is_dag()
    assert result.metadata.sample_size == 10_000
    assert result.metadata.n_independence_tests > 0
    assert len(result.metadata.assumptions) >= 4
    assert len(result.metadata.limitations) >= 3

    # Directed and undirected edge sets must be strictly disjoint
    directed_pairs = {(min(u, v), max(u, v)) for u, v in result.directed_edges}
    undirected_pairs = {(min(u, v), max(u, v)) for u, v in result.undirected_edges}
    assert directed_pairs.isdisjoint(undirected_pairs)

    summary = result.to_ascii_summary()
    assert "provenance=estimated" in summary
    assert "Directed edges" in summary
    assert "Undirected / unoriented edges" in summary


def test_pc_reproducibility_and_column_order_independence() -> None:
    """PC-Stable produces identical results across runs and under column permutations."""
    df = generate_industrial_dataset(n_samples=5_000, seed=42)
    res_1 = discover_causal_structure(df, alpha=0.01, test_name="spearman_fisher_z")
    res_2 = discover_causal_structure(df, alpha=0.01, test_name="spearman_fisher_z")

    assert res_1.directed_edges == res_2.directed_edges
    assert res_1.undirected_edges == res_2.undirected_edges
    assert res_1.uncertain_edges == res_2.uncertain_edges

    # Reverse column order — PC-Stable should recover the exact same CPDAG
    df_reversed = df[list(reversed(df.columns))]
    res_perm = discover_causal_structure(df_reversed, alpha=0.01, test_name="spearman_fisher_z")
    assert res_perm.directed_edges == res_1.directed_edges
    assert res_perm.undirected_edges == res_1.undirected_edges


def test_pc_handles_invalid_and_insufficient_inputs_gracefully() -> None:
    """Invalid DataFrames, small samples, NaN/inf, and bad hyperparameters raise CausalDiscoveryError."""
    with pytest.raises(CausalDiscoveryError, match="DataFrame"):
        discover_causal_structure([[1, 2], [3, 4]])  # type: ignore[arg-type]

    with pytest.raises(CausalDiscoveryError, match="empty"):
        discover_causal_structure(pd.DataFrame())

    with pytest.raises(CausalDiscoveryError, match="at least 2 variables"):
        discover_causal_structure(pd.DataFrame({"only_one": np.arange(50, dtype=float)}))

    small_df = generate_industrial_dataset(n_samples=10, seed=42)
    with pytest.raises(CausalDiscoveryError, match="Insufficient observations"):
        discover_causal_structure(small_df)

    df_nan = generate_industrial_dataset(n_samples=100, seed=42)
    df_nan.loc[0, "temperature"] = np.nan
    with pytest.raises(CausalDiscoveryError, match="missing"):
        discover_causal_structure(df_nan)

    df_inf = generate_industrial_dataset(n_samples=100, seed=42)
    df_inf.loc[0, "vibration"] = np.inf
    with pytest.raises(CausalDiscoveryError, match="infinite"):
        discover_causal_structure(df_inf)

    df_ok = generate_industrial_dataset(n_samples=100, seed=42)
    with pytest.raises(CausalDiscoveryError, match="alpha"):
        discover_causal_structure(df_ok, alpha=0.0)


def test_post_hoc_evaluation_against_ground_truth_and_stability() -> None:
    """Post-hoc evaluation computes valid metrics and demonstrates multi-seed skeleton stability."""
    ref = build_reference_causal_graph()
    precisions: list[float] = []
    recalls: list[float] = []

    for seed in (42, 101, 202):
        df = generate_industrial_dataset(n_samples=10_000, seed=seed)
        res = discover_causal_structure(df, alpha=0.01, test_name="spearman_fisher_z")
        ev = evaluate_discovery_against_ground_truth(res, ref)

        assert ev.true_skeleton_count == 16
        assert len(ev.true_positive_skeleton) + len(ev.missed_edges) == 16
        assert len(ev.true_positive_skeleton) + len(ev.false_positive_edges) == ev.discovered_skeleton_count
        assert 0.0 <= ev.skeleton_precision <= 1.0
        assert 0.0 <= ev.skeleton_recall <= 1.0
        assert 0.0 <= ev.skeleton_f1 <= 1.0
        assert ev.orientation_accuracy is not None
        assert 0.0 <= ev.orientation_accuracy <= 1.0

        precisions.append(ev.skeleton_precision)
        recalls.append(ev.skeleton_recall)

    # Confirm nontrivial, consistent skeleton recovery across seeds
    assert min(precisions) >= 0.85
    assert min(recalls) >= 0.50
