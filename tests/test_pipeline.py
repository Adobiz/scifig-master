"""End-to-end self-contained tests for SciFig-Master core toolchain, examples, and Theme Packs."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from lxml import etree
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "scifig-master" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from build_figure import build_project
from register_preset import register_local_preset, validate_preset_schema
from scifig_core.benchmark_blind import run_blind_benchmark
from scifig_core.fig_linter import lint_svg
from scifig_core.style_extract import extract_style_corpus
from scifig_core.theme import (
    TONE_PROFILES,
    create_theme_from_preset,
    desaturate_hex,
    entity_color,
    list_themes,
    load_theme,
    register_theme,
)
from scifig_core.tokens import evaluate_palette_cvd, load_tokens


def _copy_example(example_name: str, tmp_path: Path) -> Path:
    dst = tmp_path / example_name
    shutil.copytree(REPO_ROOT / "examples" / example_name, dst)
    return dst


def test_tokens_and_cvd_safety() -> None:
    nat = load_tokens("nature", "okabe_ito")
    ieee = load_tokens("ieee", "okabe_ito")
    assert nat["dimensions_mm"]["double"] == 183.0
    assert ieee["dimensions_mm"]["double"] == 181.9
    cvd = evaluate_palette_cvd(nat["palette"]["colors"], min_distance=18.0, max_colors_checked=4)
    assert cvd["passed"], f"Okabe-Ito first 4 colors must pass CVD check: {cvd}"


def test_template_1_multipanel_nature_axes_alignment(tmp_path: Path) -> None:
    proj = _copy_example("01_multipanel_nature", tmp_path)
    res = build_project(proj, formats=("pdf", "png300", "tiff600"), debug_guides=True)
    assert res["lint_status"] == "PASS", f"Template 1 lint failed: {res}"
    assert res["axes_max_drift_pt"] <= 0.15, f"Expected <=0.15pt axes drift, got {res['axes_max_drift_pt']}"
    assert Path(res["exports"]["pdf"]).stat().st_size > 2000
    assert Path(res["exports"]["png300"]).stat().st_size > 5000
    with Image.open(res["exports"]["tiff600"]) as im:
        dpi = im.info.get("dpi")
        assert dpi is not None and round(dpi[0]) == 600


def test_template_2_microscopy_roi_and_connectors(tmp_path: Path) -> None:
    proj = _copy_example("02_microscopy_roi_nature", tmp_path)
    res = build_project(proj, formats=("pdf", "png300", "tiff600"))
    assert res["lint_status"] in ("PASS", "WARN"), f"Template 2 lint failed: {res}"
    assert res["lint_errors"] == 0
    svg_path = Path(res["exports"]["svg"])
    root = etree.parse(str(svg_path)).getroot()
    ids = [el.get("id") for el in root.iter() if isinstance(el.tag, str) and el.get("id")]
    assert len(ids) == len(set(ids)), "Duplicate SVG IDs found after composition!"
    assert any("zoom-conn-A-to-B" in eid for eid in ids)
    assert any("scalebar" in eid for eid in ids)


def test_template_3_timeseries_ci_ieee(tmp_path: Path) -> None:
    proj = _copy_example("03_timeseries_ci_ieee", tmp_path)
    res = build_project(proj, formats=("pdf", "png300", "tiff600"))
    assert res["lint_status"] == "PASS", f"Template 3 lint failed: {res}"
    assert res["axes_max_drift_pt"] <= 0.15
    assert abs(res["canvas_mm"]["width"] - 181.9) < 0.1


def test_linter_catches_tiny_font_and_duplicate_id(tmp_path: Path) -> None:
    bad_svg = tmp_path / "bad.svg"
    bad_svg.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="89mm" height="50mm" viewBox="0 0 252.283 141.732" data-scifig-journal="nature">
  <g id="dup"><text x="10" y="20" font-size="3.2">Too small</text></g>
  <g id="dup"><line x1="5" y1="5" x2="50" y2="5" stroke="#000" stroke-width="0.1"/></g>
</svg>
""",
        encoding="utf-8",
    )
    rep = lint_svg(bad_svg, journal="nature")
    assert rep["status"] == "FAIL"
    rules = {e["rule"] for e in rep["errors"]}
    assert "unique_ids" in rules
    assert "min_font_size" in rules
    assert "min_stroke_width" in rules


def test_style_extractor_and_local_preset_and_theme_roundtrip(tmp_path: Path) -> None:
    p1 = _copy_example("01_multipanel_nature", tmp_path)
    r1 = build_project(p1, formats=("png300",))
    inputs = [Path(r1["exports"]["png300"]), Path(r1["exports"]["svg"])]

    res = extract_style_corpus(inputs, tmp_path / "ext", preset_name="pytest_cand", base_journal="nature", n_colors=5)
    assert res["figures_analyzed"] == 2
    assert res["vector_count"] == 1 and res["raster_count"] == 1
    assert len(res["consensus_palette"]) >= 3

    cand_path = Path(res["outputs"]["candidate_style_json"])
    assert cand_path.exists()
    assert validate_preset_schema(json.loads(cand_path.read_text(encoding="utf-8"))) == []
    assert Path(res["outputs"]["palette_swatch_svg"]).exists()

    # Local journal preset roundtrip
    preset_name = "pytest_local_journal_tmp"
    dst_preset = register_local_preset(cand_path, name=preset_name, force=True)
    try:
        loaded_tok = load_tokens(journal=preset_name)
        assert loaded_tok["name"] == preset_name
        assert len(loaded_tok["palette"]["colors"]) >= 3
    finally:
        if dst_preset.exists():
            dst_preset.unlink()

    # Local Theme Pack promotion + register roundtrip
    theme_name = "pytest_tmp_theme_from_ext"
    dst_theme = create_theme_from_preset(cand_path, name=theme_name, base_theme="academic_pastel_clean", force=True)
    try:
        loaded_th = load_theme(theme_name)
        assert loaded_th["name"] == theme_name
        assert len(loaded_th["series"]) >= 4
        assert (dst_theme / "style_dna.md").exists()

        dst_copy = register_theme(dst_theme, name=f"{theme_name}_copy", force=True)
        try:
            assert load_theme(f"{theme_name}_copy")["name"] == f"{theme_name}_copy"
        finally:
            shutil.rmtree(dst_copy, ignore_errors=True)
    finally:
        shutil.rmtree(dst_theme, ignore_errors=True)


def test_blind_benchmark_beats_baseline(tmp_path: Path) -> None:
    proj = _copy_example("01_multipanel_nature", tmp_path)
    build_project(proj, formats=("pdf", "png300"))
    rep = run_blind_benchmark(proj, tmp_path / "bench", journal="nature", seed=42)
    assert rep["scifig_wins"] >= 4
    assert rep["scifig_master"]["editable_text_nodes"] > rep["baseline"]["editable_text_nodes"]
    assert rep["scifig_master"]["cvd_audit"]["min_delta_e"] > rep["baseline"]["cvd_audit"]["min_delta_e"]
    assert Path(rep["blind_pack"]["html"]).exists()
    key = json.loads(Path(rep["blind_pack"]["key_json"]).read_text(encoding="utf-8"))
    assert set(key.values()) == {"baseline_naive", "scifig_master"}


def test_theme_pack_loading_and_paper_style_lock() -> None:
    names = {t["name"] for t in list_themes()}
    assert "academic_pastel_clean" in names
    assert "nature_minimal" in names

    paper_lock = REPO_ROOT / "examples" / "04_theme_pack_showcase" / "paper_style.example.yaml"
    th = load_theme("academic_pastel_clean", paper_style=paper_lock)
    assert th["paper_id"] == "SYNTHETIC_DEMO_2026"
    assert entity_color(th, "MethodA") == "#007C91"
    assert entity_color(th, "Channel1") == "#2664A3"
    assert entity_color(th, "Channel3") == "#B8641A"
    assert "Style DNA" in th["style_dna"]


def test_theme_pack_showcase_dual_themes_pass_linter(tmp_path: Path) -> None:
    sys.path.insert(0, str(REPO_ROOT / "examples" / "04_theme_pack_showcase"))
    from build_showcase import build_showcase

    paper_lock = REPO_ROOT / "examples" / "04_theme_pack_showcase" / "paper_style.example.yaml"
    r1 = build_showcase("academic_pastel_clean", paper_style=paper_lock, out_dir=tmp_path)
    r2 = build_showcase("nature_minimal", out_dir=tmp_path)
    assert r1["lint"]["status"] == "PASS" and r1["lint"]["error_count"] == 0
    assert r2["lint"]["status"] == "PASS" and r2["lint"]["error_count"] == 0
    assert Path(r1["exports"]["pdf"]).stat().st_size > 2000
    assert Path(r2["exports"]["pdf"]).stat().st_size > 2000


def test_dynamic_tone_dials_and_desaturation() -> None:
    assert set(TONE_PROFILES.keys()) == {"editorial", "balanced", "showcase"}
    t_default = load_theme("academic_pastel_clean")
    assert t_default["tone"]["name"] == "editorial"
    t_ed = load_theme("academic_pastel_clean", tone="editorial")
    t_bal = load_theme("academic_pastel_clean", tone="balanced")
    t_show = load_theme("academic_pastel_clean", tone="showcase")
    assert not t_ed["tone"]["show_card_frame"]
    assert not t_ed["tone"]["show_pill_box"]
    assert t_bal["tone"]["show_top_hairline"]
    assert t_show["tone"]["show_card_frame"] and t_show["tone"]["show_pill_box"]
    assert t_ed["tone"]["baseline_desaturate"] > t_bal["tone"]["baseline_desaturate"] > t_show["tone"]["baseline_desaturate"]
    muted = desaturate_hex("#C85A17", 0.5)
    assert muted.startswith("#") and len(muted) == 7 and muted != "#C85A17"

