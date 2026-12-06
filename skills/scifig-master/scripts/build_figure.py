#!/usr/bin/env python3
"""End-to-end SciFig-Master pipeline orchestrator: spec -> panels (2-pass axes sync) -> compose -> lint -> export."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

from scifig_core.compose_svg import compose_figure, compute_axes_sync_plan, compute_layout
from scifig_core.export_fig import export_figure
from scifig_core.fig_linter import lint_svg
from scifig_core.image_panel import render_image_panel
from scifig_core.tokens import load_tokens


def _run_data_panel(
    panel_cfg: dict[str, Any],
    project_dir: Path,
    spec_path: Path,
    panels_dir: Path,
    layout_path: Path,
    sync_path: Path | None = None,
) -> None:
    script_rel = panel_cfg.get("script")
    if not script_rel:
        raise ValueError(f"Data panel '{panel_cfg['id']}' must define 'script'.")
    script_path = (project_dir / script_rel).resolve()
    if not script_path.exists():
        raise FileNotFoundError(f"Panel script not found: {script_path}")

    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{SCRIPTS_DIR}:{existing_pp}" if existing_pp else str(SCRIPTS_DIR)
    if "MPLCONFIGDIR" not in env:
        mpl_cache = SCRIPTS_DIR.parent.parent.parent / ".cache" / "matplotlib"
        mpl_cache.mkdir(parents=True, exist_ok=True)
        env["MPLCONFIGDIR"] = str(mpl_cache)
    env["SCIFIG_PROJECT_DIR"] = str(project_dir)
    env["SCIFIG_SPEC_FILE"] = str(spec_path)
    env["SCIFIG_PANELS_DIR"] = str(panels_dir)
    env["SCIFIG_LAYOUT_FILE"] = str(layout_path)
    env["SCIFIG_PANEL_ID"] = str(panel_cfg["id"])
    if sync_path is not None:
        env["SCIFIG_SYNC_FILE"] = str(sync_path)
    else:
        env.pop("SCIFIG_SYNC_FILE", None)

    res = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(project_dir),
        env=env,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"Panel '{panel_cfg['id']}' script failed ({script_path.name}):\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )


def _render_image_panel_from_spec(
    panel_cfg: dict[str, Any],
    all_panels_by_id: dict[str, dict[str, Any]],
    slot: dict[str, Any],
    project_dir: Path,
    panels_dir: Path,
    tokens: dict[str, Any],
) -> None:
    pid = str(panel_cfg["id"])
    crop_frac = panel_cfg.get("crop_frac")
    pixel_size_um = panel_cfg.get("pixel_size_um")
    source_rel = panel_cfg.get("source")

    # Auto-inherit source image, pixel_size_um, and exact ROI box from parent overview panel
    parent_id = panel_cfg.get("crop_from_panel_roi")
    if parent_id:
        parent = all_panels_by_id.get(str(parent_id))
        if not parent or not parent.get("roi"):
            raise ValueError(f"Panel '{pid}' references crop_from_panel_roi='{parent_id}', which has no 'roi'.")
        source_rel = source_rel or parent.get("source")
        pixel_size_um = pixel_size_um if pixel_size_um is not None else parent.get("pixel_size_um")
        proi = parent["roi"]
        crop_frac = [proi["x"], proi["y"], proi["w"], proi["h"]]

    if not source_rel:
        raise ValueError(f"Image panel '{pid}' must define 'source' or 'crop_from_panel_roi'.")

    img_path = (project_dir / source_rel).resolve()
    if not img_path.exists():
        raise FileNotFoundError(f"Image source not found for panel '{pid}': {img_path}")

    render_image_panel(
        image_path=img_path,
        out_svg_path=panels_dir / f"panel_{pid}.svg",
        panel_id=pid,
        width_mm=slot["width_mm"],
        height_mm=slot["height_mm"],
        tokens=tokens,
        pixel_size_um=pixel_size_um,
        scalebar_um=panel_cfg.get("scalebar_um"),
        scalebar_label=panel_cfg.get("scalebar_label"),
        scalebar_color=panel_cfg.get("scalebar_color"),
        roi=panel_cfg.get("roi"),
        crop_frac=crop_frac,
        channel_labels=panel_cfg.get("channel_labels"),
        title=panel_cfg.get("title"),
        border=bool(panel_cfg.get("border", True)),
        border_color=panel_cfg.get("border_color"),
        fit_mode=str(panel_cfg.get("fit_mode", "cover")),
    )


def build_project(
    project_or_spec: str | Path,
    *,
    formats: tuple[str, ...] = ("pdf", "png300", "png600", "tiff600"),
    debug_guides: bool = False,
    strict_lint: bool = True,
) -> dict[str, Any]:
    target = Path(project_or_spec).resolve()
    if target.is_dir():
        project_dir = target
        spec_path = project_dir / "figure_spec.yaml"
    else:
        spec_path = target
        project_dir = spec_path.parent

    if not spec_path.exists():
        raise FileNotFoundError(f"figure_spec.yaml not found at: {spec_path}")

    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    tokens = load_tokens(
        journal=spec.get("journal", "nature"),
        palette=spec.get("palette"),
        overrides=spec.get("token_overrides"),
    )
    layout = compute_layout(spec, tokens)

    panels_dir = project_dir / "panels"
    exports_dir = project_dir / "exports"
    panels_dir.mkdir(parents=True, exist_ok=True)
    exports_dir.mkdir(parents=True, exist_ok=True)

    layout_path = panels_dir / ".layout_plan.json"
    layout_path.write_text(json.dumps(layout, indent=2, ensure_ascii=False), encoding="utf-8")

    # Optional project-level prep script (e.g. generate/preprocess CSV or synthetic image assets)
    prep_script = spec.get("prep_script")
    if prep_script:
        prep_path = (project_dir / prep_script).resolve()
        if prep_path.exists():
            res = subprocess.run([sys.executable, str(prep_path)], cwd=str(project_dir), capture_output=True, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"prep_script failed ({prep_path.name}):\n{res.stderr}")

    panels_by_id = {str(p["id"]): p for p in spec["panels"]}

    # Pass 1: Build all panels
    for p in spec["panels"]:
        pid = str(p["id"])
        ptype = str(p.get("type", "data")).lower()
        slot = layout["slots"][pid]
        if ptype == "data":
            _run_data_panel(p, project_dir, spec_path, panels_dir, layout_path, sync_path=None)
        elif ptype == "image":
            _render_image_panel_from_spec(p, panels_by_id, slot, project_dir, panels_dir, tokens)
        elif ptype == "svg":
            src = (project_dir / p["source"]).resolve()
            dst = panels_dir / f"panel_{pid}.svg"
            dst.write_bytes(src.read_bytes())
        else:
            raise ValueError(f"Unsupported panel type '{ptype}' for panel '{pid}'.")

    # Pass 2: Automatic 0.01pt axes_bbox margin synchronization across grid rows & columns
    sync_rerun: list[str] = []
    if bool(spec.get("layout", {}).get("align_axes", True)):
        metas: dict[str, dict[str, Any]] = {}
        for p in spec["panels"]:
            pid = str(p["id"])
            mf = panels_dir / f"panel_{pid}.meta.json"
            if mf.exists():
                metas[pid] = json.loads(mf.read_text(encoding="utf-8"))
        sync_plan = compute_axes_sync_plan(spec, layout, metas)
        sync_rerun = sync_plan["needs_rerun"]
        if sync_rerun:
            sync_path = panels_dir / ".axes_sync.json"
            sync_path.write_text(json.dumps(sync_plan, indent=2, ensure_ascii=False), encoding="utf-8")
            for pid in sync_rerun:
                _run_data_panel(panels_by_id[pid], project_dir, spec_path, panels_dir, layout_path, sync_path=sync_path)

    # Compose master layered SVG
    stem = str(spec.get("output_name", "figure_final"))
    out_svg = exports_dir / f"{stem}.svg"
    compose_report = compose_figure(spec_path, panels_dir, out_svg, debug_guides=False)

    debug_svg = None
    if debug_guides:
        debug_svg = exports_dir / f"{stem}_debug_guides.svg"
        compose_figure(spec_path, panels_dir, debug_svg, debug_guides=True)

    # Hard publication Linter
    lint_report = lint_svg(
        out_svg,
        journal=spec.get("journal"),
        palette=spec.get("palette"),
        compose_report_path=out_svg.with_suffix(".compose_report.json"),
    )

    # Multi-format export (PDF + 300/600 DPI PNG + 600 DPI LZW TIFF)
    exports = export_figure(out_svg, exports_dir, stem=stem, formats=formats)
    if debug_svg is not None:
        dbg_exports = export_figure(debug_svg, exports_dir, stem=f"{stem}_debug_guides", formats=("png300",))
        exports["debug_png300"] = dbg_exports["png300"]

    summary = {
        "project": str(project_dir),
        "journal": tokens["name"],
        "palette": tokens["palette"]["name"],
        "canvas_mm": compose_report["canvas_mm"],
        "axes_sync_rerun": sync_rerun,
        "axes_max_drift_pt": compose_report["alignment"]["max_drift_pt"],
        "lint_status": lint_report["status"],
        "lint_errors": lint_report["error_count"],
        "lint_warnings": lint_report["warning_count"],
        "exports": exports,
    }
    if strict_lint and lint_report["status"] == "FAIL":
        summary["strict_failed"] = True
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a SciFig-Master figure project end-to-end.")
    parser.add_argument("target", help="Project directory or path to figure_spec.yaml")
    parser.add_argument(
        "--formats",
        default="pdf,png300,png600,tiff600",
        help="Comma-separated export formats: pdf,png300,png600,tiff600",
    )
    parser.add_argument("--debug-guides", action="store_true", help="Also export alignment guide overlay")
    parser.add_argument("--no-strict", action="store_true", help="Do not exit non-zero on linter errors")
    args = parser.parse_args()

    fmts = tuple(f.strip() for f in args.formats.split(",") if f.strip())
    summary = build_project(
        args.target,
        formats=fmts,
        debug_guides=args.debug_guides,
        strict_lint=not args.no_strict,
    )

    cm = summary["canvas_mm"]
    print(f"✓ Built {Path(summary['project']).name} [{summary['journal']} / {summary['palette']}]")
    print(f"  Canvas: {cm['width']:.1f} × {cm['height']:.1f} mm | Axes sync rerun: {summary['axes_sync_rerun'] or 'none'} | Max axes drift: {summary['axes_max_drift_pt']:.3f} pt")
    print(f"  Linter: {summary['lint_status']} (errors={summary['lint_errors']}, warnings={summary['lint_warnings']})")
    for k, path in summary["exports"].items():
        print(f"  [{k:>12}] {path}")

    if summary.get("strict_failed"):
        print("✗ Blocking linter errors found. Inspect .lint_report.json.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
