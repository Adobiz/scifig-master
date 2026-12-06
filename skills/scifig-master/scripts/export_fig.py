#!/usr/bin/env python3
"""Standalone CLI for multi-format scientific figure export (PDF / 300&600 DPI PNG / 600 DPI LZW TIFF)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scifig_core.export_fig import export_figure


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a composed SVG to PDF, PNG, and 600 DPI TIFF.")
    parser.add_argument("svg", help="Input SVG path")
    parser.add_argument("-o", "--out-dir", default=None, help="Output directory (defaults to SVG's directory)")
    parser.add_argument("--formats", default="pdf,png300,png600,tiff600", help="Comma-separated formats")
    args = parser.parse_args()

    svg_p = Path(args.svg).resolve()
    out_dir = Path(args.out_dir).resolve() if args.out_dir else svg_p.parent
    fmts = tuple(f.strip() for f in args.formats.split(",") if f.strip())

    outs = export_figure(svg_p, out_dir, formats=fmts)
    for k, v in outs.items():
        print(f"✓ [{k:>8}] {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
