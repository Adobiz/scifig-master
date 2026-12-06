#!/usr/bin/env python3
"""Register a human-reviewed candidate style JSON into presets/local/ (mirrors ppt-master register_template.py)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scifig_core.tokens import PRESETS_DIR, list_journals

REQUIRED_SECTIONS = (
    "dimensions_mm",
    "typography",
    "strokes_pt",
    "axes",
    "markers",
    "layout_mm",
    "colors",
    "export",
)


def validate_preset_schema(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for sec in REQUIRED_SECTIONS:
        if sec not in data or not isinstance(data[sec], dict):
            errors.append(f"Missing required section '{sec}'.")
    if errors:
        return errors

    dims = data["dimensions_mm"]
    for k in ("single", "double", "max_height"):
        if k not in dims or float(dims[k]) <= 0:
            errors.append(f"dimensions_mm.{k} must be a positive number.")

    min_font = float(data["typography"].get("min_font_pt", 0))
    if min_font < 4.5:
        errors.append(f"typography.min_font_pt ({min_font}) is dangerously small (< 4.5 pt).")

    min_stroke = float(data["strokes_pt"].get("min_stroke_pt", 0))
    if min_stroke < 0.2:
        errors.append(f"strokes_pt.min_stroke_pt ({min_stroke}) is below print threshold (< 0.2 pt).")

    return errors


def register_local_preset(
    source_json: Path,
    *,
    name: str | None = None,
    force: bool = False,
) -> Path:
    data = json.loads(source_json.read_text(encoding="utf-8"))
    errs = validate_preset_schema(data)
    if errs:
        raise ValueError("Invalid journal preset schema:\n  - " + "\n  - ".join(errs))

    raw_name = (name or data.get("name") or source_json.stem).strip().lower()
    safe_name = re.sub(r"[^a-z0-9_-]+", "_", raw_name).strip("_")
    if not safe_name:
        raise ValueError(f"Invalid preset name: '{raw_name}'")

    data["name"] = safe_name
    local_dir = PRESETS_DIR / "local"
    local_dir.mkdir(parents=True, exist_ok=True)
    dst = local_dir / f"{safe_name}.json"
    if dst.exists() and not force:
        raise FileExistsError(f"Local preset '{safe_name}' already exists at {dst}. Pass --force to overwrite.")

    dst.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return dst


def main() -> int:
    parser = argparse.ArgumentParser(description="Register or list custom local SciFig-Master journal presets.")
    parser.add_argument("preset_json", nargs="?", help="Path to candidate_style.json to register")
    parser.add_argument("--name", default=None, help="Override registered preset name")
    parser.add_argument("--force", action="store_true", help="Overwrite existing local preset")
    parser.add_argument("--list", action="store_true", help="List all built-in and local journal presets")
    args = parser.parse_args()

    if args.list or not args.preset_json:
        built_in = sorted(p.stem for p in (PRESETS_DIR / "journals").glob("*.json"))
        local = sorted(p.stem for p in (PRESETS_DIR / "local").glob("*.json")) if (PRESETS_DIR / "local").exists() else []
        print("Built-in presets:", ", ".join(built_in) or "(none)")
        print("Local presets   :", ", ".join(local) or "(none)")
        return 0

    dst = register_local_preset(Path(args.preset_json).resolve(), name=args.name, force=args.force)
    print(f"✓ Registered local preset '{dst.stem}' -> {dst}")
    print(f"  Available journals now: {', '.join(list_journals())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
