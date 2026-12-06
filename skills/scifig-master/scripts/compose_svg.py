#!/usr/bin/env python3
"""Standalone CLI for deterministic multi-panel SVG composition."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scifig_core.compose_svg import compose_figure


def main() -> int:
    parser = argparse.ArgumentParser(description="Compose panel SVGs into a layered publication SVG.")
    parser.add_argument("spec", help="Path to figure_spec.yaml")
    parser.add_argument("--panels-dir", default=None, help="Directory holding panel_<id>.svg files")
    parser.add_argument("-o", "--output", default=None, help="Output master SVG path")
    parser.add_argument("--debug-guides", action="store_true", help="Include alignment verification guides")
    args = parser.parse_args()

    spec_p = Path(args.spec).resolve()
    panels_dir = Path(args.panels_dir).resolve() if args.panels_dir else (spec_p.parent / "panels")
    out_svg = Path(args.output).resolve() if args.output else (spec_p.parent / "exports" / "figure_final.svg")

    rep = compose_figure(spec_p, panels_dir, out_svg, debug_guides=args.debug_guides)
    cm = rep["canvas_mm"]
    print(f"✓ Composed {out_svg} ({cm['width']:.1f} × {cm['height']:.1f} mm, max axes drift = {rep['alignment']['max_drift_pt']:.3f} pt)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
