#!/usr/bin/env python3
"""Initialize a new SciFig-Master figure project directory (mirrors ppt-master project_manager.py)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scifig_core.tokens import list_journals, load_tokens


SPEC_TEMPLATE = """# SciFig-Master Figure Specification (Stage 1 Contract)
title: "{title}"
journal: "{journal}"          # nature | ieee
palette: "{palette}"          # okabe_ito | nature_npg | ieee_classic | tol_muted
theme: "{theme}"              # academic_pastel_clean | nature_minimal | local theme
paper_style: null             # optional path to paper_style.yaml entity lock

canvas:
  width: "{width}"            # single | one_half | double | numeric mm

layout:
  rows: 1
  cols: 2
  col_ratios: [1.0, 1.0]
  row_heights_mm: [58.0]
  align_axes: true            # 2-pass axes_bbox alignment across rows & columns

shared_legend:
  enabled: false
  position: "top"             # top | bottom
  height_mm: 6.5

panels:
  - id: A
    type: data
    row: 0
    col: 0
    script: "scripts/panel_A.py"
  - id: B
    type: data
    row: 0
    col: 1
    script: "scripts/panel_B.py"

annotations: []
"""

PANEL_STUB = """#!/usr/bin/env python3
\"\"\"Panel {pid} generator.\"\"\"

from __future__ import annotations

import numpy as np
from scifig_core.plot_runtime import (
    create_panel_figure,
    load_panel_context,
    plot_line_with_band,
    save_panel,
)


def main() -> None:
    tokens, slot, out_svg, _project_dir = load_panel_context("{pid}")
    fig, ax = create_panel_figure(slot["width_mm"], slot["height_mm"], tokens, panel_id="{pid}")

    x = np.linspace(0, 10, 40)
    y = np.sin(x) + 2.0
    item = plot_line_with_band(
        ax, x, y, y - 0.2, y + 0.2,
        label="Series 1",
        color=tokens["palette"]["colors"][0],
        tokens=tokens,
    )
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Signal (a.u.)")
    ax.set_title("Panel {pid}")
    save_panel(fig, ax, out_svg, "{pid}", tokens, legend_items=[item])


if __name__ == "__main__":
    main()
"""


def init_project(
    name: str,
    *,
    root_dir: Path,
    journal: str = "nature",
    width: str = "double",
    palette: str | None = None,
    theme: str = "academic_pastel_clean",
) -> Path:
    tokens = load_tokens(journal=journal, palette=palette)
    pal_name = tokens["palette"]["name"]
    stamp = datetime.now().strftime("%Y%m%d")
    proj_dir = root_dir / f"{name}_{stamp}" if not (root_dir / name).exists() else root_dir / f"{name}_{stamp}"
    proj_dir = root_dir / name
    proj_dir.mkdir(parents=True, exist_ok=True)

    for sub in ("data", "images", "panels", "scripts", "exports"):
        (proj_dir / sub).mkdir(exist_ok=True)

    spec_file = proj_dir / "figure_spec.yaml"
    if not spec_file.exists():
        spec_file.write_text(
            SPEC_TEMPLATE.format(title=name, journal=journal, palette=pal_name, width=width, theme=theme),
            encoding="utf-8",
        )

    for pid in ("A", "B"):
        stub = proj_dir / "scripts" / f"panel_{pid}.py"
        if not stub.exists():
            stub.write_text(PANEL_STUB.format(pid=pid), encoding="utf-8")

    lock_file = proj_dir / "spec_lock.md"
    if not lock_file.exists():
        lock_file.write_text(
            f"# Spec Lock: {name}\n\n"
            f"- Created: {stamp}\n"
            f"- Journal preset: `{journal}` (`{width}` column = {tokens['dimensions_mm'].get(width, width)} mm)\n"
            f"- Theme Pack: `{theme}`\n"
            f"- Palette: `{pal_name}`\n"
            f"- Status: DRAFT (confirm `figure_spec.yaml` before Stage 2 panel generation)\n",
            encoding="utf-8",
        )
    return proj_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize a SciFig-Master figure project.")
    parser.add_argument("name", help="Project directory name (e.g. fig1_ablation)")
    parser.add_argument("--root", default=".", help="Parent directory for the project (default: current dir)")
    parser.add_argument("--journal", default="nature", choices=list_journals(), help="Journal preset")
    parser.add_argument("--width", default="double", help="Column width: single | one_half | double | mm")
    parser.add_argument("--palette", default=None, help="Palette override (e.g. okabe_ito)")
    parser.add_argument("--theme", default="academic_pastel_clean", help="Theme Pack name (e.g. academic_pastel_clean)")
    args = parser.parse_args()

    proj = init_project(
        args.name,
        root_dir=Path(args.root).resolve(),
        journal=args.journal,
        width=args.width,
        palette=args.palette,
        theme=args.theme,
    )
    print(f"✓ Initialized SciFig project: {proj}")
    print(f"  Edit {proj / 'figure_spec.yaml'}, then run build_figure.py {proj}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
