import Link from "next/link";
import { Metadata } from "next";
import { FloatingMenu } from "@/components/floating-menu";
import { ArrowLeft } from "lucide-react";

export const metadata: Metadata = {
  title: "Data Format — Docs",
  description:
    "Industrial CSV schema, column alias mapping, and validation rules for CausalTwin.",
};

const COLUMNS = [
  {
    name: "temperature",
    type: "float",
    range: "20.0 – 150.0 degC",
    role: "Operating housing / bearing temperature",
  },
  {
    name: "vibration",
    type: "float",
    range: "0.1 – 25.0 mm/s",
    role: "RMS vibration velocity",
  },
  {
    name: "lubrication_level",
    type: "float",
    range: "0.05 – 1.0 ratio",
    role: "Normalized lubrication film & reservoir health",
  },
  {
    name: "operating_pressure",
    type: "float",
    range: "1.0 – 12.0 bar",
    role: "Operating hydraulic / process pressure",
  },
  {
    name: "maintenance_quality",
    type: "float",
    range: "0.0 – 1.0 score",
    role: "Preventive maintenance execution quality",
  },
  {
    name: "machine_age",
    type: "float",
    range: "0.0 – 20.0 years",
    role: "Machine service age",
  },
  {
    name: "failure",
    type: "binary (0 or 1)",
    range: "{0, 1}",
    role: "Binary machine failure event indicator",
  },
];

export default function DataFormatDocPage() {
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
            Data Format &amp; Validation
          </h1>
          <p className="text-slate-600">
            CausalTwin accepts UTF-8 CSV telemetry files up to 10 MB (200,000
            rows max) with automatic column alias matching and explicit column
            mapping in Studio.
          </p>
        </header>

        <section className="space-y-3">
          <h2 className="font-serif text-2xl font-bold text-slate-900">
            Canonical 7-Column Schema
          </h2>
          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="w-full text-left text-sm border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="p-3">Column</th>
                  <th className="p-3">Type</th>
                  <th className="p-3">Units / Range</th>
                  <th className="p-3">Physical Role</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {COLUMNS.map((c) => (
                  <tr key={c.name}>
                    <td className="p-3 font-mono text-xs font-semibold text-slate-900">
                      {c.name}
                    </td>
                    <td className="p-3 text-xs text-slate-600">{c.type}</td>
                    <td className="p-3 text-xs text-slate-600">{c.range}</td>
                    <td className="p-3 text-xs text-slate-700">{c.role}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="font-serif text-2xl font-bold text-slate-900">
            Validation Diagnostics
          </h2>
          <p className="text-sm text-slate-600 leading-relaxed">
            Before ingestion, <code>POST /api/v1/datasets/validate</code> checks
            missing values per column, duplicate row count, numeric coercion,
            binary encoding of <code>failure</code>, optional timestamp
            ordering, and NUL-byte / size safety limits.
          </p>
        </section>
      </div>
      <FloatingMenu />
    </>
  );
}
