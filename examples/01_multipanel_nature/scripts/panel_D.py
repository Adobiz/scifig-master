#!/usr/bin/env python3
"""Template 1 - Panel d: Biomarker correlation scatter with linear regression and 95% confidence band."""

from __future__ import annotations

import numpy as np
from scipy import stats
from scifig_core.plot_runtime import (
    create_panel_figure,
    load_panel_context,
    save_panel,
)


def main() -> None:
    tokens, slot, out_svg, _ = load_panel_context("D")
    fig, ax = create_panel_figure(slot["width_mm"], slot["height_mm"], tokens, panel_id="D")
    cols = tokens["palette"]["colors"]

    rng = np.random.default_rng(202)
    x_ctrl = rng.uniform(6.2, 8.8, 12)
    x_inh = rng.uniform(3.4, 6.4, 12)
    x_cmb = rng.uniform(0.8, 3.6, 12)

    all_x = np.concatenate([x_ctrl, x_inh, x_cmb])
    all_y = 10.2 * all_x + 4.5 + rng.normal(0, 6.0, size=len(all_x))

    for arr_x, arr_y, col in (
        (all_x[:12], all_y[:12], cols[0]),
        (all_x[12:24], all_y[12:24], cols[1]),
        (all_x[24:], all_y[24:], cols[2]),
    ):
        ax.scatter(
            arr_x,
            arr_y,
            s=(tokens["markers"]["size_pt"] * 1.1) ** 2,
            color=col,
            alpha=0.85,
            edgecolor=tokens["colors"]["background"],
            linewidth=0.4,
            zorder=4,
        )

    slope, intercept, r_val, p_val, _ = stats.linregress(all_x, all_y)
    x_line = np.linspace(0.5, 9.2, 60)
    y_line = slope * x_line + intercept
    resid = all_y - (slope * all_x + intercept)
    s_err = np.sqrt(np.sum(resid**2) / (len(all_x) - 2))
    t_crit = stats.t.ppf(0.975, df=len(all_x) - 2)
    ci = t_crit * s_err * np.sqrt(1.0 / len(all_x) + (x_line - np.mean(all_x)) ** 2 / np.sum((all_x - np.mean(all_x)) ** 2))

    ax.fill_between(x_line, y_line - ci, y_line + ci, color=tokens["colors"]["muted"], alpha=0.18, linewidth=0.0, zorder=2)
    ax.plot(x_line, y_line, color=tokens["colors"]["ink"], linewidth=tokens["strokes_pt"]["regular"], zorder=3)

    ax.text(
        0.05,
        0.93,
        f"R² = {r_val**2:.2f}\np < 10⁻⁴",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=tokens["typography"]["annotation_pt"],
        color=tokens["colors"]["ink"],
    )

    ax.set_xlim(0.2, 9.5)
    ax.set_ylim(0, 108)
    ax.set_xlabel("Pathway score (log₂ FC)")
    ax.set_ylabel("Viability index (%)")
    ax.set_title("Biomarker correlation")

    save_panel(fig, ax, out_svg, "D", tokens)


if __name__ == "__main__":
    main()
