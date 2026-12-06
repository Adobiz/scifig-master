"""Journal compliance hard linter for composed scientific SVGs (modeled on ppt-master quality gate)."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from lxml import etree

from .primitives import XLINK_NS, estimate_text_width_pt
from .tokens import PT_TO_MM, evaluate_palette_cvd, load_tokens

URL_REF_RE = re.compile(r"url\(#([^)\s'\"]+)\)")
TRANSFORM_OP_RE = re.compile(r"([a-zA-Z]+)\s*\(([^)]*)\)")
FONT_SHORTHAND_SIZE_RE = re.compile(r"(?:^|\s)(\d+(?:\.\d+)?)(px|pt)?(?:\s|/|$)")
NUM_UNIT_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(mm|cm|in|pt|px|%)?\s*$")


# ---------------------------------------------------------------------------
# 2D Affine Transform Helpers (a, b, c, d, e, f)
# ---------------------------------------------------------------------------

def _mat_mul(m1: tuple[float, ...], m2: tuple[float, ...]) -> tuple[float, ...]:
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def _parse_transform(tstr: str | None) -> tuple[float, ...]:
    m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    if not tstr:
        return m
    for op, args_s in TRANSFORM_OP_RE.findall(tstr):
        nums = [float(x) for x in re.split(r"[\s,]+", args_s.strip()) if x]
        op = op.lower()
        cur = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        if op == "translate" and len(nums) >= 1:
            tx = nums[0]
            ty = nums[1] if len(nums) >= 2 else 0.0
            cur = (1.0, 0.0, 0.0, 1.0, tx, ty)
        elif op == "scale" and len(nums) >= 1:
            sx = nums[0]
            sy = nums[1] if len(nums) >= 2 else sx
            cur = (sx, 0.0, 0.0, sy, 0.0, 0.0)
        elif op == "rotate" and len(nums) >= 1:
            rad = math.radians(nums[0])
            ca, sa = math.cos(rad), math.sin(rad)
            if len(nums) == 3:
                cx, cy = nums[1], nums[2]
                cur = _mat_mul(
                    (1.0, 0.0, 0.0, 1.0, cx, cy),
                    _mat_mul((ca, sa, -sa, ca, 0.0, 0.0), (1.0, 0.0, 0.0, 1.0, -cx, -cy)),
                )
            else:
                cur = (ca, sa, -sa, ca, 0.0, 0.0)
        elif op == "matrix" and len(nums) == 6:
            cur = tuple(nums)  # type: ignore[assignment]
        m = _mat_mul(m, cur)
    return m


def _mat_scale(m: tuple[float, ...]) -> float:
    a, b, c, d, _, _ = m
    sx = math.hypot(a, b)
    sy = math.hypot(c, d)
    return (sx + sy) / 2.0


def _apply_pt(m: tuple[float, ...], x: float, y: float) -> tuple[float, float]:
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


def _parse_style(style_str: str | None) -> dict[str, str]:
    out: dict[str, str] = {}
    if not style_str:
        return out
    for part in style_str.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def _parse_length_to_pt(val: str | None) -> float | None:
    if not val:
        return None
    m = NUM_UNIT_RE.match(val)
    if not m:
        return None
    num = float(m.group(1))
    unit = (m.group(2) or "pt").lower()
    if unit == "mm":
        return num * 72.0 / 25.4
    if unit == "cm":
        return num * 72.0 / 2.54
    if unit == "in":
        return num * 72.0
    if unit == "pt":
        return num
    if unit == "px":
        # Inside matplotlib / pt-viewBox SVGs, px equals 1 user unit = 1 pt
        return num
    return None


def _extract_font_size_pt(el: etree._Element, style: dict[str, str]) -> float | None:
    raw = style.get("font-size") or el.get("font-size")
    if raw:
        return _parse_length_to_pt(raw)
    shorthand = style.get("font")
    if shorthand:
        m = FONT_SHORTHAND_SIZE_RE.search(shorthand)
        if m:
            return float(m.group(1))
    return None


def _extract_stroke(el: etree._Element, style: dict[str, str]) -> tuple[str | None, float | None]:
    stroke = style.get("stroke") or el.get("stroke")
    sw_raw = style.get("stroke-width") or el.get("stroke-width")
    sw = _parse_length_to_pt(sw_raw) if sw_raw else None
    return stroke, sw


def lint_svg(
    svg_path: str | Path,
    *,
    journal: str | None = None,
    palette: str | None = None,
    compose_report_path: str | Path | None = None,
    palette_colors_count: int = 4,
) -> dict[str, Any]:
    """Run hard publication compliance checks on a composed scientific SVG."""
    svg_p = Path(svg_path)
    parser = etree.XMLParser(remove_comments=True, huge_tree=True)
    tree = etree.parse(str(svg_p), parser)
    root = tree.getroot()

    j_name = journal or root.get("data-scifig-journal") or "nature"
    p_name = palette or root.get("data-scifig-palette")
    tokens = load_tokens(journal=j_name, palette=p_name)

    dims = tokens["dimensions_mm"]
    typo = tokens["typography"]
    strokes_cfg = tokens["strokes_pt"]

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    checks: dict[str, Any] = {}

    # 1. Canvas physical dimensions
    vb_parts = [float(v) for v in re.split(r"[\s,]+", (root.get("viewBox") or "").strip()) if v]
    if len(vb_parts) != 4:
        errors.append({"rule": "canvas_viewbox", "message": "Root <svg> is missing a valid viewBox."})
        w_pt, h_pt = 0.0, 0.0
    else:
        _, _, w_pt, h_pt = vb_parts

    w_mm_attr = _parse_length_to_pt(root.get("width"))
    h_mm_attr = _parse_length_to_pt(root.get("height"))
    w_mm = (w_mm_attr * PT_TO_MM) if w_mm_attr else (w_pt * PT_TO_MM)
    h_mm = (h_mm_attr * PT_TO_MM) if h_mm_attr else (h_pt * PT_TO_MM)

    allowed_widths = [dims["single"], dims["one_half"], dims["double"]]
    tol = float(dims.get("tolerance_mm", 0.8))
    matches_col = any(abs(w_mm - aw) <= tol for aw in allowed_widths)
    if not matches_col:
        warnings.append(
            {
                "rule": "canvas_width",
                "message": f"Canvas width {w_mm:.2f} mm does not match {j_name} presets ({allowed_widths} mm ± {tol}).",
            }
        )
    if h_mm > float(dims["max_height"]) + tol:
        errors.append(
            {
                "rule": "canvas_height",
                "message": f"Canvas height {h_mm:.2f} mm exceeds {j_name} max height {dims['max_height']} mm.",
            }
        )
    checks["canvas_mm"] = {"width": round(w_mm, 2), "height": round(h_mm, 2), "matches_preset_width": matches_col}

    # 2. Unique IDs & valid url(#...) / href references
    id_counts: dict[str, int] = {}
    url_refs: set[str] = set()
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        eid = el.get("id")
        if eid:
            id_counts[eid] = id_counts.get(eid, 0) + 1
        for k, v in el.attrib.items():
            for m in URL_REF_RE.findall(v):
                url_refs.add(m)
            if k in ("href", f"{{{XLINK_NS}}}href") and v.startswith("#"):
                url_refs.add(v[1:])

    dup_ids = sorted(k for k, cnt in id_counts.items() if cnt > 1)
    missing_refs = sorted(ref for ref in url_refs if ref not in id_counts)
    if dup_ids:
        errors.append(
            {
                "rule": "unique_ids",
                "message": f"Duplicate SVG IDs detected ({len(dup_ids)}): {dup_ids[:5]}",
            }
        )
    if missing_refs:
        errors.append(
            {
                "rule": "valid_url_refs",
                "message": f"Broken internal SVG references ({len(missing_refs)}): {missing_refs[:5]}",
            }
        )
    checks["ids"] = {"total": len(id_counts), "duplicates": len(dup_ids), "broken_refs": len(missing_refs)}

    # 3. Traverse tree with CTM for font sizes, stroke widths, editable text, and canvas overflow
    min_font_allowed = float(typo["min_font_pt"])
    max_font_allowed = float(typo["max_font_pt"])
    min_stroke_allowed = float(strokes_cfg["min_stroke_pt"])

    font_sizes: list[float] = []
    font_violations: list[dict[str, Any]] = []
    stroke_violations: list[dict[str, Any]] = []
    overflow_violations: list[dict[str, Any]] = []
    text_count = 0

    def _walk(
        el: etree._Element,
        ctm: tuple[float, ...],
        in_defs: bool,
        in_debug: bool,
        inherited_font: float | None,
    ) -> None:
        nonlocal text_count
        if not isinstance(el.tag, str):
            return
        local = etree.QName(el).localname
        if local in ("defs", "clipPath", "mask", "marker", "pattern", "metadata"):
            in_defs = True
        if el.get("id") == "layer-debug-guides":
            in_debug = True

        style = _parse_style(el.get("style"))
        if style.get("display") == "none" or el.get("display") == "none":
            return

        cur_ctm = _mat_mul(ctm, _parse_transform(el.get("transform")))
        scale = _mat_scale(cur_ctm)
        fs_here = _extract_font_size_pt(el, style)
        cur_font = fs_here if fs_here is not None else inherited_font

        if not in_defs and not in_debug:
            # Check text elements
            if local == "text":
                txt_content = "".join(el.itertext()).strip()
                if txt_content:
                    text_count += 1
                    if cur_font is not None:
                        eff_fs = cur_font * scale
                        font_sizes.append(eff_fs)
                        if eff_fs < min_font_allowed - 0.05:
                            font_violations.append(
                                {
                                    "text": txt_content[:30],
                                    "effective_pt": round(eff_fs, 2),
                                    "min_pt": min_font_allowed,
                                }
                            )
                        elif eff_fs > max_font_allowed + 0.5:
                            warnings.append(
                                {
                                    "rule": "max_font_size",
                                    "message": f"Large text '{txt_content[:20]}' ({eff_fs:.1f}pt > {max_font_allowed}pt).",
                                }
                            )

                    # Estimate anchor bounds (conservative check on text origin inside canvas)
                    tx_raw = _parse_length_to_pt(el.get("x")) or 0.0
                    ty_raw = _parse_length_to_pt(el.get("y")) or 0.0
                    wx, wy = _apply_pt(cur_ctm, tx_raw, ty_raw)
                    tol_pt = 2.0
                    if w_pt > 0 and (wx < -tol_pt or wx > w_pt + tol_pt or wy < -tol_pt or wy > h_pt + tol_pt):
                        overflow_violations.append(
                            {
                                "kind": "text",
                                "text": txt_content[:24],
                                "pos_pt": [round(wx, 1), round(wy, 1)],
                            }
                        )

            # Check visible stroke widths on geometric shapes
            if local in ("path", "line", "rect", "polyline", "polygon", "circle", "ellipse"):
                stroke, sw = _extract_stroke(el, style)
                if stroke and stroke.lower() != "none" and sw is not None and sw > 0:
                    eff_sw = sw * scale
                    if eff_sw < min_stroke_allowed - 0.02:
                        stroke_violations.append(
                            {
                                "tag": local,
                                "id": el.get("id", ""),
                                "effective_pt": round(eff_sw, 3),
                                "min_pt": min_stroke_allowed,
                            }
                        )

            # Check image / rect bounds if explicitly positioned
            if local == "image" and w_pt > 0:
                ix = _parse_length_to_pt(el.get("x")) or 0.0
                iy = _parse_length_to_pt(el.get("y")) or 0.0
                iw = _parse_length_to_pt(el.get("width")) or 0.0
                ih = _parse_length_to_pt(el.get("height")) or 0.0
                x0, y0 = _apply_pt(cur_ctm, ix, iy)
                x1, y1 = _apply_pt(cur_ctm, ix + iw, iy + ih)
                if min(x0, x1) < -1.0 or max(x0, x1) > w_pt + 1.0 or min(y0, y1) < -1.0 or max(y0, y1) > h_pt + 1.0:
                    overflow_violations.append(
                        {"kind": "image", "id": el.get("id", ""), "bbox": [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)]}
                    )

        for child in el:
            _walk(child, cur_ctm, in_defs, in_debug, cur_font)

    _walk(root, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), False, False, None)

    if font_violations:
        errors.append(
            {
                "rule": "min_font_size",
                "message": f"{len(font_violations)} text element(s) below {j_name} minimum {min_font_allowed}pt (smallest: {min(v['effective_pt'] for v in font_violations)}pt).",
                "samples": font_violations[:5],
            }
        )
    if stroke_violations:
        errors.append(
            {
                "rule": "min_stroke_width",
                "message": f"{len(stroke_violations)} stroke(s) below {min_stroke_allowed}pt (thinnest: {min(v['effective_pt'] for v in stroke_violations)}pt).",
                "samples": stroke_violations[:5],
            }
        )
    if overflow_violations:
        errors.append(
            {
                "rule": "canvas_bounds",
                "message": f"{len(overflow_violations)} element(s) extend outside canvas [0..{w_pt:.1f} x 0..{h_pt:.1f} pt].",
                "samples": overflow_violations[:5],
            }
        )
    if text_count == 0:
        warnings.append(
            {
                "rule": "editable_text",
                "message": "No editable <text> nodes found; check that svg.fonttype='none' was applied.",
            }
        )

    checks["typography"] = {
        "text_elements": text_count,
        "min_pt": round(min(font_sizes), 2) if font_sizes else None,
        "max_pt": round(max(font_sizes), 2) if font_sizes else None,
        "allowed_min_pt": min_font_allowed,
    }
    checks["strokes"] = {"violations": len(stroke_violations), "allowed_min_pt": min_stroke_allowed}
    checks["overflow"] = {"violations": len(overflow_violations)}

    # 4. Axes alignment check (from compose_report.json)
    rep_path = Path(compose_report_path) if compose_report_path else svg_p.with_suffix(".compose_report.json")
    if rep_path.exists():
        comp_rep = json.loads(rep_path.read_text(encoding="utf-8"))
        align_info = comp_rep.get("alignment", {})
        max_drift = float(align_info.get("max_drift_pt", 0.0))
        checks["axes_alignment"] = align_info
        if align_info.get("align_axes_enabled", True) and max_drift > 1.0:
            warnings.append(
                {
                    "rule": "axes_alignment",
                    "message": f"Cross-panel axes alignment drift is {max_drift:.2f}pt (target <= 0.5pt). Re-run 2-pass sync.",
                }
            )

    # 5. Colorblind (CVD) palette safety check
    cvd_min = float(tokens["export"].get("cvd_min_distance", 18.0))
    cvd = evaluate_palette_cvd(
        tokens["palette"]["colors"],
        min_distance=cvd_min,
        max_colors_checked=palette_colors_count,
    )
    checks["cvd_palette"] = cvd
    if not cvd["passed"]:
        warnings.append(
            {
                "rule": "cvd_palette_safety",
                "message": f"Palette '{tokens['palette']['name']}' has CVD deltaE={cvd['min_delta_e']} < {cvd_min} for first {palette_colors_count} colors. Consider 'okabe_ito' or 'tol_muted'.",
                "issues": cvd["issues"][:3],
            }
        )

    status = "FAIL" if errors else ("WARN" if warnings else "PASS")
    report = {
        "svg": str(svg_p),
        "journal": j_name,
        "palette": tokens["palette"]["name"],
        "status": status,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
    }
    lint_path = svg_p.with_suffix(".lint_report.json")
    lint_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
