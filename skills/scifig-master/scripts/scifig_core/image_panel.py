"""Microscopy / imaging panel engine with physical scale bars, ROI boxes, and zoom insets."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from typing import Any

from lxml import etree
from PIL import Image

from .primitives import (
    SVG_NS,
    XLINK_NS,
    estimate_text_width_pt,
    make_roi_rect,
    make_scale_bar,
    svg_el,
)
from .tokens import MM_TO_PT, PT_TO_MM


def _crop_image(
    img: Image.Image,
    crop_frac: list[float] | tuple[float, float, float, float] | None,
    target_aspect: float,
    fit_mode: str = "cover",
) -> tuple[Image.Image, dict[str, float]]:
    """Crop by normalized ROI fraction (if given) and optionally center-crop to match target aspect."""
    w0, h0 = img.size
    if crop_frac is not None:
        cx, cy, cw, ch = [float(v) for v in crop_frac]
        left = max(0, int(round(cx * w0)))
        top = max(0, int(round(cy * h0)))
        right = min(w0, int(round((cx + cw) * w0)))
        bottom = min(h0, int(round((cy + ch) * h0)))
        img = img.crop((left, top, max(left + 1, right), max(top + 1, bottom)))

    w1, h1 = img.size
    cur_aspect = w1 / float(h1)

    if fit_mode == "cover" and abs(cur_aspect - target_aspect) > 1e-3:
        if cur_aspect > target_aspect:
            # Image wider than frame -> trim left/right
            new_w = max(1, int(round(h1 * target_aspect)))
            x_off = (w1 - new_w) // 2
            img = img.crop((x_off, 0, x_off + new_w, h1))
        else:
            # Image taller than frame -> trim top/bottom
            new_h = max(1, int(round(w1 / target_aspect)))
            y_off = (h1 - new_h) // 2
            img = img.crop((0, y_off, w1, y_off + new_h))

    wf, hf = img.size
    return img, {"width_px": float(wf), "height_px": float(hf)}


def render_image_panel(
    image_path: str | Path,
    out_svg_path: str | Path,
    panel_id: str,
    width_mm: float,
    height_mm: float,
    tokens: dict[str, Any],
    *,
    pixel_size_um: float | None = None,
    scalebar_um: float | None = None,
    scalebar_label: str | None = None,
    scalebar_color: str | None = None,
    roi: dict[str, Any] | None = None,
    crop_frac: list[float] | None = None,
    channel_labels: list[dict[str, str]] | None = None,
    title: str | None = None,
    border: bool = True,
    border_color: str | None = None,
    fit_mode: str = "cover",
    pad_top_pt: float | None = None,
    pad_left_pt: float = 2.0,
    pad_right_pt: float = 2.0,
    pad_bottom_pt: float = 2.0,
) -> Path:
    """Render a raster microscopy/SEM image into a physical-mm SVG panel with exact scale bar & ROI."""
    out_svg = Path(out_svg_path)
    out_svg.parent.mkdir(parents=True, exist_ok=True)

    typo = tokens["typography"]
    colors = tokens["colors"]
    w_pt = width_mm * MM_TO_PT
    h_pt = height_mm * MM_TO_PT

    top_pad = pad_top_pt if pad_top_pt is not None else ((typo["title_pt"] + 5.0) if title else 2.0)
    avail_w = max(10.0, w_pt - pad_left_pt - pad_right_pt)
    avail_h = max(10.0, h_pt - top_pad - pad_bottom_pt)

    with Image.open(image_path) as raw_img:
        img = raw_img.convert("RGB")
        cropped, px_info = _crop_image(img, crop_frac, avail_w / avail_h, fit_mode=fit_mode)

        if fit_mode == "contain":
            img_aspect = px_info["width_px"] / px_info["height_px"]
            if avail_w / avail_h > img_aspect:
                frame_h = avail_h
                frame_w = avail_h * img_aspect
            else:
                frame_w = avail_w
                frame_h = avail_w / img_aspect
            frame_x = pad_left_pt + (avail_w - frame_w) / 2.0
            frame_y = top_pad + (avail_h - frame_h) / 2.0
        else:
            frame_x, frame_y, frame_w, frame_h = pad_left_pt, top_pad, avail_w, avail_h

        buf = io.BytesIO()
        cropped.save(buf, format="PNG", optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    nsmap = {None: SVG_NS, "xlink": XLINK_NS}
    root = etree.Element(
        f"{{{SVG_NS}}}svg",
        nsmap=nsmap,
        attrib={
            "width": f"{width_mm:.3f}mm",
            "height": f"{height_mm:.3f}mm",
            "viewBox": f"0 0 {w_pt:.3f} {h_pt:.3f}",
        },
    )

    if title:
        root.append(
            svg_el(
                "text",
                {
                    "id": "panel-title",
                    "x": f"{frame_x + frame_w / 2.0:.2f}",
                    "y": f"{max(typo['title_pt'], top_pad - 3.0):.2f}",
                    "font-family": typo["svg_font_stack"],
                    "font-size": f"{typo['title_pt']:.2f}",
                    "fill": colors["ink"],
                    "text-anchor": "middle",
                },
                text=title,
            )
        )

    img_group = svg_el("g", {"id": "image-layer"})
    img_el = svg_el(
        "image",
        {
            "id": "raster-image",
            "x": f"{frame_x:.3f}",
            "y": f"{frame_y:.3f}",
            "width": f"{frame_w:.3f}",
            "height": f"{frame_h:.3f}",
            "preserveAspectRatio": "none",
        },
    )
    img_el.set(f"{{{XLINK_NS}}}href", f"data:image/png;base64,{b64}")
    img_el.set("href", f"data:image/png;base64,{b64}")
    img_group.append(img_el)
    root.append(img_group)

    # Channel legend badges in top-left of image
    if channel_labels:
        ch_group = svg_el("g", {"id": "channel-labels"})
        font_pt = max(float(typo["annotation_pt"]), float(typo["min_font_pt"]))
        total_w = 0.0
        sep = "  "
        parts = []
        for idx, ch in enumerate(channel_labels):
            txt = ch["text"]
            tw = estimate_text_width_pt(txt, font_pt, bold=True)
            parts.append((txt, ch.get("color", "#FFFFFF"), tw))
            total_w += tw + (estimate_text_width_pt(sep, font_pt) if idx > 0 else 0.0)
        pill_x = frame_x + 4.0
        pill_y = frame_y + 4.0
        pill_h = font_pt + 4.5
        pill_w = total_w + 8.0
        ch_group.append(
            svg_el(
                "rect",
                {
                    "x": f"{pill_x:.2f}",
                    "y": f"{pill_y:.2f}",
                    "width": f"{pill_w:.2f}",
                    "height": f"{pill_h:.2f}",
                    "rx": "1.8",
                    "fill": "#000000",
                    "fill-opacity": "0.52",
                    "stroke": "none",
                },
            )
        )
        cur_x = pill_x + 4.0
        sep_w = estimate_text_width_pt(sep, font_pt)
        for txt, col, tw in parts:
            ch_group.append(
                svg_el(
                    "text",
                    {
                        "x": f"{cur_x:.2f}",
                        "y": f"{pill_y + pill_h / 2.0:.2f}",
                        "font-family": typo["svg_font_stack"],
                        "font-size": f"{font_pt:.2f}",
                        "font-weight": "bold",
                        "fill": col,
                        "dominant-baseline": "central",
                        "text-anchor": "start",
                    },
                    text=txt,
                )
            )
            cur_x += tw + sep_w
        root.append(ch_group)

    # Optional ROI box in normalized image coordinates
    roi_bbox_pt: dict[str, float] | None = None
    if roi is not None:
        rx = frame_x + float(roi["x"]) * frame_w
        ry = frame_y + float(roi["y"]) * frame_h
        rw = float(roi["w"]) * frame_w
        rh = float(roi["h"]) * frame_h
        roi_bbox_pt = {
            "x0": round(rx, 3),
            "y0": round(ry, 3),
            "x1": round(rx + rw, 3),
            "y1": round(ry + rh, 3),
        }
        root.append(
            make_roi_rect(
                rx,
                ry,
                rw,
                rh,
                tokens,
                stroke=roi.get("stroke"),
                dashed=bool(roi.get("dashed", True)),
                label=roi.get("label"),
                group_id="roi-box",
            )
        )

    # Physical scale bar
    scalebar_info: dict[str, Any] | None = None
    if pixel_size_um and scalebar_um:
        bar_px = float(scalebar_um) / float(pixel_size_um)
        bar_len_pt = bar_px * (frame_w / px_info["width_px"])
        lbl = scalebar_label or (
            f"{int(scalebar_um)} \u00b5m" if float(scalebar_um).is_integer() else f"{scalebar_um:g} \u00b5m"
        )
        root.append(
            make_scale_bar(
                x_anchor_pt=frame_x + frame_w - 6.0,
                y_bottom_pt=frame_y + frame_h - 5.0,
                bar_len_pt=bar_len_pt,
                label_text=lbl,
                tokens=tokens,
                bar_color=scalebar_color,
                align="right",
                show_scrim=True,
                group_id="scalebar",
            )
        )
        scalebar_info = {
            "pixel_size_um": float(pixel_size_um),
            "scalebar_um": float(scalebar_um),
            "bar_len_pt": round(bar_len_pt, 3),
            "label": lbl,
        }

    # Crisp outer frame border
    if border:
        bcol = border_color or colors["axis"]
        bw = max(float(tokens["strokes_pt"]["axis"]), 0.6)
        root.append(
            svg_el(
                "rect",
                {
                    "id": "image-frame",
                    "x": f"{frame_x:.3f}",
                    "y": f"{frame_y:.3f}",
                    "width": f"{frame_w:.3f}",
                    "height": f"{frame_h:.3f}",
                    "fill": "none",
                    "stroke": bcol,
                    "stroke-width": f"{bw:.2f}",
                },
            )
        )

    out_svg.write_bytes(etree.tostring(root, xml_declaration=True, encoding="utf-8", pretty_print=True))

    axes_bbox_pt = {
        "x0": round(frame_x, 3),
        "y0": round(frame_y, 3),
        "x1": round(frame_x + frame_w, 3),
        "y1": round(frame_y + frame_h, 3),
    }
    meta = {
        "panel_id": panel_id,
        "kind": "image",
        "width_pt": round(w_pt, 3),
        "height_pt": round(h_pt, 3),
        "width_mm": round(w_pt * PT_TO_MM, 3),
        "height_mm": round(h_pt * PT_TO_MM, 3),
        "axes_bbox_pt": axes_bbox_pt,
        "gutters_pt": {
            "left": round(frame_x, 3),
            "right": round(w_pt - (frame_x + frame_w), 3),
            "top": round(frame_y, 3),
            "bottom": round(h_pt - (frame_y + frame_h), 3),
        },
        "roi_bbox_pt": roi_bbox_pt,
        "scalebar": scalebar_info,
        "source_image": str(image_path),
        "cropped_px": px_info,
        "legend_items": [],
    }
    out_svg.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_svg
