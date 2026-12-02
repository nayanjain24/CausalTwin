import Link from "next/link";
import { Metadata } from "next";
import { FloatingMenu } from "@/components/floating-menu";
import { ArrowLeft } from "lucide-react";

export const metadata: Metadata = {
  title: "Causal Models — Docs",
  description:
    "Understanding reference SCMs, PC-Stable discovered CPDAGs, and custom DAG editing in CausalTwin.",
};

export default function CausalModelsDocPage() {
  return (
    <>
      <div className="container mx-auto max-w-3xl py-14 space-y-8">
        <Link
          href="/docs"
          className="inline-flex items-center text-sm text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="mr-1.5 h-4 w-4" />
          Back to Documentation
        </Link>

        <header className="space-y-3 border-b border-slate-200 pb-6">
          <h1 className="font-serif text-4xl font-bold text-slate-900">
            Causal Models &amp; Graph Semantics
          </h1>
          <p className="text-slate-600">
            CausalTwin distinguishes three graph sources so engineers never
            confuse expert physical assumptions with purely data-driven
            discovery.
          </p>
        </header>

        <section className="space-y-4 text-sm text-slate-700 leading-relaxed">
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
            <h2 className="font-serif text-lg font-bold text-slate-900">
              1. Expert-Specified Reference DAG
            </h2>
            <p>
              Encodes known industrial physics across 7 variables and 16
              directed edges. Used as the ground-truth benchmark for validating
              PC-Stable discovery accuracy and as the structural backbone for
              exact <code>do()</code> and counterfactual simulations.
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
            <h2 className="font-serif text-lg font-bold text-slate-900">
              2. Data-Discovered CPDAG (PC-Stable)
            </h2>
            <p>
              Learned purely from observational telemetry using conditional
              independence tests. Directed edges represent identifiable
              v-structures and Meek-rule consequences; dashed undirected edges
              explicitly indicate Markov-equivalent ambiguity.
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
            <h2 className="font-serif text-lg font-bold text-slate-900">
              3. Custom Editable DAGs (Studio Builder)
            </h2>
            <p>
              In <code>/studio/causal-models</code>, reliability engineers can
              add or remove directed edges interactively, inspect cycles, and
              persist custom domain models to SQLite via{" "}
              <code>POST /api/v1/models</code>.
            </p>
          </div>
        </section>
      </div>
      <FloatingMenu />
    </>
  );
}
