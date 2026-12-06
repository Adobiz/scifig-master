#!/usr/bin/env python3
"""Template 3 - Panel (a): IEEE time-series convergence curves with 95% confidence bands."""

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

    epochs = np.linspace(0, 100, 51)
    base = 52.0 + 27.5 * (1.0 - np.exp(-epochs / 34.0))
    base_ci = 1.9 + 1.1 * np.exp(-epochs / 45.0)

    clip = 53.0 + 32.5 * (1.0 - np.exp(-epochs / 25.0))
    clip_ci = 1.4 + 0.9 * np.exp(-epochs / 40.0)

    ours = 54.0 + 38.2 * (1.0 - np.exp(-epochs / 16.0))
    ours_ci = 0.95 + 0.7 * np.exp(-epochs / 30.0)

    items = [
        plot_line_with_band(ax, epochs, base, base - base_ci, base + base_ci, label="Standard SGD", color=cols[0], tokens=tokens, linestyle="--", marker="^", markevery=8),
        plot_line_with_band(ax, epochs, clip, clip - clip_ci, clip + clip_ci, label="Adaptive Clip", color=cols[1], tokens=tokens, linestyle="-.", marker="s", markevery=8),
        plot_line_with_band(ax, epochs, ours, ours - ours_ci, ours + ours_ci, label="Proposed (Ours)", color=cols[2], tokens=tokens, linestyle="-", marker="o", markevery=8),
    ]

    ax.axhline(90.0, color=tokens["colors"]["muted"], linewidth=0.65, linestyle=":", zorder=1)
    ax.text(
        98.5,
        88.7,
        "Target 90%",
        ha="right",
        va="top",
        fontsize=tokens["typography"]["annotation_pt"],
        color=tokens["colors"]["muted"],
    )

    ax.set_xlim(0, 100)
    ax.set_ylim(50, 96)
    ax.set_xlabel("Communication rounds")
    ax.set_ylabel("Top-1 accuracy (%)")
    ax.set_title("Convergence trajectory (mean ± 95% CI, n = 5)")

    save_panel(fig, ax, out_svg, "A", tokens, legend_items=items)


if __name__ == "__main__":
    main()
