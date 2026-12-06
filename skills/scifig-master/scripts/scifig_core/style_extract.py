"""Extract style statistics (palette, ink, whitespace, strokes, typography) from reference figures.

Compliance boundary:
- Extracts ONLY aggregate statistical style parameters (colors, whitespace, stroke & font quantiles).
- NEVER copies, traces, or exports graphical primitives from reference figures.
- Produces a human-reviewable candidate preset (`candidate_style.json` + `style_review.md` + `palette_swatch.svg`).
"""

from __future__ import annotations

import copy
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from lxml import etree
from PIL import Image
from scipy.ndimage import binary_erosion

from .fig_linter import _extract_font_size_pt, _extract_stroke, _parse_style
from .primitives import SVG_NS, svg_el
from .tokens import (
    evaluate_palette_cvd,
    hex_to_rgb01,
    lab_distance,
    load_tokens,
    rgb_to_lab,
    simulate_cvd_rgb,
)

RASTER_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp"}
VECTOR_EXTS = {".svg"}
HEX_COLOR_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


def rgb01_to_hex(rgb: tuple[float, float, float] | np.ndarray) -> str:
    r = max(0, min(255, int(round(float(rgb[0]) * 255.0))))
    g = max(0, min(255, int(round(float(rgb[1]) * 255.0))))
    b = max(0, min(255, int(round(float(rgb[2]) * 255.0))))
    return f"#{r:02X}{g:02X}{b:02X}"


def _rgb_array_to_lab(rgb01: np.ndarray) -> np.ndarray:
    """Vectorized sRGB [0..1] (N, 3) -> CIE Lab (N, 3) under D65."""
    lin = np.where(rgb01 <= 0.04045, rgb01 / 12.92, ((rgb01 + 0.055) / 1.055) ** 2.4)
    x = (lin[:, 0] * 0.4124564 + lin[:, 1] * 0.3575761 + lin[:, 2] * 0.1804375) / 0.95047
    y = (lin[:, 0] * 0.2126729 + lin[:, 1] * 0.7151522 + lin[:, 2] * 0.0721750) / 1.00000
    z = (lin[:, 0] * 0.0193339 + lin[:, 1] * 0.1191920 + lin[:, 2] * 0.9503041) / 1.08883

    def f(t: np.ndarray) -> np.ndarray:
        return np.where(t > 0.008856, np.cbrt(np.maximum(t, 0.0)), 7.787 * t + 16.0 / 116.0)

    fx, fy, fz = f(x), f(y), f(z)
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b = 200.0 * (fy - fz)
    return np.stack([L, a, b], axis=-1)


def _lab_to_rgb01(lab: np.ndarray) -> np.ndarray:
    """Vectorized CIE Lab (N, 3) -> sRGB [0..1] (N, 3)."""
    fy = (lab[:, 0] + 16.0) / 116.0
    fx = lab[:, 1] / 500.0 + fy
    fz = fy - lab[:, 2] / 200.0

    def finv(t: np.ndarray) -> np.ndarray:
        return np.where(t > 0.2068966, t**3, (t - 16.0 / 116.0) / 7.787)

    x = finv(fx) * 0.95047
    y = finv(fy) * 1.00000
    z = finv(fz) * 1.08883

    r_lin = x * 3.2404542 + y * -1.5371385 + z * -0.4985314
    g_lin = x * -0.9692660 + y * 1.8760108 + z * 0.0415560
    b_lin = x * 0.0556434 + y * -0.2040259 + z * 1.0572252
    lin = np.clip(np.stack([r_lin, g_lin, b_lin], axis=-1), 0.0, 1.0)
    return np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * (lin ** (1.0 / 2.4)) - 0.055)


def _kmeans_lab(
    labs: np.ndarray,
    k: int,
    *,
    weights: np.ndarray | None = None,
    max_iter: int = 25,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic weighted K-Means++ in CIE Lab space (zero sklearn dependency)."""
    n = len(labs)
    if n == 0:
        return np.zeros((0, 3)), np.zeros((0,))
    k = min(k, n)
    w = np.ones(n, dtype=np.float64) if weights is None else np.asarray(weights, dtype=np.float64)
    rng = np.random.default_rng(seed)

    # K-Means++ deterministic initialization
    centers = np.empty((k, 3), dtype=np.float64)
    first_idx = int(np.argmax(w))
    centers[0] = labs[first_idx]
    min_d2 = np.sum((labs - centers[0]) ** 2, axis=1)
    for ci in range(1, k):
        probs = min_d2 * w
        total = float(np.sum(probs))
        if total <= 1e-12:
            centers[ci] = labs[int(rng.integers(0, n))]
        else:
            probs /= total
            centers[ci] = labs[int(rng.choice(n, p=probs))]
        d2 = np.sum((labs - centers[ci]) ** 2, axis=1)
        min_d2 = np.minimum(min_d2, d2)

    labels = np.zeros(n, dtype=np.int32)
    for _ in range(max_iter):
        # Assign each point to closest center
        dists = np.sum((labs[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        new_labels = np.argmin(dists, axis=1)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for ci in range(k):
            mask = labels == ci
            if np.any(mask):
                cw = w[mask]
                centers[ci] = np.average(labs[mask], axis=0, weights=cw)

    cluster_weights = np.array([float(np.sum(w[labels == ci])) for ci in range(k)], dtype=np.float64)
    order = np.argsort(-cluster_weights)
    return centers[order], cluster_weights[order]


def _merge_and_order_palette(
    lab_centers: np.ndarray,
    weights: np.ndarray,
    *,
    max_colors: int = 8,
    merge_delta_e: float = 14.0,
) -> list[str]:
    """Merge near-duplicate Lab clusters and order colors for strong CVD separability."""
    if len(lab_centers) == 0:
        return []

    kept_labs: list[np.ndarray] = []
    kept_w: list[float] = []
    for lab, wt in zip(lab_centers, weights):
        if wt <= 0:
            continue
        merged = False
        for i, kl in enumerate(kept_labs):
            if float(np.linalg.norm(lab - kl)) < merge_delta_e:
                tot = kept_w[i] + float(wt)
                kept_labs[i] = (kl * kept_w[i] + lab * float(wt)) / tot
                kept_w[i] = tot
                merged = True
                break
        if not merged:
            kept_labs.append(lab.copy())
            kept_w.append(float(wt))

    if not kept_labs:
        return []

    rgbs = _lab_to_rgb01(np.array(kept_labs))
    hexes = [rgb01_to_hex(r) for r in rgbs]

    # Greedy CVD-aware ordering: anchor on highest-weight dominant color, then maximize worst-case CVD separation
    if len(hexes) <= 2:
        return hexes[:max_colors]

    deut_labs = [rgb_to_lab(simulate_cvd_rgb(hex_to_rgb01(h), "deuteranopia")) for h in hexes]
    prot_labs = [rgb_to_lab(simulate_cvd_rgb(hex_to_rgb01(h), "protanopia")) for h in hexes]
    norm_labs = [rgb_to_lab(hex_to_rgb01(h)) for h in hexes]

    chosen_idx = [0]
    remaining = list(range(1, len(hexes)))
    while remaining and len(chosen_idx) < max_colors:
        best_i = remaining[0]
        best_score = -1.0
        for cand in remaining:
            min_cvd = min(
                min(
                    lab_distance(deut_labs[cand], deut_labs[sel]),
                    lab_distance(prot_labs[cand], prot_labs[sel]),
                )
                for sel in chosen_idx
            )
            min_norm = min(lab_distance(norm_labs[cand], norm_labs[sel]) for sel in chosen_idx)
            # Combine CVD separation (primary) with normal separation and modest frequency bonus
            freq_bonus = 3.0 * (kept_w[cand] / max(kept_w))
            score = min_cvd * 0.75 + min_norm * 0.25 + freq_bonus
            if score > best_score:
                best_score = score
                best_i = cand
        chosen_idx.append(best_i)
        remaining.remove(best_i)

    return [hexes[i] for i in chosen_idx]


def extract_from_raster(
    image_path: Path,
    *,
    assumed_width_mm: float = 183.0,
    max_dim: int = 900,
    n_colors: int = 8,
) -> dict[str, Any]:
    """Extract style statistics (colors, whitespace, margins, line width) from a raster figure."""
    with Image.open(image_path) as raw:
        w0, h0 = raw.size
        img = raw.convert("RGB")
        scale = min(1.0, max_dim / float(max(w0, h0)))
        if scale < 1.0:
            img = img.resize((max(1, int(w0 * scale)), max(1, int(h0 * scale))), Image.Resampling.BILINEAR)
        arr = np.asarray(img, dtype=np.float32) / 255.0

    h, w, _ = arr.shape
    flat_rgb = arr.reshape(-1, 3)
    flat_lab = _rgb_array_to_lab(flat_rgb)
    lab_img = flat_lab.reshape(h, w, 3)

    # Background color from outer 2px border median
    border = np.concatenate(
        [arr[:2, :, :].reshape(-1, 3), arr[-2:, :, :].reshape(-1, 3), arr[:, :2, :].reshape(-1, 3), arr[:, -2:, :].reshape(-1, 3)],
        axis=0,
    )
    bg_rgb = np.median(border, axis=0)
    bg_lab = _rgb_array_to_lab(bg_rgb[None, :])[0]
    bg_hex = rgb01_to_hex(bg_rgb)

    dist_bg = np.linalg.norm(lab_img - bg_lab[None, None, :], axis=-1)
    is_bg = dist_bg < 6.0
    whitespace_ratio = float(np.mean(is_bg))

    # Outer whitespace margins
    non_bg = ~is_bg
    if np.any(non_bg):
        ys, xs = np.where(non_bg)
        margins_frac = {
            "top": round(float(ys.min()) / h, 4),
            "bottom": round(float(h - 1 - ys.max()) / h, 4),
            "left": round(float(xs.min()) / w, 4),
            "right": round(float(w - 1 - xs.max()) / w, 4),
        }
    else:
        margins_frac = {"top": 0.0, "bottom": 0.0, "left": 0.0, "right": 0.0}

    # Chroma & lightness separation
    L = lab_img[:, :, 0]
    chroma = np.hypot(lab_img[:, :, 1], lab_img[:, :, 2])

    # Ink color (dark achromatic strokes & text)
    ink_mask = (L < 38.0) & (chroma < 12.0) & non_bg
    if np.sum(ink_mask) >= 10:
        ink_rgb = np.median(arr[ink_mask], axis=0)
        ink_hex = rgb01_to_hex(ink_rgb)
    else:
        ink_hex = "#1A1A1A"

    # Estimate typical dark axis line width via thin horizontal/vertical dark runs
    # (runs of length 1..8 px flanked by background)
    dark_bin = (L < 45.0) & (chroma < 15.0)
    run_widths: list[int] = []
    # Sample every 4th column for vertical thickness of horizontal lines (axes spines, ticks)
    for x in range(0, w, max(1, w // 120)):
        col = dark_bin[:, x]
        diffs = np.diff(np.concatenate([[0], col.astype(np.int8), [0]]))
        starts = np.where(diffs == 1)[0]
        ends = np.where(diffs == -1)[0]
        lengths = ends - starts
        for ln in lengths:
            if 1 <= ln <= 6:
                run_widths.append(int(ln))
    if run_widths:
        est_px = float(np.percentile(run_widths, 45))
        pt_per_px = (assumed_width_mm * 72.0 / 25.4) / float(w)
        est_axis_pt = round(max(0.35, min(1.5, est_px * pt_per_px)), 2)
    else:
        est_axis_pt = None

    # Chromatic data colors (erode chromatic mask by 1px to remove anti-aliased edge transitions!)
    chroma_mask = (chroma >= 16.0) & (L >= 16.0) & (L <= 89.0) & non_bg
    eroded = binary_erosion(chroma_mask, iterations=1)
    use_mask = eroded if int(np.sum(eroded)) >= 120 else chroma_mask

    chroma_labs = lab_img[use_mask]
    if len(chroma_labs) > 15000:
        rng = np.random.default_rng(42)
        idx = rng.choice(len(chroma_labs), size=15000, replace=False)
        chroma_labs = chroma_labs[idx]

    if len(chroma_labs) >= 10:
        centers, weights = _kmeans_lab(chroma_labs, k=min(n_colors + 3, 12))
        palette = _merge_and_order_palette(centers, weights, max_colors=n_colors)
        cluster_records = [
            {"lab": [round(float(v), 2) for v in c], "weight": round(float(wt / np.sum(weights)), 4)}
            for c, wt in zip(centers, weights)
            if wt > 0
        ]
    else:
        palette = []
        cluster_records = []

    return {
        "file": str(image_path),
        "mode": "raster",
        "size_px": [w0, h0],
        "aspect_ratio": round(w0 / float(h0), 3),
        "background_hex": bg_hex,
        "ink_hex": ink_hex,
        "whitespace_ratio": round(whitespace_ratio, 4),
        "margins_frac": margins_frac,
        "estimated_axis_stroke_pt": est_axis_pt,
        "font_sizes_pt": [],
        "font_families": [],
        "palette": palette,
        "lab_clusters": cluster_records,
    }


def extract_from_svg(svg_path: Path, *, n_colors: int = 8) -> dict[str, Any]:
    """Extract exact vector style statistics (colors, font sizes, families, stroke widths) from an SVG."""
    parser = etree.XMLParser(remove_comments=True, huge_tree=True)
    root = etree.parse(str(svg_path), parser).getroot()

    vb_str = root.get("viewBox") or ""
    vb_nums = [float(x) for x in re.split(r"[\s,]+", vb_str.strip()) if x]
    aspect = round(vb_nums[2] / vb_nums[3], 3) if len(vb_nums) == 4 and vb_nums[3] > 0 else 1.5

    font_sizes: list[float] = []
    font_families: Counter[str] = Counter()
    strokes: list[float] = []
    color_counts: Counter[str] = Counter()
    bg_hex = "#FFFFFF"
    ink_candidates: Counter[str] = Counter()

    in_defs_tags = {"defs", "clipPath", "mask", "marker", "pattern", "metadata"}

    def _walk(el: etree._Element, in_defs: bool) -> None:
        if not isinstance(el.tag, str):
            return
        local = etree.QName(el).localname
        if local in in_defs_tags:
            in_defs = True
        if not in_defs:
            style = _parse_style(el.get("style"))
            if local == "text" and "".join(el.itertext()).strip():
                fs = _extract_font_size_pt(el, style)
                if fs and 3.0 <= fs <= 36.0:
                    font_sizes.append(round(fs, 2))
                ff = style.get("font-family") or el.get("font-family")
                if not ff and style.get("font"):
                    # Grab trailing font family after px/pt token
                    parts = re.split(r"\d+(?:\.\d+)?(?:px|pt)\s+", style["font"], maxsplit=1)
                    if len(parts) == 2:
                        ff = parts[1]
                if ff:
                    primary = ff.split(",")[0].strip().strip("'\"")
                    if primary:
                        font_families[primary] += 1

            if local in ("path", "line", "rect", "polyline", "polygon", "circle", "ellipse"):
                stroke_c, sw = _extract_stroke(el, style)
                if stroke_c and stroke_c.lower() != "none" and sw and 0.1 <= sw <= 6.0:
                    strokes.append(round(sw, 2))
                for prop in ("fill", "stroke"):
                    val = style.get(prop) or el.get(prop)
                    if not val:
                        continue
                    m = HEX_COLOR_RE.search(val)
                    if m:
                        raw = m.group(1)
                        if len(raw) == 3:
                            raw = "".join(c * 2 for c in raw)
                        hx = f"#{raw.upper()}"
                        rgb = hex_to_rgb01(hx)
                        L, a, b = rgb_to_lab(rgb)
                        c_star = math.hypot(a, b)
                        if L > 95.0 and c_star < 5.0:
                            continue
                        if L < 38.0 and c_star < 12.0:
                            ink_candidates[hx] += 1
                        elif c_star >= 15.0 and 15.0 <= L <= 90.0:
                            color_counts[hx] += 1

        for ch in el:
            _walk(ch, in_defs)

    _walk(root, False)

    ink_hex = ink_candidates.most_common(1)[0][0] if ink_candidates else "#1A1A1A"

    # Cluster chromatic vector colors in Lab
    lab_list: list[np.ndarray] = []
    wt_list: list[float] = []
    for hx, cnt in color_counts.items():
        lab_list.append(np.array(rgb_to_lab(hex_to_rgb01(hx)), dtype=np.float64))
        wt_list.append(float(cnt))

    if lab_list:
        labs_arr = np.array(lab_list)
        w_arr = np.array(wt_list)
        palette = _merge_and_order_palette(labs_arr, w_arr, max_colors=n_colors, merge_delta_e=12.0)
        tot = float(np.sum(w_arr))
        cluster_records = [
            {"lab": [round(float(v), 2) for v in c], "weight": round(float(wt / tot), 4)}
            for c, wt in zip(labs_arr, w_arr)
        ]
    else:
        palette = []
        cluster_records = []

    stroke_summary = {}
    if strokes:
        s_arr = np.array(strokes)
        stroke_summary = {
            "p25": round(float(np.percentile(s_arr, 25)), 2),
            "median": round(float(np.percentile(s_arr, 50)), 2),
            "p75": round(float(np.percentile(s_arr, 75)), 2),
        }

    return {
        "file": str(svg_path),
        "mode": "vector_svg",
        "aspect_ratio": aspect,
        "background_hex": bg_hex,
        "ink_hex": ink_hex,
        "whitespace_ratio": None,
        "margins_frac": None,
        "estimated_axis_stroke_pt": stroke_summary.get("p25"),
        "stroke_quantiles_pt": stroke_summary,
        "font_sizes_pt": sorted(set(font_sizes)),
        "font_families": [k for k, _ in font_families.most_common(4)],
        "palette": palette,
        "lab_clusters": cluster_records,
    }


def _render_palette_swatch_svg(
    palette: list[str],
    out_svg: Path,
    preset_name: str,
    cvd_info: dict[str, Any],
) -> None:
    """Render a visual swatch comparison card: Normal / Deuteranopia / Protanopia."""
    n = max(1, len(palette))
    cell_w = 56.0
    pad_x = 84.0
    row_h = 36.0
    w = pad_x + n * cell_w + 16.0
    h = 46.0 + 3 * row_h + 24.0

    root = etree.Element(
        f"{{{SVG_NS}}}svg",
        nsmap={None: SVG_NS},
        attrib={"width": f"{w:.1f}pt", "height": f"{h:.1f}pt", "viewBox": f"0 0 {w:.1f} {h:.1f}"},
    )
    root.append(svg_el("rect", {"x": "0", "y": "0", "width": f"{w:.1f}", "height": f"{h:.1f}", "fill": "#FFFFFF"}))
    root.append(
        svg_el(
            "text",
            {
                "x": "12",
                "y": "20",
                "font-family": "Helvetica, Arial, sans-serif",
                "font-size": "10",
                "font-weight": "bold",
                "fill": "#1A1A1A",
            },
            text=f"Candidate Palette Review: {preset_name}  (CVD min ΔE = {cvd_info['min_delta_e']})",
        )
    )

    rows = [("Normal", None), ("Deuteranopia", "deuteranopia"), ("Protanopia", "protanopia")]
    for r_idx, (r_label, cvd_kind) in enumerate(rows):
        y = 36.0 + r_idx * row_h
        root.append(
            svg_el(
                "text",
                {
                    "x": "12",
                    "y": f"{y + 14:.1f}",
                    "font-family": "Helvetica, Arial, sans-serif",
                    "font-size": "8",
                    "fill": "#333333",
                },
                text=r_label,
            )
        )
        for c_idx, hx in enumerate(palette):
            x = pad_x + c_idx * cell_w
            rgb = hex_to_rgb01(hx)
            shown = hx if cvd_kind is None else rgb01_to_hex(simulate_cvd_rgb(rgb, cvd_kind))
            root.append(
                svg_el(
                    "rect",
                    {
                        "x": f"{x:.1f}",
                        "y": f"{y:.1f}",
                        "width": f"{cell_w - 6:.1f}",
                        "height": "18",
                        "rx": "2",
                        "fill": shown,
                        "stroke": "#CCCCCC",
                        "stroke-width": "0.5",
                    },
                )
            )
            if r_idx == 0:
                root.append(
                    svg_el(
                        "text",
                        {
                            "x": f"{x + (cell_w - 6) / 2.0:.1f}",
                            "y": f"{y + 27:.1f}",
                            "font-family": "Menlo, monospace",
                            "font-size": "6.5",
                            "fill": "#444444",
                            "text-anchor": "middle",
                        },
                        text=hx,
                    )
                )

    status_txt = "CVD Check: PASS (safe for colorblind readers)" if cvd_info["passed"] else "CVD Check: WARN (consider adjusting colors)"
    root.append(
        svg_el(
            "text",
            {
                "x": "12",
                "y": f"{h - 8:.1f}",
                "font-family": "Helvetica, Arial, sans-serif",
                "font-size": "7.5",
                "fill": "#007A5A" if cvd_info["passed"] else "#C0392B",
            },
            text=status_txt,
        )
    )
    out_svg.write_bytes(etree.tostring(root, xml_declaration=True, encoding="utf-8", pretty_print=True))


def extract_style_corpus(
    inputs: list[Path],
    out_dir: Path,
    *,
    preset_name: str = "custom_extracted",
    base_journal: str = "nature",
    assumed_width_mm: float = 183.0,
    n_colors: int = 6,
) -> dict[str, Any]:
    """Aggregate style statistics across 1..N reference figures and build a human-reviewable candidate preset."""
    files: list[Path] = []
    for p in inputs:
        if p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in (RASTER_EXTS | VECTOR_EXTS):
                    files.append(child)
        elif p.is_file() and p.suffix.lower() in (RASTER_EXTS | VECTOR_EXTS):
            files.append(p)

    if not files:
        raise FileNotFoundError("No supported figure files (.png, .jpg, .tiff, .svg) found in input paths.")

    per_file: list[dict[str, Any]] = []
    pooled_labs: list[np.ndarray] = []
    pooled_w: list[float] = []
    whitespace_vals: list[float] = []
    axis_strokes: list[float] = []
    data_strokes: list[float] = []
    all_fonts: list[float] = []
    font_family_votes: Counter[str] = Counter()
    ink_votes: Counter[str] = Counter()

    for f in files:
        ext = f.suffix.lower()
        if ext in VECTOR_EXTS:
            info = extract_from_svg(f, n_colors=n_colors)
            if info.get("stroke_quantiles_pt"):
                if "p25" in info["stroke_quantiles_pt"]:
                    axis_strokes.append(float(info["stroke_quantiles_pt"]["p25"]))
                if "p75" in info["stroke_quantiles_pt"]:
                    data_strokes.append(float(info["stroke_quantiles_pt"]["p75"]))
        else:
            info = extract_from_raster(f, assumed_width_mm=assumed_width_mm, n_colors=n_colors)
            if info.get("estimated_axis_stroke_pt"):
                axis_strokes.append(float(info["estimated_axis_stroke_pt"]))

        per_file.append(info)
        if info.get("whitespace_ratio") is not None:
            whitespace_vals.append(float(info["whitespace_ratio"]))
        if info.get("ink_hex"):
            ink_votes[info["ink_hex"]] += 1
        all_fonts.extend(info.get("font_sizes_pt", []))
        for ff in info.get("font_families", []):
            font_family_votes[ff] += 1

        # Equal weight per figure so no single large figure dominates a 30-figure corpus
        for rec in info.get("lab_clusters", []):
            pooled_labs.append(np.array(rec["lab"], dtype=np.float64))
            pooled_w.append(float(rec["weight"]))

    base = load_tokens(journal=base_journal)
    if pooled_labs:
        centers, weights = _kmeans_lab(
            np.array(pooled_labs),
            k=min(n_colors + 3, len(pooled_labs)),
            weights=np.array(pooled_w),
        )
        consensus_palette = _merge_and_order_palette(centers, weights, max_colors=n_colors)
    else:
        consensus_palette = list(base["palette"]["colors"][:n_colors])

    # Build candidate preset inheriting safe journal guardrails from base_journal
    candidate = copy.deepcopy(base)
    candidate.pop("palette", None)
    candidate["name"] = preset_name
    candidate["display_name"] = f"Extracted Candidate: {preset_name} (from {len(files)} figure(s))"
    candidate["description"] = (
        f"Statistically extracted candidate style preset from {len(files)} reference figure(s). "
        "Review typography, strokes, and palette before registering."
    )
    candidate["colors"]["default_palette"] = consensus_palette
    if ink_votes:
        candidate["colors"]["ink"] = ink_votes.most_common(1)[0][0]

    if axis_strokes:
        med_axis = round(float(np.median(axis_strokes)), 2)
        candidate["strokes_pt"]["axis"] = max(0.45, min(1.0, med_axis))
    if data_strokes:
        med_data = round(float(np.median(data_strokes)), 2)
        candidate["strokes_pt"]["data_line"] = max(0.85, min(1.8, med_data))

    if all_fonts:
        f_arr = np.array(all_fonts)
        tick_pt = max(float(candidate["typography"]["min_font_pt"]), round(float(np.percentile(f_arr, 25)), 1))
        label_pt = max(tick_pt, round(float(np.percentile(f_arr, 60)), 1))
        panel_pt = max(label_pt + 0.5, min(12.0, round(float(np.percentile(f_arr, 92)), 1)))
        candidate["typography"]["tick_label_pt"] = tick_pt
        candidate["typography"]["axis_label_pt"] = label_pt
        candidate["typography"]["title_pt"] = label_pt
        candidate["typography"]["panel_label_pt"] = panel_pt

    if font_family_votes:
        top_ff = font_family_votes.most_common(1)[0][0]
        is_serif = any(k in top_ff.lower() for k in ("times", "serif", "garamond", "palatino", "stix"))
        candidate["typography"]["font_family"] = "serif" if is_serif else "sans-serif"

    cvd_info = evaluate_palette_cvd(
        consensus_palette,
        min_distance=float(candidate["export"]["cvd_min_distance"]),
        max_colors_checked=min(4, len(consensus_palette)),
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    cand_path = out_dir / "candidate_style.json"
    cand_path.write_text(json.dumps(candidate, indent=2, ensure_ascii=False), encoding="utf-8")

    swatch_path = out_dir / "palette_swatch.svg"
    _render_palette_swatch_svg(consensus_palette, swatch_path, preset_name, cvd_info)

    summary = {
        "preset_name": preset_name,
        "base_journal": base_journal,
        "figures_analyzed": len(files),
        "vector_count": sum(1 for x in per_file if x["mode"] == "vector_svg"),
        "raster_count": sum(1 for x in per_file if x["mode"] == "raster"),
        "consensus_palette": consensus_palette,
        "cvd_audit": cvd_info,
        "whitespace_median": round(float(np.median(whitespace_vals)), 4) if whitespace_vals else None,
        "axis_stroke_pt": candidate["strokes_pt"]["axis"],
        "data_stroke_pt": candidate["strokes_pt"]["data_line"],
        "typography_pt": {
            "tick": candidate["typography"]["tick_label_pt"],
            "axis": candidate["typography"]["axis_label_pt"],
            "panel": candidate["typography"]["panel_label_pt"],
            "family": candidate["typography"]["font_family"],
        },
        "outputs": {
            "candidate_style_json": str(cand_path),
            "palette_swatch_svg": str(swatch_path),
        },
        "per_file": per_file,
    }
    report_path = out_dir / "extraction_report.json"
    report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    review_md = out_dir / "style_review.md"
    review_md.write_text(
        f"# Style Token Extraction Review: `{preset_name}`\n\n"
        f"- Analyzed figures: **{len(files)}** (SVG: {summary['vector_count']}, Raster: {summary['raster_count']})\n"
        f"- Base journal guardrails: `{base_journal}`\n"
        f"- Median whitespace ratio: `{summary['whitespace_median']}`\n"
        f"- Consensus palette: `{', '.join(consensus_palette)}`\n"
        f"- CVD audit (first {len(cvd_info['checked_colors'])} colors): **{'PASS' if cvd_info['passed'] else 'WARN'}** (min ΔE = `{cvd_info['min_delta_e']}`)\n"
        f"- Strokes (pt): axis=`{candidate['strokes_pt']['axis']}`, data=`{candidate['strokes_pt']['data_line']}`\n"
        f"- Typography (pt): family=`{candidate['typography']['font_family']}`, tick=`{candidate['typography']['tick_label_pt']}`, axis=`{candidate['typography']['axis_label_pt']}`, panel=`{candidate['typography']['panel_label_pt']}`\n\n"
        f"## Human Confirmation Checklist\n\n"
        f"1. Inspect `palette_swatch.svg` under Normal / Deuteranopia / Protanopia.\n"
        f"2. Confirm `candidate_style.json` column widths and minimum font floor match target journal.\n"
        f"3. Once confirmed, register into local presets:\n\n"
        f"```bash\n"
        f"./scifig register-preset {cand_path}\n"
        f"```\n",
        encoding="utf-8",
    )
    summary["outputs"]["extraction_report_json"] = str(report_path)
    summary["outputs"]["style_review_md"] = str(review_md)
    return summary
