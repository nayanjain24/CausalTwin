# CausalTwin — Technical Defence Brief

**Release Candidate:** `v1.0.0-rc1`  
**Competition:** SpectoV SNH'26 — SNH-AI-01 (*AI That Discovers Why a System Is Failing*)  
**Verification Baseline:** `64 / 64` automated tests passing (local + fresh clean-clone Python 3.12 environment)

---

## 1. Architectural Defence

CausalTwin is structured around **strict separation of concerns** and a **single authoritative SCM**:

1. **Data & Schema Layer (`backend/data/`):**
   - `schema.py` defines the 7-variable physical domain (`DATASET_SCHEMA`), shared defaults, and `validate_dataset()`.
   - `generator.py` delegates directly to `sample_exogenous_state()` and `IndustrialSCM.simulate()` (via a lazy import that avoids package-level circular imports). This guarantees zero drift between observational dataset generation and interventional simulation.
2. **Causal Inference Layer (`backend/causal/`):**
   - **Topology (`graph.py`, `validation.py`):** Wraps `networkx.DiGraph` with cycle rollback, topological ordering, explicit provenance (`reference` vs. `estimated`), and observational collider-aware screening.
   - **Discovery (`independence.py`, `discovery.py`):** Order-independent PC-Stable + Meek R1–R3 operating strictly on observational DataFrames without access to the reference DAG.
   - **Interventions & Effects (`intervention.py`, `effects.py`):** Pearl `do(X = x)` graph surgery with common random numbers, ATE, relative risk reduction, paired percentile bootstrap CIs, and observational conditioning contrast.
   - **Counterfactuals (`counterfactual.py`):** Unit-level Pearl 3-step `Abduction -> Action -> Prediction` with analytical continuous noise inversion, Bayesian posterior failure-noise sampling, and boundary-censoring detection.
   - **Diagnosis & Recommendations (`diagnosis.py`):** Side-by-side observational vs. causal driver evidence, per-machine structural log-odds decomposition, high-risk alerts, and ranked interventions with operational caveats.
3. **API & Dashboard Layer (`backend/api/`, `dashboard/`):**
   - FastAPI (`app.py`, `schemas.py`) exposes 14 Pydantic-validated REST endpoints and mounts `dashboard/` statically at `/`.
   - `dashboard/` (`index.html`, `styles.css`, `app.js`) renders 7 interactive Plotly views connected 100% to live API endpoints (zero hardcoded results).
4. **Experiments Layer (`backend/experiments/`):**
   - `benchmarks.py` and `demos.py` provide deterministic, reproducible CLI harnesses for all reported metrics and scenarios.

---

## 2. Algorithmic & Mathematical Defence

### 2.1 PC-Stable + Meek Orientation Rules (R1–R3)
- **Correlation precomputation:** Computes the `(d, d)` Pearson or rank-transformed Spearman correlation matrix once per discovery call.
- **Partial correlation via precision matrix:** For subset $S = [x, y, *Z]$, computes $P = R_S^{-1}$ (falling back to `np.linalg.pinv` when `cond(R_S) > 1e12`), then $r_{xy|Z} = -P_{01} / \sqrt{P_{00}P_{11}}$ with positive-diagonal guards.
- **Fisher-Z test:** $z = \sqrt{n - |Z| - 3}\,\operatorname{arctanh}(r)$, two-sided p-value $2(1 - \Phi(|z|))$.
- **Order independence:** Freezes adjacency lists at the start of each conditioning level $|S| = \ell$.
- **Honest orientation:** Conflicting v-structures or cycle-inducing proposals are never arbitrarily forced; they stay undirected in `conflicted_edges` / `uncertain_edges`.

### 2.2 Structural Causal Model & `do(X = x)` Graph Surgery
- Topological order: $(A, M, P) \to L \to V \to T \to F$ with 16 directed edges and nonlinear physical mechanisms (power-law seal wear, exponential boundary-friction vibration, quadratic dry-friction heating, load-lubrication interaction, and piecewise-quadratic/hinge failure overload hazards).
- Under `do(X = x)`: incoming edges to $X$ are severed (`build_mutilated_graph`), $X := x$, and descendants are recomputed using identical `ExogenousState` draws, ensuring $\max |V_{\text{unaffected}}^{\text{do}} - V_{\text{unaffected}}^{\text{base}}| = 0.0$.

### 2.3 Pearl 3-Step Unit-Level Counterfactuals
- **Abduction:**
  - Continuous residuals: $\hat{\varepsilon}_L = L_{\text{obs}} - \mu_L(A, M, P)$, $\hat{\varepsilon}_V = V_{\text{obs}} - \mu_V(A, L, P, M)$, $\hat{\varepsilon}_T = T_{\text{obs}} - \mu_T(P, L, V, A)$.
  - Binary posterior: Importance-weights $\varepsilon_F \sim \mathcal{N}(0, 0.35^2)$ by $P(F_{\text{obs}} \mid \eta_{\text{obs}}, \varepsilon_F)$ and draws exact conditional $U_F \mid (F_{\text{obs}}, \varepsilon_F)$ from $\text{Uniform}(0, p_F)$ (if $F_{\text{obs}}=1$) or $\text{Uniform}(p_F, 1)$ (if $F_{\text{obs}}=0$).
- **Action & Prediction:** Applies `do(X = x)`, propagates forward with abducted noise, and computes $P(F_{\text{do}(X=x)} = 1 \mid \text{evidence})$ with a 400-replicate bootstrap 95% CI over posterior draws.

### 2.4 Core Mathematical Assumptions
1. **Causal Markov & Faithfulness** (PC-Stable discovery).
2. **Causal Sufficiency** (no hidden confounders among the 7 variables).
3. **Acyclicity & Static Cross-Sectional Snapshots** (no simultaneous or lagged feedback cycles).
4. **Known Reference Structural Equations** (`model_source="reference_scm"`) for interventional and counterfactual evaluation.
5. **Additive Noise Invariance** under intervention for continuous sensors (with explicit boundary-censoring flags when clipped).

---

## 3. Experimental Validation Summary

All results are measured on Apple M4 Pro (14 cores, 48 GB RAM, Python 3.12.16) via `.venv/bin/python -m backend.experiments.benchmarks`:
- **Causal Discovery (separate from prediction):** `n = 10,000` (5 seeds, `spearman_fisher_z`) → Precision `1.000`, Recall `0.688`, F1 `0.815`, Orientation Accuracy `0.625–0.875`. At `n = 50,000` → Recall `0.813`, F1 `0.867` (`pearson_fisher_z`: `0.897`).
- **Intervention CI Coverage:** 30 trials × 5 levers (`n = 2,000`, `n_bootstrap = 200`) vs. `n = 200,000` true ATE → mean empirical 95% CI coverage **`92.7%`**, `|Bias| <= 0.0012`, `RMSE <= 0.0049`.
- **Counterfactual Axioms (30 machines):** Identity sensor error `0.0`, exact outcome recovery `100%`, upstream invariance error `0.0`.
- **Failure Prediction Calibration (`n = 10,000`):** ROC-AUC `0.8574`, PR-AUC `0.3913`, Brier `0.0507`, 10-bin ECE `0.0049`.
- **Performance (`50,000` rows):** Generation `4.65 ms`, PC-Stable `35.75 ms`, Intervention + 300 bootstrap `48.79 ms`; unit-level counterfactual `3.28 ms` mean.

---

## 4. What Is Genuinely Implemented vs. Planned

| Capability | Status | Evidence |
| :--- | :---: | :--- |
| Synthetic 7-variable nonlinear SCM + schema validation | **Implemented & Verified** | `backend/data/`, 18 unit tests |
| Reference DAG + observational collider-aware screening | **Implemented & Verified** | `backend/causal/graph.py`, `validation.py` |
| Order-independent PC-Stable + Meek R1–R3 discovery | **Implemented & Verified** | `backend/causal/discovery.py`, `independence.py` |
| `do(X = x)` interventions + ATE + paired bootstrap 95% CIs | **Implemented & Verified** | `backend/causal/intervention.py`, `effects.py` |
| Unit-level Pearl 3-step counterfactuals + censoring flags | **Implemented & Verified** | `backend/causal/counterfactual.py` |
| Failure diagnosis & ranked recommendations with caveats | **Implemented & Verified** | `backend/causal/diagnosis.py` |
| 14-endpoint FastAPI API + 7-view Plotly dark dashboard | **Implemented & Verified** | `backend/api/`, `dashboard/` |
| Reproducible benchmarks & 3 live demo scenarios | **Implemented & Verified** | `backend/experiments/`, 64/64 tests |
| Temporal/lagged causal discovery (PCMCI / feedback loops) | **Planned (Future)** | Out of scope for static snapshot v1.0 |
| Nonlinear kernel CI tests (KCI/HSIC) & domain tier constraints | **Planned (Future)** | Documented in `docs/KNOWN_LIMITATIONS.md` |
| Learned SCMs calibrated on live industrial plant telemetry | **Planned (Future)** | Current release is synthetic-SCM validated |
| Persistent database storage & vendored offline Plotly.js | **Planned (Future)** | Currently in-memory `SessionState` + CDN |
