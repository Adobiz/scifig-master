# Stage 4 Playbook: Hard Linter + Visual Critic Self-Inspection

Never ship a figure after a silent exit code 0 alone. Run **both** hard rule linting AND visual inspection of the rendered 300 DPI PNG.

## Step 1: Hard Rule Linter (`fig_linter.py`)

Verify `lint_report.json` has `status: "PASS"` (0 errors). Blocking rules checked automatically:
- `canvas_height` / `canvas_width`: matches journal column preset and max height.
- `unique_ids` & `valid_url_refs`: zero duplicate IDs or broken `clipPath`/gradient links.
- `min_font_size`: every `<text>` node (resolving full CSS `style="font: ..."` and transform CTM) meets journal floor (`5.0 pt` Nature / `6.0 pt` IEEE).
- `min_stroke_width`: every visible stroke meets `>= 0.25 pt`.
- `canvas_bounds`: no text anchor or image clips outside the canvas.
- `axes_alignment`: column/row axes drift `<= 0.5 pt`.
- `cvd_palette_safety`: pairwise Lab ΔE under simulated Deuteranopia & Protanopia.

## Step 2: Visual Critic Checklist (Inspect `exports/figure_final_300dpi.png`)

Open and visually examine `exports/figure_final_300dpi.png` with your image-reading tool. Check ONLY concrete, objective defects (do NOT make vague aesthetic color tweaks):

1. **Text Collision / Clipping**: Do any tick labels, axis titles, panel titles, or significance stars overlap each other, a data curve, or the panel letter (`a`/`b`)?
2. **Legend Occlusion**: Does any in-panel legend cover a curve, error bar, or data cluster? If yes, move to `shared_legend` or adjust `ylim` headroom.
3. **Spine & Margin Alignment**: Are neighboring Y-axis spines (columns) and X-axis baselines (rows) visually collinear?
4. **Scale Bar & ROI Contrast**: On microscopy panels, are scale bar labels and channel badges clearly readable against the image background? Do zoom connector lines connect cleanly without crossing?
5. **Whitespace Balance**: Are row heights and column ratios balanced without cramped panels or huge empty voids?

## Step 3: Repair Loop

If any defect is found:
1. Edit `figure_spec.yaml` (row heights, column ratios, margins, `shared_legend`) or `scripts/panel_<ID>.py` (axis limits, tick locator, legend placement).
2. Re-run `python3 scripts/build_figure.py <project_dir>`.
3. Re-inspect `exports/figure_final_300dpi.png` until clean. Max 3 repair rounds before asking the user.
