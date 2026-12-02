# CausalTwin — Hackathon Demonstration Guide

**Reproducible CLI Demo Runner:** `.venv/bin/python -m backend.experiments.demos`  
**Live Dashboard URL:** `http://127.0.0.1:8000/`

---

## 1. Startup Commands

From `/Users/nayanjain/Developer/CausalTwin`:

```bash
# 1. Start the FastAPI backend (also serves the interactive dashboard at /)
.venv/bin/uvicorn backend.api.app:app --host 127.0.0.1 --port 8000 --reload
```

Open **`http://127.0.0.1:8000/`** in a web browser.

*(Optional)* Serve the static frontend separately on port `3000`:
```bash
python3 -m http.server 3000 --directory dashboard
```

---

## 2. Live Dashboard Walkthrough Checklist

1. **Overview (A):** Confirm the sidebar shows **API Online**, then click **Generate Default Fleet (5,000 machines)** to populate live KPIs, health tiers, and high-risk alerts.
2. **Data Analysis (B):** Preview validated observations, toggle **Failures only**, or upload a custom CSV to demonstrate schema validation.
3. **Causal Graph (C):** Inspect the **Reference Ground-Truth DAG** (`provenance=reference`), then switch to **Estimated CPDAG (PC-Stable)** (`provenance=estimated`) to show honest undirected/uncertain edges and post-hoc precision/recall/F1.
4. **Failure Diagnosis (D):** Compare marginal/partial observational correlations against structural causal parent roles; inspect per-machine structural log-odds contributions.
5. **Intervention Simulator (E):** Adjust levers (`temperature`, `vibration`, `lubrication_level`, `operating_pressure`, `maintenance_quality`), run **Simulate Intervention** (highlighting the observational vs. interventional contrast and `unaffected_max_abs_diff = 0.0`), and click **Compare Standard Scenarios**.
6. **Counterfactual Analysis (F):** Click **Pick High-Risk / Failed Machine**, choose a hypothetical intervention, and inspect factual vs. counterfactual outcomes, sensor deltas, abducted noise, and 95% MC uncertainty bounds.
7. **Recommendations (G):** Click **Compute Ranked Recommendations** to show ranked interventions with 95% CIs and explicit operational limitations.

---

## 3. Three Reproducible Demonstration Scenarios

All figures below were computed live via `.venv/bin/python -m backend.experiments.demos` (`n_samples = 5,000`, `seed = 42`, `n_bootstrap = 300`, `n_mc_samples = 2,000`) — nothing is hardcoded into the application.

### Scenario 1: High-Temperature Machine Degradation
- **Initial Machine Condition:** `T = 114.0 °C`, `V = 4.9 mm/s`, `L = 0.44`, `P = 8.8 bar`, `M = 0.52`, `Age = 14.5 yr`, `Observed F = 1`
- **Structural Failure Risk:** **`84.08%`** (`critical`)
- **Causal Explanation:** Primary driver is **`temperature`** (`+2.83` log-odds contribution), triggering **Thermal overload (`114.0 °C > 95 °C`)** and **Overpressure (`8.80 bar > 8.5 bar`)**.
- **Fleet Intervention Comparison (baseline `6.94%`):**
  1. `Active Cooling (65 °C)`: ATE `-5.78%` (`95% CI: [-6.46%, -5.22%]`), Relative Risk Reduction **`83.29%`** (`[79.26%, 87.14%]`)
  2. `Reduce Pressure (4.5 bar)`: ATE `-5.14%` (`95% CI: [-5.82%, -4.54%]`), Relative Risk Reduction **`74.06%`** (`[69.13%, 79.15%]`)
  3. `Replenish Lubrication (0.90)`: ATE `-4.28%` (`95% CI: [-4.82%, -3.74%]`), Relative Risk Reduction **`61.67%`** (`[56.04%, 66.26%]`)
- **Unit-Level Counterfactual (`do(temperature = 65.0)`):**
  - Factual outcome `1` (`83.27%` structural) → Counterfactual failure probability **`4.70%`** (`95% MC CI: [3.85%, 5.65%]`).
  - Upstream sensors (`vibration`, `lubrication_level`, `operating_pressure`, `maintenance_quality`, `machine_age`) remain strictly unchanged (`delta = 0.0`).

### Scenario 2: Poor Lubrication and Increased Vibration
- **Initial Machine Condition:** `T = 98.5 °C`, `V = 7.4 mm/s`, `L = 0.22`, `P = 6.6 bar`, `M = 0.18`, `Age = 9.2 yr`, `Observed F = 1`
- **Structural Failure Risk:** **`71.89%`** (`critical`)
- **Causal Explanation:** Primary direct driver is **`vibration`** (`+1.59` log-odds), compounded by **Thermal overload (`98.5 °C`)** and **Lubricant starvation (`0.22 < 0.35`)**. Low `maintenance_quality` (`0.18`) acts 100% indirectly upstream by degrading lubrication and raising vibration.
- **Fleet Intervention Comparison (baseline `6.94%`):**
  1. `Active Vibration Damping (1.5 mm/s)`: ATE `-4.96%` (`[-5.57%, -4.35%]`), RR **`71.47%`** (`[66.86%, 75.65%]`)
  2. `Replenish Lubrication (0.90)`: ATE `-4.28%` (`[-4.82%, -3.74%]`), RR **`61.67%`** (`[56.04%, 66.26%]`)
  3. `Upgrade Maintenance (0.95)`: ATE `-4.00%` (`[-4.54%, -3.47%]`), RR **`57.64%`** (`[52.34%, 62.64%]`)
- **Unit-Level Counterfactual (`do(lubrication_level = 0.90)`):**
  - Propagates downstream: `vibration` drops `-2.731 mm/s` (`7.40 → 4.67`) and `temperature` drops `-30.686 °C` (`98.50 → 67.81`).
  - Counterfactual failure probability drops from factual `1` (`70.99%` structural) to **`4.80%`** (`95% MC CI: [3.85%, 5.80%]`).

### Scenario 3: Multi-Factor Compounding Stress
- **Initial Machine Condition:** `T = 109.0 °C`, `V = 6.8 mm/s`, `L = 0.30`, `P = 10.2 bar`, `M = 0.25`, `Age = 16.5 yr`, `Observed F = 1`
- **Structural Failure Risk:** **`91.88%`** (`critical`) — all 4 physical hazard thresholds active simultaneously.
- **Causal Explanation:** Driven by compounding `temperature` (`+2.05`), `vibration` (`+1.17`), `operating_pressure` (`+0.43`), `machine_age` (`+0.33`), and `lubrication_level` (`+0.11`), aggravated upstream by low `maintenance_quality` (`0.25`).
- **Fleet Intervention Comparison (baseline `6.94%`):**
  1. `Combined Maintenance + Pressure`: ATE `-6.16%` (`[-6.86%, -5.56%]`), RR **`88.76%`** (`[85.36%, 92.33%]`)
  2. `Active Cooling Only (65 °C)`: ATE `-5.78%` (`[-6.46%, -5.22%]`), RR **`83.29%`** (`[79.26%, 87.14%]`)
  3. `Pressure Derating Only (4.5 bar)`: ATE `-5.14%` (`[-5.82%, -4.54%]`), RR **`74.06%`** (`[69.13%, 79.15%]`)
  4. `Lubrication Only (0.90)`: ATE `-4.28%` (`[-4.82%, -3.74%]`), RR **`61.67%`** (`[56.04%, 66.26%]`)
- **Unit-Level Counterfactual (`do(maintenance_quality = 0.95, operating_pressure = 4.5)`):**
  - Propagates through the entire chain: `lubrication_level` `+0.474` (`0.30 → 0.774`), `vibration` `-5.150 mm/s` (`6.80 → 1.65`), `temperature` `-53.528 °C` (`109.0 → 55.47`).
  - Counterfactual failure probability drops from factual `1` (`91.35%` structural) to **`0.70%`** (`95% MC CI: [0.35%, 1.05%]`).
