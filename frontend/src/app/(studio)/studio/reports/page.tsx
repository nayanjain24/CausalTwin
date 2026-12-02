"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  causalTwinApi,
  type AnalysisSummary,
  type FullReportResponse,
} from "@/lib/causaltwin-api";
import { ReportView } from "@/components/causaltwin/report-view";
import { buttonVariants } from "@/components/ui/button";
import { AlertCircle } from "lucide-react";

function ReportsWorkspace() {
  const searchParams = useSearchParams();
  const preselected = searchParams.get("analysis") ?? "";

  const [analyses, setAnalyses] = useState<AnalysisSummary[]>([]);
  const [selectedId, setSelectedId] = useState(preselected);
  const [report, setReport] = useState<FullReportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    causalTwinApi
      .listAnalyses()
      .then((res) => {
        setAnalyses(res.analyses);
        if (!preselected && res.analyses.length > 0) {
          setSelectedId(res.analyses[0].analysis_id);
        }
      })
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Failed to load investigations."
        )
      );
  }, [preselected]);

  useEffect(() => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    causalTwinApi
      .getReport(selectedId)
      .then((res) => setReport(res))
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load report.")
      )
      .finally(() => setLoading(false));
  }, [selectedId]);

  return (
    <div className="space-y-6">
      <header className="border-b border-slate-200 pb-6 space-y-1 print:hidden">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Studio · Evidence &amp; Exports
        </p>
        <h1 className="font-serif text-3xl font-bold text-slate-900">
          Investigation Reports
        </h1>
        <p className="text-sm text-slate-600">
          Inspect, print to PDF, or export full 14-section causal investigation
          reports with reproducibility metadata.
        </p>
      </header>

      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 flex items-center gap-2 print:hidden">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      {analyses.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
          <p className="text-sm text-slate-700">
            No investigations found yet. Run an investigation to generate a
            14-section report.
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
          <div className="rounded-xl border border-slate-200 bg-white p-4 flex flex-wrap items-center gap-3 print:hidden">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Select Investigation
            </span>
            <select
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
              className="flex-1 min-w-[260px] rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              {analyses.map((a) => (
                <option key={a.analysis_id} value={a.analysis_id}>
                  {a.title} ({a.analysis_id})
                </option>
              ))}
            </select>
          </div>

          {loading ? (
            <p className="text-sm text-slate-500">Generating report...</p>
          ) : report ? (
            <ReportView data={report} />
          ) : null}
        </>
      )}
    </div>
  );
}

export default function ReportsPage() {
  return (
    <Suspense
      fallback={<p className="text-sm text-slate-500">Loading reports...</p>}
    >
      <ReportsWorkspace />
    </Suspense>
  );
}
