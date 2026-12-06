# Style DNA: Nature Minimal Editorial (`nature_minimal`)

> Ultra-clean *Nature* / *Nature Methods* aesthetic: pure white ground, minimal border weight, bold lowercase sans-serif panel lettering, and strict Okabe-Ito colorblind-safe accents.

## 1. Visual Identity & Restraint
- **Pure White Ground**: Keep panel backgrounds `#FFFFFF` with subtle hairline dividers (`0.55 pt`, `#E2E8F0`) and zero heavy header shading (`show_header_bar: false`).
- **Editorial Typography**: Bold Helvetica/Arial lowercase panel labels (`a`, `b`, `c`) at `7.5–8.0 pt`, crisp axis labels at `6.5–7.0 pt`, tick values at `6.0 pt`.
- **High Whitespace Ratio**: Favor direct curve/point labeling over bulky boxed legends; reserve crisp thin border pills only for key quantitative readouts (e.g., `p`-values, `RC-AUC`, `R^2`).

## 2. Color Discipline
- Strict Okabe-Ito leading hierarchy: Blue `#0072B2` (primary/treatment) -> Vermilion `#D55E00` (comparison/control) -> Bluish Green `#009E73` (positive/reference) -> Reddish Purple `#CC79A7` -> Orange `#E69F00`.
- Keep neutral inks dark charcoal (`#111827`) and muted grays (`#4B5563`) so data marks carry 100% of visual energy.

## 3. Non-Negotiable Technical Guards
- Native *Nature* column widths: `89 mm` (single), `120 mm` (1.5-col), `183 mm` (double).
- Unitless SVG `font-size`, STIX vector math via `mathtex.py`, pure-vector icons via `chrome.py`, hard `nature` lint `PASS`, and mandatory 300 DPI visual inspection.
