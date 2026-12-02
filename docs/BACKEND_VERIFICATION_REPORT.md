# CausalTwin — Backend Verification Report (Phase 1)

**Project:** CausalTwin (`SpectoV SNH'26 — SNH-AI-01`)  
**Repository:** `https://github.com/nayanjain24/CausalTwin`  
**Audited Commit:** `89b9947a07982e167fb3d3feb0e55f5787720a2e` (`main`)  
**Verification Date:** 2026-12-02  
**Mode:** Strictly read-only audit (no code modifications, no dependency changes, no Git operations)

---

## 1. Backend Architecture

- **Entry Point:** `backend/api/app.py` (`app = create_app()`), run via `.venv/bin/uvicorn backend.api.app:app --host 127.0.0.1 --port 8000`.
- **Execution Flow:**
  1. HTTP requests enter FastAPI routes in `backend/api/app.py`, validated by Pydantic v2 request schemas in `backend/api/schemas.py`.
  2. Active dataset state is held in `app.state.session` (`SessionState`, in-memory `pd.DataFrame` + timestamps).
  3. Data generation (`backend/data/generator.py`) delegates directly to `backend/causal/intervention.py` (`sample_exogenous_state`, `IndustrialSCM`) and validates via `backend/data/schema.py` (`validate_dataset`).
  4. Causal discovery (`backend/causal/discovery.py`) uses precomputed correlation matrices and Fisher-Z tests (`backend/causal/independence.py`) and returns `CausalDiscoveryResult` (`provenance="estimated"`).
  5. Interventions & effects (`backend/causal/intervention.py`, `effects.py`), Pearl 3-step counterfactuals (`counterfactual.py`), and diagnosis/recommendations (`diagnosis.py`) operate on the documented `IndustrialSCM` (`model_source="reference_scm"`).
  6. Static dashboard files (`dashboard/`) are mounted at `/` after all `/api/*` routes.
- **Import Health:** Verified acyclic across all package import orders (`import backend.causal`, `import backend.data`, `import backend.api`, `import backend.experiments`).

---

## 2. Module Inventory

| Package | File | Key Exports / Responsibilities |
| :--- | :--- | :--- |
| `backend/data` | `schema.py` | `DATASET_SCHEMA`, `REQUIRED_COLUMNS`, `SCHEMA_BY_NAME`, `validate_dataset`, shared defaults |
| `backend/data` | `generator.py` | `GeneratorConfig`, `generate_industrial_dataset` (delegates to `IndustrialSCM`) |
| `backend/causal` | `graph.py` | `CausalGraph`, `CausalEdge`, `build_reference_causal_graph`, cycle detection, topological order, explanations |
| `backend/causal` | `validation.py` | `validate_causal_graph`, `compare_to_reference_graph`, `assess_observational_structure`, `check_ground_truth_consistency` |
| `backend/causal` | `independence.py` | `prepare_correlation_matrix`, `fisher_z_test_from_corr`, `run_conditional_independence_test` |
| `backend/causal` | `discovery.py` | `discover_causal_structure` (PC-Stable + Meek R1–R3 + optional `INDUSTRIAL_PHYSICAL_TIERS`), `evaluate_discovery_against_ground_truth` |
| `backend/causal` | `intervention.py` | `IndustrialSCM`, `sample_exogenous_state`, `ExogenousState`, `SimulationResult`, `validate_interventions` |
| `backend/causal` | `effects.py` | `estimate_intervention_effect`, `compare_interventions`, `_paired_bootstrap_cis`, `compute_observational_conditional_failure_rate` |
| `backend/causal` | `counterfactual.py` | `run_counterfactual`, `compute_structural_failure_logit`, `AbductedNoise`, `CounterfactualResult` |
| `backend/causal` | `diagnosis.py` | `diagnose_failure_drivers`, `diagnose_machine`, `recommend_interventions`, `compute_row_structural_probabilities` |
| `backend/api` | `schemas.py`, `app.py` | 8 Pydantic v2 request schemas, 16 REST routes, CORS middleware, `SessionState`, static mount |
| `backend/experiments` | `__init__.py`, `benchmarks.py`, `demos.py` | PEP 562 lazy exports, reproducible benchmark suite, 3 live industrial scenarios |

---

## 3. Core Component Verification Results (13 / 13 PASS)

| # | Component | Source File & Function | Expected Behavior | Actual Behavior | Test Performed | Result | Concerns |
| :---: | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| 1 | Synthetic data generation | `backend/data/generator.py::generate_industrial_dataset` | Deterministic 7-col DataFrame matching reference SCM & schema bounds | Matches `IndustrialSCM.simulate()` bit-for-bit; rejects invalid sizes/types/NaN | `test_data_generator.py` (18 tests) + `test_integration_e2e.py` | **PASS** | Minor `_sigmoid` duplication (B-07) |
| 2 | Ground-truth causal graph | `backend/causal/graph.py::build_reference_causal_graph` | 7 nodes, 16 edges, DAG, `provenance="reference"`, cycle rollback | Exact 7 nodes & 16 edges; blocks cycles & rolls back cleanly | `test_causal_graph.py` (10 tests) | **PASS** | None |
| 3 | PC-Stable discovery | `backend/causal/discovery.py::discover_causal_structure` | Order-independent CPDAG without ground-truth access | Identical under column reversal; `Prec=1.0, Rec=0.688, F1=0.815` at 10k | `test_causal_discovery.py` (7 tests) + benchmark | **PASS** | Rare binary threshold recall is `68.8%` at 10k (documented) |
| 4 | Meek orientation rules | `backend/causal/discovery.py::discover_causal_structure` (Stage 3) | Propagate R1–R3 orientations without cycles or new v-structures | Orients `C -> D` after `A -> C <- B`; conflicts stay undirected | `test_pc_recovers_exact_v_structure_and_leaves_chain_undirected` | **PASS** | None |
| 5 | Tier-constrained discovery | `backend/causal/discovery.py::INDUSTRIAL_PHYSICAL_TIERS` | Preserve observational skeleton; forbid higher-tier → lower-tier edges | Identical 11-edge skeleton; zero `failure -> *` edges; orient acc `0.625 → 0.900` | `test_tier_constrained_discovery_preserves_skeleton_and_prevents_backward_edges` | **PASS** | None |
| 6 | Structural causal model | `backend/causal/intervention.py::IndustrialSCM` | Topological evaluation of 7-var nonlinear equations with `ExogenousState` | Bit-for-bit reproducible; finite intercept validated | `test_intervention.py` + `test_integration_e2e.py` | **PASS** | Mean/logit formulas duplicated in `counterfactual.py` (B-03) |
| 7 | `do`-operator engine | `backend/causal/intervention.py::IndustrialSCM.simulate` | Cut incoming edges (`mutilated_graph`), fix `X=x`, recompute descendants only | `unaffected_max_abs_diff == 0.0`; downstream shifts physically signed | `test_do_operator_replaces_equation_and_preserves_upstream` | **PASS** | Hard constant setpoints only (documented) |
| 8 | Average treatment effect | `backend/causal/effects.py::estimate_intervention_effect` | Paired $\hat{P}(F=1 \mid \text{do}) - \hat{P}(F=1)$ distinct from obs. conditioning | Near-zero bias (`|Bias| <= 0.0012`); differs from $P(F=1 \mid T \approx 65)$ | `test_intervention.py` + 30-seed benchmark | **PASS** | None |
| 9 | Bootstrap confidence intervals | `backend/causal/effects.py::_paired_bootstrap_cis` | Paired percentile CIs from actual resamples (`n_bootstrap` replicates) | Deterministic, finite, properly ordered; `92.67%` empirical 95% CI coverage | `test_effect_reproducibility_and_valid_confidence_intervals` + coverage bench | **PASS** | Captures simulation variance only, not structural misspecification |
| 10 | Risk reduction calculations | `backend/causal/effects.py::estimate_intervention_effect` | Relative risk reduction % with zero-baseline guard | Handles zero-failure baseline cleanly without divide-by-zero | `test_robustness_no_failure_dataset` + `test_intervention.py` | **PASS** | None |
| 11 | Counterfactual engine | `backend/causal/counterfactual.py::run_counterfactual` | Pearl Abduction → Action → Prediction preserving unit noise | Identity sensor error `0.0`, `100%` outcome recovery, upstream invariance `0.0`, censoring flags | `test_pearl_counterfactual_abduction_action_prediction` + 30-machine bench | **PASS** | Duplicates deterministic SCM mean/logit equations (B-03) |
| 12 | Failure diagnosis | `backend/causal/diagnosis.py::diagnose_failure_drivers`, `diagnose_machine` | Separate observational Spearman/partial $r$ from causal roles; per-machine logit decomposition | Handles normal & no-failure datasets with finite outputs and explicit caveats | `test_failure_diagnosis_and_recommendations` + `test_robustness_no_failure_dataset` | **PASS** | Relies on `reference_scm` for structural risk |
| 13 | Recommendation generation | `backend/causal/diagnosis.py::recommend_interventions` | Live ranking of supported `do()` actions via `compare_interventions()` with caveats | Ranked descending by RR% with 95% CIs, rationales, and operational limitations | `test_failure_diagnosis_and_recommendations` + API test | **PASS** | Does not model maintenance cost or downtime |

---

## 4. API Endpoint Verification Table (47 / 47 Matrix Cases PASS — Zero HTTP 500s)

All **16** actual routes in `backend/api/app.py` were freshly tested across valid, invalid, missing, boundary, malformed-JSON, and wrong-type inputs:

| Method | Route | Valid Input | Invalid / Boundary / Missing / Bad-Type Results | Verdict |
| :---: | :--- | :---: | :--- | :---: |
| `GET` | `/api/health` | `200` (`217B`) | N/A | **PASS** |
| `GET` | `/api/schema` | `200` (`1556B`) | N/A | **PASS** |
| `GET` | `/api/overview` | `200` (empty `252B`, loaded `5540B`) | Graceful empty state when no dataset loaded | **PASS** |
| `POST` | `/api/data/generate` | `200` (`n=30` min boundary & `n=1000`) | `n=5` → `422`; `n="abc"` → `422`; malformed JSON → `422` | **PASS** |
| `POST` | `/api/data/upload` | `200` (round-trip CSV in pytest) | Missing cols → `400`; empty string → `422`; missing field → `422` *(no max size cap — B-02)* | **PASS (with B-02)** |
| `GET` | `/api/data/preview` | `200` (`only_failures=true`) | No dataset → `400`; `limit=9999` → `422` | **PASS** |
| `GET` | `/api/data/export` | `200` (`112721B` CSV) | No dataset → `400` | **PASS** |
| `GET` | `/api/demos` | `200` (`8369B`, 3 live scenarios) | `n_samples=5` → `422` | **PASS** |
| `GET` | `/api/graph/reference` | `200` (`8287B`, 16 edges) | Works with or without active dataset | **PASS** |
| `POST` | `/api/graph/discover` | `200` (unconstrained & `use_physical_tiers=True`) | No dataset → `400`; `alpha=1.5` → `422`; bad `test_name` → `422` | **PASS** |
| `GET` | `/api/diagnosis` | `200` (`6684B`) | No dataset → `400`; `top_k=0` → `422` | **PASS** |
| `GET` | `/api/diagnosis/machine/{row_index}` | `200` (`row_index=0`) | No dataset → `400`; `row_index=99999` → `404`; `row_index=abc` → `422` | **PASS** |
| `POST` | `/api/interventions/simulate` | `200` (single & boundary-max multi) | OOR `250.0` → `400`; non-intervenable `machine_age` → `400`; empty `{}` → `422`; missing body → `422` | **PASS** |
| `POST` | `/api/interventions/compare` | `200` (`13059B`, 6 scenarios) | Explicit empty `scenarios: {}` → `400` | **PASS** |
| `POST` | `/api/counterfactual` | `200` (`row_index=0` & multi-var obs) | No dataset → `400`; OOB `99999` → `404`; missing target → `400`; OOR value → `400` | **PASS** |
| `POST` | `/api/recommendations` | `200` (`4970B`, 6 ranked) | `n_samples=10` → `422` | **PASS** |

---

## 5. Actual Test Execution Results

Freshly executed on 2026-12-02 (Python `3.12.16`, `pytest 9.2.0`):
- **`.venv/bin/python -m pytest -v`:** **65 collected, 65 passed, 0 failed, 0 skipped, 0 errors** (`1.62s`).
- **`.venv/bin/python -m backend.experiments.demos`:** **PASS** (`3` live scenarios, exit code `0`, zero warnings).
- **`.venv/bin/python -m backend.experiments.benchmarks`:** **PASS** (all 5 benchmark suites completed, exit code `0`, zero warnings).

---

## 6. Scientific Correctness Findings

- **Verified:**
  - PC-Stable never reads the reference DAG; order-independent; distinguishes directed, undirected, uncertain, and conflicted edges; optional tier constraints preserve the exact observational skeleton while eliminating impossible `failure -> *` reversals (`orientation_accuracy: 0.625 → 0.900`).
  - `do(X = x)` cuts incoming edges, replaces equations with constants, propagates through descendants, and preserves upstream invariance (`0.0`).
  - Observational conditioning (`0.91%`) is empirically distinguished from interventional `do(T=65°C)` (`1.39%`).
  - Paired bootstrap CIs are computed from actual resamples (`92.67%` empirical 95% coverage across 150 trials).
  - Counterfactual identity holds (`0.0` sensor error, `100%` exact factual outcome recovery across 30 machines).
  - Diagnosis and recommendations explicitly distinguish observational associations from reference-SCM causal evidence.
- **Assumptions (Clearly Disclosed):** Synthetic `reference_scm` equations, causal sufficiency (no hidden confounders), static cross-sectional snapshots, idealized constant interventions, and simulation-only uncertainty intervals.

---

## 7. Backend Bugs & Defects (Classified P0–P3)

| ID | Priority | Defect | Location | Recommended Fix |
| :--- | :---: | :--- | :--- | :--- |
| **B-01** | **P2** | Unrestricted CORS wildcard (`allow_origins=["*"]`) | `backend/api/app.py:221` | Restrict to explicit localhost origins (configurable via env var) |
| **B-02** | **P2** | Unbounded `csv_content` payload size and raw pandas exception string exposed in `POST /api/data/upload` | `backend/api/schemas.py:28`, `backend/api/app.py:345` | Add `max_length` (e.g., 10 MB) on `csv_content` and return a sanitized parse error |
| **B-03** | **P2** | Deterministic SCM mean/logit equations duplicated in `counterfactual.py` independently of `IndustrialSCM.simulate()` | `backend/causal/counterfactual.py:55-97`, `backend/causal/intervention.py:242-298` | Extract shared vectorized structural mean/logit helpers used by both modules |
| **B-04** | **P2** | Unlocked, non-persistent, single-worker in-memory `SessionState` | `backend/api/app.py:72-84` | Add `threading.Lock` for safe local concurrency and optional persistent storage if multi-session durability is required |
| **B-05** | **P3** | Unused `FileResponse` import | `backend/api/app.py:20` | Remove unused import |
| **B-06** | **P3** | Unused runtime dependency `matplotlib` in `requirements.txt` / `pyproject.toml` | `requirements.txt:6`, `pyproject.toml:16` | Move to optional dev/viz extras or document offline chart role |
| **B-07** | **P3** | Minor `_sigmoid` helper duplicated between `generator.py` and `intervention.py` | `backend/data/generator.py:29`, `backend/causal/intervention.py:42` | Share from `backend/data/schema.py` |

*(No P0 or P1 backend defects were found.)*

---

## 8. Integration Readiness

- **Imports & Startup:** All backend modules import cleanly in any order; `uvicorn backend.api.app:app` starts cleanly and serves both `/api/*` and `/` static assets.
- **Route Wiring & Schemas:** All 16 endpoints connect to live backend services with consistent 7-column `REQUIRED_COLUMNS` schemas and predictable `200`/`400`/`404`/`422` responses.
- **CSV Round-Trip & Live Demos:** `generate -> export -> upload` round-trip and `GET /api/demos` verified passing.

---

## 9. Unverified Functionality

- **Concurrent Multi-User / Multi-Worker Load Testing:** Not tested (known single-worker in-memory `SessionState` limitation).
- **Large CSV Upload (>10 MB) Memory Behavior:** Not stress-tested (tracked under B-02).
- **Real-World Plant Telemetry Generalization:** Outside synthetic SCM validation scope.

---

## 10. Recommended Corrections (Priority Order)

1. **B-02 (P2):** Cap `UploadCsvRequest.csv_content` size (`max_length`) and sanitize CSV parse error strings.
2. **B-01 (P2):** Restrict CORS `allow_origins` to explicit localhost origins (env-configurable).
3. **B-03 (P2):** Unify deterministic SCM mean/logit functions between `intervention.py` and `counterfactual.py` so only one copy of the structural equations exists anywhere in the codebase.
4. **B-04 (P2):** Guard `SessionState` mutations with a `threading.Lock` (and document `--workers 1`).
5. **B-05 / B-06 / B-07 (P3):** Remove unused `FileResponse` import, deduplicate `_sigmoid`, and clarify/move `matplotlib` to optional extras.

---

## Final Verdict

**`BACKEND FUNCTIONAL — FIXES REQUIRED`**

All 13 core causal components, 16 FastAPI routes (47/47 matrix cases), and 65/65 automated tests pass with zero P0/P1 backend defects and verified scientific correctness on synthetic SCM data. Resolving the 4 P2 backend hardening items (`B-01` through `B-04`) is recommended to complete Phase 1 stabilization.
