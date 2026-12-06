"""STIX LaTeX math -> tight, ID-isolated vector SVG embedder.

Solves two chronic CairoSVG / multi-platform SVG pitfalls:
  1. Multi-<tspan> centered formulas piling on a single x-coordinate in CairoSVG.
  2. Missing-glyph tofu boxes for math symbols (empty set, arrows, stars, inequalities).

Every embedded equation is rendered via Matplotlib's STIX mathtext engine with
`svg.fonttype = 'path'`, tightly cropped in pt, ID-prefixed to guarantee zero
`<defs>` collisions, and mathematically centered at `(x, y)` in `1:1` pt scale.
"""

from __future__ import annotations

import io
import os
import re
from pathlib import Path

os.environ.setdefault(
    "MPLCONFIGDIR",
    str(Path(__file__).resolve().parents[4] / ".cache" / "matplotlib"),
)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from lxml import etree

from .primitives import SVG_NS, XLINK_NS, svg_el

URL_REF_RE = re.compile(r"url\(#([^)]+)\)")


def render_mathtex_svg(
    tex: str,
    *,
    fontsize_pt: float = 6.8,
    color: str = "#1B263B",
) -> tuple[etree._Element, float, float]:
    """Render a LaTeX or mixed prose+$math$ string to tight vector SVG `(root, width_pt, height_pt)`."""
    plt.rcParams.update(
        {
            "mathtext.fontset": "stix",
            "font.family": "STIXGeneral",
            "svg.fonttype": "path",
            "text.color": color,
        }
    )
    fig = plt.figure(figsize=(4.5, 0.9), dpi=72)
    fig.patch.set_alpha(0.0)
    fig.text(0.0, 0.0, tex, fontsize=fontsize_pt, color=color, ha="left", va="bottom")
    fig.canvas.draw()

    buf = io.BytesIO()
    fig.savefig(buf, format="svg", transparent=True, bbox_inches="tight", pad_inches=0.008)
    plt.close(fig)

    root = etree.fromstring(buf.getvalue())
    vb = [float(v) for v in root.get("viewBox", "0 0 10 10").split()]
    return root, vb[2], vb[3]


def embed_mathtex(
    parent: etree._Element,
    master_defs: etree._Element,
    tex: str,
    x: float,
    y: float,
    *,
    fontsize_pt: float = 6.8,
    color: str = "#1B263B",
    anchor: str = "middle",
    uid: str,
) -> tuple[float, float]:
    """Embed a STIX LaTeX equation centered vertically at `y` and anchored horizontally at `x`.

    Notes for Matplotlib mathtext compatibility:
      - Use `\\leq` / `\\geq` (not `\\le` / `\\ge`).
      - Put prose punctuation like `&` or hyphens outside `$...$` in mixed strings.
      - Use `^{*}` rather than `^\\star` for tighter superscript spacing in STIX.
    """
    mroot, mw, mh = render_mathtex_svg(tex, fontsize_pt=fontsize_pt, color=color)
    prefix = f"math_{uid}__"

    id_map: dict[str, str] = {}
    for el in mroot.iter():
        if not isinstance(el.tag, str):
            continue
        oid = el.get("id")
        if oid:
            nid = f"{prefix}{oid}"
            id_map[oid] = nid
            el.set("id", nid)

    def _rw_url(match: re.Match[str]) -> str:
        ref = match.group(1)
        return f"url(#{id_map.get(ref, ref)})"

    for el in mroot.iter():
        if not isinstance(el.tag, str):
            continue
        for k, v in list(el.attrib.items()):
            if "url(#" in v:
                el.set(k, URL_REF_RE.sub(_rw_url, v))
            elif k in ("href", f"{{{XLINK_NS}}}href") and v.startswith("#"):
                ref = v[1:]
                if ref in id_map:
                    el.set(k, f"#{id_map[ref]}")

    if anchor == "middle":
        tx = x - mw / 2.0
    elif anchor == "end":
        tx = x - mw
    else:
        tx = x
    ty = y - mh / 2.0

    holder = svg_el("g", {"id": f"eq-{uid}", "transform": f"translate({tx:.2f},{ty:.2f})"})
    for child in list(mroot):
        if not isinstance(child.tag, str):
            continue
        tag = etree.QName(child).localname
        if tag in ("metadata", "style"):
            continue
        if tag == "defs":
            for dch in list(child):
                master_defs.append(dch)
            continue
        # Remove opaque figure background patch if matplotlib emitted one
        if tag == "g" and (child.get("id") or "").endswith("figure_1"):
            for sub in list(child):
                if isinstance(sub.tag, str) and (sub.get("id") or "").endswith("patch_1"):
                    child.remove(sub)
        holder.append(child)

    parent.append(holder)
    return mw, mh
