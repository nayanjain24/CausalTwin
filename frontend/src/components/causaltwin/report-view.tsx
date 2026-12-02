"use client";

import type { FullReportResponse } from "@/lib/causaltwin-api";
import { Button } from "@/components/ui/button";
import { Download, FileJson, Printer } from "lucide-react";

function downloadBlob(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function buildMarkdownReport(data: FullReportResponse): string {
  const { report, causal_model, root_cause_evidence, recommendations } = data;
  const lines = [
    `# CausalTwin Investigation Report: ${data.title}`,
    `Analysis ID: \`${data.analysis_id}\` | Generated: ${report.reproducibility.timestamp}`,
    "",
    "## 1. Executive Summary",
    report.executive_summary,
    "",
    "## 2. Dataset Description",
    `- Dataset: ${report.dataset_description.name} (\`${report.dataset_description.dataset_id}\`)`,
    `- Source: ${report.dataset_description.source_type}`,
    `- Rows: ${report.dataset_description.n_rows.toLocaleString()}`,
    `- Failure Rate: ${(report.dataset_description.failure_rate * 100).toFixed(2)}%`,
    "",
    "## 3. Data Quality Audit",
    `- Missing values: ${report.data_quality.total_missing}`,
    `- Duplicate rows: ${report.data_quality.duplicate_rows}`,
    `- Valid schema: ${report.data_quality.valid ? "Yes" : "No"}`,
    "",
    "## 4. Research Question",
    report.research_question,
    "",
    "## 5. Observational Discovery Evaluation (PC-Stable)",
    `- Algorithm: ${causal_model.discovered.algorithm}`,
    `- Skeleton Precision: ${causal_model.discovered.evaluation.skeleton_precision.toFixed(3)}`,
    `- Skeleton Recall: ${causal_model.discovered.evaluation.skeleton_recall.toFixed(3)}`,
    `- Skeleton F1: ${causal_model.discovered.evaluation.skeleton_f1.toFixed(3)}`,
    `- Orientation Accuracy: ${causal_model.discovered.evaluation.orientation_accuracy.toFixed(3)}`,
    "",
    "## 6. Root-Cause Driver Evidence",
    ...root_cause_evidence.drivers.map(
      (d) =>
        `- **${d.variable}** (${d.causal_role}): Spearman r=${d.spearman_corr_with_failure.toFixed(3)}, Partial r=${d.partial_corr_with_failure.toFixed(3)}`
    ),
    "",
    "## 7. Recommended Interventions (Reference SCM do-Operator)",
    ...recommendations.items.map(
      (r) =>
        `${r.rank}. **${r.scenario_name}**: ATE=${r.ate.toFixed(4)} [${r.ate_ci_lower.toFixed(4)}, ${r.ate_ci_upper.toFixed(4)}], Risk Reduction=${r.risk_reduction_pct.toFixed(1)}%`
    ),
    "",
    "## 8. Identification Assumptions",
    ...report.identification_assumptions.map((a) => `- ${a}`),
    "",
    "## 9. Limitations",
    ...report.limitations.map((l) => `- ${l}`),
  ];
  return lines.join("\n");
}

export function ReportView({ data }: { data: FullReportResponse }) {
  const {
    report,
    causal_model,
    root_cause_evidence,
    recommendations,
    intervention_runs,
    counterfactual_runs,
  } = data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 print:hidden">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Auditable 14-Section Report
          </p>
          <p className="font-serif text-lg font-bold text-slate-900">
            {data.title}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              downloadBlob(
                `causaltwin-${data.analysis_id}.json`,
                JSON.stringify(data, null, 2),
                "application/json"
              )
            }
          >
            <FileJson className="mr-1.5 h-4 w-4" />
            JSON
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              downloadBlob(
                `causaltwin-${data.analysis_id}.md`,
                buildMarkdownReport(data),
                "text/markdown"
              )
            }
          >
            <Download className="mr-1.5 h-4 w-4" />
            Markdown
          </Button>
          <Button size="sm" onClick={() => window.print()}>
            <Printer className="mr-1.5 h-4 w-4" />
            Print / Save PDF
          </Button>
        </div>
      </div>

      <article className="rounded-2xl border border-slate-200 bg-white p-6 md:p-10 space-y-8 shadow-xs">
        <header className="border-b border-slate-200 pb-6 space-y-2">
          <p className="text-xs font-mono uppercase tracking-wider text-slate-500">
            CausalTwin Investigation Report · {data.analysis_id}
          </p>
          <h1 className="font-serif text-3xl font-bold text-slate-900">
            {data.title}
          </h1>
          <p className="text-xs text-slate-500">
            Generated {report.reproducibility.timestamp} · Software v
            {report.reproducibility.software_version} · Seed{" "}
            {report.reproducibility.seed}
          </p>
        </header>

        {/* 1. Executive Summary */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            1. Executive Summary
          </h2>
          <p className="text-sm text-slate-700 leading-relaxed">
            {report.executive_summary}
          </p>
        </section>

        {/* 2. Research Question */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            2. Core Research Question
          </h2>
          <p className="text-sm text-slate-700">{report.research_question}</p>
        </section>

        {/* 3. Dataset Description */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            3. Dataset Description
          </h2>
          <div className="grid gap-3 sm:grid-cols-4 text-xs">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <p className="text-slate-500">Dataset</p>
              <p className="font-semibold text-slate-900">
                {report.dataset_description.name}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <p className="text-slate-500">Source</p>
              <p className="font-mono text-slate-900">
                {report.dataset_description.source_type}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <p className="text-slate-500">Rows</p>
              <p className="font-mono font-semibold text-slate-900">
                {report.dataset_description.n_rows.toLocaleString()}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <p className="text-slate-500">Observed Failure Rate</p>
              <p className="font-mono font-semibold text-slate-900">
                {(report.dataset_description.failure_rate * 100).toFixed(2)}%
              </p>
            </div>
          </div>
        </section>

        {/* 4. Data Quality Audit */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            4. Data Quality &amp; Schema Audit
          </h2>
          <p className="text-sm text-slate-700">
            Schema status:{" "}
            <strong>{report.data_quality.valid ? "Valid" : "Invalid"}</strong> ·
            Total missing values:{" "}
            <strong className="font-mono">
              {report.data_quality.total_missing}
            </strong>{" "}
            · Duplicate rows:{" "}
            <strong className="font-mono">
              {report.data_quality.duplicate_rows}
            </strong>
          </p>
        </section>

        {/* 5. Reference Causal Model */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            5. Reference Structural Causal Model
          </h2>
          <p className="text-sm text-slate-700">
            Provenance: <code>{causal_model.reference.provenance}</code> ·{" "}
            {causal_model.reference.nodes.length} nodes ·{" "}
            {causal_model.reference.edges.length} directed edges · Edge
            consistency:{" "}
            <strong>
              {causal_model.consistency.consistent_edges} /{" "}
              {causal_model.consistency.total_edges}
            </strong>
            .
          </p>
        </section>

        {/* 6. Observational Discovery (PC-Stable) */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            6. Observational Causal Discovery (PC-Stable)
          </h2>
          <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-3">
            {causal_model.observational_disclaimer}
          </p>
          <div className="grid gap-3 sm:grid-cols-4 text-xs">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <p className="text-slate-500">Skeleton Precision</p>
              <p className="font-mono text-base font-bold">
                {causal_model.discovered.evaluation.skeleton_precision.toFixed(3)}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <p className="text-slate-500">Skeleton Recall</p>
              <p className="font-mono text-base font-bold">
                {causal_model.discovered.evaluation.skeleton_recall.toFixed(3)}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <p className="text-slate-500">Skeleton F1</p>
              <p className="font-mono text-base font-bold">
                {causal_model.discovered.evaluation.skeleton_f1.toFixed(3)}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <p className="text-slate-500">Orientation Accuracy</p>
              <p className="font-mono text-base font-bold">
                {causal_model.discovered.evaluation.orientation_accuracy.toFixed(
                  3
                )}
              </p>
            </div>
          </div>
        </section>

        {/* 7. Observational vs Causal Root-Cause Evidence */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            7. Root-Cause Driver Evidence (Observational vs. Causal Role)
          </h2>
          <p className="text-xs text-slate-600">
            {root_cause_evidence.methodology_note}
          </p>
          <div className="overflow-x-auto rounded-lg border border-slate-200">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="p-2.5">Variable</th>
                  <th className="p-2.5">Causal Role</th>
                  <th className="p-2.5">Spearman r</th>
                  <th className="p-2.5">Partial r</th>
                  <th className="p-2.5">Mechanism</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {root_cause_evidence.drivers.map((d) => (
                  <tr key={d.variable}>
                    <td className="p-2.5 font-mono font-semibold text-slate-900">
                      {d.variable}
                    </td>
                    <td className="p-2.5">{d.causal_role}</td>
                    <td className="p-2.5 font-mono">
                      {d.spearman_corr_with_failure.toFixed(3)}
                    </td>
                    <td className="p-2.5 font-mono">
                      {d.partial_corr_with_failure.toFixed(3)}
                    </td>
                    <td className="p-2.5 text-slate-600">
                      {d.mechanism_summary}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* 8. High-Risk Units */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            8. High-Risk Machine Alerts ({root_cause_evidence.high_risk_count}{" "}
            total)
          </h2>
          <p className="text-xs text-slate-600">
            Showing top {Math.min(5, root_cause_evidence.high_risk_alerts.length)}{" "}
            highest-risk units by structural failure probability.
          </p>
          <div className="overflow-x-auto rounded-lg border border-slate-200">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="p-2">Row</th>
                  <th className="p-2">Est. Risk</th>
                  <th className="p-2">Primary Driver</th>
                  <th className="p-2">Temp (°C)</th>
                  <th className="p-2">Vib (mm/s)</th>
                  <th className="p-2">Lub</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {root_cause_evidence.high_risk_alerts.slice(0, 5).map((a) => (
                  <tr key={a.row_index}>
                    <td className="p-2 font-mono">#{a.row_index}</td>
                    <td className="p-2 font-mono font-semibold text-red-700">
                      {(a.estimated_failure_prob * 100).toFixed(1)}%
                    </td>
                    <td className="p-2 font-mono">{a.primary_driver}</td>
                    <td className="p-2 font-mono">{a.temperature.toFixed(1)}</td>
                    <td className="p-2 font-mono">{a.vibration.toFixed(2)}</td>
                    <td className="p-2 font-mono">
                      {a.lubrication_level.toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* 9. Recommended Interventions */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            9. Ranked Interventional Recommendations (do-Operator)
          </h2>
          <div className="space-y-2">
            {recommendations.items.map((r) => (
              <div
                key={r.rank}
                className="rounded-lg border border-slate-200 p-3.5 text-xs space-y-1"
              >
                <div className="flex flex-wrap justify-between gap-2">
                  <span className="font-semibold text-slate-900">
                    #{r.rank} {r.scenario_name}
                  </span>
                  <span className="font-mono font-semibold text-emerald-800">
                    Risk Reduction: {r.risk_reduction_pct.toFixed(1)}% (95% CI [
                    {r.rr_ci_lower.toFixed(1)}%, {r.rr_ci_upper.toFixed(1)}%])
                  </span>
                </div>
                <p className="text-slate-600">{r.rationale}</p>
              </div>
            ))}
          </div>
        </section>

        {/* 10. Custom Intervention Runs */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            10. Custom Intervention Simulations ({intervention_runs.length})
          </h2>
          {intervention_runs.length === 0 ? (
            <p className="text-xs text-slate-500">
              No custom interventions logged yet. Run one in Studio →
              Interventions.
            </p>
          ) : (
            <ul className="space-y-2 text-xs">
              {intervention_runs.map((run) => (
                <li
                  key={run.run_id}
                  className="rounded-lg bg-slate-50 border border-slate-200 p-3 flex flex-wrap justify-between gap-2"
                >
                  <span className="font-semibold">
                    {run.result.scenario_name} (
                    {JSON.stringify(run.result.interventions)})
                  </span>
                  <span className="font-mono">
                    ATE: {run.result.ate.toFixed(4)} | Risk Reduction:{" "}
                    {run.result.risk_reduction_pct.toFixed(1)}%
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* 11. Unit-Level Counterfactual Runs */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            11. Unit-Level Counterfactual Analyses ({counterfactual_runs.length})
          </h2>
          {counterfactual_runs.length === 0 ? (
            <p className="text-xs text-slate-500">
              No unit counterfactuals logged yet. Run one in Studio →
              Interventions.
            </p>
          ) : (
            <ul className="space-y-2 text-xs">
              {counterfactual_runs.map((cf) => (
                <li
                  key={cf.run_id}
                  className="rounded-lg bg-slate-50 border border-slate-200 p-3 flex flex-wrap justify-between gap-2"
                >
                  <span className="font-semibold">
                    Unit #{cf.result.row_index ?? "custom"} · do(
                    {JSON.stringify(cf.result.interventions)})
                  </span>
                  <span className="font-mono">
                    Factual P={(cf.result.factual_structural_prob * 100).toFixed(1)}% →
                    CF P={(cf.result.counterfactual_failure_prob * 100).toFixed(1)}%
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* 12. Identification Assumptions */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            12. Identification Assumptions
          </h2>
          <ul className="list-disc pl-5 text-xs text-slate-700 space-y-1">
            {report.identification_assumptions.map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ul>
        </section>

        {/* 13. Scientific Limitations */}
        <section className="space-y-2">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            13. Limitations &amp; Scope Boundaries
          </h2>
          <ul className="list-disc pl-5 text-xs text-slate-700 space-y-1">
            {report.limitations.map((l, i) => (
              <li key={i}>{l}</li>
            ))}
          </ul>
        </section>

        {/* 14. Reproducibility Metadata */}
        <section className="space-y-2 border-t border-slate-200 pt-6">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            14. Reproducibility Metadata
          </h2>
          <pre className="rounded-lg bg-slate-50 border border-slate-200 p-4 text-xs font-mono overflow-x-auto">
            {JSON.stringify(report.reproducibility, null, 2)}
          </pre>
        </section>
      </article>
    </div>
  );
}
