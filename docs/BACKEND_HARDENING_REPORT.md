# CausalTwin — Phase 2: Backend Hardening Report

**Project:** CausalTwin (`SpectoV SNH'26 — SNH-AI-01`)  
**Repository:** `https://github.com/nayanjain24/CausalTwin`  
**Date:** 2026-12-02  
**Verdict:** **`BACKEND HARDENING COMPLETE`** *(no commits or pushes performed; awaiting approval)*

---

## 1. Summary of Implemented Fixes

All **4 P2 backend defects** (`B-01` through `B-04`) and **2 of 3 P3 cleanups** (`B-05`, `B-07`) were implemented and verified. **`B-06`** (`matplotlib` in `requirements.txt` / `pyproject.toml`) was intentionally **retained** because `tests/test_environment.py::test_core_dependencies_importable` asserts it and offline presentation chart generation depends on it (respecting the safety rule against weakening tests or removing dependencies used by optional workflows).

| ID | Priority | Status | Summary |
| :--- | :---: | :---: | :--- |
| **B-01** | P2 | **FIXED** | Replaced wildcard `allow_origins=["*"]` with explicit local dev defaults + `CAUSALTWIN_CORS_ORIGINS` env override; restricted methods/headers |
| **B-02** | P2 | **FIXED** | Added `MAX_CSV_UPLOAD_CHARS` (`10 MB`) & `MAX_CSV_UPLOAD_ROWS` (`50,000`) caps, NUL-byte rejection, filename sanitization, and sanitized CSV parse errors |
| **B-03** | P2 | **FIXED** | Consolidated all deterministic SCM mean & failure-logit equations into `backend/causal/intervention.py`, reused by `counterfactual.py` and `diagnosis.py` |
| **B-04** | P2 | **FIXED** | Added `threading.RLock` and immutable `SessionSnapshot` with atomic `snapshot()`, `set_dataset()`, and `mark_timestamp()` on `SessionState` |
| **B-05** | P3 | **FIXED** | Removed unused `FileResponse` import from `backend/api/app.py` |
| **B-06** | P3 | **DEFERRED (Intentional)** | Retained `matplotlib` because `tests/test_environment.py` and offline chart generation depend on it |
| **B-07** | P3 | **FIXED** | Consolidated `_sigmoid` into `backend/data/schema.py`, re-exported by `generator.py` and `intervention.py` |

---

## 2. Root Cause of Every Corrected Issue

- **B-01 (CORS):** `backend/api/app.py` registered `CORSMiddleware` with `allow_origins=["*"]`, `allow_methods=["*"]`, `allow_headers=["*"]`, permitting arbitrary cross-origin websites to invoke local API endpoints.
- **B-02 (CSV Upload):** `UploadCsvRequest.csv_content` had no `max_length`, `filename` was unsanitized, `upload_csv()` had no row cap, and raw pandas exception strings (`str(exc)`) were returned directly in HTTP `400` responses.
- **B-03 (Duplicated SCM Equations):** Structural mean and failure-logit coefficients were independently hardcoded across `intervention.py` (`IndustrialSCM.simulate`), `counterfactual.py` (`_compute_*_mean`, `compute_structural_failure_logit`), and `diagnosis.py` (`diagnose_machine`).
- **B-04 (`SessionState` Concurrency):** Synchronous FastAPI routes execute concurrently in Starlette's threadpool while reading/mutating `SessionState` fields across multiple lines without synchronization, risking torn reads (`df` vs. `source_label`/`loaded_at`) and mid-request dataset swaps.
- **B-05 / B-07:** Leftover `FileResponse` import after switching to `StaticFiles(html=True)` mount; duplicate 3-line `_sigmoid` helper in `generator.py` and `intervention.py`.

---

## 3. Files Changed

| File | Changes |
| :--- | :--- |
| `backend/data/schema.py` | Added shared `_sigmoid` helper (B-07) |
| `backend/data/generator.py` | Imported `_sigmoid` from `backend.data.schema` (B-07) |
| `backend/causal/intervention.py` | Added authoritative `compute_lubrication_mean`, `compute_vibration_mean`, `compute_temperature_mean`, `compute_failure_logit_components`, `compute_structural_failure_logit`; updated `IndustrialSCM.simulate()` to call them; imported `_sigmoid` from `schema.py` (B-03, B-07) |
| `backend/causal/counterfactual.py` | Replaced duplicated mean/logit equations with authoritative imports from `backend.causal.intervention` (B-03) |
| `backend/causal/diagnosis.py` | Updated `diagnose_machine()` to call `compute_failure_logit_components()` and `compute_structural_failure_logit()` from `backend.causal.intervention` (B-03) |
| `backend/api/schemas.py` | Added `MAX_CSV_UPLOAD_CHARS = 10_000_000`, `MAX_CSV_UPLOAD_ROWS = 50_000`, and `max_length` bounds on `UploadCsvRequest` (B-02) |
| `backend/api/app.py` | Added `_get_allowed_origins()` + restricted `CORSMiddleware` (B-01); hardened `upload_csv()` with NUL/empty/row-cap/filename/sanitized-error guards (B-02); added `SessionSnapshot` + `threading.RLock` atomic methods on `SessionState` and updated all routes (B-04); removed unused `FileResponse` import (B-05) |
| `tests/test_api_and_dashboard.py` | Added `test_b01_cors_allows_local_and_configured_origins_and_blocks_untrusted`, `test_b02_csv_upload_security_limits_and_sanitized_errors`, and `test_b04_session_state_thread_safety_and_counterfactual_repeatability` |
| `tests/test_integration_e2e.py` | Added `test_b03_unified_scm_equations_parity_across_intervention_counterfactual_and_diagnosis` |

---

## 4. Before-and-After Behavior

| Area | Before | After |
| :--- | :--- | :--- |
| **CORS (`B-01`)** | `Access-Control-Allow-Origin: *` for any origin | Only explicit local origins (`127.0.0.1`/`localhost` on `8000`, `3000`, `5173`) or `CAUSALTWIN_CORS_ORIGINS`; untrusted origins receive no ACAO header |
| **CSV Upload (`B-02`)** | Unbounded string, raw pandas `ParserError` leaked, raw `filename` echoed | `<= 10 MB` (`422`), `<= 50,000` rows (`400`), NUL/empty rejected (`400`), sanitized error string (`400`), basename-sanitized `filename` |
| **SCM Equations (`B-03`)** | Coefficients repeated in 3 modules | Single authoritative copy in `backend/causal/intervention.py`; bit-for-bit identical numerical outputs |
| **SessionState (`B-04`)** | Unlocked direct attribute reads/writes across threadpool | Atomic `RLock`-guarded `snapshot()`, `set_dataset()`, and `mark_timestamp()` (lock never held during heavy compute) |

---

## 5. Actual Test Execution Results

Executed on 2026-12-02 (Python `3.12.16`, `pytest 9.2.0`):
- **`.venv/bin/python -m pytest -v`:** **69 collected, 69 passed, 0 failed, 0 skipped** (`1.84s`) — 65 existing + 4 new regression tests.
- **`.venv/bin/python -m backend.experiments.demos`:** **3 / 3 scenarios passed** (`scenario_1: 0.8408 -> 0.047`, `scenario_2: 0.7189 -> 0.048`, `scenario_3: 0.9188 -> 0.007`).

---

## 6. Benchmark Comparison (Before vs. After Hardening)

| Metric | Before Hardening | After Hardening | Regression? |
| :--- | :---: | :---: | :---: |
| PC-Stable 10k `spearman_fisher_z` F1 (`seed=42`) | `0.8148` | `0.8148` | **None** |
| Intervention 95% CI Empirical Coverage (150 trials) | `92.67%` | `92.67%` | **None** |
| Counterfactual Identity Exact Outcome Rate (30 machines) | `100.0%` (`1.0`) | `100.0%` (`1.0`) | **None** |
| Failure Prediction ROC-AUC (`n = 10,000`) | `0.8574` | `0.8574` | **None** |

---

## 7. Live API Compatibility Results

Started live `uvicorn backend.api.app:app` on `127.0.0.1:8003` and verified over real HTTP (`LIVE_HARDENED_API_ALL_CHECKS_PASSED`):
- `GET /` (dashboard HTML): `200`
- `GET /api/health` with `Origin: http://127.0.0.1:3000`: `200` with `access-control-allow-origin: http://127.0.0.1:3000`
- `GET /api/health` with `Origin: https://evil.example`: `200` with **no** `access-control-allow-origin` header
- `POST /api/data/generate` → `GET /api/data/export` → `POST /api/data/upload`: `200` round-trip
- `GET /api/overview`, `GET /api/graph/reference`, `POST /api/graph/discover` (`use_physical_tiers=True`), `GET /api/diagnosis`, `POST /api/interventions/simulate`, `POST /api/counterfactual`, `POST /api/recommendations`, `GET /api/demos`: all `200` with unchanged response schemas.

---

## 8. Remaining Defects & Known Limitations

- **Frontend P1 (`D-01`):** Unguarded `Plotly.newPlot(...)` calls in `dashboard/app.js` (intentionally untouched in Phase 2 backend hardening; slated for Phase 3 dashboard integration/hardening).
- **Retained P3 (`B-06`):** `matplotlib` remains in `requirements.txt` for `test_environment.py` and offline slide chart generation.
- **Single-Worker Architecture:** `SessionState` is thread-safe within one process (`--workers 1`), not persisted across restarts or shared across multiple uvicorn worker processes.
- **Synthetic SCM Scope:** All interventions and counterfactuals remain validated on the documented synthetic `reference_scm`.

---

## 9. Recommended Next Milestone

**Phase 3 — Dashboard Hardening & Integration Verification:** Fix frontend `D-01` (safe `Plotly` guard + optional vendored `plotly.min.js`), sync documentation counts (`69/69` tests, `16` endpoints), and perform live browser visual verification on `http://127.0.0.1:8000/`.
