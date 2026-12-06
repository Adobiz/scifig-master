#!/usr/bin/env python3
"""CLI: Extract candidate journal style tokens from reference figures (PNG/JPG/TIFF/SVG)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scifig_core.style_extract import extract_style_corpus
from scifig_core.tokens import list_journals


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract statistical style tokens (palette, strokes, typography, whitespace) from reference figures."
    )
    parser.add_argument("inputs", nargs="+", help="One or more figure files or directories")
    parser.add_argument("-o", "--out-dir", required=True, help="Output directory for candidate_style.json & review card")
    parser.add_argument("--name", default="custom_extracted", help="Candidate preset name")
    parser.add_argument("--base-journal", default="nature", choices=list_journals(), help="Base journal guardrails")
    parser.add_argument("--width-mm", type=float, default=183.0, help="Assumed print width in mm for raster line estimates")
    parser.add_argument("--colors", type=int, default=6, help="Number of palette colors to extract")
    args = parser.parse_args()

    res = extract_style_corpus(
        [Path(p).resolve() for p in args.inputs],
        Path(args.out_dir).resolve(),
        preset_name=args.name,
        base_journal=args.base_journal,
        assumed_width_mm=args.width_mm,
        n_colors=args.colors,
    )
    print(f"✓ Extracted candidate style '{res['preset_name']}' from {res['figures_analyzed']} figure(s)")
    print(f"  Palette ({len(res['consensus_palette'])}): {', '.join(res['consensus_palette'])}")
    print(
        f"  CVD min ΔE: {res['cvd_audit']['min_delta_e']} ({'PASS' if res['cvd_audit']['passed'] else 'WARN'}) | "
        f"Whitespace: {res['whitespace_median']} | Axis stroke: {res['axis_stroke_pt']} pt"
    )
    for k, v in res["outputs"].items():
        print(f"  [{k}] {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
