# Power System Stability

[![tests](https://github.com/ferserna95/power-system-stability/actions/workflows/ci.yml/badge.svg)](https://github.com/ferserna95/power-system-stability/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.12-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](CONTRIBUTING.md)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25108714.svg)](https://doi.org/10.5281/zenodo.25108714)

**Transient stability of multimachine power grids, built from first principles and validated against the textbook benchmark.**

> 📄 **Paper:** [*Losing Spin: Measuring the Decline of Synchronous Inertia in Colombia's Power System and Its Cost in Transient Stability Margin*](paper/Losing_Spin_Serna_2026.pdf) (preprint, December 2026), DOI [10.5281/zenodo.25108714](https://doi.org/10.5281/zenodo.25108714). Source and scripts in [`paper/`](paper).
>
> ✍️ **Blog post:** [*Colombia's grid lost 10% of its midday inertia as solar doubled. I measured it with Python*](https://dev.to/ferserna95/colombias-grid-lost-10-of-its-midday-inertia-as-solar-doubled-i-measured-it-with-python-1bd1) (DEV Community), a shorter, non-technical walkthrough of the Colombia results.

When a short circuit hits a transmission line, protection has a limited time to clear it before generators lose synchronism and the grid separates. That limit is the **critical clearing time (CCT)**. This project computes it for every contingency of a test grid, and measures how it shrinks as the grid loses inertia, which is what happens as solar and wind replace synchronous generators.

## What it does

- **AC power flow** (Newton-type solver) to find the pre-fault operating point
- **Classical generator model** (constant E′ behind x′d) and constant-impedance loads
- **Kron reduction** of the network to the generator internal nodes, for the pre-fault, fault-on and post-fault topologies
- **Swing-equation simulation** of the fault and its clearing (SciPy `solve_ivp`, DOP853)
- **Critical clearing time** by bisection, and **contingency screening** of a fault at each end of every line
- **Inertia sensitivity**: the same analysis with every inertia constant H scaled down, and the Colombia trend with each technology's H varied on its own
- **Colombia's real grid inertia**: hourly kinetic energy and RoCoF estimated from 25,560 hours of XM generation data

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

## Colombia's grid inertia from real data

The WSCC case shows *why* inertia matters. This part measures *how much* Colombia's grid actually has, hour by hour, from XM's public data: 25,560 hours of generation by plant, January 2024 to November 2026.

**Method.** Each hydro, thermal and cogeneration plant that is generating adds kinetic energy `H × S`; solar and wind plants connect through inverters and add none. Which units run inside each plant is not public, so the estimate is a band. The low end assumes only the capacity needed for the hour's output is spinning, and the high end assumes the plant's whole net effective capacity is. The charts use the midpoint. Inertia constants by technology (hydro 3 s, thermal 4 s, cogeneration 2.5 s) are mid-range values from Kundur (1994).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/inertia_daily_profile_dark.png">
  <img alt="Inertia over an average day" src="docs/figures/inertia_daily_profile_light.png">
</picture>

The lowest-inertia hour of the day has moved from **03:00 (night, low demand) in 2024 to 09:00 in 2026**, when solar is ramping up and has displaced hydro and thermal units.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/inertia_midday_trend_dark.png">
  <img alt="Midday solar share and inertia by month" src="docs/figures/inertia_midday_trend_light.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/inertia_vs_solar_dark.png">
  <img alt="Midday inertia by solar share" src="docs/figures/inertia_vs_solar_light.png">
</picture>

| Year | Solar share, all hours | Solar share, 11:00-14:00 | Inertia, 11:00-14:00 (s, demand base) | Lowest-inertia hour | Worst-case RoCoF, 300 MW trip (Hz/s) |
|---|---|---|---|---|---|
| 2024 | 3.8% | 11.1% | 4.25 | 03:00 | 0.43 |
| 2025 | 5.1% | 14.8% | 3.87 | 03:00 | 0.48 |
| 2026 (Jan-Nov) | 7.7% | 22.0% | 3.80 | 09:00 | 0.49 |

**Findings**

- Midday inertia per MW of demand fell **10.5%** from 2024 to 2026 while the midday solar share doubled. The drop holds whatever inertia constants are assumed, but its size depends on them (table below).
- Solar is not the only driver: hydrology and thermal dispatch move inertia by a similar amount from month to month (midday inertia recovered in the second half of 2026 with solar steady near 22%). The band in the last chart shows that spread.
- The worst-case initial rate of change of frequency (RoCoF) after losing a 300 MW unit rose from 0.43 to 0.49 Hz/s. For reference, the all-island grid of Ireland and Northern Ireland operated with a 0.5 Hz/s limit and, after a multi-year trial, adopted 1 Hz/s (measured over a rolling 500 ms) in 2023 so it could run with more wind ([EirGrid](https://renewables-grid.eu/app/uploads/2023/12/20242501_RoCoF_Limit_EirGrid.pdf)). The values here are the initial RoCoF, which is higher than a 500 ms average, so the comparison is conservative; the trend still points the wrong way as solar keeps growing.

**How much the result depends on the inertia constants.** Scaling every H by the same factor leaves the relative drop at exactly −10.5%, because the factor cancels out: that check tests the level, not the trend. The generation mix shifted between years (midday thermal share 27% in 2024, 10% in 2025, 20% in 2026), so each technology's H is varied on its own instead ([`trend_sensitivity`](src/gridstab/inertia.py), suggested in a [reader's comment](https://dev.to/ferserna95/colombias-grid-lost-10-of-its-midday-inertia-as-solar-doubled-i-measured-it-with-python-1bd1)):

| H values tried | Combinations | Midday inertia, 2024 → 2026 |
|---|---:|---|
| Midpoint (hydro 3 s, thermal 4 s, cogeneration 2.5 s) | 1 | −10.5% |
| ±30% around the midpoint, each technology on its own | 27 | −8.7% to −12.8% |
| Ends of Kundur's typical ranges (hydro 2-4 s, thermal 2.5-6 s) | 9 | −8.4% to −13.5% |

Inertia falls in every combination; the size of the drop is −10.5% within about ±3 points.

**Limits.** This is an estimate from public data, not XM's operational inertia. It ignores motor-load inertia and the synthetic inertia some plants may provide, and RoCoF uses a single-bus model (no regional differences).

## Usage

```python
from gridstab import Contingency, build_model, critical_clearing_time, simulate, wscc9

model = build_model(wscc9())
fault = Contingency(fault_bus=7, trip=(5, 7))

critical_clearing_time(model, fault)        # ≈ 0.161 s
simulate(model, fault, t_clear=0.083).stable  # True
```

Regenerate the figures and tables with `python scripts/make_figures.py` (WSCC) and `python scripts/colombia_inertia.py` (Colombia). Refresh the XM data with `pip install -e ".[xm]"` and `python scripts/fetch_xm.py`.

## Repository structure

```
src/gridstab/
  cases.py      WSCC 9-bus data
  network.py    admittance matrix and power flow
  dynamics.py   classical model, Kron reduction, simulation, CCT
  inertia.py    system inertia and RoCoF from generation by technology
data/           hourly XM generation by technology (from scripts/fetch_xm.py)
tests/          validation against published results
scripts/        XM download, figures and result tables
docs/figures/   plots used in this README
```

## Model assumptions

The classical model is the standard first-swing screening tool. It ignores exciter and governor action, damper windings and damping (D = 0), and treats loads as constant impedances. CCTs from detailed models with controls will differ; the value of this model is fast, transparent screening and sensitivity analysis.

## Roadmap

- Regional inertia (Caribbean vs. interior areas) and frequency nadir with governor response.

## License

MIT

## Citation

If you use this code or the results, please cite:

> F. Serna, "Losing Spin: Measuring the Decline of Synchronous Inertia in Colombia's Power System and Its Cost in Transient Stability Margin," preprint, Zenodo, Dec. 2026. doi:[10.5281/zenodo.25108714](https://doi.org/10.5281/zenodo.25108714)
