"""Paper figures and statistics, computed from the power-system-stability repository.

    PYTHONPATH=<repo>/src python make_paper_figs.py <repo>
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from gridstab import Contingency, build_model, critical_clearing_time, simulate, wscc9
from gridstab.dynamics import with_inertia
from gridstab.inertia import InertiaAssumptions, build_indicators

REPO = Path(sys.argv[1])
OUT = Path(__file__).parent / "figs"
OUT.mkdir(exist_ok=True)
MIDDAY = (11, 12, 13)
C = ["#1f4e79", "#c55a11", "#548235", "#7f7f7f"]

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["STIXGeneral"],
    "mathtext.fontset": "stix", "font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9,
    "legend.fontsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "lines.linewidth": 1.4,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
})
stats = {}

# ---------------- Colombia data ----------------
df = pd.read_csv(REPO / "data" / "xm_hourly_by_technology.csv", parse_dates=["timestamp"], index_col="timestamp")
ind = build_indicators(df, InertiaAssumptions())
ind["thermal_share"] = df["p_thermal"] / ind["total"]
yr = ind.index.year
mid = ind[ind.index.hour.isin(MIDDAY)]

# Fig 1: daily profile of stored kinetic energy
prof = ind.groupby([yr, ind.index.hour])["ek_mid"].mean().unstack(0)
fig, ax = plt.subplots(figsize=(3.4, 2.3))
ax.axvspan(10.5, 13.5, color="#f2f2f2", lw=0)
for y, c in zip((2024, 2025, 2026), C):
    ax.plot(prof.index, prof[y], color=c, label=str(y) if y < 2026 else "2026 (Jan–Nov)")
ax.set_xlim(0, 23); ax.set_xticks(range(0, 24, 3))
ax.set_xlabel("Hour of day (local time)"); ax.set_ylabel(r"$E_k$, midpoint (GW$\cdot$s)")
ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, handlelength=1.5, columnspacing=1.0)
fig.savefig(OUT / "fig_daily_profile.pdf"); plt.close(fig)
stats["daily_min_hour"] = {int(y): int(prof[y].idxmin()) for y in prof}

# Fig 2: monthly midday H_sys and solar share
mm = mid.resample("MS")[["solar_share", "h_sys_mid", "thermal_share"]].mean()
fig, (a1, a2) = plt.subplots(2, 1, figsize=(3.4, 3.2), sharex=True)
a1.plot(mm.index, mm.solar_share * 100, color=C[1], marker="o", ms=2.5, label="Solar")
a1.plot(mm.index, mm.thermal_share * 100, color=C[3], marker="s", ms=2.5, label="Thermal")
a1.set_ylabel("Share of generation,\n11:00–14:00 (%)"); a1.legend(frameon=False, ncol=2, loc="upper left")
a1.set_ylim(0, 50)
a2.plot(mm.index, mm.h_sys_mid, color=C[0], marker="o", ms=2.5)
a2.set_ylabel(r"$H_{\mathrm{sys}}$, 11:00–14:00 (s)")
a2.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b\n%Y"))
a2.xaxis.set_major_locator(matplotlib.dates.MonthLocator(bymonth=(1, 7)))
fig.align_ylabels(); fig.savefig(OUT / "fig_monthly_midday.pdf"); plt.close(fig)

# Fig 3: midday inertia by solar-share bin
edges = np.arange(0, 0.40, 0.05)
m2 = mid.copy(); m2["bin"] = pd.cut(m2.solar_share, edges)
g = m2.groupby("bin", observed=True)["h_sys_mid"]
bins = pd.DataFrame({"p10": g.quantile(.1), "med": g.median(), "p90": g.quantile(.9), "n": g.size()})
bins = bins[bins.n >= 50]
x = np.array([b.mid for b in bins.index]) * 100
fig, ax = plt.subplots(figsize=(3.4, 2.3))
ax.fill_between(x, bins.p10, bins.p90, color=C[0], alpha=0.15, lw=0, label="10th–90th percentile")
ax.plot(x, bins.med, color=C[0], marker="o", ms=3.5, label="Median")
ax.set_xticks(x, [f"{b.left*100:.0f}–{b.right*100:.0f}" for b in bins.index])
ax.set_xlabel("Solar share of generation in the hour (%)"); ax.set_ylabel(r"$H_{\mathrm{sys}}$ (s)")
ax.legend(frameon=False, loc="upper right")
fig.savefig(OUT / "fig_inertia_vs_solar.pdf"); plt.close(fig)
stats["bins"] = [{"bin": f"{b.left*100:.0f}-{b.right*100:.0f}", "p10": round(r.p10, 2), "median": round(r.med, 2),
                  "p90": round(r.p90, 2), "n": int(r.n)} for b, r in bins.iterrows()]

# Yearly table
rows = []
for y in (2024, 2025, 2026):
    a, m = ind[yr == y], mid[mid.index.year == y]
    rows.append({"year": y, "hours": len(a), "solar_all": a.solar_share.mean() * 100,
                 "solar_mid": m.solar_share.mean() * 100, "thermal_all": a.thermal_share.mean() * 100,
                 "ek_mid_mean": a.ek_mid.mean(), "ek_low_mean": a.ek_low.mean(), "ek_high_mean": a.ek_high.mean(),
                 "h_mid": m.h_sys_mid.mean(), "h_all": a.h_sys_mid.mean(),
                 "rocof_worst_max": a.rocof_worst.max(), "rocof_mid_max": a.rocof_mid.max(),
                 "ek_p01": a.ek_mid.quantile(.01)})
stats["yearly"] = [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()} for r in rows]
h24, h26 = rows[0]["h_mid"], rows[2]["h_mid"]
stats["midday_change_pct"] = round((h26 / h24 - 1) * 100, 2)

# Sensitivity to H constants
sens = {}
for f in (0.7, 1.0, 1.3):
    alt = build_indicators(df, InertiaAssumptions().scaled(f))
    am = alt[alt.index.hour.isin(MIDDAY)].groupby(alt[alt.index.hour.isin(MIDDAY)].index.year).h_sys_mid.mean()
    sens[f] = {"h2024": round(am[2024], 2), "h2026": round(am[2026], 2),
               "change_pct": round((am[2026] / am[2024] - 1) * 100, 2),
               "rocof_worst_2026": round(alt[alt.index.year == 2026].rocof_worst.max(), 2)}
stats["sensitivity"] = sens

# Regression of midday H_sys on solar and thermal shares, day-block bootstrap CIs
X = np.c_[np.ones(len(mid)), mid.solar_share, mid.thermal_share]
yv = mid.h_sys_mid.values
beta = np.linalg.lstsq(X, yv, rcond=None)[0]
r2 = 1 - ((yv - X @ beta) ** 2).sum() / ((yv - yv.mean()) ** 2).sum()
X1 = X[:, :2]; b1 = np.linalg.lstsq(X1, yv, rcond=None)[0]
r21 = 1 - ((yv - X1 @ b1) ** 2).sum() / ((yv - yv.mean()) ** 2).sum()
days = mid.index.normalize(); ud = np.unique(days)
idx_by_day = {d: np.where(days == d)[0] for d in ud}
rng = np.random.default_rng(0); boots = []
for _ in range(2000):
    pick = rng.choice(ud, size=len(ud), replace=True)
    ii = np.concatenate([idx_by_day[d] for d in pick])
    boots.append(np.linalg.lstsq(X[ii], yv[ii], rcond=None)[0])
boots = np.array(boots); lo, hi = np.percentile(boots, [2.5, 97.5], axis=0)
stats["regression"] = {"n": int(len(yv)), "days": int(len(ud)), "beta": beta.round(3).tolist(),
                       "ci_lo": lo.round(3).tolist(), "ci_hi": hi.round(3).tolist(), "r2": round(r2, 3),
                       "solar_only_beta": b1.round(3).tolist(), "solar_only_r2": round(r21, 3)}

# ---------------- WSCC 9-bus ----------------
model = build_model(wscc9())
c = Contingency(7, (5, 7))
stats["wscc"] = {"E": model.E.round(4).tolist(), "delta0_deg": np.degrees(model.delta0).round(2).tolist()}
cct = critical_clearing_time(model, c)
fig, axs = plt.subplots(1, 2, figsize=(6.9, 2.3), sharey=True)
for ax, tc, title in ((axs[0], cct - 0.010, f"Cleared at {1000*(cct-0.010):.0f} ms (stable)"),
                      (axs[1], cct + 0.010, f"Cleared at {1000*(cct+0.010):.0f} ms (unstable)")):
    s = simulate(model, c, tc, t_end=2.0)
    rel = s.relative_angles_deg(0)
    for k, col in zip((1, 2), C[:2]):
        ax.plot(s.t, rel[k], color=col, label=rf"$\delta_{k+1}-\delta_1$")
    ax.axvline(tc, color="k", lw=0.6, ls=":")
    ax.set_title(title); ax.set_xlabel("Time (s)"); ax.set_xlim(0, 2.0)
axs[0].set_ylabel("Rotor angle relative to G1 (deg)"); axs[0].legend(frameon=False)
axs[1].set_ylim(top=360)
fig.savefig(OUT / "fig_swing.pdf"); plt.close(fig)

scales = np.array([1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4])
ccts = np.array([critical_clearing_time(with_inertia(model, s), c) for s in scales]) * 1000
fit = ccts[0] * np.sqrt(scales)
fig, ax = plt.subplots(figsize=(3.4, 2.3))
xs = np.linspace(0.35, 1.02, 100)
ax.plot(xs * 100, ccts[0] * np.sqrt(xs), color=C[3], lw=1, ls="--", label=r"$\mathrm{CCT}_0\sqrt{H/H_0}$")
ax.plot(scales * 100, ccts, "o", color=C[0], ms=4, label="Simulated (bisection)")
ax.axvspan(89.5, 100, color=C[1], alpha=0.12, lw=0)
ax.annotate("Colombia midday\ndecline, 2024→2026", (88, 112), ha="right", fontsize=7, color=C[1])
ax.set_xlabel(r"Inertia, % of base case $H_0$"); ax.set_ylabel("CCT, fault at bus 7 (ms)")
ax.legend(frameon=False, loc="upper left")
fig.savefig(OUT / "fig_cct_inertia.pdf"); plt.close(fig)
stats["cct_scaling"] = [{"scale": float(s), "cct_ms": round(float(v), 1), "sqrt_ms": round(float(f), 1)}
                        for s, v, f in zip(scales, ccts, fit)]
stats["cct_at_colombia_drop"] = round(float(critical_clearing_time(with_inertia(model, h26 / h24), c)) * 1000, 1)

json.dump(stats, open(Path(__file__).parent / "stats.json", "w"), indent=1, default=float)
print(json.dumps(stats, indent=1, default=float))
