#!/usr/bin/env python3
"""Template 1 - Panel a: Normalized dose-response curves (short Y ticks 0.0-1.0)."""

from __future__ import annotations

import numpy as np
from scifig_core.plot_runtime import (
    create_panel_figure,
    load_panel_context,
    plot_line_with_band,
    save_panel,
)


def main() -> None:
    tokens, slot, out_svg, _ = load_panel_context("A")
    fig, ax = create_panel_figure(slot["width_mm"], slot["height_mm"], tokens, panel_id="A")
    cols = tokens["palette"]["colors"]

    dose = np.linspace(0, 10, 45)
    # 3 experimental arms with 95% CI bands
    ctrl = 0.94 - 0.06 / (1.0 + np.exp(-(dose - 6.0)))
    ctrl_ci = 0.035 + 0.005 * np.sin(dose)

    inhib = 0.92 / (1.0 + (dose / 4.2) ** 2.0) + 0.08
    inhib_ci = 0.045 * np.ones_like(dose)

    combo = 0.93 / (1.0 + (dose / 1.9) ** 2.4) + 0.04
    combo_ci = 0.038 * np.ones_like(dose)

    items = [
        plot_line_with_band(ax, dose, ctrl, ctrl - ctrl_ci, ctrl + ctrl_ci, label="Vehicle control", color=cols[0], tokens=tokens, linestyle="--"),
        plot_line_with_band(ax, dose, inhib, inhib - inhib_ci, inhib + inhib_ci, label="Inhibitor A", color=cols[1], tokens=tokens, marker="o", markevery=7),
        plot_line_with_band(ax, dose, combo, combo - combo_ci, combo + combo_ci, label="Combo A + B", color=cols[2], tokens=tokens, marker="s", markevery=7),
    ]

    ax.set_xlim(0, 10)
    ax.set_ylim(0.0, 1.08)
    ax.set_yticks([0.0, 0.25, 0.50, 0.75, 1.00])
    ax.set_xlabel("Concentration (µM)")
    ax.set_ylabel("Relative viability")
    ax.set_title("Dose-response profile")

    save_panel(fig, ax, out_svg, "A", tokens, legend_items=items)


if __name__ == "__main__":
    main()
