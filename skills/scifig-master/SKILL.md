---
name: scifig-master
description: >-
  Publication-grade scientific figure framework modeled after ppt-master:
  a 4-stage AI state machine (Planner -> Panel Builder -> Deterministic Compositor -> Linter & Visual Critic)
  paired with a local Python SVG/matplotlib toolchain. Use whenever the user wants to create, redesign,
  combine, align, or lint academic figures for journals (Nature, IEEE, etc.), including multi-panel data plots,
  microscopy/SEM images with physical scale bars and ROI zoom insets, or time-series curves with confidence bands
  and statistical significance brackets.
---

# SciFig-Master: Publication-Grade Scientific Figure Workflow

You are operating **SciFig-Master**, a deterministic scientific figure production framework inspired by `ppt-master`.

**Core Principle**: Never hand-write raw SVG coordinates for multi-panel layouts or guess font/stroke sizes. Separate semantic planning (`figure_spec.yaml`) from deterministic physical-mm rendering, 2-pass `axes_bbox` alignment, hard journal linting, and visual self-inspection.

---

## 4-Stage State Machine (Strict Phase Locks)

Load only the reference playbook for your current stage from `references/` to keep context lean:

| Stage | Role | Playbook | Required Output | Gate Before Next Stage |
|---|---|---|---|---|
| **Stage 1** | `Planner` | `references/planner.md` | `figure_spec.yaml` + `spec_lock.md` | User confirms layout, journal preset, and panel mapping (skip only if user gave exact spec) |
| **Stage 2** | `Panel Builder` | `references/data-panel.md` & `references/image-panel.md` | `scripts/panel_*.py` + `panels/panel_*.svg` + `.meta.json` | Every panel renders cleanly at exact physical slot mm with `svg.fonttype='none'` |
| **Stage 3** | `Compositor` | `references/compositor.md` | `exports/figure_final.svg` + `.compose_report.json` | Zero `<defs>` collisions; `axes_max_drift_pt <= 0.5 pt` on aligned columns/rows |
| **Stage 4** | `Inspector & Exporter` | `references/visual-critic.md` | `.lint_report.json` + PDF / 300&600 DPI PNG / 600 DPI TIFF | Hard Linter `PASS` (0 errors) **AND** visual inspection of `figure_final_300dpi.png` clean |

---

## Toolchain CLI Quick Reference

All deterministic scripts live under `scripts/` (or run via `./scifig` from the repository root):

1. **Initialize a single-figure workspace**
   ```bash
   python3 scripts/project_init.py <fig_name> --journal nature --width double --palette okabe_ito
   ```
2. **Build end-to-end (Pass 1 panels -> Pass 2 `axes_bbox` sync -> SVG compose -> Linter -> PDF/PNG/TIFF export)**
   ```bash
   python3 scripts/build_figure.py <project_dir> --debug-guides
   ```
3. **Run individual stages when iterating**
   - Compose only: `python3 scripts/compose_svg.py <project_dir>/figure_spec.yaml`
   - Lint only: `python3 scripts/fig_linter.py <project_dir>/exports/figure_final.svg`
   - Export only: `python3 scripts/export_fig.py <project_dir>/exports/figure_final.svg`
4. **Accumulate & reuse Aesthetic Theme Packs (`theme.json` + `style_dna.md` + `paper_style.yaml`)** (see `references/theme-pack.md`)
   - List/inspect themes: `./scifig theme list` / `./scifig theme show academic_pastel_clean`
   - Promote extracted tokens to a Theme Pack: `./scifig theme create <name> --from-preset <candidate_style.json>`
   - Lock cross-figure entity colors for a manuscript: `./scifig theme init-paper <paper_style.yaml> --theme academic_pastel_clean`
   - Reuse shared SVG chrome & STIX math in scripts: `scifig_core.theme`, `scifig_core.chrome`, `scifig_core.mathtex`
5. **Extract custom journal tokens & run blind benchmark** (see `references/style-extract.md`)
   - Extract tokens from reference figures: `python3 scripts/style_extract.py <ref_dir> -o <out_dir> --name <preset>`
   - Register confirmed preset locally: `python3 scripts/register_preset.py <out_dir>/candidate_style.json`
   - Run Baseline vs SciFig blind benchmark: `python3 scripts/benchmark_blind.py <project_dir> -o <bench_out>`

---

## Non-Negotiable Engineering Rules

1. **Physical Units First**: All canvases use exact journal column width in `mm` (`nature`: 89 / 120 / 183 mm; `ieee`: 88.9 / 181.9 mm) with `1 user unit = 1 pt`. Never scale subpanels arbitrarily after export.
2. **Data Bindings Stay in Python**: Error bars, confidence bands, jittered data points, and significance brackets MUST be drawn inside `plot_runtime.py` (data coordinates), NEVER hand-placed in the SVG composition layer.
3. **Editable Typography**: Keep `svg.fonttype = 'none'` so every label stays editable `<text>` in Adobe Illustrator and Inkscape.
4. **Fix Upstream, Never Patch Final SVG**: When the Linter or Visual Critic finds a defect (overlapping legend, clipped tick label, unbalanced whitespace), edit `figure_spec.yaml` or `scripts/panel_X.py` and re-run `build_figure.py` so the figure remains 100% reproducible when reviewers ask for data updates.
5. **Copyright Boundary**: Never trace or copy graphical primitives from published papers. Only use journal typography/stroke/palette tokens and original data/images.
