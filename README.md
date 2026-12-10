# ⚡ Power System Stability

[![tests](https://github.com/ferserna95/power-system-stability/actions/workflows/ci.yml/badge.svg)](https://github.com/ferserna95/power-system-stability/actions/workflows/ci.yml)

**Transient stability of multimachine power grids, built from first principles and validated against the textbook benchmark.**

When a short circuit hits a transmission line, protection has a limited time to clear it before generators lose synchronism and the grid separates. That limit is the **critical clearing time (CCT)**. This project computes it for every contingency of a test grid, and measures how it shrinks as the grid loses inertia, which is what happens as solar and wind replace synchronous generators.

## What it does

- **AC power flow** (Newton-type solver) to find the pre-fault operating point
- **Classical generator model** (constant E′ behind x′d) and constant-impedance loads
- **Kron reduction** of the network to the generator internal nodes, for the pre-fault, fault-on and post-fault topologies
- **Swing-equation simulation** of the fault and its clearing (SciPy `solve_ivp`, DOP853)
- **Critical clearing time** by bisection, and **contingency screening** of a fault at each end of every line
- **Inertia sensitivity**: the same analysis with every inertia constant H scaled down

## Validation

The test case is the **WSCC 3-machine, 9-bus system** from Anderson & Fouad, *Power System Control and Stability* (ch. 2). The test suite checks the code against the published values and against exact theory:

| Check | Result |
|---|---|
| Bus voltages from the power flow | match published values within 0.001 pu and 0.1° |
| Generator outputs (P, Q) | match within 0.001 pu |
| Internal EMFs E′ | 1.0566, 1.0502, 1.0170 pu: match |
| Reduced admittance matrix, pre-fault and fault at bus 7 | match within 0.002 pu |
| Textbook clearing at 5 cycles (83 ms) | stable, as in the book |
| CCT scaling with inertia | follows CCT ∝ √H exactly, as the undamped classical model predicts |

```bash
pip install -e ".[dev]"
pytest
```

## Results

### Stable vs. unstable clearing

A fault at bus 7 cleared by tripping line 5-7 has a CCT of **161 ms**. Cleared 10 ms earlier, the generators swing and recover. Cleared 10 ms later, generators 2 and 3 pull away from generator 1 and the system loses synchronism (the simulation stops there).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/swing_curves_dark.png">
  <img alt="Swing curves" src="docs/figures/swing_curves_light.png">
</picture>

### Contingency screening

The same calculation for a fault at each end of every line ranks the contingencies by severity. Faults next to the generator buses (7, 9 and 8) leave the least time to clear.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/cct_screening_dark.png">
  <img alt="CCT screening" src="docs/figures/cct_screening_light.png">
</picture>

| Contingency | CCT (ms) |
|---|---|
| Fault at bus 7, trip line 5-7 | 161 |
| Fault at bus 7, trip line 7-8 | 181 |
| Fault at bus 9, trip line 6-9 | 214 |
| Fault at bus 9, trip line 8-9 | 234 |
| Fault at bus 8, trip line 7-8 | 259 |
| Fault at bus 8, trip line 8-9 | 302 |
| Fault at bus 4, trip line 4-5 | 308 |
| Fault at bus 4, trip line 4-6 | 310 |
| Fault at bus 5, trip line 5-7 | 317 |
| Fault at bus 5, trip line 4-5 | 383 |
| Fault at bus 6, trip line 6-9 | 389 |
| Fault at bus 6, trip line 4-6 | 449 |

### Less inertia, less time to react

Scaling every H down shows how a lower-inertia grid behaves: at 60% of the original inertia the CCT falls by 23%, and at 40% by 37%.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/cct_vs_inertia_dark.png">
  <img alt="CCT vs inertia" src="docs/figures/cct_vs_inertia_light.png">
</picture>

| Inertia (% of H) | CCT (ms) | Change |
|---|---|---|
| 100% | 161 | +0% |
| 80% | 144 | −11% |
| 60% | 125 | −23% |
| 40% | 102 | −37% |

## Usage

```python
from gridstab import Contingency, build_model, critical_clearing_time, simulate, wscc9

model = build_model(wscc9())
fault = Contingency(fault_bus=7, trip=(5, 7))

critical_clearing_time(model, fault)        # ≈ 0.161 s
simulate(model, fault, t_clear=0.083).stable  # True
```

Regenerate the figures and tables with `python scripts/make_figures.py`.

## Repository structure

```
src/gridstab/
  cases.py      WSCC 9-bus data
  network.py    admittance matrix and power flow
  dynamics.py   classical model, Kron reduction, simulation, CCT
tests/          validation against published results
scripts/        figures and result tables
docs/figures/   plots used in this README
```

## Model assumptions

The classical model is the standard first-swing screening tool. It ignores exciter and governor action, damper windings and damping (D = 0), and treats loads as constant impedances. CCTs from detailed models with controls will differ; the value of this model is fast, transparent screening and sensitivity analysis.

## Roadmap

- **Colombia's grid inertia:** estimate the inertia of the Colombian power system hour by hour from XM generation data (see [XM Lakehouse](https://github.com/ferserna95/xm-lakehouse)), and its effect on frequency stability as solar generation grows.

## License

MIT
