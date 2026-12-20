#!/usr/bin/env python3
"""The exact lines of a format's grid, to place every part of a template on them.

    python3 grid.py formats/slide.yaml              every column's left and right edge
    python3 grid.py formats/slide.yaml 2-6 8 10-12  x and width of these column spans
    python3 grid.py formats/slide.yaml --snap 37.5% 61%   nearest column edge to a % of the width

Columns are counted from 1. --snap maps a position measured on a reference image
(measure.py gives % of the width) to the closest edge of our grid.
"""
import sys

import yaml

if len(sys.argv) < 2:
    sys.exit(__doc__)
d = yaml.safe_load(open(sys.argv[1]))
W, H = d["canvas"]["width"], d["canvas"]["height"]
g = d["grid"]
n, gut = g["columns"], g.get("gutter", 0)
mx, my = g.get("margin_x", 0), g.get("margin_y", 0)
col = (W - 2 * mx - (n - 1) * gut) / n


def left(k):
    return mx + (k - 1) * (col + gut)


def right(k):
    return left(k) + col


args = sys.argv[2:]
if not args:
    print(f"canvas {W:g}x{H:g}, {n} columns of {col:g}, gutter {gut:g}, margins x {mx:g} y {my:g}")
    print(f"content box x {mx:g}..{W - mx:g}, y {my:g}..{H - my:g}")
    for k in range(1, n + 1):
        print(f"  column {k:2d}: {left(k):g} .. {right(k):g}")
elif args[0] == "--snap":
    edges = sorted({0, W, *(left(k) for k in range(1, n + 1)), *(right(k) for k in range(1, n + 1))})
    for a in args[1:]:
        x = float(a.rstrip("%")) / 100 * W
        e = min(edges, key=lambda v: abs(v - x))
        print(f"{a} = {x:g}  ->  {e:g} ({e - x:+g})")
else:
    for span in args:
        a, _, b = span.partition("-")
        a, b = int(a), int(b or a)
        print(f"columns {span}: x {left(a):g}, width {right(b) - left(a):g}")
