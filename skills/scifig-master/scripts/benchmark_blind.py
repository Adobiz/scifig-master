#!/usr/bin/env python3
"""CLI: Run Baseline vs SciFig-Master blind benchmark and generate an anonymous A/B review pack."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))
from scifig_core.benchmark_blind import run_blind_benchmark


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark Baseline matplotlib vs SciFig-Master.")
    parser.add_argument("scifig_project", help="SciFig-Master project directory (e.g. examples/01_multipanel_nature)")
    parser.add_argument("-o", "--out-dir", required=True, help="Output directory for benchmark report and blind pack")
    parser.add_argument("--journal", default="nature", help="Target journal preset for scoring")
    parser.add_argument("--seed", type=int, default=2026, help="Random seed for blind A/B shuffling")
    args = parser.parse_args()

    rep = run_blind_benchmark(
        Path(args.scifig_project).resolve(),
        Path(args.out_dir).resolve(),
        journal=args.journal,
        seed=args.seed,
    )
    print(f"✓ Benchmark complete: SciFig-Master won {rep['scifig_wins']}/{rep['total_dimensions']} objective dimensions")
    for row in rep["scorecard"]:
        print(f"  - {row['metric']}: Baseline={row['baseline']} | SciFig={row['scifig']} -> [{row['winner']}]")
    print(f"  [blind_html] {rep['blind_pack']['html']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
