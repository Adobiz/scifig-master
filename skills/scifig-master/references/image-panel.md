# Stage 2B Playbook: Microscopy & Imaging Panel Builder

Microscopy, SEM, fluorescence, gel, and photographic panels require **zero Python plotting code**. Declare them directly inside `figure_spec.yaml` with `type: image`.

## Declarative Image Panel Schema

```yaml
panels:
  - id: A
    type: image
    row: 0
    col: 0
    source: "images/overview.png"
    title: "Wild-type (Merge)"
    pixel_size_um: 0.25          # Physical calibration (µm per pixel)
    scalebar_um: 20              # Rendered to exact physical length in SVG pt
    fit_mode: "cover"            # cover (fill frame, center-crop) | contain (letterbox)
    channel_labels:
      - {text: "DAPI", color: "#56B4E9"}
      - {text: "F-actin", color: "#00E676"}
      - {text: "Mito", color: "#FF6EC7"}
    roi:                         # Normalized [0..1] rectangle inside the rendered image
      x: 0.45
      y: 0.32
      w: 0.26
      h: 0.26
      label: "b"
      dashed: true

  - id: B
    type: image
    row: 0
    col: 1
    crop_from_panel_roi: A       # Auto-inherits source, pixel_size_um, and exact ROI crop!
    title: "ROI Magnification"
    scalebar_um: 5               # Automatically recalibrated for zoomed pixel scale

annotations:
  - type: zoom_connector
    from_panel: A
    to_panel: B
    dashed: true
```

## Calibration & Integrity Rules

1. Always record accurate `pixel_size_um` from microscope metadata (never eyeball scale bar length).
2. When zooming an ROI via `crop_from_panel_roi`, choose a smaller clean integer `scalebar_um` (e.g., `20 µm` -> `5 µm`) so the bar stays ~15–30% of panel width.
3. Use `fit_mode: "contain"` if every pixel edge of the image is scientifically critical and must not be cropped.
4. Keep `border: true` for crisp alignment against neighboring data-plot axes frames.
