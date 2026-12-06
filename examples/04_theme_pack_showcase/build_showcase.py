#!/usr/bin/env python3
"""Example 05: Theme Pack Showcase — render ONE figure under any Theme Pack (`--theme`).

Demonstrates zero-drift aesthetic reuse across:
  - `scifig_core.theme` (`load_theme`, `entity_color`, `paper_style.yaml`)
  - `scifig_core.chrome` (`create_themed_svg`, `draw_panel_card`, `draw_stage_card`,
    `draw_raincloud_row`, `draw_check_badge`, `draw_mini_arrow`, `draw_footer_bar`)
  - `scifig_core.mathtex` (`embed_mathtex` STIX vector LaTeX equations)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np
from lxml import etree
from scipy.stats import gaussian_kde

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "skills" / "scifig-master" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from scifig_core.chrome import (
    add_arrow_marker,
    add_line,
    add_rect,
    add_text,
    create_themed_svg,
    draw_check_badge,
    draw_footer_bar,
    draw_mini_arrow,
    draw_panel_card,
    draw_raincloud_row,
    draw_stage_card,
)
from scifig_core.export_fig import export_figure
from scifig_core.fig_linter import lint_svg
from scifig_core.mathtex import embed_mathtex
from scifig_core.theme import entity_color, load_theme


def build_showcase(
    theme_name: str = "academic_pastel_clean",
    *,
    paper_style: Path | None = None,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    theme = load_theme(theme_name, paper_style=paper_style)
    journal = theme.get("base_journal", "ieee")
    w_mm = float(theme["journal_tokens"]["dimensions_mm"]["double"])
    h_mm = 74.0

    out_path = (out_dir or (Path(__file__).resolve().parent / "exports")).resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    root, defs, w_pt, h_pt = create_themed_svg(w_mm, h_mm, theme, journal=journal)
    surf = theme["surfaces"]
    ink = theme["ink"]
    sem = theme["semantic"]
    ch = theme["chrome"]
    font = ch["font_sans"]

    add_arrow_marker(defs, "arrow-main", surf["axis"])

    layer = etree.SubElement(root, "{http://www.w3.org/2000/svg}g", {"id": "layer-showcase"})
    gap = float(ch["panel_gap_pt"])
    pw = (w_pt - 8.0 - gap) / 2.0
    ph = h_pt - 28.5

    # ------------------------------------------------------------------
    # Panel (a): Mini 3-Stage Themed Pipeline + STIX LaTeX Formula Card
    # ------------------------------------------------------------------
    title_a = "(a) Theme-Locked Pipeline & Math" if journal == "ieee" else "a  Theme-Locked Pipeline & Math"
    ga, top_a = draw_panel_card(
        layer,
        4.0,
        4.0,
        pw,
        ph,
        title_a,
        theme,
        pill_text=f"Theme: {theme['name']}",
        pill_tone="neutral",
        card_id="panel-a",
    )

    sw_box = (pw - 28.0) / 3.0
    sy_box = top_a + 10.0
    sh_box = 78.0
    stage_defs = [
        ("stage_a", "1. Preprocess", r"$\tilde{x} = (x - \mu)/\sigma$", "Normalize"),
        ("stage_b", "2. Estimate", r"$\hat{\theta} = \arg\min_\theta \mathcal{L}(\theta)$", "Fit model"),
        ("stage_c", "3. Validate", r"$\mathrm{CI}_{95\%} = \hat{\mu} \pm 1.96\,s$", "Audit error"),
    ]
    for idx, (st_key, st_title, tex, sub) in enumerate(stage_defs):
        bx = 4.0 + 8.0 + idx * (sw_box + 6.0)
        st_g, st_top = draw_stage_card(ga, bx, sy_box, sw_box, sh_box, st_title, st_key, theme, card_id=f"mini-{st_key}")
        st_tok = theme["stages"][st_key]
        add_rect(st_g, bx + 4.5, st_top + 8.0, sw_box - 9.0, 24.0, fill="#FFFFFF", stroke=st_tok["border"], sw=0.6, rx=2.5)
        embed_mathtex(st_g, defs, tex, bx + sw_box / 2.0, st_top + 20.0, fontsize_pt=6.4, color=ink["primary"], uid=f"{theme['name']}_{idx}")
        draw_check_badge(st_g, bx + 11.0, st_top + 44.0, r=2.6, fill=sem["positive"])
        add_text(st_g, bx + 16.5, st_top + 44.0, sub, size=6.0, fill=ink["muted"], anchor="start", family=font)
        if idx < 2:
            ax1 = bx + sw_box
            ax2 = ax1 + 5.2
            add_line(ga, ax1, sy_box + sh_box / 2.0, ax2, sy_box + sh_box / 2.0, stroke=surf["axis"], sw=0.9, marker_end="arrow-main")

    # Entity color lock strip inside Panel (a)
    strip_y = sy_box + sh_box + 12.0
    add_rect(ga, 12.0, strip_y, pw - 16.0, 42.0, fill="#FFFFFF", stroke=surf["panel_border"], sw=0.65, rx=3.2)
    add_text(ga, 18.0, strip_y + 10.5, "Locked semantic & series colors (reused across every figure):", size=6.0, weight="bold", fill=ink["muted"], anchor="start", family=font)
    ents = [
        ("Method A", entity_color(theme, "MethodA", sem["hero"])),
        ("Method B", entity_color(theme, "MethodB", sem["secondary"])),
        ("Ch. 1", entity_color(theme, "Channel1", theme["modalities"]["text"]["main"])),
        ("Ch. 2", entity_color(theme, "Channel2", theme["modalities"]["audio"]["main"])),
        ("Ch. 3", entity_color(theme, "Channel3", theme["modalities"]["vision"]["main"])),
    ]
    ex = 18.0
    for lbl, col in ents:
        add_rect(ga, ex, strip_y + 23.0, 7.0, 7.0, fill=col, stroke="none", rx=1.6)
        add_text(ga, ex + 9.5, strip_y + 26.5, lbl, size=6.0, weight="bold", fill=ink["primary"], anchor="start", family=font)
        ex += 48.0 if "Method" in lbl else 38.0

    # ------------------------------------------------------------------
    # Panel (b): Theme-Driven Half-Violin Raincloud Demo (Synthetic Illustrative)
    # ------------------------------------------------------------------
    px_b = 4.0 + pw + gap
    title_b = "(b) Shared Raincloud Component" if journal == "ieee" else "b  Shared Raincloud Component"
    gb, top_b = draw_panel_card(
        layer,
        px_b,
        4.0,
        pw,
        ph,
        title_b,
        theme,
        pill_text="Illustrative B = 1,000",
        pill_tone="positive",
        card_id="panel-b",
    )

    ax_x, ax_y = px_b + 52.0, top_b + 10.0
    ax_w, ax_h = pw - 62.0, ph - (top_b - 4.0) - 34.0
    x_min, x_max = -0.04, 0.04

    def sx(v: float) -> float:
        return ax_x + (v - x_min) / (x_max - x_min) * ax_w

    xz = sx(0.0)
    add_rect(gb, ax_x, ax_y, xz - ax_x, ax_h, fill=surf["left_zone"], stroke="none", opacity=0.75)
    add_rect(gb, xz, ax_y, ax_x + ax_w - xz, ax_h, fill=surf["right_zone"], stroke="none", opacity=0.75)
    add_text(gb, xz - 5.0, ax_y + 7.0, "Favors Ours", size=6.0, weight="bold", style="italic", fill=sem["hero_ink"], anchor="end", family=font)
    draw_mini_arrow(gb, xz - 45.0, ax_y + 7.1, xz - 53.0, color=sem["hero_ink"])
    add_text(gb, xz + 5.0, ax_y + 7.0, "Favors Base", size=6.0, weight="bold", style="italic", fill=sem["secondary_ink"], anchor="start", family=font)
    draw_mini_arrow(gb, xz + 44.0, ax_y + 7.1, xz + 52.0, color=sem["secondary_ink"])
    add_line(gb, ax_x, ax_y + 13.5, ax_x + ax_w, ax_y + 13.5, stroke=surf["grid"], sw=0.55)
    add_line(gb, xz, ax_y, xz, ax_y + ax_h, stroke=surf["axis"], sw=0.9, dash="3.0,2.0")

    rng = np.random.default_rng(2026)
    demo_rows = [
        ("Ours \u2212 Base A", -0.016, 0.006, sem["hero"], sem["hero_ink"]),
        ("Ours \u2212 Base B", -0.002, 0.007, sem["neutral"], sem["neutral_ink"]),
        ("Ours \u2212 Heavy", +0.015, 0.006, sem["secondary"], sem["secondary_ink"]),
    ]
    row_ys = [ax_y + 34.0, ax_y + 72.0, ax_y + 110.0]
    for idx, ((lbl, mu, sd, col, ink_c), yc) in enumerate(zip(demo_rows, row_ys)):
        vals = rng.normal(mu, sd, size=1000)
        xs = np.linspace(vals.min(), vals.max(), 100)
        ys = gaussian_kde(vals)(xs)
        ys /= ys.max()
        lo, hi = np.quantile(vals, [0.025, 0.975])
        sub = rng.choice(vals, 120, replace=False)

        add_line(gb, ax_x, yc, ax_x + ax_w, yc, stroke=surf["grid"], sw=0.45)
        add_text(gb, ax_x - 5.5, yc, lbl, size=6.1, weight="bold", fill=ink["primary"], anchor="end", family=font)
        draw_raincloud_row(
            gb,
            sx,
            yc,
            kde_x=xs,
            kde_y=ys,
            mean=float(vals.mean()),
            ci_lo=float(lo),
            ci_hi=float(hi),
            samples=sub,
            color=col,
            ink_color=ink_c,
            cloud_max_h=11.0,
            seed=100 + idx,
        )

    add_rect(gb, ax_x, ax_y, ax_w, ax_h, fill="none", stroke=surf["panel_border"], sw=0.6)
    add_line(gb, ax_x, ax_y + ax_h, ax_x + ax_w, ax_y + ax_h, stroke=surf["axis"], sw=0.85)
    for xv in (-0.03, -0.015, 0.0, 0.015, 0.03):
        gx = sx(xv)
        add_line(gb, gx, ax_y + ax_h, gx, ax_y + ax_h + 2.4, stroke=surf["axis"], sw=0.7)
        t_lbl = "0" if abs(xv) < 1e-9 else f"{xv:+.3f}".replace("-", "\u2212")
        add_text(gb, gx, ax_y + ax_h + 8.0, t_lbl, size=6.0, fill=ink["muted"], family=font)
    add_text(gb, ax_x + ax_w / 2.0, 4.0 + ph - 7.5, "Illustrative \u0394 metric (negative favors Ours)", size=6.2, weight="bold", fill=ink["primary"], family=font)

    # Unified Bottom Footer Bar
    draw_footer_bar(
        layer,
        4.0,
        h_pt - 20.5,
        w_pt - 8.0,
        16.5,
        theme,
        swatches=[
            (sem["hero"], "Hero / CI < 0", 54.0),
            (sem["neutral"], "Inconclusive", 50.0),
            (sem["secondary"], "Baseline / CI > 0", 66.0),
        ],
        note=f"Rendered from identical script using Theme Pack '{theme['name']}' (journal={journal}).",
    )

    stem = f"showcase_{theme['name']}"
    svg_path = out_path / f"{stem}.svg"
    svg_path.write_bytes(etree.tostring(root, xml_declaration=True, encoding="utf-8", pretty_print=True))

    lint_rep = lint_svg(svg_path, journal=journal, palette=theme.get("base_palette", "okabe_ito"))
    exports = export_figure(svg_path, out_path, stem=stem, formats=("pdf", "png300"))
    return {"svg": str(svg_path), "lint": lint_rep, "exports": exports, "theme": theme["name"]}


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Theme Pack visual showcase.")
    parser.add_argument("--theme", default="academic_pastel_clean", help="Theme Pack name")
    parser.add_argument("--paper-style", default=None, help="Optional paper_style.yaml path")
    args = parser.parse_args()

    res = build_showcase(args.theme, paper_style=Path(args.paper_style) if args.paper_style else None)
    lr = res["lint"]
    print(f"✓ Built showcase for theme '{res['theme']}': Linter={lr['status']} (errors={lr['error_count']}, warnings={lr['warning_count']})")
    for k, v in res["exports"].items():
        print(f"  [{k:>6}] {v}")
    return 0 if lr["error_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
