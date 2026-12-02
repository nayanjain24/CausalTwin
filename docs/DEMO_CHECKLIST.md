# CausalTwin — Live Demo Checklist & Recovery Playbook

**Release Candidate:** `v1.0.0-rc1`  
**Target Duration:** 5 minutes  
**Dashboard URL:** `http://127.0.0.1:8000/`

---

## 1. Exact Startup Commands

Run from the repository root (`CausalTwin/`):

```bash
# Activate virtual environment (optional if calling .venv/bin directly)
source .venv/bin/activate

# Start FastAPI backend + static dashboard host on port 8000
.venv/bin/uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
```

Pre-flight check (confirm HTTP 200 before judges arrive):
```bash
curl -s http://127.0.0.1:8000/api/health
```
Expected response:
```json
{"status":"ok","service":"CausalTwin API","version":"0.1.0","has_dataset":false,"dataset_rows":0,...}
```

---

## 2. Five-Minute Demo Sequence & Actual Expected Outputs

| Time | Step & Action | Actual Expected Output |
| :---: | :--- | :--- |
| **0:00 – 0:40** | **Overview (A):** Confirm sidebar shows green **API Online** pill and empty-state prompt. | Clean empty state (`Dataset: None`) proving zero hardcoded metrics. |
| **0:40 – 1:15** | Click **Generate Default Fleet (5,000 machines)** (default `seed = 42`, `failure_intercept = -1.65`). | Populates KPIs: `5,000` machines, failure rate `~6.94%` (`~347` failures), health tier bar chart, and top 10 high-risk alerts. |
| **1:15 – 2:00** | **Causal Graph (C):** View **Reference Ground-Truth DAG** (`provenance=reference`, 16 edges), inspect `maintenance_quality`, then click **Estimated CPDAG (PC-Stable)** (`spearman_fisher_z`, `α = 0.01`). | Reference shows `maintenance_quality` has 0 direct edges to `failure`. PC-Stable runs in ~15–160 ms, displays `provenance=estimated`, dashed undirected/uncertain edges, and post-hoc precision (`~1.00`) & recall (`~0.50–0.69`). |
| **2:00 – 2:45** | **Failure Diagnosis (D):** Review side-by-side observational Spearman/partial correlations vs. causal roles; click **Diagnose Machine** on a top high-risk row. | Shows explicit methodology caveat, bar chart of marginal vs. partial correlations, and per-machine structural log-odds decomposition with active physical threshold flags (`T > 95 °C`, `V > 5.5 mm/s`, `P > 8.5 bar`, `L < 0.35`). |
| **2:45 – 3:40** | **Intervention Simulator (E):** Keep `temperature = 65.0` enabled (or select `lubrication_level = 0.90`), click **Simulate Intervention**, then click **Compare Standard Scenarios**. | Displays baseline `~6.94%` vs. `do(T=65°C)` `~1.16%`, ATE `~-5.78%` with 95% CI, RR `~83.3%`, `unaffected_max_abs_diff = 0.0`, observational conditioning contrast banner, and 6-scenario ranked CI chart. |
| **3:40 – 4:30** | **Counterfactual Analysis (F):** Click **Pick High-Risk / Failed Machine**, select `lubrication_level = 0.90`, click **Run Counterfactual Analysis**. | Displays factual outcome `FAILED (1)` vs. counterfactual `P(F=1 | ev, do)` with 95% MC CI, downstream drops in `vibration` & `temperature`, `0.0` change in upstream roots, abducted noise ($\hat{\varepsilon}_L, \hat{\varepsilon}_V, \hat{\varepsilon}_T$), and assumptions/limitations. |
| **4:30 – 5:00** | **Recommendations (G):** Click **Compute Ranked Recommendations**. | Displays 6 ranked interventions (`Combined Maintenance + Pressure Control` top at `~88.8%` RR for `n=5k`) with paired 95% CIs, effectiveness rationale, and explicit operational limitation caveat banner. |

---

## 3. Recovery Playbook (If API or Dashboard Fails)

### Case A: Port `8000` Already in Use
```bash
.venv/bin/uvicorn backend.api.app:app --host 127.0.0.1 --port 8010
# Open http://127.0.0.1:8010/
```
*(The dashboard automatically targets `window.location.origin` when served by FastAPI on any port.)*

### Case B: Browser Shows "API Offline"
1. Confirm `uvicorn` is running in the terminal and did not exit.
2. Click **Refresh Status** in the top-right corner of the dashboard.
3. If serving `dashboard/` separately (`python3 -m http.server 3000 --directory dashboard`), verify FastAPI is running on `127.0.0.1:8000`.

### Case C: Venue Wi-Fi Blocks Plotly.js CDN (`cdn.plot.ly`)
- All tables, KPIs, and JSON API responses continue to work; switch to the **CLI live demo fallback** to show identical real-time computations:
```bash
# Run all 3 live industrial failure scenarios (diagnosis + interventions + counterfactuals)
.venv/bin/python -m backend.experiments.demos

# Run the complete benchmark suite (discovery, CI coverage, counterfactuals, prediction, timings)
.venv/bin/python -m backend.experiments.benchmarks

# Run the full 64-test verification suite
.venv/bin/pytest -v
```
