# CausalTwin — Phase 2: Backend Hardening Plan

**Project:** CausalTwin (`SpectoV SNH'26 — SNH-AI-01`)  
**Baseline Commit:** `89b9947a07982e167fb3d3feb0e55f5787720a2e` (`main`)  
**Baseline Verification:** 65/65 tests passing, 13/13 components verified, 16/16 API endpoints (47/47 cases) passing  
**Mode:** Plan-only specification (no code or test edits performed yet; awaiting approval)

---

## 1. Confirmed Defect Plans (B-01 through B-04)

---

### B-01 — Unrestricted CORS (`allow_origins=["*"]`)

- **Confirmed Root Cause:**  
  `backend/api/app.py:219-225` registers `CORSMiddleware` with `allow_origins=["*"]`, `allow_methods=["*"]`, and `allow_headers=["*"]`. Any arbitrary external webpage opened in the user's browser can send cross-origin `POST` requests to the local CausalTwin API (e.g., overwriting the active dataset via `/api/data/generate` or `/api/data/upload`).
- **Exact Affected Files & Functions:**
  - `backend/api/app.py` — `create_app()` (lines 219–225) + new helper `_get_allowed_origins()`
- **Current Behavior:**  
  Every `Origin` header receives `Access-Control-Allow-Origin: *` (and `allow_methods=["*"]`, `allow_headers=["*"]`).
- **Proposed Change:**  
  1. Add a small helper `_get_allowed_origins() -> list[str]` in `backend/api/app.py` reading optional environment variable `CAUSALTWIN_CORS_ORIGINS` (comma-separated, whitespace-trimmed, ignoring empty tokens).
  2. When unset, default to explicit local development origins:
     - `http://127.0.0.1:8000`, `http://localhost:8000`
     - `http://127.0.0.1:3000`, `http://localhost:3000`
     - `http://127.0.0.1:5173`, `http://localhost:5173`
  3. Restrict `allow_methods` to `["GET", "POST", "OPTIONS"]` and `allow_headers` to `["Content-Type", "Accept"]`, keeping `allow_credentials=False`.
- **Expected Behavior After Correction:**  
  - Requests from `http://127.0.0.1:8000`, `http://localhost:8000`, `http://127.0.0.1:3000`, `http://localhost:3000`, or any origin configured in `CAUSALTWIN_CORS_ORIGINS` receive `Access-Control-Allow-Origin: <origin>`.
  - Requests from untrusted third-party origins (e.g., `https://evil.example`) do **not** receive an `Access-Control-Allow-Origin` header.
- **Regression Tests to Add:**  
  - Preflight `OPTIONS` / `GET /api/health` with `Origin: http://127.0.0.1:3000` → returns `access-control-allow-origin: http://127.0.0.1:3000`.
  - Request with `Origin: https://untrusted.example` → `access-control-allow-origin` header absent.
  - Setting `CAUSALTWIN_CORS_ORIGINS="https://demo.example.com"` via `monkeypatch` → allows `https://demo.example.com` in `create_app()`.
- **Risk of Breaking Existing Functionality:**  
  **Low.** Same-origin serving at `http://127.0.0.1:8000/` does not rely on CORS, and the documented separate frontend port (`3000`) is explicitly whitelisted. Only custom non-standard ports would need `CAUSALTWIN_CORS_ORIGINS`.
- **Rollback Approach:**  
  Revert the `_get_allowed_origins()` helper and `CORSMiddleware` arguments in `backend/api/app.py`.
- **Acceptance Criteria:**  
  - Zero wildcard `*` in `allow_origins`.
  - Default local origins (`8000`, `3000`, `5173`) and `CAUSALTWIN_CORS_ORIGINS` override pass CORS tests.
  - Untrusted origin does not receive CORS approval header.

---

### B-02 — CSV Upload Security (Unbounded Size & Raw Parser Error Strings)

- **Confirmed Root Cause:**  
  1. `backend/api/schemas.py:28-30` defines `UploadCsvRequest.csv_content: str = Field(..., min_length=1)` with **no upper size bound**, and `filename: str = Field(default="uploaded.csv")` with **no length or path-character sanitization**.
  2. `backend/api/app.py:338-352` calls `pd.read_csv(io.StringIO(req.csv_content))` with no row-count cap and returns `detail=f"Failed to parse CSV: {exc}"`, exposing raw internal pandas/Python exception text directly to HTTP clients.
- **Exact Affected Files & Functions:**
  - `backend/api/schemas.py` — `UploadCsvRequest` (lines 28–30), adding constants `MAX_CSV_UPLOAD_CHARS = 10_000_000` (~10 MB) and `MAX_CSV_UPLOAD_ROWS = 50_000`.
  - `backend/api/app.py` — `upload_csv()` (lines 337–363).
- **Current Behavior:**  
  - Arbitrarily large `csv_content` payloads are accepted into memory and passed to `pd.read_csv`.
  - Malformed CSVs leak raw pandas `ParserError` / `UnicodeError` / `ValueError` messages in HTTP `400` responses.
  - `filename` can contain path separators (`../secret.csv`) or control characters that get echoed into `source_label`.
- **Proposed Change:**  
  1. In `UploadCsvRequest`:
     - Bound `csv_content: str = Field(..., min_length=1, max_length=MAX_CSV_UPLOAD_CHARS)`.
     - Bound `filename: str = Field(default="uploaded.csv", min_length=1, max_length=128)` and sanitize it to a safe basename (strip directory components, restrict to `[A-Za-z0-9._-]`, fallback to `"uploaded.csv"`).
  2. In `upload_csv()`:
     - Reject payloads containing NUL bytes (`"\x00"`) with HTTP `400` (`"Invalid CSV content: binary or NUL bytes are not supported."`).
     - Wrap `pd.read_csv(io.StringIO(req.csv_content))`: log detailed exception server-side via `logger.warning(...)` and return a predictable, sanitized HTTP `400` message (`"Failed to parse CSV: ensure the file is valid UTF-8 comma-separated text with a header row."`).
     - Enforce `len(df) > MAX_CSV_UPLOAD_ROWS` → HTTP `400` (`f"Dataset exceeds maximum supported row limit ({MAX_CSV_UPLOAD_ROWS:,} rows)."`), matching `GenerateDatasetRequest`'s `le=50_000` limit.
     - Keep `validate_dataset(df)` domain error messages (which are already sanitized, user-facing `DatasetValidationError` messages describing missing columns, NaN, inf, or out-of-range values).
- **Expected Behavior After Correction:**  
  - Oversized payloads (`> 10 MB`) return HTTP `422` at Pydantic validation before `pd.read_csv` runs.
  - Datasets with `> 50,000` rows or NUL bytes return HTTP `400` with predictable messages.
  - Malformed CSVs return HTTP `400` with a sanitized message (no internal stack/pandas internals leaked).
  - Path-like filenames (`../../etc/passwd`) are sanitized to safe basenames in `source_label`.
- **Regression Tests to Add:**  
  - Oversized `csv_content` exceeding `MAX_CSV_UPLOAD_CHARS` → HTTP `422`.
  - NUL-byte payload → HTTP `400`.
  - Malformed CSV (e.g. unclosed quotes / broken columns) → HTTP `400` with sanitized message (assert no internal traceback/class name leaked).
  - Path-traversal filename (`"../../evil.csv"`) → `source_label` stores sanitized `"evil.csv"`.
  - Valid CSV round-trip (`generate -> export -> upload`) continues returning HTTP `200`.
- **Risk of Breaking Existing Functionality:**  
  **Low.** Valid 50,000-row industrial CSVs are ~3.8 MB (well under the 10 MB cap), and `dashboard/app.js` already surfaces `data.detail` strings directly in `#data-validation-feedback`.
- **Rollback Approach:**  
  Revert `UploadCsvRequest` bounds in `backend/api/schemas.py` and the guards in `upload_csv()`.
- **Acceptance Criteria:**  
  - All 5 new upload security tests pass.
  - Existing `test_api_and_dashboard_end_to_end` and `test_robustness_api_error_handling_before_dataset_and_invalid_payloads` continue passing unchanged.

---

### B-03 — Duplicated Deterministic SCM Equations

- **Confirmed Root Cause:**  
  Inspection confirmed **three** places currently hardcode the same nonlinear SCM coefficients:
  1. **Authoritative SCM:** `backend/causal/intervention.py` (`IndustrialSCM.simulate()`, lines 265–325) — inline equations for `lubrication_level`, `vibration`, `temperature`, and `failure_logit`.
  2. **Counterfactual Engine:** `backend/causal/counterfactual.py` (lines 66–115) — separate `_compute_lub_mean()`, `_compute_vib_mean()`, `_compute_temp_mean()`, and `compute_structural_failure_logit()`.
  3. **Diagnosis Engine:** `backend/causal/diagnosis.py` (`diagnose_machine()`, lines 234–245) — separate inline dictionary of the 5 failure-logit term formulas.
  
  Any future coefficient update in `IndustrialSCM` would silently diverge from counterfactual abduction and machine risk decomposition.
- **Exact Affected Files & Functions:**
  - `backend/causal/intervention.py` — add authoritative pure vectorized helpers:
    - `compute_lubrication_mean(machine_age, maintenance_quality, operating_pressure)`
    - `compute_vibration_mean(machine_age, lubrication_level, operating_pressure, maintenance_quality)`
    - `compute_temperature_mean(operating_pressure, lubrication_level, vibration, machine_age)`
    - `compute_failure_logit_components(temperature, vibration, operating_pressure, lubrication_level, machine_age)`
    - `compute_structural_failure_logit(..., failure_intercept=DEFAULT_FAILURE_INTERCEPT)`
    - Update `IndustrialSCM.simulate()` to call these helpers.
  - `backend/causal/counterfactual.py` — remove `_compute_lub_mean`, `_compute_vib_mean`, `_compute_temp_mean`, and local `compute_structural_failure_logit` body; import and call the authoritative helpers from `backend.causal.intervention` (re-exporting `compute_structural_failure_logit` so existing imports remain 100% compatible).
  - `backend/causal/diagnosis.py` — update `diagnose_machine()` to call `compute_failure_logit_components(...)` directly instead of repeating the 5 term formulas.
- **Current Behavior:**  
  Mathematically identical today, but maintained in 3 separate files with zero structural guarantee against drift.
- **Proposed Change:**  
  Centralize all 4 deterministic structural equations in `backend/causal/intervention.py` using NumPy operations that accept both scalar `float` and `np.ndarray` inputs identically (preserving exact IEEE-754 floating-point order of operations so existing seed outputs remain bit-for-bit identical!).
- **Expected Behavior After Correction:**  
  - Single authoritative copy of all structural coefficients in `backend/causal/intervention.py`.
  - Bit-for-bit identical numerical outputs across `generate_industrial_dataset()`, `IndustrialSCM.simulate()`, `run_counterfactual()`, `diagnose_machine()`, and all benchmarks.
- **Regression Tests to Add:**  
  - Parity test verifying `IndustrialSCM.simulate()` with zero noise matches `compute_lubrication_mean`, `compute_vibration_mean`, `compute_temperature_mean`, and `compute_structural_failure_logit` to `< 1e-12` across random inputs.
  - Parity test verifying `sum(compute_failure_logit_components(...).values()) + intercept == compute_structural_failure_logit(...)` and matches `diagnose_machine()`.
  - Re-verify existing `test_baseline_scm_reproduces_synthetic_generator_bit_for_bit` and `test_pearl_counterfactual_abduction_action_prediction`.
- **Risk of Breaking Existing Functionality:**  
  **Low-to-Moderate** (floating-point rounding sensitivity if expression order changes). Mitigated by preserving the exact arithmetic operation order and asserting bit-for-bit equality against existing tests.
- **Rollback Approach:**  
  Revert the 3 files (`intervention.py`, `counterfactual.py`, `diagnosis.py`).
- **Acceptance Criteria:**  
  - Zero duplicate SCM coefficient literals in `counterfactual.py` or `diagnosis.py`.
  - All 65 existing tests + new parity tests pass with identical numerical outputs.

---

### B-04 — Unlocked / Non-Persistent `SessionState`

- **Confirmed Root Cause (Verified in `backend/api/app.py`):**  
  1. All 16 FastAPI endpoints are defined with synchronous `def` (not `async def`), so FastAPI dispatches concurrent HTTP requests across Starlette's **multi-threaded worker pool**.
  2. `SessionState` (`backend/api/app.py:78-90`) is a plain mutable dataclass with **no `threading.RLock`**.
  3. Multiple endpoints read/write `state.df`, `state.source_label`, `state.seed`, `state.loaded_at`, and `state.last_*_at` non-atomically across multiple lines (e.g., `get_overview()` reads `state.df` on line 284, again on line 297, and again on line 303; `compute_counterfactual()` checks `req.row_index < len(df)` while a concurrent `generate_data()` or `upload_csv()` can replace `state.df` mid-request).
  4. **Actual impact breakdown:**
     - *Correctness under concurrency:* **Real risk of torn reads** (mixing `df` from dataset A with `source_label`/`loaded_at` or `high_risk_alerts` from dataset B).
     - *Reproducibility:* Unaffected for single-request seeded calls, but concurrent dataset replacement can invalidate a `row_index` selected by a user.
     - *User isolation / persistence:* Intentional single-user local architecture (adding a multi-tenant DB is out of scope for minimal Phase 2 hardening and should remain explicitly documented as single-worker `--workers 1`).
- **Exact Affected Files & Functions:**
  - `backend/api/app.py` — `SessionState` (lines 78–90), `_require_dataset()` (lines 201–208), and all routes reading/updating `state` (`health`, `get_overview`, `generate_data`, `upload_csv`, `preview_data`, `export_data_csv`, `get_reference_graph`, `run_discovery`, `get_diagnosis`, `get_machine_diagnosis`, `simulate_intervention`, `compare_intervention_scenarios`, `compute_counterfactual`).
- **Current Behavior:**  
  Direct unlocked attribute reads/writes (`state.df = df`, `state.source_label = ...`, `state.last_counterfactual_at = ...`) across threadpool workers.
- **Proposed Change (Smallest Safe Correction):**  
  1. Add a private `threading.RLock` (`_lock: threading.RLock = field(default_factory=threading.RLock, repr=False)`) to `SessionState` and an immutable `@dataclass(frozen=True) class SessionSnapshot` capturing `(df, source_label, seed, loaded_at, last_discovery_at, last_intervention_at, last_counterfactual_at)`.
  2. Provide 3 atomic methods on `SessionState`:
     - `snapshot() -> SessionSnapshot` (returns a consistent atomic snapshot under `self._lock`; `df` reference is never mutated in place).
     - `set_dataset(df: pd.DataFrame, *, source_label: str, seed: int | None, loaded_at: str) -> SessionSnapshot` (updates all 4 fields atomically under `self._lock`).
     - `mark_timestamp(field_name: Literal["last_discovery_at", "last_intervention_at", "last_counterfactual_at"], timestamp: str) -> None` (atomic under `self._lock`).
  3. Update all route handlers to call `snap = state.snapshot()` once at entry and operate exclusively on `snap.df` (never re-reading `state.df` mid-handler), and call `state.set_dataset(...)` / `state.mark_timestamp(...)` for writes.
  4. Never hold `_lock` during heavy compute (discovery, bootstrap, counterfactuals) — only during fast pointer/field swaps and snapshots so throughput is not serialized.
- **Expected Behavior After Correction:**  
  - Zero torn reads between `df`, `source_label`, `loaded_at`, and `seed` under concurrent requests.
  - Every request operates on a consistent immutable `SessionSnapshot` from start to finish.
  - Zero lock contention during expensive numerical computation.
- **Regression Tests to Add:**  
  - Concurrency stress test spawning `ThreadPoolExecutor(max_workers=8)` issuing simultaneous `POST /api/data/generate`, `GET /api/overview`, `GET /api/health`, and `POST /api/counterfactual` calls against one `app` instance, asserting zero `500` errors and consistent `source_label` ↔ `n_samples` invariants in every response.
- **Risk of Breaking Existing Functionality:**  
  **Very Low.** External HTTP contracts, JSON schemas, and single-user workflows are 100% unchanged; `app.state.session` remains accessible.
- **Rollback Approach:**  
  Revert `SessionState` methods and route calls in `backend/api/app.py`.
- **Acceptance Criteria:**  
  - All route handlers access `state` exclusively via atomic `snapshot()`, `set_dataset()`, and `mark_timestamp()`.
  - Multi-threaded API concurrency test passes with zero errors or torn metadata.

---

## 2. Implementation Order & Shared Dependencies

1. **Step 1 — B-03 (`intervention.py`, `counterfactual.py`, `diagnosis.py`):** Zero API overlap; establishes a single mathematical source of truth before touching API routes.
2. **Step 2 — B-04 (`app.py` `SessionState` locking & snapshots):** Establishes atomic state helpers before modifying `upload_csv()` and `create_app()`.
3. **Step 3 — B-02 (`schemas.py`, `app.py` CSV upload hardening):** Uses `state.set_dataset(...)` from Step 2.
4. **Step 4 — B-01 (`app.py` CORS restriction):** Isolated middleware configuration in `create_app()`.
5. **Step 5 — Regression Tests (`tests/test_api_and_dashboard.py` & `tests/test_integration_e2e.py`):** Add all new regression tests and run full `.venv/bin/python -m pytest -v`.

**Shared Dependencies:** B-02's `upload_csv()` shares `backend/api/app.py` with B-04's `state.set_dataset(...)`, so implementing B-04 before B-02 avoids merge conflicts in `upload_csv()`. B-01 and B-03 are independent.

---

## 3. Security Implications

- **B-01** eliminates cross-site request abuse against a developer's locally running CausalTwin API from arbitrary third-party websites.
- **B-02** prevents memory-exhaustion DoS via unbounded CSV payloads, eliminates internal parser exception leakage, and blocks path-traversal strings from entering `source_label`.
- **B-04** eliminates concurrent state-corruption race conditions in Starlette's threadpool.
- **Remaining Security Boundary (Out of Scope for Phase 2):** No authentication/authorization or multi-tenant isolation is added; CausalTwin remains a local/single-operator analysis service (`--workers 1`).

---

## 4. Dashboard Compatibility Considerations

Inspected `dashboard/app.js`:
- **API Base URL (`dashboard/app.js:10-14`):** Targets `window.location.origin` when served from FastAPI on port `8000` (same-origin) or `http://127.0.0.1:8000` when served separately on port `3000`. Both `127.0.0.1:3000` and `localhost:3000` are in B-01's default allowed origins → **100% compatible**.
- **Error Display (`dashboard/app.js:116-123, 383-387`):** Reads `data.detail` string from HTTP `400`/`422` JSON responses and displays it in `#global-error` and `#data-validation-feedback`. B-02's sanitized `detail` messages integrate seamlessly → **100% compatible**.
- **Response Schemas:** B-03 and B-04 make **zero** changes to any JSON response field names or types → **100% compatible**.

---

## 5. Expected Files Changed vs. Files That Must NOT Be Modified

### Expected Files Changed (Only When Approved)
1. `backend/causal/intervention.py` (B-03)
2. `backend/causal/counterfactual.py` (B-03)
3. `backend/causal/diagnosis.py` (B-03)
4. `backend/api/schemas.py` (B-02)
5. `backend/api/app.py` (B-01, B-02, B-04)
6. `tests/test_api_and_dashboard.py` (regression tests for B-01, B-02, B-04)
7. `tests/test_integration_e2e.py` (regression tests for B-03)

### Files That Must NOT Be Modified in Phase 2
- `backend/data/schema.py`, `backend/data/generator.py`
- `backend/causal/graph.py`, `backend/causal/validation.py`, `backend/causal/independence.py`, `backend/causal/discovery.py`, `backend/causal/effects.py`
- `backend/experiments/benchmarks.py`, `backend/experiments/demos.py`, `backend/experiments/__init__.py`
- `dashboard/index.html`, `dashboard/styles.css`, `dashboard/app.js` *(frontend D-01 Plotly guard belongs to a separate frontend phase)*
- `pyproject.toml`, `requirements.txt`
- Existing audit/verification reports (`docs/PRODUCT_VERIFICATION_AUDIT.md`, `docs/BACKEND_VERIFICATION_REPORT.md`, `docs/BENCHMARK_REPORT.md`, `docs/FINAL_PROJECT_REPORT.md`, `docs/RELEASE_READINESS_REPORT.md`)
- `submission/CausalTwin_Presentation.pptx`
