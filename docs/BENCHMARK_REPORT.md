# CausalTwin — Benchmark & Validation Report

**Reproducible Runner:** `.venv/bin/python -m backend.experiments.benchmarks`  
**Source Module:** `backend/experiments/benchmarks.py`  
**Date:** 2026-12-02

---

## 1. Hardware & Software Environment

| Property | Value |
| :--- | :--- |
| CPU | Apple M4 Pro (14 cores) |
| RAM | 48 GB (`51,539,607,552` bytes) |
| OS | macOS 27.2.1 (Build `26B131`, arm64) |
| Python | 3.12.16 (`.venv`) |
| Key Libraries | `numpy 2.5.5`, `pandas 3.1.2`, `scipy 1.18.1`, `networkx 3.7`, `fastapi 0.165.0`, `uvicorn 0.55.0`, `pytest 9.2.0` |

All metrics below are **actual measured outputs** from `backend/experiments/benchmarks.py` against the documented 7-variable, 16-edge synthetic industrial SCM (`docs/CAUSAL_GROUND_TRUTH.md`). Causal discovery evaluation is strictly separated from failure prediction evaluation.

---

## 2. Causal Graph Recovery Benchmark (Observational PC-Stable)

Evaluated strictly post-hoc against the 16-edge reference DAG (`alpha = 0.01`). Discovery never accesses the reference DAG.

### 2.1 Sample-Size Scaling (`seed = 42`)

| Sample Size ($n$) | Independence Test | Discovered | TP | FP | Missed | Precision | Recall | F1 | Orientation Accuracy | Orientation Recall | Undirected | Uncertain | Runtime (ms) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `1,000` | `spearman_fisher_z` | 6 | 6 | 0 | 10 | 1.000 | 0.375 | 0.545 | 0.667 | 0.125 | 3 | 1 | 5.60 |
| `1,000` | `pearson_fisher_z` | 8 | 8 | 0 | 8 | 1.000 | 0.500 | 0.667 | 0.667 | 0.125 | 5 | 3 | 5.70 |
| `10,000` | `spearman_fisher_z` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 0.625 | 0.313 | 3 | 3 | 14.41 |
| `10,000` | `pearson_fisher_z` | 9 | 9 | 0 | 7 | 1.000 | 0.563 | 0.720 | 0.714 | 0.313 | 2 | 2 | 9.04 |
| `50,000` | `spearman_fisher_z` | 14 | 13 | 1 | 3 | 0.929 | 0.813 | 0.867 | 0.846 | 0.688 | 0 | 1 | 36.26 |
| `50,000` | `pearson_fisher_z` | 13 | 13 | 0 | 3 | 1.000 | 0.813 | 0.897 | 0.917 | 0.688 | 1 | 2 | 15.65 |

### 2.2 Multi-Seed Stability (`n = 10,000`, `spearman_fisher_z`, `alpha = 0.01`)

| Seed | Discovered | TP | FP | Missed | Precision | Recall | F1 | Orientation Accuracy | Undirected | Uncertain | Runtime (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `42` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 0.625 | 3 | 3 | 14.41 |
| `101` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 0.700 | 1 | 0 | 14.85 |
| `202` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 0.700 | 1 | 1 | 12.54 |
| `303` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 0.875 | 3 | 3 | 13.73 |
| `404` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 0.778 | 2 | 2 | 15.41 |

**Observation:** Skeleton recovery is invariant across all 5 seeds (`TP = 11, FP = 0, F1 = 0.815`), while orientation accuracy ranges from `0.625` to `0.875` (mean `0.736`) due to finite-sample separating-set sensitivity around the rare binary `failure` outcome.

---

## 3. Intervention-Effect Estimation & 95% CI Coverage Benchmark

True population ATE is computed via high-precision reference simulation (`n = 200,000`). Each intervention is then estimated across `30` independent random seeds (`n = 2,000`, `n_bootstrap = 200`, `ci_level = 0.95`).

| Intervention `do(X = x)` | True Population ATE | Mean Estimated ATE | Bias | RMSE | Empirical 95% CI Coverage | Mean 95% CI Width |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `temperature = 65.0` | `-0.0561` | `-0.0551` | `+0.0011` | `0.0048` | **93.3%** (`28/30`) | `0.0198` |
| `lubrication_level = 0.90` | `-0.0411` | `-0.0407` | `+0.0005` | `0.0049` | **86.7%** (`26/30`) | `0.0168` |
| `vibration = 1.5` | `-0.0480` | `-0.0476` | `+0.0004` | `0.0046` | **93.3%** (`28/30`) | `0.0188` |
| `operating_pressure = 4.5` | `-0.0485` | `-0.0483` | `+0.0001` | `0.0049` | **93.3%** (`28/30`) | `0.0189` |
| `maintenance_quality = 0.95` | `-0.0369` | `-0.0358` | `+0.0012` | `0.0045` | **96.7%** (`29/30`) | `0.0163` |

**Mean empirical 95% CI coverage across all 5 levers:** **`92.7%`** (`139/150` trials; expected Monte Carlo sampling band for 30 trials at nominal 95% is ~87%–100%), with near-zero bias (`|bias| <= 0.0012`).

---

## 4. Counterfactual Consistency Benchmark

Evaluated on `30` observed machines (15 failed, 15 normal) using `run_counterfactual(..., n_mc_samples=500)`:

| Axiom / Metric | Measured Result |
| :--- | :---: |
| Identity axiom (`do(L = L_obs)`): max continuous sensor error | **`0.0`** |
| Identity axiom: exact factual outcome recovery rate | **`100.0%` (`30/30`)** |
| Upstream / non-descendant invariance (`do(T = 55 °C)`): max error | **`0.0`** |
| Beneficial intervention (`do(T = 55 °C)`): mean `P(F_cf=1) - F_factual` | **`-0.4663`** |
| Adverse intervention (`do(T = 130 °C)`): mean `P(F_cf=1) - F_factual` | **`+0.4807`** |

---

## 5. Failure Prediction & Calibration Performance (Separate from Discovery)

Evaluated on a held-out synthetic fleet (`n = 10,000`, `seed = 2026`, failure rate `6.76%`) using structural reference-SCM failure probabilities (`compute_row_structural_probabilities`):

| Metric | Measured Value |
| :--- | :---: |
| ROC-AUC | **`0.8574`** |
| PR-AUC (Average Precision) | **`0.3913`** (baseline prevalence: `0.0676`) |
| Brier Score | **`0.0507`** |
| Log-Loss (Binary Cross-Entropy) | **`0.1834`** |
| Expected Calibration Error (ECE, 10 bins) | **`0.0049`** |
| Precision / Recall / F1 at threshold `0.50` | `0.6736` / `0.1435` / `0.2366` |
| Precision / Recall / F1 at threshold `0.25` | `0.4331` / `0.3447` / `0.3839` |

*Note:* Because true failures include irreducible unobserved micro-fault noise ($\varepsilon_F \sim \mathcal{N}(0, 0.35^2)$) and Bernoulli realization variance, `ROC-AUC = 0.857` and `ECE = 0.0049` represent near-Bayes-optimal calibration for this stochastic process.

---

## 6. Performance Measurements

### 6.1 Core Engine Scaling (`1,000` → `50,000` Observations)

| Sample Size ($n$) | Data Generation + Validation | PC-Stable Discovery (`spearman_fisher_z`) | Intervention + 300 Bootstrap CIs |
| :---: | :---: | :---: | :---: |
| `1,000` | `0.53 ms` | `5.35 ms` | `3.12 ms` |
| `10,000` | `1.26 ms` | `13.62 ms` | `11.40 ms` |
| `50,000` | `4.65 ms` | `35.75 ms` | `48.79 ms` |

- **Unit-level Pearl Counterfactual (`n_mc_samples = 2,000`, 10 runs):** mean **`3.28 ms`**, p95 **`3.44 ms`**.

### 6.2 FastAPI Endpoint & Dashboard Asset Latencies (In-Process ASGI, `n = 10,000` active dataset)

| Endpoint | HTTP Status | Latency (ms) | Payload Size |
| :--- | :---: | :---: | :---: |
| `GET /` (`dashboard/index.html`) | `200` | `7.28 ms` | `24.1 KB` |
| `GET /styles.css` | `200` | `1.12 ms` | `11.9 KB` |
| `GET /app.js` | `200` | `0.77 ms` | `52.1 KB` |
| `GET /api/health` | `200` | `0.72 ms` | `217 B` |
| `POST /api/data/generate` (`n = 10,000`) | `200` | `3.45 ms` | `5.9 KB` |
| `GET /api/overview` | `200` | `39.09 ms` | `6.0 KB` |
| `GET /api/graph/reference` | `200` | `63.71 ms` | `8.4 KB` |
| `POST /api/graph/discover` (`n = 10,000`) | `200` | `158.80 ms` | `4.1 KB` |
| `GET /api/diagnosis` | `200` | `39.01 ms` | `11.9 KB` |
| `POST /api/interventions/simulate` (`n = 5,000`) | `200` | `8.43 ms` | `2.8 KB` |
| `POST /api/counterfactual` (`n_mc = 2,000`) | `200` | `4.27 ms` | `2.2 KB` |
| `POST /api/recommendations` (`n = 5,000`) | `200` | `40.83 ms` | `5.0 KB` |
