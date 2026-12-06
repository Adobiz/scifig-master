<div align="center">

# SciFig-Master

**Publication-Grade Scientific Figure Framework for AI Agents**

*4-Stage Deterministic Skill State Machine · Physical-mm SVG/Matplotlib Toolchain · Reusable Aesthetic Theme Packs*

[![License: MIT](https://img.shields.io/badge/License-MIT-2563EB.svg?style=flat-square)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/Adobiz/scifig-master/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/Adobiz/scifig-master/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Agent Skills](https://img.shields.io/badge/Agent_Skill-Claude_Code_%7C_Antigravity_%7C_Cursor_%7C_Codex-0D9488.svg?style=flat-square)](skills/scifig-master/SKILL.md)
[![Journal Presets](https://img.shields.io/badge/Presets-Nature_%7C_IEEE_%7C_Custom-7C3AED.svg?style=flat-square)](skills/scifig-master/presets)
[![CVD Safe](https://img.shields.io/badge/Accessibility-CVD_Audited_(CIE_Lab)-16A34A.svg?style=flat-square)](skills/scifig-master/scripts/scifig_core/tokens.py)

[**English**](README.md) · [**简体中文**](README_CN.md)

[Features](#-why-scifig-master) · [Visual Gallery](#-visual-gallery) · [Architecture](#-4-stage-deterministic-architecture) · [Theme Packs](#-aesthetic-theme-packs--visual-dna) · [Quick Start](#-quick-start) · [CLI Reference](#-cli-reference)

<br/>

<img src="docs/assets/showcase_academic_pastel_clean.png" alt="SciFig-Master Academic Pastel Clean Theme Showcase" width="96%" />

<sub><i>Rendered deterministically at native IEEE double-column width (181.9 mm, 1:1 pt) using the built-in <code>academic_pastel_clean</code> Theme Pack — editable SVG text, STIX vector LaTeX math, half-violin raincloud component, and 0-error journal linting.</i></sub>

</div>

---

## ✨ Why SciFig-Master?

Inspired by [`ppt-master`](https://github.com/skills), **SciFig-Master** separates **AI semantic planning** from **deterministic physical-mm vector rendering** and **hard journal linting** — so your figures stay 100% reproducible when reviewers ask for new data, and 100% editable in Adobe Illustrator / Inkscape.

| Pain Point in Academic Plotting | Raw Matplotlib / AI Scripts | AI Image Generators (Raster) | **SciFig-Master** |
|---|---|---|---|
| **Exact journal column width** | Arbitrary `figsize` scaled in LaTeX -> shrunk fonts | Random aspect ratio, blurry pixels | Native **mm canvas** (`Nature` 89/120/183 mm, `IEEE` 88.9/181.9 mm), `1 user unit = 1 pt` |
| **Multi-panel axes alignment** | Misaligned plot boxes due to tick label lengths | Hallucinated axes & ticks | **2-pass `axes_bbox` sync** keeps cross-panel drift **≤ 0.05 pt** |
| **Editable typography & math** | Fonts outlined or broken `<tspan>` centering | Uneditable bitmap text | Editable `<text>` (`svg.fonttype='none'`) + **STIX LaTeX vector math** (`mathtex.py`) |
| **Consistent aesthetic across Figs. 1–N** | Every figure drifts in colors, padding & style | Non-deterministic per prompt | **Aesthetic Theme Packs** (`theme.json` + `style_dna.md`) + manuscript **`paper_style.yaml`** lock |
| **Publication QA** | Manual eyeball check before submission | Hallucinated values | Automated **Hard Journal Linter** (min font, min stroke, unique IDs, CVD Lab ΔE) + **300 DPI Visual Critic** |

---

## 🖼️ Visual Gallery

All showcase figures below are generated purely from synthetic scripts in [`examples/`](examples/) with **0 linter errors** and verified via `pytest`:

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/fig1_multipanel_nature.png" alt="Nature 4-panel data plot" />
      <br/><sub><b>Example 01 · Nature Double-Column Multi-Panel</b><br/>2-pass <code>axes_bbox</code> alignment (drift ≤ 0.05 pt) + shared legend + stats brackets</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/fig2_microscopy_roi_nature.png" alt="Microscopy ROI and scalebar" />
      <br/><sub><b>Example 02 · Microscopy Scalebar &amp; ROI Inset</b><br/>Declarative physical µm scale bar + auto-cropped ROI zoom + cross-panel connectors</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/fig3_timeseries_ci_ieee.png" alt="IEEE time series with CI" />
      <br/><sub><b>Example 03 · IEEE Time-Series &amp; Confidence Bands</b><br/>Native 181.9 mm width, Okabe-Ito CVD-safe bands &amp; significance annotations</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/showcase_nature_minimal.png" alt="Nature minimal theme switch" />
      <br/><sub><b>Example 04 · 1-Flag Theme Switch (<code>--theme nature_minimal</code>)</b><br/>Identical script switched from <code>academic_pastel_clean</code> to pure-white Nature editorial style</sub>
    </td>
  </tr>
</table>

---

## 🏗️ 4-Stage Deterministic Architecture

SciFig-Master runs as a strict **4-stage AI Skill state machine** paired with 12 modular Python engines under `skills/scifig-master/scripts/scifig_core/`:

```mermaid
flowchart LR
    U(["User Prompt & Raw Data"]) --> S1["Stage 1 · Planner<br/>figure_spec.yaml + Theme Pack"]
    S1 --> S2["Stage 2 · Panel Builder<br/>Physical-mm panel_*.svg + .meta.json"]
    S2 --> S3["Stage 3 · Compositor<br/>2-Pass axes_bbox Sync + &lt;defs&gt; Isolation"]
    S3 --> S4["Stage 4 · Linter &amp; Visual Critic<br/>Hard Journal Audit + 300 DPI Read"]
    S4 --> G{"0 Errors &amp;<br/>Visually Clean?"}
    G -- "Pass" --> OUT["Vector PDF · Editable SVG<br/>300/600 DPI PNG · 600 DPI TIFF"]
    G -. "Fix Upstream (Never Hand-Patch SVG)" .-> S2
```

### Core Toolchain Modules (`scifig_core/`)

| Module | Responsibility |
|---|---|
| `tokens.py` | Loads Nature / IEEE / local journal presets, physical mm↔pt math, and Viénot–CIE Lab CVD audits |
| `theme.py` | Manages **Aesthetic Theme Packs** (`theme.json` + `style_dna.md`), `paper_style.yaml` entity locks, and preset promotion |
| `chrome.py` | Reusable theme-driven SVG chrome: rounded panel cards, summary pills, pastel stage banners, alluvial ribbons, half-violin raincloud rows, and pure-vector UI icons (zero tofu glyphs) |
| `mathtex.py` | Tightly cropped, ID-isolated STIX LaTeX vector math embedder (`1:1` pt scale, immune to CairoSVG `<tspan>` bugs) |
| `plot_runtime.py` & `primitives.py` | Physical-mm Matplotlib runtime (`svg.fonttype='none'`), significance brackets, confidence bands, and jitter plots |
| `image_panel.py` | Microscopy/SEM panel engine with physical scale bars, channel labels, and auto-cropped ROI zoom panels |
| `compose_svg.py` | Deterministic SVG multi-panel compositor with `<defs>` ID prefixing and 2-pass `axes_bbox` alignment |
| `fig_linter.py` & `export_fig.py` | Hard journal compliance linter + one-command export to PDF, 300/600 DPI PNG, and 600 DPI LZW TIFF |
| `style_extract.py` & `benchmark_blind.py` | Reference corpus palette/typography extractor (zero primitive tracing) + anonymized A/B blind benchmark generator |

---

## 🎨 Aesthetic Theme Packs & Visual DNA

Want every figure across an entire manuscript — or across future papers — to share the exact same publication aesthetic?

Each Theme Pack bundles **three synchronized layers**:
1. **`theme.json`** — Machine-readable semantic tokens (card surfaces, header strips, summary pills, 3-stage pastel banners, CVD-safe series & modality colors, typography scale).
2. **`style_dna.md`** — Human + AI visual grammar card capturing layout discipline, whitespace rules, zoom-inset heuristics, and technical guardrails so AI agents never drift across sessions.
3. **`paper_style.yaml`** *(per manuscript)* — Cross-figure entity color/marker lock (e.g., locking `Ours`, `Full`, `Text`, `Audio`, `Vision` identically across Figs. 1–6).

```bash
# 1. Inspect installed Theme Packs (built-in: academic_pastel_clean, nature_minimal)
./scifig theme list
./scifig theme show academic_pastel_clean

# 2. Scaffold a manuscript-wide entity color lock
./scifig theme init-paper my_paper_style.yaml --theme academic_pastel_clean --journal ieee

# 3. Accumulate a brand-new aesthetic from reference figures (aggregate stats only)
./scifig extract ./ref_figs -o ./ext_out --name my_lab_style --base-journal nature
./scifig theme create my_lab_style --from-preset ./ext_out/candidate_style.json
```

---

## 🚀 Quick Start

### 1. Install as an Agent Skill (Claude Code · Antigravity · Cursor · Codex)

**Universal CLI (`skills.sh` — works across 30+ coding agents):**
```bash
npx skills add Adobiz/scifig-master
```

**Antigravity / Global `~/.agents/skills/` Symlink:**
```bash
git clone https://github.com/Adobiz/scifig-master.git
ln -s "$(pwd)/scifig-master/skills/scifig-master" ~/.agents/skills/scifig-master
```

**Claude Code Plugin Marketplace:**
```text
/plugin marketplace add Adobiz/scifig-master
/plugin install scifig-master@scifig-master
```

### 2. Set Up the Local Python Toolchain

> **macOS note:** CairoSVG requires system Cairo (`brew install cairo`). On Ubuntu/Debian: `sudo apt-get install libcairo2`.

```bash
cd scifig-master
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
chmod +x scifig
```

*(Or with standard Python: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`)*

### 3. Build Examples & Verify Tests

```bash
# Build all 3 declarative multi-panel templates
./scifig build examples/01_multipanel_nature --debug-guides
./scifig build examples/02_microscopy_roi_nature
./scifig build examples/03_timeseries_ci_ieee

# Render Example 04 under two different Theme Packs
.venv/bin/python examples/04_theme_pack_showcase/build_showcase.py \
  --theme academic_pastel_clean \
  --paper-style examples/04_theme_pack_showcase/paper_style.example.yaml
.venv/bin/python examples/04_theme_pack_showcase/build_showcase.py --theme nature_minimal

# Run the complete pytest verification suite (all tests self-contained)
.venv/bin/pytest -v tests/test_pipeline.py
```

---

## 🧰 CLI Reference

| Command | Purpose |
|---|---|
| `./scifig init <name> [--journal nature\|ieee] [--width single\|double] [--theme ...]` | Scaffold a new single-figure workspace with `figure_spec.yaml` & `spec_lock.md` |
| `./scifig build <project_dir> [--debug-guides] [--formats pdf,png300,png600,tiff600]` | End-to-end 2-pass build, SVG compose, hard journal lint, and multi-format export |
| `./scifig compose <figure_spec.yaml>` | Run SVG composition & `axes_bbox` alignment only |
| `./scifig lint <figure.svg> [--journal nature\|ieee]` | Audit any SVG against physical width, min font, min stroke, ID uniqueness & CVD rules |
| `./scifig export <figure.svg> [--formats pdf,png300,png600,tiff600]` | Compile SVG to publication vector PDF and 300/600 DPI raster deliverables |
| `./scifig extract <ref_figs...> -o <out_dir> --name <preset>` | Extract aggregate palette/typography tokens + CVD swatch sheet from reference figures |
| `./scifig register-preset <candidate_style.json> [--list]` | Register a reviewed journal preset locally under `presets/local/` |
| `./scifig theme <list\|show\|create\|register\|init-paper>` | Inspect, accumulate, register, and lock Aesthetic Theme Packs & `paper_style.yaml` |
| `./scifig benchmark <project_dir> -o <out_dir>` | Run anonymized A/B blind benchmark comparing naive Matplotlib vs SciFig-Master |

---

## 📂 Repository Structure

```text
scifig-master/
├── scifig                                 # Unified CLI wrapper
├── pyproject.toml & requirements.txt      # Python 3.10+ dependencies
├── .claude-plugin/marketplace.json        # Claude Code / Agent Skill marketplace manifest
├── .github/workflows/ci.yml               # GitHub Actions CI (Python 3.12 + Cairo + pytest)
├── skills/scifig-master/                  # Portable Agent Skill root
│   ├── SKILL.md                           # 4-stage AI state machine & engineering rules
│   ├── references/                        # On-demand stage playbooks (planner, data, image, compositor, critic, theme-pack)
│   ├── presets/
│   │   ├── journals/                      # nature.json, ieee.json
│   │   ├── palettes/                      # palettes.json (Okabe-Ito, NPG, IEEE, Tol Muted)
│   │   ├── themes/                        # academic_pastel_clean/, nature_minimal/ (theme.json + style_dna.md)
│   │   ├── local/                         # User-registered journal presets (gitignored)
│   │   └── local_themes/                  # User-accumulated Theme Packs (gitignored)
│   └── scripts/
│       ├── scifig_core/                   # 12 deterministic Python core modules
│       └── *.py                           # CLI entry scripts
├── examples/                              # 4 synthetic reproducible showcases (01–04)
├── docs/assets/                           # Curated README gallery previews
└── tests/test_pipeline.py                 # Self-contained end-to-end test suite
```

---

## 🛡️ Academic Integrity & Compliance

- **Zero Copyright Tracing**: `style_extract.py` computes only aggregate statistical parameters (CIE Lab palette clusters, stroke/font quantiles, whitespace ratios) — it never copies, traces, or exports graphical primitives from published papers.
- **100% Data Fidelity**: All error bars, confidence intervals, KDE rainclouds, and alluvial counts bind directly to source arrays in Python; no post-hoc visual faking.
- **MIT Licensed**: Free for academic and commercial research. See [`LICENSE`](LICENSE) and [`CONTRIBUTING.md`](CONTRIBUTING.md).
