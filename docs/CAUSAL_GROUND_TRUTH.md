# CausalTwin — Causal Ground Truth Specification

**Component:** Synthetic Industrial Failure Data Generator (`backend/data/generator.py`)  
**Purpose:** Reference Structural Causal Model (SCM) for validating future causal discovery, root-cause attribution, and counterfactual intervention engines.

---

## 1. System Model

The synthetic dataset models steady-state operational telemetry and failure outcomes for a fleet of industrial rotating machines (e.g., hydraulic pumps / compressors). Each row represents an independent machine observation characterized by seven variables: three exogenous operating/asset factors, three coupled physical state indicators, and one binary failure outcome.

### Variable Schema & Valid Ranges

| Variable | Symbol | Unit | Valid Range | Role in DAG |
| :--- | :---: | :--- | :--- | :--- |
| `machine_age` | $A$ | years | $[0.0, 20.0]$ | Exogenous root cause |
| `maintenance_quality` | $M$ | score | $[0.0, 1.0]$ | Exogenous root cause (actionable lever) |
| `operating_pressure` | $P$ | bar | $[1.0, 12.0]$ | Exogenous root cause (process load) |
| `lubrication_level` | $L$ | ratio | $[0.05, 1.0]$ | Intermediate physical state |
| `vibration` | $V$ | mm/s (RMS) | $[0.1, 25.0]$ | Intermediate physical state |
| `temperature` | $T$ | °C | $[20.0, 150.0]$ | Intermediate physical state |
| `failure` | $F$ | binary | $\{0, 1\}$ | Target outcome |

---

## 2. True Causal Graph (DAG)

```mermaid
flowchart LR
    A["machine_age (A)"]
    M["maintenance_quality (M)"]
    P["operating_pressure (P)"]
    L["lubrication_level (L)"]
    V["vibration (V)"]
    T["temperature (T)"]
    F["failure (F)"]

    M --> L
    A --> L
    P --> L

    A --> V
    L --> V
    P --> V
    M --> V

    P --> T
    L --> T
    V --> T
    A --> T

    T --> F
    V --> F
    P --> F
    L --> F
    A --> F
```

### Complete Directed Edge List (16 Edges)

| Parent | Child | Direction | Physical Mechanism |
| :--- | :--- | :---: | :--- |
| `maintenance_quality` | `lubrication_level` | $+$ | Scheduled servicing replenishes oil and preserves film health. |
| `machine_age` | `lubrication_level` | $-$ | Progressive seal wear accelerates lubricant loss (nonlinear). |
| `operating_pressure` | `lubrication_level` | $-$ | Higher operating pressure increases oil film stress and leakage. |
| `machine_age` | `vibration` | $+$ | Cumulative bearing and shaft wear increases vibration (quadratic). |
| `lubrication_level` | `vibration` | $-$ | Low lubrication causes boundary friction spikes (exponential). |
| `operating_pressure` | `vibration` | $+$ | Higher mechanical/hydraulic load amplifies structural vibration. |
| `maintenance_quality` | `vibration` | $-$ | Proper shaft alignment and rotor balancing reduce vibration. |
| `operating_pressure` | `temperature` | $+$ | Higher compression/hydraulic load raises baseline thermal output. |
| `lubrication_level` | `temperature` | $-$ | Dry/mixed friction produces nonlinear quadratic heating. |
| `vibration` | `temperature` | $+$ | Mechanical vibration energy dissipates as heat in bearings. |
| `machine_age` | `temperature` | $+$ | Fouling and aging reduce heat-exchanger cooling efficiency. |
| `temperature` | `failure` | $+$ | Thermal overload causes lubricant breakdown and component distortion. |
| `vibration` | `failure` | $+$ | Excessive vibration triggers bearing seizure or structural fracture. |
| `operating_pressure` | `failure` | $+$ | Overpressure above 8.5 bar induces seal/housing rupture stress. |
| `lubrication_level` | `failure` | $-$ | Severe lubricant starvation ($L < 0.35$) causes direct seizure risk. |
| `machine_age` | `failure` | $+$ | Cumulative material fatigue increases baseline failure hazard. |

### Key Structural Properties for Future Validation
- **No direct edge `maintenance_quality` $\to$ `temperature`:** The effect of maintenance on temperature is fully mediated through `lubrication_level` and `vibration`.
- **No direct edge `maintenance_quality` $\to$ `failure`:** The effect of maintenance on machine failure is **100% mediated** through `lubrication_level`, `vibration`, and `temperature`.
- **No cycles:** The topological ordering is $(A, M, P) \to L \to V \to T \to F$.
- **Independent exogenous roots:** $A \perp M \perp P$ by construction.

---

## 3. Structural Equations

Let $\text{clip}(x, a, b) = \min(\max(x, a), b)$ and $\sigma(z) = \frac{1}{1 + e^{-z}}$. All exogenous noise terms $\varepsilon_L, \varepsilon_V, \varepsilon_T, \varepsilon_F$ are mutually independent Gaussian random variables.

### 3.1 Exogenous Root Distributions
$$
A \sim \text{clip}\!\left(20.0 \cdot \text{Beta}(2.2,\, 2.8),\; 0.0,\; 20.0\right)
$$
$$
M \sim \text{clip}\!\left(\text{Beta}(5.0,\, 2.2),\; 0.0,\; 1.0\right)
$$
$$
P \sim \text{clip}\!\left(\mathcal{N}(6.0,\, 1.6^2),\; 1.0,\; 12.0\right)
$$

### 3.2 Lubrication Level ($L$)
$$
L = \text{clip}\!\left(0.32 + 0.58 M - 0.14 \left(\frac{A}{20}\right)^{1.5} - 0.012 (P - 6.0) + \varepsilon_L,\; 0.05,\; 1.0\right), \quad \varepsilon_L \sim \mathcal{N}(0,\, 0.06^2)
$$

### 3.3 Vibration ($V$)
$$
V = \text{clip}\!\left(1.20 + 2.60 \left(\frac{A}{20}\right)^2 + 4.80 e^{-3.80 L} + 0.35 (P - 4.0) - 1.10 M + 0.18 (1 - L) P + \varepsilon_V,\; 0.1,\; 25.0\right), \quad \varepsilon_V \sim \mathcal{N}(0,\, 0.55^2)
$$

### 3.4 Temperature ($T$)
$$
T = \text{clip}\!\left(42.0 + 3.20 P + 28.0 (1 - L)^2 + 2.80 V + 0.45 A + 1.40 (1 - L) P + \varepsilon_T,\; 20.0,\; 150.0\right), \quad \varepsilon_T \sim \mathcal{N}(0,\, 3.5^2)
$$

### 3.5 Failure Outcome ($F$)
With default baseline intercept $\beta_0 = -1.65$ and micro-fault noise $\varepsilon_F \sim \mathcal{N}(0, 0.35^2)$:
$$
\begin{aligned}
\text{logit}(p_F) =\;& \beta_0 + 0.085 (T - 90.0) + 0.0022 \max(0,\, T - 95.0)^2 \\
&+ 0.45 (V - 4.5) + 0.08 \max(0,\, V - 5.5)^2 \\
&+ 0.25 \max(0,\, P - 8.5) + 2.20 \max(0,\, 0.35 - L) \\
&+ 0.05 (A - 10.0) + \varepsilon_F
\end{aligned}
$$
$$
p_F = \sigma(\text{logit}(p_F)), \qquad F \sim \text{Bernoulli}(p_F)
$$

---

## 4. Nonlinearity & Interaction Mechanisms

1. **Power-law seal degradation:** $(A / 20)^{1.5}$ in $L$ and quadratic bearing wear $(A / 20)^2$ in $V$.
2. **Exponential boundary-friction spike:** $4.80 e^{-3.80 L}$ models steep vibration escalation as lubrication film collapses.
3. **Quadratic dry-friction heating:** $28.0 (1 - L)^2$ models rapidly increasing thermal generation under poor lubrication.
4. **Load-lubrication interactions:** $(1 - L) P$ in both $V$ and $T$ captures compounded wear and heat when high pressure occurs under low lubrication.
5. **Thresholded overload hazards:** Piecewise-quadratic terms $\max(0, T - 95)^2$ and $\max(0, V - 5.5)^2$, plus hinge penalties for overpressure ($P > 8.5$) and dry seizure ($L < 0.35$), model sharp physical failure thresholds.

---

## 5. Causal Assumptions

1. **Causal Sufficiency:** All common causes of the seven modeled variables are included in the system; noise terms $\varepsilon_i$ are mutually independent (no hidden confounders).
2. **Acyclicity (DAG):** Causal effects propagate strictly forward without feedback loops within a single observation snapshot.
3. **Cross-sectional I.I.D. Sampling:** Each generated row is an independent draw from the SCM (temporal autocorrelation across consecutive timestamps is out of scope for this milestone).
4. **Reproducibility:** Sampling uses NumPy's `np.random.default_rng(seed)` so identical seeds yield bit-for-bit identical DataFrames.
