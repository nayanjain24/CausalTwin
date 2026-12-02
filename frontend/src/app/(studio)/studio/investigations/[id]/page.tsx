"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  causalTwinApi,
  type AnalysisDetailResponse,
} from "@/lib/causaltwin-api";
import { Button, buttonVariants } from "@/components/ui/button";
import { CausalGraphCanvas } from "@/components/causaltwin/causal-graph";
import { InterventionComparisonChart } from "@/components/causaltwin/telemetry-chart";
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  FileText,
  GitBranch,
} from "lucide-react";

export default function InvestigationDetailPage() {
  const params = useParams<{ id: string }>();
  const analysisId = params.id;

  const [analysis, setAnalysis] = useState<AnalysisDetailResponse | null>(null);
  const [graphMode, setGraphMode] = useState<"discovered" | "reference">(
    "discovered"
  );
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!analysisId) return;
    causalTwinApi
      .getAnalysis(analysisId)
      .then((res) => setAnalysis(res))
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Failed to load investigation."
        )
      )
      .finally(() => setLoading(false));
  }, [analysisId]);

  if (loading) {
    return <p className="text-sm text-slate-500">Loading investigation...</p>;
  }

  if (error || !analysis) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-900 space-y-2">
        <p className="font-semibold flex items-center gap-2">
          <AlertCircle className="h-4 w-4" />
          {error || "Investigation not found"}
        </p>
        <Link href="/studio/investigations" className="underline text-xs">
          Back to Investigations
        </Link>
      </div>
    );
  }

  const nodes = analysis.graph.reference.nodes.map((id) => ({ id }));
  const edges =
    graphMode === "reference"
      ? analysis.graph.reference.edges.map((e) => ({
          source: e.source,
          target: e.target,
          kind: "reference" as const,
        }))
      : [
          ...analysis.graph.discovered.directed_edges.map((e) => ({
            source: e.source,
            target: e.target,
            kind: "discovered_directed" as const,
          })),
          ...analysis.graph.discovered.undirected_edges.map((e) => ({
            source: e.source,
            target: e.target,
            kind: "discovered_undirected" as const,
          })),
        ];

  const ev = analysis.graph.discovered.evaluation;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/studio/investigations"
          className="inline-flex items-center text-sm text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="mr-1.5 h-4 w-4" />
          All Investigations
        </Link>
        <div className="flex flex-wrap gap-2">
          <Link
            href={`/studio/interventions?analysis=${analysis.analysis_id}`}
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            <Activity className="mr-1.5 h-4 w-4" />
            Run do() &amp; Counterfactuals
          </Link>
          <Link
            href={`/studio/reports?analysis=${analysis.analysis_id}`}
            className={buttonVariants({ size: "sm" })}
          >
            <FileText className="mr-1.5 h-4 w-4" />
            14-Section Report &amp; PDF
          </Link>
        </div>
      </div>

      <header className="space-y-2 border-b border-slate-200 pb-6">
        <p className="text-xs font-mono text-slate-500">
          {analysis.analysis_id} · Dataset {analysis.dataset_id} ·{" "}
          {analysis.created_at}
        </p>
        <h1 className="font-serif text-3xl font-bold text-slate-900">
          {analysis.title}
        </h1>
        <p className="text-sm text-slate-600 max-w-3xl">
          {analysis.report.executive_summary}
        </p>
      </header>

      {/* Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs text-slate-500">Skeleton Precision</p>
          <p className="font-serif text-2xl font-bold">
            {ev.skeleton_precision.toFixed(3)}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs text-slate-500">Skeleton Recall</p>
          <p className="font-serif text-2xl font-bold">
            {ev.skeleton_recall.toFixed(3)}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs text-slate-500">Skeleton F1</p>
          <p className="font-serif text-2xl font-bold">
            {ev.skeleton_f1.toFixed(3)}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs text-slate-500">Orientation Acc.</p>
          <p className="font-serif text-2xl font-bold">
            {ev.orientation_accuracy.toFixed(3)}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs text-slate-500">High-Risk Units</p>
          <p className="font-serif text-2xl font-bold text-red-700">
            {analysis.diagnosis.high_risk_count}
          </p>
        </div>
      </div>

      {/* Causal Graph Viewer */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-serif text-xl font-bold text-slate-900 flex items-center gap-2">
              <GitBranch className="h-4 w-4" />
              Causal Graph Explorer
            </h2>
            <p className="text-xs text-slate-500">
              Blue solid = PC-Stable directed · Amber dashed = undirected
              (Markov equivalent) · Slate = expert reference SCM
            </p>
          </div>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant={graphMode === "discovered" ? "default" : "outline"}
              onClick={() => setGraphMode("discovered")}
            >
              PC-Stable Discovered ({analysis.graph.discovered.directed_edges.length}{" "}
              dir, {analysis.graph.discovered.undirected_edges.length} undir)
            </Button>
            <Button
              size="sm"
              variant={graphMode === "reference" ? "default" : "outline"}
              onClick={() => setGraphMode("reference")}
            >
              Reference SCM ({analysis.graph.reference.edges.length} edges)
            </Button>
          </div>
        </div>
        <CausalGraphCanvas nodes={nodes} edges={edges} heightClass="h-[400px]" />
        <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-3">
          {analysis.graph.observational_disclaimer}
        </p>
      </section>

      {/* Root Cause Driver Table */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <div>
          <h2 className="font-serif text-xl font-bold text-slate-900">
            Root-Cause Evidence (Observational vs. Structural Role)
          </h2>
          <p className="text-xs text-slate-600 mt-1">
            {analysis.diagnosis.methodology_note}
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs sm:text-sm border-collapse">
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2 pr-4">Variable</th>
                <th className="py-2 pr-4">Causal Role</th>
                <th className="py-2 pr-4">Spearman r (Obs)</th>
                <th className="py-2 pr-4">Partial r (Obs)</th>
                <th className="py-2">Physical Mechanism</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {analysis.diagnosis.drivers.map((d) => (
                <tr key={d.variable}>
                  <td className="py-2.5 pr-4 font-mono text-xs font-semibold text-slate-900">
                    {d.variable}
                  </td>
                  <td className="py-2.5 pr-4 text-xs">
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-800">
                      {d.causal_role}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-xs">
                    {d.spearman_corr_with_failure.toFixed(3)}
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-xs">
                    {d.partial_corr_with_failure.toFixed(3)}
                  </td>
                  <td className="py-2.5 text-xs text-slate-600">
                    {d.mechanism_summary}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Ranked Interventions */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <h2 className="font-serif text-xl font-bold text-slate-900">
          Ranked Interventional Recommendations (do-Operator)
        </h2>
        <InterventionComparisonChart items={analysis.recommendations.items} />
        <div className="grid gap-3 md:grid-cols-2">
          {analysis.recommendations.items.map((item) => (
            <div
              key={item.rank}
              className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-900">
                  #{item.rank} {item.scenario_name}
                </span>
                <span className="font-mono font-bold text-emerald-800">
                  -{item.risk_reduction_pct.toFixed(1)}%
                </span>
              </div>
              <p className="font-mono text-[11px] text-slate-600">
                ATE: {item.ate.toFixed(4)} (95% CI [{item.ate_ci_lower.toFixed(4)},{" "}
                {item.ate_ci_upper.toFixed(4)}])
              </p>
              <p className="text-slate-600">{item.rationale}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
