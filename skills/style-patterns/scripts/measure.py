#!/usr/bin/env python3
"""Measure the structure of each image and draw what was found over it.

    uv run -q --with opencv-python-headless python measure.py IMAGE [IMAGE ...] --out DIR

For each image, prints:
  - thin straight lines over 40% of the image or more (grid lines, dividers), with their extent
  - boxes (media, colored cells, tags): solid areas that differ from the page color
  - shared edges: positions where at least two lines or box edges meet (alignment)
Positions are in px and in % of the width or height: a screenshot may be scaled,
the % holds whatever its size.

Writes DIR/<name>-overlay.png: lines in red, boxes in green, shared edges in blue.
These are measurements, not patterns: Claude reads them, the user validates.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

args = sys.argv[1:]
if "--out" not in args:
    sys.exit(__doc__)
i = args.index("--out")
out = Path(args[i + 1])
del args[i:i + 2]
if not args:
    sys.exit(__doc__)
out.mkdir(parents=True, exist_ok=True)


def cluster(values, tol):
    """Group close positions; returns [(mean, count)]."""
    groups = []
    for v in sorted(values):
        if groups and v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [(round(sum(g) / len(g)), len(g)) for g in groups]


def measure(path):
    img = cv2.imread(str(path))
    if img is None:
        print(f"{path}: cannot read")
        return
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    tol = max(2, round(0.004 * w))  # ponytail: fixed tolerance, tune per image if lines merge

    # Lines: thin, faint, under grain, so no edge detector. Smooth along the line's
    # direction to cancel grain, then keep pixels that differ from both neighbours
    # across it, the same way. A grid line is such a run over 40% of the image or more.
    def lines(g, length):
        g = cv2.blur(g, (1, 15))                     # smooth along the columns
        dl, dr = g - np.roll(g, 3, 1), g - np.roll(g, -3, 1)
        c = ((dl > 2.5) & (dr > 2.5)) | ((dl < -2.5) & (dr < -2.5))  # differs from both sides, same way
        c[:, :4] = c[:, -4:] = False
        found = []
        for x in range(c.shape[1]):
            col = c[:, x]
            best = run = gap = start = 0
            span = (0, 0)
            for yy, on in enumerate(col):
                if on:
                    if run == 0:
                        start = yy
                    run, gap = yy - start + 1, 0
                    if run > best:
                        best, span = run, (start, yy)
                elif run:
                    gap += 1
                    if gap > 10:
                        run = gap = 0
            if best >= 0.4 * length:
                found.append((x, span))
        merged = []                                  # neighbouring columns are one line
        for x, span in found:
            if merged and x - merged[-1][0][-1] <= 2:
                merged[-1][0].append(x)
                a, b = merged[-1][1]
                merged[-1][1] = (min(a, span[0]), max(b, span[1]))
            else:
                merged.append([[x], span])
        return [(round(sum(xs) / len(xs)), span) for xs, span in merged]

    vlines = lines(gray, h)                          # [(x, (y0, y1))]
    hlines = lines(np.ascontiguousarray(gray.T), w)  # [(y, (x0, x1))]

    # Boxes: solid areas that differ from the page color. Opening removes text strokes.
    page = np.median(img.reshape(-1, 3), axis=0)
    mask = (np.abs(img.astype(np.int16) - page).sum(axis=2) > 40).astype(np.uint8)
    k = max(5, w // 80)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = sorted((cv2.boundingRect(c) for c in contours
                    if cv2.contourArea(c) >= 0.003 * w * h), key=lambda b: (b[1], b[0]))

    # Shared edges: where two or more lines or box edges sit.
    xs = [x for x, _ in vlines] + [b[0] for b in boxes] + [b[0] + b[2] for b in boxes]
    ys = [y for y, _ in hlines] + [b[1] for b in boxes] + [b[1] + b[3] for b in boxes]
    sx = [(x, n) for x, n in cluster(xs, tol) if n >= 2]
    sy = [(y, n) for y, n in cluster(ys, tol) if n >= 2]

    px = lambda v, d: f"{v:.0f} ({100 * v / d:.1f}%)"
    print(f"{path}  {w}x{h}")
    print("  vertical lines x (from y to y):")
    for x, (a, b) in vlines:
        print(f"    {px(x, w)}  {px(a, h)} to {px(b, h)}")
    print("  horizontal lines y (from x to x):")
    for y, (a, b) in hlines:
        print(f"    {px(y, h)}  {px(a, w)} to {px(b, w)}")
    print(f"  boxes ({len(boxes)}): x, y, width, height")
    for n, (x, y, bw, bh) in enumerate(boxes, 1):
        print(f"    B{n}  {px(x, w)}, {px(y, h)}, {px(bw, w)}, {px(bh, h)}")
    print("  shared x:", ", ".join(f"{px(x, w)} ×{n}" for x, n in sx) or "none")
    print("  shared y:", ", ".join(f"{px(y, h)} ×{n}" for y, n in sy) or "none")

    over = img.copy()
    t = max(1, w // 800)
    for x in sx:
        cv2.line(over, (x[0], 0), (x[0], h), (255, 120, 0), t)
    for y in sy:
        cv2.line(over, (0, y[0]), (w, y[0]), (255, 120, 0), t)
    for x, (a, b) in vlines:
        cv2.line(over, (x, a), (x, b), (0, 0, 255), 2 * t)
    for y, (a, b) in hlines:
        cv2.line(over, (a, y), (b, y), (0, 0, 255), 2 * t)
    for n, (x, y, bw, bh) in enumerate(boxes, 1):
        cv2.rectangle(over, (x, y), (x + bw, y + bh), (0, 200, 0), 2 * t)
        cv2.putText(over, f"B{n}", (x + 4, y + 18 * t), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * t, (0, 200, 0), t)
    dest = out / f"{Path(path).stem}-overlay.png"
    cv2.imwrite(str(dest), over)
    print(f"  overlay: {dest.resolve()}")


for p in args:
    measure(p)
