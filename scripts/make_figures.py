"""Regenerate the README figures (light and dark versions) and result tables.

    python scripts/make_figures.py
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import offset_copy

from gridstab import (
    Contingency,
    build_model,
    critical_clearing_time,
    screen_contingencies,
    simulate,
    with_inertia,
    wscc9,
)

OUT = Path(__file__).resolve().parents[1] / "docs" / "figures"
BREAKER_S = 5 / 60  # 5-cycle breaker clearing at 60 Hz
SOURCE = "Source: WSCC 3-machine, 9-bus system (Anderson & Fouad, 2003). Classical model, computed with gridstab."


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str
    ink: str
    ink2: str
    grid: str
    band: str
    c1: str
    c2: str
    fill: str


THEMES = (
    Theme("light", bg="#ffffff", ink="#191919", ink2="#666666", grid="#e8e8e8",
          band="#f0f0f0", c1="#257de0", c2="#f47230", fill="#dbe9fa"),
    Theme("dark", bg="#0d1117", ink="#efefef", ink2="#9c9c9c", grid="#262c36",
          band="#1c222b", c1="#338ced", c2="#e76624", fill="#16304f"),
)

FONT = next(
    (f for f in ("Segoe UI", "Inter", "Helvetica Neue", "Arial")
     if any(e.name == f for e in font_manager.fontManager.ttflist)),
    "DejaVu Sans",
)


def style(t: Theme) -> None:
    plt.rcParams.update({
        "font.family": FONT,
        "font.size": 10,
        "figure.dpi": 100,
        "savefig.dpi": 200,
        "figure.facecolor": t.bg,
        "axes.facecolor": t.bg,
        "savefig.facecolor": t.bg,
        "axes.edgecolor": t.grid,
        "axes.labelcolor": t.ink2,
        "axes.labelsize": 9.5,
        "axes.titlesize": 10.5,
        "axes.titlecolor": t.ink,
        "axes.titleweight": "semibold",
        "axes.titlelocation": "left",
        "axes.titlepad": 10,
        "axes.grid": True,
        "axes.axisbelow": True,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "grid.color": t.grid,
        "grid.linewidth": 0.8,
        "xtick.color": t.ink2,
        "ytick.color": t.ink2,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "xtick.major.pad": 6,
        "ytick.major.pad": 6,
        "legend.frameon": False,
        "legend.fontsize": 9,
        "legend.labelcolor": t.ink,
    })


def header(fig, t: Theme, title: str, subtitle: str, top: float = 0.955) -> None:
    fig.text(0.035, top, title, color=t.ink, fontsize=14, fontweight="semibold", va="top")
    below = offset_copy(fig.transFigure, fig=fig, y=-26, units="points")
    fig.text(0.035, top, subtitle, color=t.ink2, fontsize=10, va="top", transform=below)


def legend_row(fig, handles, top: float = 0.955) -> None:
    """Legend placed a fixed distance under the subtitle, outside the plot area."""
    fig.legend(handles=handles, loc="upper left", ncol=len(handles), handlelength=1.8,
               columnspacing=1.8, borderaxespad=0, borderpad=0,
               bbox_to_anchor=(0.03, top),
               bbox_transform=offset_copy(fig.transFigure, fig=fig, y=-52, units="points"))


def footer(fig, t: Theme) -> None:
    fig.text(0.035, 0.03, SOURCE, color=t.ink2, fontsize=8, va="bottom")


def save(fig, stem: str, t: Theme) -> None:
    fig.savefig(OUT / f"{stem}_{t.name}.png")
    plt.close(fig)


# --------------------------------------------------------------------------------

def swing_curves(model, contingency, cct, t: Theme) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.4), sharey=True)
    fig.subplots_adjust(left=0.075, right=0.975, top=0.69, bottom=0.17, wspace=0.08)
    header(fig, t, "Rotor angle swings after a fault at bus 7",
           f"The same fault cleared 10 ms before and 10 ms after the critical clearing time "
           f"({cct * 1000:.0f} ms), by tripping line 5-7")

    cases = [(cct - 0.010, "Stable: the generators swing back together"),
             (cct + 0.010, "Unstable: generators 2 and 3 pull away")]
    for ax, (tc, verdict) in zip(axes, cases):
        sim = simulate(model, contingency, tc, t_end=2.0)
        rel = sim.relative_angles_deg(ref=0)
        ax.axvspan(0, tc, color=t.band, lw=0, zorder=0)
        ax.axhline(180, color=t.ink2, lw=1, ls=(0, (4, 3)), zorder=1)
        for g, color in ((1, t.c1), (2, t.c2)):
            ax.plot(sim.t, rel[g], color=color, lw=2.2, solid_capstyle="round", zorder=3)
        ax.set_title(f"Cleared at {tc * 1000:.0f} ms  ·  {verdict}")
        ax.set_xlim(0, 2.0)
        ax.set_xticks(np.arange(0, 2.01, 0.5))
        ax.set_xlabel("Time after fault (s)")
        ax.grid(axis="x", visible=False)

        if sim.stable:
            ax.text(1.98, 186, "180° separation: loss of synchronism", color=t.ink2,
                    fontsize=8.5, ha="right", va="bottom")
        else:
            end_t = sim.t[-1]
            for g, color in ((1, t.c1), (2, t.c2)):
                ax.plot(end_t, rel[g][-1], marker="o", ms=7, color=color,
                        mec=t.bg, mew=2, zorder=4)
            ax.annotate(
                f"Synchronism lost at {end_t:.2f} s;\nthe simulation stops here",
                xy=(end_t, rel[1][-1]), xytext=(1.2, rel[1][-1]), color=t.ink, fontsize=9,
                va="center", ha="left",
                arrowprops=dict(arrowstyle="-", color=t.ink2, lw=0.9, shrinkA=4, shrinkB=9),
            )

    axes[0].set_ylabel("Rotor angle relative to generator 1 (°)")
    axes[0].set_ylim(-45, 380)
    axes[0].set_yticks([0, 90, 180, 270, 360])
    handles = [
        Line2D([], [], color=t.c1, lw=2.2, label="Generator 2 − generator 1"),
        Line2D([], [], color=t.c2, lw=2.2, label="Generator 3 − generator 1"),
        Patch(facecolor=t.band, edgecolor=t.grid, label="Fault on"),
    ]
    legend_row(fig, handles)
    footer(fig, t)
    save(fig, "swing_curves", t)


def screening_chart(results, t: Theme) -> None:
    labels = [f"Bus {c.fault_bus}  ·  line {c.trip[0]}-{c.trip[1]}" for c, _ in results]
    ms = np.array([v for _, v in results]) * 1000
    breaker = BREAKER_S * 1000

    fig, ax = plt.subplots(figsize=(10, 6.6))
    fig.subplots_adjust(left=0.18, right=0.95, top=0.82, bottom=0.12)
    header(fig, t, "Critical clearing time for every contingency",
           "Three-phase fault at a bus, cleared by tripping the line. "
           "Shorter bars are more severe.")

    y = np.arange(len(ms))[::-1]
    ax.barh(y, ms, height=0.62, color=t.c1, zorder=2)
    for yi, v in zip(y, ms):
        ax.text(v + 5, yi, f"{v:.0f} ms", va="center", ha="left", color=t.ink, fontsize=9)
    ax.axvline(breaker, color=t.ink, lw=1.1, ls=(0, (4, 3)), zorder=3)
    ax.text(-0.015, 1.0, "Faulted bus  ·  tripped line", transform=ax.transAxes,
            color=t.ink2, fontsize=8.5, ha="right", va="bottom")
    ax.text(breaker, len(ms) - 0.25, f"  Breaker clearing, 5 cycles ({breaker:.0f} ms)",
            color=t.ink, fontsize=8.5, ha="left", va="bottom")

    ax.set_yticks(y, labels)
    ax.tick_params(axis="y", colors=t.ink, labelsize=9.5)
    ax.set_ylim(-0.6, len(ms) + 0.35)
    ax.set_xlim(0, ms.max() * 1.13)
    ax.set_xlabel("Critical clearing time (ms)")
    ax.grid(axis="y", visible=False)
    footer(fig, t)
    save(fig, "cct_screening", t)


def inertia_chart(model, contingency, t: Theme):
    scales = np.array([1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4])
    ccts = np.array([critical_clearing_time(with_inertia(model, s), contingency, tol=1e-4)
                     for s in scales]) * 1000
    breaker = BREAKER_S * 1000
    s_fine = np.linspace(0.38, 1.02, 200)
    theory = ccts[0] * np.sqrt(s_fine)

    fig, ax = plt.subplots(figsize=(10, 5.6))
    fig.subplots_adjust(left=0.09, right=0.96, top=0.76, bottom=0.15)
    header(fig, t, "Less inertia leaves less time to clear a fault",
           "Critical clearing time for the bus-7 fault as every generator's inertia H is "
           "scaled down")

    x, xf = scales * 100, s_fine * 100
    ax.fill_between(xf, breaker, theory, color=t.fill, lw=0, zorder=1)
    ax.axhline(breaker, color=t.ink, lw=1.1, ls=(0, (4, 3)), zorder=2)
    ax.plot(xf, theory, color=t.ink2, lw=1.2, zorder=3)
    ax.plot(x, ccts, ls="none", marker="o", ms=8, color=t.c1, mec=t.bg, mew=2, zorder=4)

    ax.annotate(f"{ccts[0]:.0f} ms", (x[0], ccts[0]), textcoords="offset points",
                xytext=(0, 12), ha="center", color=t.ink, fontsize=9.5, fontweight="semibold")
    ax.annotate(f"{ccts[-1]:.0f} ms", (x[-1], ccts[-1]), textcoords="offset points",
                xytext=(0, 12), ha="center", color=t.ink, fontsize=9.5, fontweight="semibold")
    margin_hi, margin_lo = ccts[0] - breaker, ccts[-1] - breaker
    ax.text(72, (breaker + ccts[np.argmin(abs(scales - 0.7))]) / 2 - 3,
            f"Safety margin over breaker clearing\nshrinks from {margin_hi:.0f} ms to {margin_lo:.0f} ms",
            color=t.ink, fontsize=9, ha="center", va="center")
    ax.text(101.5, breaker - 4, f"Breaker clearing, 5 cycles ({breaker:.0f} ms)", color=t.ink,
            fontsize=8.5, ha="left", va="top")

    ax.set_xlim(102, 38)
    ax.set_ylim(60, 180)
    ax.set_yticks([60, 80, 100, 120, 140, 160, 180])
    ax.set_xticks(x, [f"{v:.0f}%" for v in x])
    ax.set_xlabel("System inertia (% of original H)")
    ax.set_ylabel("Critical clearing time (ms)")
    ax.grid(axis="x", visible=False)
    handles = [
        Line2D([], [], ls="none", marker="o", ms=8, color=t.c1, mec=t.bg, mew=2,
               label="Simulated"),
        Line2D([], [], color=t.ink2, lw=1.2, label="Theory: CCT scales with √H"),
        Patch(facecolor=t.fill, label="Margin over breaker clearing"),
    ]
    legend_row(fig, handles)
    footer(fig, t)
    save(fig, "cct_vs_inertia", t)
    return scales, ccts


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    model = build_model(wscc9())
    base = Contingency(fault_bus=7, trip=(5, 7))
    cct = critical_clearing_time(model, base)
    results = screen_contingencies(model)

    for t in THEMES:
        style(t)
        swing_curves(model, base, cct, t)
        screening_chart(results, t)
        scales, ccts = inertia_chart(model, base, t)

    print("| Contingency | CCT (ms) |\n|---|---|")
    for c, v in results:
        print(f"| {c.label} | {v * 1000:.0f} |")
    print("\n| Inertia (% of H) | CCT (ms) | Change |\n|---|---|---|")
    for s, v in zip(scales, ccts):
        print(f"| {s * 100:.0f}% | {v:.0f} | {(v / ccts[0] - 1) * 100:+.0f}% |")


if __name__ == "__main__":
    main()
