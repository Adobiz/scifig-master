#!/usr/bin/env python3
"""Standalone CLI for SciFig-Master journal compliance linter."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scifig_core.fig_linter import lint_svg


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint a composed scientific SVG against journal rules.")
    parser.add_argument("svg", help="Path to composed SVG file")
    parser.add_argument("--journal", default=None, help="Journal preset override (nature | ieee)")
    parser.add_argument("--palette", default=None, help="Palette override")
    parser.add_argument("--colors", type=int, default=4, help="Number of leading palette colors to check for CVD")
    args = parser.parse_args()

    rep = lint_svg(args.svg, journal=args.journal, palette=args.palette, palette_colors_count=args.colors)
    print(f"[{rep['status']}] {rep['svg']} ({rep['journal']} / {rep['palette']})")
    typo = rep["checks"]["typography"]
    cvd = rep["checks"]["cvd_palette"]
    print(
        f"  Canvas: {rep['checks']['canvas_mm']['width']} × {rep['checks']['canvas_mm']['height']} mm | "
        f"Text: {typo['text_elements']} nodes ({typo['min_pt']}–{typo['max_pt']} pt, min {typo['allowed_min_pt']} pt) | "
        f"CVD min ΔE: {cvd['min_delta_e']}"
    )
    for err in rep["errors"]:
        print(f"  ✗ ERROR [{err['rule']}]: {err['message']}")
    for warn in rep["warnings"]:
        print(f"  ! WARN  [{warn['rule']}]: {warn['message']}")
    return 1 if rep["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
