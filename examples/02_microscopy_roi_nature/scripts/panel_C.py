#!/usr/bin/env python3
"""Template 2 - Panel c: Quantitative mitochondrial fragmentation index with significance brackets."""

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
    tokens, slot, out_svg, _ = load_panel_context("C")
    fig, ax = create_panel_figure(slot["width_mm"], slot["height_mm"], tokens, panel_id="C")
    cols = tokens["palette"]["colors"]

    rng = np.random.default_rng(303)
    groups = ["Control", "6 h", "24 h"]
    samples = [
        rng.normal(1.18, 0.14, size=9),
        rng.normal(2.05, 0.24, size=9),
        rng.normal(3.42, 0.31, size=9),
    ]

    plot_grouped_bars_with_points(ax, groups, samples, tokens, colors=cols[:3], show_points=True, seed=303)
    ax.set_ylim(0, 5.1)
    ax.set_xlabel("Treatment duration")
    ax.set_ylabel("Fragmentation index (a.u.)")
    ax.set_title("Mitochondrial fission")

    add_significance_bracket(ax, 0, 1, 2.85, p_value=0.0038, tokens=tokens)
    add_significance_bracket(ax, 1, 2, 4.18, p_value=0.0002, tokens=tokens)
    add_significance_bracket(ax, 0, 2, 4.68, p_value=0.00005, tokens=tokens)

    save_panel(fig, ax, out_svg, "C", tokens)


if __name__ == "__main__":
    main()
