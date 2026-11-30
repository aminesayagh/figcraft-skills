#!/usr/bin/env python3
"""Render layers of two .figcraft files and compare the pixels. Reads only.

  compare.py BEFORE AFTER [ID ...]     (no id: every top-level layer of BEFORE)
"""
import json, os, subprocess, sys, tempfile, zipfile
from PIL import Image, ImageChops


def tops(path):
    nodes = json.loads(zipfile.ZipFile(path).read("document.json"))["nodes"]
    return {str(c): nodes[str(c)]["name"] for n in nodes.values() if n["type"] == "page" and n["name"] != "Library components"
            for c in n.get("children", [])}


def render(path, i, out):
    subprocess.run(["figcraft-cli", "export", path, "--node", i, "-o", out, "--scale", "1"], capture_output=True)
    return Image.open(out).convert("RGBA") if os.path.exists(out) else None


def main(before, after, *ids):
    names, bad = tops(before), 0
    with tempfile.TemporaryDirectory() as d:
        for i in ids or names:
            a, b = render(before, i, f"{d}/a{i}.png"), render(after, i, f"{d}/b{i}.png")
            if a is None and b is None:
                same = "not rendered (check by hand)"
            elif a is None or b is None:
                same = "MISSING in one file"
            elif a.size != b.size:
                same = f"SIZE {a.size} -> {b.size}"
            else:
                # getbbox on RGBA ignores pixels whose alpha is unchanged, so look at the colours too
                box = ImageChops.difference(a, b).getbbox(alpha_only=False)
                same = f"DIFFERENT in {box}" if box else "same"
            if same != "same":
                bad += 1
                print(i, names.get(i, "?"), same)
    print(f"{len(ids or names)} layers compared, {bad} not the same")
    sys.exit(bad > 0)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
