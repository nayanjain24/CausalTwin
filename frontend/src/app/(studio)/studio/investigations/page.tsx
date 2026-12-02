"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { causalTwinApi, type AnalysisSummary } from "@/lib/causaltwin-api";
import { buttonVariants } from "@/components/ui/button";
import { AlertCircle, Plus, Search } from "lucide-react";

export default function InvestigationsListPage() {
  const [analyses, setAnalyses] = useState<AnalysisSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    causalTwinApi
      .listAnalyses()
      .then((res) => setAnalyses(res.analyses))
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Failed to load investigations."
        )
      )
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 pb-6">
        <div className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Studio · Root-Cause Investigations
          </p>
          <h1 className="font-serif text-3xl font-bold text-slate-900">
            Investigations
          </h1>
          <p className="text-sm text-slate-600">
            Each investigation persists PC-Stable causal discovery, driver
            diagnostics, ranked interventions, and an auditable 14-section
            report.
          </p>
        </div>
        <Link href="/studio/investigations/new" className={buttonVariants()}>
          <Plus className="mr-1.5 h-4 w-4" />
          New Investigation
        </Link>
      </header>

      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      <section className="rounded-2xl border border-slate-200 bg-white p-6">
        {loading ? (
          <p className="text-sm text-slate-500">Loading investigations...</p>
        ) : analyses.length === 0 ? (
          <div className="py-10 text-center space-y-3">
            <Search className="h-8 w-8 mx-auto text-slate-400" />
            <p className="text-sm text-slate-600">
              No investigations created yet.
            </p>
            <Link
              href="/studio/investigations/new"
              className={buttonVariants({ size: "sm" })}
            >
              Start Your First Investigation
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm border-collapse">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-4">Title</th>
                  <th className="py-2 pr-4">Analysis ID</th>
                  <th className="py-2 pr-4">Dataset</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Created</th>
                  <th className="py-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {analyses.map((an) => (
                  <tr key={an.analysis_id}>
                    <td className="py-3 pr-4 font-medium text-slate-900">
                      {an.title}
                    </td>
                    <td className="py-3 pr-4 font-mono text-xs text-slate-600">
                      {an.analysis_id}
                    </td>
                    <td className="py-3 pr-4 font-mono text-xs text-slate-600">
                      {an.dataset_id}
                    </td>
                    <td className="py-3 pr-4">
                      <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-900">
                        {an.status}
                      </span>
                    </td>
                    <td className="py-3 pr-4 text-xs text-slate-500">
                      {an.created_at}
                    </td>
                    <td className="py-3 flex gap-2">
                      <Link
                        href={`/studio/investigations/${an.analysis_id}`}
                        className={buttonVariants({ size: "sm" })}
                      >
                        Inspect
                      </Link>
                      <Link
                        href={`/studio/reports?analysis=${an.analysis_id}`}
                        className={buttonVariants({
                          variant: "outline",
                          size: "sm",
                        })}
                      >
                        Report
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
