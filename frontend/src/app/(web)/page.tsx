import Link from "next/link";
import { Metadata } from "next";
import { Background } from "@/components/ui/background";
import { FloatingMenu } from "@/components/floating-menu";
import { Logo } from "@/components/logo";
import { buttonVariants } from "@/components/ui/button";
import { Tilt3D } from "@/components/ui/tilt-3d";
import { HomeInteractivePreview } from "@/components/home-interactive-preview";
import { siteConfig } from "@/config/site";
import { cn } from "@/lib/utils";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Cpu,
  Database,
  FileText,
  FlaskConical,
  GitBranch,
  Layers,
  Play,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

export const metadata: Metadata = {
  title: `${siteConfig.name} — ${siteConfig.tagline}`,
  description: siteConfig.description,
};

const BENCHMARK_METRICS = [
  {
    label: "PC-Stable Skeleton Precision",
    value: "1.000",
    detail: "spearman_fisher_z, n = 10,000 across 5 seeds",
  },
  {
    label: "PC-Stable Skeleton F1 (n=50k)",
    value: "0.867",
    detail: "Recall 0.813 (pearson_fisher_z: 0.897)",
  },
  {
    label: "Orientation Accuracy (Tiered)",
    value: "0.900",
    detail: "With optional physical Meek tier constraints (0.625–0.875 unguided)",
  },
  {
    label: "95% Bootstrap CI Coverage",
    value: "92.67%",
    detail: "30 seeds × 5 levers, |Bias| ≤ 0.0012",
  },
  {
    label: "Counterfactual Identity Recovery",
    value: "100%",
    detail: "0.0 max sensor error, 0.0 upstream invariance error (30 units)",
  },
  {
    label: "Failure Calibration (Separate)",
    value: "0.8574",
    detail: "ROC-AUC (Brier 0.0507, 10-bin ECE 0.0049, n = 10,000)",
  },
];

const PIPELINE_STEPS = [
  {
    step: "01",
    title: "Telemetry Ingestion & Validation",
    body: "Upload industrial CSV logs or generate benchmark SCM datasets with schema mapping, missing-value auditing, duplicate detection, and timestamp checks.",
    icon: Database,
  },
  {
    step: "02",
    title: "Observational Causal Discovery",
    body: "Run PC-Stable conditional independence testing (Spearman/Pearson Fisher-Z) to recover the Markov equivalence class (CPDAG) and distinguish directed from uncertain edges.",
    icon: GitBranch,
  },
  {
    step: "03",
    title: "SCM & do-Operator Interventions",
    body: "Perform Pearl graph mutilation do(X = x) to estimate Average Treatment Effects (ATE) with 95% nonparametric bootstrap confidence intervals.",
    icon: SlidersIcon,
  },
  {
    step: "04",
    title: "Counterfactuals & Evidence Reports",
    body: "Execute Abduction → Action → Prediction on individual failed machines to quantify preventability and export 14-section auditable investigation reports.",
    icon: FileText,
  },
];

function SlidersIcon({ className }: { className?: string }) {
  return <Activity className={className} />;
}

export default function HomePage() {
  return (
    <>
      <Background />
      <div className="container mx-auto relative z-10 pt-10 md:pt-16 pb-16 space-y-24">
        {/* 1. HERO */}
        <section className="max-w-4xl mx-auto text-center space-y-6 pt-4 md:pt-8">
          <div className="inline-flex items-center gap-2 rounded-full border border-slate-300 bg-white/90 px-4 py-1.5 text-xs font-semibold uppercase tracking-wider text-slate-700 shadow-xs">
            <Sparkles className="h-3.5 w-3.5" />
            SpectoV SNH&apos;26 · SNH-AI-01 · Industrial Causal AI
          </div>
          <h1 className="font-serif text-4xl sm:text-5xl md:text-6xl font-bold tracking-tight text-slate-900 leading-[1.1]">
            Discover Why Systems Fail.
          </h1>
          <p className="text-base sm:text-lg md:text-xl text-slate-600 max-w-2xl mx-auto leading-relaxed">
            CausalTwin separates correlation from physical causation in
            industrial telemetry — discovering causal structure, simulating
            do-operator interventions, and answering unit-level counterfactuals:
            <span className="font-semibold text-slate-900">
              {" "}
              &ldquo;Why did this machine fail, and what would have prevented
              it?&rdquo;
            </span>
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link
              href="/studio"
              className={cn(
                buttonVariants({ size: "lg" }),
                "font-semibold shadow-md"
              )}
            >
              <FlaskConical className="mr-2 h-4 w-4" />
              Launch CausalTwin Studio
            </Link>
            <Link
              href="/demo"
              className={cn(
                buttonVariants({ variant: "outline", size: "lg" }),
                "bg-white"
              )}
            >
              <Play className="mr-2 h-4 w-4" />
              Run Live Demo
            </Link>
            <Link
              href="/methodology"
              className={cn(
                buttonVariants({ variant: "ghost", size: "lg" }),
                "text-slate-700"
              )}
            >
              Read Methodology
              <ArrowRight className="ml-1.5 h-4 w-4" />
            </Link>
          </div>
        </section>

        {/* 2 & 3. CORE PROBLEM + WHY CORRELATION FAILS */}
        <section className="grid gap-6 md:grid-cols-2">
          <Tilt3D maxTilt={5}>
            <div className="h-full rounded-2xl border border-slate-200 bg-white p-7 shadow-sm space-y-4">
              <div className="inline-flex items-center gap-2 rounded-md bg-amber-50 border border-amber-200 px-3 py-1 text-xs font-semibold text-amber-900">
                <AlertTriangle className="h-3.5 w-3.5" />
                Why Ordinary Predictive AI Fails
              </div>
              <h2 className="font-serif text-2xl md:text-3xl font-bold text-slate-900">
                High accuracy on failure prediction does not tell you what to fix.
              </h2>
              <p className="text-sm md:text-base text-slate-600 leading-relaxed">
                Standard anomaly detectors and gradient-boosted classifiers rank
                features by statistical association. In an industrial plant,
                sensors share common causes: high operating load simultaneously
                drives up housing temperature, hydraulic pressure, and vibration.
              </p>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2 text-sm">
                <p className="font-semibold text-slate-900">
                  Confounding Example in Telemetry
                </p>
                <p className="text-slate-600">
                  Pressure strongly correlates with failure because both share{" "}
                  <span className="font-mono text-slate-900">Operating Load</span>{" "}
                  and{" "}
                  <span className="font-mono text-slate-900">Temperature</span> as
                  upstream parents. Bleeding pressure without restoring{" "}
                  <span className="font-mono text-slate-900">Lubrication</span>{" "}
                  leaves bearing friction and overheating untouched.
                </p>
              </div>
            </div>
          </Tilt3D>

          <Tilt3D maxTilt={5}>
            <div className="h-full rounded-2xl border border-slate-900 bg-slate-900 text-white p-7 shadow-sm space-y-4">
              <div className="inline-flex items-center gap-2 rounded-md bg-white/10 border border-white/15 px-3 py-1 text-xs font-semibold text-slate-100">
                <ShieldCheck className="h-3.5 w-3.5" />
                The CausalTwin Difference
              </div>
              <h2 className="font-serif text-2xl md:text-3xl font-bold">
                Three rungs of Pearl&apos;s Causal Ladder in one engine.
              </h2>
              <ul className="space-y-3 text-sm text-slate-200">
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0 text-emerald-400" />
                  <span>
                    <strong className="text-white">Rung 1 — Association:</strong>{" "}
                    Observational discovery (PC-Stable) and calibrated diagnostics
                    are explicitly labeled as observational evidence.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0 text-emerald-400" />
                  <span>
                    <strong className="text-white">Rung 2 — Intervention:</strong>{" "}
                    Structural graph mutilation{" "}
                    <code className="rounded bg-white/10 px-1.5 py-0.5 text-xs">
                      do(X = x)
                    </code>{" "}
                    quantifies true fleet-wide failure risk reduction with 95%
                    bootstrap confidence intervals.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0 text-emerald-400" />
                  <span>
                    <strong className="text-white">
                      Rung 3 — Counterfactuals:
                    </strong>{" "}
                    Abduction → Action → Prediction recovers unit-specific
                    exogenous noise to determine whether an individual failure
                    would have been prevented.
                  </span>
                </li>
              </ul>
            </div>
          </Tilt3D>
        </section>

        {/* 4. HOW CAUSALTWIN WORKS */}
        <section className="space-y-8">
          <div className="max-w-2xl space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              End-to-End Investigation Pipeline
            </p>
            <h2 className="font-serif text-3xl md:text-4xl font-bold text-slate-900">
              From raw machine telemetry to verified causal interventions.
            </h2>
          </div>
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-4">
            {PIPELINE_STEPS.map(({ step, title, body, icon: Icon }) => (
              <Tilt3D key={step} maxTilt={8}>
                <div className="h-full rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-slate-400">
                      STAGE {step}
                    </span>
                    <div className="rounded-lg bg-slate-100 p-2 text-slate-900">
                      <Icon className="h-4 w-4" />
                    </div>
                  </div>
                  <h3 className="font-serif text-lg font-bold text-slate-900">
                    {title}
                  </h3>
                  <p className="text-sm text-slate-600 leading-relaxed">{body}</p>
                </div>
              </Tilt3D>
            ))}
          </div>
        </section>

        {/* 5 & 6. INTERACTIVE CAUSAL GRAPH + INTERVENTION SIMULATION PREVIEW */}
        <section className="space-y-6">
          <div className="max-w-2xl space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Interactive Scientific Preview
            </p>
            <h2 className="font-serif text-3xl md:text-4xl font-bold text-slate-900">
              Inspect the causal graph and test an intervention live.
            </h2>
            <p className="text-sm md:text-base text-slate-600">
              Explore the 7-variable, 16-edge industrial structural causal model
              below, then launch CausalTwin Studio to run full Monte Carlo
              simulations, PC-Stable discovery, and unit-level counterfactuals
              against the FastAPI backend.
            </p>
          </div>
          <HomeInteractivePreview />
        </section>

        {/* 7 & 8. ROOT CAUSE RANKING + INDUSTRIAL DOMAINS */}
        <section className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-slate-50 p-7 space-y-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Target Industrial Domains
            </p>
            <h2 className="font-serif text-2xl font-bold text-slate-900">
              Designed for high-consequence physical systems.
            </h2>
            <div className="space-y-3 text-sm text-slate-700">
              <div className="rounded-xl bg-white border border-slate-200 p-4">
                <p className="font-semibold text-slate-900">
                  Rotating Machinery &amp; Bearings
                </p>
                <p className="text-xs text-slate-600 mt-1">
                  Lubrication degradation → friction heat → RMS vibration spike
                  → seizure.
                </p>
              </div>
              <div className="rounded-xl bg-white border border-slate-200 p-4">
                <p className="font-semibold text-slate-900">
                  Hydraulic Pumps &amp; Compressors
                </p>
                <p className="text-xs text-slate-600 mt-1">
                  Operating load + thermal expansion → pressure excursions →
                  seal failure.
                </p>
              </div>
              <div className="rounded-xl bg-white border border-slate-200 p-4">
                <p className="font-semibold text-slate-900">
                  CNC Spindles &amp; Industrial Chillers
                </p>
                <p className="text-xs text-slate-600 mt-1">
                  Deferred maintenance age + ambient thermal drift → compounding
                  wear.
                </p>
              </div>
            </div>
          </div>

          <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-7 space-y-5">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Evidence Separation Principle
            </p>
            <h2 className="font-serif text-2xl font-bold text-slate-900">
              Observational association is never disguised as proven causation.
            </h2>
            <p className="text-sm text-slate-600 leading-relaxed">
              Every CausalTwin investigation report explicitly separates three
              evidence tiers so reliability engineers and auditors know exactly
              what is backed by data vs. structural assumptions:
            </p>
            <div className="grid gap-3 sm:grid-cols-3 text-sm">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
                <span className="inline-block rounded bg-slate-200 px-2 py-0.5 text-[11px] font-semibold text-slate-800">
                  Observational
                </span>
                <p className="font-semibold text-slate-900">
                  PC-Stable CPDAG
                </p>
                <p className="text-xs text-slate-600">
                  Marks undirected edges honestly when observational data cannot
                  identify direction.
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
                <span className="inline-block rounded bg-blue-100 px-2 py-0.5 text-[11px] font-semibold text-blue-900">
                  Interventional
                </span>
                <p className="font-semibold text-slate-900">
                  do-Operator ATE
                </p>
                <p className="text-xs text-slate-600">
                  Quantifies fleet failure reduction with 95% bootstrap CIs
                  under the assumed SCM.
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
                <span className="inline-block rounded bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-900">
                  Counterfactual
                </span>
                <p className="font-semibold text-slate-900">
                  Unit Attribution
                </p>
                <p className="text-xs text-slate-600">
                  Abducts unit noise to compute single-machine preventability
                  probabilities.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* 9 & 10. SCIENTIFIC RIGOR & VERIFIED BENCHMARK METRICS */}
        <section className="space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="max-w-2xl space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Verified Benchmark Suite (Synthetic SCM Ground Truth)
              </p>
              <h2 className="font-serif text-3xl md:text-4xl font-bold text-slate-900">
                Measured performance — zero fabricated claims.
              </h2>
              <p className="text-sm text-slate-600">
                All numbers below are directly measured from CausalTwin&apos;s
                reproducible benchmark suite (`backend/experiments/`) against
                the known 7-variable industrial SCM. Real plant telemetry
                requires domain validation of unmeasured confounders.
              </p>
            </div>
            <Link
              href="/methodology"
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              Full Scientific Details
              <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {BENCHMARK_METRICS.map((m) => (
              <Tilt3D key={m.label} maxTilt={7}>
                <div className="h-full rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-1.5">
                  <p className="text-xs font-medium text-slate-500">{m.label}</p>
                  <p className="font-serif text-3xl font-bold text-slate-900">
                    {m.value}
                  </p>
                  <p className="text-xs text-slate-600">{m.detail}</p>
                </div>
              </Tilt3D>
            ))}
          </div>
        </section>

        {/* 11 & 12. ARCHITECTURE + STUDIO WALKTHROUGH */}
        <section className="grid gap-6 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-7 space-y-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <Layers className="h-4 w-4" />
              System Architecture
            </div>
            <h2 className="font-serif text-2xl font-bold text-slate-900">
              One integrated product: Next.js Studio + Python Causal Engine.
            </h2>
            <p className="text-sm text-slate-600 leading-relaxed">
              The presentation website and CausalTwin Studio live together in
              Next.js 16 (TypeScript, React 19, Tailwind CSS 4, `@xyflow/react`,
              Recharts) and communicate directly with a hardened FastAPI +
              SQLite backend running CausalTwin&apos;s Python 3.12 scientific
              core.
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              <Link
                href="/architecture"
                className={buttonVariants({ variant: "outline", size: "sm" })}
              >
                Inspect Architecture
              </Link>
              <Link
                href="/docs/api"
                className={buttonVariants({ variant: "outline", size: "sm" })}
              >
                Browse REST API
              </Link>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-7 space-y-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <Cpu className="h-4 w-4" />
              Inside CausalTwin Studio
            </div>
            <h2 className="font-serif text-2xl font-bold text-slate-900">
              Built for reliability engineers and data scientists.
            </h2>
            <ul className="grid grid-cols-2 gap-2.5 text-sm text-slate-700">
              <li className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 font-medium">
                Dataset Upload &amp; Audit
              </li>
              <li className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 font-medium">
                Root-Cause Investigations
              </li>
              <li className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 font-medium">
                Interactive DAG Builder
              </li>
              <li className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 font-medium">
                do() &amp; Counterfactuals
              </li>
              <li className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 font-medium">
                14-Section PDF Reports
              </li>
              <li className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 font-medium">
                SQLite Run Persistence
              </li>
            </ul>
            <Link
              href="/studio"
              className={cn(buttonVariants({ size: "sm" }), "font-semibold")}
            >
              Open CausalTwin Studio
              <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
            </Link>
          </div>
        </section>

        {/* 13. ASSUMPTIONS & LIMITATIONS */}
        <section className="rounded-2xl border border-slate-200 bg-slate-50 p-7 md:p-9 space-y-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Scientific Transparency
          </p>
          <h2 className="font-serif text-2xl md:text-3xl font-bold text-slate-900">
            Assumptions, Identifiability &amp; Limitations
          </h2>
          <div className="grid gap-4 md:grid-cols-3 text-sm text-slate-700">
            <div className="rounded-xl bg-white border border-slate-200 p-4 space-y-1.5">
              <p className="font-semibold text-slate-900">
                Causal Sufficiency &amp; Faithfulness
              </p>
              <p className="text-xs text-slate-600 leading-relaxed">
                PC-Stable assumes no unmeasured common causes among observed
                variables. When latent confounders exist, observational edges
                must be treated as hypotheses rather than proof.
              </p>
            </div>
            <div className="rounded-xl bg-white border border-slate-200 p-4 space-y-1.5">
              <p className="font-semibold text-slate-900">
                Markov Equivalence Limits
              </p>
              <p className="text-xs text-slate-600 leading-relaxed">
                Purely observational data can only identify a DAG up to its
                CPDAG. CausalTwin surfaces undirected edges explicitly and
                supports optional domain tier constraints.
              </p>
            </div>
            <div className="rounded-xl bg-white border border-slate-200 p-4 space-y-1.5">
              <p className="font-semibold text-slate-900">
                SCM Structural Specification
              </p>
              <p className="text-xs text-slate-600 leading-relaxed">
                Exact counterfactual abduction relies on the structural
                equations of the active SCM. Real-world plant deployment
                requires calibrating structural equations to asset physics.
              </p>
            </div>
          </div>
        </section>

        {/* 14 & 15. DOCS QUICKSTART + FINAL CTA */}
        <Tilt3D maxTilt={3} scale={1.006}>
          <section className="rounded-2xl border-2 border-slate-900 bg-white p-8 md:p-12 text-center space-y-6 shadow-md">
            <Link href="/" aria-label="CausalTwin Home" className="inline-block">
              <Logo size="md" link className="mx-auto" />
            </Link>
          <h2 className="font-serif text-3xl md:text-4xl font-bold text-slate-900 max-w-2xl mx-auto">
            Ready to investigate why your system is failing?
          </h2>
          <p className="text-sm md:text-base text-slate-600 max-w-xl mx-auto">
            Upload industrial telemetry CSVs or launch a verified synthetic
            benchmark in seconds. Every discovery graph, intervention run, and
            counterfactual is persisted and exportable.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/studio"
              className={cn(buttonVariants({ size: "lg" }), "font-semibold")}
            >
              <FlaskConical className="mr-2 h-4 w-4" />
              Launch CausalTwin Studio
            </Link>
            <Link
              href="/docs/getting-started"
              className={buttonVariants({ variant: "outline", size: "lg" })}
            >
              <BookOpen className="mr-2 h-4 w-4" />
              Read Documentation
            </Link>
          </div>
        </section>
        </Tilt3D>
      </div>
      <FloatingMenu />
    </>
  );
}
