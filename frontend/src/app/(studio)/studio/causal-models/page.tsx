"use client";

import { useEffect, useState } from "react";
import { causalTwinApi, type SavedCausalModel } from "@/lib/causaltwin-api";
import {
  CausalGraphCanvas,
  hasDirectedCycle,
  type SimpleGraphEdge,
  type SimpleGraphNode,
} from "@/components/causaltwin/causal-graph";
import { Button } from "@/components/ui/button";
import { AlertCircle, CheckCircle2, GitBranch, RotateCcw, Save } from "lucide-react";

const DEFAULT_NODES: SimpleGraphNode[] = [
  { id: "machine_age" },
  { id: "maintenance_quality" },
  { id: "operating_pressure" },
  { id: "lubrication_level" },
  { id: "vibration" },
  { id: "temperature" },
  { id: "failure" },
];

const DEFAULT_EDGES: SimpleGraphEdge[] = [
  { source: "machine_age", target: "lubrication_level", kind: "custom" },
  { source: "machine_age", target: "vibration", kind: "custom" },
  { source: "machine_age", target: "temperature", kind: "custom" },
  { source: "machine_age", target: "failure", kind: "custom" },
  { source: "maintenance_quality", target: "lubrication_level", kind: "custom" },
  { source: "maintenance_quality", target: "vibration", kind: "custom" },
  { source: "operating_pressure", target: "lubrication_level", kind: "custom" },
  { source: "operating_pressure", target: "vibration", kind: "custom" },
  { source: "operating_pressure", target: "temperature", kind: "custom" },
  { source: "operating_pressure", target: "failure", kind: "custom" },
  { source: "lubrication_level", target: "vibration", kind: "custom" },
  { source: "lubrication_level", target: "temperature", kind: "custom" },
  { source: "lubrication_level", target: "failure", kind: "custom" },
  { source: "vibration", target: "temperature", kind: "custom" },
  { source: "vibration", target: "failure", kind: "custom" },
  { source: "temperature", target: "failure", kind: "custom" },
];

export default function CausalModelsPage() {
  const [name, setName] = useState("Custom Plant Domain DAG");
  const [nodes, setNodes] = useState<SimpleGraphNode[]>(DEFAULT_NODES);
  const [edges, setEdges] = useState<SimpleGraphEdge[]>(DEFAULT_EDGES);
  const [assumptionsText, setAssumptionsText] = useState(
    "No unmeasured confounders between maintenance_quality and failure\nAcyclic physical propagation from roots to failure"
  );
  const [savedModels, setSavedModels] = useState<SavedCausalModel[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const cyclic = hasDirectedCycle(edges);

  async function refreshModels() {
    try {
      const res = await causalTwinApi.listModels();
      setSavedModels(res.models);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load saved models."
      );
    }
  }

  useEffect(() => {
    refreshModels();
  }, []);

  async function handleSave() {
    if (cyclic) {
      setError(
        "Causal graphs must be acyclic (DAG). Remove a cycle edge before saving."
      );
      return;
    }
    setSaving(true);
    setError(null);
    setStatusMsg(null);
    try {
      const assumptions = assumptionsText
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await causalTwinApi.saveModel({
        name,
        nodes,
        edges: edges.map((e) => ({
          source: e.source,
          target: e.target,
          type: e.kind ?? "custom",
        })),
        assumptions,
      });
      setStatusMsg(`Saved model '${res.name}' (${res.model_id}).`);
      await refreshModels();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save model.");
    } finally {
      setSaving(false);
    }
  }

  function loadModel(model: SavedCausalModel) {
    setName(model.name);
    setNodes(model.nodes);
    setEdges(
      model.edges.map((e) => ({
        source: e.source,
        target: e.target,
        kind: "custom",
      }))
    );
    setAssumptionsText(model.assumptions.join("\n"));
    setStatusMsg(`Loaded '${model.name}'.`);
  }

  return (
    <div className="space-y-8">
      <header className="border-b border-slate-200 pb-6 space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Studio · Interactive DAG Builder
        </p>
        <h1 className="font-serif text-3xl font-bold text-slate-900">
          Causal Model Builder
        </h1>
        <p className="text-sm text-slate-600">
          Drag between node handles to add directed causal edges, click any edge
          to delete it, verify acyclicity, and persist domain DAGs to SQLite.
        </p>
      </header>

      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      {statusMsg ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      ) : null}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <label className="flex-1 min-w-[220px] space-y-1">
            <span className="text-xs font-semibold text-slate-600">
              Model Name
            </span>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <div className="flex items-center gap-2">
            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                cyclic
                  ? "bg-red-100 text-red-900"
                  : "bg-emerald-100 text-emerald-900"
              }`}
            >
              {cyclic ? "Cycle Detected (Invalid DAG)" : `Valid DAG · ${edges.length} edges`}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setNodes(DEFAULT_NODES);
                setEdges(DEFAULT_EDGES);
                setError(null);
              }}
            >
              <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
              Reset Reference
            </Button>
            <Button size="sm" onClick={handleSave} disabled={saving || cyclic}>
              <Save className="mr-1.5 h-3.5 w-3.5" />
              Save Model
            </Button>
          </div>
        </div>

        <CausalGraphCanvas
          nodes={nodes}
          edges={edges}
          editable={true}
          heightClass="h-[440px]"
          onEdgesChangeExternal={(next) => setEdges(next)}
        />

        <label className="block space-y-1">
          <span className="text-xs font-semibold text-slate-600">
            Documented Domain Assumptions (one per line)
          </span>
          <textarea
            rows={3}
            value={assumptionsText}
            onChange={(e) => setAssumptionsText(e.target.value)}
            className="w-full rounded-lg border border-slate-300 p-3 text-xs font-mono"
          />
        </label>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <h2 className="font-serif text-lg font-bold text-slate-900 flex items-center gap-2">
          <GitBranch className="h-4 w-4" />
          Saved Custom Models ({savedModels.length})
        </h2>
        {savedModels.length === 0 ? (
          <p className="text-sm text-slate-500">
            No custom models saved yet. Edit the DAG above and click Save Model.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100 text-sm">
            {savedModels.map((m) => (
              <li
                key={m.model_id}
                className="py-3 flex flex-wrap items-center justify-between gap-2"
              >
                <div>
                  <p className="font-semibold text-slate-900">{m.name}</p>
                  <p className="text-xs text-slate-500 font-mono">
                    {m.model_id} · {m.nodes.length} nodes · {m.edges.length}{" "}
                    edges · {m.created_at}
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => loadModel(m)}
                >
                  Load into Builder
                </Button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
