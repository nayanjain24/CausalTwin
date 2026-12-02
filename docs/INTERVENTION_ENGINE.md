# CausalTwin — Causal Intervention Engine

**Modules:**
- `backend/causal/intervention.py` — Reference Structural Causal Model (`IndustrialSCM`), Pearl's `do(X = x)` graph-surgery operator, shared exogenous sampling (`sample_exogenous_state`), and strict input validation.
- `backend/causal/effects.py` — Average Treatment Effect (ATE), risk reduction percentage, paired bootstrap confidence intervals, multi-scenario comparison, and observational conditioning contrast.

---

## 1. Structural Causal Model (SCM) & `do`-Operator

The intervention engine implements Pearl's **graph-surgery (`do`-operator)** semantics on the documented synthetic industrial failure SCM (`docs/CAUSAL_GROUND_TRUTH.md`, `model_source="reference_scm"`).

Supported intervention targets (`INTERVENABLE_VARIABLES`):
- `temperature` $\in [20.0, 150.0]$ °C
- `vibration` $\in [0.1, 25.0]$ mm/s
- `lubrication_level` $\in [0.05, 1.0]$ ratio
- `operating_pressure` $\in [1.0, 12.0]$ bar
- `maintenance_quality` $\in [0.0, 1.0]$ score

(`machine_age` is treated as a non-intervenable asset property, and `failure` is the outcome variable.)

### How `do(X = x)` Works
1. **Common Random Numbers (Paired Exogenous State):** `sample_exogenous_state(n_samples, seed)` draws the exogenous root variables (`machine_age`, `maintenance_quality`, `operating_pressure`) and all independent structural noise terms ($\varepsilon_L, \varepsilon_V, \varepsilon_T, \varepsilon_F, U_F$) using the exact same RNG sequence as `generate_industrial_dataset()`.
2. **Graph Surgery (Mutilated DAG):** Incoming edges to each intervened variable $X$ are removed, constructing `mutilated_graph`.
3. **Equation Replacement:** The structural equation $f_X(\text{Pa}(X), \varepsilon_X)$ is replaced by the constant setpoint $X := x$.
4. **Topological Downstream Recomputation:** All descendants of $X$ are recomputed in topological order (`lubrication_level` $\to$ `vibration` $\to$ `temperature` $\to$ `failure`) using the same exogenous noise draws, while all upstream and non-descendant variables remain bit-for-bit unchanged.

---

## 2. Causal Effect Definitions & Confidence Intervals

For any intervention `do(X = x)` evaluated on $n$ paired observations $(F_i^{\text{base}}, F_i^{\text{do}})$:

- **Baseline Failure Probability:** $\hat{P}(F = 1) = \frac{1}{n} \sum_{i=1}^n F_i^{\text{base}}$
- **Interventional Failure Probability:** $\hat{P}(F = 1 \mid \text{do}(X = x)) = \frac{1}{n} \sum_{i=1}^n F_i^{\text{do}}$
- **Average Treatment Effect (ATE):**
  $$\widehat{\text{ATE}} = \hat{P}(F = 1 \mid \text{do}(X = x)) - \hat{P}(F = 1)$$
  *(Negative ATE indicates a reduction in failure probability.)*
- **Risk Reduction Percentage:**
  $$\widehat{\text{RR}}\% = \frac{\hat{P}(F = 1) - \hat{P}(F = 1 \mid \text{do}(X = x))}{\hat{P}(F = 1)} \times 100\%$$

### Confidence Interval Methodology
Confidence intervals are estimated via **paired percentile nonparametric bootstrap** (`n_bootstrap = 500`, `ci_level = 0.95` by default). In each bootstrap replicate, $n$ paired unit indices are resampled with replacement from $(F_i^{\text{base}}, F_i^{\text{do}})$, recomputing baseline probability, interventional probability, ATE, and risk reduction %. The 2.5th and 97.5th percentiles form the 95% CI.

---

## 3. Actual Experimental Results (`n = 10,000`, `seed = 42`, `n_bootstrap = 500`)

### 3.1 Multi-Scenario Intervention Comparison

Baseline failure probability across all scenarios: **`0.0677` (`6.77%`)**.

| Scenario | Intervention | Interventional $P(F=1)$ | ATE | ATE 95% CI | Risk Reduction % | RR 95% CI | Unaffected Max Diff |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Combined (Maint + Press) | `maintenance_quality=0.95, operating_pressure=4.5` | `0.0106` | `-0.0571` | `[-0.0614, -0.0527]` | **84.34%** | `[81.71%, 86.76%]` | `0.0` |
| Lower Temperature | `temperature=65.0` | `0.0139` | `-0.0538` | `[-0.0582, -0.0495]` | **79.47%** | `[76.43%, 82.51%]` | `0.0` |
| Reduce Pressure | `operating_pressure=4.5` | `0.0213` | `-0.0464` | `[-0.0505, -0.0421]` | **68.54%** | `[64.82%, 72.26%]` | `0.0` |
| Reduce Vibration | `vibration=1.5` | `0.0219` | `-0.0458` | `[-0.0497, -0.0416]` | **67.65%** | `[63.99%, 71.10%]` | `0.0` |
| Improve Lubrication | `lubrication_level=0.90` | `0.0281` | `-0.0396` | `[-0.0433, -0.0357]` | **58.49%** | `[54.94%, 62.30%]` | `0.0` |
| Improve Maintenance | `maintenance_quality=0.95` | `0.0311` | `-0.0366` | `[-0.0398, -0.0327]` | **54.06%** | `[50.11%, 57.55%]` | `0.0` |

### 3.2 Downstream Propagation Verification

| Scenario | Downstream Mean Shifts (`do` − `baseline`) |
| :--- | :--- |
| Lower Temperature (`65.0 °C`) | `failure`: `-0.0538` (upstream sensors unchanged) |
| Reduce Vibration (`1.5 mm/s`) | `temperature`: `-2.83 °C`, `failure`: `-0.0458` |
| Improve Lubrication (`0.90`) | `vibration`: `-0.49 mm/s`, `temperature`: `-6.30 °C`, `failure`: `-0.0396` |
| Improve Maintenance (`0.95`) | `lubrication_level`: `+0.148`, `vibration`: `-0.62 mm/s`, `temperature`: `-5.28 °C`, `failure`: `-0.0366` |
| Reduce Pressure (`4.5 bar`) | `lubrication_level`: `+0.018`, `vibration`: `-0.66 mm/s`, `temperature`: `-7.77 °C`, `failure`: `-0.0464` |

### 3.3 Observational Conditioning vs. Interventional `do(X = x)`

On the same 10,000-observation dataset (`seed = 42`):
- **Observational filtering** $P(F = 1 \mid T \in [63, 67]^\circ\text{C})$: **`0.0091`** (`0.91%`, $n = 770$)
- **Interventional** $P(F = 1 \mid \text{do}(T = 65^\circ\text{C}))$: **`0.0139`** (`1.39%`)

Observational conditioning underestimates post-intervention failure risk by ~35% because machines that *naturally* operate near 65°C also tend to have lower pressure, lower vibration, better lubrication, and younger age. Forcing temperature to 65°C via an external cooling intervention does **not** alter those upstream confounders.

---

## 4. Assumptions & Limitations

1. **Known Structural Equations (`reference_scm`):** Interventional estimates rely on the documented synthetic SCM. Observational causal discovery (`backend/causal/discovery.py`) alone does **not** identify structural equations or interventional effects.
2. **Idealized Hard Interventions:** `do(X = x)` sets $X$ to an exact constant across the fleet without actuator lag, partial compliance, or cost constraints.
3. **Simulation Uncertainty Only:** Paired bootstrap confidence intervals capture finite-sample Monte Carlo and Bernoulli outcome variance, not structural model misspecification or unmodeled confounders.
4. **Static Snapshot Semantics:** Time-lagged feedback loops and multi-step degradation trajectories are not modeled in this steady-state SCM.
