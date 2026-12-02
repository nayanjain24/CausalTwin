"use client";

import { useState } from "react";
import Link from "next/link";
import { FloatingMenu } from "@/components/floating-menu";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  causalTwinApi,
  type AnalysisDetailResponse,
  type InterventionRunRecord,
  type CounterfactualRunRecord,
} from "@/lib/causaltwin-api";
import { CausalGraphCanvas } from "@/components/causaltwin/causal-graph";
import { InterventionComparisonChart } from "@/components/causaltwin/telemetry-chart";
import { AlertCircle, ArrowRight, CheckCircle2, Loader2, Play } from "lucide-react";

export default function LiveDemoPage() {
  const [running, setRunning] = useState(false);
  const [stepMsg, setStepMsg] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisDetailResponse | null>(null);
  const [intervention, setIntervention] =
    useState<InterventionRunRecord | null>(null);
  const [counterfactual, setCounterfactual] =
    useState<CounterfactualRunRecord | null>(null);

  async function runFullDemo() {
    setRunning(true);
    setError(null);
    setAnalysis(null);
    setIntervention(null);
    setCounterfactual(null);

    try {
      setStepMsg("1/4 Generating 3,000-machine synthetic industrial dataset...");
      const ds = await causalTwinApi.createDataset({
        mode: "synthetic",
        name: "Live Demo — Rotating Machinery Fleet",
        n_samples: 3000,
        seed: 42,
      });

      setStepMsg("2/4 Running PC-Stable causal discovery & root-cause audit...");
      const an = await causalTwinApi.createAnalysis({
        dataset_id: ds.dataset_id,
        title: "Live Demo Root-Cause Investigation",
        alpha: 0.01,
        test_name: "spearman_fisher_z",
        use_physical_tiers: true,
        seed: 42,
      });
      setAnalysis(an);

      setStepMsg("3/4 Simulating do(lubrication_level = 0.88) with 200 bootstrap CIs...");
      const intRun = await causalTwinApi.runIntervention(an.analysis_id, {
        scenario_name: "Restore Lubrication Film (do=0.88)",
        interventions: { lubrication_level: 0.88 },
        n_samples: 3000,
        n_bootstrap: 200,
        seed: 42,
      });
      setIntervention(intRun);

      setStepMsg("4/4 Running unit-level Pearl counterfactual on top high-risk machine...");
      const topRow = an.diagnosis.high_risk_alerts[0]?.row_index ?? 0;
      const cfRun = await causalTwinApi.runCounterfactual(an.analysis_id, {
        row_index: topRow,
        interventions: { lubrication_level: 0.88 },
        n_mc_samples: 1500,
        seed: 42,
      });
      setCounterfactual(cfRun);
      setStepMsg("Completed full end-to-end causal investigation.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to run live demo against FastAPI backend."
      );
    } finally {
      setRunning(false);
    }
  }

  const discoveredNodes =
    analysis?.graph.reference.nodes.map((id) => ({ id })) ?? [];
  const discoveredEdges = analysis
    ? [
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
      ]
    : [];

  return (
    <>
      <div className="container mx-auto max-w-5xl py-14 space-y-8">
        <header className="space-y-4 border-b border-slate-200 pb-8">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Live Backend Execution
          </p>
          <h1 className="font-serif text-4xl md:text-5xl font-bold text-slate-900">
            Interactive CausalTwin Demo
          </h1>
          <p className="text-base text-slate-600 max-w-2xl">
            Click below to execute the complete 4-stage CausalTwin pipeline live
            against your FastAPI backend: dataset generation, PC-Stable causal
            discovery, do-operator intervention with 95% bootstrap CIs, and
            unit-level Pearl counterfactual abduction.
          </p>
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Button size="lg" onClick={runFullDemo} disabled={running}>
              {running ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <Play className="mr-2 h-4 w-4" />
              )}
              {running ? "Running Pipeline..." : "Run Live 4-Stage Demo"}
            </Button>
            <Link
              href="/studio"
              className={buttonVariants({ variant: "outline", size: "lg" })}
            >
              Open Full Studio
              <ArrowRight className="ml-1.5 h-4 w-4" />
            </Link>
          </div>
          {stepMsg && !error ? (
            <p className="text-xs font-mono text-slate-600 flex items-center gap-2">
              {running ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
              )}
              {stepMsg}
            </p>
          ) : null}
        </header>

        {error ? (
          <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-900 space-y-2">
            <p className="font-semibold flex items-center gap-2">
              <AlertCircle className="h-4 w-4" />
              Backend Connection Required
            </p>
            <p>{error}</p>
            <p className="text-xs text-red-800">
              Start FastAPI locally with{" "}
              <code>uvicorn backend.api.app:app --port 8000</code> or configure
              the API URL in{" "}
              <Link href="/studio/settings" className="underline font-semibold">
                Studio Settings
              </Link>
              .
            </p>
          </div>
        ) : null}

        {analysis ? (
          <div className="space-y-8">
            <div className="grid gap-4 sm:grid-cols-4">
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Skeleton Precision</p>
                <p className="font-serif text-2xl font-bold">
                  {analysis.graph.discovered.evaluation.skeleton_precision.toFixed(
                    3
                  )}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Skeleton F1</p>
                <p className="font-serif text-2xl font-bold">
                  {analysis.graph.discovered.evaluation.skeleton_f1.toFixed(3)}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">Observed Failure Rate</p>
                <p className="font-serif text-2xl font-bold">
                  {(analysis.diagnosis.failure_rate * 100).toFixed(2)}%
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <p className="text-xs text-slate-500">High-Risk Units</p>
                <p className="font-serif text-2xl font-bold">
                  {analysis.diagnosis.high_risk_count}
                </p>
              </div>
            </div>

            <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-serif text-xl font-bold text-slate-900">
                  Discovered Causal Graph (PC-Stable)
                </h2>
                <Link
                  href={`/studio/investigations/${analysis.analysis_id}`}
                  className={buttonVariants({ variant: "outline", size: "sm" })}
                >
                  Inspect Full Investigation
                </Link>
              </div>
              <CausalGraphCanvas
                nodes={discoveredNodes}
                edges={discoveredEdges}
                heightClass="h-[360px]"
              />
            </section>

            <section className="grid gap-6 md:grid-cols-2">
              {intervention ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Stage 3 · do-Operator Intervention
                  </p>
                  <h3 className="font-serif text-xl font-bold">
                    {intervention.result.scenario_name}
                  </h3>
                  <p className="text-sm text-slate-700">
                    Baseline Failure:{" "}
                    <strong className="font-mono">
                      {(intervention.result.baseline_failure_prob * 100).toFixed(
                        2
                      )}
                      %
                    </strong>{" "}
                    → Post-do():{" "}
                    <strong className="font-mono">
                      {(
                        intervention.result.interventional_failure_prob * 100
                      ).toFixed(2)}
                      %
                    </strong>
                  </p>
                  <p className="text-sm font-semibold text-emerald-800">
                    Relative Risk Reduction:{" "}
                    {intervention.result.risk_reduction_pct.toFixed(1)}% (95% CI
                    [{intervention.result.risk_reduction_ci[0].toFixed(1)}%,{" "}
                    {intervention.result.risk_reduction_ci[1].toFixed(1)}%])
                  </p>
                  <InterventionComparisonChart
                    items={analysis.recommendations.items.slice(0, 4)}
                  />
                </div>
              ) : null}

              {counterfactual ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Stage 4 · Unit-Level Counterfactual
                  </p>
                  <h3 className="font-serif text-xl font-bold">
                    Machine Row #{counterfactual.result.row_index}
                  </h3>
                  <p className="text-sm text-slate-700">
                    Factual structural risk:{" "}
                    <strong className="font-mono text-red-700">
                      {(
                        counterfactual.result.factual_structural_prob * 100
                      ).toFixed(1)}
                      %
                    </strong>{" "}
                    → Counterfactual risk under{" "}
                    <code>do(lubrication_level=0.88)</code>:{" "}
                    <strong className="font-mono text-emerald-700">
                      {(
                        counterfactual.result.counterfactual_failure_prob * 100
                      ).toFixed(1)}
                      %
                    </strong>
                  </p>
                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-xs font-mono space-y-1">
                    <p>
                      Abducted noise: ε_Lub=
                      {counterfactual.result.abducted_noise.lub_noise.toFixed(3)},
                      ε_Vib=
                      {counterfactual.result.abducted_noise.vib_noise.toFixed(3)},
                      ε_Temp=
                      {counterfactual.result.abducted_noise.temp_noise.toFixed(3)}
                    </p>
                    <p>
                      ΔTemperature:{" "}
                      {(counterfactual.result.sensor_deltas.temperature ?? 0).toFixed(
                        2
                      )}{" "}
                      °C | ΔVibration:{" "}
                      {(counterfactual.result.sensor_deltas.vibration ?? 0).toFixed(
                        2
                      )}{" "}
                      mm/s
                    </p>
                  </div>
                </div>
              ) : null}
            </section>
          </div>
        ) : null}
      </div>
      <FloatingMenu />
    </>
  );
}
