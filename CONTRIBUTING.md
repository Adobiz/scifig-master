# Contributing to SciFig-Master

Contributions of new journal presets, Aesthetic Theme Packs, chart primitives, and linter rules are very welcome!

## 1. Adding a New Journal Preset
Create `skills/scifig-master/presets/journals/<journal>.json` following the schema of `nature.json` / `ieee.json` (`dimensions_mm`, `typography`, `strokes_pt`, `axes`, `markers`, `layout_mm`, `colors`, `export`), and verify with:

```bash
./scifig register-preset --list
```

## 2. Contributing a New Aesthetic Theme Pack
1. Create a folder `skills/scifig-master/presets/themes/<theme_name>/` containing:
   - `theme.json`: semantic surface/ink/stage/series/modality/chrome tokens (must pass `validate_theme_schema` and CVD deltaE checks).
   - `style_dna.md`: human + AI aesthetic grammar rules (layout principles, annotation discipline, anti-patterns).
2. Verify visually with Example 04:
   ```bash
   python3 examples/04_theme_pack_showcase/build_showcase.py --theme <theme_name>
   ```
3. Run the full test suite before opening a PR:
   ```bash
   pytest -v tests/test_pipeline.py
   ```

## 3. Copyright & Academic Integrity Boundary
- Never trace, copy, or bundle graphical primitives or unpublished data from published manuscripts.
- All example datasets and images committed to `examples/` must be synthetic or permissively licensed.
