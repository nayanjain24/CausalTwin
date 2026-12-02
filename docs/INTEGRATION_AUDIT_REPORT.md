# CausalTwin — Complete Project Integration Audit Report

**Project:** CausalTwin (`SpectoV SNH'26 — SNH-AI-01`)  
**Repository:** `https://github.com/nayanjain24/CausalTwin.git`  
**Audit Date:** 2026-12-02  
**Environment:** macOS, Python 3.12.16 (`.venv`), `pytest 9.2.0`

---

## 1. Executive Summary

A full-repository integration and scientific correctness audit was performed on CausalTwin. All implemented core causal and data modules (`backend/data`, `backend/causal`) are functional, mathematically sound, and now connected through a single authoritative Structural Causal Model (SCM) implementation with zero circular imports and comprehensive end-to-end test coverage (**55/55 tests passing**).

Components that are planned in the project roadmap—specifically **unit-level counterfactual abduction** (`Abduction -> Action -> Prediction` for individual observed records), **failure diagnosis & recommendation engine**, **FastAPI REST endpoints** (`backend/api`), **experimental harnesses** (`backend/experiments`), and **operator dashboard** (`dashboard`)—are **not yet implemented** and remain stubbed/empty directories.

---

## 2. Components Inspected

| # | Component | Path(s) | Status |
| :---: | :--- | :--- | :--- |
| 1 | Synthetic industrial data generator | `backend/data/generator.py` | **Implemented & Connected** |
| 2 | Data schema & validation | `backend/data/schema.py` | **Implemented & Connected** |
| 3 | Reference causal graph | `backend/causal/graph.py` | **Implemented & Connected** |
| 4 | Causal graph validation & screening | `backend/causal/validation.py` | **Implemented & Connected** |
| 5 | Observational causal discovery (PC-Stable + Meek R1–R3) | `backend/causal/independence.py`, `backend/causal/discovery.py` | **Implemented & Connected** |
| 6 | Structural causal model (`IndustrialSCM`) | `backend/causal/intervention.py` | **Implemented & Connected** |
| 7 | Intervention engine (`do(X = x)`) | `backend/causal/intervention.py` | **Implemented & Connected** |
| 8 | Treatment-effect estimation (ATE, RR%) | `backend/causal/effects.py` | **Implemented & Connected** |
| 9 | Counterfactual reasoning | *(Not yet implemented — paired CRN population simulation only)* | **Partial / Not Implemented** |
| 10 | Uncertainty estimation (paired bootstrap CIs) | `backend/causal/effects.py` | **Implemented & Connected** |
| 11 | Failure diagnosis & recommendations | *(No module present)* | **Not Implemented** |
| 12 | FastAPI backend | `backend/api/__init__.py` (docstring stub only) | **Not Implemented** |
| 13 | Operator dashboard | `dashboard/` (empty directory) | **Not Implemented** |
| 14 | Experimental harnesses | `backend/experiments/__init__.py` (docstring stub only) | **Not Implemented** |
| 15 | Config, dependencies, docs, tests | `pyproject.toml`, `requirements.txt`, `README.md`, `docs/*`, `tests/*` | **Inspected & Updated** |

---

## 3. Defects Identified

1. **Duplicate SCM Structural Equations & RNG Sampling (`backend/data/generator.py` vs. `backend/causal/intervention.py`):**
   - Both `generate_industrial_dataset()` and `sample_exogenous_state()` / `IndustrialSCM.simulate()` maintained separate, copy-pasted implementations of the 7-variable exogenous distributions and nonlinear structural equations. Any future edit to one would silently break bit-for-bit parity between generated data and baseline SCM simulation.
2. **Boolean Columns Bypassing Numeric Validation (`backend/data/schema.py`, `backend/causal/discovery.py`):**
   - In Pandas, `pd.api.types.is_numeric_dtype(bool_series)` returns `True`. Boolean columns within `[0, 1]` (e.g., `maintenance_quality`) could silently pass `validate_dataset()` and `_validate_discovery_input()`.
3. **Unvalidated `failure_intercept` (`backend/causal/intervention.py`, `backend/data/generator.py`):**
   - Passing `NaN`, `±inf`, or `bool` for `failure_intercept` was not rejected, causing `failure_prob` to become `NaN` and `fail_uniform < failure_prob` to silently produce all-zero failure columns that still passed schema validation.
4. **Numerical Instability on Near-Singular / Collinear Conditioning Sets (`backend/causal/independence.py`):**
   - `fisher_z_test_from_corr()` only fell back to `np.linalg.pinv` on exact `LinAlgError`, leaving ill-conditioned/collinear sub-correlation matrices vulnerable to extreme precision-matrix blowup or non-positive diagonal products clamping to `1e-18`.
5. **Missing Input Guards in Discovery & Effects (`backend/causal/discovery.py`, `backend/causal/effects.py`):**
   - `discover_causal_structure()` did not validate `borderline_ratio in [0, 1]`.
   - Meek rule cycle rejections in stage 3 were skipped without recording them in `conflicted_set` (unlike stage 2).
   - `evaluate_discovery_against_ground_truth()` did not validate that `reference_graph` is a valid acyclic `CausalGraph`.
   - `compute_observational_conditional_failure_rate()` raised a raw `KeyError` if `"failure"` was missing and did not check `np.isfinite` on `target_value` / `tolerance`.
6. **Empty Package Exports (`backend/data/__init__.py`, `backend/causal/__init__.py`):**
   - Subpackages exposed no public `__all__` exports, requiring deep module-path imports everywhere.
7. **Stale Documentation (`README.md`, `docs/CAUSAL_GRAPH_ENGINE.md`):**
   - `README.md` still described `backend/data` and `backend/causal` as `(planned)` under Milestone 0, and `docs/CAUSAL_GRAPH_ENGINE.md` still stated that causal discovery and intervention engines did not yet exist.

---

## 4. Fixes Applied

1. **Single Authoritative SCM Implementation:**
   - Moved shared defaults (`DEFAULT_SAMPLE_SIZE`, `DEFAULT_SEED`, `DEFAULT_FAILURE_INTERCEPT`) to `backend/data/schema.py` and defined `_sigmoid` in `backend/causal/intervention.py`, eliminating any circular import path.
   - Refactored `backend/data/generator.py` so `generate_industrial_dataset()` delegates directly to `sample_exogenous_state()` and `IndustrialSCM.simulate()`, guaranteeing bit-for-bit parity by construction while re-exporting all previous symbols for backwards compatibility.
2. **Hardened Input & Schema Validation:**
   - Added explicit `pd.api.types.is_bool_dtype(...)` rejections in `backend/data/schema.py` and `backend/causal/discovery.py`.
   - Added finite numeric validation for `failure_intercept` in `GeneratorConfig` and `IndustrialSCM.__init__`.
   - Added `borderline_ratio` bounds validation, stage-3 Meek cycle-conflict recording, and `validate_causal_graph(reference_graph)` in `backend/causal/discovery.py`.
   - Added DataFrame, `"failure"` column, and finite `target_value`/`tolerance` checks in `compute_observational_conditional_failure_rate()` (`backend/causal/effects.py`).
3. **Hardened Conditional Independence Numerics:**
   - Added condition-number check (`np.linalg.cond(sub_corr) > 1e12`) and positive-diagonal guard in `fisher_z_test_from_corr()` (`backend/causal/independence.py`).
4. **Cohesive Package Exports & Accurate Documentation:**
   - Added `__all__` exports to `backend/data/__init__.py` and `backend/causal/__init__.py`.
   - Updated `README.md` and `docs/CAUSAL_GRAPH_ENGINE.md` to accurately reflect implemented vs. planned components.
5. **Added End-to-End Integration & Regression Tests:**
   - Created `tests/test_integration_e2e.py` covering the full workflow and all audit-discovered edge cases.

---

## 5. Scientific Correctness Verification

- **Correlation vs. Causation:** Verified. `assess_observational_structure()` outputs `provenance="estimated"`, marks edges as undirected (`adjacent_direction_uncertain`) or `uncertain` (including collider-bias detection), and carries an explicit disclaimer. `compute_observational_conditional_failure_rate()` is explicitly contrasted against `do(X = x)` (e.g., $P(F=1 \mid T \approx 65^\circ\text{C}) \neq P(F=1 \mid \text{do}(T=65^\circ\text{C}))$).
- **Ground Truth vs. Discovered Structure Separation:** Verified. `build_reference_causal_graph()` carries `provenance="reference"`; `discover_causal_structure()` never reads the reference DAG and returns `provenance="estimated"`. Post-hoc evaluation is strictly separated in `evaluate_discovery_against_ground_truth()` and `compare_to_reference_graph()`.
- **Proper `do`-Operator Semantics:** Verified. `IndustrialSCM.simulate()` constructs a mutilated DAG with all incoming edges to intervened variables removed, replaces their structural equations with constant setpoints, recomputes only downstream descendants in topological order, and leaves upstream/non-descendant variables bit-for-bit untouched (`unaffected_max_abs_diff == 0.0`).
- **Exogenous Noise Preservation:** Verified for paired population-level interventions via `ExogenousState` (common random numbers: identical roots and $\varepsilon_L, \varepsilon_V, \varepsilon_T, \varepsilon_F, U_F$ across baseline and intervened runs). *Note:* Unit-level Pearl 3-step counterfactual abduction for arbitrary observed records is not yet implemented.
- **Calculated Confidence Intervals:** Verified. `_paired_bootstrap_cis()` computes real paired percentile bootstrap CIs (`n_bootstrap = 500` default) from resampled `(F_base, F_do)` pairs rather than fabricated intervals.
- **Documented Assumptions & Limitations:** Verified across `DiscoveryMetadata`, `InterventionEffect`, and `docs/*.md`.

---

## 6. Components Successfully Connected

The following end-to-end pipeline is verified via executable tests (`tests/test_integration_e2e.py`):

```text
backend.data.schema (REQUIRED_COLUMNS, validate_dataset)
        │
        ▼
backend.data.generator ──(delegates to)──▶ backend.causal.intervention (IndustrialSCM, ExogenousState)
        │                                          │
        ▼                                          ▼
backend.causal.graph (Reference DAG)       backend.causal.effects (ATE, RR%, Paired Bootstrap CIs,
        │                                          Observational Conditioning Contrast)
        ├──▶ backend.causal.validation (validate_causal_graph, check_ground_truth_consistency,
        │                               assess_observational_structure, compare_to_reference_graph)
        │
        └──▶ backend.causal.discovery + independence (PC-Stable + Meek R1–R3,
                                                      evaluate_discovery_against_ground_truth)
```

---

## 7. Test Results

Command executed: `.venv/bin/pytest -v`

| Test Suite | Category | Passed | Failed | Notes |
| :--- | :--- | :---: | :---: | :--- |
| `tests/test_environment.py` | Environment & imports | 3 | 0 | Python 3.12, deps, backend subpackages |
| `tests/test_data_generator.py` | Unit (Data & schema) | 18 | 0 | Sampling, ranges, dtypes, seed reproducibility, schema errors |
| `tests/test_causal_graph.py` | Unit (Graph & validation) | 10 | 0 | Reference DAG, cycles, queries, explanations, consistency |
| `tests/test_causal_discovery.py` | Unit (Discovery & CI tests) | 7 | 0 | Fisher-Z, PC-Stable v-structures, order-independence, stability |
| `tests/test_intervention.py` | Unit (SCM & effects) | 10 | 0 | `do()` semantics, downstream shifts, bootstrap CIs, obs vs. do |
| `tests/test_integration_e2e.py` | Integration & E2E | 7 | 0 | Full 10-step workflow + audit regression tests |
| **Total** | **All Suites** | **55** | **0** | **100% passing (1.31s)** |

---

## 8. Dashboard & API Status

- **FastAPI Backend (`backend/api`):** **Not implemented.** Contains only `backend/api/__init__.py` with a docstring. `fastapi`, `uvicorn`, and `pydantic` are installed in `.venv` and importable, but no routes, schemas, or ASGI app exist yet.
- **Operator Dashboard (`dashboard/`):** **Not implemented.** Directory is currently empty.

---

## 9. Remaining Limitations

1. **No Unit-Level Counterfactual Abduction:** While paired population-level interventions preserve exogenous noise via `ExogenousState`, there is no abduction step to infer latent noise $(\varepsilon_L, \varepsilon_V, \varepsilon_T, \varepsilon_F)$ from a specific observed machine record $(A, M, P, L, V, T, F)$ and answer individual-level counterfactual queries.
2. **No Failure Diagnosis / Recommendation Engine:** No automated root-cause attribution or maintenance recommendation module is implemented yet.
3. **No API or Dashboard:** `backend/api`, `backend/experiments`, and `dashboard/` are not yet implemented.
4. **Static Cross-Sectional SCM:** The current model represents steady-state snapshots without temporal lag or dynamic feedback loops.
5. **Known PC-Stable Discovery Limits on Nonlinear/Binary Systems:** As documented in `docs/CAUSAL_DISCOVERY.md`, rank Fisher-Z partial correlation achieves high skeleton precision (`~1.00`) but misses threshold-only edges into rare binary `failure` (~68.8% recall at `n = 10,000`) and can produce occasional v-structure reversals without temporal/tier constraints.

---

## 10. Git & GitHub Synchronization

- **Verified Audit Repair Commit Hash:** `dbd1865fca97fb1924a68cba1a3f274041818cdf` (`dbd1865`)
- **Audit Report Commit:** Added in the immediately following commit on `main` (preserving full linear history; no force-push or history rewrite).
- **GitHub Push Status:** Pushed cleanly to `origin/main` (`https://github.com/nayanjain24/CausalTwin.git`).
