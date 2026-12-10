"""Regenerate the figures and result tables shown in the README.

    python scripts/make_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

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
BLUE, ORANGE = "#257de0", "#f47230"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 150,
    "font.size": 10,
    "axes.edgecolor": GRID,
    "axes.labelcolor": INK2,
    "axes.titlecolor": INK,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "xtick.color": INK2,
    "ytick.color": INK2,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "legend.frameon": False,
})


def swing_curves(model, contingency, cct):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=False)
    cases = [(cct - 0.010, "stable"), (cct + 0.010, "loses synchronism")]
    for ax, (tc, verdict) in zip(axes, cases):
        sim = simulate(model, contingency, tc, t_end=2.0)
        rel = sim.relative_angles_deg(ref=0)
        for g, color in ((1, BLUE), (2, ORANGE)):
            ax.plot(sim.t, rel[g], color=color, lw=2, label=f"Gen {g + 1} − Gen 1")
        ax.axvspan(0, tc, color=GRID, alpha=0.7, lw=0)
        ax.set_title(f"Cleared at {tc * 1000:.0f} ms: {verdict}")
        ax.set_xlabel("Time (s)")
        ax.set_xlim(0, 2.0)
    axes[0].set_ylabel("Rotor angle relative to Gen 1 (deg)")
    axes[0].legend(loc="upper right")
    fig.suptitle(
        f"WSCC 9-bus, {contingency.label.lower()}. Shaded: fault on. CCT = {cct * 1000:.0f} ms",
        x=0.01, ha="left", color=INK2, fontsize=9,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(OUT / "swing_curves.png")
    plt.close(fig)


def screening_chart(results):
    labels = [f"Bus {c.fault_bus}, trip {c.trip[0]}-{c.trip[1]}" for c, _ in results]
    ms = np.array([v for _, v in results]) * 1000
    fig, ax = plt.subplots(figsize=(7, 4.6))
    y = np.arange(len(ms))[::-1]
    ax.barh(y, ms, height=0.7, color=BLUE)
    for yi, v in zip(y, ms):
        ax.text(v + 4, yi, f"{v:.0f}", va="center", color=INK, fontsize=9)
    ax.set_yticks(y, labels)
    ax.set_xlabel("Critical clearing time (ms)")
    ax.set_xlim(0, ms.max() * 1.12)
    ax.grid(axis="y", visible=False)
    ax.set_title("Critical clearing time per contingency (shortest = most severe)")
    fig.tight_layout()
    fig.savefig(OUT / "cct_screening.png")
    plt.close(fig)


def inertia_chart(model, contingency):
    scales = np.array([1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4])
    ccts = np.array([critical_clearing_time(with_inertia(model, s), contingency) for s in scales])
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.plot(scales * 100, ccts * 1000, color=BLUE, lw=2, marker="o", ms=6)
    for s, v in ((scales[0], ccts[0]), (scales[-1], ccts[-1])):
        ax.annotate(f"{v * 1000:.0f} ms", (s * 100, v * 1000), textcoords="offset points",
                    xytext=(0, 9), ha="center", color=INK, fontsize=9)
    ax.set_xlabel("System inertia (% of original H)")
    ax.set_ylabel("Critical clearing time (ms)")
    ax.invert_xaxis()
    ax.set_ylim(0, ccts.max() * 1000 * 1.2)
    ax.set_title(f"Critical clearing time vs. system inertia ({contingency.label.lower()})")
    fig.tight_layout()
    fig.savefig(OUT / "cct_vs_inertia.png")
    plt.close(fig)
    return scales, ccts


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    model = build_model(wscc9())
    base = Contingency(fault_bus=7, trip=(5, 7))
    cct = critical_clearing_time(model, base)

    swing_curves(model, base, cct)
    results = screen_contingencies(model)
    screening_chart(results)
    scales, ccts = inertia_chart(model, base)

    print("| Contingency | CCT (ms) |\n|---|---|")
    for c, v in results:
        print(f"| {c.label} | {v * 1000:.0f} |")
    print("\n| Inertia (% of H) | CCT (ms) | Change |\n|---|---|---|")
    for s, v in zip(scales, ccts):
        print(f"| {s * 100:.0f}% | {v * 1000:.0f} | {(v / ccts[0] - 1) * 100:+.0f}% |")


if __name__ == "__main__":
    main()
