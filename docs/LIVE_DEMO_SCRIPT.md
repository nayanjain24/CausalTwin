# CausalTwin — 5-Minute Live Demonstration Script

**Competition:** SpectoV SNH'26 — SNH-AI-01 (*AI That Discovers Why a System Is Failing*)  
**Target Duration:** 5 minutes (300 seconds)  
**Dashboard URL:** `http://127.0.0.1:8000/`

---

## Pre-Demo Startup Commands

Run 1 minute before presenting from `/Users/nayanjain/Developer/CausalTwin`:

```bash
.venv/bin/uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
```

Verify the browser opens **`http://127.0.0.1:8000/`** and the sidebar status pill shows **API Online**.

---

## Minute-by-Minute Live Script

### 0:00 – 0:40 | 1. Introduce the Problem
- **Talking point:** *"Traditional predictive maintenance models tell operators that a machine is likely to fail, but they rely on statistical correlations—conflating downstream symptoms like high temperature with upstream root causes like poor lubrication or maintenance. CausalTwin separates observational discovery, interventional what-if simulation, and unit-level counterfactuals."*
- **Action:** Point to the dark industrial dashboard header and live **API Online** status badge on **Overview (A)**.

### 0:40 – 1:15 | 2. Generate Industrial Machine Data
- **Action:** Click **Generate Default Fleet (5,000 machines)** on Overview (or open **Data Analysis (B)** and click **Generate & Validate Dataset**).
- **Talking point:** *"Every dataset is generated from a single authoritative 7-variable nonlinear Structural Causal Model and passes strict schema validation—checking physical bounds, dtypes, and missing values. We immediately see total machines analysed, observed failure rate (~6.8%), health tier distribution, and top high-risk alerts."*

### 1:15 – 2:00 | 3. Display & Compare the Causal Graph
- **Action:** Click **Causal Graph (C)**.
  1. Show the **Reference Ground-Truth DAG** (`provenance=reference`, 7 nodes, 16 directed edges) and select `maintenance_quality` in the variable inspector to show that it has **no direct edge to failure**—it acts 100% indirectly via `lubrication_level` and `vibration`.
  2. Click **Estimated CPDAG (PC-Stable)** (`provenance=estimated`).
- **Talking point:** *"Crucially, causal discovery never sees the ground-truth graph. PC-Stable achieves 100% skeleton precision and ~68.8% recall at 10,000 rows, and honestly marks unidentifiable or conflicted edge directions as dashed uncertain edges instead of guessing."*

### 2:00 – 2:45 | 4. Explain a Suspected Failure
- **Action:** Click **Failure Diagnosis (D)** (or click **Diagnose** on the top high-risk machine in Overview).
- **Talking point:** *"Here we explicitly separate observational Spearman and partial correlations from causal parent roles. For this specific high-risk machine, we decompose its structural failure log-odds across temperature, vibration, pressure, lubrication, and age, flagging active physical thresholds like thermal overload (>95 °C) or lubricant starvation (<0.35)."*

### 2:45 – 3:40 | 5. Intervene on Lubrication / Temperature & Compare Outcomes
- **Action:** Click **Intervention Simulator (E)**.
  1. Enable **`temperature = 65.0`** (or **`lubrication_level = 0.90`**) and click **Simulate Intervention**.
  2. Point out the **Observational vs. Interventional Contrast** banner and **`unaffected_max_abs_diff = 0.0`**.
  3. Click **Compare Standard Scenarios**.
- **Talking point:** *"This uses Pearl's `do`-operator graph surgery: incoming edges to the intervened sensor are cut, upstream variables stay bit-for-bit invariant, and only downstream descendants recompute. Notice how observational filtering underestimates post-intervention risk because of confounding. Across all scenarios, we compute ATE, relative risk reduction, and paired 95% bootstrap confidence intervals."*

### 3:40 – 4:30 | 6. Demonstrate a Counterfactual & Explain Uncertainty
- **Action:** Click **Counterfactual Analysis (F)**.
  1. Click **Pick High-Risk / Failed Machine**.
  2. Choose **`lubrication_level = 0.90`** (or `temperature = 65.0`) and click **Run Counterfactual Analysis**.
- **Talking point:** *"Using Pearl's 3-step Abduction → Action → Prediction, we invert this specific machine's unobserved noise terms, apply the hypothetical intervention, and recompute its counterfactual sensors and failure probability with a 95% Monte Carlo uncertainty interval. We also explicitly surface assumptions and boundary-censoring warnings."*

### 4:30 – 5:00 | 7. Recommendations & Engineering Contribution
- **Action:** Click **Recommendations (G)** and click **Compute Ranked Recommendations**.
- **Talking point:** *"Finally, we rank supported interventions by estimated relative risk reduction with 95% CIs and explicit operational limitations—never presenting synthetic model estimates as established field facts. Everything runs in milliseconds, is backed by 64 passing automated tests, and is fully reproducible."*

---

## Fallback Instructions (If Browser / Network Is Unavailable)

If the live browser UI or Plotly CDN is unavailable during judging, run the exact same live calculations from the terminal:

```bash
# 1. Run all 3 reproducible industrial demonstration scenarios (diagnosis + interventions + counterfactuals)
.venv/bin/python -m backend.experiments.demos

# 2. Run the full benchmark suite (discovery, CI coverage, counterfactual axioms, prediction, performance)
.venv/bin/python -m backend.experiments.benchmarks

# 3. Verify all 64 automated tests pass
.venv/bin/pytest -v
```
