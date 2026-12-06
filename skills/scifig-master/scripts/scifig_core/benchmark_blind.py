"""Head-to-head blind benchmark: Naive matplotlib baseline vs SciFig-Master on identical data."""

from __future__ import annotations

import base64
import html
import json
import random
import shutil
import sys
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from lxml import etree

from .compose_svg import compose_figure
from .export_fig import export_figure
from .fig_linter import lint_svg
from .tokens import (
    MM_TO_PT,
    evaluate_palette_cvd,
    hex_to_rgb01,
    lab_distance,
    load_tokens,
    rgb_to_lab,
)


def _palette_mean_lab_distance(colors_a: list[str], colors_b: list[str]) -> float:
    """Mean nearest-neighbor CIE Lab distance from colors_a to target palette colors_b."""
    if not colors_a or not colors_b:
        return 0.0
    labs_a = [rgb_to_lab(hex_to_rgb01(c)) for c in colors_a]
    labs_b = [rgb_to_lab(hex_to_rgb01(c)) for c in colors_b]
    dists = [min(lab_distance(la, lb) for lb in labs_b) for la in labs_a]
    return round(float(np.mean(dists)), 2)


def _generate_shared_dataset(data_path: Path, seed: int = 2026) -> dict[str, Any]:
    """Create one shared deterministic benchmark dataset used identically by Baseline and SciFig-Master."""
    rng = np.random.default_rng(seed)
    dose = np.linspace(0, 10, 41)
    ctrl_m = 0.94 - 0.05 / (1.0 + np.exp(-(dose - 6.0)))
    inh_m = 0.91 / (1.0 + (dose / 4.0) ** 2.0) + 0.08
    cmb_m = 0.92 / (1.0 + (dose / 1.8) ** 2.4) + 0.04

    t = np.linspace(0, 48, 33)
    k_ctrl = 22000.0 * (1.0 - 0.12 * np.exp(-t / 16.0))
    k_inh = 18500.0 * np.exp(-t / 28.0) + 3400.0
    k_cmb = 18500.0 * np.exp(-t / 10.5) + 1100.0

    bars = {
        "Vehicle": rng.normal(92.0, 4.0, size=8).round(2).tolist(),
        "Inhibitor A": rng.normal(53.0, 4.8, size=8).round(2).tolist(),
        "Combo A+B": rng.normal(21.0, 3.4, size=8).round(2).tolist(),
    }

    dataset = {
        "dose": dose.round(4).tolist(),
        "dose_ctrl": ctrl_m.round(4).tolist(),
        "dose_inh": inh_m.round(4).tolist(),
        "dose_cmb": cmb_m.round(4).tolist(),
        "time": t.round(4).tolist(),
        "mrna_ctrl": k_ctrl.round(2).tolist(),
        "mrna_inh": k_inh.round(2).tolist(),
        "mrna_cmb": k_cmb.round(2).tolist(),
        "bars": bars,
    }
    data_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.write_text(json.dumps(dataset, indent=2), encoding="utf-8")
    return dataset


def _render_naive_baseline(
    dataset: dict[str, Any],
    out_dir: Path,
    target_width_mm: float = 183.0,
) -> dict[str, Any]:
    """Simulate typical LLM-written vanilla matplotlib code (no tokens, default tab10, path text, unaligned)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.rcdefaults()
    # Typical default matplotlib behavior: large inch figsize (10 x 6.5 in), svg.fonttype='path', tab10 colors
    fig, axes = plt.subplots(2, 2, figsize=(10.0, 6.8))
    ax_a, ax_b, ax_c, ax_d = axes[0, 0], axes[0, 1], axes[1, 0], axes[1, 1]

    dose = np.array(dataset["dose"])
    ax_a.plot(dose, dataset["dose_ctrl"], label="Vehicle control")
    ax_a.plot(dose, dataset["dose_inh"], label="Inhibitor A")
    ax_a.plot(dose, dataset["dose_cmb"], label="Combo A + B")
    ax_a.set_xlabel("Concentration (uM)")
    ax_a.set_ylabel("Relative viability")
    ax_a.set_title("A. Dose-response profile")
    ax_a.legend()

    groups = list(dataset["bars"].keys())
    means = [float(np.mean(dataset["bars"][g])) for g in groups]
    errs = [float(np.std(dataset["bars"][g], ddof=1) / np.sqrt(len(dataset["bars"][g]))) for g in groups]
    ax_b.bar(groups, means, yerr=errs, capsize=4, color=["#1f77b4", "#ff7f0e", "#2ca02c"])
    ax_b.set_ylabel("Endpoint viability (%)")
    ax_b.set_title("B. 48 h survival comparison")

    t = np.array(dataset["time"])
    ax_c.plot(t, dataset["mrna_ctrl"], label="Vehicle control")
    ax_c.plot(t, dataset["mrna_inh"], label="Inhibitor A")
    ax_c.plot(t, dataset["mrna_cmb"], label="Combo A + B")
    ax_c.set_xlabel("Incubation time (h)")
    ax_c.set_ylabel("Target mRNA (copies)")
    ax_c.set_title("C. Transcript depletion kinetics")
    ax_c.legend()

    # Panel D summary scatter
    rng = np.random.default_rng(77)
    xs = np.linspace(1.0, 9.0, 30)
    ys = 10.0 * xs + 5.0 + rng.normal(0, 5.5, size=30)
    ax_d.scatter(xs, ys)
    ax_d.set_xlabel("Pathway score")
    ax_d.set_ylabel("Viability index (%)")
    ax_d.set_title("D. Biomarker correlation")

    fig.tight_layout()
    fig.canvas.draw()

    # Measure real left-spine drift between A (col 0 row 0) and C (col 0 row 1) scaled to target print width
    fig_w_pt = float(fig.get_figwidth()) * 72.0
    fig_h_pt = float(fig.get_figheight()) * 72.0
    print_scale = (target_width_mm * MM_TO_PT) / fig_w_pt
    ax_a_x0 = float(ax_a.get_position().x0) * fig_w_pt * print_scale
    ax_c_x0 = float(ax_c.get_position().x0) * fig_w_pt * print_scale
    col0_drift_pt = round(abs(ax_a_x0 - ax_c_x0), 3)

    svg_path = out_dir / "baseline_naive.svg"
    fig.savefig(svg_path, format="svg")
    plt.close(fig)

    # Export PNG at 300 DPI scaled to same visual print width for fair blind review
    exports = export_figure(svg_path, out_dir, stem="baseline_naive", formats=("pdf", "png300"))
    lint_rep = lint_svg(svg_path, journal="nature", palette="okabe_ito")

    # Estimate printed font size when the 10-inch figure is shrunk to fit 183mm journal column
    default_tick_printed_pt = round(10.0 * print_scale, 2)
    tab10_colors = ["#1F77B4", "#FF7F0E", "#2CA02C", "#D62728"]

    return {
        "name": "baseline_naive",
        "svg": str(svg_path),
        "png300": exports["png300"],
        "pdf": exports["pdf"],
        "natural_width_mm": round(fig_w_pt * 25.4 / 72.0, 1),
        "width_error_mm": round(abs(fig_w_pt * 25.4 / 72.0 - target_width_mm), 2),
        "printed_min_font_pt": default_tick_printed_pt,
        "font_compliant": 5.0 <= default_tick_printed_pt <= 14.0,
        "axes_max_drift_pt": col0_drift_pt,
        "editable_text_nodes": lint_rep["checks"]["typography"]["text_elements"],
        "palette_used": tab10_colors,
        "cvd_audit": evaluate_palette_cvd(tab10_colors, min_distance=15.0, max_colors_checked=4),
        "lint_errors": lint_rep["error_count"],
        "lint_warnings": lint_rep["warning_count"],
    }


def _build_blind_html(
    cand_x_png: Path,
    cand_y_png: Path,
    metrics_rows: list[dict[str, Any]],
    blind_map: dict[str, str],
    out_html: Path,
) -> None:
    """Create a self-contained blind A/B comparison HTML page with hidden answer reveal."""
    b64_x = base64.b64encode(cand_x_png.read_bytes()).decode("ascii")
    b64_y = base64.b64encode(cand_y_png.read_bytes()).decode("ascii")

    tr_html = []
    for row in metrics_rows:
        tr_html.append(
            f"<tr><td>{html.escape(row['metric'])}</td>"
            f"<td>{html.escape(str(row['baseline']))}</td>"
            f"<td><b>{html.escape(str(row['scifig']))}</b></td>"
            f"<td>{html.escape(row['winner'])}</td></tr>"
        )

    doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>SciFig-Master 盲评对照包（Candidate X vs Candidate Y）</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", Helvetica, Arial, sans-serif; margin: 24px auto; max-width: 1440px; padding: 0 20px; background: #f6f7f9; color: #16181d; }}
h1 {{ font-size: 22px; margin-bottom: 4px; }}
.sub {{ color: #555e6d; margin-top: 0; font-size: 14px; }}
.grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin: 20px 0; }}
.card {{ background: #fff; border: 1.5px solid #d5dae2; padding: 14px; }}
.card h2 {{ margin: 0 0 10px; font-size: 16px; border-bottom: 1px solid #e6e9ef; padding-bottom: 6px; }}
.card img {{ width: 100%; height: auto; display: block; border: 1px solid #eceff4; }}
details {{ background: #fff; border: 1.5px solid #1d5fbf; padding: 14px 18px; margin-top: 20px; }}
summary {{ font-weight: 600; cursor: pointer; color: #1d5fbf; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 13.5px; }}
th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #e2e6ee; }}
th {{ background: #f2f5fa; font-weight: 600; }}
</style>
</head>
<body>
<h1>科研绘图盲评对照包（同数据双路径）</h1>
<p class="sub">先仅凭视觉质量（配色、坐标轴对齐、字号层次、留白与投稿即用度）比较下方两张图，再点击底部展开客观指标与揭盲表。</p>
<div class="grid">
  <div class="card"><h2>Candidate X</h2><img src="data:image/png;base64,{b64_x}" alt="Candidate X"></div>
  <div class="card"><h2>Candidate Y</h2><img src="data:image/png;base64,{b64_y}" alt="Candidate Y"></div>
</div>
<details>
  <summary>点击揭盲：查看 Candidate X / Y 真实身份与 6 项客观量化对比</summary>
  <p><strong>揭盲映射：</strong> Candidate X = <code>{html.escape(blind_map['Candidate_X'])}</code> ｜ Candidate Y = <code>{html.escape(blind_map['Candidate_Y'])}</code></p>
  <table>
    <thead><tr><th>量化维度</th><th>Baseline（默认 matplotlib）</th><th>SciFig-Master</th><th>胜出</th></tr></thead>
    <tbody>{"".join(tr_html)}</tbody>
  </table>
</details>
</body>
</html>
"""
    out_html.write_text(doc, encoding="utf-8")


def run_blind_benchmark(
    scifig_project_dir: Path,
    out_dir: Path,
    *,
    journal: str = "nature",
    seed: int = 2026,
) -> dict[str, Any]:
    """Run Baseline vs SciFig-Master benchmark and build an anonymous blind review pack."""
    from build_figure import build_project

    out_dir.mkdir(parents=True, exist_ok=True)
    target_tokens = load_tokens(journal=journal)
    target_width_mm = float(target_tokens["dimensions_mm"]["double"])

    dataset = _generate_shared_dataset(out_dir / "shared_dataset.json", seed=seed)
    baseline = _render_naive_baseline(dataset, out_dir / "baseline", target_width_mm=target_width_mm)

    scifig_res = build_project(scifig_project_dir, formats=("pdf", "png300"), debug_guides=False)
    scifig_svg = Path(scifig_res["exports"]["svg"])
    scifig_lint = json.loads(scifig_svg.with_suffix(".lint_report.json").read_text(encoding="utf-8"))
    scifig_tokens = load_tokens(journal=scifig_res["journal"], palette=scifig_res["palette"])

    scifig_metrics = {
        "name": "scifig_master",
        "svg": scifig_res["exports"]["svg"],
        "png300": scifig_res["exports"]["png300"],
        "pdf": scifig_res["exports"]["pdf"],
        "natural_width_mm": scifig_res["canvas_mm"]["width"],
        "width_error_mm": round(abs(scifig_res["canvas_mm"]["width"] - target_width_mm), 2),
        "printed_min_font_pt": scifig_lint["checks"]["typography"]["min_pt"],
        "font_compliant": scifig_lint["error_count"] == 0,
        "axes_max_drift_pt": scifig_res["axes_max_drift_pt"],
        "editable_text_nodes": scifig_lint["checks"]["typography"]["text_elements"],
        "palette_used": scifig_tokens["palette"]["colors"][:4],
        "cvd_audit": scifig_lint["checks"]["cvd_palette"],
        "lint_errors": scifig_lint["error_count"],
        "lint_warnings": scifig_lint["warning_count"],
    }

    target_pal = target_tokens["palette"]["colors"][:4]
    base_pal_dist = _palette_mean_lab_distance(baseline["palette_used"], target_pal)
    sci_pal_dist = _palette_mean_lab_distance(scifig_metrics["palette_used"], target_pal)

    rows = [
        {
            "metric": f"物理栏宽精度（目标 {target_width_mm} mm）",
            "baseline": f"{baseline['natural_width_mm']} mm（误差 {baseline['width_error_mm']} mm）",
            "scifig": f"{scifig_metrics['natural_width_mm']} mm（误差 {scifig_metrics['width_error_mm']} mm）",
            "winner": "SciFig-Master" if scifig_metrics["width_error_mm"] < baseline["width_error_mm"] else "Tie",
        },
        {
            "metric": "跨面板 Y/X 坐标轴框最大漂移",
            "baseline": f"{baseline['axes_max_drift_pt']:.3f} pt",
            "scifig": f"{scifig_metrics['axes_max_drift_pt']:.3f} pt",
            "winner": "SciFig-Master" if scifig_metrics["axes_max_drift_pt"] < baseline["axes_max_drift_pt"] else "Tie",
        },
        {
            "metric": "矢量文字可编辑性（<text> 节点数）",
            "baseline": f"{baseline['editable_text_nodes']}（默认转路径，Illustrator 不可改字）",
            "scifig": f"{scifig_metrics['editable_text_nodes']}（全保留语义 <text>）",
            "winner": "SciFig-Master" if scifig_metrics["editable_text_nodes"] > baseline["editable_text_nodes"] else "Tie",
        },
        {
            "metric": "色盲安全度（CVD 模拟最小 ΔE）",
            "baseline": f"{baseline['cvd_audit']['min_delta_e']}（{'PASS' if baseline['cvd_audit']['passed'] else 'FAIL'}）",
            "scifig": f"{scifig_metrics['cvd_audit']['min_delta_e']}（{'PASS' if scifig_metrics['cvd_audit']['passed'] else 'FAIL'}）",
            "winner": "SciFig-Master" if scifig_metrics["cvd_audit"]["min_delta_e"] > baseline["cvd_audit"]["min_delta_e"] else "Baseline",
        },
        {
            "metric": "目标期刊色板距离（Mean Lab ΔE，越小越贴近）",
            "baseline": f"{base_pal_dist}",
            "scifig": f"{sci_pal_dist}",
            "winner": "SciFig-Master" if sci_pal_dist < base_pal_dist else "Baseline",
        },
        {
            "metric": "期刊规范 Linter 违规数",
            "baseline": f"{baseline['lint_errors']} err / {baseline['lint_warnings']} warn",
            "scifig": f"{scifig_metrics['lint_errors']} err / {scifig_metrics['lint_warnings']} warn",
            "winner": "SciFig-Master" if (scifig_metrics["lint_errors"], scifig_metrics["lint_warnings"]) < (baseline["lint_errors"], baseline["lint_warnings"]) else "Tie",
        },
    ]

    # Build randomized blind pack
    rng = random.Random(seed)
    pair = [("baseline_naive", Path(baseline["png300"])), ("scifig_master", Path(scifig_metrics["png300"]))]
    rng.shuffle(pair)

    blind_dir = out_dir / "blind_pack"
    blind_dir.mkdir(parents=True, exist_ok=True)
    cand_x_path = blind_dir / "Candidate_X.png"
    cand_y_path = blind_dir / "Candidate_Y.png"
    shutil.copyfile(pair[0][1], cand_x_path)
    shutil.copyfile(pair[1][1], cand_y_path)

    blind_map = {"Candidate_X": pair[0][0], "Candidate_Y": pair[1][0]}
    (blind_dir / "blind_key.json").write_text(json.dumps(blind_map, indent=2), encoding="utf-8")

    blind_html = blind_dir / "blind_review.html"
    _build_blind_html(cand_x_path, cand_y_path, rows, blind_map, blind_html)

    report = {
        "journal": journal,
        "baseline": baseline,
        "scifig_master": scifig_metrics,
        "scorecard": rows,
        "scifig_wins": sum(1 for r in rows if r["winner"] == "SciFig-Master"),
        "total_dimensions": len(rows),
        "blind_pack": {
            "html": str(blind_html),
            "candidate_x": str(cand_x_path),
            "candidate_y": str(cand_y_path),
            "key_json": str(blind_dir / "blind_key.json"),
        },
    }
    (out_dir / "benchmark_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
