# Aesthetic Theme Pack & Visual Reuse Playbook

Use this playbook whenever the user wants to **accumulate, switch, lock, or reuse a consistent scientific aesthetic** across multiple figures or papers.

## 1. Three-Layer Aesthetic Memory
Every Theme Pack under `presets/themes/<name>/` (built-in) or `presets/local_themes/<name>/` (user-accumulated) bundles:
1. **`theme.json`** — Machine-readable semantic tokens (`surfaces`, `ink`, `semantic`, `stages`, `series`, `modalities`, `chrome`, `anti_patterns`).
2. **`style_dna.md`** — Human + AI visual grammar card (layout patterns, whitespace rules, annotation discipline, technical guards).
3. **Optional `paper_style.yaml`** — Manuscript-level entity lock binding specific methods/modalities (e.g. `Ours`, `Full`, `Text`, `Audio`, `Vision`) to fixed hex colors and marker shapes across Figs. 1–N.

## 2. Dynamic Tone Control (`editorial` ↔ `balanced` ↔ `showcase`)
Avoid rigid "AI dashboard" artificiality by tuning three continuous `0.0–1.0` dials (or selecting a 1-word tone preset):

| Tone Preset | `chrome_level` | `vividness` | `whitespace` | Best For |
|---|---|---|---|---|
| **`editorial`** | `0.00` | `0.30` | `0.78` | *Nature / Science* print figures: frameless white paper, 85% neutral graphite + 1 hero accent, direct curve labeling |
| **`balanced`** | `0.25` | `0.55` | `0.55` | *NeurIPS / ACL / IEEE TPAMI*: crisp top hairline (no card boxes), clear hero vs. receded baselines, restrained semantic tint |
| **`showcase`** | `0.75` | `0.80` | `0.40` | System architectures, Graphical Abstracts & slide decks: structured pastel cards, summary pills & rich visual narrative |

```python
theme = load_theme("academic_pastel_clean", paper_style="paper_style.yaml", tone="editorial")
# Or fine-tune continuously:
theme = load_theme("academic_pastel_clean", chrome_level=0.15, vividness=0.45, whitespace=0.70)
```

## 3. Reusing an Existing Aesthetic (Zero Drift Across Figures)
1. Inspect installed Theme Packs:
   ```bash
   ./scifig theme list
   ./scifig theme show academic_pastel_clean
   ```
2. Read the theme's `style_dna.md` before planning Stage 1 or writing Stage 2 code.
3. For a multi-figure paper, scaffold one shared lock file:
   ```bash
   ./scifig theme init-paper projects/my_paper_style.yaml --theme academic_pastel_clean --journal ieee
   ```
4. In every figure script, load the theme + paper lock and use shared `chrome.py` & `mathtex.py` primitives:
   ```python
   from scifig_core.theme import load_theme, entity_color
   from scifig_core.chrome import create_themed_svg, draw_panel_card, draw_footer_bar
   from scifig_core.mathtex import embed_mathtex

   theme = load_theme("academic_pastel_clean", paper_style="projects/my_paper_style.yaml")
   ```

## 3. Accumulating a New Aesthetic From Reference Papers
1. Extract aggregate palette & typography tokens from reference figures (never tracing primitives):
   ```bash
   ./scifig extract ref_figs/ -o out_ext --name my_acl_style --base-journal ieee
   ```
2. Promote the reviewed `candidate_style.json` into a full local Theme Pack:
   ```bash
   ./scifig theme create my_acl_style --from-preset out_ext/candidate_style.json --base-theme academic_pastel_clean
   ```
3. Distill the layout grammar and anti-patterns observed in the reference figures into `presets/local_themes/my_acl_style/style_dna.md`.
4. Every future project can now select `--theme my_acl_style` and reproduce the same visual language immediately.
