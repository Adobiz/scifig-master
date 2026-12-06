# Style Extraction & Blind Validation Playbook

Use this workflow when building a new journal/lab style preset from a corpus of reference figures (e.g., 10–30 recent papers from your target journal) and proving quality gain over vanilla plotting.

## 1. Extract Statistical Style Tokens (Zero Graphical Copying)

Put reference figures (`.png`, `.jpg`, `.tiff`, or CC-BY `.svg`) into a local folder, then run:

```bash
./scifig extract <ref_figures_dir> -o <out_dir> --name cell_custom --base-journal nature --colors 6
```

What `style_extract.py` computes deterministically:
- **2-Stage CIE Lab Consensus Palette**: filters white background, dark achromatic ink, and anti-aliased edge pixels, runs weighted Lab K-Means++ per figure, pools centroids equally across the corpus, merges near-duplicates, and greedily orders leading colors for Protanopia + Deuteranopia safety.
- **Whitespace & Ink Statistics**: measures background ratio, outer margin balance, and axis ink hex.
- **Stroke & Typography Quantiles**: extracts exact font sizes/families/strokes from SVG figures, and estimates axis stroke widths from raster dark-run thickness projected onto target column width.
- **Human Review Artifacts**: generates `candidate_style.json`, `style_review.md`, `extraction_report.json`, and `palette_swatch.svg` (Normal / Deuteranopia / Protanopia comparison card).

## 2. Human Review Gate & Local Preset Registration

1. Inspect `palette_swatch.svg` and `style_review.md`.
2. Adjust any manual journal constraints in `candidate_style.json` (column width mm, panel label style, minimum font floor).
3. Register into git-ignored local presets (mirrors `ppt-master`'s `register_template.py`):

```bash
./scifig register-preset <out_dir>/candidate_style.json --name cell_custom
./scifig register-preset --list
```

Now any project can use `journal: "cell_custom"` in `figure_spec.yaml`!

## 3. Prove the Value via Blind Benchmark

Run Baseline (`matplotlib` default) vs SciFig-Master on identical data and open the anonymous A/B comparison page:

```bash
./scifig benchmark examples/01_multipanel_nature -o benchmark_out --journal nature
```

Review `benchmark_out/blind_pack/blind_review.html` blind first, then expand the reveal panel to inspect all 6 objective metrics (column width accuracy, `axes_bbox` alignment drift, editable `<text>` count, CVD ΔE, palette Lab distance, and Linter violations).
