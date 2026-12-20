#!/usr/bin/env python3
"""List the pattern sets made by the style-patterns skill, and say which are ready.

    python3 list_patterns.py [ROOT ...]        (default ROOT: ~/projects)

A pattern set is a folder with a style.yaml and a formats/ folder.
READY: every file passes the schema, the style has at least one pattern,
and the format has a canvas and a grid with columns.
"""
import subprocess
import sys
from pathlib import Path

import yaml

VALIDATE = Path.home() / ".claude/skills/style-patterns/scripts/validate.py"
roots = [Path(r).expanduser() for r in sys.argv[1:]] or [Path.home() / "projects"]

found = 0
for root in roots:
    for style in sorted(root.rglob("style.yaml")):
        folder = style.parent
        if any(p in (".git", "node_modules") for p in style.parts) or not (folder / "formats").is_dir():
            continue  # another tool's style.yaml
        formats = sorted((folder / "formats").glob("*.yaml"))
        found += 1
        files = [style, *formats]
        check = subprocess.run([sys.executable, str(VALIDATE), *map(str, files)],
                               capture_output=True, text=True)
        s = yaml.safe_load(open(style)) or {}
        print(f"{folder}")
        print(f"  style: {s.get('name', '?')}, {len(s.get('patterns') or [])} patterns, "
              f"{len(s.get('declined') or [])} declined")
        for f in formats:
            d = yaml.safe_load(open(f)) or {}
            c, g = d.get("canvas") or {}, d.get("grid") or {}
            ready = check.returncode == 0 and s.get("patterns") and c and g.get("columns")
            base = (d.get("base") or {}).get("component", "no base")
            print(f"  {'READY ' if ready else 'NOT READY'}  format {d.get('format', f.stem)}: "
                  f"{c.get('width', '?')}x{c.get('height', '?')}, {g.get('columns', '?')} columns, "
                  f"{len(d.get('rules') or [])} rules, {len(d.get('templates') or [])} templates, "
                  f"base: {base}  ({f.name})")
        if not formats:
            print("  NOT READY  formats/ is empty")
        for line in check.stdout.splitlines():
            if line.startswith("ERR"):
                print("  " + line)
if not found:
    print("No pattern set found (no style.yaml under " + ", ".join(map(str, roots)) + ").")
    print("Make one with the style-patterns skill first.")
