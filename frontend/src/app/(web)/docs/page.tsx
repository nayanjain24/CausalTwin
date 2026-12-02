import Link from "next/link";
import { Metadata } from "next";
import { FloatingMenu } from "@/components/floating-menu";
import { ArrowRight, BookOpen, Code2, Database, GitBranch } from "lucide-react";

export const metadata: Metadata = {
  title: "Documentation",
  description:
    "CausalTwin documentation covering local setup, CSV data formats, causal model assumptions, and REST API endpoints.",
};

const DOC_CARDS = [
  {
    href: "/docs/getting-started",
    title: "Getting Started",
    description:
      "Install Python 3.12 and Node.js dependencies, start the FastAPI backend and Next.js frontend, and run your first investigation.",
    icon: BookOpen,
  },
  {
    href: "/docs/data-format",
    title: "Data Format & Validation",
    description:
      "Required industrial telemetry schema, column alias mapping, missing value checks, and CSV upload limits.",
    icon: Database,
  },
  {
    href: "/docs/causal-models",
    title: "Causal Models & Assumptions",
    description:
      "Reference 8-variable SCM, PC-Stable CPDAG discovery, custom DAG editing, and identifiability caveats.",
    icon: GitBranch,
  },
  {
    href: "/docs/api",
    title: "REST API Reference",
    description:
      "Complete endpoint specification for /health and /api/v1/* datasets, analyses, interventions, counterfactuals, models, and reports.",
    icon: Code2,
  },
];

export default function DocsIndexPage() {
  return (
    <>
      <div className="container mx-auto max-w-4xl py-14 space-y-10">
        <header className="space-y-3 border-b border-slate-200 pb-8">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Documentation Hub
          </p>
          <h1 className="font-serif text-4xl md:text-5xl font-bold text-slate-900">
            CausalTwin Documentation
          </h1>
          <p className="text-base text-slate-600 max-w-2xl">
            Everything you need to deploy CausalTwin locally, validate
            industrial telemetry datasets, inspect causal graphs, and integrate
            with the FastAPI engine.
          </p>
        </header>

        <div className="grid gap-5 md:grid-cols-2">
          {DOC_CARDS.map(({ href, title, description, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              className="group rounded-2xl border border-slate-200 bg-white p-6 shadow-xs hover:border-slate-900 transition-colors space-y-3"
            >
              <div className="flex items-center justify-between">
                <div className="rounded-lg bg-slate-100 p-2.5 text-slate-900">
                  <Icon className="h-5 w-5" />
                </div>
                <ArrowRight className="h-4 w-4 text-slate-400 group-hover:text-slate-900 transition-colors" />
              </div>
              <h2 className="font-serif text-xl font-bold text-slate-900">
                {title}
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed">
                {description}
              </p>
            </Link>
          ))}
        </div>
      </div>
      <FloatingMenu />
    </>
  );
}
