"""Style token loader, physical unit helpers, and CVD (colorblind) math."""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any

MM_TO_PT = 72.0 / 25.4
PT_TO_MM = 25.4 / 72.0
MM_TO_INCH = 1.0 / 25.4
INCH_TO_MM = 25.4
PT_TO_INCH = 1.0 / 72.0

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
SKILL_ROOT = SCRIPTS_DIR.parent
PRESETS_DIR = SKILL_ROOT / "presets"


def mm_to_pt(mm: float) -> float:
    return float(mm) * MM_TO_PT


def pt_to_mm(pt: float) -> float:
    return float(pt) * PT_TO_MM


def mm_to_in(mm: float) -> float:
    return float(mm) * MM_TO_INCH


def _deep_merge(base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def list_journals() -> list[str]:
    names: set[str] = set()
    for folder in (PRESETS_DIR / "journals", PRESETS_DIR / "local"):
        if folder.exists():
            names.update(p.stem for p in folder.glob("*.json"))
    return sorted(names)


def resolve_journal_path(journal: str) -> Path | None:
    key = journal.lower()
    # Local user-registered presets take priority over built-ins (mirrors ppt-master local templates)
    for folder in (PRESETS_DIR / "local", PRESETS_DIR / "journals"):
        candidate = folder / f"{key}.json"
        if candidate.exists():
            return candidate
    return None


def load_palettes() -> dict[str, Any]:
    pfile = PRESETS_DIR / "palettes" / "palettes.json"
    with pfile.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_tokens(
    journal: str = "nature",
    palette: str | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load a journal token preset (local or built-in), attach palette colors, and apply overrides."""
    jfile = resolve_journal_path(journal)
    if jfile is None:
        avail = ", ".join(list_journals())
        raise ValueError(f"Unknown journal preset '{journal}'. Available: {avail}")

    with jfile.open("r", encoding="utf-8") as f:
        tokens = json.load(f)

    if overrides:
        tokens = _deep_merge(tokens, overrides)

    palettes = load_palettes()
    pal_name = palette or tokens["colors"]["default_palette"]
    qual = palettes["qualitative"]
    if isinstance(pal_name, list):
        pal_colors = list(pal_name)
        pal_id = "custom"
    elif pal_name in qual:
        pal_colors = list(qual[pal_name]["colors"])
        pal_id = pal_name
    else:
        avail_p = ", ".join(sorted(qual.keys()))
        raise ValueError(f"Unknown palette '{pal_name}'. Available: {avail_p}")

    tokens["palette"] = {
        "name": pal_id,
        "colors": pal_colors,
        "sequential": palettes["sequential"],
        "diverging": palettes["diverging"],
    }
    return tokens


def resolve_canvas_width_mm(tokens: dict[str, Any], width_spec: str | float | int) -> float:
    """Resolve column preset ('single', 'one_half', 'double') or explicit numeric mm."""
    if isinstance(width_spec, (int, float)):
        return float(width_spec)
    key = str(width_spec).strip().lower()
    dims = tokens["dimensions_mm"]
    aliases = {
        "single": "single",
        "1col": "single",
        "one_half": "one_half",
        "1.5col": "one_half",
        "double": "double",
        "2col": "double",
    }
    mapped = aliases.get(key)
    if mapped and mapped in dims:
        return float(dims[mapped])
    try:
        return float(key)
    except ValueError as exc:
        raise ValueError(
            f"Invalid width '{width_spec}'. Use 'single', 'one_half', 'double', or numeric mm."
        ) from exc


def format_panel_label(panel_id: str, style: str = "lower") -> str:
    """Format panel identifier according to journal style ('lower', 'upper', 'paren_lower', 'paren_upper')."""
    clean = str(panel_id).strip()
    if style == "lower":
        return clean.lower()
    if style == "upper":
        return clean.upper()
    if style == "paren_lower":
        return f"({clean.lower()})"
    if style == "paren_upper":
        return f"({clean.upper()})"
    if style == "none":
        return ""
    return clean


# ---------------------------------------------------------------------------
# Colorblind (CVD) Simulation & Perceptual Distance (Viénot 1999 + CIE Lab)
# ---------------------------------------------------------------------------

def hex_to_rgb01(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ValueError(f"Invalid hex color: {hex_color}")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


# Viénot, Brettel & Mollon (1999) linear-sRGB simulation matrices for dichromacy
_CVD_MATRICES = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
}


def simulate_cvd_rgb(rgb: tuple[float, float, float], kind: str = "deuteranopia") -> tuple[float, float, float]:
    lin = [_srgb_to_linear(c) for c in rgb]
    m = _CVD_MATRICES[kind]
    out_lin = [
        m[0][0] * lin[0] + m[0][1] * lin[1] + m[0][2] * lin[2],
        m[1][0] * lin[0] + m[1][1] * lin[1] + m[1][2] * lin[2],
        m[2][0] * lin[0] + m[2][1] * lin[1] + m[2][2] * lin[2],
    ]
    return tuple(_linear_to_srgb(c) for c in out_lin)  # type: ignore[return-value]


def rgb_to_lab(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    r, g, b = (_srgb_to_linear(c) for c in rgb)
    x = r * 0.4124564 + g * 0.3575761 + b * 0.1804375
    y = r * 0.2126729 + g * 0.7151522 + b * 0.0721750
    z = r * 0.0193339 + g * 0.1191920 + b * 0.9503041
    # D65 white point
    x /= 0.95047
    y /= 1.00000
    z /= 1.08883

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else (7.787 * t) + (16.0 / 116.0)

    fx, fy, fz = f(x), f(y), f(z)
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b_val = 200.0 * (fy - fz)
    return (L, a, b_val)


def lab_distance(c1: tuple[float, float, float], c2: tuple[float, float, float]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(c1, c2)))


def evaluate_palette_cvd(
    colors: list[str],
    min_distance: float = 18.0,
    max_colors_checked: int = 5,
) -> dict[str, Any]:
    """Check pairwise perceptual separation of the leading palette colors under CVD."""
    subset = colors[:max_colors_checked]
    rgbs = [hex_to_rgb01(c) for c in subset]
    issues: list[dict[str, Any]] = []
    worst_delta = 999.0

    for kind in ("deuteranopia", "protanopia"):
        sim_labs = [rgb_to_lab(simulate_cvd_rgb(rgb, kind)) for rgb in rgbs]
        for i in range(len(subset)):
            for j in range(i + 1, len(subset)):
                d = lab_distance(sim_labs[i], sim_labs[j])
                worst_delta = min(worst_delta, d)
                if d < min_distance:
                    issues.append(
                        {
                            "cvd_type": kind,
                            "pair": [subset[i], subset[j]],
                            "indices": [i, j],
                            "delta_e": round(d, 2),
                            "threshold": min_distance,
                        }
                    )

    return {
        "checked_colors": subset,
        "min_delta_e": round(worst_delta if worst_delta < 999.0 else 0.0, 2),
        "threshold": min_distance,
        "passed": len(issues) == 0,
        "issues": issues,
    }
