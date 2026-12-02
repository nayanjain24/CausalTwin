import Link from "next/link";
import { Metadata } from "next";
import { FloatingMenu } from "@/components/floating-menu";
import { ArrowLeft } from "lucide-react";

export const metadata: Metadata = {
  title: "REST API Reference — Docs",
  description: "Versioned /api/v1/* FastAPI endpoints for CausalTwin.",
};

const ENDPOINTS = [
  { method: "GET", path: "/health", desc: "Liveness, version, and SQLite persistence counts." },
  { method: "POST", path: "/api/v1/datasets/validate", desc: "Validate CSV payload, detect missing values, duplicates, dtypes, and column mapping." },
  { method: "POST", path: "/api/v1/datasets", desc: "Create and persist a synthetic or uploaded CSV dataset." },
  { method: "GET", path: "/api/v1/datasets", desc: "List all persisted datasets with summary metadata." },
  { method: "GET", path: "/api/v1/datasets/{dataset_id}", desc: "Inspect dataset summary, column stats, and sample rows." },
  { method: "POST", path: "/api/v1/analyses", desc: "Run PC-Stable discovery, graph evaluation, observational ranking, and intervention ranking." },
  { method: "GET", path: "/api/v1/analyses", desc: "List persisted root-cause investigations." },
  { method: "GET", path: "/api/v1/analyses/{analysis_id}", desc: "Retrieve full investigation results and diagnostics." },
  { method: "GET", path: "/api/v1/analyses/{analysis_id}/status", desc: "Check investigation status and timestamps." },
  { method: "GET", path: "/api/v1/analyses/{analysis_id}/graph", desc: "Retrieve reference DAG and discovered CPDAG nodes & edges." },
  { method: "POST", path: "/api/v1/analyses/{analysis_id}/interventions", desc: "Run do-operator intervention simulation with 95% bootstrap CIs." },
  { method: "POST", path: "/api/v1/analyses/{analysis_id}/counterfactuals", desc: "Run unit-level Pearl counterfactual (Abduction-Action-Prediction)." },
  { method: "GET", path: "/api/v1/analyses/{analysis_id}/report", desc: "Generate complete 14-section structured investigation report." },
  { method: "GET", path: "/api/v1/models", desc: "List saved custom causal models." },
  { method: "POST", path: "/api/v1/models", desc: "Save a custom causal model from the Studio DAG builder." },
];

export default function ApiDocPage() {
  return (
    <>
      <div className="container mx-auto max-w-4xl py-14 space-y-8">
        <Link
          href="/docs"
          className="inline-flex items-center text-sm text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="mr-1.5 h-4 w-4" />
          Back to Documentation
        </Link>

        <header className="space-y-3 border-b border-slate-200 pb-6">
          <h1 className="font-serif text-4xl font-bold text-slate-900">
            REST API Reference
          </h1>
          <p className="text-slate-600">
            Base URL defaults to <code>http://127.0.0.1:8000</code> (override
            with <code>NEXT_PUBLIC_CAUSALTWIN_API_URL</code>). Interactive
            OpenAPI docs are also available at <code>/docs</code> on the FastAPI
            server.
          </p>
        </header>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-left text-sm border-collapse">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="p-3">Method</th>
                <th className="p-3">Endpoint</th>
                <th className="p-3">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {ENDPOINTS.map((ep) => (
                <tr key={`${ep.method}-${ep.path}`}>
                  <td className="p-3">
                    <span
                      className={
                        ep.method === "GET"
                          ? "rounded bg-emerald-100 px-2 py-0.5 font-mono text-xs font-semibold text-emerald-900"
                          : "rounded bg-blue-100 px-2 py-0.5 font-mono text-xs font-semibold text-blue-900"
                      }
                    >
                      {ep.method}
                    </span>
                  </td>
                  <td className="p-3 font-mono text-xs text-slate-900">
                    {ep.path}
                  </td>
                  <td className="p-3 text-xs text-slate-600">{ep.desc}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <FloatingMenu />
    </>
  );
}
