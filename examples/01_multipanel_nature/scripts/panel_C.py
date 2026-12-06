#!/usr/bin/env python3
"""Template 1 - Panel c: Transcript kinetics with WIDE Y tick labels (0..25,000) to prove axes_bbox sync."""

from __future__ import annotations

import numpy as np
from matplotlib.ticker import FuncFormatter
from scifig_core.plot_runtime import (
    create_panel_figure,
    load_panel_context,
    plot_line_with_band,
    save_panel,
)


def main() -> None:
    tokens, slot, out_svg, _ = load_panel_context("C")
    fig, ax = create_panel_figure(slot["width_mm"], slot["height_mm"], tokens, panel_id="C")
    cols = tokens["palette"]["colors"]

    t = np.linspace(0, 48, 36)
    ctrl = 21500.0 * (1.0 - 0.15 * np.exp(-t / 18.0))
    inhib = 18000.0 * np.exp(-t / 30.0) + 3500.0
    combo = 18000.0 * np.exp(-t / 11.0) + 1200.0

    items = [
        plot_line_with_band(ax, t, ctrl, ctrl - 1200, ctrl + 1200, label="Vehicle control", color=cols[0], tokens=tokens, linestyle="--"),
        plot_line_with_band(ax, t, inhib, inhib - 1050, inhib + 1050, label="Inhibitor A", color=cols[1], tokens=tokens, marker="o", markevery=6),
        plot_line_with_band(ax, t, combo, combo - 800, combo + 800, label="Combo A + B", color=cols[2], tokens=tokens, marker="s", markevery=6),
    ]

    ax.set_xlim(0, 48)
    ax.set_xticks([0, 12, 24, 36, 48])
    ax.set_ylim(0, 26000)
    ax.set_yticks([0, 5000, 10000, 15000, 20000, 25000])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
    ax.set_xlabel("Incubation time (h)")
    ax.set_ylabel("Target mRNA (copies)")
    ax.set_title("Transcript depletion kinetics")

    save_panel(fig, ax, out_svg, "C", tokens, legend_items=items)


if __name__ == "__main__":
    main()
