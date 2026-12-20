#!/usr/bin/env python3
"""Size, ratio and main colors of each image, with their share of the pixels.

    python3 palette.py IMAGE [IMAGE ...] [--colors 8]

Hex values are measured, so a pattern can name a real color instead of a guess.
"""
import sys
from PIL import Image

args = sys.argv[1:]
n = 8
if "--colors" in args:
    i = args.index("--colors")
    n = int(args[i + 1])
    del args[i:i + 2]
if not args:
    sys.exit(__doc__)

for path in args:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    from math import gcd
    g = gcd(w, h)
    print(f"{path}  {w}x{h}  ratio {w // g}:{h // g} ({w / h:.3f})")
    img.thumbnail((400, 400))  # ponytail: a small copy is enough for main colors
    q = img.quantize(colors=n, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    total = img.width * img.height
    for count, idx in sorted(q.getcolors(), reverse=True):
        r, g, b = pal[idx * 3: idx * 3 + 3]
        print(f"  #{r:02X}{g:02X}{b:02X}  {100 * count / total:5.1f}%")
