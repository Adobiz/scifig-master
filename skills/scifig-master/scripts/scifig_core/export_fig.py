"""Multi-format publication compiler: editable SVG -> vector PDF, 300/600 DPI PNG, and LZW 600 DPI TIFF."""

from __future__ import annotations

import ctypes
import ctypes.util
import io
import os
from pathlib import Path
from typing import Any

from PIL import Image


def _bootstrap_cairo_library() -> None:
    """Ensure libcairo is discoverable on Apple Silicon / Intel macOS without manual DYLD hacks."""
    candidates = [
        "/opt/homebrew/lib/libcairo.2.dylib",
        "/opt/homebrew/opt/cairo/lib/libcairo.2.dylib",
        "/usr/local/lib/libcairo.2.dylib",
        "/usr/local/opt/cairo/lib/libcairo.2.dylib",
    ]
    found_path = None
    for path in candidates:
        if os.path.exists(path):
            found_path = path
            break

    if not found_path:
        return

    lib_dir = str(Path(found_path).parent)
    cur_fb = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
    if lib_dir not in cur_fb.split(":"):
        os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = f"{lib_dir}:{cur_fb}" if cur_fb else lib_dir

    # Patch ctypes.util.find_library for cairocffi if standard lookup returns None
    orig_find = ctypes.util.find_library

    def _patched_find(name: str) -> str | None:
        res = orig_find(name)
        if res:
            return res
        if name in ("cairo", "cairo-2", "libcairo", "libcairo-2"):
            return found_path
        return None

    ctypes.util.find_library = _patched_find  # type: ignore[assignment]
    try:
        ctypes.CDLL(found_path)
    except OSError:
        pass


def export_figure(
    svg_path: str | Path,
    out_dir: str | Path,
    *,
    stem: str | None = None,
    formats: tuple[str, ...] = ("pdf", "png300", "png600", "tiff600"),
) -> dict[str, Any]:
    """Compile a master SVG into vector PDF and publication-grade high-DPI rasters."""
    _bootstrap_cairo_library()
    import cairosvg  # Imported after libcairo discovery

    svg_p = Path(svg_path)
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    base = stem or svg_p.stem
    svg_bytes = svg_p.read_bytes()

    outputs: dict[str, str] = {"svg": str(svg_p)}

    if "pdf" in formats:
        pdf_path = out_root / f"{base}.pdf"
        cairosvg.svg2pdf(bytestring=svg_bytes, write_to=str(pdf_path))
        outputs["pdf"] = str(pdf_path)

    # CairoSVG renders SVG at 96 CSS DPI by default -> scale = target_dpi / 96.0
    if "png300" in formats:
        png300_path = out_root / f"{base}_300dpi.png"
        raw300 = cairosvg.svg2png(bytestring=svg_bytes, scale=300.0 / 96.0)
        with Image.open(io.BytesIO(raw300)) as im:
            im.save(png300_path, format="PNG", dpi=(300, 300))
        outputs["png300"] = str(png300_path)

    png600_bytes: bytes | None = None
    if "png600" in formats or "tiff600" in formats:
        png600_bytes = cairosvg.svg2png(bytestring=svg_bytes, scale=600.0 / 96.0)

    if "png600" in formats and png600_bytes is not None:
        png600_path = out_root / f"{base}_600dpi.png"
        with Image.open(io.BytesIO(png600_bytes)) as im:
            im.save(png600_path, format="PNG", dpi=(600, 600))
        outputs["png600"] = str(png600_path)

    if "tiff600" in formats and png600_bytes is not None:
        tiff_path = out_root / f"{base}_600dpi.tiff"
        with Image.open(io.BytesIO(png600_bytes)) as im:
            im.convert("RGB").save(
                tiff_path,
                format="TIFF",
                compression="tiff_lzw",
                dpi=(600, 600),
            )
        outputs["tiff600"] = str(tiff_path)

    return outputs
