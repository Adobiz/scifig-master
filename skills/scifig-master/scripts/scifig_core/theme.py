"""Aesthetic Theme Pack manager: semantic tokens, Style DNA cards, and paper-level style locks.

A Theme Pack lives under:
  - Built-in: `presets/themes/<name>/` (`theme.json` + `style_dna.md`)
  - User-accumulated local themes: `presets/local_themes/<name>/` (takes priority over built-ins)

Paper-level overrides (`paper_style.yaml`) can lock cross-figure entity colors/shapes
(e.g., consistent `Ours`, `Full`, `Text`, `Audio`, `Vision` styling across Figs. 1-6).
"""

from __future__ import annotations

import copy
import json
import re
import shutil
from pathlib import Path
from typing import Any

import yaml

from .tokens import PRESETS_DIR, _deep_merge, evaluate_palette_cvd, load_tokens

THEMES_DIR = PRESETS_DIR / "themes"
LOCAL_THEMES_DIR = PRESETS_DIR / "local_themes"

# Dynamic "Academic Restraint <-> Visual Expressiveness" Tone Presets (3 orthogonal 0..1 dials)
TONE_PROFILES: dict[str, dict[str, float]] = {
    "editorial": {
        "chrome_level": 0.00,  # Pure white paper, zero outer card/header/pill boxes
        "vividness": 0.30,     # 85% paper+graphite, single focused hero accent, receded baselines
        "whitespace": 0.78,    # Generous breathing room, direct labeling, minimal clutter
    },
    "balanced": {
        "chrome_level": 0.25,  # Frameless paper + crisp top hairline rule, no heavy card/button boxes
        "vividness": 0.55,     # Clear hero contrast + refined muted baselines + subtle semantic tint
        "whitespace": 0.55,    # Balanced top-venue density (NeurIPS / ACL / IEEE TPAMI)
    },
    "showcase": {
        "chrome_level": 0.75,  # Structured rounded cards, header strips & summary pills
        "vividness": 0.80,     # Rich gradient storytelling (architecture / Graphical Abstract / slides)
        "whitespace": 0.40,    # Information-rich multi-stage narrative layout
    },
}


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def desaturate_hex(hex_color: str, amount: float = 0.45) -> str:
    """Blend a hex color smoothly toward its perceptual luminance gray (`amount` in 0..1)."""
    a = _clamp01(amount)
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return hex_color
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    # Keep slightly cool graphite cast so desaturated baselines feel editorial, not muddy
    nr = int(round(r * (1.0 - a) + (lum * 0.96) * a))
    ng = int(round(g * (1.0 - a) + (lum * 0.99) * a))
    nb = int(round(b * (1.0 - a) + min(255.0, lum * 1.05) * a))
    return f"#{max(0, min(255, nr)):02X}{max(0, min(255, ng)):02X}{max(0, min(255, nb)):02X}"


def resolve_tone(
    tone: str | None = None,
    *,
    chrome_level: float | None = None,
    vividness: float | None = None,
    whitespace: float | None = None,
    default_tone: str = "balanced",
) -> dict[str, Any]:
    """Resolve 3 continuous style dials (`chrome_level`, `vividness`, `whitespace`) and derived flags."""
    preset_name = (tone or default_tone).strip().lower()
    if preset_name not in TONE_PROFILES:
        avail = ", ".join(sorted(TONE_PROFILES.keys()))
        raise ValueError(f"Unknown tone '{preset_name}'. Available: {avail}")

    base = dict(TONE_PROFILES[preset_name])
    cl = _clamp01(base["chrome_level"] if chrome_level is None else chrome_level)
    vv = _clamp01(base["vividness"] if vividness is None else vividness)
    ws = _clamp01(base["whitespace"] if whitespace is None else whitespace)

    return {
        "name": preset_name if (chrome_level is None and vividness is None and whitespace is None) else f"{preset_name}_custom",
        "chrome_level": round(cl, 3),
        "vividness": round(vv, 3),
        "whitespace": round(ws, 3),
        # Derived concrete rendering flags consumed by chrome.py & figure scripts
        "show_card_frame": cl > 0.50,
        "show_header_bar": cl > 0.50,
        "show_top_hairline": 0.15 < cl <= 0.50,
        "show_pill_box": cl > 0.50,
        "show_footer_box": cl > 0.50,
        "baseline_desaturate": round(max(0.0, 0.70 - vv * 0.85), 3),
        "budget_tint_alpha": round(0.0 if vv < 0.35 else min(0.42, (vv - 0.25) * 0.65), 3),
        "grid_opacity": round(max(0.30, 0.90 - ws * 0.55), 3),
        "pad_scale": round(0.85 + ws * 0.45, 3),
    }


REQUIRED_THEME_SECTIONS = (
    "surfaces",
    "ink",
    "semantic",
    "stages",
    "series",
    "modalities",
    "chrome",
)


def _sanitize_name(raw: str) -> str:
    safe = re.sub(r"[^a-z0-9_-]+", "_", raw.strip().lower()).strip("_")
    if not safe:
        raise ValueError(f"Invalid theme name: '{raw}'")
    return safe


def list_themes() -> list[dict[str, Any]]:
    """Return all available built-in and local Theme Packs (local overrides built-in on collision)."""
    found: dict[str, dict[str, Any]] = {}
    for scope, folder in (("builtin", THEMES_DIR), ("local", LOCAL_THEMES_DIR)):
        if not folder.exists():
            continue
        for entry in sorted(folder.iterdir()):
            tjson = entry / "theme.json"
            if entry.is_dir() and tjson.exists():
                data = json.loads(tjson.read_text(encoding="utf-8"))
                dna_path = entry / "style_dna.md"
                found[entry.name] = {
                    "name": entry.name,
                    "display_name": data.get("display_name", entry.name),
                    "scope": scope,
                    "base_journal": data.get("base_journal", "ieee"),
                    "tags": data.get("tags", []),
                    "has_style_dna": dna_path.exists(),
                    "path": str(entry),
                }
    return [found[k] for k in sorted(found.keys())]


def resolve_theme_dir(name: str) -> Path | None:
    """Resolve a Theme Pack directory, preferring user-registered local themes over built-ins."""
    key = name.strip().lower()
    for folder in (LOCAL_THEMES_DIR, THEMES_DIR):
        cand = folder / key
        if cand.is_dir() and (cand / "theme.json").exists():
            return cand
    return None


def validate_theme_schema(data: dict[str, Any]) -> list[str]:
    """Validate required sections, typography floor, and series CVD safety."""
    errors: list[str] = []
    for sec in REQUIRED_THEME_SECTIONS:
        if sec not in data:
            errors.append(f"Missing required theme section '{sec}'.")
    if errors:
        return errors

    if not isinstance(data["series"], list) or len(data["series"]) < 4:
        errors.append("'series' must be a list of at least 4 hex colors.")

    chrome = data.get("chrome", {})
    fs = chrome.get("font_sizes_pt", {})
    min_fs = min((float(v) for v in fs.values()), default=6.0)
    if min_fs < 5.0:
        errors.append(f"chrome.font_sizes_pt contains dangerously tiny size ({min_fs} pt < 5.0 pt).")

    for st_key in ("stage_a", "stage_b", "stage_c"):
        st = data["stages"].get(st_key)
        if not isinstance(st, dict):
            errors.append(f"stages.{st_key} must be a dict of pastel stage tokens.")
        else:
            for req in ("bg", "hdr", "border", "ink", "tint"):
                if req not in st:
                    errors.append(f"stages.{st_key} missing required color '{req}'.")

    return errors


def load_paper_style(paper_style: str | Path) -> dict[str, Any]:
    p = Path(paper_style).resolve()
    if not p.exists():
        raise FileNotFoundError(f"Paper style file not found: {p}")
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        return json.loads(text)
    return yaml.safe_load(text) or {}


def load_theme(
    name: str = "academic_pastel_clean",
    *,
    paper_style: str | Path | None = None,
    tone: str | None = None,
    chrome_level: float | None = None,
    vividness: float | None = None,
    whitespace: float | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load a Theme Pack (`theme.json` + `style_dna.md`), merged with optional `paper_style.yaml` & tone dials."""
    paper_cfg: dict[str, Any] = {}
    if paper_style is not None:
        paper_cfg = load_paper_style(paper_style)
        if name == "academic_pastel_clean" and paper_cfg.get("theme"):
            name = str(paper_cfg["theme"])

    tdir = resolve_theme_dir(name)
    if tdir is None:
        avail = ", ".join(t["name"] for t in list_themes()) or "(none)"
        raise ValueError(f"Unknown theme '{name}'. Available themes: {avail}")

    theme = json.loads((tdir / "theme.json").read_text(encoding="utf-8"))
    errs = validate_theme_schema(theme)
    if errs:
        raise ValueError("Invalid theme schema:\n  - " + "\n  - ".join(errs))

    dna_path = tdir / "style_dna.md"
    theme["style_dna_path"] = str(dna_path) if dna_path.exists() else None
    theme["style_dna"] = dna_path.read_text(encoding="utf-8") if dna_path.exists() else ""
    theme["theme_dir"] = str(tdir)

    # Attach resolved base journal tokens for convenience
    journal_name = paper_cfg.get("journal") or theme.get("base_journal", "ieee")
    pal_name = paper_cfg.get("palette") or theme.get("base_palette", "okabe_ito")
    theme["journal_tokens"] = load_tokens(journal=journal_name, palette=pal_name)

    # Merge paper-level overrides & cross-figure entity lock
    theme.setdefault("entities", {})
    if paper_cfg:
        theme["paper_id"] = paper_cfg.get("paper_id", "")
        if isinstance(paper_cfg.get("entities"), dict):
            theme["entities"] = _deep_merge(theme["entities"], paper_cfg["entities"])
        if isinstance(paper_cfg.get("overrides"), dict):
            theme = _deep_merge(theme, paper_cfg["overrides"])

    if overrides:
        theme = _deep_merge(theme, overrides)

    # Resolve dynamic 3-dial tone (CLI/call arg > paper_style.yaml > theme default -> editorial)
    default_tone = theme.get("default_tone") or "editorial"
    eff_tone = tone or paper_cfg.get("tone") or default_tone
    theme["tone"] = resolve_tone(
        eff_tone,
        chrome_level=chrome_level if chrome_level is not None else paper_cfg.get("chrome_level"),
        vividness=vividness if vividness is not None else paper_cfg.get("vividness"),
        whitespace=whitespace if whitespace is not None else paper_cfg.get("whitespace"),
        default_tone=default_tone,
    )

    # Attach quick CVD audit on leading 5 series colors
    theme["cvd_audit"] = evaluate_palette_cvd(theme["series"], min_distance=14.0, max_colors_checked=5)
    return theme


def entity_color(theme: dict[str, Any], key: str, default: str | None = None) -> str:
    """Look up a locked entity color (case-insensitive) from paper_style -> modalities -> semantic -> series."""
    entities = theme.get("entities", {})
    for k, val in entities.items():
        if k.lower() == key.lower():
            if isinstance(val, dict) and "color" in val:
                return str(val["color"])
            if isinstance(val, str):
                return val
    mods = theme.get("modalities", {})
    if key.lower() in mods:
        entry = mods[key.lower()]
        return str(entry["main"] if isinstance(entry, dict) else entry)
    sem = theme.get("semantic", {})
    if key.lower() in sem:
        return str(sem[key.lower()])
    if default is not None:
        return default
    return str(theme["series"][0])


def register_theme(
    source: str | Path,
    *,
    name: str | None = None,
    style_dna_path: str | Path | None = None,
    force: bool = False,
) -> Path:
    """Register a validated Theme Pack directory or `theme.json` into `presets/local_themes/<name>/`."""
    src = Path(source).resolve()
    if src.is_dir():
        tjson = src / "theme.json"
        if not tjson.exists():
            raise FileNotFoundError(f"Theme directory missing theme.json: {src}")
        dna_src = Path(style_dna_path).resolve() if style_dna_path else (src / "style_dna.md")
    else:
        tjson = src
        dna_src = Path(style_dna_path).resolve() if style_dna_path else (src.parent / "style_dna.md")

    data = json.loads(tjson.read_text(encoding="utf-8"))
    errs = validate_theme_schema(data)
    if errs:
        raise ValueError("Invalid theme schema:\n  - " + "\n  - ".join(errs))

    safe_name = _sanitize_name(name or data.get("name") or (src.name if src.is_dir() else src.stem))
    data["name"] = safe_name

    dst_dir = LOCAL_THEMES_DIR / safe_name
    if dst_dir.exists() and not force:
        raise FileExistsError(f"Local theme '{safe_name}' already exists at {dst_dir}. Pass --force to overwrite.")
    dst_dir.mkdir(parents=True, exist_ok=True)

    (dst_dir / "theme.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if dna_src.exists():
        shutil.copy2(dna_src, dst_dir / "style_dna.md")
    elif not (dst_dir / "style_dna.md").exists():
        (dst_dir / "style_dna.md").write_text(
            f"# Style DNA: {data.get('display_name', safe_name)}\n\n"
            f"- Base journal: `{data.get('base_journal', 'ieee')}`\n"
            f"- Series palette: `{', '.join(data['series'][:6])}`\n"
            f"- Add layout & annotation aesthetic rules here so AI agents reproduce this visual language.\n",
            encoding="utf-8",
        )
    return dst_dir


def create_theme_from_preset(
    preset_json: str | Path,
    *,
    name: str,
    base_theme: str = "academic_pastel_clean",
    display_name: str | None = None,
    style_notes: str | None = None,
    force: bool = False,
) -> Path:
    """Promote an extracted `candidate_style.json` (from `style_extract.py`) into a full local Theme Pack."""
    p_path = Path(preset_json).resolve()
    preset = json.loads(p_path.read_text(encoding="utf-8"))
    base = load_theme(base_theme)
    # Strip runtime-only keys before saving
    for k in ("style_dna_path", "style_dna", "theme_dir", "journal_tokens", "cvd_audit", "entities", "paper_id"):
        base.pop(k, None)

    safe_name = _sanitize_name(name)
    out = copy.deepcopy(base)
    out["name"] = safe_name
    out["display_name"] = display_name or preset.get("display_name") or safe_name.replace("_", " ").title()
    out["base_journal"] = preset.get("extraction_metadata", {}).get("base_journal", out.get("base_journal", "ieee"))
    out["provenance"] = {
        "derived_from_preset": str(p_path),
        "base_theme": base_theme,
    }

    # Pull extracted colors cleanly into semantic + series tokens
    p_colors = preset.get("colors", {})
    extracted_pal = p_colors.get("default_palette")
    if isinstance(extracted_pal, list) and len(extracted_pal) >= 4:
        out["series"] = list(extracted_pal)
        out["semantic"]["hero"] = extracted_pal[0]
        out["semantic"]["secondary"] = extracted_pal[1]
        out["semantic"]["accent"] = extracted_pal[2]
        out["modalities"]["text"]["main"] = extracted_pal[0]
        out["modalities"]["audio"]["main"] = extracted_pal[1]
        out["modalities"]["vision"]["main"] = extracted_pal[2]

    if isinstance(p_colors.get("ink"), str):
        out["ink"]["primary"] = p_colors["ink"]
    if isinstance(p_colors.get("muted"), str):
        out["ink"]["muted"] = p_colors["muted"]
    if isinstance(p_colors.get("grid"), str):
        out["surfaces"]["grid"] = p_colors["grid"]

    dst_dir = LOCAL_THEMES_DIR / safe_name
    if dst_dir.exists() and not force:
        raise FileExistsError(f"Local theme '{safe_name}' already exists at {dst_dir}. Pass --force to overwrite.")
    dst_dir.mkdir(parents=True, exist_ok=True)
    (dst_dir / "theme.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    dna_lines = [
        f"# Style DNA: {out['display_name']}",
        "",
        f"- **Theme ID**: `{safe_name}` (derived from `{base_theme}` + extracted style `{p_path.name}`)",
        f"- **Base Journal**: `{out['base_journal']}`",
        f"- **Leading Series Colors**: `{'`, `'.join(out['series'][:6])}`",
        "",
        "## Core Aesthetic Rules",
        "1. Maintain exact physical mm canvas (`1 user unit = 1 pt`) and unitless SVG `font-size` (`>= 6.0 pt`).",
        "2. Use `chrome.py` panel cards, header pills, and unified bottom legend bars for cross-figure consistency.",
        "3. Lock entity-to-color bindings in `paper_style.yaml` so every figure in the manuscript shares identical semantics.",
        "4. Render LaTeX math via `mathtex.py` (STIX vector paths) and icons via pure SVG geometry (zero tofu glyphs).",
    ]
    if style_notes:
        dna_lines.extend(["", "## Custom Aesthetic Notes", style_notes.strip()])
    (dst_dir / "style_dna.md").write_text("\n".join(dna_lines) + "\n", encoding="utf-8")
    return dst_dir
