# SciFig-Master Parameterized Primitives

Instead of storing static traced SVGs (which violate copyright and break font/stroke tokens), every geometric primitive in SciFig-Master is **token-parameterized and generated programmatically** in `scripts/scifig_core/primitives.py` in exact `pt` units:

| Primitive | Function | Token Dependencies |
|---|---|---|
| Panel label (`a`, `(a)`) | `make_panel_label` | `typography.panel_label_pt`, `panel_label_weight`, `svg_font_stack`, `colors.ink` |
| Physical scale bar + scrim | `make_scale_bar` | `typography.annotation_pt`, `colors.scalebar_light/dark` |
| ROI highlight rectangle | `make_roi_rect` | `colors.roi_stroke`, `strokes_pt.regular`, `typography.annotation_pt` |
| Cross-panel zoom connectors | `make_zoom_connectors` | `colors.roi_stroke`, `strokes_pt.thin` |
| Annotation arrow (straight/curved) | `make_arrow` + `make_arrow_marker_def` | `strokes_pt.regular`, `colors.ink`, `typography.annotation_pt` |
| Shared deduplicated legend | `make_shared_legend` | `typography.legend_pt`, `strokes_pt.data_line`, `markers.ci_alpha` |
