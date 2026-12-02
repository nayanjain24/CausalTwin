"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { causalTwinApi, type DatasetSummary } from "@/lib/causaltwin-api";
import { Button, buttonVariants } from "@/components/ui/button";
import { AlertCircle, ArrowLeft, Loader2, Play } from "lucide-react";

function NewInvestigationForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const preselected = searchParams.get("dataset") ?? "";

  const [datasets, setDatasets] = useState<DatasetSummary[]>([]);
  const [datasetId, setDatasetId] = useState(preselected);
  const [title, setTitle] = useState("Bearing & Thermal Failure Investigation");
  const [alpha, setAlpha] = useState(0.01);
  const [testName, setTestName] = useState<
    "spearman_fisher_z" | "pearson_fisher_z"
  >("spearman_fisher_z");
  const [useTiers, setUseTiers] = useState(false);
  const [seed, setSeed] = useState(42);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    causalTwinApi
      .listDatasets()
      .then((res) => {
        setDatasets(res.datasets);
        if (!preselected && res.datasets.length > 0) {
          setDatasetId(res.datasets[0].dataset_id);
        }
      })
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Failed to load datasets."
        )
      );
  }, [preselected]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!datasetId) {
      setError("Select or create a dataset first.");
      return;
    }
    setRunning(true);
    setError(null);
    try {
      const created = await causalTwinApi.createAnalysis({
        dataset_id: datasetId,
        title,
        alpha,
        test_name: testName,
        use_physical_tiers: useTiers,
        seed,
      });
      router.push(`/studio/investigations/${created.analysis_id}`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Investigation execution failed."
      );
      setRunning(false);
    }
  }

  return (
    <div className="max-w-2xl space-y-6">
      <Link
        href="/studio/investigations"
        className="inline-flex items-center text-sm text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="mr-1.5 h-4 w-4" />
        Back to Investigations
      </Link>

      <header className="space-y-1 border-b border-slate-200 pb-5">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Studio · Launch Analysis
        </p>
        <h1 className="font-serif text-3xl font-bold text-slate-900">
          New Root-Cause Investigation
        </h1>
        <p className="text-sm text-slate-600">
          Configure PC-Stable conditional independence discovery and run
          structural root-cause diagnostics on a persisted dataset.
        </p>
      </header>

      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      {datasets.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
          <p className="text-sm text-slate-700">
            No datasets are stored yet. Generate a synthetic fleet or upload a
            CSV dataset before running an investigation.
          </p>
          <Link href="/studio/datasets" className={buttonVariants({ size: "sm" })}>
            Go to Datasets
          </Link>
        </div>
      ) : (
        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5"
        >
          <label className="block space-y-1.5">
            <span className="text-xs font-semibold text-slate-700">
              Investigation Title
            </span>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>

          <label className="block space-y-1.5">
            <span className="text-xs font-semibold text-slate-700">
              Target Dataset
            </span>
            <select
              value={datasetId}
              onChange={(e) => setDatasetId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {datasets.map((ds) => (
                <option key={ds.dataset_id} value={ds.dataset_id}>
                  {ds.name} ({ds.n_rows.toLocaleString()} rows ·{" "}
                  {(ds.failure_rate * 100).toFixed(2)}% fail)
                </option>
              ))}
            </select>
          </label>

          <div className="grid gap-4 sm:grid-cols-3">
            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-slate-700">
                CI Test
              </span>
              <select
                value={testName}
                onChange={(e) =>
                  setTestName(
                    e.target.value as "spearman_fisher_z" | "pearson_fisher_z"
                  )
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-mono"
              >
                <option value="spearman_fisher_z">spearman_fisher_z</option>
                <option value="pearson_fisher_z">pearson_fisher_z</option>
              </select>
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-slate-700">
                Significance α
              </span>
              <input
                type="number"
                step="0.005"
                min="0.001"
                max="0.2"
                value={alpha}
                onChange={(e) => setAlpha(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono"
              />
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-semibold text-slate-700">Seed</span>
              <input
                type="number"
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono"
              />
            </label>
          </div>

          <label className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={useTiers}
              onChange={(e) => setUseTiers(e.target.checked)}
              className="mt-0.5 accent-slate-900"
            />
            <span>
              <strong className="text-slate-900">
                Apply Optional Physical Meek Tier Constraints
              </strong>{" "}
              — Uses domain ordering (exogenous roots → sensors → failure) to
              resolve remaining Markov-equivalent undirected edges. Leave
              unchecked for purely observational discovery.
            </span>
          </label>

          <Button type="submit" disabled={running}>
            {running ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Play className="mr-2 h-4 w-4" />
            )}
            {running
              ? "Running PC-Stable & Interventions..."
              : "Run Investigation"}
          </Button>
        </form>
      )}
    </div>
  );
}

export default function NewInvestigationPage() {
  return (
    <Suspense
      fallback={<p className="text-sm text-slate-500">Loading form...</p>}
    >
      <NewInvestigationForm />
    </Suspense>
  );
}
