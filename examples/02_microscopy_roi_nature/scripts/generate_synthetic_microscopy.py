#!/usr/bin/env python3
"""Generate an original, deterministic 3-channel fluorescence microscopy image (DAPI / F-actin / TOM20)."""

from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


def generate_cells_image(out_path: Path, size: int = 1024, seed: int = 2026) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        return

    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    ch_dapi = np.zeros((size, size), dtype=np.float32)   # Blue/Cyan nuclei
    ch_actin = np.zeros((size, size), dtype=np.float32)  # Green cytoskeleton filaments
    ch_mito = np.zeros((size, size), dtype=np.float32)   # Magenta mitochondrial network & puncta

    # Place ~14 realistic cells, with a rich cluster inside the ROI [0.42..0.72, 0.30..0.60]
    centers = [
        (560, 445), (620, 495), (510, 490),  # Inside ROI
        (210, 220), (350, 280), (790, 240), (830, 520),
        (260, 620), (420, 760), (690, 770), (850, 820),
        (180, 840), (540, 175), (305, 450),
    ]

    for cx, cy in centers:
        ang = rng.uniform(0, np.pi)
        rx = rng.uniform(36, 54)
        ry = rng.uniform(26, 40)
        dx = xx - cx
        dy = yy - cy
        u = dx * np.cos(ang) + dy * np.sin(ang)
        v = -dx * np.sin(ang) + dy * np.cos(ang)

        # Nucleus (DAPI) with subtle nucleoli texture
        nuc_r2 = (u / rx) ** 2 + (v / ry) ** 2
        nuc = np.clip(1.0 - nuc_r2, 0.0, 1.0) ** 0.75
        ch_dapi += nuc * rng.uniform(0.75, 1.05)

        # Cytoplasmic actin halo & stress fibers
        cyto_r2 = (u / (rx * 2.45)) ** 2 + (v / (ry * 2.35)) ** 2
        cyto_mask = np.exp(-cyto_r2 * 1.15) * (1.0 - 0.55 * np.exp(-nuc_r2 * 1.8))
        stripe = 0.5 + 0.5 * np.sin((u * 0.16 + v * 0.05) + rng.uniform(0, 6.28))
        ch_actin += cyto_mask * (0.35 + 0.55 * stripe**2)

        # Mitochondrial puncta & tubular clusters around perinuclear zone
        n_puncta = rng.integers(32, 52)
        for _ in range(n_puncta):
            rad = rng.uniform(1.08, 2.05)
            theta = rng.uniform(0, 2 * np.pi)
            px = cx + rad * rx * np.cos(theta) * np.cos(ang) - rad * ry * np.sin(theta) * np.sin(ang)
            py = cy + rad * rx * np.cos(theta) * np.sin(ang) + rad * ry * np.sin(theta) * np.cos(ang)
            ix, iy = int(round(px)), int(round(py))
            if 10 <= ix < size - 10 and 10 <= iy < size - 10:
                ch_mito[iy - 2 : iy + 3, ix - 2 : ix + 3] += rng.uniform(0.55, 1.25)

    # Realistic optical PSF blur & camera shot noise
    ch_dapi = gaussian_filter(ch_dapi, sigma=2.8)
    ch_actin = gaussian_filter(ch_actin, sigma=2.2)
    ch_mito = gaussian_filter(ch_mito, sigma=2.0)

    # Normalize & map to publication-grade pseudocolors (Cyan / Green / Magenta)
    ch_dapi = np.clip(ch_dapi / (np.percentile(ch_dapi, 99.6) + 1e-6), 0, 1)
    ch_actin = np.clip(ch_actin / (np.percentile(ch_actin, 99.5) + 1e-6), 0, 1)
    ch_mito = np.clip(ch_mito / (np.percentile(ch_mito, 99.7) + 1e-6), 0, 1)

    noise = rng.normal(0.03, 0.014, size=(size, size, 3)).astype(np.float32)
    r = 0.12 * ch_dapi + 0.18 * ch_actin + 0.96 * ch_mito
    g = 0.68 * ch_dapi + 0.88 * ch_actin + 0.24 * ch_mito
    b = 0.98 * ch_dapi + 0.26 * ch_actin + 0.80 * ch_mito

    rgb = np.stack([r, g, b], axis=-1) + noise
    rgb_u8 = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(rgb_u8, mode="RGB").save(out_path, format="PNG")


if __name__ == "__main__":
    generate_cells_image(Path("images/cells_merge.png"))
