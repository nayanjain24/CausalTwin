/* CausalTwin Interactive Dashboard Client
 * Connects all 7 sections directly to the live FastAPI backend.
 * Zero hardcoded metrics or mock results.
 */

(() => {
  "use strict";

  // Automatically target same-origin when served by FastAPI, or localhost:8000 when served separately
  const API_BASE =
    window.CAUSALTWIN_API_BASE ||
    (window.location.port === "8000" || window.location.port === ""
      ? window.location.origin
      : "http://127.0.0.1:8000");

  const SECTION_META = {
    overview: [
      "Overview",
      "Fleet telemetry health, high-risk machine alerts, and live analysis state.",
    ],
    data: [
      "Data Analysis",
      "Generate synthetic industrial datasets, upload validated CSVs, and inspect observations.",
    ],
    graph: [
      "Causal Graph",
      "Compare the documented reference DAG against observationally estimated PC-Stable CPDAGs.",
    ],
    diagnosis: [
      "Failure Diagnosis",
      "Separate observational associations from reference-SCM causal failure drivers.",
    ],
    interventions: [
      "Intervention Simulator",
      "Evaluate Pearl do(X = x) interventions with ATE, relative risk reduction, and paired bootstrap 95% CIs.",
    ],
    counterfactual: [
      "Counterfactual Analysis",
      "Unit-level Pearl 3-step counterfactuals (Abduction → Action → Prediction) on observed machines.",
    ],
    recommendations: [
      "Recommendations",
      "Evidence-based ranking of supported interventions with uncertainty and operational limitations.",
    ],
  };

  const DEFAULT_LEVER_TARGETS = {
    temperature: 65.0,
    vibration: 1.5,
    lubrication_level: 0.9,
    operating_pressure: 4.5,
    maintenance_quality: 0.95,
  };

  const PLOTLY_DARK_LAYOUT = {
    paper_bgcolor: "#111720",
    plot_bgcolor: "#0e141c",
    font: { color: "#e6edf5", family: "Inter, -apple-system, sans-serif", size: 12 },
    margin: { l: 55, r: 24, t: 28, b: 48 },
    xaxis: { gridcolor: "#1f2b3a", zerolinecolor: "#32445c" },
    yaxis: { gridcolor: "#1f2b3a", zerolinecolor: "#32445c" },
  };

  const NODE_POSITIONS = {
    machine_age: [0.0, 2.2],
    maintenance_quality: [0.0, 1.1],
    operating_pressure: [0.0, 0.0],
    lubrication_level: [1.3, 1.5],
    vibration: [2.4, 1.1],
    temperature: [3.5, 0.5],
    failure: [4.7, 1.1],
  };

  const state = {
    activeSection: "overview",
    hasDataset: false,
    datasetRows: 0,
    schema: null,
    referenceGraph: null,
    discoveryResult: null,
    graphMode: "reference",
    previewOffset: 0,
    previewLimit: 25,
    previewTotal: 0,
    highRiskAlerts: [],
  };

  // --- Helpers ---
  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtPct(v, digits = 2) {
    return `${(Number(v) * 100).toFixed(digits)}%`;
  }

  function fmtNum(v, digits = 3) {
    return Number(v).toFixed(digits);
  }

  function showError(message) {
    const el = $("global-error");
    if (!message) {
      el.classList.add("hidden");
      el.textContent = "";
      return;
    }
    el.textContent = message;
    el.classList.remove("hidden");
  }

  function setLoading(isLoading, message = "Running backend calculation…") {
    const el = $("global-loading");
    el.textContent = message;
    el.classList.toggle("visible", isLoading);
  }

  async function apiFetch(path, options = {}, loadingMsg = null) {
    showError(null);
    if (loadingMsg) setLoading(true, loadingMsg);
    try {
      const resp = await fetch(`${API_BASE}${path}`, {
        headers: { "Content-Type": "application/json", ...(options.headers || {}) },
        ...options,
      });
      const text = await resp.text();
      let data = null;
      try {
        data = text ? JSON.parse(text) : null;
      } catch {
        data = { detail: text || `HTTP ${resp.status}` };
      }
      if (!resp.ok) {
        const detail =
          typeof data?.detail === "string"
            ? data.detail
            : Array.isArray(data?.detail)
            ? data.detail.map((e) => `${e.loc?.join(".")}: ${e.msg}`).join("; ")
            : `Request failed (HTTP ${resp.status})`;
        throw new Error(detail);
      }
      return data;
    } catch (err) {
      showError(err.message || "Network error communicating with CausalTwin backend.");
      throw err;
    } finally {
      if (loadingMsg) setLoading(false);
    }
  }

  // --- Navigation & Health ---
  function switchSection(sectionId) {
    state.activeSection = sectionId;
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.section === sectionId);
    });
    document.querySelectorAll(".section-view").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `section-${sectionId}`);
    });
    const [title, subtitle] = SECTION_META[sectionId] || ["CausalTwin", ""];
    $("page-title").textContent = title;
    $("page-subtitle").textContent = subtitle;
    showError(null);

    if (sectionId === "overview") loadOverview();
    if (sectionId === "data" && state.hasDataset) loadPreview();
    if (sectionId === "graph") ensureReferenceGraph();
    if (sectionId === "diagnosis") loadDiagnosis();
    if (sectionId === "counterfactual") syncCounterfactualState();
  }

  async function refreshHealth() {
    $("api-url-display").textContent = API_BASE;
    try {
      const health = await apiFetch("/api/health");
      $("api-status-dot").className = "status-dot online";
      $("api-status-text").textContent = `API Online (v${health.version})`;
      state.hasDataset = Boolean(health.has_dataset);
      state.datasetRows = Number(health.dataset_rows || 0);

      if (state.hasDataset) {
        $("dataset-status-dot").className = "status-dot online";
        $("dataset-status-text").textContent = `${state.datasetRows.toLocaleString()} machines`;
        $("active-source-badge").textContent = health.source_label || "Dataset loaded";
        $("active-source-badge").className = "badge success";
      } else {
        $("dataset-status-dot").className = "status-dot warn";
        $("dataset-status-text").textContent = "No dataset loaded";
        $("active-source-badge").textContent = "Dataset: None";
        $("active-source-badge").className = "badge";
      }
      return health;
    } catch {
      $("api-status-dot").className = "status-dot offline";
      $("api-status-text").textContent = "API Offline";
      return null;
    }
  }

  async function loadSchema() {
    const schema = await apiFetch("/api/schema");
    state.schema = schema;
    buildInterventionLevers(schema);
    buildCounterfactualControls(schema);
  }

  // --- A. Overview ---
  async function loadOverview() {
    try {
      const data = await apiFetch("/api/overview", {}, "Loading overview metrics…");
      if (!data.has_dataset) {
        $("overview-empty").classList.remove("hidden");
        $("overview-content").classList.add("hidden");
        return;
      }

      $("overview-empty").classList.add("hidden");
      $("overview-content").classList.remove("hidden");
      state.highRiskAlerts = data.high_risk_alerts || [];

      const kpis = [
        {
          label: "Total Machines Analysed",
          value: data.n_samples.toLocaleString(),
          detail: data.source_label,
          cls: "info",
        },
        {
          label: "Observed Failure Rate",
          value: fmtPct(data.failure_rate, 2),
          detail: `${data.failure_count.toLocaleString()} failed machines`,
          cls: data.failure_rate > 0.1 ? "bad" : "warn",
        },
        {
          label: "High-Risk Machines (P ≥ 25%)",
          value: data.high_risk_count.toLocaleString(),
          detail: `${data.health_tiers.critical} critical · ${data.health_tiers.elevated} elevated`,
          cls: data.high_risk_count > 0 ? "bad" : "good",
        },
        {
          label: "Mean Temperature / Vibration",
          value: `${data.sensor_means.temperature.toFixed(1)} °C`,
          detail: `Vibration: ${data.sensor_means.vibration.toFixed(2)} mm/s · Lub: ${data.sensor_means.lubrication_level.toFixed(2)}`,
          cls: "",
        },
      ];

      $("overview-kpis").innerHTML = kpis
        .map(
          (k) => `
        <div class="kpi-card">
          <div class="kpi-label">${escapeHtml(k.label)}</div>
          <div class="kpi-value ${k.cls}">${escapeHtml(k.value)}</div>
          <div class="kpi-detail">${escapeHtml(k.detail)}</div>
        </div>`
        )
        .join("");

      Plotly.newPlot(
        "chart-overview-health",
        [
          {
            type: "bar",
            x: ["Nominal (<15%)", "Elevated (15–35%)", "Critical (≥35%)"],
            y: [
              data.health_tiers.nominal,
              data.health_tiers.elevated,
              data.health_tiers.critical,
            ],
            marker: { color: ["#10b981", "#f59e0b", "#ef4444"] },
            text: [
              data.health_tiers.nominal.toLocaleString(),
              data.health_tiers.elevated.toLocaleString(),
              data.health_tiers.critical.toLocaleString(),
            ],
            textposition: "auto",
          },
        ],
        {
          ...PLOTLY_DARK_LAYOUT,
          yaxis: { ...PLOTLY_DARK_LAYOUT.yaxis, title: "Machines" },
        },
        { responsive: true, displayModeBar: false }
      );

      const st = data.analysis_status;
      $("overview-status-table").innerHTML = `
        <div class="table-wrap">
          <table>
            <tbody>
              <tr><th>Dataset Loaded</th><td class="mono">${escapeHtml(st.loaded_at || "—")}</td></tr>
              <tr><th>Last Causal Discovery</th><td class="mono">${escapeHtml(st.last_discovery_at || "Not run yet")}</td></tr>
              <tr><th>Last Intervention Sim</th><td class="mono">${escapeHtml(st.last_intervention_at || "Not run yet")}</td></tr>
              <tr><th>Last Counterfactual</th><td class="mono">${escapeHtml(st.last_counterfactual_at || "Not run yet")}</td></tr>
              <tr><th>Mean Operating Pressure</th><td class="mono">${data.sensor_means.operating_pressure.toFixed(2)} bar</td></tr>
              <tr><th>Mean Maintenance Quality</th><td class="mono">${data.sensor_means.maintenance_quality.toFixed(3)}</td></tr>
              <tr><th>Mean Machine Age</th><td class="mono">${data.sensor_means.machine_age.toFixed(2)} years</td></tr>
            </tbody>
          </table>
        </div>`;

      $("overview-alert-count").textContent = `${state.highRiskAlerts.length} top alerts`;
      $("overview-alerts-body").innerHTML = state.highRiskAlerts
        .map(
          (a) => `
        <tr>
          <td class="mono">#${a.row_index}</td>
          <td class="mono">${fmtPct(a.estimated_failure_prob, 1)}</td>
          <td class="mono">${a.observed_failure === 1 ? '<span class="badge danger">FAILED</span>' : '<span class="badge">0</span>'}</td>
          <td><span class="badge ${a.risk_tier === "critical" ? "danger" : a.risk_tier === "elevated" ? "estimated" : "success"}">${escapeHtml(a.risk_tier)}</span></td>
          <td class="mono">${escapeHtml(a.primary_driver)}</td>
          <td class="mono">${a.temperature.toFixed(1)}</td>
          <td class="mono">${a.vibration.toFixed(2)}</td>
          <td class="mono">${a.lubrication_level.toFixed(2)}</td>
          <td class="mono">${a.operating_pressure.toFixed(2)}</td>
          <td class="wrap">${escapeHtml(a.active_thresholds.join("; ") || "None")}</td>
          <td>
            <button class="btn small" data-diag-row="${a.row_index}" type="button">Diagnose</button>
            <button class="btn small" data-cf-row="${a.row_index}" type="button">Counterfactual</button>
          </td>
        </tr>`
        )
        .join("");
    } catch {
      // Error already surfaced
    }
  }

  // --- B. Data Analysis ---
  async function generateDataset(nSamples, seed, failureIntercept) {
    const res = await apiFetch(
      "/api/data/generate",
      {
        method: "POST",
        body: JSON.stringify({
          n_samples: Number(nSamples),
          seed: Number(seed),
          failure_intercept: Number(failureIntercept),
        }),
      },
      `Generating & validating ${Number(nSamples).toLocaleString()} industrial observations…`
    );
    await refreshHealth();
    state.previewOffset = 0;
    renderPreview(res.preview);
    const fb = $("data-validation-feedback");
    fb.className = "banner info";
    fb.textContent = `Validated synthetic dataset: ${res.summary.n_samples.toLocaleString()} rows, failure rate ${fmtPct(res.summary.failure_rate, 2)}.`;
    fb.classList.remove("hidden");
    return res;
  }

  async function uploadCsv() {
    const fileInput = $("csv-file-input");
    const file = fileInput.files && fileInput.files[0];
    if (!file) {
      showError("Select a CSV file before clicking Upload & Validate CSV.");
      return;
    }
    const csvText = await file.text();
    const fb = $("data-validation-feedback");
    try {
      const res = await apiFetch(
        "/api/data/upload",
        {
          method: "POST",
          body: JSON.stringify({ csv_content: csvText, filename: file.name }),
        },
        `Validating CSV '${file.name}'…`
      );
      await refreshHealth();
      state.previewOffset = 0;
      renderPreview(res.preview);
      fb.className = "banner info";
      fb.textContent = `CSV '${file.name}' passed all schema checks (${res.summary.n_samples.toLocaleString()} rows, failure rate ${fmtPct(res.summary.failure_rate, 2)}).`;
      fb.classList.remove("hidden");
    } catch (err) {
      fb.className = "banner error";
      fb.textContent = err.message;
      fb.classList.remove("hidden");
    }
  }

  async function exportCsv() {
    if (!state.hasDataset) {
      showError("Load or generate a dataset before exporting CSV.");
      return;
    }
    try {
      const resp = await fetch(`${API_BASE}/api/data/export`);
      if (!resp.ok) throw new Error(`Export failed (HTTP ${resp.status})`);
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "causaltwin_dataset.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      showError(err.message || "Failed to export CSV.");
    }
  }

  async function loadPreview() {
    const onlyFail = $("preview-only-failures").checked;
    try {
      const res = await apiFetch(
        `/api/data/preview?offset=${state.previewOffset}&limit=${state.previewLimit}&only_failures=${onlyFail}`,
        {},
        "Loading dataset preview…"
      );
      renderPreview(res);
    } catch {
      // surfaced
    }
  }

  function renderPreview(preview) {
    state.previewTotal = preview.total_rows;
    if (!preview.rows || preview.rows.length === 0) {
      $("data-preview-empty").classList.remove("hidden");
      $("data-preview-table-wrap").classList.add("hidden");
      $("preview-page-info").textContent = "0 / 0";
      return;
    }
    $("data-preview-empty").classList.add("hidden");
    $("data-preview-table-wrap").classList.remove("hidden");

    const start = preview.offset + 1;
    const end = Math.min(preview.offset + preview.rows.length, preview.total_rows);
    $("preview-page-info").textContent = `${start}–${end} / ${preview.total_rows.toLocaleString()}`;
    $("preview-prev-btn").disabled = preview.offset <= 0;
    $("preview-next-btn").disabled = end >= preview.total_rows;

    $("data-preview-body").innerHTML = preview.rows
      .map(
        (r) => `
      <tr>
        <td class="mono">#${r.row_index}</td>
        <td class="mono">${r.temperature.toFixed(2)}</td>
        <td class="mono">${r.vibration.toFixed(2)}</td>
        <td class="mono">${r.lubrication_level.toFixed(3)}</td>
        <td class="mono">${r.operating_pressure.toFixed(2)}</td>
        <td class="mono">${r.maintenance_quality.toFixed(3)}</td>
        <td class="mono">${r.machine_age.toFixed(2)}</td>
        <td class="mono">${r.failure === 1 ? '<span class="badge danger">1</span>' : "0"}</td>
        <td class="mono">${fmtPct(r.estimated_risk_prob, 1)}</td>
      </tr>`
      )
      .join("");
  }

  // --- C. Causal Graph ---
  async function ensureReferenceGraph() {
    try {
      const ref = await apiFetch("/api/graph/reference", {}, "Loading reference causal DAG…");
      state.referenceGraph = ref;
      populateNodeSelect(ref.nodes, ref.explanations);
      if (state.graphMode === "reference") {
        renderReferenceGraph(ref);
      } else if (state.discoveryResult) {
        renderEstimatedGraph(state.discoveryResult);
      }
    } catch {
      // surfaced
    }
  }

  function populateNodeSelect(nodes, explanations) {
    const sel = $("graph-node-select");
    const prev = sel.value;
    sel.innerHTML = nodes
      .map((n) => `<option value="${escapeHtml(n)}">${escapeHtml(n)}</option>`)
      .join("");
    if (prev && nodes.includes(prev)) sel.value = prev;
    updateNodeExplanation();
  }

  function updateNodeExplanation() {
    const node = $("graph-node-select").value;
    if (state.referenceGraph && state.referenceGraph.explanations[node]) {
      $("graph-node-explanation").textContent = state.referenceGraph.explanations[node];
    }
  }

  function renderReferenceGraph(ref) {
    $("graph-provenance-banner").className = "banner info";
    $("graph-provenance-banner").innerHTML =
      `<strong>Provenance: reference</strong> — Documented synthetic industrial ground-truth DAG (${ref.nodes.length} variables, ${ref.edges.length} directed edges).` +
      (ref.consistency
        ? ` Active dataset empirical consistency: ${ref.consistency.consistent_edges}/${ref.consistency.total_edges} edges sign-consistent.`
        : "");

    plotCausalGraph({
      nodes: ref.nodes,
      directedEdges: ref.edges.map((e) => ({
        source: e.source,
        target: e.target,
        color: e.polarity === "+" ? "#38bdf8" : "#10b981",
        label: `${e.source} → ${e.target} (${e.polarity})${e.is_nonlinear ? " [nonlinear]" : ""}: ${e.mechanism}`,
      })),
      undirectedEdges: [],
    });

    $("graph-detail-title").textContent = "Reference Directed Edges (16)";
    $("graph-detail-content").innerHTML = `
      <div class="table-wrap">
        <table>
          <thead><tr><th>Source → Target</th><th>Polarity</th><th>Nonlinear</th><th>Physical Mechanism</th></tr></thead>
          <tbody>
            ${ref.edges
              .map(
                (e) => `
              <tr>
                <td class="mono">${escapeHtml(e.source)} → ${escapeHtml(e.target)}</td>
                <td class="mono">${escapeHtml(e.polarity)}</td>
                <td class="mono">${e.is_nonlinear ? "Yes" : "No"}</td>
                <td class="wrap">${escapeHtml(e.mechanism)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;
  }

  async function runDiscovery() {
    const alpha = Number($("disc-alpha").value);
    const testName = $("disc-test").value;
    const usePhysicalTiers = Boolean($("disc-use-tiers").checked);
    try {
      const res = await apiFetch(
        "/api/graph/discover",
        {
          method: "POST",
          body: JSON.stringify({
            alpha,
            test_name: testName,
            use_physical_tiers: usePhysicalTiers,
          }),
        },
        `Running PC-Stable causal discovery (${testName}, α=${alpha}${usePhysicalTiers ? ", physical tiers" : ""})…`
      );
      state.discoveryResult = res;
      await refreshHealth();
      renderEstimatedGraph(res);
    } catch {
      // surfaced
    }
  }

  function renderEstimatedGraph(res) {
    $("graph-provenance-banner").className = "banner warning";
    $("graph-provenance-banner").innerHTML =
      `<strong>Provenance: estimated (CPDAG)</strong> — Discovered strictly from observational data via ${escapeHtml(res.metadata.algorithm)} (${escapeHtml(res.metadata.independence_test)}, α=${res.metadata.alpha}, n=${res.metadata.sample_size.toLocaleString()}). Dashed amber lines indicate unoriented/uncertain edges whose direction is not identifiable from observational data alone.`;

    plotCausalGraph({
      nodes: res.variables,
      directedEdges: res.directed_edges.map((e) => ({
        source: e.source,
        target: e.target,
        color: e.uncertain ? "#f59e0b" : "#38bdf8",
        label: `${e.source} → ${e.target} (max p=${e.max_p_value.toExponential(2)})${e.uncertain ? " [borderline]" : ""}`,
      })),
      undirectedEdges: res.undirected_edges.map((e) => ({
        source: e.source,
        target: e.target,
        color: e.conflicted ? "#ef4444" : "#f59e0b",
        label: `${e.source} — ${e.target} (${e.conflicted ? "orientation conflict" : "direction unidentifiable"})`,
      })),
    });

    const ev = res.evaluation_against_reference;
    $("graph-detail-title").textContent = "Post-Hoc Evaluation vs. Reference DAG";
    $("graph-detail-content").innerHTML = `
      <div class="kpi-grid" style="margin-bottom:12px;">
        <div class="kpi-card"><div class="kpi-label">Skeleton Precision</div><div class="kpi-value info">${(ev.skeleton_precision * 100).toFixed(1)}%</div></div>
        <div class="kpi-card"><div class="kpi-label">Skeleton Recall</div><div class="kpi-value">${(ev.skeleton_recall * 100).toFixed(1)}%</div></div>
        <div class="kpi-card"><div class="kpi-label">Skeleton F1</div><div class="kpi-value">${(ev.skeleton_f1 * 100).toFixed(1)}%</div></div>
        <div class="kpi-card"><div class="kpi-label">Orientation Accuracy</div><div class="kpi-value">${ev.orientation_accuracy !== null ? (ev.orientation_accuracy * 100).toFixed(1) + "%" : "N/A"}</div></div>
      </div>
      <div class="table-wrap">
        <table>
          <tbody>
            <tr><th>Directed Edges</th><td class="mono">${res.directed_edges.length}</td></tr>
            <tr><th>Undirected / Unoriented Edges</th><td class="mono">${res.undirected_edges.length}</td></tr>
            <tr><th>Uncertain / Conflicted Edges</th><td class="mono">${res.uncertain_edges.length} uncertain · ${res.conflicted_edges.length} conflicted</td></tr>
            <tr><th>False Positive Skeleton Edges</th><td class="mono wrap">${ev.false_positive_edges.length ? ev.false_positive_edges.map((e) => e.join("—")).join(", ") : "None"}</td></tr>
            <tr><th>Missed Reference Edges</th><td class="mono wrap">${ev.missed_edges.length ? ev.missed_edges.map((e) => e.join("—")).join(", ") : "None"}</td></tr>
          </tbody>
        </table>
      </div>`;
  }

  function plotCausalGraph({ nodes, directedEdges, undirectedEdges }) {
    const traces = [];
    const annotations = [];

    // Undirected edges (dashed)
    undirectedEdges.forEach((e) => {
      const p1 = NODE_POSITIONS[e.source];
      const p2 = NODE_POSITIONS[e.target];
      if (!p1 || !p2) return;
      traces.push({
        type: "scatter",
        mode: "lines",
        x: [p1[0], p2[0]],
        y: [p1[1], p2[1]],
        line: { color: e.color, width: 2.5, dash: "dash" },
        hoverinfo: "text",
        text: [e.label, e.label],
        showlegend: false,
      });
    });

    // Directed edges (lines + arrowheads via annotations)
    directedEdges.forEach((e) => {
      const p1 = NODE_POSITIONS[e.source];
      const p2 = NODE_POSITIONS[e.target];
      if (!p1 || !p2) return;
      const dx = p2[0] - p1[0];
      const dy = p2[1] - p1[1];
      const dist = Math.hypot(dx, dy) || 1;
      const padStart = 0.18;
      const padEnd = 0.24;
      const x0 = p1[0] + (dx / dist) * padStart;
      const y0 = p1[1] + (dy / dist) * padStart;
      const x1 = p2[0] - (dx / dist) * padEnd;
      const y1 = p2[1] - (dy / dist) * padEnd;

      traces.push({
        type: "scatter",
        mode: "lines",
        x: [x0, (x0 + x1) / 2, x1],
        y: [y0, (y0 + y1) / 2, y1],
        line: { color: e.color, width: 2.0 },
        hoverinfo: "text",
        text: [e.label, e.label, e.label],
        showlegend: false,
      });

      annotations.push({
        ax: x0,
        ay: y0,
        axref: "x",
        ayref: "y",
        x: x1,
        y: y1,
        xref: "x",
        yref: "y",
        showarrow: true,
        arrowhead: 3,
        arrowsize: 1.1,
        arrowwidth: 1.8,
        arrowcolor: e.color,
      });
    });

    // Nodes
    const nodeColors = nodes.map((n) => {
      if (n === "failure") return "#ef4444";
      if (["machine_age", "maintenance_quality", "operating_pressure"].includes(n)) return "#38bdf8";
      return "#10b981";
    });

    traces.push({
      type: "scatter",
      mode: "markers+text",
      x: nodes.map((n) => (NODE_POSITIONS[n] ? NODE_POSITIONS[n][0] : 0)),
      y: nodes.map((n) => (NODE_POSITIONS[n] ? NODE_POSITIONS[n][1] : 0)),
      text: nodes.map((n) => n.replace("_", "<br>")),
      textposition: "top center",
      textfont: { color: "#e6edf5", size: 12 },
      marker: {
        size: 26,
        color: nodeColors,
        line: { color: "#0b0f14", width: 2 },
      },
      hoverinfo: "text",
      hovertext: nodes.map((n) => `Variable: ${n}`),
      showlegend: false,
    });

    Plotly.newPlot(
      "chart-causal-graph",
      traces,
      {
        ...PLOTLY_DARK_LAYOUT,
        margin: { l: 20, r: 20, t: 24, b: 24 },
        xaxis: { visible: false, range: [-0.6, 5.3] },
        yaxis: { visible: false, range: [-0.5, 2.75] },
        annotations,
        hovermode: "closest",
      },
      { responsive: true, displayModeBar: false }
    );
  }

  // --- D. Failure Diagnosis ---
  async function loadDiagnosis() {
    if (!state.hasDataset) {
      $("diagnosis-empty").classList.remove("hidden");
      $("diagnosis-content").classList.add("hidden");
      return;
    }
    try {
      const data = await apiFetch("/api/diagnosis", {}, "Computing observational & causal failure drivers…");
      $("diagnosis-empty").classList.add("hidden");
      $("diagnosis-content").classList.remove("hidden");
      $("diagnosis-methodology-banner").textContent = data.methodology_note;
      state.highRiskAlerts = data.high_risk_alerts || [];

      const vars = data.drivers.map((d) => d.variable);
      Plotly.newPlot(
        "chart-diagnosis-drivers",
        [
          {
            type: "bar",
            name: "Spearman r (Marginal Obs.)",
            x: vars,
            y: data.drivers.map((d) => d.spearman_corr_with_failure),
            marker: { color: "#6e8199" },
          },
          {
            type: "bar",
            name: "Partial r (Conditional Obs.)",
            x: vars,
            y: data.drivers.map((d) => d.partial_corr_with_failure),
            marker: { color: "#38bdf8" },
          },
        ],
        {
          ...PLOTLY_DARK_LAYOUT,
          barmode: "group",
          yaxis: { ...PLOTLY_DARK_LAYOUT.yaxis, title: "Correlation with Failure" },
          legend: { orientation: "h", y: 1.12 },
        },
        { responsive: true, displayModeBar: false }
      );

      $("diagnosis-drivers-body").innerHTML = data.drivers
        .map(
          (d) => `
        <tr>
          <td class="mono">${escapeHtml(d.variable)}</td>
          <td class="mono">${d.spearman_corr_with_failure.toFixed(4)} (p=${d.spearman_p_value.toExponential(1)})</td>
          <td class="mono">${d.partial_corr_with_failure.toFixed(4)} (p=${d.partial_p_value.toExponential(1)})</td>
          <td><span class="badge ${d.is_direct_causal_parent ? "reference" : "estimated"}">${escapeHtml(d.causal_role)}</span></td>
          <td class="mono">${escapeHtml(d.expected_polarity)}</td>
          <td class="wrap">${escapeHtml(d.mechanism_summary)}</td>
        </tr>`
        )
        .join("");

      const defaultRow = state.highRiskAlerts.length ? state.highRiskAlerts[0].row_index : 0;
      $("diag-row-index").value = defaultRow;
      await diagnoseMachineRow(defaultRow);
    } catch {
      // surfaced
    }
  }

  async function diagnoseMachineRow(rowIdx) {
    try {
      const diag = await apiFetch(
        `/api/diagnosis/machine/${Number(rowIdx)}`,
        {},
        `Diagnosing machine #${rowIdx}…`
      );
      $("machine-diag-summary").innerHTML = `
        <div class="banner ${diag.risk_tier === "critical" ? "error" : diag.risk_tier === "elevated" ? "warning" : "info"}">
          <strong>Machine #${diag.row_index}</strong> · Est. P(F=1): <strong>${fmtPct(diag.estimated_failure_prob, 1)}</strong>
          · Observed F: <strong>${diag.observed_failure}</strong> · Tier: <strong>${escapeHtml(diag.risk_tier)}</strong><br/>
          ${escapeHtml(diag.explanation)}<br/>
          <span style="opacity:0.85;">${escapeHtml(diag.uncertainty_note)}</span>
        </div>`;

      const entries = Object.entries(diag.logit_contributions);
      Plotly.newPlot(
        "chart-machine-diag",
        [
          {
            type: "bar",
            x: entries.map(([k]) => k),
            y: entries.map(([, v]) => v),
            marker: {
              color: entries.map(([, v]) => (v >= 0 ? "#ef4444" : "#10b981")),
            },
          },
        ],
        {
          ...PLOTLY_DARK_LAYOUT,
          margin: { l: 55, r: 16, t: 16, b: 44 },
          yaxis: { ...PLOTLY_DARK_LAYOUT.yaxis, title: "Log-Odds Contribution" },
        },
        { responsive: true, displayModeBar: false }
      );
    } catch {
      // surfaced
    }
  }

  // --- E. Intervention Simulator ---
  function buildInterventionLevers(schema) {
    const container = $("intervention-levers");
    const cols = schema.columns.filter((c) => c.intervenable);
    container.innerHTML = cols
      .map((c, idx) => {
        const defVal = DEFAULT_LEVER_TARGETS[c.name] ?? (c.min_value + c.max_value) / 2;
        const step = c.max_value <= 1.0 ? 0.01 : 0.1;
        const checked = idx === 0 ? "checked" : "";
        return `
        <div class="lever-row">
          <div class="lever-header">
            <label>
              <input type="checkbox" class="lever-check" data-var="${escapeHtml(c.name)}" ${checked} />
              <span>${escapeHtml(c.name)}</span>
            </label>
            <span class="lever-range">[${c.min_value}, ${c.max_value}] ${escapeHtml(c.unit)}</span>
          </div>
          <div class="lever-inputs">
            <input type="range" class="lever-slider" data-var="${escapeHtml(c.name)}"
              min="${c.min_value}" max="${c.max_value}" step="${step}" value="${defVal}" />
            <input type="number" class="lever-number" data-var="${escapeHtml(c.name)}"
              min="${c.min_value}" max="${c.max_value}" step="${step}" value="${defVal}" />
          </div>
        </div>`;
      })
      .join("");

    container.querySelectorAll(".lever-slider").forEach((slider) => {
      slider.addEventListener("input", () => {
        const v = slider.dataset.var;
        container.querySelector(`.lever-number[data-var="${v}"]`).value = slider.value;
        container.querySelector(`.lever-check[data-var="${v}"]`).checked = true;
      });
    });
    container.querySelectorAll(".lever-number").forEach((num) => {
      num.addEventListener("input", () => {
        const v = num.dataset.var;
        container.querySelector(`.lever-slider[data-var="${v}"]`).value = num.value;
        container.querySelector(`.lever-check[data-var="${v}"]`).checked = true;
      });
    });
  }

  function collectInterventions() {
    const map = {};
    document.querySelectorAll(".lever-check:checked").forEach((chk) => {
      const v = chk.dataset.var;
      const val = Number(document.querySelector(`.lever-number[data-var="${v}"]`).value);
      map[v] = val;
    });
    return map;
  }

  async function runIntervention() {
    const interventions = collectInterventions();
    if (Object.keys(interventions).length === 0) {
      showError("Enable at least one intervention variable before simulating.");
      return;
    }
    try {
      const res = await apiFetch(
        "/api/interventions/simulate",
        {
          method: "POST",
          body: JSON.stringify({
            interventions,
            n_samples: Number($("int-samples").value),
            n_bootstrap: Number($("int-bootstrap").value),
            seed: Number($("int-seed").value),
            scenario_name:
              "do(" +
              Object.entries(interventions)
                .map(([k, v]) => `${k}=${v}`)
                .join(", ") +
              ")",
          }),
        },
        "Simulating Pearl do(X = x) intervention with paired bootstrap CIs…"
      );
      await refreshHealth();
      renderInterventionResult(res);
    } catch {
      // surfaced
    }
  }

  function renderInterventionResult(res) {
    $("intervention-empty").classList.add("hidden");
    $("intervention-results").classList.remove("hidden");

    const kpis = [
      {
        label: "Baseline Failure Prob",
        value: fmtPct(res.baseline_failure_prob, 2),
        detail: `95% CI: [${fmtPct(res.baseline_ci.lower, 2)}, ${fmtPct(res.baseline_ci.upper, 2)}]`,
        cls: "",
      },
      {
        label: "Interventional P(F=1 | do)",
        value: fmtPct(res.interventional_failure_prob, 2),
        detail: `95% CI: [${fmtPct(res.interventional_ci.lower, 2)}, ${fmtPct(res.interventional_ci.upper, 2)}]`,
        cls: res.ate < 0 ? "good" : "bad",
      },
      {
        label: "Absolute Risk Diff (ATE)",
        value: `${res.ate >= 0 ? "+" : ""}${fmtPct(res.ate, 2)}`,
        detail: `95% CI: [${fmtPct(res.ate_ci.lower, 2)}, ${fmtPct(res.ate_ci.upper, 2)}]`,
        cls: res.ate < 0 ? "good" : "bad",
      },
      {
        label: "Relative Risk Reduction",
        value: `${res.risk_reduction_pct.toFixed(1)}%`,
        detail: `95% CI: [${res.risk_reduction_ci.lower.toFixed(1)}%, ${res.risk_reduction_ci.upper.toFixed(1)}%]`,
        cls: res.risk_reduction_pct > 0 ? "good" : "bad",
      },
    ];

    $("intervention-kpis").innerHTML = kpis
      .map(
        (k) => `
      <div class="kpi-card">
        <div class="kpi-label">${escapeHtml(k.label)}</div>
        <div class="kpi-value ${k.cls}">${escapeHtml(k.value)}</div>
        <div class="kpi-detail">${escapeHtml(k.detail)}</div>
      </div>`
      )
      .join("");

    const contrastEl = $("intervention-obs-contrast");
    if (res.observational_contrast) {
      const oc = res.observational_contrast;
      contrastEl.innerHTML = `<strong>Observational vs. Interventional Contrast:</strong> Observational filtering P(F=1 | |${escapeHtml(oc.variable)} − ${oc.target_value}| ≤ ${oc.tolerance}) = <strong>${fmtPct(oc.observational_failure_rate, 2)}</strong> (n=${oc.matching_rows}) vs. Interventional P(F=1 | do(${escapeHtml(oc.variable)}=${oc.target_value})) = <strong>${fmtPct(res.interventional_failure_prob, 2)}</strong>. ${escapeHtml(oc.note)}`;
      contrastEl.classList.remove("hidden");
    } else {
      contrastEl.classList.add("hidden");
    }

    Plotly.newPlot(
      "chart-intervention-prob",
      [
        {
          type: "bar",
          x: ["Baseline (Natural SCM)", res.scenario_name],
          y: [res.baseline_failure_prob * 100, res.interventional_failure_prob * 100],
          error_y: {
            type: "data",
            symmetric: false,
            array: [
              (res.baseline_ci.upper - res.baseline_failure_prob) * 100,
              (res.interventional_ci.upper - res.interventional_failure_prob) * 100,
            ],
            arrayminus: [
              (res.baseline_failure_prob - res.baseline_ci.lower) * 100,
              (res.interventional_failure_prob - res.interventional_ci.lower) * 100,
            ],
            color: "#e6edf5",
          },
          marker: { color: ["#6e8199", res.ate < 0 ? "#10b981" : "#ef4444"] },
        },
      ],
      {
        ...PLOTLY_DARK_LAYOUT,
        yaxis: { ...PLOTLY_DARK_LAYOUT.yaxis, title: "Failure Probability (%)" },
      },
      { responsive: true, displayModeBar: false }
    );

    const shifts = Object.entries(res.downstream_mean_shifts);
    $("intervention-propagation").innerHTML = `
      <div class="table-wrap" style="margin-bottom:10px;">
        <table>
          <thead><tr><th>Downstream Variable</th><th>Mean Shift (do − baseline)</th></tr></thead>
          <tbody>
            ${shifts
              .map(
                ([k, v]) => `<tr><td class="mono">${escapeHtml(k)}</td><td class="mono">${v >= 0 ? "+" : ""}${v.toFixed(4)}</td></tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
      <div class="panel-note">
        <strong>Unaffected variables:</strong> ${escapeHtml(res.unaffected_variables.join(", ") || "None")}
        (max |diff| = <span class="mono">${res.unaffected_max_abs_diff}</span> — exact graph-surgery invariance).
      </div>`;
  }

  async function runScenarioComparison() {
    try {
      const res = await apiFetch(
        "/api/interventions/compare",
        {
          method: "POST",
          body: JSON.stringify({
            n_samples: Number($("int-samples").value),
            n_bootstrap: Number($("int-bootstrap").value),
            seed: Number($("int-seed").value),
          }),
        },
        "Comparing standard intervention scenarios on shared exogenous draws…"
      );
      await refreshHealth();
      $("intervention-comparison-panel").classList.remove("hidden");

      Plotly.newPlot(
        "chart-intervention-compare",
        [
          {
            type: "bar",
            orientation: "h",
            y: res.effects.map((e) => e.scenario_name),
            x: res.effects.map((e) => e.risk_reduction_pct),
            error_x: {
              type: "data",
              symmetric: false,
              array: res.effects.map((e) => e.risk_reduction_ci.upper - e.risk_reduction_pct),
              arrayminus: res.effects.map((e) => e.risk_reduction_pct - e.risk_reduction_ci.lower),
              color: "#e6edf5",
            },
            marker: { color: "#38bdf8" },
          },
        ],
        {
          ...PLOTLY_DARK_LAYOUT,
          margin: { l: 240, r: 24, t: 20, b: 44 },
          xaxis: { ...PLOTLY_DARK_LAYOUT.xaxis, title: "Relative Risk Reduction (%)" },
          yaxis: { ...PLOTLY_DARK_LAYOUT.yaxis, autorange: "reversed" },
        },
        { responsive: true, displayModeBar: false }
      );

      $("intervention-compare-body").innerHTML = res.effects
        .map(
          (e) => `
        <tr>
          <td>${escapeHtml(e.scenario_name)}</td>
          <td class="mono">${escapeHtml(Object.entries(e.interventions).map(([k, v]) => `${k}=${v}`).join(", "))}</td>
          <td class="mono">${fmtPct(e.baseline_failure_prob, 2)}</td>
          <td class="mono">${fmtPct(e.interventional_failure_prob, 2)}</td>
          <td class="mono">${fmtPct(e.ate, 2)} [${fmtPct(e.ate_ci.lower, 2)}, ${fmtPct(e.ate_ci.upper, 2)}]</td>
          <td class="mono">${e.risk_reduction_pct.toFixed(1)}% [${e.risk_reduction_ci.lower.toFixed(1)}%, ${e.risk_reduction_ci.upper.toFixed(1)}%]</td>
        </tr>`
        )
        .join("");
    } catch {
      // surfaced
    }
  }

  // --- F. Counterfactual Analysis ---
  function buildCounterfactualControls(schema) {
    const container = $("cf-levers");
    const cols = schema.columns.filter((c) => c.intervenable);
    container.innerHTML = cols
      .map((c) => {
        const defVal = DEFAULT_LEVER_TARGETS[c.name] ?? (c.min_value + c.max_value) / 2;
        const step = c.max_value <= 1.0 ? 0.01 : 0.1;
        const checked = c.name === "lubrication_level" ? "checked" : "";
        return `
        <div class="lever-row">
          <div class="lever-header">
            <label>
              <input type="checkbox" class="cf-lever-check" data-var="${escapeHtml(c.name)}" ${checked} />
              <span>${escapeHtml(c.name)}</span>
            </label>
            <span class="lever-range">[${c.min_value}, ${c.max_value}] ${escapeHtml(c.unit)}</span>
          </div>
          <div class="lever-inputs">
            <input type="range" class="cf-lever-slider" data-var="${escapeHtml(c.name)}"
              min="${c.min_value}" max="${c.max_value}" step="${step}" value="${defVal}" />
            <input type="number" class="cf-lever-number" data-var="${escapeHtml(c.name)}"
              min="${c.min_value}" max="${c.max_value}" step="${step}" value="${defVal}" />
          </div>
        </div>`;
      })
      .join("");

    container.querySelectorAll(".cf-lever-slider").forEach((slider) => {
      slider.addEventListener("input", () => {
        const v = slider.dataset.var;
        container.querySelector(`.cf-lever-number[data-var="${v}"]`).value = slider.value;
        container.querySelector(`.cf-lever-check[data-var="${v}"]`).checked = true;
      });
    });
    container.querySelectorAll(".cf-lever-number").forEach((num) => {
      num.addEventListener("input", () => {
        const v = num.dataset.var;
        container.querySelector(`.cf-lever-slider[data-var="${v}"]`).value = num.value;
        container.querySelector(`.cf-lever-check[data-var="${v}"]`).checked = true;
      });
    });
  }

  function collectCounterfactualInterventions() {
    const map = {};
    document.querySelectorAll(".cf-lever-check:checked").forEach((chk) => {
      const v = chk.dataset.var;
      const val = Number(document.querySelector(`.cf-lever-number[data-var="${v}"]`).value);
      map[v] = val;
    });
    return map;
  }

  function syncCounterfactualState() {
    $("cf-workspace").classList.remove("hidden");
    $("cf-empty-dataset").classList.toggle("hidden", state.hasDataset);
  }

  async function pickFailedMachine() {
    if (!state.hasDataset) {
      showError("Load or generate a dataset first, or select one of the 3 live industrial scenarios above.");
      return;
    }
    try {
      const res = await apiFetch("/api/data/preview?offset=0&limit=1&only_failures=true");
      if (res.rows && res.rows.length > 0) {
        $("cf-row-index").value = res.rows[0].row_index;
        $("cf-demo-select").value = "";
      } else if (state.highRiskAlerts.length > 0) {
        $("cf-row-index").value = state.highRiskAlerts[0].row_index;
        $("cf-demo-select").value = "";
      }
    } catch {
      // surfaced
    }
  }

  async function runDemoCounterfactual() {
    const idxStr = $("cf-demo-select").value;
    if (idxStr === "") {
      showError("Select Scenario 1, 2, or 3 from the dropdown first.");
      return;
    }
    const idx = Number(idxStr);
    try {
      const demoRes = await apiFetch("/api/demos?n_samples=1000&seed=42", {}, "Loading live industrial scenario…");
      const scenario = demoRes.scenarios[idx];
      if (!scenario) throw new Error("Selected demo scenario not found.");

      // Sync UI levers to scenario's counterfactual intervention
      document.querySelectorAll(".cf-lever-check").forEach((chk) => {
        const v = chk.dataset.var;
        if (Object.prototype.hasOwnProperty.call(scenario.counterfactual.interventions, v)) {
          chk.checked = true;
          const val = scenario.counterfactual.interventions[v];
          document.querySelector(`.cf-lever-number[data-var="${v}"]`).value = val;
          document.querySelector(`.cf-lever-slider[data-var="${v}"]`).value = val;
        } else {
          chk.checked = false;
        }
      });

      const cf = await apiFetch(
        "/api/counterfactual",
        {
          method: "POST",
          body: JSON.stringify({
            observation: scenario.initial_condition,
            interventions: scenario.counterfactual.interventions,
            n_mc_samples: Number($("cf-mc-samples").value),
            seed: 42,
          }),
        },
        `Running Pearl 3-step counterfactual for ${scenario.title}…`
      );
      cf.scenario_label = scenario.title;
      await refreshHealth();
      renderCounterfactual(cf);
    } catch {
      // surfaced
    }
  }

  async function runCounterfactualQuery() {
    const interventions = collectCounterfactualInterventions();
    if (Object.keys(interventions).length === 0) {
      showError("Enable at least one hypothetical intervention variable before running counterfactual analysis.");
      return;
    }
    const rowIndex = Number($("cf-row-index").value);
    const nMc = Number($("cf-mc-samples").value);

    try {
      const cf = await apiFetch(
        "/api/counterfactual",
        {
          method: "POST",
          body: JSON.stringify({
            row_index: rowIndex,
            interventions,
            n_mc_samples: nMc,
            seed: 42,
          }),
        },
        `Running Pearl 3-step counterfactual on machine #${rowIndex}…`
      );
      await refreshHealth();
      renderCounterfactual(cf);
    } catch {
      // surfaced
    }
  }

  function renderCounterfactual(cf) {
    $("cf-result-empty").classList.add("hidden");
    $("cf-results").classList.remove("hidden");

    const targetLabel = cf.scenario_label
      ? cf.scenario_label
      : `Machine #${cf.row_index}`;

    const kpis = [
      {
        label: "Factual Observed Outcome",
        value: cf.factual_failure === 1 ? "FAILED (1)" : "NORMAL (0)",
        detail: `${targetLabel} · Structural P(F=1): ${fmtPct(cf.factual_structural_prob, 1)}`,
        cls: cf.factual_failure === 1 ? "bad" : "good",
      },
      {
        label: "Counterfactual P(F=1 | ev, do)",
        value: fmtPct(cf.counterfactual_failure_prob, 2),
        detail: `95% MC CI: [${fmtPct(cf.counterfactual_prob_ci_lower, 2)}, ${fmtPct(cf.counterfactual_prob_ci_upper, 2)}]`,
        cls: cf.counterfactual_failure_prob < cf.factual_failure ? "good" : "info",
      },
      {
        label: "Outcome Shift (CF − Factual)",
        value: `${cf.probability_change >= 0 ? "+" : ""}${fmtPct(cf.probability_change, 2)}`,
        detail: `Posterior MC draws: ${cf.n_mc_samples.toLocaleString()}`,
        cls: cf.probability_change < 0 ? "good" : "warn",
      },
    ];

    $("cf-kpis").innerHTML = kpis
      .map(
        (k) => `
      <div class="kpi-card">
        <div class="kpi-label">${escapeHtml(k.label)}</div>
        <div class="kpi-value ${k.cls}">${escapeHtml(k.value)}</div>
        <div class="kpi-detail">${escapeHtml(k.detail)}</div>
      </div>`
      )
      .join("");

    const warn = $("cf-censoring-warning");
    if (cf.abducted_noise.boundary_censored_variables.length > 0) {
      warn.textContent = `Boundary censoring detected on: ${cf.abducted_noise.boundary_censored_variables.join(", ")}. Exact exogenous noise inversion is only partially identifiable at physical clipping boundaries.`;
      warn.classList.remove("hidden");
    } else {
      warn.classList.add("hidden");
    }

    Plotly.newPlot(
      "chart-cf-prob",
      [
        {
          type: "bar",
          x: ["Factual Observed", "Factual Structural P(F=1)", "Counterfactual P(F=1 | ev, do)"],
          y: [
            cf.factual_failure * 100,
            cf.factual_structural_prob * 100,
            cf.counterfactual_failure_prob * 100,
          ],
          error_y: {
            type: "data",
            symmetric: false,
            array: [0, 0, (cf.counterfactual_prob_ci_upper - cf.counterfactual_failure_prob) * 100],
            arrayminus: [0, 0, (cf.counterfactual_failure_prob - cf.counterfactual_prob_ci_lower) * 100],
            color: "#e6edf5",
          },
          marker: { color: ["#ef4444", "#6e8199", "#38bdf8"] },
        },
      ],
      {
        ...PLOTLY_DARK_LAYOUT,
        yaxis: { ...PLOTLY_DARK_LAYOUT.yaxis, title: "Failure Probability (%)", range: [0, 105] },
      },
      { responsive: true, displayModeBar: false }
    );

    const sensors = [
      "machine_age",
      "maintenance_quality",
      "operating_pressure",
      "lubrication_level",
      "vibration",
      "temperature",
    ];
    const intervenedKeys = new Set(Object.keys(cf.interventions));
    const downstreamSet = new Set(cf.affected_downstream);

    $("cf-sensors-body").innerHTML = sensors
      .map((col) => {
        const delta = cf.sensor_deltas[col];
        const tag = intervenedKeys.has(col)
          ? '<span class="badge reference">Intervened</span>'
          : downstreamSet.has(col)
          ? '<span class="badge estimated">Downstream</span>'
          : '<span class="badge">Unchanged</span>';
        return `
        <tr>
          <td class="mono">${escapeHtml(col)}</td>
          <td class="mono">${fmtNum(cf.factual[col], 3)}</td>
          <td class="mono">${fmtNum(cf.counterfactual[col], 3)}</td>
          <td class="mono">${delta >= 0 ? "+" : ""}${fmtNum(delta, 3)}</td>
          <td>${tag}</td>
        </tr>`;
      })
      .join("");

    const n = cf.abducted_noise;
    $("cf-assumptions-box").innerHTML = `
      <p class="panel-note">
        <strong>Abducted continuous noise:</strong>
        <span class="mono">ε_L = ${n.lub_noise.toFixed(4)}</span> ·
        <span class="mono">ε_V = ${n.vib_noise.toFixed(4)}</span> ·
        <span class="mono">ε_T = ${n.temp_noise.toFixed(4)}</span> ·
        Posterior evidence likelihood: <span class="mono">${n.posterior_acceptance_rate.toFixed(4)}</span>
      </p>
      <div class="grid-2" style="margin-bottom:0;">
        <div>
          <strong style="font-size:12px;">Assumptions</strong>
          <ul class="list-clean">${cf.assumptions.map((a) => `<li>${escapeHtml(a)}</li>`).join("")}</ul>
        </div>
        <div>
          <strong style="font-size:12px;">Limitations &amp; Uncertainty</strong>
          <ul class="list-clean">${cf.limitations.map((l) => `<li>${escapeHtml(l)}</li>`).join("")}</ul>
        </div>
      </div>`;
  }

  // --- G. Recommendations ---
  async function loadRecommendations() {
    try {
      const res = await apiFetch(
        "/api/recommendations",
        {
          method: "POST",
          body: JSON.stringify({
            n_samples: Number($("rec-samples").value),
            seed: 42,
            n_bootstrap: 300,
          }),
        },
        "Evaluating and ranking supported interventions via reference SCM…"
      );

      $("rec-caveat").textContent = res.caveat;
      $("rec-caveat").classList.remove("hidden");
      $("rec-empty").classList.add("hidden");
      $("rec-content").classList.remove("hidden");

      const recs = res.recommendations;
      Plotly.newPlot(
        "chart-recommendations",
        [
          {
            type: "bar",
            orientation: "h",
            y: recs.map((r) => `#${r.rank} ${r.scenario_name}`),
            x: recs.map((r) => r.risk_reduction_pct),
            error_x: {
              type: "data",
              symmetric: false,
              array: recs.map((r) => r.rr_ci_upper - r.risk_reduction_pct),
              arrayminus: recs.map((r) => r.risk_reduction_pct - r.rr_ci_lower),
              color: "#e6edf5",
            },
            marker: { color: "#10b981" },
          },
        ],
        {
          ...PLOTLY_DARK_LAYOUT,
          margin: { l: 270, r: 24, t: 20, b: 44 },
          xaxis: { ...PLOTLY_DARK_LAYOUT.xaxis, title: "Estimated Relative Risk Reduction (%)" },
          yaxis: { ...PLOTLY_DARK_LAYOUT.yaxis, autorange: "reversed" },
        },
        { responsive: true, displayModeBar: false }
      );

      $("rec-table-body").innerHTML = recs
        .map(
          (r) => `
        <tr>
          <td class="mono">#${r.rank}</td>
          <td><strong>${escapeHtml(r.scenario_name)}</strong></td>
          <td class="mono">${escapeHtml(Object.entries(r.interventions).map(([k, v]) => `${k}=${v}`).join(", "))}</td>
          <td class="mono">${r.risk_reduction_pct.toFixed(1)}% [${r.rr_ci_lower.toFixed(1)}%, ${r.rr_ci_upper.toFixed(1)}%]</td>
          <td class="mono">${fmtPct(r.ate, 2)} [${fmtPct(r.ate_ci_lower, 2)}, ${fmtPct(r.ate_ci_upper, 2)}]</td>
          <td class="wrap">${escapeHtml(r.rationale)}</td>
          <td class="wrap">${escapeHtml(r.operational_limitation)}</td>
        </tr>`
        )
        .join("");
    } catch {
      // surfaced
    }
  }

  // --- Event Wiring ---
  function bindEvents() {
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchSection(btn.dataset.section));
    });
    document.querySelectorAll("[data-jump]").forEach((btn) => {
      btn.addEventListener("click", () => switchSection(btn.dataset.jump));
    });

    $("refresh-health-btn").addEventListener("click", () => {
      refreshHealth().then(() => {
        if (state.activeSection === "overview") loadOverview();
      });
    });

    $("quick-generate-btn").addEventListener("click", async () => {
      await generateDataset(5000, 42, -1.65);
      await loadOverview();
    });

    $("generate-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      await generateDataset(
        $("gen-samples").value,
        $("gen-seed").value,
        $("gen-intercept").value
      );
    });

    $("upload-csv-btn").addEventListener("click", uploadCsv);
    $("export-csv-btn").addEventListener("click", exportCsv);
    $("preview-only-failures").addEventListener("change", () => {
      state.previewOffset = 0;
      loadPreview();
    });
    $("preview-prev-btn").addEventListener("click", () => {
      state.previewOffset = Math.max(0, state.previewOffset - state.previewLimit);
      loadPreview();
    });
    $("preview-next-btn").addEventListener("click", () => {
      if (state.previewOffset + state.previewLimit < state.previewTotal) {
        state.previewOffset += state.previewLimit;
        loadPreview();
      }
    });

    $("graph-mode-ref").addEventListener("click", () => {
      state.graphMode = "reference";
      $("graph-mode-ref").classList.add("primary");
      $("graph-mode-est").classList.remove("primary");
      $("discovery-controls").classList.add("hidden");
      if (state.referenceGraph) renderReferenceGraph(state.referenceGraph);
    });
    $("graph-mode-est").addEventListener("click", () => {
      state.graphMode = "estimated";
      $("graph-mode-est").classList.add("primary");
      $("graph-mode-ref").classList.remove("primary");
      $("discovery-controls").classList.remove("hidden");
      if (state.discoveryResult) {
        renderEstimatedGraph(state.discoveryResult);
      } else if (state.hasDataset) {
        runDiscovery();
      } else {
        showError("Load or generate a dataset before running observational causal discovery.");
      }
    });
    $("run-discovery-btn").addEventListener("click", runDiscovery);
    $("graph-node-select").addEventListener("change", updateNodeExplanation);

    $("run-machine-diag-btn").addEventListener("click", () => {
      diagnoseMachineRow($("diag-row-index").value);
    });

    $("run-intervention-btn").addEventListener("click", runIntervention);
    $("run-compare-btn").addEventListener("click", runScenarioComparison);

    $("cf-run-demo-btn").addEventListener("click", runDemoCounterfactual);
    $("cf-pick-failed-btn").addEventListener("click", pickFailedMachine);
    $("run-cf-btn").addEventListener("click", runCounterfactualQuery);

    $("run-rec-btn").addEventListener("click", loadRecommendations);

    // Delegated quick-actions from Overview high-risk table
    document.body.addEventListener("click", (e) => {
      const diagBtn = e.target.closest("[data-diag-row]");
      if (diagBtn) {
        const idx = Number(diagBtn.dataset.diagRow);
        switchSection("diagnosis");
        setTimeout(() => {
          $("diag-row-index").value = idx;
          diagnoseMachineRow(idx);
        }, 250);
      }
      const cfBtn = e.target.closest("[data-cf-row]");
      if (cfBtn) {
        const idx = Number(cfBtn.dataset.cfRow);
        switchSection("counterfactual");
        $("cf-row-index").value = idx;
      }
    });
  }

  async function init() {
    bindEvents();
    const health = await refreshHealth();
    if (health) {
      await loadSchema();
      await loadOverview();
    }
  }

  window.addEventListener("DOMContentLoaded", init);
})();
