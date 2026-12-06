#!/usr/bin/env python3
"""Template 3 - Panel (b): IEEE steady-state accuracy comparison with statistical significance brackets."""

from __future__ import annotations

import numpy as np
from scifig_core.plot_runtime import (
    add_significance_bracket,
    create_panel_figure,
    load_panel_context,
    plot_grouped_bars_with_points,
    save_panel,
)


def main() -> None:
    tokens, slot, out_svg, _ = load_panel_context("B")
    fig, ax = create_panel_figure(slot["width_mm"], slot["height_mm"], tokens, panel_id="B")
    cols = tokens["palette"]["colors"]

    rng = np.random.default_rng(404)
    labels = ["SGD", "AdapClip", "Ours"]
    runs = [
        rng.normal(78.2, 1.4, size=5),
        rng.normal(84.6, 1.1, size=5),
        rng.normal(92.1, 0.7, size=5),
    ]

    plot_grouped_bars_with_points(ax, labels, runs, tokens, colors=cols[:3], show_points=True, seed=404)
    ax.set_ylim(68, 101)
    ax.set_xlabel("Optimization method")
    ax.set_ylabel("Final accuracy (%)")
    ax.set_title("Round 100 summary")

    add_significance_bracket(ax, 0, 1, 88.2, p_value=0.0045, tokens=tokens)
    add_significance_bracket(ax, 1, 2, 94.6, p_value=0.0003, tokens=tokens)
    add_significance_bracket(ax, 0, 2, 98.2, p_value=0.00002, tokens=tokens)

    save_panel(fig, ax, out_svg, "B", tokens)


if __name__ == "__main__":
    main()
