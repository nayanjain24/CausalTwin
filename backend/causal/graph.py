"""Causal DAG engine and reference industrial failure graph for CausalTwin."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Iterable, Literal

import networkx as nx

GraphProvenance = Literal["reference", "estimated", "custom"]
EdgePolarity = Literal["+", "-", "unknown"]

REFERENCE_VARIABLES: Final[tuple[str, ...]] = (
    "machine_age",
    "maintenance_quality",
    "operating_pressure",
    "lubrication_level",
    "vibration",
    "temperature",
    "failure",
)


class CausalGraphError(ValueError):
    """Base exception for invalid causal graph operations or structures."""


class CycleDetectedError(CausalGraphError):
    """Raised when a directed cycle is detected in a graph required to be a DAG."""


@dataclass(frozen=True)
class CausalEdge:
    """Directed causal relationship between two system variables."""

    source: str
    target: str
    polarity: EdgePolarity = "unknown"
    mechanism: str = ""
    is_nonlinear: bool = False


class CausalGraph:
    """Directed Acyclic Graph (DAG) representation for industrial causal analysis.

    Wraps a ``networkx.DiGraph`` with explicit provenance tracking so that a
    known domain/ground-truth reference graph is never conflated with an
    observationally estimated graph.
    """

    def __init__(
        self,
        nodes: Iterable[str] | None = None,
        edges: Iterable[CausalEdge | tuple[str, str]] | None = None,
        *,
        name: str = "CausalGraph",
        provenance: GraphProvenance = "custom",
        allow_cycles: bool = False,
    ) -> None:
        self.name = name
        self.provenance: GraphProvenance = provenance
        self._graph: nx.DiGraph = nx.DiGraph()

        if nodes is not None:
            for node in nodes:
                self.add_node(node)

        if edges is not None:
            for edge in edges:
                if isinstance(edge, CausalEdge):
                    self.add_edge(
                        edge.source,
                        edge.target,
                        polarity=edge.polarity,
                        mechanism=edge.mechanism,
                        is_nonlinear=edge.is_nonlinear,
                        check_cycle=not allow_cycles,
                    )
                else:
                    src, dst = edge
                    self.add_edge(src, dst, check_cycle=not allow_cycles)

    def add_node(self, node: str, *, description: str = "") -> None:
        """Add a variable node to the graph."""
        if not isinstance(node, str) or not node.strip():
            raise CausalGraphError("Node name must be a non-empty string.")
        self._graph.add_node(node, description=description)

    def add_edge(
        self,
        source: str,
        target: str,
        *,
        polarity: EdgePolarity = "unknown",
        mechanism: str = "",
        is_nonlinear: bool = False,
        check_cycle: bool = True,
    ) -> None:
        """Add a directed edge ``source -> target``.

        Args:
            source: Parent variable name.
            target: Child variable name.
            polarity: Expected directional sign (``'+'``, ``'-'``, or ``'unknown'``).
            mechanism: Human-readable physical or operational explanation.
            is_nonlinear: Whether the structural relationship is nonlinear.
            check_cycle: If True, reject self-loops and edges that introduce a cycle.

        Raises:
            CycleDetectedError: If ``check_cycle`` is True and adding the edge creates a cycle.
        """
        if not isinstance(source, str) or not source.strip():
            raise CausalGraphError("Source node name must be a non-empty string.")
        if not isinstance(target, str) or not target.strip():
            raise CausalGraphError("Target node name must be a non-empty string.")

        if check_cycle and source == target:
            raise CycleDetectedError(f"Self-loop detected on variable '{source}'.")

        existed_src = source in self._graph
        existed_dst = target in self._graph
        had_edge = self._graph.has_edge(source, target)
        prev_data = dict(self._graph.edges[source, target]) if had_edge else None

        edge_obj = CausalEdge(
            source=source,
            target=target,
            polarity=polarity,
            mechanism=mechanism,
            is_nonlinear=is_nonlinear,
        )
        self._graph.add_edge(source, target, edge=edge_obj)

        if check_cycle and not nx.is_directed_acyclic_graph(self._graph):
            # Roll back mutation before raising
            if had_edge and prev_data is not None:
                self._graph.edges[source, target].update(prev_data)
            else:
                self._graph.remove_edge(source, target)
                if not existed_src:
                    self._graph.remove_node(source)
                if not existed_dst and target != source:
                    self._graph.remove_node(target)
            raise CycleDetectedError(
                f"Adding edge '{source} -> {target}' introduces a directed cycle."
            )

    def _require_node(self, node: str) -> None:
        if node not in self._graph:
            raise CausalGraphError(f"Variable '{node}' is not present in graph '{self.name}'.")

    @property
    def nodes(self) -> list[str]:
        """Return all variable names in insertion order."""
        return list(self._graph.nodes())

    @property
    def edges(self) -> list[CausalEdge]:
        """Return all directed edges as ``CausalEdge`` records."""
        return [data["edge"] for _, _, data in self._graph.edges(data=True)]

    def edge_tuples(self) -> list[tuple[str, str]]:
        """Return all directed edges as ``(source, target)`` tuples."""
        return list(self._graph.edges())

    def has_node(self, node: str) -> bool:
        """Return True if ``node`` exists in the graph."""
        return node in self._graph

    def has_edge(self, source: str, target: str) -> bool:
        """Return True if directed edge ``source -> target`` exists."""
        return self._graph.has_edge(source, target)

    def get_edge(self, source: str, target: str) -> CausalEdge:
        """Return the ``CausalEdge`` metadata for ``source -> target``."""
        if not self._graph.has_edge(source, target):
            raise CausalGraphError(
                f"Directed edge '{source} -> {target}' does not exist in graph '{self.name}'."
            )
        return self._graph.edges[source, target]["edge"]

    def get_parents(self, node: str) -> list[str]:
        """Return direct causal parents of ``node`` (sorted)."""
        self._require_node(node)
        return sorted(self._graph.predecessors(node))

    def get_children(self, node: str) -> list[str]:
        """Return direct causal children of ``node`` (sorted)."""
        self._require_node(node)
        return sorted(self._graph.successors(node))

    def get_ancestors(self, node: str) -> set[str]:
        """Return all upstream causal ancestors of ``node``."""
        self._require_node(node)
        return set(nx.ancestors(self._graph, node))

    def get_descendants(self, node: str) -> set[str]:
        """Return all downstream causal descendants of ``node``."""
        self._require_node(node)
        return set(nx.descendants(self._graph, node))

    def get_root_nodes(self) -> list[str]:
        """Return exogenous root variables (in-degree == 0), sorted."""
        return sorted(n for n, deg in self._graph.in_degree() if deg == 0)

    def get_sink_nodes(self) -> list[str]:
        """Return terminal outcome variables (out-degree == 0), sorted."""
        return sorted(n for n, deg in self._graph.out_degree() if deg == 0)

    def has_cycle(self) -> bool:
        """Return True if the graph contains any directed cycle (including self-loops)."""
        return not nx.is_directed_acyclic_graph(self._graph)

    def find_cycles(self) -> list[list[str]]:
        """Return all elementary directed cycles in the graph."""
        return list(nx.simple_cycles(self._graph))

    def is_dag(self) -> bool:
        """Return True if the graph is a valid Directed Acyclic Graph."""
        return nx.is_directed_acyclic_graph(self._graph)

    def topological_order(self) -> list[str]:
        """Return a deterministic topological ordering of all variables.

        Raises:
            CycleDetectedError: If the graph contains a cycle.
        """
        if self.has_cycle():
            cycles = self.find_cycles()
            raise CycleDetectedError(
                f"Cannot compute topological order: graph contains cycles {cycles}."
            )
        return list(nx.lexicographical_topological_sort(self._graph))

    def to_networkx(self) -> nx.DiGraph:
        """Return a defensive copy of the underlying ``networkx.DiGraph``."""
        return self._graph.copy()

    def explain_variable(self, node: str) -> str:
        """Generate a human-readable causal explanation for a single variable."""
        self._require_node(node)
        parents = self.get_parents(node)
        children = self.get_children(node)
        ancestors = sorted(self.get_ancestors(node))
        descendants = sorted(self.get_descendants(node))

        lines: list[str] = [f"Variable: {node} (graph provenance: {self.provenance})"]

        if not parents:
            lines.append("  Role: Exogenous root variable (no causal parents in this model).")
        elif not children:
            lines.append("  Role: Terminal outcome variable (no downstream children).")
        else:
            lines.append("  Role: Intermediate physical/operational state variable.")

        if parents:
            lines.append("  Direct causes (parents):")
            for p in parents:
                edge = self.get_edge(p, node)
                nl_tag = " [nonlinear]" if edge.is_nonlinear else ""
                mech = f" — {edge.mechanism}" if edge.mechanism else ""
                lines.append(f"    - {p} ({edge.polarity}){nl_tag}{mech}")
        else:
            lines.append("  Direct causes (parents): none")

        if children:
            lines.append("  Direct effects (children):")
            for c in children:
                edge = self.get_edge(node, c)
                nl_tag = " [nonlinear]" if edge.is_nonlinear else ""
                mech = f" — {edge.mechanism}" if edge.mechanism else ""
                lines.append(f"    - {c} ({edge.polarity}){nl_tag}{mech}")
        else:
            lines.append("  Direct effects (children): none")

        indirect_ancestors = sorted(set(ancestors) - set(parents))
        indirect_descendants = sorted(set(descendants) - set(children))
        if indirect_ancestors:
            lines.append(f"  Indirect upstream ancestors: {', '.join(indirect_ancestors)}")
        if indirect_descendants:
            lines.append(f"  Indirect downstream descendants: {', '.join(indirect_descendants)}")

        return "\n".join(lines)

    def explain_all(self) -> dict[str, str]:
        """Generate human-readable explanations for all variables in topological order."""
        order = self.topological_order() if self.is_dag() else sorted(self.nodes)
        return {node: self.explain_variable(node) for node in order}

    def to_ascii_summary(self) -> str:
        """Return a concise text summary of the graph structure."""
        lines = [
            f"{self.name} [provenance={self.provenance}, nodes={len(self.nodes)}, "
            f"edges={len(self.edges)}, is_dag={self.is_dag()}]",
            f"  Roots: {', '.join(self.get_root_nodes()) or 'none'}",
            f"  Sinks: {', '.join(self.get_sink_nodes()) or 'none'}",
        ]
        if self.is_dag():
            lines.append(f"  Topological order: {' -> '.join(self.topological_order())}")
        lines.append("  Directed edges:")
        for src in (self.topological_order() if self.is_dag() else sorted(self.nodes)):
            for dst in self.get_children(src):
                edge = self.get_edge(src, dst)
                nl = " [nonlinear]" if edge.is_nonlinear else ""
                lines.append(f"    {src} --({edge.polarity})--> {dst}{nl}")
        return "\n".join(lines)


def build_reference_causal_graph() -> CausalGraph:
    """Build the known reference causal DAG matching ``docs/CAUSAL_GROUND_TRUTH.md``.

    This graph encodes the documented synthetic ground truth and is explicitly
    tagged with ``provenance='reference'`` to distinguish it from any graph
    estimated from observational data.
    """
    reference_edges: tuple[CausalEdge, ...] = (
        # Into lubrication_level
        CausalEdge(
            source="maintenance_quality",
            target="lubrication_level",
            polarity="+",
            mechanism="Scheduled servicing replenishes lubricant and maintains oil film health.",
            is_nonlinear=False,
        ),
        CausalEdge(
            source="machine_age",
            target="lubrication_level",
            polarity="-",
            mechanism="Progressive seal wear accelerates lubricant depletion with age.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="operating_pressure",
            target="lubrication_level",
            polarity="-",
            mechanism="Higher operating pressure increases oil film stress and leakage.",
            is_nonlinear=False,
        ),
        # Into vibration
        CausalEdge(
            source="machine_age",
            target="vibration",
            polarity="+",
            mechanism="Cumulative bearing and rotor wear increases mechanical vibration.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="lubrication_level",
            target="vibration",
            polarity="-",
            mechanism="Low lubrication triggers exponential boundary-friction vibration spikes.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="operating_pressure",
            target="vibration",
            polarity="+",
            mechanism="Higher hydraulic/mechanical load amplifies vibration and compounds low-lubrication wear.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="maintenance_quality",
            target="vibration",
            polarity="-",
            mechanism="Proper alignment and rotor balancing reduce baseline vibration.",
            is_nonlinear=False,
        ),
        # Into temperature
        CausalEdge(
            source="operating_pressure",
            target="temperature",
            polarity="+",
            mechanism="Higher compression/hydraulic load raises baseline thermal output and interacts with low lubrication.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="lubrication_level",
            target="temperature",
            polarity="-",
            mechanism="Poor lubrication causes quadratic dry-friction heating.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="vibration",
            target="temperature",
            polarity="+",
            mechanism="Mechanical vibration energy dissipates as heat in bearings and housings.",
            is_nonlinear=False,
        ),
        CausalEdge(
            source="machine_age",
            target="temperature",
            polarity="+",
            mechanism="Fouling and aging degrade heat-exchanger and cooling efficiency.",
            is_nonlinear=False,
        ),
        # Into failure
        CausalEdge(
            source="temperature",
            target="failure",
            polarity="+",
            mechanism="Thermal overload above threshold causes lubricant breakdown and component distortion.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="vibration",
            target="failure",
            polarity="+",
            mechanism="Excessive vibration triggers bearing seizure or structural fatigue failure.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="operating_pressure",
            target="failure",
            polarity="+",
            mechanism="Overpressure above 8.5 bar induces seal and housing rupture stress.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="lubrication_level",
            target="failure",
            polarity="-",
            mechanism="Severe lubricant starvation (< 0.35) creates direct mechanical seizure risk.",
            is_nonlinear=True,
        ),
        CausalEdge(
            source="machine_age",
            target="failure",
            polarity="+",
            mechanism="Cumulative material fatigue elevates baseline failure hazard.",
            is_nonlinear=False,
        ),
    )

    return CausalGraph(
        nodes=REFERENCE_VARIABLES,
        edges=reference_edges,
        name="CausalTwin Reference Industrial DAG",
        provenance="reference",
        allow_cycles=False,
    )
