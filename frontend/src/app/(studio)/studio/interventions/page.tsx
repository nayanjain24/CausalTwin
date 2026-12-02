"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  causalTwinApi,
  type AnalysisSummary,
  type CounterfactualRunRecord,
  type InterventionRunRecord,
} from "@/lib/causaltwin-api";
import { Button, buttonVariants } from "@/components/ui/button";
import { CounterfactualComparisonChart } from "@/components/causaltwin/telemetry-chart";
import { Activity, AlertCircle, Loader2, SlidersHorizontal } from "lucide-react";

const LEVER_SPECS: Record<
  string,
  { label: string; min: number; max: number; step: number; defaultVal: number; unit: string }
> = {
  lubrication_level: {
    label: "Lubrication Level",
    min: 0.05,
    max: 1.0,
    step: 0.01,
    defaultVal: 0.9,
    unit: "ratio",
  },
  maintenance_quality: {
    label: "Maintenance Quality",
    min: 0.0,
    max: 1.0,
    step: 0.05,
    defaultVal: 0.9,
    unit: "score",
  },
  operating_pressure: {
    label: "Operating Pressure",
    min: 1.0,
    max: 12.0,
    step: 0.2,
    defaultVal: 5.5,
    unit: "bar",
  },
  temperature: {
    label: "Temperature",
    min: 20.0,
    max: 150.0,
    step: 1.0,
    defaultVal: 68.0,
    unit: "°C",
  },
  vibration: {
    label: "Vibration",
    min: 0.1,
    max: 25.0,
    step: 0.2,
    defaultVal: 2.5,
    unit: "mm/s",
  },
};

function InterventionsWorkspace() {
  const searchParams = useSearchParams();
  const preselected = searchParams.get("analysis") ?? "";

  const [analyses, setAnalyses] = useState<AnalysisSummary[]>([]);
  const [analysisId, setAnalysisId] = useState(preselected);
  const [error, setError] = useState<string | null>(null);

  // Fleet Intervention State
  const [scenarioName, setScenarioName] = useState(
    "Restore Lubrication + Preventive Service"
  );
  const [enabledLevers, setEnabledLevers] = useState<Record<string, boolean>>({
    lubrication_level: true,
    maintenance_quality: false,
    operating_pressure: false,
    temperature: false,
    vibration: false,
  });
  const [leverValues, setLeverValues] = useState<Record<string, number>>({
    lubrication_level: 0.9,
    maintenance_quality: 0.9,
    operating_pressure: 5.5,
    temperature: 68.0,
    vibration: 2.5,
  });
  const [intLoading, setIntLoading] = useState(false);
  const [intResult, setIntResult] = useState<InterventionRunRecord | null>(null);

  // Unit Counterfactual State
  const [rowIndex, setRowIndex] = useState(0);
  const [cfVar, setCfVar] = useState("lubrication_level");
  const [cfVal, setCfVal] = useState(0.9);
  const [cfLoading, setCfLoading] = useState(false);
  const [cfResult, setCfResult] = useState<CounterfactualRunRecord | null>(null);

  useEffect(() => {
    causalTwinApi
      .listAnalyses()
      .then((res) => {
        setAnalyses(res.analyses);
        if (!preselected && res.analyses.length > 0) {
          setAnalysisId(res.analyses[0].analysis_id);
        }
      })
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Failed to load investigations."
        )
      );
  }, [preselected]);

  async function handleRunIntervention(e: React.FormEvent) {
    e.preventDefault();
    if (!analysisId) return;
    const interventions: Record<string, number> = {};
    for (const [k, on] of Object.entries(enabledLevers)) {
      if (on) interventions[k] = leverValues[k];
    }
    if (Object.keys(interventions).length === 0) {
      setError("Select at least one intervention lever.");
      return;
    }
    setIntLoading(true);
    setError(null);
    try {
      const res = await causalTwinApi.runIntervention(analysisId, {
        scenario_name: scenarioName,
        interventions,
        n_samples: 5000,
        n_bootstrap: 300,
        seed: 42,
      });
      setIntResult(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Intervention simulation failed."
      );
    } finally {
      setIntLoading(false);
    }
  }

  async function handleRunCounterfactual(e: React.FormEvent) {
    e.preventDefault();
    if (!analysisId) return;
    setCfLoading(true);
    setError(null);
    try {
      const res = await causalTwinApi.runCounterfactual(analysisId, {
        row_index: rowIndex,
        interventions: { [cfVar]: cfVal },
        n_mc_samples: 2000,
        seed: 42,
      });
      setCfResult(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Counterfactual evaluation failed."
      );
    } finally {
      setCfLoading(false);
    }
  }

  return (
    <div className="space-y-8">
      <header className="border-b border-slate-200 pb-6 space-y-2">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Studio · Rung 2 &amp; Rung 3 Lab
        </p>
        <h1 className="font-serif text-3xl font-bold text-slate-900">
          Interventions &amp; Counterfactuals
        </h1>
        <p className="text-sm text-slate-600">
          Simulate fleet-wide Pearl <code>do(X = x)</code> actions with 95%
          bootstrap confidence intervals, and abduct individual failed machines
          to test preventability.
        </p>
      </header>

      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      {analyses.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
          <p className="text-sm text-slate-700">
            Create an investigation first so intervention and counterfactual
            runs can be attached and persisted to its report.
          </p>
          <Link
            href="/studio/investigations/new"
            className={buttonVariants({ size: "sm" })}
          >
            New Investigation
          </Link>
        </div>
      ) : (
        <>
          <div className="rounded-xl border border-slate-200 bg-white p-4 flex flex-wrap items-center gap-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Active Investigation
            </span>
            <select
              value={analysisId}
              onChange={(e) => setAnalysisId(e.target.value)}
              className="flex-1 min-w-[260px] rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              {analyses.map((a) => (
                <option key={a.analysis_id} value={a.analysis_id}>
                  {a.title} ({a.analysis_id})
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Fleet do-Operator */}
            <form
              onSubmit={handleRunIntervention}
              className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5"
            >
              <div className="space-y-1">
                <h2 className="font-serif text-xl font-bold text-slate-900 flex items-center gap-2">
                  <SlidersHorizontal className="h-4 w-4" />
                  Fleet do-Operator Simulator
                </h2>
                <p className="text-xs text-slate-500">
                  Graph mutilation + 300 bootstrap resamples on the reference
                  SCM.
                </p>
              </div>

              <label className="block space-y-1">
                <span className="text-xs font-semibold text-slate-600">
                  Scenario Name
                </span>
                <input
                  type="text"
                  value={scenarioName}
                  onChange={(e) => setScenarioName(e.target.value)}
                  required
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>

              <div className="space-y-3">
                {Object.entries(LEVER_SPECS).map(([key, spec]) => (
                  <div
                    key={key}
                    className={`rounded-xl border p-3 space-y-2 ${
                      enabledLevers[key]
                        ? "border-slate-900 bg-slate-50"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    <label className="flex items-center justify-between text-xs font-semibold cursor-pointer">
                      <span className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={enabledLevers[key]}
                          onChange={(e) =>
                            setEnabledLevers((prev) => ({
                              ...prev,
                              [key]: e.target.checked,
                            }))
                          }
                          className="accent-slate-900"
                        />
                        {spec.label}
                      </span>
                      <span className="font-mono text-slate-700">
                        {leverValues[key]} {spec.unit}
                      </span>
                    </label>
                    {enabledLevers[key] ? (
                      <input
                        type="range"
                        min={spec.min}
                        max={spec.max}
                        step={spec.step}
                        value={leverValues[key]}
                        onChange={(e) =>
                          setLeverValues((prev) => ({
                            ...prev,
                            [key]: Number(e.target.value),
                          }))
                        }
                        className="w-full accent-slate-900"
                      />
                    ) : null}
                  </div>
                ))}
              </div>

              <Button type="submit" disabled={intLoading} className="w-full">
                {intLoading ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Activity className="mr-2 h-4 w-4" />
                )}
                Simulate do() Intervention
              </Button>

              {intResult ? (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2 text-xs">
                  <p className="font-semibold text-slate-900">
                    {intResult.result.scenario_name} ({intResult.run_id})
                  </p>
                  <div className="grid grid-cols-3 gap-2 font-mono">
                    <div className="rounded bg-white border border-slate-200 p-2">
                      <p className="text-[10px] text-slate-500 font-sans">
                        Baseline
                      </p>
                      <p className="font-bold">
                        {(intResult.result.baseline_failure_prob * 100).toFixed(
                          2
                        )}
                        %
                      </p>
                    </div>
                    <div className="rounded bg-white border border-slate-200 p-2">
                      <p className="text-[10px] text-slate-500 font-sans">
                        Post-do()
                      </p>
                      <p className="font-bold">
                        {(
                          intResult.result.interventional_failure_prob * 100
                        ).toFixed(2)}
                        %
                      </p>
                    </div>
                    <div className="rounded bg-slate-900 text-white p-2">
                      <p className="text-[10px] text-slate-300 font-sans">
                        Risk Reduction
                      </p>
                      <p className="font-bold">
                        {intResult.result.risk_reduction_pct.toFixed(1)}%
                      </p>
                    </div>
                  </div>
                  <p className="font-mono text-slate-700">
                    ATE: {intResult.result.ate.toFixed(4)} · 95% CI [
                    {intResult.result.ate_ci[0].toFixed(4)},{" "}
                    {intResult.result.ate_ci[1].toFixed(4)}]
                  </p>
                  {intResult.result.observational_contrast ? (
                    <p className="text-amber-900 bg-amber-50 border border-amber-200 rounded p-2">
                      Observational contrast P(Fail |{" "}
                      {intResult.result.observational_contrast.variable} ≈{" "}
                      {intResult.result.observational_contrast.target_value}) ={" "}
                      <strong>
                        {(
                          intResult.result.observational_contrast
                            .observational_failure_rate * 100
                        ).toFixed(2)}
                        %
                      </strong>{" "}
                      (n={intResult.result.observational_contrast.matching_rows}
                      ) — differs from causal do() due to confounding.
                    </p>
                  ) : null}
                </div>
              ) : null}
            </form>

            {/* Unit Counterfactual */}
            <form
              onSubmit={handleRunCounterfactual}
              className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5"
            >
              <div className="space-y-1">
                <h2 className="font-serif text-xl font-bold text-slate-900">
                  Unit-Level Counterfactual Analyzer
                </h2>
                <p className="text-xs text-slate-500">
                  Pearl Abduction → Action → Prediction on a specific machine
                  row.
                </p>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block space-y-1">
                  <span className="text-xs font-semibold text-slate-600">
                    Machine Row Index
                  </span>
                  <input
                    type="number"
                    min={0}
                    value={rowIndex}
                    onChange={(e) => setRowIndex(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
                  />
                </label>

                <label className="block space-y-1">
                  <span className="text-xs font-semibold text-slate-600">
                    Counterfactual Lever
                  </span>
                  <select
                    value={cfVar}
                    onChange={(e) => {
                      const next = e.target.value;
                      setCfVar(next);
                      setCfVal(LEVER_SPECS[next].defaultVal);
                    }}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {Object.entries(LEVER_SPECS).map(([k, spec]) => (
                      <option key={k} value={k}>
                        {spec.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <label className="block space-y-1.5 rounded-xl border border-slate-200 bg-slate-50 p-3">
                <div className="flex justify-between text-xs font-semibold">
                  <span>Counterfactual Value: do({cfVar})</span>
                  <span className="font-mono">
                    {cfVal} {LEVER_SPECS[cfVar].unit}
                  </span>
                </div>
                <input
                  type="range"
                  min={LEVER_SPECS[cfVar].min}
                  max={LEVER_SPECS[cfVar].max}
                  step={LEVER_SPECS[cfVar].step}
                  value={cfVal}
                  onChange={(e) => setCfVal(Number(e.target.value))}
                  className="w-full accent-slate-900"
                />
              </label>

              <Button type="submit" disabled={cfLoading} className="w-full">
                {cfLoading ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : null}
                Run Counterfactual Abduction
              </Button>

              {cfResult ? (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3 text-xs">
                  <div className="flex justify-between">
                    <span className="font-semibold text-slate-900">
                      Unit #{cfResult.result.row_index} (Observed failure:{" "}
                      {cfResult.result.factual_failure})
                    </span>
                    <span className="font-mono font-semibold">
                      ΔP ={" "}
                      {(cfResult.result.probability_change * 100).toFixed(1)}pp
                    </span>
                  </div>

                  <CounterfactualComparisonChart
                    factualProb={cfResult.result.factual_structural_prob}
                    counterfactualProb={
                      cfResult.result.counterfactual_failure_prob
                    }
                  />

                  <div className="rounded bg-white border border-slate-200 p-2.5 font-mono text-[11px] space-y-1">
                    <p>
                      Abducted noise: ε_Lub=
                      {cfResult.result.abducted_noise.lub_noise.toFixed(3)},
                      ε_Vib=
                      {cfResult.result.abducted_noise.vib_noise.toFixed(3)},
                      ε_Temp=
                      {cfResult.result.abducted_noise.temp_noise.toFixed(3)}
                    </p>
                    <p>
                      95% MC CI: [
                      {(cfResult.result.counterfactual_ci_95[0] * 100).toFixed(
                        1
                      )}
                      %,{" "}
                      {(cfResult.result.counterfactual_ci_95[1] * 100).toFixed(
                        1
                      )}
                      %]
                    </p>
                  </div>
                </div>
              ) : null}
            </form>
          </div>
        </>
      )}
    </div>
  );
}

export default function InterventionsPage() {
  return (
    <Suspense
      fallback={<p className="text-sm text-slate-500">Loading lab...</p>}
    >
      <InterventionsWorkspace />
    </Suspense>
  );
}
