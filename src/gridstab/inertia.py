"""System inertia estimated from hourly generation by technology.

Synchronous machines store kinetic energy E = H * S (MW·s), where H is the
inertia constant on the machine rating S (MVA). Solar and wind plants connect
through inverters and add none. Summing over the machines that are online
gives the energy available to slow down the first rate of change of frequency
(RoCoF) after a generator trips:

    RoCoF = dP * f0 / (2 * E_k)

Which units are online inside each plant is not public, so the estimate is a
band:

* **lower bound**: only the capacity needed to produce the hour's output is
  spinning (S = P / pf), i.e. every online unit at full load;
* **upper bound**: whenever a plant generates, its whole net effective
  capacity is spinning (S = capacity / pf).
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import pandas as pd

SYNCHRONOUS = ("hydro", "thermal", "cogeneration")
INVERTER_BASED = ("solar", "wind")


@dataclass(frozen=True)
class InertiaAssumptions:
    # Typical inertia constants on machine base (s), mid-range of the values in
    # P. Kundur, Power System Stability and Control (1994), Table 3.2.
    H: dict[str, float] = field(
        default_factory=lambda: {"hydro": 3.0, "thermal": 4.0, "cogeneration": 2.5}
    )
    power_factor: float = 0.9
    f0_hz: float = 60.0
    contingency_mw: float = 300.0  # reference generation trip for RoCoF

    def scaled(self, factor: float) -> "InertiaAssumptions":
        return InertiaAssumptions(
            H={k: v * factor for k, v in self.H.items()},
            power_factor=self.power_factor,
            f0_hz=self.f0_hz,
            contingency_mw=self.contingency_mw,
        )


def _col(df: pd.DataFrame, name: str) -> pd.Series:
    return df[name] if name in df else pd.Series(0.0, index=df.index)


def kinetic_energy(df: pd.DataFrame, a: InertiaAssumptions = InertiaAssumptions()) -> pd.DataFrame:
    """Stored kinetic energy (GW·s): lower bound, upper bound and midpoint."""
    low = sum(a.H[t] * _col(df, f"p_{t}") for t in SYNCHRONOUS) / a.power_factor / 1000
    high = sum(a.H[t] * _col(df, f"cap_{t}") for t in SYNCHRONOUS) / a.power_factor / 1000
    return pd.DataFrame({"ek_low": low, "ek_high": high, "ek_mid": (low + high) / 2})


def rocof(ek_gws: pd.Series | float, a: InertiaAssumptions = InertiaAssumptions()):
    """Initial rate of change of frequency (Hz/s) after losing ``a.contingency_mw``."""
    return a.contingency_mw * a.f0_hz / (2 * ek_gws * 1000)


def generation_mix(df: pd.DataFrame) -> pd.DataFrame:
    """Hourly generation (MW) per technology, plus totals and inverter-based share."""
    techs = sorted({c[2:] for c in df.columns if c.startswith("p_")})
    gen = df[[f"p_{t}" for t in techs]].rename(columns=lambda c: c[2:])
    gen["total"] = gen.sum(axis=1)
    gen["inverter_share"] = sum(_col(df, f"p_{t}") for t in INVERTER_BASED) / gen["total"]
    gen["solar_share"] = _col(df, "p_solar") / gen["total"]
    return gen


def build_indicators(df: pd.DataFrame, a: InertiaAssumptions = InertiaAssumptions()) -> pd.DataFrame:
    """One row per hour: mix, kinetic energy band, system H on demand base and RoCoF."""
    out = generation_mix(df).join(kinetic_energy(df, a))
    if "demand" in df:
        out["demand"] = df["demand"]
        out["h_sys_mid"] = out["ek_mid"] * 1000 / df["demand"]  # s, on demand base
    out["rocof_mid"] = rocof(out["ek_mid"], a)
    out["rocof_worst"] = rocof(out["ek_low"], a)
    return out


def trend_sensitivity(
    df: pd.DataFrame,
    h_values: dict[str, tuple[float, ...]],
    hours: tuple[int, ...],
    years: tuple[int, int],
    a: InertiaAssumptions = InertiaAssumptions(),
) -> pd.DataFrame:
    """Change in system inertia between two years, for every combination of H values.

    Scaling every H by the same factor cannot move a relative change (it cancels out).
    Varying each technology's H on its own can, when the generation mix shifts between
    the years, so this tries every combination in ``h_values`` (technology -> values in s;
    technologies not listed keep ``a.H``). One row per combination: the H values used,
    the mean of ``h_sys_mid`` over ``hours`` in each year, and the change in percent.
    """
    first, last = years
    techs = list(h_values)
    rows = []
    for combo in itertools.product(*(h_values[t] for t in techs)):
        alt = InertiaAssumptions(H={**a.H, **dict(zip(techs, combo))}, power_factor=a.power_factor,
                                 f0_hz=a.f0_hz, contingency_mw=a.contingency_mw)
        ind = build_indicators(df, alt)
        sel = ind[ind.index.hour.isin(hours)]
        by_year = sel.groupby(sel.index.year)["h_sys_mid"].mean()
        rows.append({**{f"H_{t}": h for t, h in zip(techs, combo)},
                     f"h_{first}": by_year[first], f"h_{last}": by_year[last],
                     "change_pct": (by_year[last] / by_year[first] - 1) * 100})
    return pd.DataFrame(rows)
