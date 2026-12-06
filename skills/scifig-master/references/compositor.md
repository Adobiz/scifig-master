# Stage 3 Playbook: Deterministic SVG Compositor

Composition is 100% deterministic via `scripts/build_figure.py` (which invokes `scifig_core/compose_svg.py`).

## What the Compositor Guarantees

1. **1:1 Physical Unit Embedding**: Canvas width is exact `mm` (`viewBox` in `pt`), panels render at exact slot `mm`, so embedded text & strokes keep `scale = 1.0`.
2. **2-Pass `axes_bbox` Precision Alignment**:
   - Pass 1 measures every data panel's natural `gutters_pt` (`left`, `right`, `top`, `bottom`).
   - `compute_axes_sync_plan()` computes unified margins per column (aligning both left and right Y-axis spines) and per row (aligning both top and bottom X-axis spines).
   - Pass 2 re-renders only misaligned data panels with locked `subplots_adjust` fractions, driving cross-panel drift down to `0.00 pt`.
   - For panels with a colorbar or different aspect structure where you want to opt out of synchronization, set `sync_axes: false` on that panel in `figure_spec.yaml`.
3. **`<defs>` & ID Namespace Isolation**: Every `id`, `url(#...)`, and `href="#..."` inside each panel receives prefix `p_<ID>__` before lifting `<defs>` into `#scifig-defs`.
4. **Illustrator-Friendly Layer Tree**:
   - `#layer-background`
   - `#layer-panels` -> `#panel-A`, `#panel-B`, ...
   - `#layer-annotations` (zoom connectors, arrows)
   - `#layer-legends` (deduplicated global shared legend)
   - `#layer-panel-labels` (`a`, `b`, ... or `(a)`, `(b)`)

## Verifying Alignment Visually

Run `build_figure.py <project_dir> --debug-guides` to emit `exports/figure_final_debug_guides_300dpi.png` with cyan vertical and magenta horizontal axis-spine reference lines.
