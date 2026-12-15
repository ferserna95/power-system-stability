"""Colombia's grid inertia, January 2024 - November 2026: figures and result tables.

    python scripts/fetch_xm.py          # optional: refresh data/ from XM's API
    python scripts/colombia_inertia.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from gridstab.inertia import InertiaAssumptions, build_indicators, trend_sensitivity
from plotstyle import OUT, THEMES, Theme, footer, header, legend_row, save, style

DATA = Path(__file__).resolve().parents[1] / "data" / "xm_hourly_by_technology.csv"
SOURCE = ("Source: XM, hourly generation by plant (Jan 2024 - Nov 2026; 2026 covers Jan-Nov). "
          "Inertia estimated with gridstab; H by technology from Kundur (1994).")
MIDDAY = (11, 12, 13)
YEARS = (2024, 2025, 2026)


def load() -> pd.DataFrame:
    df = pd.read_csv(DATA, parse_dates=["timestamp"], index_col="timestamp")
    return build_indicators(df, InertiaAssumptions())


def daily_profile(ind: pd.DataFrame, t: Theme) -> None:
    prof = ind.groupby([ind.index.year, ind.index.hour])["ek_mid"].mean().unstack(0)

    fig, ax = plt.subplots(figsize=(10, 5.8))
    fig.subplots_adjust(left=0.08, right=0.89, top=0.76, bottom=0.15)
    header(fig, t, "Colombia's grid inertia over an average day",
           "Kinetic energy stored in synchronous generators, hourly average per year (GW·s)")

    ax.axvspan(10, 14, color=t.band, lw=0, zorder=0)
    ax.text(12, 50.6, "Peak solar", color=t.ink2, fontsize=8.5, ha="center", va="top")
    for year, color in zip(YEARS, t.seq):
        y = prof[year]
        ax.plot(prof.index, y, color=color, lw=2.4, solid_capstyle="round", zorder=3)
        ax.text(23.4, y.iloc[-1], str(year), color=t.ink, fontsize=9.5, va="center",
                fontweight="semibold" if year == YEARS[-1] else "normal")

    for year, color in ((2024, t.seq[0]), (2026, t.seq[2])):
        y = prof[year]
        h = int(y.idxmin())
        ax.plot(h, y.min(), marker="o", ms=8, color=color, mec=t.bg, mew=2, zorder=4)
    lo24, lo26 = prof[2024], prof[2026]
    ax.annotate(f"2024 low: {int(lo24.idxmin()):02d}:00, at night",
                xy=(lo24.idxmin(), lo24.min()), xytext=(0.6, 36.4), color=t.ink, fontsize=9,
                arrowprops=dict(arrowstyle="-", color=t.ink2, lw=0.9, shrinkA=2, shrinkB=6))
    ax.annotate(f"2026 low: {int(lo26.idxmin()):02d}:00, as solar ramps up",
                xy=(lo26.idxmin(), lo26.min()), xytext=(10.4, 36.4), color=t.ink, fontsize=9,
                arrowprops=dict(arrowstyle="-", color=t.ink2, lw=0.9, shrinkA=2, shrinkB=6))

    ax.set_xlim(-0.3, 23.3)
    ax.set_xticks(range(0, 24, 3), [f"{h:02d}:00" for h in range(0, 24, 3)])
    ax.set_ylim(35.5, 51)
    ax.set_ylabel("Stored kinetic energy (GW·s)")
    ax.set_xlabel("Hour of day (Colombia time)")
    ax.grid(axis="x", visible=False)
    legend_row(fig, [Line2D([], [], color=c, lw=2.4, label=str(y)) for y, c in zip(YEARS, t.seq)]
               + [Patch(facecolor=t.band, label="Peak solar hours")])
    footer(fig, t, SOURCE)
    save(fig, "inertia_daily_profile", t)


def midday_trend(ind: pd.DataFrame, t: Theme) -> None:
    mid = ind[ind.index.hour.isin(MIDDAY)].resample("MS")[["solar_share", "h_sys_mid"]].mean()

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6.8), sharex=True)
    fig.subplots_adjust(left=0.08, right=0.95, top=0.80, bottom=0.12, hspace=0.42)
    header(fig, t, "Midday solar share and system inertia, by month",
           "Monthly average for 11:00-14:00. Inertia expressed as stored energy divided by demand.")

    x = mid.index
    ax1.plot(x, mid.solar_share * 100, color=t.c2, lw=2.2, marker="o", ms=4.5,
             mec=t.bg, mew=1.2, zorder=3)
    ax1.set_title("Solar share of generation (%)")
    ax1.set_ylim(0, 30)
    ax1.set_yticks([0, 10, 20, 30])
    ax2.plot(x, mid.h_sys_mid, color=t.c1, lw=2.2, marker="o", ms=4.5,
             mec=t.bg, mew=1.2, zorder=3)
    ax2.set_title("System inertia constant on demand base (s)")
    ax2.set_ylim(3.0, 5.0)
    ax2.set_yticks([3.0, 3.5, 4.0, 4.5, 5.0])

    for ax, col, fmt in ((ax1, "solar_share", "{:.0f}%"), (ax2, "h_sys_mid", "{:.2f} s")):
        y = mid[col] * (100 if col == "solar_share" else 1)
        for i in (0, len(y) - 1):
            ax.annotate(fmt.format(y.iloc[i]), (x[i], y.iloc[i]), textcoords="offset points",
                        xytext=(0, 10 if col == "solar_share" else -16), ha="center",
                        color=t.ink, fontsize=9, fontweight="semibold")
        ax.grid(axis="x", visible=False)
        ax.margins(x=0.02)
    ax2.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%b %Y"))
    ax2.xaxis.set_major_locator(plt.matplotlib.dates.MonthLocator(bymonth=(1, 7)))
    footer(fig, t, SOURCE)
    save(fig, "inertia_midday_trend", t)


def solar_vs_inertia(ind: pd.DataFrame, t: Theme) -> None:
    mid = ind[ind.index.hour.isin(MIDDAY)].copy()
    edges = np.arange(0, 0.40, 0.05)
    mid["bin"] = pd.cut(mid.solar_share, edges)
    g = mid.groupby("bin", observed=True)["h_sys_mid"]
    stats = pd.DataFrame({"p10": g.quantile(0.10), "median": g.median(),
                          "p90": g.quantile(0.90), "n": g.size()})
    stats = stats[stats.n >= 50]
    centers = np.array([b.mid for b in stats.index]) * 100

    fig, ax = plt.subplots(figsize=(10, 5.6))
    fig.subplots_adjust(left=0.08, right=0.95, top=0.76, bottom=0.15)
    header(fig, t, "Midday inertia by solar share of generation",
           "Midday hours (11:00-14:00) grouped by solar share. "
           "Line: median; band: 10th-90th percentile.")
    ax.fill_between(centers, stats.p10, stats.p90, color=t.fill, lw=0, zorder=1)
    ax.plot(centers, stats["median"], color=t.c1, lw=2.4, marker="o", ms=7,
            mec=t.bg, mew=2, zorder=3)
    for i in (0, len(stats) - 1):
        ax.annotate(f"{stats['median'].iloc[i]:.2f} s", (centers[i], stats['median'].iloc[i]),
                    textcoords="offset points", xytext=(0, 12), ha="center", color=t.ink,
                    fontsize=9.5, fontweight="semibold")
    ax.set_xticks(centers, [f"{b.left * 100:.0f}-{b.right * 100:.0f}%" for b in stats.index])
    ax.set_xlabel("Solar share of generation in the hour")
    ax.set_ylabel("System inertia constant on demand base (s)")
    ax.grid(axis="x", visible=False)
    legend_row(fig, [Line2D([], [], color=t.c1, lw=2.4, marker="o", ms=7, mec=t.bg, mew=2,
                            label="Median"),
                     Patch(facecolor=t.fill, label="10th-90th percentile")])
    footer(fig, t, SOURCE)
    save(fig, "inertia_vs_solar", t)
    return stats


def tables(ind: pd.DataFrame, stats: pd.DataFrame) -> None:
    yr = ind.index.year
    mid = ind[ind.index.hour.isin(MIDDAY)]
    prof = ind.groupby([yr, ind.index.hour])["ek_mid"].mean().unstack(0)
    rows = []
    for y in YEARS:
        a, m = ind[yr == y], mid[mid.index.year == y]
        rows.append({
            "Year": y if y != 2026 else "2026 (Jan-Nov)",
            "Solar share, all hours": f"{a.solar_share.mean() * 100:.1f}%",
            "Solar share, midday": f"{m.solar_share.mean() * 100:.1f}%",
            "Inertia, midday (s)": f"{m.h_sys_mid.mean():.2f}",
            "Lowest-inertia hour of the day": f"{int(prof[y].idxmin()):02d}:00",
            "Stored energy, 1st percentile (GW·s)": f"{a.ek_mid.quantile(0.01):.1f}",
            "Worst RoCoF, 300 MW trip (Hz/s)": f"{a.rocof_worst.max():.2f}",
        })
    print(pd.DataFrame(rows).to_markdown(index=False))
    print()
    print(stats.assign(bin=[f"{b.left * 100:.0f}-{b.right * 100:.0f}%" for b in stats.index])
          .round(2).to_markdown(index=False))
    print()
    sensitivity()


# H by technology varied one at a time, not all together: a common factor cancels out of
# the relative change, but the mix shifted between years (thermal share 27% -> 10% -> 20%
# at midday), so each technology's H can move the trend on its own.
H_GRIDS = {
    "+/-30% around the midpoint, each technology on its own":
        {"hydro": (2.1, 3.0, 3.9), "thermal": (2.8, 4.0, 5.2), "cogeneration": (1.75, 2.5, 3.25)},
    "Ends of Kundur's typical ranges (hydro 2-4 s, thermal 2.5-6 s)":
        {"hydro": (2.0, 3.0, 4.0), "thermal": (2.5, 4.0, 6.0)},
}


def sensitivity() -> None:
    raw = pd.read_csv(DATA, parse_dates=["timestamp"], index_col="timestamp")
    rows = []
    for name, grid in H_GRIDS.items():
        out = trend_sensitivity(raw, grid, hours=MIDDAY, years=(2024, 2026))
        rows.append({"H values": name, "Combinations": len(out),
                     "Midday inertia change, 2024-2026": f"{out.change_pct.max():+.1f}% to {out.change_pct.min():+.1f}%"})
    print(pd.DataFrame(rows).to_markdown(index=False))


def main():
    ind = load()
    for stem in ("inertia_daily_profile", "inertia_midday_trend", "inertia_vs_solar"):
        for old in OUT.glob(f"{stem}_*.png"):
            old.unlink()
    for t in THEMES:
        style(t)
        daily_profile(ind, t)
        midday_trend(ind, t)
        stats = solar_vs_inertia(ind, t)
    tables(ind, stats)


if __name__ == "__main__":
    main()
