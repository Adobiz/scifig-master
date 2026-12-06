# Stage 1 Playbook: Planner (`figure_spec.yaml` Contract)

Before writing any plotting code, act as **Planner** to lock down narrative, target journal constraints, physical dimensions, and panel layout.

## 1. Pick Journal Preset & Column Width

| Preset | Single Column | 1.5 Column | Double Column | Max Height | Min Font | Panel Labels |
|---|---|---|---|---|---|---|
| `nature` | `89.0 mm` | `120.0 mm` | `183.0 mm` | `247.0 mm` | `5.0 pt` | bold lowercase (`a`, `b`, `c`) |
| `ieee` | `88.9 mm` | `135.0 mm` | `181.9 mm` | `235.0 mm` | `6.0 pt` | bold parenthesized (`(a)`, `(b)`) |

Check `presets/palettes/palettes.json` for palettes:
- `okabe_ito`: Default gold standard for colorblind safety (Protanopia + Deuteranopia verified).
- `nature_npg`: Refined Nature Publishing Group aesthetic.
- `ieee_classic`: High-contrast palette suited to grayscale printing.
- `tol_muted`: Muted palette for up to 8 categories.

## 2. Choose Panel Grid & Row Heights

- Avoid cramming > 4 columns into a double-column figure (`183 mm / 4 ≈ 42 mm` leaves little room for tick labels).
- Typical row heights:
  - Compact 2×2 data grid: `row_heights_mm: [56.0, 56.0]`
  - Microscopy overview + zoom + quantitative bar: `col_ratios: [1.0, 1.0, 1.25]`, `row_heights_mm: [58.0]`
  - Time-series + summary bar: `col_ratios: [1.55, 1.0]`, `row_heights_mm: [62.0]`
- Enable `shared_legend.enabled: true` whenever ≥ 2 panels share the exact same experimental conditions (eliminates redundant in-panel legends and recovers data space).

## 3. Lock the Spec

Write `figure_spec.yaml` and update `spec_lock.md` summarizing:
1. Main scientific claim of the figure (1 sentence).
2. Journal preset, column width, palette, and grid shape.
3. Each panel's data/image source and chart type.
4. Any cross-panel annotations (`zoom_connector` or `arrow`).

Confirm with the user before entering Stage 2 unless the user requested direct execution.
