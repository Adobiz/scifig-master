# Stage 2A Playbook: Data Panel Builder (`plot_runtime.py`)

Every data panel is a self-contained Python script (`scripts/panel_<ID>.py`) driven by style tokens and slot dimensions injected by `build_figure.py`.

## Mandatory Boilerplate

```python
from scifig_core.plot_runtime import (
    create_panel_figure,
    load_panel_context,
    save_panel,
)

def main() -> None:
    tokens, slot, out_svg, project_dir = load_panel_context("A")
    fig, ax = create_panel_figure(
        slot["width_mm"], slot["height_mm"], tokens, panel_id="A"
    )
    # ... draw using token-driven helpers ...
    save_panel(fig, ax, out_svg, "A", tokens, legend_items=legend_items)
```

## Token-Driven Data Binding Helpers

Use these helpers instead of raw ad-hoc matplotlib styling so error bars, CI bands, and brackets stay consistent across every panel:

1. **`plot_line_with_band(ax, x, mean, low, high, label=..., color=..., tokens=tokens, linestyle='-', marker=None)`**
   - Plots mean curve + translucent CI/SD band (`alpha` from `tokens["markers"]["ci_alpha"]`), returns a `legend_item` dict for `shared_legend`.
2. **`plot_grouped_bars_with_points(ax, labels, samples_by_group, tokens, show_points=True, error_type='sem')`**
   - Plots bars + error bars + individual jittered observations (Nature/Cell best practice over bare bar charts).
3. **`add_significance_bracket(ax, x1, x2, y, p_value=..., tokens=tokens)`**
   - Draws bracket in data coordinates with automatic `***`/`**`/`*`/`ns` formatting and automatic top `ylim` expansion so stars never clip.
4. **`plot_heatmap_with_colorbar(fig, ax, matrix, xlabels, ylabels, tokens, cmap='viridis', cbar_label=...)`**
   - Uses perceptually uniform colormaps (`viridis`, `cividis`, `RdBu_r`) with aligned thin colorbar.

## Anti-Patterns to Avoid

- Never call `plt.tight_layout()` or `savefig(..., bbox_inches='tight')`: doing so changes the physical `mm` canvas size and breaks 1:1 pt embedding and `axes_bbox` alignment!
- Never hardcode font sizes below `tokens["typography"]["min_font_pt"]`.
- Never put redundant legends inside every panel when `shared_legend.enabled: true` is active.
- Always pass `panel_id="..."` to `create_panel_figure()` so Pass-2 `axes_bbox` alignment can synchronize left/right/top/bottom axis frames to `0.00 pt`.
