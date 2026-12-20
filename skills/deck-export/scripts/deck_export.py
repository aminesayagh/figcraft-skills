#!/usr/bin/env python3
"""Export one deck of a FigCraft file as a single PDF or PowerPoint file.

    python3 deck_export.py FILE --row Y --list
    python3 deck_export.py FILE --row Y -o deck.pdf
    uv run -q --with python-pptx python deck_export.py FILE --row Y -o deck.pptx [--jpg 90] [--scale 1]

A deck is one row of slides on the first page: the top-level frames and instances
at height Y, from the slide whose name starts with "01" to the end of the row,
left to right. Components (the templates) are left out.

PDF: vector, from FigCraft's own export (small, text stays text).
PowerPoint: one full-slide picture per slide, PNG by default; --jpg QUALITY makes
the file several times smaller. The slide size follows the slides' ratio.
Reads the file on disk: unsaved changes in the window are not in the export.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ap = argparse.ArgumentParser(usage=__doc__)
ap.add_argument("file")
ap.add_argument("--row", type=float, required=True, help="y of the deck's row")
ap.add_argument("-o", "--out")
ap.add_argument("--list", action="store_true", help="only list the slides")
ap.add_argument("--scale", default="1", help="raster scale for PowerPoint")
ap.add_argument("--jpg", type=int, metavar="QUALITY", help="PowerPoint pictures as JPEG")
a = ap.parse_args()
if not a.list and not a.out:
    sys.exit("give -o OUT (.pdf or .pptx), or --list")

src = Path(a.file).resolve()
tmp = Path(tempfile.mkdtemp(prefix="deck-"))


def cli(*args):
    r = subprocess.run(["figcraft-cli", *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"figcraft-cli {args[0]} failed:\n{r.stderr or r.stdout}")
    return r.stdout


# Find the slides.
cli("convert", src, tmp / "doc.json")
doc = json.load(open(tmp / "doc.json"))
page = doc["pages"][0]
row = []
for v in doc["nodes"].values():
    t = v.get("transform")
    if v.get("parent") != page or not t or t[5] != a.row:
        continue
    if v.get("type") == "component" or (v.get("kind") or {}).get("type") == "component":
        continue
    row.append((t[4], v["id"], v.get("name", "")))
row.sort()
first = next((i for i, (_, _, name) in enumerate(row) if name.startswith("01")), None)
if first is None:
    sys.exit(f"no slide named '01 …' on the row y={a.row:g}")
slides = row[first:]
for n, (x, i, name) in enumerate(slides, 1):
    print(f"{n:2d}  {name}  (id {i}, x {x:g})")
if a.list:
    sys.exit(0)

out = Path(a.out).resolve()
out.parent.mkdir(parents=True, exist_ok=True)
ids = [i for _, i, _ in slides]

if out.suffix == ".pdf":
    script = tmp / "pdf.json"
    json.dump([{"command": "file.export",
                "params": {"ids": ids, "format": "pdf", "path": str(out)}}], open(script, "w"))
    cli("run", script, "--in", src)
    pages = len(re.findall(rb"/Type\s*/Page[^s]", out.read_bytes()))
elif out.suffix == ".pptx":
    from PIL import Image
    from pptx import Presentation
    from pptx.util import Emu

    pics = []
    for n, i in enumerate(ids, 1):
        png = tmp / f"{n:02d}.png"
        cli("export", src, "--node", i, "-o", png, "--scale", a.scale)
        if a.jpg:
            jpg = png.with_suffix(".jpg")
            Image.open(png).convert("RGB").save(jpg, quality=a.jpg)
            png = jpg
        pics.append(png)
    w, h = Image.open(pics[0]).size
    p = Presentation()
    p.slide_width = Emu(12192000)  # 13.333 in, PowerPoint's widescreen width
    p.slide_height = Emu(round(12192000 * h / w))
    for pic in pics:
        s = p.slides.add_slide(p.slide_layouts[6])  # blank layout
        s.shapes.add_picture(str(pic), 0, 0, p.slide_width, p.slide_height)
    p.save(out)
    pages = len(Presentation(out).slides)
else:
    sys.exit("OUT must end in .pdf or .pptx")

size = out.stat().st_size / 1e6
ok = pages == len(ids)
print(f"{'OK' if ok else 'MISMATCH'}  {out}  {pages}/{len(ids)} slides, {size:.1f} MB")
sys.exit(0 if ok else 1)
