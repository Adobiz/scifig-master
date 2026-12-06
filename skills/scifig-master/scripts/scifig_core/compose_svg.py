"""Deterministic multi-panel SVG compositor with defs isolation and axes_bbox precision alignment."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from lxml import etree

from .primitives import (
    SVG_NS,
    XLINK_NS,
    make_arrow,
    make_arrow_marker_def,
    make_panel_label,
    make_shared_legend,
    make_zoom_connectors,
    svg_el,
)
from .tokens import MM_TO_PT, PT_TO_MM, format_panel_label, load_tokens, resolve_canvas_width_mm

URL_REF_RE = re.compile(r"url\(#([^)\s'\"]+)\)")


def compute_layout(spec: dict[str, Any], tokens: dict[str, Any]) -> dict[str, Any]:
    """Deterministically solve physical mm & pt coordinates for the figure grid and every panel slot."""
    canvas_cfg = spec.get("canvas", {})
    layout_cfg = spec.get("layout", {})
    lay_tok = tokens["layout_mm"]

    canvas_w_mm = resolve_canvas_width_mm(tokens, canvas_cfg.get("width", "double"))
    margins_over = canvas_cfg.get("margins_mm", {})
    m_top = float(margins_over.get("top", lay_tok["margin_top"]))
    m_right = float(margins_over.get("right", lay_tok["margin_right"]))
    m_bottom = float(margins_over.get("bottom", lay_tok["margin_bottom"]))
    m_left = float(margins_over.get("left", lay_tok["margin_left"]))

    col_gap_mm = float(layout_cfg.get("col_gap_mm", lay_tok["col_gap"]))
    row_gap_mm = float(layout_cfg.get("row_gap_mm", lay_tok["row_gap"]))

    ncols = int(layout_cfg["cols"])
    nrows = int(layout_cfg["rows"])

    col_ratios = [float(r) for r in layout_cfg.get("col_ratios", [1.0] * ncols)]
    if len(col_ratios) != ncols:
        raise ValueError(f"col_ratios length ({len(col_ratios)}) must match cols ({ncols}).")

    usable_w_mm = canvas_w_mm - m_left - m_right - col_gap_mm * (ncols - 1)
    if usable_w_mm <= 0:
        raise ValueError("Usable canvas width is <= 0 mm. Reduce margins or col_gap_mm.")
    ratio_sum = sum(col_ratios)
    col_widths_mm = [usable_w_mm * (r / ratio_sum) for r in col_ratios]

    col_x_mm: list[float] = []
    cx = m_left
    for cw in col_widths_mm:
        col_x_mm.append(cx)
        cx += cw + col_gap_mm

    if "row_heights_mm" in layout_cfg:
        row_heights_mm = [float(h) for h in layout_cfg["row_heights_mm"]]
        if len(row_heights_mm) != nrows:
            raise ValueError(f"row_heights_mm length ({len(row_heights_mm)}) must match rows ({nrows}).")
    elif "height_mm" in canvas_cfg:
        usable_h_mm = float(canvas_cfg["height_mm"]) - m_top - m_bottom - row_gap_mm * (nrows - 1)
        row_heights_mm = [usable_h_mm / nrows] * nrows
    else:
        default_rh = float(layout_cfg.get("row_height_mm", 55.0))
        row_heights_mm = [default_rh] * nrows

    # Optional shared legend bar reservation
    legend_cfg = spec.get("shared_legend") or {}
    legend_enabled = bool(legend_cfg.get("enabled", False))
    legend_pos = str(legend_cfg.get("position", "top")).lower()
    legend_reserve_mm = float(legend_cfg.get("height_mm", 6.5)) if legend_enabled else 0.0
    legend_gap_mm = float(legend_cfg.get("gap_mm", 2.0)) if legend_enabled else 0.0

    top_grid_offset_mm = (legend_reserve_mm + legend_gap_mm) if (legend_enabled and legend_pos == "top") else 0.0
    bottom_grid_extra_mm = (legend_reserve_mm + legend_gap_mm) if (legend_enabled and legend_pos == "bottom") else 0.0

    row_y_mm: list[float] = []
    cy = m_top + top_grid_offset_mm
    for rh in row_heights_mm:
        row_y_mm.append(cy)
        cy += rh + row_gap_mm

    grid_bottom_mm = row_y_mm[-1] + row_heights_mm[-1]
    canvas_h_mm = grid_bottom_mm + bottom_grid_extra_mm + m_bottom

    slots: dict[str, dict[str, Any]] = {}
    for p in spec["panels"]:
        pid = str(p["id"])
        r = int(p["row"])
        c = int(p["col"])
        rspan = int(p.get("row_span", 1))
        cspan = int(p.get("col_span", 1))
        if r < 0 or r + rspan > nrows or c < 0 or c + cspan > ncols:
            raise ValueError(f"Panel '{pid}' grid bounds out of range for {nrows}x{ncols} grid.")

        sx_mm = col_x_mm[c]
        sy_mm = row_y_mm[r]
        sw_mm = sum(col_widths_mm[c : c + cspan]) + col_gap_mm * (cspan - 1)
        sh_mm = sum(row_heights_mm[r : r + rspan]) + row_gap_mm * (rspan - 1)

        slots[pid] = {
            "id": pid,
            "row": r,
            "col": c,
            "row_span": rspan,
            "col_span": cspan,
            "x_mm": round(sx_mm, 3),
            "y_mm": round(sy_mm, 3),
            "width_mm": round(sw_mm, 3),
            "height_mm": round(sh_mm, 3),
            "x_pt": round(sx_mm * MM_TO_PT, 3),
            "y_pt": round(sy_mm * MM_TO_PT, 3),
            "width_pt": round(sw_mm * MM_TO_PT, 3),
            "height_pt": round(sh_mm * MM_TO_PT, 3),
        }

    return {
        "canvas_width_mm": round(canvas_w_mm, 3),
        "canvas_height_mm": round(canvas_h_mm, 3),
        "canvas_width_pt": round(canvas_w_mm * MM_TO_PT, 3),
        "canvas_height_pt": round(canvas_h_mm * MM_TO_PT, 3),
        "margins_mm": {"top": m_top, "right": m_right, "bottom": m_bottom, "left": m_left},
        "col_gap_mm": col_gap_mm,
        "row_gap_mm": row_gap_mm,
        "col_x_mm": [round(v, 3) for v in col_x_mm],
        "col_widths_mm": [round(v, 3) for v in col_widths_mm],
        "row_y_mm": [round(v, 3) for v in row_y_mm],
        "row_heights_mm": [round(v, 3) for v in row_heights_mm],
        "legend": {
            "enabled": legend_enabled,
            "position": legend_pos,
            "y_mm": round(m_top if legend_pos == "top" else grid_bottom_mm + legend_gap_mm, 3),
            "height_mm": legend_reserve_mm,
        },
        "slots": slots,
    }


def compute_axes_sync_plan(
    spec: dict[str, Any],
    layout: dict[str, Any],
    panel_metas: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Compute unified per-column and per-row axes margins for 0.01pt left/right/top/bottom alignment."""
    col_groups: dict[int, list[str]] = {}
    row_groups: dict[int, list[str]] = {}

    for p in spec["panels"]:
        pid = str(p["id"])
        meta = panel_metas.get(pid)
        if not meta or meta.get("kind") != "data" or p.get("sync_axes", True) is False:
            continue
        slot = layout["slots"][pid]
        if slot["col_span"] == 1:
            col_groups.setdefault(slot["col"], []).append(pid)
        if slot["row_span"] == 1:
            row_groups.setdefault(slot["row"], []).append(pid)

    target_left: dict[int, float] = {}
    target_right: dict[int, float] = {}
    for col, pids in col_groups.items():
        if len(pids) < 2:
            continue
        target_left[col] = max(panel_metas[pid]["gutters_pt"]["left"] for pid in pids)
        target_right[col] = max(panel_metas[pid]["gutters_pt"]["right"] for pid in pids)

    target_top: dict[int, float] = {}
    target_bottom: dict[int, float] = {}
    for row, pids in row_groups.items():
        if len(pids) < 2:
            continue
        target_top[row] = max(panel_metas[pid]["gutters_pt"]["top"] for pid in pids)
        target_bottom[row] = max(panel_metas[pid]["gutters_pt"]["bottom"] for pid in pids)

    sync_panels: dict[str, dict[str, float]] = {}
    needs_rerun: list[str] = []

    for p in spec["panels"]:
        pid = str(p["id"])
        meta = panel_metas.get(pid)
        if not meta or meta.get("kind") != "data" or p.get("sync_axes", True) is False:
            continue
        slot = layout["slots"][pid]
        w_pt = meta["width_pt"]
        h_pt = meta["height_pt"]
        g = meta["gutters_pt"]

        new_left_pt = target_left.get(slot["col"], g["left"]) if slot["col_span"] == 1 else g["left"]
        new_right_pt = target_right.get(slot["col"], g["right"]) if slot["col_span"] == 1 else g["right"]
        new_top_pt = target_top.get(slot["row"], g["top"]) if slot["row_span"] == 1 else g["top"]
        new_bottom_pt = target_bottom.get(slot["row"], g["bottom"]) if slot["row_span"] == 1 else g["bottom"]

        # Guard against impossible collapse
        if new_left_pt + new_right_pt >= w_pt * 0.65:
            new_left_pt, new_right_pt = g["left"], g["right"]
        if new_top_pt + new_bottom_pt >= h_pt * 0.65:
            new_top_pt, new_bottom_pt = g["top"], g["bottom"]

        delta = max(
            abs(new_left_pt - g["left"]),
            abs(new_right_pt - g["right"]),
            abs(new_top_pt - g["top"]),
            abs(new_bottom_pt - g["bottom"]),
        )
        sync_panels[pid] = {
            "left": round(new_left_pt / w_pt, 5),
            "right": round(1.0 - new_right_pt / w_pt, 5),
            "bottom": round(new_bottom_pt / h_pt, 5),
            "top": round(1.0 - new_top_pt / h_pt, 5),
        }
        if delta > 0.35:
            needs_rerun.append(pid)

    return {"panels": sync_panels, "needs_rerun": needs_rerun}


def _namespace_panel_svg(
    svg_path: Path,
    panel_id: str,
    master_defs: etree._Element,
) -> tuple[list[etree._Element], tuple[float, float, float, float]]:
    """Parse a panel SVG, prefix every id & url(#...) reference to prevent collisions, and lift <defs>."""
    parser = etree.XMLParser(remove_comments=True, huge_tree=True)
    tree = etree.parse(str(svg_path), parser)
    root = tree.getroot()

    vb_str = root.get("viewBox")
    if vb_str:
        parts = [float(v) for v in re.split(r"[\s,]+", vb_str.strip()) if v]
        vb = (parts[0], parts[1], parts[2], parts[3])
    else:
        w = float(re.sub(r"[a-zA-Z%]+$", "", root.get("width", "100")))
        h = float(re.sub(r"[a-zA-Z%]+$", "", root.get("height", "100")))
        vb = (0.0, 0.0, w, h)

    prefix = f"p_{panel_id}__"

    # Collect all IDs first
    id_map: dict[str, str] = {}
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        oid = el.get("id")
        if oid:
            nid = f"{prefix}{oid}"
            id_map[oid] = nid
            el.set("id", nid)

    def _rewrite_url(match: re.Match[str]) -> str:
        ref = match.group(1)
        return f"url(#{id_map.get(ref, ref)})"

    # Rewrite all url(#...) and href/#... references across attributes and inline styles
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        for attr_name, attr_val in list(el.attrib.items()):
            if "url(#" in attr_val:
                el.set(attr_name, URL_REF_RE.sub(_rewrite_url, attr_val))
            elif attr_name in ("href", f"{{{XLINK_NS}}}href") and attr_val.startswith("#"):
                ref = attr_val[1:]
                if ref in id_map:
                    el.set(attr_name, f"#{id_map[ref]}")

    body_children: list[etree._Element] = []
    for child in list(root):
        if not isinstance(child.tag, str):
            continue
        local = etree.QName(child).localname
        if local in ("metadata", "title", "desc"):
            continue
        if local == "defs":
            for def_item in list(child):
                master_defs.append(copy.deepcopy(def_item))
            continue
        body_children.append(copy.deepcopy(child))

    return body_children, vb


def compose_figure(
    spec_path: str | Path,
    panels_dir: str | Path,
    out_svg_path: str | Path,
    *,
    debug_guides: bool = False,
) -> dict[str, Any]:
    """Compose all generated panel SVGs into a single publication-grade layered master SVG."""
    import yaml

    spec_p = Path(spec_path)
    spec = yaml.safe_load(spec_p.read_text(encoding="utf-8"))
    tokens = load_tokens(
        journal=spec.get("journal", "nature"),
        palette=spec.get("palette"),
        overrides=spec.get("token_overrides"),
    )
    layout = compute_layout(spec, tokens)
    panels_root = Path(panels_dir)

    # Load panel metas
    panel_metas: dict[str, dict[str, Any]] = {}
    panel_svgs: dict[str, Path] = {}
    for p in spec["panels"]:
        pid = str(p["id"])
        svg_file = panels_root / f"panel_{pid}.svg"
        if not svg_file.exists():
            raise FileNotFoundError(f"Missing panel SVG for '{pid}': {svg_file}")
        panel_svgs[pid] = svg_file
        meta_file = svg_file.with_suffix(".meta.json")
        if meta_file.exists():
            panel_metas[pid] = json.loads(meta_file.read_text(encoding="utf-8"))

    # Optional single-pass safe axes translate alignment (for mixed image+data or standalone compose calls)
    align_axes = bool(spec.get("layout", {}).get("align_axes", True))
    shifts: dict[str, tuple[float, float]] = {str(p["id"]): (0.0, 0.0) for p in spec["panels"]}

    if align_axes:
        # Column-wise left axes alignment for panels whose axes left offset differs slightly
        col_buckets: dict[int, list[str]] = {}
        for p in spec["panels"]:
            pid = str(p["id"])
            slot = layout["slots"][pid]
            if slot["col_span"] == 1 and pid in panel_metas and "axes_bbox_pt" in panel_metas[pid]:
                col_buckets.setdefault(slot["col"], []).append(pid)
        for col, pids in col_buckets.items():
            if len(pids) < 2:
                continue
            # Only apply post-hoc shift if panels haven't already synced within 0.5pt and are homogeneous/safe
            lefts = [panel_metas[pid]["axes_bbox_pt"]["x0"] for pid in pids]
            max_left = max(lefts)
            if max_left - min(lefts) > 0.5:
                max_shift_allow = layout["col_gap_mm"] * MM_TO_PT * 0.4
                for pid in pids:
                    dx = max_left - panel_metas[pid]["axes_bbox_pt"]["x0"]
                    if 0.0 < dx <= max_shift_allow:
                        shifts[pid] = (dx, shifts[pid][1])

    # Build master SVG document (exact mm physical size + pt user coordinates)
    w_mm = layout["canvas_width_mm"]
    h_mm = layout["canvas_height_mm"]
    w_pt = layout["canvas_width_pt"]
    h_pt = layout["canvas_height_pt"]

    nsmap = {None: SVG_NS, "xlink": XLINK_NS}
    master = etree.Element(
        f"{{{SVG_NS}}}svg",
        nsmap=nsmap,
        attrib={
            "width": f"{w_mm:.3f}mm",
            "height": f"{h_mm:.3f}mm",
            "viewBox": f"0 0 {w_pt:.3f} {h_pt:.3f}",
            "data-scifig-journal": tokens["name"],
            "data-scifig-palette": tokens["palette"]["name"],
        },
    )

    master_defs = svg_el("defs", {"id": "scifig-defs"})
    master.append(master_defs)

    # Layer 1: Background
    layer_bg = svg_el("g", {"id": "layer-background"})
    layer_bg.append(
        svg_el(
            "rect",
            {
                "id": "canvas-background",
                "x": "0",
                "y": "0",
                "width": f"{w_pt:.3f}",
                "height": f"{h_pt:.3f}",
                "fill": tokens["colors"]["background"],
                "stroke": "none",
            },
        )
    )
    master.append(layer_bg)

    # Layer 2: Panels
    layer_panels = svg_el("g", {"id": "layer-panels"})
    master.append(layer_panels)

    world_panels: dict[str, dict[str, Any]] = {}
    collected_legend_items: list[dict[str, Any]] = []

    for p in spec["panels"]:
        pid = str(p["id"])
        slot = layout["slots"][pid]
        dx, dy = shifts[pid]
        tx = slot["x_pt"] + dx
        ty = slot["y_pt"] + dy

        children, vb = _namespace_panel_svg(panel_svgs[pid], pid, master_defs)
        vb_x, vb_y, vb_w, vb_h = vb

        # Preserve 1:1 pt scale whenever panel was generated at slot size; scale only if mismatch > 2%
        scale_x = slot["width_pt"] / vb_w if vb_w > 0 else 1.0
        scale_y = slot["height_pt"] / vb_h if vb_h > 0 else 1.0
        need_scale = abs(scale_x - 1.0) > 0.02 or abs(scale_y - 1.0) > 0.02
        scale = min(scale_x, scale_y) if need_scale else 1.0

        if need_scale:
            transform = f"translate({tx:.3f}, {ty:.3f}) scale({scale:.5f}) translate({-vb_x:.3f}, {-vb_y:.3f})"
        else:
            transform = f"translate({tx - vb_x:.3f}, {ty - vb_y:.3f})"

        pg = svg_el(
            "g",
            {
                "id": f"panel-{pid}",
                "data-panel": pid,
                "transform": transform,
            },
        )
        for ch in children:
            pg.append(ch)
        layer_panels.append(pg)

        meta = panel_metas.get(pid, {})
        collected_legend_items.extend(meta.get("legend_items", []))

        def _to_world(rect: dict[str, float] | None) -> dict[str, float] | None:
            if not rect:
                return None
            return {
                "x0": round(tx + (rect["x0"] - vb_x) * scale, 3),
                "y0": round(ty + (rect["y0"] - vb_y) * scale, 3),
                "x1": round(tx + (rect["x1"] - vb_x) * scale, 3),
                "y1": round(ty + (rect["y1"] - vb_y) * scale, 3),
            }

        world_panels[pid] = {
            "id": pid,
            "row": slot["row"],
            "col": slot["col"],
            "row_span": slot["row_span"],
            "col_span": slot["col_span"],
            "slot_bbox_pt": {
                "x0": round(tx, 3),
                "y0": round(ty, 3),
                "x1": round(tx + vb_w * scale, 3),
                "y1": round(ty + vb_h * scale, 3),
            },
            "axes_bbox_pt": _to_world(meta.get("axes_bbox_pt")),
            "roi_bbox_pt": _to_world(meta.get("roi_bbox_pt")),
            "scale": round(scale, 5),
        }

    # Layer 3: Cross-panel annotations (zoom connectors, arrows)
    layer_annot = svg_el("g", {"id": "layer-annotations"})
    master.append(layer_annot)

    arrow_markers: dict[tuple[str, str], str] = {}
    for idx, ann in enumerate(spec.get("annotations", []), start=1):
        atype = str(ann.get("type", "")).lower()
        if atype == "zoom_connector":
            src_id = str(ann["from_panel"])
            dst_id = str(ann["to_panel"])
            src_rect = world_panels[src_id].get("roi_bbox_pt") or world_panels[src_id].get("axes_bbox_pt")
            dst_rect = world_panels[dst_id].get("axes_bbox_pt") or world_panels[dst_id].get("slot_bbox_pt")
            if src_rect and dst_rect:
                layer_annot.append(
                    make_zoom_connectors(
                        src_rect,
                        dst_rect,
                        tokens,
                        stroke=ann.get("stroke"),
                        dashed=bool(ann.get("dashed", True)),
                        group_id=f"zoom-conn-{src_id}-to-{dst_id}-{idx}",
                    )
                )
        elif atype == "arrow":
            color = str(ann.get("color") or tokens["colors"]["ink"])
            style = str(ann.get("style", "filled"))
            mkey = (color, style)
            if mkey not in arrow_markers:
                mid = f"scifig-arrow-{len(arrow_markers) + 1}"
                arrow_markers[mkey] = mid
                master_defs.append(make_arrow_marker_def(mid, color, style=style))
            x1 = float(ann["from_mm"][0]) * MM_TO_PT
            y1 = float(ann["from_mm"][1]) * MM_TO_PT
            x2 = float(ann["to_mm"][0]) * MM_TO_PT
            y2 = float(ann["to_mm"][1]) * MM_TO_PT
            layer_annot.append(
                make_arrow(
                    x1,
                    y1,
                    x2,
                    y2,
                    tokens,
                    marker_id=arrow_markers[mkey],
                    color=color,
                    curved=bool(ann.get("curved", False)),
                    bend=float(ann.get("bend_pt", 10.0)),
                    label=ann.get("label"),
                    group_id=f"annotation-arrow-{idx}",
                )
            )

    # Layer 4: Shared global deduplicated legend
    layer_legends = svg_el("g", {"id": "layer-legends"})
    master.append(layer_legends)
    legend_cfg = spec.get("shared_legend") or {}
    if legend_cfg.get("enabled", False):
        items = legend_cfg.get("items") or collected_legend_items
        leg_y_pt = layout["legend"]["y_mm"] * MM_TO_PT
        leg_el, _ = make_shared_legend(
            items,
            w_pt,
            leg_y_pt,
            tokens,
            group_id="shared-legend",
            box=bool(legend_cfg.get("box", False)),
        )
        layer_legends.append(leg_el)

    # Layer 5: Panel labels (a, b, c / (a), (b))
    layer_labels = svg_el("g", {"id": "layer-panel-labels"})
    master.append(layer_labels)
    label_style = str(spec.get("layout", {}).get("panel_label_style", tokens["typography"]["panel_label_style"]))
    dx_mm = float(tokens["layout_mm"].get("panel_label_dx_mm", -0.8))
    dy_mm = float(tokens["layout_mm"].get("panel_label_dy_mm", 2.0))

    for p in spec["panels"]:
        pid = str(p["id"])
        if p.get("show_label", True) is False:
            continue
        custom_lbl = p.get("label")
        lbl_text = str(custom_lbl) if custom_lbl is not None else format_panel_label(pid, label_style)
        if not lbl_text:
            continue
        slot = layout["slots"][pid]
        lx = max(2.0, slot["x_pt"] + dx_mm * MM_TO_PT)
        ly = max(2.0, slot["y_pt"] + (dy_mm - 2.5) * MM_TO_PT)
        layer_labels.append(make_panel_label(lbl_text, lx, ly, tokens, panel_id=pid))

    # Measure final axes alignment precision across columns and rows
    alignment_metrics: dict[str, Any] = {
        "align_axes_enabled": align_axes,
        "columns": {},
        "rows": {},
        "max_drift_pt": 0.0,
    }
    col_axes: dict[int, list[dict[str, float]]] = {}
    row_axes: dict[int, list[dict[str, float]]] = {}
    for wp in world_panels.values():
        ab = wp.get("axes_bbox_pt")
        if not ab:
            continue
        if wp["col_span"] == 1:
            col_axes.setdefault(wp["col"], []).append(ab)
        if wp["row_span"] == 1:
            row_axes.setdefault(wp["row"], []).append(ab)

    max_drift = 0.0
    for c, boxes in sorted(col_axes.items()):
        if len(boxes) >= 2:
            l_drift = max(b["x0"] for b in boxes) - min(b["x0"] for b in boxes)
            r_drift = max(b["x1"] for b in boxes) - min(b["x1"] for b in boxes)
            max_drift = max(max_drift, l_drift, r_drift)
            alignment_metrics["columns"][str(c)] = {
                "left_drift_pt": round(l_drift, 3),
                "right_drift_pt": round(r_drift, 3),
                "aligned_x0_pt": round(boxes[0]["x0"], 3),
                "aligned_x1_pt": round(boxes[0]["x1"], 3),
            }
    for r, boxes in sorted(row_axes.items()):
        if len(boxes) >= 2:
            t_drift = max(b["y0"] for b in boxes) - min(b["y0"] for b in boxes)
            b_drift = max(b["y1"] for b in boxes) - min(b["y1"] for b in boxes)
            max_drift = max(max_drift, t_drift, b_drift)
            alignment_metrics["rows"][str(r)] = {
                "top_drift_pt": round(t_drift, 3),
                "bottom_drift_pt": round(b_drift, 3),
                "aligned_y0_pt": round(boxes[0]["y0"], 3),
                "aligned_y1_pt": round(boxes[0]["y1"], 3),
            }
    alignment_metrics["max_drift_pt"] = round(max_drift, 3)

    # Optional visual alignment debug guides
    if debug_guides:
        layer_dbg = svg_el("g", {"id": "layer-debug-guides", "opacity": "0.75"})
        for c_info in alignment_metrics["columns"].values():
            for xk in ("aligned_x0_pt", "aligned_x1_pt"):
                x = c_info[xk]
                layer_dbg.append(
                    svg_el(
                        "line",
                        {
                            "x1": f"{x:.2f}",
                            "y1": "0",
                            "x2": f"{x:.2f}",
                            "y2": f"{h_pt:.2f}",
                            "stroke": "#00BCD4",
                            "stroke-width": "0.4",
                            "stroke-dasharray": "2,2",
                        },
                    )
                )
        for r_info in alignment_metrics["rows"].values():
            for yk in ("aligned_y0_pt", "aligned_y1_pt"):
                y = r_info[yk]
                layer_dbg.append(
                    svg_el(
                        "line",
                        {
                            "x1": "0",
                            "y1": f"{y:.2f}",
                            "x2": f"{w_pt:.2f}",
                            "y2": f"{y:.2f}",
                            "stroke": "#E91E63",
                            "stroke-width": "0.4",
                            "stroke-dasharray": "2,2",
                        },
                    )
                )
        master.append(layer_dbg)

    out_p = Path(out_svg_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_bytes(etree.tostring(master, xml_declaration=True, encoding="utf-8", pretty_print=True))

    report = {
        "spec": str(spec_p),
        "output_svg": str(out_p),
        "journal": tokens["name"],
        "palette": tokens["palette"]["name"],
        "canvas_mm": {"width": w_mm, "height": h_mm},
        "canvas_pt": {"width": w_pt, "height": h_pt},
        "panels": world_panels,
        "alignment": alignment_metrics,
    }
    report_path = out_p.with_suffix(".compose_report.json")
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
