#!/usr/bin/env python3
"""CLI manager for SciFig-Master Aesthetic Theme Packs & paper_style.yaml locks."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scifig_core.theme import (
    create_theme_from_preset,
    list_themes,
    load_theme,
    register_theme,
)

PAPER_STYLE_TEMPLATE = """# Paper-Level Visual Style Lock ({paper_id})
# Pass to `load_theme(paper_style="{filename}")` so all manuscript figures share identical aesthetics.

paper_id: "{paper_id}"
theme: "{theme}"
journal: "{journal}"
palette: "okabe_ito"

entities:
  Ours:
    color: "{c0}"
    shape: "star"
    label: "Ours"
  BaselineA:
    color: "{c1}"
    shape: "circle"
    label: "Baseline A"
  BaselineB:
    color: "{c2}"
    shape: "diamond"
    label: "Baseline B"

overrides: {{}}
"""


def cmd_list(_args: argparse.Namespace) -> int:
    themes = list_themes()
    if not themes:
        print("No themes installed.")
        return 0
    print(f"Available SciFig-Master Theme Packs ({len(themes)}):")
    for t in themes:
        dna = "style_dna.md ✓" if t["has_style_dna"] else "no dna"
        tags = ", ".join(t["tags"][:5])
        print(f"  - {t['name']:24s} [{t['scope']:7s}] journal={t['base_journal']:6s} ({dna}) | {t['display_name']}")
        if tags:
            print(f"      tags: {tags}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    th = load_theme(args.name, paper_style=args.paper_style, tone=args.tone)
    cvd = th["cvd_audit"]
    tn = th["tone"]
    print(f"Theme       : {th['name']} — {th['display_name']}")
    print(f"Directory   : {th['theme_dir']}")
    print(f"Base Journal: {th['base_journal']} | Base Palette: {th['base_palette']}")
    print(f"Active Tone : {tn['name']} (chrome={tn['chrome_level']}, vividness={tn['vividness']}, whitespace={tn['whitespace']})")
    print(f"Series      : {', '.join(th['series'])}")
    print(f"CVD Audit   : {'PASS' if cvd['passed'] else 'WARN'} (min deltaE = {cvd['min_delta_e']})")
    if th.get("entities"):
        print("Locked Entities:")
        for k, v in th["entities"].items():
            print(f"  - {k}: {v}")
    if th.get("style_dna"):
        print("\n--- Style DNA ---")
        print(th["style_dna"].strip())
    return 0


def cmd_create(args: argparse.Namespace) -> int:
    dst = create_theme_from_preset(
        args.from_preset,
        name=args.name,
        base_theme=args.base_theme,
        display_name=args.display_name,
        style_notes=args.notes,
        force=args.force,
    )
    print(f"✓ Created local Theme Pack '{dst.name}' -> {dst}")
    print(f"  Edit {dst / 'style_dna.md'} to enrich layout & annotation rules.")
    return 0


def cmd_register(args: argparse.Namespace) -> int:
    dst = register_theme(
        args.source,
        name=args.name,
        style_dna_path=args.dna,
        force=args.force,
    )
    print(f"✓ Registered local Theme Pack '{dst.name}' -> {dst}")
    return 0


def cmd_init_paper(args: argparse.Namespace) -> int:
    th = load_theme(args.theme)
    out = Path(args.output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and not args.force:
        raise FileExistsError(f"{out} already exists. Pass --force to overwrite.")
    series = th["series"]
    content = PAPER_STYLE_TEMPLATE.format(
        paper_id=args.paper_id or out.stem,
        filename=out.name,
        theme=th["name"],
        journal=args.journal or th["base_journal"],
        c0=series[0],
        c1=series[1],
        c2=series[2],
    )
    out.write_text(content, encoding="utf-8")
    print(f"✓ Initialized paper style lock -> {out}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage SciFig-Master Aesthetic Theme Packs.")
    sub = parser.add_subparsers(dest="action", required=True)

    p_list = sub.add_parser("list", help="List all built-in and local Theme Packs")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Inspect a Theme Pack and its Style DNA")
    p_show.add_argument("name", help="Theme name (e.g. academic_pastel_clean)")
    p_show.add_argument("--paper-style", default=None, help="Optional paper_style.yaml to preview merged lock")
    p_show.add_argument("--tone", default=None, choices=("editorial", "balanced", "showcase"), help="Preview tone dial preset")
    p_show.set_defaults(func=cmd_show)

    p_create = sub.add_parser("create", help="Create a local Theme Pack from an extracted candidate_style.json")
    p_create.add_argument("name", help="New local theme name")
    p_create.add_argument("--from-preset", required=True, help="Path to candidate_style.json")
    p_create.add_argument("--base-theme", default="academic_pastel_clean", help="Base Theme Pack to inherit chrome from")
    p_create.add_argument("--display-name", default=None, help="Human-readable display name")
    p_create.add_argument("--notes", default=None, help="Extra Style DNA notes")
    p_create.add_argument("--force", action="store_true", help="Overwrite existing local theme")
    p_create.set_defaults(func=cmd_create)

    p_reg = sub.add_parser("register", help="Register a custom Theme Pack folder or theme.json locally")
    p_reg.add_argument("source", help="Path to theme directory or theme.json")
    p_reg.add_argument("--name", default=None, help="Override theme name")
    p_reg.add_argument("--dna", default=None, help="Optional path to style_dna.md")
    p_reg.add_argument("--force", action="store_true", help="Overwrite existing local theme")
    p_reg.set_defaults(func=cmd_register)

    p_paper = sub.add_parser("init-paper", help="Scaffold a paper_style.yaml entity-color lock for a manuscript")
    p_paper.add_argument("output", help="Target YAML path (e.g. projects/my_paper_style.yaml)")
    p_paper.add_argument("--theme", default="academic_pastel_clean", help="Theme Pack name")
    p_paper.add_argument("--journal", default=None, help="Journal override (ieee | nature)")
    p_paper.add_argument("--paper-id", default=None, help="Manuscript identifier")
    p_paper.add_argument("--force", action="store_true", help="Overwrite existing file")
    p_paper.set_defaults(func=cmd_init_paper)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
