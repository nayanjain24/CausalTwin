"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  causalTwinApi,
  type AnalysisSummary,
  type DatasetSummary,
  type HealthResponse,
} from "@/lib/causaltwin-api";
import { buttonVariants } from "@/components/ui/button";
import { Tilt3D } from "@/components/ui/tilt-3d";
import { cn } from "@/lib/utils";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Database,
  GitBranch,
  Plus,
  Search,
} from "lucide-react";

export default function StudioOverviewPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [analyses, setAnalyses] = useState<AnalysisSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all([
      causalTwinApi.health(),
      causalTwinApi.listDatasets(),
      causalTwinApi.listAnalyses(),
    ])
      .then(([h, ds, an]) => {
        if (!active) return;
        setHealth(h);
        setDatasets(ds.datasets);
        setAnalyses(an.analyses);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load Studio.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-8">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 pb-6">
        <div className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            CausalTwin Studio
          </p>
          <h1 className="font-serif text-3xl md:text-4xl font-bold text-slate-900">
            Industrial Causal Workbench
          </h1>
          <p className="text-sm text-slate-600">
            Manage telemetry datasets, run PC-Stable discovery, simulate
            do-operator interventions, and export auditable reports.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/studio/datasets"
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            <Database className="mr-1.5 h-4 w-4" />
            Add Dataset
          </Link>
          <Link
            href="/studio/investigations/new"
            className={buttonVariants({ size: "sm" })}
          >
            <Plus className="mr-1.5 h-4 w-4" />
            New Investigation
          </Link>
        </div>
      </header>

      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
          <div>
            <p className="font-semibold">FastAPI Backend Unavailable</p>
            <p className="text-xs mt-0.5">{error}</p>
            <Link
              href="/studio/settings"
              className="text-xs underline font-semibold mt-1 inline-block"
            >
              Configure API URL in Settings
            </Link>
          </div>
        </div>
      ) : null}

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Tilt3D maxTilt={8}>
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-1">
            <p className="text-xs font-medium text-slate-500">
              Persisted Datasets
            </p>
            <p className="font-serif text-3xl font-bold text-slate-900">
              {loading ? "—" : health?.store_counts.datasets ?? datasets.length}
            </p>
          </div>
        </Tilt3D>
        <Tilt3D maxTilt={8}>
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-1">
            <p className="text-xs font-medium text-slate-500">Investigations</p>
            <p className="font-serif text-3xl font-bold text-slate-900">
              {loading ? "—" : health?.store_counts.analyses ?? analyses.length}
            </p>
          </div>
        </Tilt3D>
        <Tilt3D maxTilt={8}>
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-1">
            <p className="text-xs font-medium text-slate-500">
              Intervention Runs
            </p>
            <p className="font-serif text-3xl font-bold text-slate-900">
              {loading ? "—" : health?.store_counts.intervention_runs ?? 0}
            </p>
          </div>
        </Tilt3D>
        <Tilt3D maxTilt={8}>
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-1">
            <p className="text-xs font-medium text-slate-500">
              Counterfactual Runs
            </p>
            <p className="font-serif text-3xl font-bold text-slate-900">
              {loading ? "—" : health?.store_counts.counterfactual_runs ?? 0}
            </p>
          </div>
        </Tilt3D>
      </div>

      {/* Recent Tables */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-lg font-bold text-slate-900 flex items-center gap-2">
              <Database className="h-4 w-4" />
              Recent Datasets
            </h2>
            <Link
              href="/studio/datasets"
              className="text-xs font-semibold text-slate-600 hover:text-slate-900 inline-flex items-center"
            >
              View all <ArrowRight className="ml-1 h-3 w-3" />
            </Link>
          </div>
          {datasets.length === 0 ? (
            <p className="text-sm text-slate-500">
              No datasets yet. Generate a synthetic fleet or upload a CSV to
              begin.
            </p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {datasets.slice(0, 5).map((ds) => (
                <li
                  key={ds.dataset_id}
                  className="py-2.5 flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <p className="font-medium text-slate-900 truncate">
                      {ds.name}
                    </p>
                    <p className="text-xs text-slate-500 font-mono">
                      {ds.n_rows.toLocaleString()} rows ·{" "}
                      {(ds.failure_rate * 100).toFixed(2)}% failure
                    </p>
                  </div>
                  <Link
                    href={`/studio/investigations/new?dataset=${ds.dataset_id}`}
                    className={cn(
                      buttonVariants({ variant: "outline", size: "sm" }),
                      "text-xs"
                    )}
                  >
                    Investigate
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-lg font-bold text-slate-900 flex items-center gap-2">
              <Search className="h-4 w-4" />
              Recent Investigations
            </h2>
            <Link
              href="/studio/investigations"
              className="text-xs font-semibold text-slate-600 hover:text-slate-900 inline-flex items-center"
            >
              View all <ArrowRight className="ml-1 h-3 w-3" />
            </Link>
          </div>
          {analyses.length === 0 ? (
            <p className="text-sm text-slate-500">
              No investigations yet. Launch one to discover causal graphs and
              rank root causes.
            </p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {analyses.slice(0, 5).map((an) => (
                <li
                  key={an.analysis_id}
                  className="py-2.5 flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <p className="font-medium text-slate-900 truncate">
                      {an.title}
                    </p>
                    <p className="text-xs text-slate-500 font-mono">
                      {an.analysis_id} · {an.created_at}
                    </p>
                  </div>
                  <Link
                    href={`/studio/investigations/${an.analysis_id}`}
                    className={cn(
                      buttonVariants({ variant: "outline", size: "sm" }),
                      "text-xs"
                    )}
                  >
                    Open
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Quick Shortcuts */}
      <div className="grid gap-4 md:grid-cols-2">
        <Link
          href="/studio/causal-models"
          className="rounded-2xl border border-slate-200 bg-white p-5 hover:border-slate-900 transition-colors flex items-center justify-between"
        >
          <div className="space-y-1">
            <p className="font-serif font-bold text-slate-900 flex items-center gap-2">
              <GitBranch className="h-4 w-4" />
              Interactive Causal Model Builder
            </p>
            <p className="text-xs text-slate-600">
              Edit directed edges, validate acyclicity, and persist domain DAGs.
            </p>
          </div>
          <ArrowRight className="h-4 w-4 text-slate-400" />
        </Link>

        <Link
          href="/studio/interventions"
          className="rounded-2xl border border-slate-200 bg-white p-5 hover:border-slate-900 transition-colors flex items-center justify-between"
        >
          <div className="space-y-1">
            <p className="font-serif font-bold text-slate-900 flex items-center gap-2">
              <Activity className="h-4 w-4" />
              Interventions &amp; Counterfactual Lab
            </p>
            <p className="text-xs text-slate-600">
              Simulate multi-lever do() actions and unit-level counterfactuals.
            </p>
          </div>
          <ArrowRight className="h-4 w-4 text-slate-400" />
        </Link>
      </div>
    </div>
  );
}
