"""Shared chart style: light and dark themes matching GitHub's backgrounds."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.transforms import offset_copy

OUT = Path(__file__).resolve().parents[1] / "docs" / "figures"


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
    seq: tuple[str, str, str]  # ordinal ramp, oldest -> newest (newest most prominent)


THEMES = (
    Theme("light", bg="#ffffff", ink="#191919", ink2="#666666", grid="#e8e8e8",
          band="#f0f0f0", c1="#257de0", c2="#f47230", fill="#dbe9fa",
          seq=("#84b9f3", "#2370cd", "#0e3d7e")),
    Theme("dark", bg="#0d1117", ink="#efefef", ink2="#9c9c9c", grid="#262c36",
          band="#1c222b", c1="#338ced", c2="#e76624", fill="#16304f",
          seq=("#1757ac", "#338ced", "#9dc8f7")),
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
    """Legend a fixed distance under the subtitle, outside the plot area."""
    fig.legend(handles=handles, loc="upper left", ncol=len(handles), handlelength=1.8,
               columnspacing=1.8, borderaxespad=0, borderpad=0,
               bbox_to_anchor=(0.03, top),
               bbox_transform=offset_copy(fig.transFigure, fig=fig, y=-52, units="points"))


def footer(fig, t: Theme, text: str) -> None:
    fig.text(0.035, 0.03, text, color=t.ink2, fontsize=8, va="bottom")


def save(fig, stem: str, t: Theme) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{stem}_{t.name}.png")
    plt.close(fig)
