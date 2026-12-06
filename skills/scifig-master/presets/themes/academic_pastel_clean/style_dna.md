# Style DNA: Academic Pastel Clean (`academic_pastel_clean`)

> Distilled from top-tier ML/NLP/Systems papers (ACL / IEEE TPAMI / Nature ML) across system architecture, Pareto frontier, alluvial flow, risk-coverage, and paired-bootstrap raincloud figures.

## 1. Visual Identity & Layout Grammar
- **Card-and-Header Shell**: Frame every subpanel in a soft `#FAFBFD` rounded container (`rx = 4.8 pt`, border `#CBD5E1`) with a `#EDF2F7` top header bar (`19 pt`) holding bold left title `(a) ...` and a right-aligned rounded summary pill (`pill_h = 12.2 pt`) surfacing the key quantitative takeaway.
- **Unified Bottom Footer Bar**: Place shared legends, color swatches, scale transparency notes, and footnotes inside one `#F4F6F9` full-width bottom bar (`>= 6.0 pt`) rather than scattering floating legend boxes inside plot whitespace.
- **Clean L-Shaped Axes**: Drop heavy black top/right matplotlib spines; use crisp `#334155` left/bottom spines (`0.85 pt`) with delicate `#E5EBF2` internal gridlines (`0.5 pt`) and faint `#E2E8F0` outer frame hairlines.

## 2. Semantic Color Discipline
- **Hero vs. Baseline**: Reserve deep ocean teal (`#007C91`) for the proposed method, burnt vermilion (`#C85A17`) for the heavy/full comparator, refined indigo (`#4E5BB5`) for lightweight/first baselines, and emerald (`#2D7D52`) for positive outcomes / Stop actions.
- **Pastel Stage Family (Architecture Diagrams)**: Stage A = soft ice-blue, Stage B = soft warm-amber, Stage C = soft lavender. Distinguish train-only / offline supervision cleanly via warm dashed borders + dashed amber arrows.
- **Cross-Figure Entity Lock**: Always read `paper_style.yaml` when present so modality colors (`Text #2664A3`, `Audio #1C8070`, `Vision #B8641A`) and method colors never drift across figures in the same manuscript.

## 3. High-Density Clarity Patterns
- **Overplotted Clusters -> Magnified Zoom Inset**: When multiple operating points cluster in `< 10%` of axis span (e.g., Pareto low-cost regime), place a clean framed zoom inset in empty upper-right plot sky linked by a delicate dashed leader line.
- **Alluvial / Flow Diagrams**: Order depth-1 nodes by descending frequency for zero ribbon crossings; explicitly distinguish stopping volume from continuing slices; disclose any minimum stroke floor (`0.9 pt`) for rare flows (`n <= 5`) in the footer bar.
- **Bootstrap / Uncertainty Plots**: Use true half-violin Raincloud geometry (upper KDE cloud + center 95% CI with end caps & mean dot + lower jittered rain dots) with soft left/right directional background shading and white translucent pill halos behind inline `diff [95% CI]` readouts.
- **Risk / Budget Curves**: Tighten Y-axis to real data range (never leave 45% empty top void); tint the over-budget region (`y > alpha`) softly in pale coral (`#FCECEB`); distinguish overlapping curves with line style (solid bold vs. dashed) plus color-coded header AUC pills.

## 4. Non-Negotiable Technical Guards
- Use **unitless SVG `font-size`** (never `"6.0pt"`) on `viewBox` in pt so CairoSVG renders exact 1:1 physical pt.
- Render all LaTeX formulas through `scifig_core.mathtex.embed_mathtex` (STIX vector paths); never use multi-`<tspan>` centered `<text>` for math.
- Render UI glyphs (arrows, checkmarks, crosses, empty-set `∅`) via `scifig_core.chrome` pure-vector helpers so macOS/Linux font fallback never emits tofu `□` boxes.
- Always pass `fig_linter.lint_svg(..., journal="ieee")` with `0 errors, 0 warnings` AND visually inspect the 300 DPI PNG before delivery.
