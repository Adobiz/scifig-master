#!/usr/bin/env python3
"""Template 1 - Panel b: Endpoint viability bars + individual replicates + significance brackets."""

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

    rng = np.random.default_rng(101)
    groups = ["Vehicle", "Inhibitor A", "Combo A+B"]
    data = [
        rng.normal(92.0, 4.2, size=8),
        rng.normal(54.0, 5.1, size=8),
        rng.normal(21.5, 3.6, size=8),
    ]

    plot_grouped_bars_with_points(ax, groups, data, tokens, colors=cols[:3], show_points=True, seed=101)
    ax.set_ylim(0, 125)
    ax.set_ylabel("Endpoint viability (%)")
    ax.set_title("48 h survival comparison")

    add_significance_bracket(ax, 0, 1, 105.0, p_value=0.0021, tokens=tokens)
    add_significance_bracket(ax, 0, 2, 118.0, p_value=0.00008, tokens=tokens)
    add_significance_bracket(ax, 1, 2, 68.0, p_value=0.0004, tokens=tokens)

    save_panel(fig, ax, out_svg, "B", tokens)


if __name__ == "__main__":
    main()
