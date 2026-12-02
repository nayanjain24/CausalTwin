import Link from "next/link";
import { Metadata } from "next";
import { FloatingMenu } from "@/components/floating-menu";
import { buttonVariants } from "@/components/ui/button";
import { ArrowRight, Database, Layers, Server, Shield } from "lucide-react";

export const metadata: Metadata = {
  title: "System Architecture",
  description:
    "Full-stack architecture of CausalTwin: Next.js 16 presentation + Studio frontend, hardened Python 3.12 FastAPI causal engine, and SQLite persistence.",
};

export default function ArchitecturePage() {
  return (
    <>
      <div className="container mx-auto max-w-4xl py-14 space-y-12">
        <header className="space-y-4 border-b border-slate-200 pb-8">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Engineering Blueprint
          </p>
          <h1 className="font-serif text-4xl md:text-5xl font-bold text-slate-900">
            System Architecture
          </h1>
          <p className="text-base md:text-lg text-slate-600 leading-relaxed">
            CausalTwin combines a unified Next.js 16 web application (public
            editorial site + interactive Studio) with a hardened Python 3.12
            FastAPI scientific engine and SQLite persistence layer.
          </p>
        </header>

        <section className="rounded-2xl border border-slate-200 bg-slate-50 p-6 font-mono text-xs text-slate-800 overflow-x-auto leading-6">
          <pre>{`┌──────────────────────────────────────────────────────────────────────┐
│  Next.js 16 Frontend (frontend/ — TypeScript, React 19, Tailwind 4) │
│  ├── Public Presentation: /, /methodology, /architecture, /docs, /demo
│  └── CausalTwin Studio (/studio/*):                                  │
│      Datasets · Investigations · @xyflow DAG Builder · Interventions │
│      Counterfactuals · 14-Section PDF Reports · API Settings         │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ Typed REST Client (/api/v1/* & /health)
┌───────────────────────────────▼──────────────────────────────────────┐
│  FastAPI Backend (backend/api/app.py + backend/api/v1.py)            │
│  ├── Restricted CORS (CAUSALTWIN_CORS_ORIGINS)                       │
│  ├── Upload Size, Row & Sanitized-Error Guards                       │
│  ├── Thread-Safe SessionState (RLock + Immutable Snapshots)          │
│  └── SQLite Persistence (backend/api/store.py -> causaltwin.db)      │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
┌───────────────────────────────▼──────────────────────────────────────┐
│  Python 3.12 Scientific Core (backend/causal/ & backend/data/)       │
│  ├── generator.py & schema.py  — Synthetic SCM & CSV Validation      │
│  ├── discovery.py              — PC-Stable (Spearman/Pearson FisherZ)│
│  ├── intervention.py           — Authoritative SCM + do() + Bootstrap│
│  ├── counterfactual.py         — Pearl Abduction-Action-Prediction   │
│  └── diagnosis.py & report.py  — Root-Cause Ranking & 14-Sec Reports │
└──────────────────────────────────────────────────────────────────────┘`}</pre>
        </section>

        <section className="grid gap-5 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-2.5">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <Layers className="h-4 w-4" />
              Unified Frontend (`frontend/`)
            </div>
            <p className="text-sm text-slate-600 leading-relaxed">
              Built on the Frontpedia visual system (`Lato` + `Libre
              Baskerville`, Tailwind CSS 4) with `@xyflow/react` for interactive
              causal graphs and `recharts` for intervention CIs and telemetry
              analytics.
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-2.5">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <Server className="h-4 w-4" />
              Versioned API (`backend/api/v1.py`)
            </div>
            <p className="text-sm text-slate-600 leading-relaxed">
              Exposes `/health` and `/api/v1/*` endpoints for dataset
              validation, ingestion, persisted analyses, interventions,
              counterfactuals, causal models, and 14-section reports while
              retaining backward-compatible `/api/*` routes.
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-2.5">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <Database className="h-4 w-4" />
              SQLite Persistence (`backend/api/store.py`)
            </div>
            <p className="text-sm text-slate-600 leading-relaxed">
              Persists datasets, investigation runs, intervention simulations,
              counterfactual evaluations, and custom causal models across server
              restarts in `backend/storage/causaltwin.db` (configurable via
              `CAUSALTWIN_DB_PATH`).
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-2.5">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <Shield className="h-4 w-4" />
              Security &amp; Verification
            </div>
            <p className="text-sm text-slate-600 leading-relaxed">
              Enforces explicit CORS allowlists, 10 MB CSV upload limits, row
              caps, NUL-byte rejection, sanitized error messages, and 70+
              automated pytest unit &amp; API integration tests.
            </p>
          </div>
        </section>

        <div className="flex flex-wrap gap-3">
          <Link href="/docs/api" className={buttonVariants()}>
            Explore API Reference
            <ArrowRight className="ml-1.5 h-4 w-4" />
          </Link>
          <Link
            href="/docs/getting-started"
            className={buttonVariants({ variant: "outline" })}
          >
            Getting Started Guide
          </Link>
        </div>
      </div>
      <FloatingMenu />
    </>
  );
}
