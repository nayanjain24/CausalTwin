/**
 * Strongly typed REST client for the CausalTwin FastAPI backend (/health & /api/v1/*).
 */

export const DEFAULT_API_BASE_URL =
  process.env.NEXT_PUBLIC_CAUSALTWIN_API_URL || "http://127.0.0.1:8000";

const STORAGE_KEY = "causaltwin_api_base_url";

export function getApiBaseUrl(): string {
  if (typeof window !== "undefined") {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved && saved.trim().length > 0) {
      return saved.trim().replace(/\/+$/, "");
    }
  }
  return DEFAULT_API_BASE_URL.replace(/\/+$/, "");
}

export function setApiBaseUrl(url: string): void {
  if (typeof window !== "undefined") {
    const cleaned = url.trim().replace(/\/+$/, "");
    if (!cleaned) {
      window.localStorage.removeItem(STORAGE_KEY);
    } else {
      window.localStorage.setItem(STORAGE_KEY, cleaned);
    }
  }
}

export class CausalTwinApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "CausalTwinApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const base = getApiBaseUrl();
  const url = `${base}${path}`;
  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
      cache: "no-store",
    });
  } catch (err) {
    const msg =
      err instanceof Error ? err.message : "Network request failed";
    throw new CausalTwinApiError(
      0,
      `Cannot reach CausalTwin API at ${base}. Ensure FastAPI is running (${msg}).`
    );
  }

  const text = await res.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = { detail: text };
    }
  }

  if (!res.ok) {
    const detail =
      typeof parsed === "object" &&
      parsed !== null &&
      "detail" in parsed &&
      typeof (parsed as { detail?: unknown }).detail === "string"
        ? (parsed as { detail: string }).detail
        : `HTTP ${res.status}: ${res.statusText}`;
    throw new CausalTwinApiError(res.status, detail);
  }

  return parsed as T;
}

// ============================================================
// API TYPES
// ============================================================

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  store_counts: {
    datasets: number;
    analyses: number;
    intervention_runs: number;
    counterfactual_runs: number;
    causal_models: number;
  };
}

export interface CsvQualitySummary {
  valid: boolean;
  n_rows: number;
  n_columns: number;
  detected_columns: string[];
  applied_mapping: Record<string, string>;
  required_present: string[];
  required_missing: string[];
  optional_columns: string[];
  missing_values: Record<string, number>;
  total_missing: number;
  duplicate_rows: number;
  dtypes: Record<string, string>;
  has_timestamp: boolean;
  timestamp_valid: boolean | null;
  failure_summary: {
    count: number;
    rate: number;
    unique_values: number[];
  } | null;
  errors: string[];
}

export interface ColumnSchemaSpec {
  name: string;
  unit: string;
  dtype_kind: string;
  min_value: number;
  max_value: number;
  description: string;
}

export interface ValidateCsvResponse {
  filename: string;
  quality: CsvQualitySummary;
  preview: Record<string, unknown>[];
  required_schema: ColumnSchemaSpec[];
}

export interface DatasetSummary {
  dataset_id: string;
  name: string;
  source_type: string;
  n_rows: number;
  failure_count: number;
  failure_rate: number;
  columns: string[];
  created_at: string;
}

export interface DatasetPreviewRow {
  row_index: number;
  temperature: number;
  vibration: number;
  lubrication_level: number;
  operating_pressure: number;
  maintenance_quality: number;
  machine_age: number;
  failure: number;
  estimated_risk_prob: number;
}

export interface DatasetDetailResponse extends DatasetSummary {
  quality: CsvQualitySummary;
  column_mapping: Record<string, string>;
  sensor_stats: Record<
    string,
    { mean: number; std: number; min: number; max: number }
  >;
  health_tiers: {
    nominal: number;
    elevated: number;
    critical: number;
  };
  preview: DatasetPreviewRow[];
}

export interface CreateDatasetResponse {
  dataset_id: string;
  name: string;
  source_type: string;
  n_rows: number;
  failure_count: number;
  failure_rate: number;
  quality: CsvQualitySummary;
  preview: DatasetPreviewRow[];
  created_at: string;
}

export interface GraphPayload {
  reference: {
    provenance: string;
    nodes: string[];
    edges: Array<{
      source: string;
      target: string;
      polarity: string;
      mechanism: string;
      is_nonlinear: boolean;
    }>;
    explanations: Record<string, string>;
  };
  discovered: {
    provenance: string;
    algorithm: string;
    directed_edges: Array<{
      source: string;
      target: string;
      uncertain: boolean;
      max_p_value: number;
    }>;
    undirected_edges: Array<{
      source: string;
      target: string;
      conflicted: boolean;
      uncertain: boolean;
    }>;
    evaluation: {
      skeleton_precision: number;
      skeleton_recall: number;
      skeleton_f1: number;
      orientation_accuracy: number;
      orientation_recall: number;
      false_positive_edges: string[][];
      missed_edges: string[][];
    };
    assumptions: string[];
    limitations: string[];
  };
  consistency: {
    consistent_edges: number;
    total_edges: number;
    all_roots_approximately_independent: boolean;
  };
  observational_disclaimer: string;
}

export interface DiagnosisDriver {
  variable: string;
  spearman_corr_with_failure: number;
  spearman_p_value: number;
  partial_corr_with_failure: number;
  partial_p_value: number;
  is_direct_causal_parent: boolean;
  is_indirect_causal_ancestor: boolean;
  causal_role: string;
  expected_polarity: string;
  mechanism_summary: string;
}

export interface HighRiskAlert {
  row_index: number;
  estimated_failure_prob: number;
  observed_failure: number;
  risk_tier: string;
  primary_driver: string;
  active_thresholds: string[];
  temperature: number;
  vibration: number;
  lubrication_level: number;
  operating_pressure: number;
  maintenance_quality: number;
  machine_age: number;
}

export interface DiagnosisPayload {
  sample_size: number;
  failure_count: number;
  failure_rate: number;
  high_risk_count: number;
  methodology_note: string;
  drivers: DiagnosisDriver[];
  high_risk_alerts: HighRiskAlert[];
}

export interface RecommendationItem {
  rank: number;
  scenario_name: string;
  interventions: Record<string, number>;
  baseline_failure_prob: number;
  interventional_failure_prob: number;
  ate: number;
  ate_ci_lower: number;
  ate_ci_upper: number;
  risk_reduction_pct: number;
  rr_ci_lower: number;
  rr_ci_upper: number;
  rationale: string;
  operational_limitation: string;
}

export interface InterventionResultPayload {
  scenario_name: string;
  model_source: string;
  interventions: Record<string, number>;
  baseline_failure_prob: number;
  interventional_failure_prob: number;
  ate: number;
  ate_ci: [number, number];
  risk_reduction_pct: number;
  risk_reduction_ci: [number, number];
  downstream_mean_shifts: Record<string, number>;
  unaffected_max_abs_diff: number;
  observational_contrast: {
    variable: string;
    target_value: number;
    tolerance: number;
    observational_failure_rate: number;
    matching_rows: number;
  } | null;
  assumptions: string[];
  limitations: string[];
}

export interface InterventionRunRecord {
  run_id: string;
  analysis_id: string;
  scenario_name?: string;
  created_at: string;
  result: InterventionResultPayload;
}

export interface CounterfactualResultPayload {
  row_index: number | null;
  model_source: string;
  factual: Record<string, number>;
  counterfactual: Record<string, number>;
  sensor_deltas: Record<string, number>;
  interventions: Record<string, number>;
  factual_failure: number;
  factual_structural_prob: number;
  counterfactual_failure_prob: number;
  counterfactual_ci_95: [number, number];
  probability_change: number;
  abducted_noise: {
    lub_noise: number;
    vib_noise: number;
    temp_noise: number;
    boundary_censored_variables: string[];
  };
  assumptions: string[];
  limitations: string[];
}

export interface CounterfactualRunRecord {
  run_id: string;
  analysis_id: string;
  row_index?: number | null;
  created_at: string;
  result: CounterfactualResultPayload;
}

export interface AnalysisSummary {
  analysis_id: string;
  dataset_id: string;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface AnalysisReportMeta {
  executive_summary: string;
  dataset_description: {
    dataset_id: string;
    name: string;
    source_type: string;
    n_rows: number;
    failure_rate: number;
  };
  data_quality: CsvQualitySummary;
  research_question: string;
  identification_assumptions: string[];
  limitations: string[];
  reproducibility: {
    analysis_id: string;
    dataset_id: string;
    software_version: string;
    algorithm: string;
    alpha: number;
    test_name: string;
    use_physical_tiers: boolean;
    seed: number;
    timestamp: string;
  };
}

export interface AnalysisDetailResponse extends AnalysisSummary {
  parameters: {
    alpha: number;
    test_name: string;
    use_physical_tiers: boolean;
    seed: number;
  };
  graph: GraphPayload;
  diagnosis: DiagnosisPayload;
  recommendations: {
    baseline_failure_prob: number;
    items: RecommendationItem[];
  };
  report: AnalysisReportMeta;
  intervention_runs?: InterventionRunRecord[];
  counterfactual_runs?: CounterfactualRunRecord[];
}

export interface FullReportResponse {
  analysis_id: string;
  title: string;
  status: string;
  report: AnalysisReportMeta;
  causal_model: GraphPayload;
  root_cause_evidence: DiagnosisPayload;
  recommendations: {
    baseline_failure_prob: number;
    items: RecommendationItem[];
  };
  intervention_runs: InterventionRunRecord[];
  counterfactual_runs: CounterfactualRunRecord[];
}

export interface SavedCausalModel {
  model_id: string;
  name: string;
  nodes: Array<{ id: string; label?: string; x?: number; y?: number }>;
  edges: Array<{ source: string; target: string; type?: string }>;
  assumptions: string[];
  created_at: string;
}

// ============================================================
// API CLIENT FUNCTIONS
// ============================================================

export const causalTwinApi = {
  health: () => apiFetch<HealthResponse>("/health"),

  validateCsv: (body: {
    csv_content: string;
    filename?: string;
    column_mapping?: Record<string, string>;
  }) =>
    apiFetch<ValidateCsvResponse>("/api/v1/datasets/validate", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  createDataset: (body: {
    mode: "synthetic" | "csv";
    name: string;
    n_samples?: number;
    seed?: number;
    failure_intercept?: number;
    csv_content?: string;
    column_mapping?: Record<string, string>;
  }) =>
    apiFetch<CreateDatasetResponse>("/api/v1/datasets", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  listDatasets: () =>
    apiFetch<{ count: number; datasets: DatasetSummary[] }>("/api/v1/datasets"),

  getDataset: (datasetId: string, limit = 25) =>
    apiFetch<DatasetDetailResponse>(
      `/api/v1/datasets/${encodeURIComponent(datasetId)}?limit=${limit}`
    ),

  createAnalysis: (body: {
    dataset_id: string;
    title: string;
    alpha?: number;
    test_name?: "spearman_fisher_z" | "pearson_fisher_z";
    use_physical_tiers?: boolean;
    seed?: number;
  }) =>
    apiFetch<AnalysisDetailResponse>("/api/v1/analyses", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  listAnalyses: () =>
    apiFetch<{ count: number; analyses: AnalysisSummary[] }>("/api/v1/analyses"),

  getAnalysis: (analysisId: string) =>
    apiFetch<AnalysisDetailResponse>(
      `/api/v1/analyses/${encodeURIComponent(analysisId)}`
    ),

  getAnalysisGraph: (analysisId: string) =>
    apiFetch<GraphPayload>(
      `/api/v1/analyses/${encodeURIComponent(analysisId)}/graph`
    ),

  runIntervention: (
    analysisId: string,
    body: {
      interventions: Record<string, number>;
      scenario_name: string;
      n_samples?: number;
      n_bootstrap?: number;
      seed?: number;
    }
  ) =>
    apiFetch<InterventionRunRecord>(
      `/api/v1/analyses/${encodeURIComponent(analysisId)}/interventions`,
      {
        method: "POST",
        body: JSON.stringify(body),
      }
    ),

  runCounterfactual: (
    analysisId: string,
    body: {
      row_index?: number;
      observation?: Record<string, number>;
      interventions: Record<string, number>;
      n_mc_samples?: number;
      seed?: number;
    }
  ) =>
    apiFetch<CounterfactualRunRecord>(
      `/api/v1/analyses/${encodeURIComponent(analysisId)}/counterfactuals`,
      {
        method: "POST",
        body: JSON.stringify(body),
      }
    ),

  getReport: (analysisId: string) =>
    apiFetch<FullReportResponse>(
      `/api/v1/analyses/${encodeURIComponent(analysisId)}/report`
    ),

  listModels: () =>
    apiFetch<{ count: number; models: SavedCausalModel[] }>("/api/v1/models"),

  saveModel: (body: {
    model_id?: string;
    name: string;
    nodes: Array<{ id: string; label?: string; x?: number; y?: number }>;
    edges: Array<{ source: string; target: string; type?: string }>;
    assumptions: string[];
  }) =>
    apiFetch<{ model_id: string; name: string; created_at: string }>(
      "/api/v1/models",
      {
        method: "POST",
        body: JSON.stringify(body),
      }
    ),
};
