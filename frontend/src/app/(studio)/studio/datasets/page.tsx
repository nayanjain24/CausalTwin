"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  causalTwinApi,
  type DatasetDetailResponse,
  type DatasetSummary,
  type ValidateCsvResponse,
} from "@/lib/causaltwin-api";
import { Button, buttonVariants } from "@/components/ui/button";
import { HealthTierBarChart } from "@/components/causaltwin/telemetry-chart";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  Loader2,
  Sparkles,
  Upload,
} from "lucide-react";

const CANONICAL_COLUMNS = [
  "temperature",
  "vibration",
  "lubrication_level",
  "operating_pressure",
  "maintenance_quality",
  "machine_age",
  "failure",
];

export default function DatasetsPage() {
  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [selectedDetail, setSelectedDetail] =
    useState<DatasetDetailResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Synthetic form
  const [synName, setSynName] = useState("Industrial Pump Fleet (5k)");
  const [nSamples, setNSamples] = useState(5000);
  const [seed, setSeed] = useState(42);

  // CSV upload & validation form
  const [csvName, setCsvName] = useState("Uploaded Plant Telemetry");
  const [csvContent, setCsvContent] = useState("");
  const [csvFilename, setCsvFilename] = useState("telemetry.csv");
  const [columnMapping, setColumnMapping] = useState<Record<string, string>>(
    {}
  );
  const [validation, setValidation] = useState<ValidateCsvResponse | null>(
    null
  );

  async function refreshList() {
    try {
      const res = await causalTwinApi.listDatasets();
      setDatasets(res.datasets);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to list datasets.");
    }
  }

  useEffect(() => {
    refreshList();
  }, []);

  async function handleGenerateSynthetic(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const created = await causalTwinApi.createDataset({
        mode: "synthetic",
        name: synName,
        n_samples: nSamples,
        seed,
      });
      await refreshList();
      const detail = await causalTwinApi.getDataset(created.dataset_id);
      setSelectedDetail(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setCsvFilename(file.name);
    setCsvName(file.name.replace(/\.csv$/i, ""));
    const text = await file.text();
    setCsvContent(text);
    setValidation(null);
    setColumnMapping({});
  }

  async function handleValidateCsv() {
    if (!csvContent.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await causalTwinApi.validateCsv({
        csv_content: csvContent,
        filename: csvFilename,
        column_mapping: columnMapping,
      });
      setValidation(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleIngestCsv() {
    if (!csvContent.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await causalTwinApi.createDataset({
        mode: "csv",
        name: csvName || csvFilename,
        csv_content: csvContent,
        column_mapping: columnMapping,
      });
      await refreshList();
      const detail = await causalTwinApi.getDataset(created.dataset_id);
      setSelectedDetail(detail);
      setCsvContent("");
      setValidation(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV ingestion failed.");
    } finally {
      setBusy(false);
    }
  }

  async function inspectDataset(id: string) {
    setError(null);
    try {
      const detail = await causalTwinApi.getDataset(id);
      setSelectedDetail(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dataset.");
    }
  }

  return (
    <div className="space-y-8">
      <header className="border-b border-slate-200 pb-6 space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Studio · Data Management
        </p>
        <h1 className="font-serif text-3xl font-bold text-slate-900">
          Industrial Telemetry Datasets
        </h1>
        <p className="text-sm text-slate-600">
          Generate ground-truth synthetic SCM fleets or upload &amp; validate
          plant CSV telemetry with column mapping.
        </p>
      </header>

      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Synthetic Generator */}
        <form
          onSubmit={handleGenerateSynthetic}
          className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4"
        >
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-slate-900" />
            <h2 className="font-serif text-lg font-bold text-slate-900">
              Generate Synthetic SCM Dataset
            </h2>
          </div>
          <div className="space-y-3 text-sm">
            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-600">
                Dataset Name
              </span>
              <input
                type="text"
                value={synName}
                onChange={(e) => setSynName(e.target.value)}
                required
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-600">
                  Sample Size (30–50,000)
                </span>
                <input
                  type="number"
                  min={30}
                  max={50000}
                  value={nSamples}
                  onChange={(e) => setNSamples(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-600">
                  Random Seed
                </span>
                <input
                  type="number"
                  value={seed}
                  onChange={(e) => setSeed(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
                />
              </label>
            </div>
          </div>
          <Button type="submit" disabled={busy}>
            {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
            Generate &amp; Persist Dataset
          </Button>
        </form>

        {/* CSV Upload & Validation */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div className="flex items-center gap-2">
            <Upload className="h-4 w-4 text-slate-900" />
            <h2 className="font-serif text-lg font-bold text-slate-900">
              Upload &amp; Validate CSV Telemetry
            </h2>
          </div>

          <div className="space-y-3 text-sm">
            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-600">
                Dataset Label
              </span>
              <input
                type="text"
                value={csvName}
                onChange={(e) => setCsvName(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={handleFileChange}
              className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-md file:border file:border-slate-300 file:bg-slate-50 file:px-3 file:py-1.5 file:text-xs file:font-semibold"
            />
          </div>

          {validation ? (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold flex items-center gap-1.5">
                  {validation.quality.valid ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <AlertCircle className="h-4 w-4 text-amber-600" />
                  )}
                  {validation.quality.valid
                    ? "Valid CausalTwin Schema"
                    : "Schema Mapping Required"}
                </span>
                <span className="font-mono">
                  {validation.quality.n_rows} rows ·{" "}
                  {validation.quality.total_missing} missing ·{" "}
                  {validation.quality.duplicate_rows} dupes
                </span>
              </div>

              {validation.quality.required_missing.length > 0 ? (
                <div className="space-y-2">
                  <p className="text-amber-800">
                    Missing canonical columns:{" "}
                    <strong>
                      {validation.quality.required_missing.join(", ")}
                    </strong>
                  </p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {validation.quality.detected_columns.map((col) => (
                      <label key={col} className="flex items-center gap-2">
                        <span className="font-mono truncate w-28">{col}</span>
                        <select
                          value={columnMapping[col] ?? ""}
                          onChange={(e) =>
                            setColumnMapping((prev) => ({
                              ...prev,
                              [col]: e.target.value,
                            }))
                          }
                          className="flex-1 rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                        >
                          <option value="">(keep as-is)</option>
                          {CANONICAL_COLUMNS.map((c) => (
                            <option key={c} value={c}>
                              → {c}
                            </option>
                          ))}
                        </select>
                      </label>
                    ))}
                  </div>
                </div>
              ) : null}

              {validation.quality.errors.length > 0 ? (
                <p className="text-red-700">
                  {validation.quality.errors.join("; ")}
                </p>
              ) : null}
            </div>
          ) : null}

          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={handleValidateCsv}
              disabled={!csvContent || busy}
            >
              Validate CSV
            </Button>
            <Button
              type="button"
              onClick={handleIngestCsv}
              disabled={!csvContent || busy}
            >
              Ingest Dataset
            </Button>
          </div>
        </div>
      </div>

      {/* Persisted Datasets Table */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <h2 className="font-serif text-lg font-bold text-slate-900 flex items-center gap-2">
          <Database className="h-4 w-4" />
          Persisted Datasets ({datasets.length})
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm border-collapse">
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Source</th>
                <th className="py-2 pr-4">Rows</th>
                <th className="py-2 pr-4">Failure Rate</th>
                <th className="py-2 pr-4">Created</th>
                <th className="py-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {datasets.map((ds) => (
                <tr key={ds.dataset_id}>
                  <td className="py-2.5 pr-4 font-medium text-slate-900">
                    {ds.name}
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-xs text-slate-600">
                    {ds.source_type}
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-xs">
                    {ds.n_rows.toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-xs">
                    {(ds.failure_rate * 100).toFixed(2)}%
                  </td>
                  <td className="py-2.5 pr-4 text-xs text-slate-500">
                    {ds.created_at}
                  </td>
                  <td className="py-2.5 flex gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => inspectDataset(ds.dataset_id)}
                    >
                      Inspect
                    </Button>
                    <Link
                      href={`/studio/investigations/new?dataset=${ds.dataset_id}`}
                      className={buttonVariants({ size: "sm" })}
                    >
                      Investigate
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Dataset Detail Preview */}
      {selectedDetail ? (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs font-mono text-slate-500">
                {selectedDetail.dataset_id}
              </p>
              <h2 className="font-serif text-xl font-bold text-slate-900">
                {selectedDetail.name}
              </h2>
            </div>
            <Link
              href={`/studio/investigations/new?dataset=${selectedDetail.dataset_id}`}
              className={buttonVariants({ size: "sm" })}
            >
              Run Investigation on This Dataset
            </Link>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Fleet Structural Risk Tiers
              </p>
              <HealthTierBarChart tiers={selectedDetail.health_tiers} />
            </div>
            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Sensor Summary Statistics
              </p>
              <div className="overflow-x-auto rounded-lg border border-slate-200">
                <table className="w-full text-left text-xs border-collapse">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="p-2">Variable</th>
                      <th className="p-2">Mean</th>
                      <th className="p-2">Std</th>
                      <th className="p-2">Min / Max</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 font-mono">
                    {Object.entries(selectedDetail.sensor_stats).map(
                      ([k, st]) => (
                        <tr key={k}>
                          <td className="p-2 font-sans font-medium text-slate-900">
                            {k}
                          </td>
                          <td className="p-2">{st.mean.toFixed(2)}</td>
                          <td className="p-2">{st.std.toFixed(2)}</td>
                          <td className="p-2">
                            {st.min.toFixed(1)} – {st.max.toFixed(1)}
                          </td>
                        </tr>
                      )
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </section>
      ) : null}
    </div>
  );
}
