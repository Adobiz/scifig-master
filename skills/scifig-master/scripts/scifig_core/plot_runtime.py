"""Token-driven matplotlib plotting runtime with data bindings and axes_bbox metadata export."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Sequence

import matplotlib
matplotlib.use("Agg")  # Headless deterministic rendering
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
import numpy as np

from .tokens import MM_TO_INCH, MM_TO_PT, PT_TO_MM


def apply_tokens(tokens: dict[str, Any]) -> None:
    """Inject journal + palette style tokens directly into matplotlib.rcParams."""
    typo = tokens["typography"]
    strokes = tokens["strokes_pt"]
    axes_cfg = tokens["axes"]
    colors = tokens["colors"]
    pal = tokens["palette"]["colors"]

    plt.rcdefaults()
    matplotlib.rcParams.update(
        {
            # Editable vector typography (NEVER outline text in SVG)
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "font.family": typo["font_family"],
            "font.sans-serif": typo["font_sans"],
            "font.serif": typo["font_serif"],
            "mathtext.fontset": "stix" if typo["font_family"] == "serif" else "dejavusans",
            "font.size": typo["axis_label_pt"],
            "axes.titlesize": typo["title_pt"],
            "axes.titleweight": "normal",
            "axes.titlepad": 4.0,
            "axes.labelsize": typo["axis_label_pt"],
            "axes.labelpad": axes_cfg["label_pad_pt"],
            "axes.labelcolor": colors["ink"],
            "xtick.labelsize": typo["tick_label_pt"],
            "ytick.labelsize": typo["tick_label_pt"],
            "xtick.color": colors["ink"],
            "ytick.color": colors["ink"],
            "xtick.direction": axes_cfg["tick_direction"],
            "ytick.direction": axes_cfg["tick_direction"],
            "xtick.major.size": axes_cfg["tick_length_pt"],
            "ytick.major.size": axes_cfg["tick_length_pt"],
            "xtick.major.width": axes_cfg["tick_width_pt"],
            "ytick.major.width": axes_cfg["tick_width_pt"],
            "xtick.major.pad": axes_cfg["tick_pad_pt"],
            "ytick.major.pad": axes_cfg["tick_pad_pt"],
            "axes.linewidth": strokes["axis"],
            "axes.edgecolor": colors["axis"],
            "axes.spines.top": axes_cfg["top_spine"],
            "axes.spines.right": axes_cfg["right_spine"],
            "axes.grid": axes_cfg["grid"],
            "grid.color": colors["grid"],
            "grid.alpha": axes_cfg["grid_alpha"],
            "grid.linewidth": axes_cfg["grid_linewidth_pt"],
            "grid.linestyle": "--",
            "axes.axisbelow": True,
            "axes.prop_cycle": matplotlib.cycler(color=pal),
            "lines.linewidth": strokes["data_line"],
            "lines.markersize": tokens["markers"]["size_pt"],
            "lines.markeredgewidth": tokens["markers"]["edge_width_pt"],
            "legend.fontsize": typo["legend_pt"],
            "legend.frameon": False,
            "legend.handlelength": 1.6,
            "legend.handletextpad": 0.45,
            "legend.columnspacing": 0.9,
            "legend.borderaxespad": 0.3,
            "figure.facecolor": "none",
            "axes.facecolor": colors["background"],
            "savefig.facecolor": "none",
            "savefig.edgecolor": "none",
            "text.color": colors["ink"],
        }
    )


def _read_sync_margins(panel_id: str) -> dict[str, float] | None:
    """Optional pass-2 margin lock written by build_figure.py for 0.01pt axes alignment."""
    sync_path = os.environ.get("SCIFIG_SYNC_FILE")
    if not sync_path:
        return None
    p = Path(sync_path)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data.get("panels", {}).get(panel_id)
    except Exception:
        return None


def load_panel_context(panel_id: str) -> tuple[dict[str, Any], dict[str, Any], Path, Path]:
    """Load (tokens, slot_geometry, out_svg_path, project_dir) injected by build_figure.py."""
    import yaml

    from .compose_svg import compute_layout
    from .tokens import load_tokens

    spec_path = Path(os.environ["SCIFIG_SPEC_FILE"])
    panels_dir = Path(os.environ["SCIFIG_PANELS_DIR"])
    project_dir = Path(os.environ.get("SCIFIG_PROJECT_DIR", str(spec_path.parent)))

    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    tokens = load_tokens(
        journal=spec.get("journal", "nature"),
        palette=spec.get("palette"),
        overrides=spec.get("token_overrides"),
    )
    layout_env = os.environ.get("SCIFIG_LAYOUT_FILE")
    if layout_env and Path(layout_env).exists():
        layout = json.loads(Path(layout_env).read_text(encoding="utf-8"))
    else:
        layout = compute_layout(spec, tokens)

    if panel_id not in layout["slots"]:
        raise KeyError(f"Panel '{panel_id}' not found in figure_spec.yaml slots.")
    slot = layout["slots"][panel_id]
    out_svg = panels_dir / f"panel_{panel_id}.svg"
    return tokens, slot, out_svg, project_dir


def create_panel_figure(
    width_mm: float,
    height_mm: float,
    tokens: dict[str, Any],
    *,
    panel_id: str | None = None,
    nrows: int = 1,
    ncols: int = 1,
    **subplot_kw: Any,
) -> tuple[Figure, Any]:
    """Create a physical-mm figure configured with journal tokens and optional pass-2 margin sync."""
    apply_tokens(tokens)
    sync = _read_sync_margins(panel_id) if (panel_id and nrows == 1 and ncols == 1) else None
    use_constrained = sync is None

    fig, axes = plt.subplots(
        nrows=nrows,
        ncols=ncols,
        figsize=(width_mm * MM_TO_INCH, height_mm * MM_TO_INCH),
        layout="constrained" if use_constrained else None,
        **subplot_kw,
    )
    if use_constrained:
        try:
            fig.get_layout_engine().set(w_pad=2.0 / 72.0, h_pad=2.0 / 72.0, hspace=0.04, wspace=0.04)
        except Exception:
            pass
    elif sync is not None:
        fig.subplots_adjust(
            left=sync["left"],
            right=sync["right"],
            bottom=sync["bottom"],
            top=sync["top"],
        )
    return fig, axes


# ---------------------------------------------------------------------------
# Token-Driven Data Bindings (Live in Data Coordinates!)
# ---------------------------------------------------------------------------

def plot_line_with_band(
    ax: Axes,
    x: Sequence[float],
    mean: Sequence[float],
    low: Sequence[float],
    high: Sequence[float],
    *,
    label: str | None = None,
    color: str | None = None,
    tokens: dict[str, Any],
    linestyle: str = "-",
    marker: str | None = None,
    markevery: int | None = None,
    zorder: int = 3,
) -> dict[str, Any]:
    """Plot a publication-ready mean curve with translucent confidence/error band."""
    x_arr = np.asarray(x, dtype=float)
    m_arr = np.asarray(mean, dtype=float)
    lo_arr = np.asarray(low, dtype=float)
    hi_arr = np.asarray(high, dtype=float)

    lw = float(tokens["strokes_pt"]["data_line"])
    alpha = float(tokens["markers"]["ci_alpha"])
    line_kw: dict[str, Any] = {
        "linewidth": lw,
        "linestyle": linestyle,
        "label": label,
        "zorder": zorder,
    }
    if color:
        line_kw["color"] = color
    if marker:
        line_kw["marker"] = marker
        line_kw["markersize"] = tokens["markers"]["size_pt"]
        line_kw["markeredgecolor"] = tokens["colors"]["background"]
        line_kw["markeredgewidth"] = tokens["markers"]["edge_width_pt"]
        if markevery is not None:
            line_kw["markevery"] = markevery

    (line,) = ax.plot(x_arr, m_arr, **line_kw)
    used_color = line.get_color()
    ax.fill_between(
        x_arr,
        lo_arr,
        hi_arr,
        color=used_color,
        alpha=alpha,
        linewidth=0.0,
        zorder=zorder - 1,
    )
    dash_map = {"--": "4,2", ":": "1.5,1.5", "-.": "4,1.5,1,1.5"}
    return {
        "label": label or "",
        "color": used_color,
        "kind": "line",
        "band": True,
        "marker": marker or None,
        "dasharray": dash_map.get(linestyle),
    }


def plot_grouped_bars_with_points(
    ax: Axes,
    labels: Sequence[str],
    samples_by_group: Sequence[Sequence[float]],
    tokens: dict[str, Any],
    *,
    colors: Sequence[str] | None = None,
    bar_width: float = 0.56,
    show_points: bool = True,
    error_type: str = "sem",
    jitter: float = 0.09,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, list[dict[str, Any]]]:
    """Plot bars + error bars + individual jittered observations (Nature/Cell gold standard)."""
    rng = np.random.default_rng(seed)
    pal = list(colors) if colors else list(tokens["palette"]["colors"])
    xs = np.arange(len(labels), dtype=float)
    means = np.array([float(np.mean(g)) for g in samples_by_group])
    if error_type == "sd":
        errs = np.array([float(np.std(g, ddof=1)) if len(g) > 1 else 0.0 for g in samples_by_group])
    else:
        errs = np.array(
            [float(np.std(g, ddof=1) / np.sqrt(len(g))) if len(g) > 1 else 0.0 for g in samples_by_group]
        )

    bar_colors = [pal[i % len(pal)] for i in range(len(labels))]
    ax.bar(
        xs,
        means,
        width=bar_width,
        color=bar_colors,
        alpha=0.78,
        edgecolor=tokens["colors"]["ink"],
        linewidth=tokens["strokes_pt"]["thin"],
        zorder=2,
    )
    ax.errorbar(
        xs,
        means,
        yerr=errs,
        fmt="none",
        ecolor=tokens["colors"]["ink"],
        elinewidth=tokens["markers"]["error_line_pt"],
        capsize=tokens["markers"]["error_cap_pt"],
        capthick=tokens["markers"]["error_line_pt"],
        zorder=4,
    )
    if show_points:
        for i, vals in enumerate(samples_by_group):
            v_arr = np.asarray(vals, dtype=float)
            dx = rng.uniform(-jitter, jitter, size=len(v_arr))
            ax.scatter(
                xs[i] + dx,
                v_arr,
                s=(tokens["markers"]["size_pt"] * 0.85) ** 2,
                color=tokens["colors"]["background"],
                edgecolor=tokens["colors"]["ink"],
                linewidth=0.55,
                zorder=5,
            )

    ax.set_xticks(xs)
    ax.set_xticklabels(labels)
    legend_items = [{"label": lbl, "color": col, "kind": "bar"} for lbl, col in zip(labels, bar_colors)]
    return means, errs, legend_items


def format_p_value(p_value: float) -> str:
    if p_value < 0.001:
        return "***"
    if p_value < 0.01:
        return "**"
    if p_value < 0.05:
        return "*"
    return "ns"


def add_significance_bracket(
    ax: Axes,
    x1: float,
    x2: float,
    y: float,
    *,
    p_value: float | None = None,
    text: str | None = None,
    tokens: dict[str, Any],
    tip_frac: float = 0.032,
    text_pad_frac: float = 0.014,
) -> None:
    """Draw a data-coordinate statistical significance bracket with auto y-limit headroom."""
    label = text if text is not None else (format_p_value(p_value) if p_value is not None else "*")
    y0, y1 = ax.get_ylim()
    span = (y1 - y0) or 1.0
    tip = span * tip_frac
    pad = span * text_pad_frac

    required_top = y + tip + pad + span * 0.09
    if required_top > y1:
        ax.set_ylim(y0, required_top)
        y0, y1 = ax.get_ylim()
        span = y1 - y0
        tip = span * tip_frac
        pad = span * text_pad_frac

    lw = max(float(tokens["strokes_pt"]["thin"]), 0.55)
    color = tokens["colors"]["ink"]
    ax.plot(
        [x1, x1, x2, x2],
        [y, y + tip, y + tip, y],
        color=color,
        linewidth=lw,
        clip_on=False,
        zorder=6,
    )
    is_stars = set(label) == {"*"}
    font_pt = float(tokens["typography"]["annotation_pt"]) + (1.0 if is_stars else 0.0)
    ax.text(
        (x1 + x2) / 2.0,
        y + tip + pad,
        label,
        ha="center",
        va="bottom",
        fontsize=font_pt,
        fontweight="bold" if is_stars else "normal",
        color=color,
        clip_on=False,
        zorder=6,
    )


def plot_heatmap_with_colorbar(
    fig: Figure,
    ax: Axes,
    matrix: np.ndarray,
    xlabels: Sequence[str],
    ylabels: Sequence[str],
    tokens: dict[str, Any],
    *,
    cmap: str = "viridis",
    cbar_label: str = "",
    vmin: float | None = None,
    vmax: float | None = None,
    annotate: bool = False,
    fmt: str = ".2f",
) -> Any:
    """Plot a perceptually uniform heatmap with crisp thin colorbar."""
    im = ax.imshow(matrix, cmap=cmap, aspect="auto", vmin=vmin, vmax=vmax)
    ax.set_xticks(np.arange(len(xlabels)))
    ax.set_xticklabels(xlabels)
    ax.set_yticks(np.arange(len(ylabels)))
    ax.set_yticklabels(ylabels)
    # Show full frame around heatmaps cleanly
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(tokens["strokes_pt"]["thin"])

    if annotate:
        lo = float(np.nanmin(matrix)) if vmin is None else vmin
        hi = float(np.nanmax(matrix)) if vmax is None else vmax
        mid = (lo + hi) / 2.0
        for r in range(matrix.shape[0]):
            for c in range(matrix.shape[1]):
                val = float(matrix[r, c])
                txt_col = "#FFFFFF" if val < mid else "#111111"
                ax.text(
                    c,
                    r,
                    format(val, fmt),
                    ha="center",
                    va="center",
                    fontsize=max(tokens["typography"]["min_font_pt"], tokens["typography"]["tick_label_pt"] - 0.5),
                    color=txt_col,
                )

    cbar = fig.colorbar(im, ax=ax, fraction=0.055, pad=0.04, shrink=0.92)
    cbar.outline.set_linewidth(tokens["strokes_pt"]["thin"])
    cbar.ax.tick_params(labelsize=tokens["typography"]["tick_label_pt"], width=tokens["axes"]["tick_width_pt"], length=2.0)
    if cbar_label:
        cbar.set_label(cbar_label, fontsize=tokens["typography"]["axis_label_pt"])
    return im


def save_panel(
    fig: Figure,
    primary_ax: Axes,
    out_svg_path: str | Path,
    panel_id: str,
    tokens: dict[str, Any],
    *,
    legend_items: list[dict[str, Any]] | None = None,
    extra_meta: dict[str, Any] | None = None,
) -> Path:
    """Save panel SVG at exact physical mm and write axes_bbox_pt metadata for exact alignment."""
    out_svg = Path(out_svg_path)
    out_svg.parent.mkdir(parents=True, exist_ok=True)

    # Finalize constrained layout before reading axes geometry
    fig.canvas.draw()

    fig_w_pt = float(fig.get_figwidth()) * 72.0
    fig_h_pt = float(fig.get_figheight()) * 72.0
    bb = primary_ax.get_position()

    # Convert matplotlib bottom-left normalized coords -> SVG top-left pt coords
    axes_bbox_pt = {
        "x0": round(float(bb.x0) * fig_w_pt, 3),
        "y0": round((1.0 - float(bb.y1)) * fig_h_pt, 3),
        "x1": round(float(bb.x1) * fig_w_pt, 3),
        "y1": round((1.0 - float(bb.y0)) * fig_h_pt, 3),
    }
    gutters_pt = {
        "left": round(axes_bbox_pt["x0"], 3),
        "right": round(fig_w_pt - axes_bbox_pt["x1"], 3),
        "top": round(axes_bbox_pt["y0"], 3),
        "bottom": round(fig_h_pt - axes_bbox_pt["y1"], 3),
    }

    fig.savefig(
        out_svg,
        format="svg",
        transparent=True,
        bbox_inches=None,
    )
    plt.close(fig)

    meta = {
        "panel_id": panel_id,
        "kind": "data",
        "width_pt": round(fig_w_pt, 3),
        "height_pt": round(fig_h_pt, 3),
        "width_mm": round(fig_w_pt * PT_TO_MM, 3),
        "height_mm": round(fig_h_pt * PT_TO_MM, 3),
        "axes_bbox_pt": axes_bbox_pt,
        "gutters_pt": gutters_pt,
        "margins_frac": {
            "left": round(float(bb.x0), 5),
            "right": round(float(bb.x1), 5),
            "bottom": round(float(bb.y0), 5),
            "top": round(float(bb.y1), 5),
        },
        "legend_items": legend_items or [],
        "extra": extra_meta or {},
    }
    meta_path = out_svg.with_suffix(".meta.json")
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_svg
