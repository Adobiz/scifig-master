"""Reusable publication-grade SVG visual chrome & high-level chart building blocks.

Driven directly by Theme Pack tokens (`scifig_core.theme.load_theme`), ensuring
cross-figure visual identity across architecture diagrams, alluvial/Sankey flows,
Pareto frontiers with zoom insets, risk-coverage curves, and half-violin raincloud plots.

Engineering invariants enforced automatically:
  - Physical mm canvas (`1 user unit = 1 pt`)
  - Strictly unitless SVG `font-size` (avoids CairoSVG 4/3 CSS-pt inflation)
  - Pure-vector UI icons (check, cross, empty-set, directional arrows — zero missing-glyph tofu)
"""

from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
from lxml import etree

from .primitives import SVG_NS, XLINK_NS, svg_el
from .tokens import MM_TO_PT


# ---------------------------------------------------------------------------
# Canvas & Base Vector Primitives
# ---------------------------------------------------------------------------

def create_themed_svg(
    w_mm: float,
    h_mm: float,
    theme: dict[str, Any],
    *,
    journal: str | None = None,
    palette: str | None = None,
) -> tuple[etree._Element, etree._Element, float, float]:
    """Create a physical-mm SVG root with `<defs>` and clean white background layer."""
    w_pt = float(w_mm) * MM_TO_PT
    h_pt = float(h_mm) * MM_TO_PT
    j_name = journal or theme.get("base_journal", "ieee")
    p_name = palette or theme.get("base_palette", "okabe_ito")

    nsmap = {None: SVG_NS, "xlink": XLINK_NS}
    root = etree.Element(
        f"{{{SVG_NS}}}svg",
        nsmap=nsmap,
        attrib={
            "width": f"{w_mm:.3f}mm",
            "height": f"{h_mm:.3f}mm",
            "viewBox": f"0 0 {w_pt:.3f} {h_pt:.3f}",
            "data-scifig-journal": str(j_name),
            "data-scifig-palette": str(p_name),
            "data-scifig-theme": str(theme.get("name", "custom")),
        },
    )
    defs = svg_el("defs", {"id": "scifig-defs"})
    root.append(defs)

    layer_bg = svg_el("g", {"id": "layer-background"})
    add_rect(layer_bg, 0.0, 0.0, w_pt, h_pt, fill=theme["surfaces"]["background"], stroke="none")
    root.append(layer_bg)
    return root, defs, w_pt, h_pt


def add_rect(
    parent: etree._Element,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: str,
    stroke: str = "none",
    sw: float = 0.75,
    rx: float = 0.0,
    dash: str | None = None,
    opacity: float | None = None,
    el_id: str | None = None,
) -> etree._Element:
    a: dict[str, str] = {
        "x": f"{x:.2f}",
        "y": f"{y:.2f}",
        "width": f"{w:.2f}",
        "height": f"{h:.2f}",
        "fill": fill,
    }
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = f"{sw:.2f}"
    if rx > 0:
        a["rx"] = f"{rx:.2f}"
        a["ry"] = f"{rx:.2f}"
    if dash:
        a["stroke-dasharray"] = dash
    if opacity is not None:
        a["fill-opacity"] = f"{opacity:.3f}"
    if el_id:
        a["id"] = el_id
    el = svg_el("rect", a)
    parent.append(el)
    return el


def add_line(
    parent: etree._Element,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    stroke: str = "#334155",
    sw: float = 0.75,
    dash: str | None = None,
    opacity: float | None = None,
    marker_end: str | None = None,
) -> etree._Element:
    a: dict[str, str] = {
        "x1": f"{x1:.2f}",
        "y1": f"{y1:.2f}",
        "x2": f"{x2:.2f}",
        "y2": f"{y2:.2f}",
        "stroke": stroke,
        "stroke-width": f"{sw:.2f}",
    }
    if dash:
        a["stroke-dasharray"] = dash
    if opacity is not None:
        a["stroke-opacity"] = f"{opacity:.3f}"
    if marker_end:
        a["marker-end"] = f"url(#{marker_end})"
    el = svg_el("line", a)
    parent.append(el)
    return el


def add_text(
    parent: etree._Element,
    x: float,
    y: float,
    text: str,
    *,
    size: float = 6.2,
    weight: str = "normal",
    style: str = "normal",
    fill: str = "#1B263B",
    anchor: str = "middle",
    family: str = "Helvetica, Arial, sans-serif",
    rotate: float | None = None,
) -> etree._Element:
    """Emit unitless SVG `<text>` so `size` maps 1:1 to pt on physical-mm viewBox."""
    a: dict[str, str] = {
        "x": f"{x:.2f}",
        "y": f"{y:.2f}",
        "font-family": family,
        "font-size": f"{size:.2f}",
        "font-weight": weight,
        "font-style": style,
        "fill": fill,
        "text-anchor": anchor,
        "dominant-baseline": "central",
    }
    if rotate is not None:
        a["transform"] = f"rotate({rotate:.1f} {x:.2f} {y:.2f})"
    el = svg_el("text", a, text=text)
    parent.append(el)
    return el


def add_arrow_marker(defs: etree._Element, marker_id: str, color: str) -> None:
    m = svg_el(
        "marker",
        {
            "id": marker_id,
            "viewBox": "0 0 10 10",
            "refX": "8.4",
            "refY": "5",
            "markerWidth": "5.2",
            "markerHeight": "5.2",
            "orient": "auto",
            "markerUnits": "strokeWidth",
        },
    )
    m.append(svg_el("path", {"d": "M 0.5 1.2 L 9.2 5 L 0.5 8.8 L 2.4 5 z", "fill": color}))
    defs.append(m)


def add_linear_gradient(defs: etree._Element, gid: str, col1: str, col2: str) -> None:
    lg = svg_el("linearGradient", {"id": gid, "x1": "0%", "y1": "0%", "x2": "100%", "y2": "0%"})
    lg.append(svg_el("stop", {"offset": "0%", "stop-color": col1}))
    lg.append(svg_el("stop", {"offset": "100%", "stop-color": col2}))
    defs.append(lg)


# ---------------------------------------------------------------------------
# Pure-Vector Academic Icons (Zero Font-Fallback Tofu)
# ---------------------------------------------------------------------------

def draw_check_badge(parent: etree._Element, cx: float, cy: float, r: float = 3.2, *, fill: str = "#2D7D52") -> None:
    g = svg_el("g")
    g.append(svg_el("circle", {"cx": f"{cx:.2f}", "cy": f"{cy:.2f}", "r": f"{r:.2f}", "fill": fill}))
    g.append(
        svg_el(
            "path",
            {
                "d": (
                    f"M {cx - r * 0.48:.2f} {cy + r * 0.02:.2f} "
                    f"L {cx - r * 0.12:.2f} {cy + r * 0.42:.2f} "
                    f"L {cx + r * 0.52:.2f} {cy - r * 0.36:.2f}"
                ),
                "fill": "none",
                "stroke": "#FFFFFF",
                "stroke-width": f"{max(0.8, r * 0.32):.2f}",
                "stroke-linecap": "round",
                "stroke-linejoin": "round",
            },
        )
    )
    parent.append(g)


def draw_cross_badge(parent: etree._Element, cx: float, cy: float, r: float = 3.2, *, fill: str = "#BE493E") -> None:
    g = svg_el("g")
    g.append(svg_el("circle", {"cx": f"{cx:.2f}", "cy": f"{cy:.2f}", "r": f"{r:.2f}", "fill": fill}))
    d = r * 0.40
    sw = f"{max(0.8, r * 0.32):.2f}"
    g.append(svg_el("line", {"x1": f"{cx - d:.2f}", "y1": f"{cy - d:.2f}", "x2": f"{cx + d:.2f}", "y2": f"{cy + d:.2f}", "stroke": "#FFFFFF", "stroke-width": sw, "stroke-linecap": "round"}))
    g.append(svg_el("line", {"x1": f"{cx + d:.2f}", "y1": f"{cy - d:.2f}", "x2": f"{cx - d:.2f}", "y2": f"{cy + d:.2f}", "stroke": "#FFFFFF", "stroke-width": sw, "stroke-linecap": "round"}))
    parent.append(g)


def draw_empty_set_icon(parent: etree._Element, cx: float, cy: float, r: float = 3.0, *, stroke: str = "#1B263B") -> None:
    g = svg_el("g", {"fill": "none", "stroke": stroke, "stroke-linecap": "round"})
    g.append(svg_el("circle", {"cx": f"{cx:.2f}", "cy": f"{cy:.2f}", "r": f"{r:.2f}", "stroke-width": "0.95"}))
    d = r * 1.18
    g.append(svg_el("line", {"x1": f"{cx - d:.2f}", "y1": f"{cy + d:.2f}", "x2": f"{cx + d:.2f}", "y2": f"{cy - d:.2f}", "stroke-width": "0.95"}))
    parent.append(g)


def draw_mini_arrow(parent: etree._Element, x1: float, y: float, x2: float, *, color: str = "#1B263B") -> None:
    g = svg_el("g", {"stroke": color, "fill": "none", "stroke-linecap": "round", "stroke-linejoin": "round"})
    g.append(svg_el("line", {"x1": f"{x1:.2f}", "y1": f"{y:.2f}", "x2": f"{x2:.2f}", "y2": f"{y:.2f}", "stroke-width": "0.95"}))
    d = 2.2 if x2 > x1 else -2.2
    g.append(svg_el("path", {"d": f"M {x2 - d:.2f} {y - 1.9:.2f} L {x2:.2f} {y:.2f} L {x2 - d:.2f} {y + 1.9:.2f}", "stroke-width": "0.95"}))
    parent.append(g)


def draw_marker(
    parent: etree._Element,
    cx: float,
    cy: float,
    *,
    shape: str,
    r: float,
    fill: str,
    stroke: str = "#FFFFFF",
    sw: float = 0.85,
    fill_opacity: float = 1.0,
) -> None:
    """CVD- and grayscale-accessible geometric markers."""
    if shape == "circle":
        parent.append(
            svg_el(
                "circle",
                {
                    "cx": f"{cx:.2f}",
                    "cy": f"{cy:.2f}",
                    "r": f"{r:.2f}",
                    "fill": fill,
                    "fill-opacity": f"{fill_opacity:.3f}",
                    "stroke": stroke,
                    "stroke-width": f"{sw:.2f}",
                },
            )
        )
    elif shape == "square":
        s = r * 1.72
        parent.append(
            svg_el(
                "rect",
                {
                    "x": f"{cx - s / 2.0:.2f}",
                    "y": f"{cy - s / 2.0:.2f}",
                    "width": f"{s:.2f}",
                    "height": f"{s:.2f}",
                    "rx": "0.6",
                    "fill": fill,
                    "fill-opacity": f"{fill_opacity:.3f}",
                    "stroke": stroke,
                    "stroke-width": f"{sw:.2f}",
                },
            )
        )
    elif shape == "diamond":
        rr = r * 1.20
        pts = f"{cx:.2f},{cy - rr:.2f} {cx + rr:.2f},{cy:.2f} {cx:.2f},{cy + rr:.2f} {cx - rr:.2f},{cy:.2f}"
        parent.append(
            svg_el(
                "polygon",
                {
                    "points": pts,
                    "fill": fill,
                    "fill-opacity": f"{fill_opacity:.3f}",
                    "stroke": stroke,
                    "stroke-width": f"{sw:.2f}",
                    "stroke-linejoin": "round",
                },
            )
        )
    elif shape == "triangle":
        rr = r * 1.22
        pts = f"{cx:.2f},{cy - rr * 1.05:.2f} {cx + rr * 1.05:.2f},{cy + rr * 0.78:.2f} {cx - rr * 1.05:.2f},{cy + rr * 0.78:.2f}"
        parent.append(
            svg_el(
                "polygon",
                {
                    "points": pts,
                    "fill": fill,
                    "fill-opacity": f"{fill_opacity:.3f}",
                    "stroke": stroke,
                    "stroke-width": f"{sw:.2f}",
                    "stroke-linejoin": "round",
                },
            )
        )
    elif shape == "star":
        pts_list = []
        for k in range(10):
            ang = -math.pi / 2.0 + k * math.pi / 5.0
            rad = r * (1.25 if k % 2 == 0 else 0.54)
            pts_list.append(f"{cx + rad * math.cos(ang):.2f},{cy + rad * math.sin(ang):.2f}")
        parent.append(
            svg_el(
                "polygon",
                {
                    "points": " ".join(pts_list),
                    "fill": fill,
                    "fill-opacity": f"{fill_opacity:.3f}",
                    "stroke": stroke,
                    "stroke-width": f"{sw:.2f}",
                    "stroke-linejoin": "round",
                },
            )
        )
    elif shape == "hex_hollow":
        pts_list = []
        rr = r * 1.08
        for k in range(6):
            ang = math.pi / 6.0 + k * math.pi / 3.0
            pts_list.append(f"{cx + rr * math.cos(ang):.2f},{cy + rr * math.sin(ang):.2f}")
        parent.append(
            svg_el(
                "polygon",
                {
                    "points": " ".join(pts_list),
                    "fill": "#FFFFFF",
                    "stroke": fill,
                    "stroke-width": "1.25",
                    "stroke-linejoin": "round",
                },
            )
        )
        parent.append(svg_el("circle", {"cx": f"{cx:.2f}", "cy": f"{cy:.2f}", "r": f"{r * 0.38:.2f}", "fill": fill}))


# ---------------------------------------------------------------------------
# High-Level Themed Chrome Components (Cards, Stage Banners, Footers)
# ---------------------------------------------------------------------------

def draw_panel_card(
    parent: etree._Element,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    theme: dict[str, Any],
    *,
    pill_text: str | None = None,
    pill_width: float | None = None,
    pill_tone: str = "neutral",
    card_id: str | None = None,
) -> tuple[etree._Element, float]:
    """Draw a tone-adaptive panel container (pure-white editorial -> hairline balanced -> card showcase).

    Returns `(group_element, content_top_y)`.
    """
    surf = theme["surfaces"]
    ink = theme["ink"]
    sem = theme["semantic"]
    ch = theme["chrome"]
    tone = theme.get("tone", {})
    font = ch["font_sans"]
    rx = float(ch["panel_rx_pt"])
    sw = float(ch["panel_stroke_pt"])
    hdr_h = float(ch["header_h_pt"])

    show_card = bool(tone.get("show_card_frame", True))
    show_hdr = bool(tone.get("show_header_bar", ch.get("show_header_bar", True)))
    show_hairline = bool(tone.get("show_top_hairline", False))
    show_pill_box = bool(tone.get("show_pill_box", True))

    g = svg_el("g", {"id": card_id} if card_id else {})

    if show_card:
        add_rect(g, x, y, w, h, fill=surf["panel_bg"], stroke=surf["panel_border"], sw=sw, rx=rx)
        if show_hdr:
            add_rect(g, x + 0.5, y + 0.5, w - 1.0, hdr_h, fill=surf["header_bg"], stroke="none", rx=max(0.0, rx - 0.5))
            if rx > 1.0:
                add_rect(g, x + 0.5, y + hdr_h - 4.0, w - 1.0, 4.5, fill=surf["header_bg"], stroke="none")
            add_line(g, x, y + hdr_h, x + w, y + hdr_h, stroke=surf["panel_border"], sw=max(0.5, sw * 0.78))
    elif show_hairline:
        # Balanced mode: zero heavy card box, just a crisp architectural top hairline
        add_line(g, x + 2.0, y + hdr_h - 1.5, x + w - 2.0, y + hdr_h - 1.5, stroke=surf["panel_border"], sw=0.6)

    title_x = x + (8.0 if show_card else 2.0)
    add_text(
        g,
        title_x,
        y + hdr_h / 2.0 - (1.0 if not show_card else 0.0),
        title,
        size=float(ch["font_sizes_pt"]["panel_title"]),
        weight="bold",
        fill=surf["header_ink"] if show_card else ink["primary"],
        anchor="start",
        family=font,
    )

    if pill_text:
        p_h = float(ch["pill_h_pt"])
        p_rx = float(ch["pill_rx_pt"])
        p_w = pill_width if pill_width is not None else max(60.0, len(pill_text) * 3.45 + 14.0)
        p_x = x + w - p_w - (6.0 if show_card else 2.0)
        p_y = y + (hdr_h - p_h) / 2.0

        if pill_tone == "positive":
            p_bg, p_bdr, p_ink = sem["positive_bg"], sem["positive"], sem["positive_ink"]
        elif pill_tone == "negative":
            p_bg, p_bdr, p_ink = sem["negative_bg"], sem["negative"], sem["negative_ink"]
        elif pill_tone == "warning":
            p_bg, p_bdr, p_ink = sem["warning_bg"], sem["warning"], sem["warning_ink"]
        else:
            p_bg, p_bdr, p_ink = "#FFFFFF", surf["panel_border"], surf["header_ink"]

        if show_pill_box:
            add_rect(g, p_x, p_y, p_w, p_h, fill=p_bg, stroke=p_bdr, sw=0.6, rx=p_rx)
            add_text(
                g,
                p_x + p_w / 2.0,
                p_y + p_h / 2.0 + 0.1,
                pill_text,
                size=float(ch["font_sizes_pt"]["pill"]),
                weight="bold",
                fill=p_ink,
                family=font,
            )
        else:
            # Editorial / balanced mode: crisp unboxed right-aligned readout directly on paper
            add_text(
                g,
                x + w - 2.0,
                y + hdr_h / 2.0 - 1.0,
                pill_text,
                size=float(ch["font_sizes_pt"]["pill"]),
                weight="normal" if pill_tone == "neutral" else "bold",
                fill=ink["muted"] if pill_tone == "neutral" else p_ink,
                anchor="end",
                family=font,
            )

    parent.append(g)
    return g, y + hdr_h


def draw_stage_card(
    parent: etree._Element,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    stage_key: str,
    theme: dict[str, Any],
    *,
    card_id: str | None = None,
) -> tuple[etree._Element, float]:
    """Draw a pastel multi-stage architecture banner container (`stage_a` / `stage_b` / `stage_c`)."""
    st = theme["stages"][stage_key]
    ch = theme["chrome"]
    rx = float(ch["panel_rx_pt"])
    hdr_h = float(ch["header_h_pt"]) + 1.0

    g = svg_el("g", {"id": card_id} if card_id else {})
    add_rect(g, x, y, w, h, fill=st["bg"], stroke=st["border"], sw=1.0, rx=rx)
    add_rect(g, x + 0.5, y + 0.5, w - 1.0, hdr_h, fill=st["hdr"], stroke="none", rx=max(0.0, rx - 0.5))
    if rx > 1.0:
        add_rect(g, x + 0.5, y + hdr_h - 4.0, w - 1.0, 4.5, fill=st["hdr"], stroke="none")
    add_line(g, x, y + hdr_h, x + w, y + hdr_h, stroke=st["border"], sw=0.75)
    add_text(
        g,
        x + w / 2.0,
        y + hdr_h / 2.0 + 0.2,
        title,
        size=float(ch["font_sizes_pt"]["panel_title"]),
        weight="bold",
        fill=st["ink"],
        family=ch["font_sans"],
    )
    parent.append(g)
    return g, y + hdr_h


def draw_footer_bar(
    parent: etree._Element,
    x: float,
    y: float,
    w: float,
    h: float,
    theme: dict[str, Any],
    *,
    swatches: Sequence[tuple[str, str, float]] = (),
    note: str = "",
    bar_id: str = "layer-footer",
) -> etree._Element:
    """Draw a tone-adaptive bottom legend/footnote row (unboxed hairline in editorial/balanced; rounded bar in showcase)."""
    surf = theme["surfaces"]
    ink = theme["ink"]
    ch = theme["chrome"]
    tone = theme.get("tone", {})
    font = ch["font_sans"]
    fs = float(ch["font_sizes_pt"]["footer"])
    show_box = bool(tone.get("show_footer_box", True))

    g = svg_el("g", {"id": bar_id})
    if show_box:
        add_rect(g, x, y, w, h, fill=surf["footer_bg"], stroke=surf["footer_border"], sw=0.65, rx=3.2)
    else:
        add_line(g, x, y + 0.5, x + w, y + 0.5, stroke=surf["footer_border"], sw=0.55)
    mid_y = y + h / 2.0 + (0.6 if not show_box else 0.0)

    if swatches:
        cx = x + (7.5 if show_box else 2.0)
        for col, lbl, step in swatches:
            add_rect(g, cx, mid_y - 3.0, 6.0, 6.0, fill=col, stroke="none", rx=1.3)
            add_text(g, cx + 8.5, mid_y, lbl, size=fs, weight="bold", fill=ink["primary"], anchor="start", family=font)
            cx += step
        if note:
            add_line(g, cx, y + 3.2, cx, y + h - 3.2, stroke=surf["footer_border"], sw=0.7)
            add_text(g, cx + 6.5, mid_y, note, size=fs, style="italic", fill=ink["muted"], anchor="start", family=font)
    elif note:
        add_text(g, x + w / 2.0, mid_y, note, size=fs, style="italic", fill=ink["muted"], family=font)

    parent.append(g)
    return g


# ---------------------------------------------------------------------------
# High-Level Academic Chart Primitives (Alluvial Ribbons & Raincloud Rows)
# ---------------------------------------------------------------------------

def draw_alluvial_ribbon(
    parent: etree._Element,
    x0: float,
    y0_top: float,
    y0_bot: float,
    x1: float,
    y1_top: float,
    y1_bot: float,
    *,
    fill: str,
    opacity: float = 0.36,
    stroke: str = "none",
    sw: float = 0.0,
) -> None:
    """Draw a smooth cubic-Bezier proportional alluvial/Sankey ribbon."""
    dx = (x1 - x0) * 0.48
    d = (
        f"M {x0:.2f} {y0_top:.2f} "
        f"C {x0 + dx:.2f} {y0_top:.2f} {x1 - dx:.2f} {y1_top:.2f} {x1:.2f} {y1_top:.2f} "
        f"L {x1:.2f} {y1_bot:.2f} "
        f"C {x1 - dx:.2f} {y1_bot:.2f} {x0 + dx:.2f} {y0_bot:.2f} {x0:.2f} {y0_bot:.2f} Z"
    )
    attrib = {"d": d, "fill": fill, "fill-opacity": f"{opacity:.3f}"}
    if stroke != "none" and sw > 0:
        attrib["stroke"] = stroke
        attrib["stroke-width"] = f"{sw:.2f}"
        attrib["stroke-opacity"] = "0.65"
    parent.append(svg_el("path", attrib))


def draw_raincloud_row(
    parent: etree._Element,
    sx_fn: Any,
    yc: float,
    *,
    kde_x: Sequence[float],
    kde_y: Sequence[float],
    mean: float,
    ci_lo: float,
    ci_hi: float,
    samples: Sequence[float],
    color: str,
    ink_color: str,
    cloud_max_h: float = 12.0,
    seed: int = 17,
) -> None:
    """Render one true half-violin Raincloud row (upper KDE cloud + center 95% CI + lower jittered rain)."""
    # Upper KDE cloud
    y_base = yc - 1.4
    top_pts = [f"{sx_fn(x):.2f},{y_base - y * cloud_max_h:.2f}" for x, y in zip(kde_x, kde_y)]
    poly_pts = f"{sx_fn(kde_x[0]):.2f},{y_base:.2f} " + " ".join(top_pts) + f" {sx_fn(kde_x[-1]):.2f},{y_base:.2f}"
    parent.append(svg_el("polygon", {"points": poly_pts, "fill": color, "fill-opacity": "0.26", "stroke": "none"}))
    parent.append(
        svg_el(
            "polyline",
            {
                "points": " ".join(top_pts),
                "fill": "none",
                "stroke": color,
                "stroke-width": "0.95",
                "stroke-opacity": "0.88",
                "stroke-linejoin": "round",
            },
        )
    )

    # Lower rain dots
    rng = np.random.default_rng(seed)
    jit = rng.uniform(3.2, 9.6, size=len(samples))
    for val, dy in zip(samples, jit):
        parent.append(
            svg_el(
                "circle",
                {
                    "cx": f"{sx_fn(val):.2f}",
                    "cy": f"{yc + dy:.2f}",
                    "r": "0.92",
                    "fill": color,
                    "fill-opacity": "0.30",
                },
            )
        )

    # Center 95% CI whisker + end caps + bold mean dot
    x_lo, x_hi, x_m = sx_fn(ci_lo), sx_fn(ci_hi), sx_fn(mean)
    add_line(parent, x_lo, yc, x_hi, yc, stroke=ink_color, sw=1.55)
    add_line(parent, x_lo, yc - 2.3, x_lo, yc + 2.3, stroke=ink_color, sw=1.05)
    add_line(parent, x_hi, yc - 2.3, x_hi, yc + 2.3, stroke=ink_color, sw=1.05)
    parent.append(
        svg_el(
            "circle",
            {
                "cx": f"{x_m:.2f}",
                "cy": f"{yc:.2f}",
                "r": "3.1",
                "fill": color,
                "stroke": "#FFFFFF",
                "stroke-width": "0.95",
            },
        )
    )
