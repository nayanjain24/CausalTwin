# CausalTwin — Release Readiness Report (`v1.0.0-rc1`)

**Project:** CausalTwin (`SpectoV SNH'26 — Challenge SNH-AI-01`)  
**Repository:** `https://github.com/nayanjain24/CausalTwin`  
**Release Candidate Tag:** `v1.0.0-rc1`  
**Verification Date:** 2026-12-02  
**Overall Release Status:** **PASS — Release Candidate Ready** *(scoped transparently to documented synthetic SCM validation; see Section 4 & Section 7)*

---

## 1. Verified Features

| Component | Module(s) | Status | Verification Method |
| :--- | :--- | :---: | :--- |
| Synthetic industrial SCM data generator | `backend/data/generator.py` | **Verified** | 18 unit tests + single-source-of-truth parity test |
| Data schema & strict validation | `backend/data/schema.py` | **Verified** | Unit + robustness tests (NaN/inf, bounds, bool rejection) |
| Reference causal DAG & queries | `backend/causal/graph.py` | **Verified** | 10 unit tests (16 edges, cycles, topological order, explanations) |
| Observational association screening | `backend/causal/validation.py` | **Verified** | Unit + collider-bias & no-failure robustness tests |
| PC-Stable causal discovery + Meek R1–R3 | `backend/causal/discovery.py`, `independence.py` | **Verified** | 7 unit tests + 5-seed & 1k–50k benchmarks |
| Reference SCM & `do(X = x)` intervention engine | `backend/causal/intervention.py` | **Verified** | Graph surgery, exact upstream invariance (`0.0` diff) |
| ATE, risk reduction & paired bootstrap CIs | `backend/causal/effects.py` | **Verified** | 10 unit tests + 30-seed empirical 95% CI coverage (`92.7%`) |
| Unit-level Pearl 3-step counterfactuals | `backend/causal/counterfactual.py` | **Verified** | Identity (`100%`), upstream invariance (`0.0`), censoring flags |
| Failure diagnosis & ranked recommendations | `backend/causal/diagnosis.py` | **Verified** | Unit + API + 3 live demonstration scenarios |
| FastAPI REST backend (14 endpoints) | `backend/api/app.py`, `schemas.py` | **Verified** | In-process ASGI tests + live `uvicorn` HTTP verification |
| Interactive dark industrial Plotly dashboard | `dashboard/index.html`, `styles.css`, `app.js` | **Verified** | Static asset serving + all 7 views wired to live `/api/*` |
| Reproducible benchmarks & demo harnesses | `backend/experiments/benchmarks.py`, `demos.py` | **Verified** | Executed cleanly in both local & fresh-clone environments |

---

## 2. Automated & End-to-End Test Results

| Verification Suite | Result | Details |
| :--- | :---: | :--- |
| Local workspace test suite (`.venv/bin/pytest -v`) | **64 / 64 PASSED** (`1.67s`) | 0 failed, 0 skipped across 7 test modules |
| Fresh-clone clean venv test suite | **64 / 64 PASSED** (`22.29s`) | Installed strictly from `requirements.txt` in `/tmp/causaltwin_clean_test` |
| Package import-order verification | **PASS** | `import backend.causal`, `import backend.data`, `import backend.api` all succeed in any order |
| Clean-startup live HTTP backend + dashboard check | **PASS** | `uvicorn` on fresh port returned HTTP `200` for `/`, `/styles.css`, `/app.js`, `/api/health`, and all 9 workflow steps |
| Live 3-scenario demonstration runner | **PASS** | `.venv/bin/python -m backend.experiments.demos` returned all 3 scenarios live |
| Markdown link verification | **PASS** | `15 / 15` local doc links in `README.md` and `docs/*.md` verified |
| Presentation integrity verification | **PASS** | `submission/CausalTwin_Presentation.pptx` opens cleanly (`10` slides, `3` embedded charts, `317 KB`) |

---

## 3. Clean Environment Reproduction Verification

Verified end-to-end from a fresh public GitHub clone into an isolated temporary directory with a brand-new Python 3.12 virtual environment (exact commands tested):

```bash
git clone https://github.com/nayanjain24/CausalTwin.git
cd CausalTwin
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -v
python -m backend.experiments.demos
uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
```

All steps succeeded with zero missing dependencies (`CLEAN_ENV_CLONE_INSTALL_TESTS_SERVER_DEMO_PASSED`).

---

## 4. Scientific Verification & Limitations

- **Correlation vs. Causation:** Strictly separated across `validation.py`, `diagnosis.py`, and `effects.py` (with explicit disclaimers and observational vs. interventional contrast).
- **Ground Truth Separation:** `build_reference_causal_graph()` (`provenance="reference"`) is never accessed by `discover_causal_structure()` (`provenance="estimated"`).
- **Proper `do`-Operator & Counterfactual Semantics:** Graph surgery removes incoming edges and preserves exact upstream invariance (`0.0`); unit-level counterfactuals invert continuous noise and sample exact Bayesian posterior latent failure noise.
- **Disclosed Limitations (see `docs/KNOWN_LIMITATIONS.md`):**
  1. Validated strictly on the documented synthetic `reference_scm` — not on live industrial plant telemetry.
  2. PC-Stable rank Fisher-Z misses threshold-only edges into rare binary `failure` (`68.8%` recall at `n = 10,000`) and assumes causal sufficiency and static cross-sectional snapshots.
  3. Boundary-censored observations in counterfactual abduction are only partially identifiable (explicitly flagged).

---

## 5. Security & Repository Hygiene Audit

| Check | Result | Notes |
| :--- | :---: | :--- |
| API keys, tokens, private keys | **PASS** | Zero secrets found across all tracked files |
| Private / external datasets | **PASS** | None committed; all data synthetically generated |
| Virtual environments / caches committed | **PASS** | `.venv/`, `__pycache__/`, `.pytest_cache/`, `.DS_Store` excluded via `.gitignore` |
| Absolute local paths in runtime code | **PASS** | Zero `/Users/` paths in `backend/`, `dashboard/`, `tests/`, `pyproject.toml`, `requirements.txt` |
| Absolute local paths in public demo docs | **FIXED** | Replaced local `/Users/...` path references in `docs/DEMO_GUIDE.md` and `docs/LIVE_DEMO_SCRIPT.md` with portable `CausalTwin/` |
| Broken documentation links | **PASS** | `15 / 15` local links verified |

---

## 6. Submission Artifact Status

| Artifact | Path | Status | Size |
| :--- | :--- | :---: | :---: |
| Public README | `README.md` | **Present & Verified** | `8.5 KB` |
| Final Technical Report | `docs/FINAL_PROJECT_REPORT.md` | **Present & Verified** | `18.0 KB` |
| Architecture Documentation | `docs/ARCHITECTURE.md` | **Present & Verified** | `8.2 KB` |
| Benchmark Report | `docs/BENCHMARK_REPORT.md` | **Present & Verified** | `7.2 KB` |
| Live Demo Script | `docs/LIVE_DEMO_SCRIPT.md` | **Present & Verified** | `5.3 KB` |
| 10-Slide Presentation | `submission/CausalTwin_Presentation.pptx` | **Present & Verified** | `317 KB` |
| Release Readiness Report | `docs/RELEASE_READINESS_REPORT.md` | **Present & Verified** | *(this file)* |

---

## 7. Known Non-Blocking Defects & Operational Caveats

1. **In-Memory API State:** Active datasets live in FastAPI process memory (`SessionState`) and reset on server restart.
2. **Plotly.js CDN Dependency:** `dashboard/index.html` loads Plotly.js (`2.35.2`) from `cdn.plot.ly`; offline/air-gapped demos should use the CLI fallback (`python -m backend.experiments.demos`).
3. **`runpy` RuntimeWarning on CLI Module Execution:** Running `python -m backend.experiments.demos` or `benchmarks` emits Python's standard `RuntimeWarning` because `backend/experiments/__init__.py` re-exports those submodules; execution and JSON output are unaffected.
4. **Automated Chrome Visual Verification:** Chrome remote debugging (`DevToolsActivePort`) was not active on the build host, so live browser pixel inspection was not automated; all HTTP endpoints, static assets, and JSON contracts were verified directly.

---

## 8. Exact Startup Instructions

```bash
cd CausalTwin
.venv/bin/uvicorn backend.api.app:app --host 127.0.0.1 --port 8000 --reload
```

Open **`http://127.0.0.1:8000/`** in your browser.
