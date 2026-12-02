"use client";

import "@xyflow/react/dist/style.css";
import { useCallback, useEffect, useMemo } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  MarkerType,
  addEdge,
  useNodesState,
  useEdgesState,
  type Node,
  type Edge,
  type Connection,
} from "@xyflow/react";

export interface SimpleGraphNode {
  id: string;
  label?: string;
  x?: number;
  y?: number;
}

export interface SimpleGraphEdge {
  source: string;
  target: string;
  kind?: "reference" | "discovered_directed" | "discovered_undirected" | "custom";
  label?: string;
}

const DEFAULT_POSITIONS: Record<string, { x: number; y: number }> = {
  machine_age: { x: 40, y: 40 },
  maintenance_quality: { x: 40, y: 170 },
  operating_pressure: { x: 40, y: 300 },
  lubrication_level: { x: 270, y: 170 },
  vibration: { x: 500, y: 95 },
  temperature: { x: 500, y: 245 },
  failure: { x: 740, y: 170 },
};

function prettify(id: string): string {
  return id
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

function buildFlowNodes(nodes: SimpleGraphNode[]): Node[] {
  return nodes.map((n, idx) => {
    const pos =
      n.x !== undefined && n.y !== undefined
        ? { x: n.x, y: n.y }
        : DEFAULT_POSITIONS[n.id] ?? {
            x: 80 + (idx % 3) * 220,
            y: 60 + Math.floor(idx / 3) * 120,
          };
    const isFailure = n.id === "failure";
    return {
      id: n.id,
      position: pos,
      data: { label: n.label || prettify(n.id) },
      style: {
        background: isFailure ? "#fef2f2" : "#ffffff",
        color: isFailure ? "#991b1b" : "#0f172a",
        border: isFailure ? "2px solid #dc2626" : "1.5px solid #0f172a",
        borderRadius: 10,
        padding: "8px 14px",
        fontSize: 12,
        fontWeight: 600,
        minWidth: 138,
        textAlign: "center" as const,
        boxShadow: "0 1px 2px rgba(15,23,42,0.06)",
      },
    };
  });
}

function buildFlowEdges(edges: SimpleGraphEdge[]): Edge[] {
  return edges.map((e, idx) => {
    const isUndirected = e.kind === "discovered_undirected";
    const isDiscovered = e.kind === "discovered_directed";
    const stroke = isUndirected
      ? "#d97706"
      : isDiscovered
        ? "#2563eb"
        : "#0f172a";

    return {
      id: `${e.source}->${e.target}-${idx}`,
      source: e.source,
      target: e.target,
      label: e.label,
      animated: isUndirected,
      style: {
        stroke,
        strokeWidth: isUndirected ? 2 : 1.75,
        strokeDasharray: isUndirected ? "6 4" : undefined,
      },
      markerEnd: isUndirected
        ? undefined
        : {
            type: MarkerType.ArrowClosed,
            color: stroke,
            width: 16,
            height: 16,
          },
    };
  });
}

export function hasDirectedCycle(edges: Array<{ source: string; target: string }>): boolean {
  const adj = new Map<string, string[]>();
  const nodes = new Set<string>();
  for (const e of edges) {
    nodes.add(e.source);
    nodes.add(e.target);
    if (!adj.has(e.source)) adj.set(e.source, []);
    adj.get(e.source)!.push(e.target);
  }
  const state = new Map<string, number>(); // 0=unvisited, 1=visiting, 2=done
  const dfs = (u: string): boolean => {
    state.set(u, 1);
    for (const v of adj.get(u) ?? []) {
      const st = state.get(v) ?? 0;
      if (st === 1) return true;
      if (st === 0 && dfs(v)) return true;
    }
    state.set(u, 2);
    return false;
  };
  for (const n of Array.from(nodes)) {
    if ((state.get(n) ?? 0) === 0 && dfs(n)) return true;
  }
  return false;
}

interface CausalGraphCanvasProps {
  nodes: SimpleGraphNode[];
  edges: SimpleGraphEdge[];
  editable?: boolean;
  heightClass?: string;
  onEdgesChangeExternal?: (edges: SimpleGraphEdge[]) => void;
}

export function CausalGraphCanvas({
  nodes: inputNodes,
  edges: inputEdges,
  editable = false,
  heightClass = "h-[430px]",
  onEdgesChangeExternal,
}: CausalGraphCanvasProps) {
  const initialNodes = useMemo(() => buildFlowNodes(inputNodes), [inputNodes]);
  const initialEdges = useMemo(() => buildFlowEdges(inputEdges), [inputEdges]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  useEffect(() => {
    setNodes(buildFlowNodes(inputNodes));
  }, [inputNodes, setNodes]);

  useEffect(() => {
    setEdges(buildFlowEdges(inputEdges));
  }, [inputEdges, setEdges]);

  const onConnect = useCallback(
    (connection: Connection) => {
      if (!editable || !connection.source || !connection.target) return;
      if (connection.source === connection.target) return;
      setEdges((eds) => {
        const exists = eds.some(
          (e) =>
            e.source === connection.source && e.target === connection.target
        );
        if (exists) return eds;
        const next = addEdge(
          {
            ...connection,
            style: { stroke: "#0f172a", strokeWidth: 1.8 },
            markerEnd: {
              type: MarkerType.ArrowClosed,
              color: "#0f172a",
              width: 16,
              height: 16,
            },
          },
          eds
        );
        if (onEdgesChangeExternal) {
          onEdgesChangeExternal(
            next.map((e) => ({
              source: e.source,
              target: e.target,
              kind: "custom",
            }))
          );
        }
        return next;
      });
    },
    [editable, onEdgesChangeExternal, setEdges]
  );

  const onEdgeClick = useCallback(
    (_: React.MouseEvent, edge: Edge) => {
      if (!editable) return;
      setEdges((eds) => {
        const next = eds.filter((e) => e.id !== edge.id);
        if (onEdgesChangeExternal) {
          onEdgesChangeExternal(
            next.map((e) => ({
              source: e.source,
              target: e.target,
              kind: "custom",
            }))
          );
        }
        return next;
      });
    },
    [editable, onEdgesChangeExternal, setEdges]
  );

  return (
    <div
      className={`w-full ${heightClass} rounded-xl border border-slate-200 bg-slate-50 overflow-hidden`}
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={editable ? onConnect : undefined}
        onEdgeClick={editable ? onEdgeClick : undefined}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        nodesConnectable={editable}
        elementsSelectable={true}
      >
        <Background color="#cbd5e1" gap={18} />
        <Controls showInteractive={editable} />
        <MiniMap
          nodeColor={(n) => (n.id === "failure" ? "#dc2626" : "#0f172a")}
          maskColor="rgba(248, 250, 252, 0.7)"
        />
      </ReactFlow>
    </div>
  );
}
