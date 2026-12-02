"""Unit tests for the CausalTwin Causal Graph Engine and validation utilities."""

from __future__ import annotations

import pytest

from backend.causal.graph import (
    REFERENCE_VARIABLES,
    CausalGraph,
    CausalGraphError,
    CycleDetectedError,
    build_reference_causal_graph,
)
from backend.causal.validation import (
    assess_observational_structure,
    check_ground_truth_consistency,
    compare_to_reference_graph,
    validate_causal_graph,
)
from backend.data.generator import generate_industrial_dataset
from backend.data.schema import REQUIRED_COLUMNS


def test_reference_graph_construction_and_provenance() -> None:
    """Reference graph builds cleanly and is explicitly tagged as provenance='reference'."""
    graph = build_reference_causal_graph()
    assert graph.provenance == "reference"
    assert graph.is_dag()
    assert not graph.has_cycle()
    validate_causal_graph(graph, required_variables=REQUIRED_COLUMNS)


def test_reference_graph_expected_nodes_and_edges() -> None:
    """Reference graph contains the exact 7 variables and 16 documented ground-truth edges."""
    graph = build_reference_causal_graph()
    assert set(graph.nodes) == set(REFERENCE_VARIABLES)
    assert set(graph.nodes) == set(REQUIRED_COLUMNS)

    expected_edges = {
        ("maintenance_quality", "lubrication_level"),
        ("machine_age", "lubrication_level"),
        ("operating_pressure", "lubrication_level"),
        ("machine_age", "vibration"),
        ("lubrication_level", "vibration"),
        ("operating_pressure", "vibration"),
        ("maintenance_quality", "vibration"),
        ("operating_pressure", "temperature"),
        ("lubrication_level", "temperature"),
        ("vibration", "temperature"),
        ("machine_age", "temperature"),
        ("temperature", "failure"),
        ("vibration", "failure"),
        ("operating_pressure", "failure"),
        ("lubrication_level", "failure"),
        ("machine_age", "failure"),
    }
    assert set(graph.edge_tuples()) == expected_edges
    assert len(graph.edges) == 16

    # Verify key structural absences from CAUSAL_GROUND_TRUTH.md
    assert not graph.has_edge("maintenance_quality", "temperature")
    assert not graph.has_edge("maintenance_quality", "failure")


def test_parent_child_ancestor_descendant_queries() -> None:
    """Parent, child, ancestor, descendant, root, and sink queries match the reference DAG."""
    graph = build_reference_causal_graph()

    assert graph.get_root_nodes() == [
        "machine_age",
        "maintenance_quality",
        "operating_pressure",
    ]
    assert graph.get_sink_nodes() == ["failure"]

    assert graph.get_parents("lubrication_level") == [
        "machine_age",
        "maintenance_quality",
        "operating_pressure",
    ]
    assert graph.get_children("maintenance_quality") == [
        "lubrication_level",
        "vibration",
    ]
    assert graph.get_parents("failure") == [
        "lubrication_level",
        "machine_age",
        "operating_pressure",
        "temperature",
        "vibration",
    ]
    assert graph.get_children("failure") == []

    # maintenance_quality has no direct edge to failure, but failure is a descendant via mediators
    assert "failure" in graph.get_descendants("maintenance_quality")
    assert "temperature" in graph.get_descendants("maintenance_quality")
    assert graph.get_ancestors("failure") == {
        "machine_age",
        "maintenance_quality",
        "operating_pressure",
        "lubrication_level",
        "vibration",
        "temperature",
    }

    with pytest.raises(CausalGraphError, match="not present"):
        graph.get_parents("nonexistent_sensor")


def test_topological_ordering_respects_all_edges() -> None:
    """Every parent appears strictly before its children in topological_order()."""
    graph = build_reference_causal_graph()
    order = graph.topological_order()

    assert set(order) == set(REFERENCE_VARIABLES)
    position = {node: idx for idx, node in enumerate(order)}
    for src, dst in graph.edge_tuples():
        assert position[src] < position[dst], f"Parent '{src}' did not precede child '{dst}'"

    assert order[-1] == "failure"


def test_cycle_detection_blocks_cycles_by_default() -> None:
    """Adding a self-loop or multi-node cycle raises CycleDetectedError and preserves DAG state."""
    graph = CausalGraph(nodes=["a", "b", "c"], edges=[("a", "b"), ("b", "c")])
    assert graph.is_dag()

    with pytest.raises(CycleDetectedError, match="Self-loop"):
        graph.add_edge("a", "a")

    with pytest.raises(CycleDetectedError, match="directed cycle"):
        graph.add_edge("c", "a")

    # Graph must remain valid after rejected edge rollback
    assert graph.is_dag()
    assert not graph.has_edge("c", "a")


def test_cycle_detection_identifies_cycles_when_allowed() -> None:
    """Graphs constructed with allow_cycles=True report cycles and fail DAG validation."""
    cyclic = CausalGraph(
        nodes=["a", "b", "c"],
        edges=[("a", "b"), ("b", "c"), ("c", "a")],
        allow_cycles=True,
    )
    assert cyclic.has_cycle()
    assert not cyclic.is_dag()
    cycles = cyclic.find_cycles()
    assert len(cycles) == 1
    assert set(cycles[0]) == {"a", "b", "c"}

    with pytest.raises(CycleDetectedError):
        cyclic.topological_order()

    with pytest.raises(CycleDetectedError):
        validate_causal_graph(cyclic)


def test_human_readable_explanations() -> None:
    """Each variable receives a clear human-readable causal explanation."""
    graph = build_reference_causal_graph()
    explanations = graph.explain_all()

    assert set(explanations.keys()) == set(REFERENCE_VARIABLES)
    assert "Exogenous root variable" in explanations["machine_age"]
    assert "Terminal outcome variable" in explanations["failure"]
    assert "lubrication_level" in explanations["temperature"]
    assert "Indirect downstream descendants: failure, temperature" in explanations["maintenance_quality"]


def test_graph_comparison_utility() -> None:
    """compare_to_reference_graph accurately classifies matching, missing, extra, and reversed edges."""
    ref = build_reference_causal_graph()
    cand = CausalGraph(
        nodes=REFERENCE_VARIABLES,
        edges=[
            ("maintenance_quality", "lubrication_level"),  # matching
            ("temperature", "vibration"),  # reversed (ref has vibration -> temperature)
            ("maintenance_quality", "failure"),  # extra
        ],
    )
    comp = compare_to_reference_graph(cand, ref)
    assert comp.matching_edges == (("maintenance_quality", "lubrication_level"),)
    assert comp.reversed_edges == (("temperature", "vibration"),)
    assert comp.extra_edges == (("maintenance_quality", "failure"),)
    assert len(comp.missing_edges) == 14


def test_observational_structure_assessment_is_honest_and_distinct() -> None:
    """Observational assessment has provenance='estimated' and marks uncertain/unoriented links."""
    df = generate_industrial_dataset(n_samples=10_000, seed=42)
    assessment = assess_observational_structure(df)

    assert assessment.provenance == "estimated"
    assert assessment.sample_size == 10_000
    assert set(assessment.variables) == set(REQUIRED_COLUMNS)
    assert len(assessment.pair_assessments) == 21  # 7 choose 2
    assert "do not prove causation" in assessment.disclaimer.lower()

    # Observational assessment must surface undirected associations and uncertain pairs
    assert len(assessment.undirected_edges) > 0
    assert len(assessment.uncertain_pairs) > 0

    # Exogenous roots (machine_age, operating_pressure) are marginally independent
    # and must NOT be falsely reported as a confident direct adjacency due to collider bias
    pair_map = {frozenset((p.var_a, p.var_b)): p for p in assessment.pair_assessments}
    age_press = pair_map[frozenset(("machine_age", "operating_pressure"))]
    assert age_press.status in {"uncertain", "no_direct_link_detected"}


def test_ground_truth_consistency_with_synthetic_data() -> None:
    """Synthetic dataset is empirically consistent with the documented reference causal DAG."""
    df = generate_industrial_dataset(n_samples=10_000, seed=42)
    ref = build_reference_causal_graph()

    report = check_ground_truth_consistency(df, ref)
    assert report.sample_size == 10_000
    assert report.all_roots_approximately_independent
    assert len(report.edge_checks) == 16

    for check in report.edge_checks:
        assert check.direction_consistent, (
            f"Sign mismatch on {check.source} -> {check.target}: "
            f"expected {check.expected_polarity}, got partial_r={check.partial_r:.4f}"
        )
        assert check.status == "consistent", (
            f"Reference edge {check.source} -> {check.target} was {check.status} "
            f"(partial_r={check.partial_r:.4f}, p={check.partial_p:.2e})"
        )
