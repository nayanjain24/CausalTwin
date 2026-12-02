"use client";

import { useEffect, useState } from "react";
import {
  causalTwinApi,
  DEFAULT_API_BASE_URL,
  getApiBaseUrl,
  setApiBaseUrl,
  type HealthResponse,
} from "@/lib/causaltwin-api";
import { Button } from "@/components/ui/button";
import { AlertCircle, CheckCircle2, RefreshCw, Save } from "lucide-react";

export default function SettingsPage() {
  const [url, setUrl] = useState(DEFAULT_API_BASE_URL);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [testing, setTesting] = useState(false);

  async function testConnection() {
    setTesting(true);
    setError(null);
    try {
      const h = await causalTwinApi.health();
      setHealth(h);
    } catch (err) {
      setHealth(null);
      setError(err instanceof Error ? err.message : "Health check failed.");
    } finally {
      setTesting(false);
    }
  }

  useEffect(() => {
    setUrl(getApiBaseUrl());
    testConnection();
  }, []);

  function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setApiBaseUrl(url);
    setSavedMsg(`Saved API endpoint: ${getApiBaseUrl()}`);
    testConnection();
  }

  function handleReset() {
    setApiBaseUrl("");
    setUrl(DEFAULT_API_BASE_URL);
    setSavedMsg(`Reset to default: ${DEFAULT_API_BASE_URL}`);
    testConnection();
  }

  return (
    <div className="max-w-2xl space-y-8">
      <header className="border-b border-slate-200 pb-6 space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Studio · Configuration
        </p>
        <h1 className="font-serif text-3xl font-bold text-slate-900">
          Backend Connection &amp; Diagnostics
        </h1>
        <p className="text-sm text-slate-600">
          Configure the CausalTwin FastAPI base URL used by Studio and verify
          SQLite persistence status.
        </p>
      </header>

      <form
        onSubmit={handleSave}
        className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4"
      >
        <label className="block space-y-1.5">
          <span className="text-xs font-semibold text-slate-700">
            CausalTwin FastAPI Base URL
          </span>
          <input
            type="url"
            required
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="http://127.0.0.1:8000"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
          />
          <p className="text-xs text-slate-500">
            Default from environment: <code>{DEFAULT_API_BASE_URL}</code>
          </p>
        </label>

        <div className="flex flex-wrap gap-2">
          <Button type="submit" size="sm">
            <Save className="mr-1.5 h-4 w-4" />
            Save &amp; Test
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={testConnection}
            disabled={testing}
          >
            <RefreshCw
              className={`mr-1.5 h-4 w-4 ${testing ? "animate-spin" : ""}`}
            />
            Re-test Health
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleReset}
          >
            Reset Default
          </Button>
        </div>

        {savedMsg ? (
          <p className="text-xs text-slate-600 font-mono">{savedMsg}</p>
        ) : null}
      </form>

      {error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 flex items-start gap-2">
          <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
          <div>
            <p className="font-semibold">Connection Failed</p>
            <p className="text-xs mt-0.5">{error}</p>
          </div>
        </div>
      ) : null}

      {health ? (
        <section className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-6 space-y-3">
          <div className="flex items-center gap-2 font-semibold text-emerald-900">
            <CheckCircle2 className="h-5 w-5" />
            Connected to {health.service} v{health.version}
          </div>
          <pre className="rounded-lg bg-white border border-emerald-200 p-4 text-xs font-mono overflow-x-auto">
            {JSON.stringify(health, null, 2)}
          </pre>
        </section>
      ) : null}
    </div>
  );
}
