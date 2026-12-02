# CausalTwin — Comprehensive Technical Verification & Completion Audit

**Project:** CausalTwin — *AI That Discovers Why a System Is Failing* (`SpectoV SNH'26 — AI Track / SNH-AI-01`)  
**Repository:** `https://github.com/nayanjain24/CausalTwin`  
**Audited Commit:** `89b9947a07982e167fb3d3feb0e55f5787720a2e` (`main`; release tag `v1.0.0-rc1` at `52a0d3c`)  
**Audit Date:** 2026-12-02  
**Audit Mode:** Strictly READ-ONLY verification & defect discovery (no code modifications, dependency installs, or Git operations performed; preserves and expands prior audit pass)

---

## 1. Executive Summary

CausalTwin is an integrated industrial causal failure analysis system implementing synthetic telemetry generation, schema validation, reference DAG modeling, observational PC-Stable causal discovery (with optional Meek background-knowledge tier constraints), reference-SCM `do(X = x)` interventions, paired percentile bootstrap confidence intervals, unit-level Pearl 3-step counterfactual reasoning, failure diagnosis, ranked intervention recommendations, a 16-endpoint FastAPI REST service, a 7-view dark industrial Plotly dashboard, and reproducible benchmark/demo harnesses.

Fresh execution during this audit confirmed:
- **65 / 65 automated tests passing** in `.venv` (`1.63s`, 0 failed, 0 skipped, 0 errors) and **65 / 65 passing** in an isolated clean Python 3.12 virtual environment installed strictly from `requirements.txt` (`19.62s`).
- Live execution of all 3 demonstration scenarios (`backend.experiments.demos`) and the full benchmark suite (`backend.experiments.benchmarks`) with zero warnings.
- **0 P0 (Critical)** defects, **1 P1 (High)** defect (`D-01`: unguarded `Plotly.newPlot` calls break table/card rendering if CDN fails), **4 P2 (Medium)** defects, and **5 P3 (Low)** defects.
- **Live Chrome visual/console verification was NOT PERFORMED** because Chrome remote debugging (`DevToolsActivePort`) is unavailable on this host; all frontend visual/console items are explicitly marked **NOT VERIFIED**.

**Overall Verdict:** **`TECHNICALLY READY — WITH DISCLOSED LIMITATIONS`** *(validated strictly on synthetic industrial SCM data; not production-ready).*

---

## 2. Repository Architecture

- **Python & Dependencies:** Python `3.12.16` (`.venv`), `numpy 2.5.5`, `pandas 3.1.2`, `scipy 1.18.1`, `networkx 3.7`, `matplotlib 3.11.2`, `fastapi 0.165.0`, `uvicorn 0.55.0`, `pydantic 2.14.4`, `pytest 9.2.0` (plus `python-pptx 1.0.2` in local `.venv` for offline slide generation, not required by runtime).
- **Backend Layers:**
  - `backend/data/` — Schema (`schema.py`) and SCM-backed synthetic generator (`generator.py`).
  - `backend/causal/` — DAG engine (`graph.py`), validation & screening (`validation.py`), Fisher-Z independence tests (`independence.py`), PC-Stable discovery (`discovery.py`), `IndustrialSCM` & `do()` (`intervention.py`), ATE & bootstrap CIs (`effects.py`), Pearl 3-step counterfactuals (`counterfactual.py`), and diagnosis/recommendations (`diagnosis.py`).
  - `backend/api/` — FastAPI app (`app.py`, 16 REST routes + static mount of `dashboard/`) and Pydantic v2 models (`schemas.py`).
  - `backend/experiments/` — Reproducible benchmarks (`benchmarks.py`) and 3 live industrial scenarios (`demos.py`) with PEP 562 lazy `__init__.py`.
- **Dashboard (`dashboard/`):** Zero-build vanilla HTML5/CSS3/ES6 JS SPA (`index.html`, `styles.css`, `app.js`) using Plotly.js (`2.35.2`) from CDN.
- **Tests (`tests/`):** 7 pytest modules (`65` tests total), including an in-process ASGI HTTP harness (`tests/test_api_and_dashboard.py`) requiring no external `httpx` dependency.
- **Docs & Submission:** 15 Markdown documents in `docs/`, `README.md`, and `submission/CausalTwin_Presentation.pptx` (`317 KB`, 10 slides, 3 embedded charts).
- **Dead Code / Unused Dependencies / Duplicates Found:**
  - Unused imports: `FileResponse` in `backend/api/app.py:20`; `estimate_intervention_effect` in `tests/test_integration_e2e.py:22`; `pd` and `InterventionError` in `tests/test_robustness_and_benchmarks.py:6,15`.
  - Unused runtime dependency: `matplotlib` in `requirements.txt` / `pyproject.toml` is never imported in `backend/` (only verified in `tests/test_environment.py`).
  - Duplicated logic: deterministic SCM mean/logit equations in `backend/causal/counterfactual.py` (`_compute_lub_mean`, `_compute_vib_mean`, `_compute_temp_mean`, `compute_structural_failure_logit`) duplicate `IndustrialSCM.simulate()` in `backend/causal/intervention.py`; `_sigmoid` is defined in both `generator.py` and `intervention.py`.

---

## 3. Feature-to-File Mapping

| # | Feature | Primary Source File(s) | Verification Status |
| :---: | :--- | :--- | :--- |
| 1 | Synthetic industrial data generation | `backend/data/generator.py` | **Verified working** |
| 2 | Data schema & validation | `backend/data/schema.py` | **Verified working** |
| 3 | CSV upload & export | `backend/api/app.py` (`upload_csv`, `export_data_csv`) | **Verified working** *(size/error hardening needed — D-03)* |
| 4 | Reference causal graph (7 nodes, 16 edges) | `backend/causal/graph.py` | **Verified working** |
| 5 | Observational screening & DAG validation | `backend/causal/validation.py` | **Verified working** |
| 6 | Conditional independence tests (Fisher-Z) | `backend/causal/independence.py` | **Verified working** |
| 7 | Observational PC-Stable + Meek R1–R3 | `backend/causal/discovery.py` | **Verified working** |
| 8 | Optional Meek physical tier constraints | `backend/causal/discovery.py` (`INDUSTRIAL_PHYSICAL_TIERS`) | **Verified working** |
| 9 | Reference SCM & `do(X = x)` graph surgery | `backend/causal/intervention.py` | **Verified working** |
| 10 | ATE, RR% & paired bootstrap 95% CIs | `backend/causal/effects.py` | **Verified working** |
| 11 | Unit-level Pearl 3-step counterfactuals | `backend/causal/counterfactual.py` | **Verified working** *(equation duplication — D-04)* |
| 12 | Failure diagnosis & ranked recommendations | `backend/causal/diagnosis.py` | **Verified working** |
| 13 | FastAPI REST backend (16 routes) | `backend/api/app.py`, `schemas.py` | **Verified working** *(CORS/state caveats — D-02, D-05)* |
| 14 | Reproducible benchmarks & 3 live demos | `backend/experiments/benchmarks.py`, `demos.py` | **Verified working** |
| 15 | Interactive dark industrial dashboard (7 views) | `dashboard/index.html`, `styles.css`, `app.js` | **Static wiring verified; visual/browser execution NOT VERIFIED** *(D-01)* |
| 16 | Persistent multi-user DB / offline Plotly vendor | *(None)* | **Not implemented** |

---

## 4. Scientific Implementation Verification

### Epistemic Classification

| Claim / Property | Classification | Evidence |
| :--- | :--- | :--- |
| `do(X=x)` removes incoming edges & preserves upstream invariance (`max diff = 0.0`) | **Mathematically verified** | `IndustrialSCM.simulate()` + `build_mutilated_graph()`, `test_do_operator_replaces_equation_and_preserves_upstream` |
| Counterfactual identity (`do(L = L_obs)`) recovers exact continuous sensors (`0.0` err) & factual outcome (`100%`) | **Mathematically verified** | Analytical residual inversion + truncated-uniform posterior in `run_counterfactual()`, verified across 30 machines |
| Observational conditioning $P(F=1 \mid T \approx 65^\circ\text{C})$ differs from $P(F=1 \mid \text{do}(T=65^\circ\text{C}))$ | **Empirically demonstrated (synthetic)** | `0.91%` observational vs. `1.39%` interventional (`n = 10,000, seed = 42`) |
| PC-Stable recovers `F1 = 0.815` (10k) and `0.867–0.897` (50k); tier constraints raise orientation accuracy `0.625 → 0.900` | **Synthetic benchmark result** | Fresh execution of `backend.experiments.benchmarks` and tier comparison |
| Paired bootstrap 95% CI coverage averages `92.67%` (`139/150` trials) | **Synthetic benchmark result** | Fresh execution of `benchmark_intervention_and_ci_coverage()` |
| Causal Markov, Faithfulness, Causal Sufficiency (no hidden confounders), static cross-sectional snapshots | **Assumptions** | Documented in `DiscoveryMetadata`, `InterventionEffect`, and `docs/KNOWN_LIMITATIONS.md` |
| Generalization to live industrial plant telemetry or physical actuator compliance | **Unverified claim (explicitly disclaimed)** | No real plant telemetry tested; explicitly disclaimed in docs and UI |

### Subsystem Audit
- **Data Generation:** 7 variables (`temperature`, `vibration`, `lubrication_level`, `operating_pressure`, `maintenance_quality`, `machine_age`, `failure`), `np.random.default_rng(seed)` reproducible, nonlinear structural equations with Bernoulli sigmoid failure, delegates directly to `IndustrialSCM`.
- **Causal Discovery:** Order-independent PC-Stable with level-frozen adjacency lists, Spearman/Pearson Fisher-Z with `cond > 1e12` `pinv` fallback, Meek R1–R3, explicit `undirected_edges`/`uncertain_edges`/`conflicted_edges`, zero access to reference DAG. Optional `INDUSTRIAL_PHYSICAL_TIERS` enforces coarse tiering (`roots:0 -> sensors:1 -> failure:2`) while preserving identical skeleton edges (`11` edges at 10k) and raising orientation accuracy from `0.625` to `0.900`.
- **SCM & Interventions:** Replaces equations with constant setpoints, cuts incoming edges, propagates strictly forward in topological order using common random numbers (`ExogenousState`), enforces physical range bounds, rejects `machine_age`/`failure`/invalid targets.
- **Causal Effects & Bootstrap:** Computes ATE, relative risk reduction %, and paired percentile bootstrap CIs from actual resamples (`n_bootstrap` replicates) with deterministic seed offset `seed + 10_007`.
- **Counterfactuals:** Full `Abduction -> Action -> Prediction` with analytical continuous noise inversion, Bayesian importance-weighted $\varepsilon_F$ + exact conditional truncated uniform $U_F$, boundary-censoring detection, and 400-replicate bootstrap MC CIs.
- **Diagnosis & Recommendations:** Separates observational Spearman/partial correlations from reference-DAG roles; recommendations computed live via `compare_interventions()` with explicit operational caveats.

---

## 5. Backend Endpoint Audit

All **16** application endpoints in `backend/api/app.py` (plus FastAPI docs & static mount `/`):

| Method | Route | Purpose | Request Schema | Response Shape | Validation / Errors | Test Coverage | Execution Result |
| :---: | :--- | :--- | :--- | :--- | :--- | :---: | :---: |
| `GET` | `/api/health` | Status & timestamps | None | JSON status dict | 200 | Tested | **PASS (200)** |
| `GET` | `/api/schema` | 7-col schema & bounds | None | `columns`, `intervenable_variables` | 200 | Tested | **PASS (200)** |
| `GET` | `/api/overview` | KPIs, health tiers, alerts | None | Empty-state or summary JSON | 200 | Tested | **PASS (200)** |
| `POST` | `/api/data/generate` | Generate synthetic fleet | `GenerateDatasetRequest` | `status`, `summary`, `preview` | 400 / 422 | Tested | **PASS (200)** |
| `POST` | `/api/data/upload` | Parse & validate CSV | `UploadCsvRequest` | `status`, `summary`, `preview` | 400 / 422 *(D-03)* | Tested | **PASS (200/400)** |
| `GET` | `/api/data/preview` | Paginated rows | `offset`, `limit`, `only_failures` | `total_rows`, `rows` | 400 (no data) / 422 | Tested | **PASS (200/400)** |
| `GET` | `/api/data/export` | Download CSV | None | `text/csv` attachment | 400 (no data) | Tested | **PASS (200)** |
| `GET` | `/api/demos` | Live 3 demo scenarios | `n_samples`, `seed` | `count`, `scenarios` | 422 | Tested | **PASS (200)** |
| `GET` | `/api/graph/reference` | Reference DAG | None | Nodes, 16 edges, explanations | 200 | Tested | **PASS (200)** |
| `POST` | `/api/graph/discover` | PC-Stable CPDAG | `DiscoveryRequest` | Directed/undirected/eval JSON | 400 / 422 | Tested | **PASS (200/400)** |
| `GET` | `/api/diagnosis` | Driver evidence & alerts | `top_k` | `drivers`, `high_risk_alerts` | 400 (no data) | Tested | **PASS (200/400)** |
| `GET` | `/api/diagnosis/machine/{row_index}` | Unit risk decomposition | Path `int` | `logit_contributions`, `explanation` | 400 / 404 | Tested | **PASS (200/400/404)** |
| `POST` | `/api/interventions/simulate` | Single/multi `do(X=x)` | `InterventionRequest` | ATE, RR%, CIs, obs. contrast | 400 / 422 | Tested | **PASS (200/400)** |
| `POST` | `/api/interventions/compare` | Multi-scenario ranking | `CompareInterventionsRequest` | `baseline_failure_prob`, `effects` | 400 / 422 | Tested | **PASS (200/400)** |
| `POST` | `/api/counterfactual` | Unit-level Pearl CF | `CounterfactualRequest` | Factual vs CF, noise, CIs | 400 / 404 / 422 | Tested | **PASS (200/400)** |
| `POST` | `/api/recommendations` | Ranked interventions | `RecommendationsRequest` | `caveat`, `recommendations` | 400 / 422 | Tested | **PASS (200)** |

---

## 6. Dashboard Workflow Audit (20-Item Checklist)

*Important: Live Chrome browser rendering was **NOT VERIFIED** because Chrome remote debugging (`DevToolsActivePort`) is unavailable on this host. Items 1–16 & 19 were audited statically (`86/86` JS DOM IDs verified against `103` HTML IDs in `dashboard/index.html`, HTTP `200` confirmed for `/`, `/styles.css`, `/app.js`).*

| # | Workflow / Check | Status | Notes |
| :---: | :--- | :--- | :--- |
| 1 | Application startup | **Static/HTTP verified; visual NOT VERIFIED** | Static mount `/` returns 200; `DOMContentLoaded` calls `refreshHealth()` → `loadSchema()` → `loadOverview()` |
| 2 | Dataset generation | **API & JS wiring verified; browser NOT VERIFIED** | `#quick-generate-btn` & `#generate-form` call `POST /api/data/generate` |
| 3 | CSV upload | **API & JS wiring verified; browser NOT VERIFIED** | `#csv-file-input` + `#upload-csv-btn` read text and call `POST /api/data/upload` |
| 4 | Dataset preview | **API & JS wiring verified; browser NOT VERIFIED** | Paginated prev/next + `#preview-only-failures` wired to `GET /api/data/preview` |
| 5 | CSV export | **API & JS wiring verified; browser NOT VERIFIED** | `#export-csv-btn` fetches `GET /api/data/export` and triggers Blob download |
| 6 | Causal graph visualization | **NOT VERIFIED (Visual)** | Calls `Plotly.newPlot("chart-causal-graph", ...)` — subject to D-01 if CDN fails |
| 7 | Discovery workflow | **API & JS wiring verified; browser NOT VERIFIED** | `#run-discovery-btn` calls `POST /api/graph/discover` |
| 8 | Tier-constrained discovery | **API & JS wiring verified; browser NOT VERIFIED** | `#disc-use-tiers` passes `use_physical_tiers` boolean |
| 9 | Diagnosis | **API & JS wiring verified; browser NOT VERIFIED** | Loads `GET /api/diagnosis` and `GET /api/diagnosis/machine/{id}` |
| 10 | Single-lever intervention | **API & JS wiring verified; browser NOT VERIFIED** | Sliders & number inputs synced; calls `POST /api/interventions/simulate` |
| 11 | Multi-lever intervention | **API & JS wiring verified; browser NOT VERIFIED** | Checkboxes collect multiple levers into `interventions` map |
| 12 | Counterfactual analysis | **API & JS wiring verified; browser NOT VERIFIED** | Multi-lever `#cf-levers` + `#cf-row-index` call `POST /api/counterfactual` |
| 13 | Live demo workflow | **API & JS wiring verified; browser NOT VERIFIED** | `#cf-demo-select` + `#cf-run-demo-btn` call `GET /api/demos` then `POST /api/counterfactual` |
| 14 | Recommendations | **API & JS wiring verified; browser NOT VERIFIED** | `#run-rec-btn` calls `POST /api/recommendations` |
| 15 | Error and empty states | **Code verified; visual NOT VERIFIED** | `#global-error` banner + per-section `.empty-state` containers present |
| 16 | Loading behavior | **Code verified; visual NOT VERIFIED** | `#global-loading` toggled in `apiFetch()` `finally` block |
| 17 | Responsive layout | **NOT VERIFIED (Visual)** | `@media (max-width: 980px)` rules exist in `styles.css`, not rendered in browser |
| 18 | Browser console errors | **NOT VERIFIED** | No live browser execution available on host |
| 19 | API integration | **Verified via ASGI** | All 16 endpoints return expected schemas and status codes |
| 20 | CDN & external dependency behavior | **DEFECTIVE (D-01 — P1)** | `Plotly.newPlot` called 8 times without `typeof Plotly` guard; CDN failure crashes JS renderers |

---

## 7. Actual Test Results

Freshly executed on 2026-12-02 (Apple M4 Pro, 14 cores, 48 GB RAM, macOS `27.2.1`, Python `3.12.16`, `pytest 9.2.0`):

- **Workspace `.venv` (`.venv/bin/python -m pytest -v`):** **65 collected, 65 passed, 0 failed, 0 skipped, 0 errors** in **`1.63s`**.
- **Isolated Fresh Venv (`/tmp/causaltwin_audit_venv`, `pip install -r requirements.txt`):** **65 collected, 65 passed, 0 failed, 0 skipped, 0 errors** in **`19.62s`**.
- **Test Configuration & Coverage Gaps Identified:**
  - `pyproject.toml` configures `testpaths = ["tests"]` and `pythonpath = ["."]`.
  - No skipped, xfailed, or mocked-out core tests exist.
  - **Missing tests:** (a) No automated Playwright/Selenium browser E2E test for `dashboard/app.js`; (b) No unit test for `POST /api/data/upload` oversized CSV rejection (since no limit exists yet); (c) No direct test verifying `counterfactual.py` mean functions match `IndustrialSCM.simulate()` across all variables if coefficients change.

---

## 8. Fresh Benchmark Results

Freshly executed via `.venv/bin/python -m backend.experiments.benchmarks` and `.venv/bin/python -m backend.experiments.demos` (zero warnings):

- **Causal Discovery (`seed = 42`, `alpha = 0.01`, `spearman_fisher_z`):**
  - `n = 10,000` (unconstrained): Precision `1.000`, Recall `0.6875`, F1 `0.8148`, Orientation Accuracy `0.625`, 3 reversed (`failure->machine_age`, `failure->vibration`, `temperature->vibration`), 3 undirected (`13.13 ms`).
  - `n = 10,000` (tier-constrained `INDUSTRIAL_PHYSICAL_TIERS`): Precision `1.000`, Recall `0.6875`, F1 `0.8148`, Orientation Accuracy **`0.900`**, 1 reversed (`temperature->vibration`), 1 undirected.
  - `n = 50,000` (unconstrained): Precision `0.9286`, Recall `0.8125`, F1 `0.8667`, Orientation Accuracy `0.8462` (`36.08 ms`).
- **Intervention 95% Bootstrap CI Coverage (30 trials × 5 levers, `n = 2,000`):** Mean **`92.67%`**.
- **Counterfactual Consistency (30 machines):** Identity sensor max error `0.0`, exact outcome rate `100%`, upstream max error `0.0`, beneficial delta `-0.4663`, adverse delta `+0.4807`.
- **Failure Prediction Calibration (`n = 10,000`, prevalence `6.76%`):** ROC-AUC `0.8574`, PR-AUC `0.3913`, Brier `0.0507`, Log-Loss `0.1834`, 10-bin ECE `0.0049`.
- **Performance Scaling (`1k` / `10k` / `50k`):** Generation `0.53 / 1.37 / 4.41 ms`; Discovery `5.26 / 13.22 / 35.49 ms`; Intervention+300 Bootstrap `3.08 / 11.54 / 49.46 ms`; Counterfactual (`n_mc = 2,000`) mean `3.25 ms`.
- **Live Demo Scenarios (`demos.py`):** S1 `risk=0.8408 → cf=0.047 [0.0385, 0.0565]`; S2 `risk=0.7189 → cf=0.048 [0.0385, 0.058]`; S3 `risk=0.9188 → cf=0.007 [0.0035, 0.0105]`.

---

## 9. Security & Reliability Findings

- **Secrets / Credentials / Private Data:** None detected across all tracked files (`git ls-files` clean).
- **Path Traversal / Debug Mode:** No user-controlled filesystem paths; `uvicorn` runs without debug traceback exposure by default.
- **Confirmed Risks / Defects:**
  - `allow_origins=["*"]` wildcard CORS (`backend/api/app.py:221`) — **D-02**.
  - Unbounded `csv_content` size and raw exception string in `POST /api/data/upload` (`backend/api/schemas.py:28`, `backend/api/app.py:345`) — **D-03**.
  - Single-process, unlocked, non-persistent in-memory `SessionState` (`backend/api/app.py:72-84`) — **D-05**.
  - External CDN dependency (`cdn.plot.ly`) without fallback guard (`dashboard/index.html:8`, `dashboard/app.js`) — **D-01**.
  - Historical `/Users/...` machine paths in `docs/MILESTONE_0_REPORT.md` (zero in runtime code) — **D-09**.

---

## 10. Scientific Limitations

1. **Synthetic-Only Validation:** All interventional, counterfactual, and risk-decomposition results operate on the documented synthetic `reference_scm`; generalization to real industrial telemetry is unverified.
2. **Causal Sufficiency:** Assumes no hidden confounders among the 7 modeled variables.
3. **Static Cross-Sectional Snapshots:** No time-lagged feedback loops (e.g., sustained heat accelerating future seal wear).
4. **Threshold-Only Rare Binary Recall:** Global rank Fisher-Z misses hinge-only edges into rare `failure` (`68.8%` recall at 10k).
5. **Structural Misspecification:** Bootstrap and MC CIs quantify finite-sample/stochastic uncertainty only, not structural equation error.
6. **Hard Intervention Realism:** Constant `do(X = x)` setpoints omit actuator lag, partial compliance, downtime, and cost.
7. **Boundary Censoring:** Clipped continuous sensors yield only partially identifiable abducted noise (flagged explicitly).

---

## 11. Defect Register

| ID | Priority | Description | Evidence | Affected Files & Functions | Reproduction Steps | Impact | Recommended Correction |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| **D-01** | **P1** | Unguarded `Plotly.newPlot(...)` calls crash dashboard section renderers if CDN is unreachable | 8 `Plotly.newPlot` calls in `app.js`; zero `typeof Plotly` checks | `dashboard/app.js` (`loadOverview`, `plotCausalGraph`, `loadDiagnosis`, `diagnoseMachineRow`, `renderInterventionResult`, `runScenarioComparison`, `renderCounterfactual`, `loadRecommendations`) | Block `cdn.plot.ly` in browser DevTools, open `/`, click **Generate Default Fleet** | Uncaught `ReferenceError: Plotly is not defined` aborts subsequent table/alert/explanation rendering | Add `safePlot()` checking `typeof Plotly !== "undefined"` with inline fallback notice; optionally vendor `plotly.min.js` locally |
| **D-02** | **P2** | Unrestricted CORS wildcard (`allow_origins=["*"]`) | `backend/api/app.py:221` | `backend/api/app.py` (`create_app`) | Send cross-origin `OPTIONS` / `POST` from any arbitrary origin | Any malicious webpage visited by the operator can issue requests to local API | Restrict `allow_origins` to explicit localhost origins (configurable via env var) |
| **D-03** | **P2** | Unbounded CSV upload payload & raw parser exception leakage | `schemas.py:28` has no `max_length`; `app.py:345` returns `f"Failed to parse CSV: {exc}"` | `backend/api/schemas.py` (`UploadCsvRequest`), `backend/api/app.py` (`upload_csv`) | `POST /api/data/upload` with a 50+ MB string or malformed CSV | Memory exhaustion DoS risk and internal pandas exception detail exposure | Enforce `max_length` (e.g., 10 MB) and return a sanitized error message |
| **D-04** | **P2** | Duplicated deterministic SCM mean & logit equations between `counterfactual.py` and `intervention.py` | `_compute_lub_mean`, `_compute_vib_mean`, `_compute_temp_mean`, `compute_structural_failure_logit` repeat `IndustrialSCM.simulate()` formulas | `backend/causal/counterfactual.py:55-97`, `backend/causal/intervention.py:242-298` | Modify a coefficient in `IndustrialSCM.simulate()` without editing `counterfactual.py` | Silent scientific divergence between interventions and counterfactuals on future edits | Extract shared vectorized structural mean/logit helpers used by both modules |
| **D-05** | **P2** | Unlocked, non-persistent in-memory `SessionState` | `backend/api/app.py:72-84` | `backend/api/app.py` (`SessionState`) | Restart server or run with `--workers 2` | Active dataset lost on restart; race/desync across multiple workers | Add `threading.Lock` and document `--workers 1`, or add persistent SQLite/file session storage |
| **D-06** | **P3** | Stale test (`64/64` vs `65/65`) and endpoint (`14` vs `16`) counts across docs | `grep` hits in `README.md` and 6 `docs/*.md` files | `README.md`, `docs/FINAL_PROJECT_REPORT.md`, `docs/ARCHITECTURE.md`, `docs/RELEASE_READINESS_REPORT.md`, `docs/JUDGE_QA.md`, `docs/TECHNICAL_DEFENCE.md`, `docs/INNOVATION_AND_DIFFERENTIATION.md` | Compare documented counts against `pytest --collect-only` (`65`) and `app.routes` (`16`) | Minor inconsistency during technical judging review | Update documented counts to `65/65` tests and `16` endpoints |
| **D-07** | **P3** | Unused imports in API and test files | AST static scan | `backend/api/app.py:20` (`FileResponse`), `tests/test_integration_e2e.py:22`, `tests/test_robustness_and_benchmarks.py:6,15` | Run AST import check or linter (`ruff`/`flake8`) | Minor code clutter | Remove unused imports |
| **D-08** | **P3** | Unused runtime dependency `matplotlib` in `requirements.txt` / `pyproject.toml` | Never imported in `backend/` | `requirements.txt:6`, `pyproject.toml:16` | `grep -rn "matplotlib" backend/` returns 0 hits | Larger install footprint in clean environments | Move `matplotlib` to optional dev/viz extras or document offline chart usage |
| **D-09** | **P3** | Historical local `/Users/...` paths in `docs/MILESTONE_0_REPORT.md` | Lines 5, 20, 56, 103, 105 | `docs/MILESTONE_0_REPORT.md` | `grep -rn "/Users/" docs/` | Minor machine-path exposure in historical log | Relativize/redact local username paths |
| **D-10** | **P3** | Minor `_sigmoid` helper duplication | Defined in both `generator.py:29` and `intervention.py:42` | `backend/data/generator.py`, `backend/causal/intervention.py` | Inspect both files | Trivial duplication | Share `_sigmoid` from `backend/data/schema.py` |

---

## 12. Unverified Features

1. **Live Browser Visual Rendering & Layout (`dashboard/`):** Not independently verified in Chrome/Safari because Chrome remote debugging (`DevToolsActivePort`) is unavailable on this host.
2. **Browser Console Errors & Interactive Plotly Tooltips/Hover:** Not verified in a live browser DOM.
3. **Responsive CSS Breakpoint (`<= 980px`):** Verified in CSS source only, not visually rendered.
4. **Generalization to Real Industrial Telemetry:** Outside current synthetic SCM scope.

---

## 13. Comparison Between Documentation Claims and Actual Implementation

| Documentation Claim | Actual Implementation | Alignment |
| :--- | :--- | :---: |
| "Single authoritative SCM implementation" (`INTEGRATION_AUDIT_REPORT.md`, `FINAL_PROJECT_REPORT.md`) | True for `generator.py` ↔ `intervention.py`, **but** `counterfactual.py` still duplicates deterministic mean/logit formulas (D-04) | **Partial** |
| "64/64 tests passing" (`README.md`, `FINAL_PROJECT_REPORT.md`, `RELEASE_READINESS_REPORT.md`, `JUDGE_QA.md`) | Actual fresh execution is **65 / 65 passing** (test #65 added in commit `89b9947`) | **Outdated (understates)** |
| "14 REST endpoints" (`README.md`, `ARCHITECTURE.md`, `RELEASE_READINESS_REPORT.md`) | Actual FastAPI app exposes **16 REST endpoints** (`/api/data/export` and `/api/demos` added in commit `89b9947`) | **Outdated (understates)** |
| "PC-Stable achieves `1.000` precision, `0.688` recall at `n = 10,000`; `92.7%` CI coverage; `ROC-AUC = 0.8574`" | Matches fresh benchmark execution identically (`1.000`, `0.6875`, `92.67%`, `0.8574`) | **Exact Match** |
| "Zero hardcoded dashboard metrics or mock results" | Confirmed: all 7 views fetch live JSON from `/api/*` | **Exact Match** |
| "Synthetic validation only; no live plant validation" | Consistently disclosed across all reports, API responses, and UI caveats | **Exact Match** |
| "`runpy` RuntimeWarning on CLI execution" (`RELEASE_READINESS_REPORT.md`) | Already resolved in commit `89b9947` via PEP 562 lazy `__getattr__` | **Outdated (already fixed)** |

---

## 14. Recommended Next Milestones

1. **Milestone A — Pre-Demo Hardening (Immediate):** Fix `D-01` (safe `Plotly` guard + optional vendored `plotly.min.js`), `D-02` (restrict CORS), `D-03` (CSV size limit & sanitized parse errors), `D-04` (unify SCM mean/logit helpers), and `D-06`/`D-07` (sync doc counts to `65/65` tests & `16` endpoints, remove unused imports), then perform a manual Chrome DevTools pass on `http://127.0.0.1:8000/`.
2. **Milestone B — Persistent & Temporal Causal Extension (Post-Hackathon):** Add SQLite/TimescaleDB session persistence, temporal/lagged causal discovery (PCMCI + kernel CI tests), and semi-parametric SCM fitting on real industrial telemetry.

---

## Final Verdict

**`TECHNICALLY READY — WITH DISCLOSED LIMITATIONS`**
