"""Parameterized token-driven SVG geometric primitives (user units = pt)."""

from __future__ import annotations

import math
from typing import Any

from lxml import etree

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"


def svg_el(tag: str, attrib: dict[str, Any] | None = None, text: str | None = None) -> etree._Element:
    el = etree.Element(f"{{{SVG_NS}}}{tag}")
    if attrib:
        for k, v in attrib.items():
            if v is not None:
                el.set(str(k), str(v))
    if text is not None:
        el.text = str(text)
    return el


def estimate_text_width_pt(text: str, font_size_pt: float, bold: bool = False) -> float:
    """Fast calibrated text width estimate in pt for layout planning."""
    width = 0.0
    for ch in text:
        if ord(ch) > 0x2E80:  # CJK full-width
            width += 1.0
        elif ch in "ilI1.,;:|!'` ":
            width += 0.30
        elif ch in "mwMW@%":
            width += 0.85
        elif ch.isupper():
            width += 0.68
        else:
            width += 0.54
    factor = 1.06 if bold else 1.0
    return width * font_size_pt * factor


def make_panel_label(
    label: str,
    x_pt: float,
    y_pt: float,
    tokens: dict[str, Any],
    panel_id: str,
) -> etree._Element:
    typo = tokens["typography"]
    color = tokens["colors"]["ink"]
    return svg_el(
        "text",
        {
            "id": f"panel-label-{panel_id}",
            "x": f"{x_pt:.2f}",
            "y": f"{y_pt:.2f}",
            "font-family": typo["svg_font_stack"],
            "font-size": f"{typo['panel_label_pt']:.2f}",
            "font-weight": typo.get("panel_label_weight", "bold"),
            "fill": color,
            "dominant-baseline": "hanging",
            "text-anchor": "start",
        },
        text=label,
    )


def make_scale_bar(
    x_anchor_pt: float,
    y_bottom_pt: float,
    bar_len_pt: float,
    label_text: str,
    tokens: dict[str, Any],
    *,
    bar_color: str | None = None,
    bar_height_pt: float = 2.2,
    align: str = "right",
    show_scrim: bool = True,
    group_id: str = "scalebar",
) -> etree._Element:
    """Create a publication-grade physical scale bar with high-contrast label."""
    typo = tokens["typography"]
    fg = bar_color or tokens["colors"]["scalebar_light"]
    font_pt = max(float(typo["annotation_pt"]), float(typo["min_font_pt"]))
    text_w = estimate_text_width_pt(label_text, font_pt, bold=True)
    block_w = max(bar_len_pt, text_w) + 6.0
    block_h = bar_height_pt + font_pt + 5.0

    if align == "right":
        bar_x = x_anchor_pt - bar_len_pt
        cx = bar_x + bar_len_pt / 2.0
        scrim_x = cx - block_w / 2.0
    elif align == "left":
        bar_x = x_anchor_pt
        cx = bar_x + bar_len_pt / 2.0
        scrim_x = cx - block_w / 2.0
    else:
        cx = x_anchor_pt
        bar_x = cx - bar_len_pt / 2.0
        scrim_x = cx - block_w / 2.0

    bar_y = y_bottom_pt - bar_height_pt
    text_y = bar_y - 2.4
    scrim_y = text_y - font_pt - 1.4

    g = svg_el("g", {"id": group_id, "data-primitive": "scalebar"})
    if show_scrim:
        is_light_fg = fg.lower() in ("#ffffff", "#fff", "white")
        scrim_fill = "#000000" if is_light_fg else "#FFFFFF"
        g.append(
            svg_el(
                "rect",
                {
                    "x": f"{scrim_x:.2f}",
                    "y": f"{scrim_y:.2f}",
                    "width": f"{block_w:.2f}",
                    "height": f"{block_h:.2f}",
                    "rx": "1.8",
                    "fill": scrim_fill,
                    "fill-opacity": "0.45",
                    "stroke": "none",
                },
            )
        )

    g.append(
        svg_el(
            "rect",
            {
                "x": f"{bar_x:.2f}",
                "y": f"{bar_y:.2f}",
                "width": f"{bar_len_pt:.2f}",
                "height": f"{bar_height_pt:.2f}",
                "fill": fg,
                "stroke": "none",
            },
        )
    )
    g.append(
        svg_el(
            "text",
            {
                "x": f"{cx:.2f}",
                "y": f"{text_y:.2f}",
                "font-family": typo["svg_font_stack"],
                "font-size": f"{font_pt:.2f}",
                "font-weight": "bold",
                "fill": fg,
                "text-anchor": "middle",
                "dominant-baseline": "auto",
            },
            text=label_text,
        )
    )
    return g


def make_roi_rect(
    x_pt: float,
    y_pt: float,
    w_pt: float,
    h_pt: float,
    tokens: dict[str, Any],
    *,
    stroke: str | None = None,
    dashed: bool = True,
    label: str | None = None,
    group_id: str = "roi-box",
) -> etree._Element:
    """Create a token-styled ROI box (optionally dashed with corner label)."""
    typo = tokens["typography"]
    color = stroke or tokens["colors"]["roi_stroke"]
    sw = max(float(tokens["strokes_pt"]["regular"]), 0.8)
    g = svg_el("g", {"id": group_id, "data-primitive": "roi-box"})
    rect_attr: dict[str, Any] = {
        "x": f"{x_pt:.2f}",
        "y": f"{y_pt:.2f}",
        "width": f"{w_pt:.2f}",
        "height": f"{h_pt:.2f}",
        "fill": "none",
        "stroke": color,
        "stroke-width": f"{sw:.2f}",
    }
    if dashed:
        rect_attr["stroke-dasharray"] = "3.0,1.8"
    g.append(svg_el("rect", rect_attr))
    if label:
        font_pt = max(float(typo["annotation_pt"]), float(typo["min_font_pt"]))
        g.append(
            svg_el(
                "text",
                {
                    "x": f"{x_pt + 2.0:.2f}",
                    "y": f"{max(font_pt + 1.0, y_pt - 2.0):.2f}",
                    "font-family": typo["svg_font_stack"],
                    "font-size": f"{font_pt:.2f}",
                    "font-weight": "bold",
                    "fill": color,
                    "text-anchor": "start",
                },
                text=label,
            )
        )
    return g


def make_zoom_connectors(
    src_rect: dict[str, float],
    dst_rect: dict[str, float],
    tokens: dict[str, Any],
    *,
    stroke: str | None = None,
    dashed: bool = True,
    group_id: str = "zoom-connectors",
) -> etree._Element:
    """Connect a source ROI rectangle to a zoomed target panel along non-crossing tangent corners."""
    color = stroke or tokens["colors"]["roi_stroke"]
    sw = max(float(tokens["strokes_pt"]["thin"]), 0.65)

    sx0, sy0, sx1, sy1 = src_rect["x0"], src_rect["y0"], src_rect["x1"], src_rect["y1"]
    dx0, dy0, dx1, dy1 = dst_rect["x0"], dst_rect["y0"], dst_rect["x1"], dst_rect["y1"]

    scx, scy = (sx0 + sx1) / 2.0, (sy0 + sy1) / 2.0
    dcx, dcy = (dx0 + dx1) / 2.0, (dy0 + dy1) / 2.0

    # Determine dominant relative direction between source ROI and zoomed destination
    if dx0 >= sx1 - 1.0:
        # Target is to the right of source
        pairs = [((sx1, sy0), (dx0, dy0)), ((sx1, sy1), (dx0, dy1))]
    elif dx1 <= sx0 + 1.0:
        # Target is to the left of source
        pairs = [((sx0, sy0), (dx1, dy0)), ((sx0, sy1), (dx1, dy1))]
    elif dy0 >= sy1 - 1.0:
        # Target is below source
        pairs = [((sx0, sy1), (dx0, dy0)), ((sx1, sy1), (dx1, dy0))]
    elif dy1 <= sy0 + 1.0:
        # Target is above source
        pairs = [((sx0, sy0), (dx0, dy1)), ((sx1, sy0), (dx1, dy1))]
    else:
        # Fallback by quadrant
        if abs(dcx - scx) >= abs(dcy - scy):
            pairs = [((sx1, sy0), (dx0, dy0)), ((sx1, sy1), (dx0, dy1))]
        else:
            pairs = [((sx0, sy1), (dx0, dy0)), ((sx1, sy1), (dx1, dy0))]

    g = svg_el("g", {"id": group_id, "data-primitive": "zoom-connectors"})
    for idx, ((x1, y1), (x2, y2)) in enumerate(pairs, start=1):
        attr: dict[str, Any] = {
            "id": f"{group_id}-line-{idx}",
            "x1": f"{x1:.2f}",
            "y1": f"{y1:.2f}",
            "x2": f"{x2:.2f}",
            "y2": f"{y2:.2f}",
            "stroke": color,
            "stroke-width": f"{sw:.2f}",
            "fill": "none",
        }
        if dashed:
            attr["stroke-dasharray"] = "3.0,2.0"
        g.append(svg_el("line", attr))
    return g


def make_arrow_marker_def(marker_id: str, color: str, style: str = "filled") -> etree._Element:
    marker = svg_el(
        "marker",
        {
            "id": marker_id,
            "viewBox": "0 0 10 10",
            "refX": "8.5",
            "refY": "5",
            "markerWidth": "5.5",
            "markerHeight": "5.5",
            "orient": "auto-start-reverse",
            "markerUnits": "strokeWidth",
        },
    )
    if style == "open":
        marker.append(
            svg_el(
                "path",
                {
                    "d": "M 1.5 1.5 L 8.5 5 L 1.5 8.5",
                    "fill": "none",
                    "stroke": color,
                    "stroke-width": "1.4",
                    "stroke-linecap": "round",
                    "stroke-linejoin": "round",
                },
            )
        )
    else:
        marker.append(svg_el("path", {"d": "M 0 1.2 L 9.5 5 L 0 8.8 z", "fill": color}))
    return marker


def make_arrow(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    tokens: dict[str, Any],
    *,
    marker_id: str,
    color: str | None = None,
    curved: bool = False,
    bend: float = 12.0,
    label: str | None = None,
    group_id: str = "arrow",
) -> etree._Element:
    """Create a straight or quadratic-curved annotation arrow."""
    typo = tokens["typography"]
    stroke = color or tokens["colors"]["ink"]
    sw = max(float(tokens["strokes_pt"]["regular"]), 0.75)
    g = svg_el("g", {"id": group_id, "data-primitive": "arrow"})

    if curved:
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy) or 1.0
        cx = mx - (dy / dist) * bend
        cy = my + (dx / dist) * bend
        d = f"M {x1:.2f} {y1:.2f} Q {cx:.2f} {cy:.2f} {x2:.2f} {y2:.2f}"
        lx, ly = (x1 + 2 * cx + x2) / 4.0, (y1 + 2 * cy + y2) / 4.0 - 3.0
    else:
        d = f"M {x1:.2f} {y1:.2f} L {x2:.2f} {y2:.2f}"
        lx, ly = (x1 + x2) / 2.0, (y1 + y2) / 2.0 - 3.5

    g.append(
        svg_el(
            "path",
            {
                "d": d,
                "fill": "none",
                "stroke": stroke,
                "stroke-width": f"{sw:.2f}",
                "marker-end": f"url(#{marker_id})",
            },
        )
    )
    if label:
        font_pt = max(float(typo["annotation_pt"]), float(typo["min_font_pt"]))
        g.append(
            svg_el(
                "text",
                {
                    "x": f"{lx:.2f}",
                    "y": f"{ly:.2f}",
                    "font-family": typo["svg_font_stack"],
                    "font-size": f"{font_pt:.2f}",
                    "fill": stroke,
                    "text-anchor": "middle",
                },
                text=label,
            )
        )
    return g


def make_shared_legend(
    items: list[dict[str, Any]],
    canvas_width_pt: float,
    y_top_pt: float,
    tokens: dict[str, Any],
    *,
    group_id: str = "shared-legend",
    box: bool = False,
) -> tuple[etree._Element, float]:
    """Create a deduplicated horizontal centered shared legend; returns (element, height_pt)."""
    typo = tokens["typography"]
    font_pt = max(float(typo["legend_pt"]), float(typo["min_font_pt"]))
    ink = tokens["colors"]["ink"]

    # Deduplicate by label while keeping order
    seen: set[str] = set()
    uniq: list[dict[str, Any]] = []
    for item in items:
        lbl = str(item["label"])
        if lbl not in seen:
            seen.add(lbl)
            uniq.append(item)

    if not uniq:
        return svg_el("g", {"id": group_id}), 0.0

    swatch_w = 13.0
    swatch_gap = 4.0
    item_gap = 14.0
    row_h = font_pt + 5.5
    max_row_w = canvas_width_pt - 16.0

    # Pack into rows
    rows: list[list[tuple[dict[str, Any], float]]] = []
    cur_row: list[tuple[dict[str, Any], float]] = []
    cur_w = 0.0
    for it in uniq:
        w = swatch_w + swatch_gap + estimate_text_width_pt(str(it["label"]), font_pt)
        projected = w if not cur_row else cur_w + item_gap + w
        if cur_row and projected > max_row_w:
            rows.append(cur_row)
            cur_row = [(it, w)]
            cur_w = w
        else:
            cur_row.append((it, w))
            cur_w = projected
    if cur_row:
        rows.append(cur_row)

    total_h = len(rows) * row_h + 4.0
    g = svg_el("g", {"id": group_id, "data-primitive": "shared-legend"})

    if box:
        widest = max(
            sum(w for _, w in row) + item_gap * (len(row) - 1)
            for row in rows
        )
        bx = (canvas_width_pt - widest) / 2.0 - 6.0
        g.append(
            svg_el(
                "rect",
                {
                    "x": f"{bx:.2f}",
                    "y": f"{y_top_pt:.2f}",
                    "width": f"{widest + 12.0:.2f}",
                    "height": f"{total_h:.2f}",
                    "rx": "2.0",
                    "fill": tokens["colors"]["background"],
                    "stroke": tokens["colors"]["grid"],
                    "stroke-width": "0.5",
                },
            )
        )

    for r_idx, row in enumerate(rows):
        row_w = sum(w for _, w in row) + item_gap * (len(row) - 1)
        x = (canvas_width_pt - row_w) / 2.0
        cy = y_top_pt + 2.0 + r_idx * row_h + row_h / 2.0
        for it, w in row:
            color = str(it.get("color", ink))
            kind = str(it.get("kind", "line"))
            if kind == "line":
                dash = it.get("dasharray")
                lattr: dict[str, Any] = {
                    "x1": f"{x:.2f}",
                    "y1": f"{cy:.2f}",
                    "x2": f"{x + swatch_w:.2f}",
                    "y2": f"{cy:.2f}",
                    "stroke": color,
                    "stroke-width": f"{max(float(tokens['strokes_pt']['data_line']), 1.1):.2f}",
                    "stroke-linecap": "round",
                }
                if dash:
                    lattr["stroke-dasharray"] = dash
                if it.get("band", False):
                    g.append(
                        svg_el(
                            "rect",
                            {
                                "x": f"{x:.2f}",
                                "y": f"{cy - 3.0:.2f}",
                                "width": f"{swatch_w:.2f}",
                                "height": "6.0",
                                "fill": color,
                                "fill-opacity": f"{tokens['markers']['ci_alpha']:.2f}",
                                "stroke": "none",
                            },
                        )
                    )
                g.append(svg_el("line", lattr))
                m_shape = it.get("marker")
                if m_shape:
                    mx = x + swatch_w / 2.0
                    bg = tokens["colors"]["background"]
                    if m_shape == "s":
                        g.append(
                            svg_el(
                                "rect",
                                {
                                    "x": f"{mx - 1.7:.2f}",
                                    "y": f"{cy - 1.7:.2f}",
                                    "width": "3.4",
                                    "height": "3.4",
                                    "fill": color,
                                    "stroke": bg,
                                    "stroke-width": "0.4",
                                },
                            )
                        )
                    elif m_shape == "^":
                        pts = f"{mx:.2f},{cy - 2.1:.2f} {mx - 2.0:.2f},{cy + 1.6:.2f} {mx + 2.0:.2f},{cy + 1.6:.2f}"
                        g.append(
                            svg_el(
                                "polygon",
                                {
                                    "points": pts,
                                    "fill": color,
                                    "stroke": bg,
                                    "stroke-width": "0.4",
                                },
                            )
                        )
                    else:
                        g.append(
                            svg_el(
                                "circle",
                                {
                                    "cx": f"{mx:.2f}",
                                    "cy": f"{cy:.2f}",
                                    "r": "1.8",
                                    "fill": color,
                                    "stroke": bg,
                                    "stroke-width": "0.4",
                                },
                            )
                        )
            elif kind == "scatter":
                g.append(
                    svg_el(
                        "circle",
                        {
                            "cx": f"{x + swatch_w / 2.0:.2f}",
                            "cy": f"{cy:.2f}",
                            "r": "2.4",
                            "fill": color,
                            "stroke": "none",
                        },
                    )
                )
            else:  # swatch / bar
                g.append(
                    svg_el(
                        "rect",
                        {
                            "x": f"{x + 2.0:.2f}",
                            "y": f"{cy - 2.6:.2f}",
                            "width": f"{swatch_w - 4.0:.2f}",
                            "height": "5.2",
                            "rx": "0.6",
                            "fill": color,
                            "stroke": "none",
                        },
                    )
                )

            g.append(
                svg_el(
                    "text",
                    {
                        "x": f"{x + swatch_w + swatch_gap:.2f}",
                        "y": f"{cy:.2f}",
                        "font-family": typo["svg_font_stack"],
                        "font-size": f"{font_pt:.2f}",
                        "fill": ink,
                        "dominant-baseline": "central",
                        "text-anchor": "start",
                    },
                    text=str(it["label"]),
                )
            )
            x += w + item_gap

    return g, total_h
