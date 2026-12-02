# CausalTwin — Causal Graph Engine Documentation

**Modules:**
- `backend/causal/graph.py` — Directed Acyclic Graph (DAG) representation, reference industrial failure DAG, graph queries, cycle detection, topological ordering, and human-readable variable explanations.
- `backend/causal/validation.py` — Structural DAG validation, graph comparison, observational structure assessment, and ground-truth consistency verification.

---

## 1. Graph Structure

The CausalTwin Causal Graph Engine models an industrial machine's operational telemetry and failure mechanisms as a **Directed Acyclic Graph (DAG)** $G = (V, E)$ backed by `networkx.DiGraph`.

### Variables ($|V| = 7$)
1. `machine_age` — Exogenous root (service age in years)
2. `maintenance_quality` — Exogenous root (maintenance execution score in $[0, 1]$)
3. `operating_pressure` — Exogenous root (process load in bar)
4. `lubrication_level` — Intermediate physical state (oil film / reservoir health index)
5. `vibration` — Intermediate physical state (RMS vibration velocity in mm/s)
6. `temperature` — Intermediate physical state (housing/bearing temperature in °C)
7. `failure` — Terminal outcome (binary failure indicator $\{0, 1\}$)

### Topological Order
```text
machine_age -> maintenance_quality -> operating_pressure -> lubrication_level -> vibration -> temperature -> failure
```

### Reference DAG Diagram

```mermaid
flowchart LR
    A["machine_age"]
    M["maintenance_quality"]
    P["operating_pressure"]
    L["lubrication_level"]
    V["vibration"]
    T["temperature"]
    F["failure"]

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

---

## 2. Documented Causal Relationships (16 Reference Edges)

| Source | Target | Polarity | Nonlinear | Physical Mechanism |
| :--- | :--- | :---: | :---: | :--- |
| `maintenance_quality` | `lubrication_level` | `+` | No | Scheduled servicing replenishes lubricant and maintains oil film health. |
| `machine_age` | `lubrication_level` | `-` | Yes | Progressive seal wear accelerates lubricant depletion with age. |
| `operating_pressure` | `lubrication_level` | `-` | No | Higher operating pressure increases oil film stress and leakage. |
| `machine_age` | `vibration` | `+` | Yes | Cumulative bearing and rotor wear increases mechanical vibration. |
| `lubrication_level` | `vibration` | `-` | Yes | Low lubrication triggers exponential boundary-friction vibration spikes. |
| `operating_pressure` | `vibration` | `+` | Yes | Higher hydraulic/mechanical load amplifies vibration and compounds low-lubrication wear. |
| `maintenance_quality` | `vibration` | `-` | No | Proper alignment and rotor balancing reduce baseline vibration. |
| `operating_pressure` | `temperature` | `+` | Yes | Higher compression/hydraulic load raises baseline thermal output and interacts with low lubrication. |
| `lubrication_level` | `temperature` | `-` | Yes | Poor lubrication causes quadratic dry-friction heating. |
| `vibration` | `temperature` | `+` | No | Mechanical vibration energy dissipates as heat in bearings and housings. |
| `machine_age` | `temperature` | `+` | No | Fouling and aging degrade heat-exchanger and cooling efficiency. |
| `temperature` | `failure` | `+` | Yes | Thermal overload above threshold causes lubricant breakdown and component distortion. |
| `vibration` | `failure` | `+` | Yes | Excessive vibration triggers bearing seizure or structural fatigue failure. |
| `operating_pressure` | `failure` | `+` | Yes | Overpressure above 8.5 bar induces seal and housing rupture stress. |
| `lubrication_level` | `failure` | `-` | Yes | Severe lubricant starvation (< 0.35) creates direct mechanical seizure risk. |
| `machine_age` | `failure` | `+` | No | Cumulative material fatigue elevates baseline failure hazard. |

Notably, `maintenance_quality` has **no direct edge** to `temperature` or `failure`; its influence on both is completely mediated through `lubrication_level` and `vibration`.

---

## 3. Reference Graph vs. Observationally Estimated Structure

CausalTwin strictly separates **domain/ground-truth knowledge** from **data-driven observational inference** via explicit provenance tracking:

| Aspect | Reference Graph (`provenance="reference"`) | Observational Assessment (`provenance="estimated"`) |
| :--- | :--- | :--- |
| **Source** | Encoded from `docs/CAUSAL_GROUND_TRUTH.md` via `build_reference_causal_graph()`. | Computed solely from a DataFrame via `assess_observational_structure(df)`. |
| **Edge Direction** | Fully directed (`source -> target`) with documented physical polarity. | **Undirected / direction uncertain** — symmetric correlations and partial correlations cannot prove causal direction. |
| **Uncertainty Handling** | Fixed known benchmark structure for validation. | Borderline associations, mediated links, and suspected collider-bias pairs are explicitly marked `"uncertain"`. |
| **Usage** | Ground-truth benchmark and domain-prior representation. | Exploratory observational check; never presented as proven causation or as a discovered DAG. |

### Handling Collider Bias Honestly
In `assess_observational_structure`, conditioning on all other variables simultaneously can induce spurious partial correlations between marginally independent root causes (e.g., `machine_age` and `operating_pressure` share common descendants `lubrication_level`, `vibration`, `temperature`, and `failure`). When a pair is marginally independent yet strongly associated under full conditioning, the engine flags it as **`"uncertain"`** (potential collider bias) rather than falsely claiming a direct edge.

---

## 4. Current Limitations

1. **Screening Only in `validation.py`:** `assess_observational_structure` performs marginal and full-set rank partial correlation screening and intentionally leaves edge orientation unresolved. Full constraint-based CPDAG discovery (PC-Stable + Meek R1–R3) is implemented separately in `backend/causal/discovery.py` (see `docs/CAUSAL_DISCOVERY.md`).
2. **Graph Engine Does Not Execute Interventions:** `CausalGraph` represents structural topology only. Population-level `do(X = x)` interventions and ATE estimation are implemented in `backend/causal/intervention.py` and `backend/causal/effects.py` (see `docs/INTERVENTION_ENGINE.md`); unit-level counterfactual abduction for observed instances is not yet implemented.
3. **Static Cross-Sectional Assumptions:** The current DAG represents steady-state cross-sectional relationships without time-lagged feedback loops (e.g., `temperature(t) -> lubrication_level(t+1)`).
4. **Nonlinear Threshold Effects on Binary Outcomes:** Rank partial correlations capture monotonic trends well, but sharp thresholded effects on binary `failure` produce smaller rank partial correlation magnitudes than linear continuous relationships.
