#!/usr/bin/env python3
"""Put each FigCraft drawing beside the picture of its Storybook story, and mark the differences. Never writes FILE.

  story_compare.py FILE STORYBOOK_URL OUT_DIR [--themes light,dark] [--under "Layer"] [--title "Story title"]
                   [--code 'C\\d{2,}'] [--global theme]
  story_compare.py --check            self-check on invented pictures

A story finds its drawing by the same short code on both sides:
- in the design, a layer named exactly the code (C01); the outermost one is the drawing;
- in Storybook, an element with data-testid="C01" (or data-code), or else a story whose name starts with the code.
  The story's picture also holds the menus and tooltips open on the page (popover, role menu, listbox, tooltip, dialog),
  when the story shows a single code; with several, give the menu the code too (data-testid="C01").
The theme is a mode of the design's variables (Light, Dark) and a Storybook global (?globals=theme:dark).
OUT_DIR gets one picture per variation and theme (drawing | story | differences) and index.html, most different first.
Compared in order: blocks (position and size), then their colors, then pixels; differences thinner than
3 pixels are how letters are drawn, never a fault. Needs figcraft-cli; Playwright via `uv run --with playwright`.
Each story is also measured for texts side by side, of two sizes, not on the same baseline (more than 0.5 px off):
listed per code. The same check runs in Storybook itself with assets/baselines.ts.
"""
import collections, html, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request, zipfile
from PIL import Image, ImageChops, ImageDraw, ImageFilter

POS, SIZE, SIZE_PART = 3, 4, .06  # a block may move 3 px, and grow 4 px or 6 %, before it is a fault
EDGE, COLOR, PIXEL = 96, 24, 48    # an edge (the filter multiplies a step by up to 8), a different color, a different pixel
LETTER = 3                         # differences thinner than this (px) are letters drawn differently
BASELINE = .5                      # two texts side by side whose baselines differ by more than this (px) are a fault
MIN_PIXELS = 30                    # fewer different pixels than this, left after the letters, is not a fault


# ---- design -------------------------------------------------------------------------------------------------

def design_codes(nodes, code, under=None):
    """{code: [layer ids]}: layers named exactly a code, the outermost of each (a code inside its own code is its label)."""
    root = None
    if under:
        hits = [i for i, n in nodes.items() if n.get("name") == under or i == under]
        if len(hits) != 1:
            sys.exit(f"{len(hits)} layers are named {under!r}: give an id")
        root = hits[0]
    out = collections.defaultdict(list)
    for i, n in nodes.items():
        name = n.get("name", "")
        if not re.fullmatch(code, name) or n.get("type") not in ("frame", "component", "instance", "group", "componentSet"):
            continue
        p, inside, keep = n.get("parent"), False, root is None
        while p is not None and str(p) in nodes:
            inside |= nodes[str(p)].get("name") == name
            keep |= str(p) == root
            p = nodes[str(p)].get("parent")
        if keep and not inside:
            out[name].append(i)
    return dict(out)


def drawings(path, ids, themes, modes, d):
    """{(code, theme): png path}, through one headless figcraft-cli session per theme."""
    out = {}
    for t in themes:
        steps = []
        col = modes.get(t.lower())
        if col:
            steps.append({"command": "variable.setMode", "params": {"ids": [int(i) for i in ids.values()], "collection": col[0], "mode": col[1]}})
        for c, i in ids.items():
            out[(c, t)] = os.path.join(d, f"{c}-{t}-drawing.png")
            steps.append({"command": "file.export", "params": {"ids": [int(i)], "path": out[(c, t)], "scale": 1, "includeBoundingBox": True}})
        script = os.path.join(d, f"export-{t}.json")
        json.dump(steps, open(script, "w"))
        r = subprocess.run(["figcraft-cli", "run", script, "--in", path], capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if '"ok":false' in line.replace(" ", ""):
                print("! figcraft-cli:", line[:200])
    return {k: v for k, v in out.items() if os.path.exists(v)}


# ---- stories ------------------------------------------------------------------------------------------------

SHOOT = r"""
import json, re, sys, time
from playwright.sync_api import sync_playwright
url, stories, themes, glob, code, d, tol = json.loads(sys.argv[1])
# The box of every element with the code, and, when the story shows a single code, of every menu or tooltip open on the
# page: the app often draws those outside the element (a portal), and they belong to its picture.
BOX = '''([sel, alone]) => {
  const els = [...document.querySelectorAll(sel)];
  if (alone) els.push(...document.querySelectorAll('[popover]:popover-open, [role=menu], [role=listbox], [role=tooltip], [role=dialog]'));
  const bs = els.filter(e => e.checkVisibility()).map(e => e.getBoundingClientRect()).filter(b => b.width && b.height);
  const x = Math.floor(Math.min(...bs.map(b => b.left))) + scrollX, y = Math.floor(Math.min(...bs.map(b => b.top))) + scrollY;
  return {x, y, width: Math.ceil(Math.max(...bs.map(b => b.right))) + scrollX - x, height: Math.ceil(Math.max(...bs.map(b => b.bottom))) + scrollY - y};
}'''
# Texts side by side, of two sizes, whose baselines differ by more than tol px: the same measurement as
# assets/baselines.ts (crookedTexts), in plain JavaScript, under every element of the selector.
CROOKED = '''([sel, tol]) => {
  const canvas = document.createElement('canvas').getContext('2d');
  const lineOf = (node) => {
    const range = document.createRange();
    range.selectNodeContents(node);
    const rects = [...range.getClientRects()].filter((r) => r.width > 0), r = rects[0];
    if (!r || rects.some((x) => Math.abs(x.top - r.top) > 1)) return;
    const style = getComputedStyle(node.parentElement);
    if (style.visibility === 'hidden') return;
    canvas.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    const baseline = r.top + Math.round(canvas.measureText('x').fontBoundingBoxAscent);
    return {text: node.data.trim(), size: style.fontSize, top: r.top, bottom: r.bottom, baseline};
  };
  const boxed = (from, row) => {
    for (let el = from; el && el !== row; el = el.parentElement) {
      const s = getComputedStyle(el);
      if (!/^(transparent|rgba\\(0, 0, 0, 0\\))$/.test(s.backgroundColor) || parseFloat(s.borderTopWidth) > 0
          || /absolute|fixed/.test(s.position)) return true;
    }
    return false;
  };
  return [...document.querySelectorAll(sel)].flatMap((root) => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), lines = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (!node.data.trim() || node.parentElement.closest('script, style, svg, textarea')) continue;
      const line = lineOf(node);
      if (line) lines.push({node, line});
    }
    return lines.slice(1).flatMap((b, i) => {
      const a = lines[i];
      if (a.line.size === b.line.size || a.line.bottom <= b.line.top || b.line.bottom <= a.line.top) return [];
      const range = document.createRange();
      range.setStart(a.node, 0);
      range.setEnd(b.node, 0);
      const row = range.commonAncestorContainer;
      if (boxed(a.node.parentElement, row) || boxed(b.node.parentElement, row)) return [];
      const off = Math.abs(a.line.baseline - b.line.baseline);
      return off > tol ? [`"${a.line.text}" (${a.line.size}) and "${b.line.text}" (${b.line.size}) are ${off.toFixed(1)} px off, in <${row.localName} class="${row.className}">`] : [];
    });
  });
}'''
seen, out = set(), []
with sync_playwright() as p:
    page = p.chromium.launch(args=["--disable-lcd-text", "--font-render-hinting=none"]).new_page(  # gray letters, as FigCraft draws them
        viewport={"width": 1600, "height": 1200})
    for t in themes:
        for sid, name in stories:
            page.goto(f"{url}/iframe.html?id={sid}&viewMode=story&globals={glob}:{t}")
            page.wait_for_load_state("networkidle")
            page.evaluate("document.fonts.ready")
            last, still = None, 0
            for _ in range(40):  # the play function may still be changing the story: wait until it holds still
                now = page.evaluate("document.querySelector('#storybook-root')?.innerHTML.length")
                still = still + 1 if now == last else 0
                if still >= 3:
                    break
                last = now
                time.sleep(.25)
            els = page.evaluate("[...document.querySelectorAll('[data-testid],[data-code]')].map(e => e.dataset.code || e.dataset.testid)")
            found = [c for c in dict.fromkeys(els) if re.fullmatch(code, c)]
            m = re.match(code, name.replace(" ", ""))
            targets = [(c, f'[data-testid="{c}"], [data-code="{c}"]') for c in found]
            if not found and m:
                targets = [(m.group(), "#storybook-root > *")]
            for c, sel in targets:
                key = (c, t)
                if key in seen:
                    out.append({"code": c, "theme": t, "story": sid, "twice": True})
                    continue
                seen.add(key)
                f = f"{d}/{c}-{t}-story.png"
                page.screenshot(path=f, animations="disabled", scale="css", full_page=True, clip=page.evaluate(BOX, [sel, len(targets) == 1]))
                out.append({"code": c, "theme": t, "story": sid, "png": f, "crooked": page.evaluate(CROOKED, [sel, tol])})
print(json.dumps(out))
"""


def stories(url, title):
    idx = json.load(urllib.request.urlopen(f"{url}/index.json"))
    return [(k, v["name"]) for k, v in idx["entries"].items() if v.get("type") == "story" and (not title or v["title"].startswith(title))]


def shoot(url, sts, themes, glob, code, d):
    script = os.path.join(d, "shoot.py")
    open(script, "w").write(SHOOT)
    r = subprocess.run(["uv", "run", "--quiet", "--with", "playwright", "python", script, json.dumps([url, sts, themes, glob, code, d, BASELINE])],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


# ---- comparing ----------------------------------------------------------------------------------------------

def flat(im, bg):
    """RGB on a background color (a drawing is transparent around its layers)."""
    im = im.convert("RGBA")
    base = Image.new("RGBA", im.size, bg + (255,))
    return Image.alpha_composite(base, im).convert("RGB")


def pad(im, w, h):
    out = Image.new("RGB", (w, h), im.getpixel((0, 0)))
    out.paste(im, (0, 0))
    return out


def strongest(im):
    """Per pixel, the largest of the three channels: one gray picture of a color picture."""
    r, g, b = im.split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b)


def blocks(im):
    """Boxes (x0, y0, x1, y1) of the things drawn: edges, grown until the letters of a line join."""
    e = strongest(Image.merge("RGB", [c.filter(ImageFilter.FIND_EDGES) for c in im.split()]))
    e = e.point(lambda v: 255 if v > EDGE else 0)
    ImageDraw.Draw(e).rectangle((0, 0, e.width - 1, e.height - 1), outline=0)  # the edge filter's own border
    e = e.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MaxFilter(5))
    w, h = e.size
    px, seen, out = e.load(), set(), []
    for y in range(h):
        for x in range(w):
            if px[x, y] and (x, y) not in seen:
                stack, box = [(x, y)], [x, y, x, y]
                seen.add((x, y))
                while stack:
                    a, b = stack.pop()
                    box = [min(box[0], a), min(box[1], b), max(box[2], a), max(box[3], b)]
                    for n in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                        if 0 <= n[0] < w and 0 <= n[1] < h and px[n] and n not in seen:
                            seen.add(n)
                            stack.append(n)
                if box[2] - box[0] > 6 and box[3] - box[1] > 6:  # grown by 4: smaller is a speck
                    out.append(tuple(box))
    return out


def colors(im, box):
    """(fill, ink) of a block: its most frequent color, and the one farthest from it that 3 pixels have (the core of a
    thin stroke: its edges are blended differently by each renderer). 16 levels a channel."""
    q = sorted(im.crop((box[0], box[1], box[2] + 1, box[3] + 1)).point(lambda v: v // 16 * 16 + 8).getcolors(1 << 24), reverse=True)
    fill = q[0][1]
    far = lambda c: max(abs(a - b) for a, b in zip(c, fill))
    ink = max((c for n, c in q if n >= 3 and far(c) > 60), key=far, default=None)
    return fill, ink


def hexa(c):
    return "#%02x%02x%02x" % c if c else "none"


def compare(a, b):
    """(faults, score, fault mask, boxes) of drawing a against story b, both RGB of the same size."""
    faults, score, boxes = [], 0, []
    ba, bb = blocks(a), blocks(b)
    cost = lambda p, q: sum(abs(x - y) for x, y in zip(p, q))
    pairs = sorted((cost(p, q), i, j) for i, p in enumerate(ba) for j, q in enumerate(bb))
    used_a, used_b, matched = set(), set(), []
    for c, i, j in pairs:
        if i not in used_a and j not in used_b and c < 80:
            used_a.add(i), used_b.add(j), matched.append((ba[i], bb[j]))
    for p, q in matched:
        dx, dy = q[0] - p[0], q[1] - p[1]
        dw, dh = (q[2] - q[0]) - (p[2] - p[0]), (q[3] - q[1]) - (p[3] - p[1])
        tol = lambda s: max(SIZE, SIZE_PART * s)
        if abs(dx) > POS or abs(dy) > POS:
            faults.append(f"block at {p[0]},{p[1]} moved by {dx:+d},{dy:+d}")
        elif abs(dw) > tol(p[2] - p[0]) or abs(dh) > tol(p[3] - p[1]):
            faults.append(f"block at {p[0]},{p[1]} is {p[2] - p[0]}x{p[3] - p[1]} in the drawing, {q[2] - q[0]}x{q[3] - q[1]} in the story")
        else:
            fa, fb = colors(a, p), colors(b, q)
            for what, x, y in (("fill", fa[0], fb[0]), ("ink", fa[1], fb[1])):
                if (x is None) != (y is None) or (x and max(abs(m - n) for m, n in zip(x, y)) > COLOR):
                    faults.append(f"block at {p[0]},{p[1]}: {what} {hexa(x)} in the drawing, {hexa(y)} in the story")
                    score += 50
                    boxes.append(q)
            continue
        score += 100
        boxes.append(q)
    for i, p in enumerate(ba):
        if i not in used_a:
            faults.append(f"block at {p[0]},{p[1]} ({p[2] - p[0]}x{p[3] - p[1]}) not in the story")
            score, boxes = score + 100, boxes + [p]
    for j, q in enumerate(bb):
        if j not in used_b:
            faults.append(f"block at {q[0]},{q[1]} ({q[2] - q[0]}x{q[3] - q[1]}) only in the story")
            score, boxes = score + 100, boxes + [q]
    d = strongest(ImageChops.difference(a, b)).point(lambda v: 255 if v > PIXEL else 0)
    thick = d.filter(ImageFilter.MinFilter(LETTER)).filter(ImageFilter.MaxFilter(LETTER))  # thin differences go away
    n = thick.histogram()[255]
    if n >= MIN_PIXELS:
        faults.append(f"{n} pixels differ in {thick.getbbox()}")
        score += n
    return faults, score, (d, thick), boxes


def sheet(code, theme, a, b, masks, boxes, faults):
    """One picture: drawing | story | differences (tolerated in yellow, faults in red, blocks boxed)."""
    w, h, gap, top = a.width, a.height, 12, 22
    out = Image.new("RGB", (w * 3 + gap * 4, h + top + gap), "white")
    diff = Image.blend(b, Image.new("RGB", b.size, "white"), .7)
    diff.paste((255, 200, 0), mask=masks[0])
    diff.paste((230, 0, 0), mask=masks[1])
    dr = ImageDraw.Draw(diff)
    for q in boxes:
        dr.rectangle(q, outline=(230, 0, 0))
    t = ImageDraw.Draw(out)
    for k, (label, im) in enumerate((("drawing", a), ("story", b), (f"{len(faults)} differences", diff))):
        x = gap + k * (w + gap)
        out.paste(im, (x, top))
        t.text((x, 5), f"{code} {theme}: {label}" if k == 0 else label, fill="black")
    return out


def crooked_texts(shots):
    """{code: [texts not on the same baseline]}, over every theme, each pair once."""
    out = collections.defaultdict(dict)
    for s in shots:
        out[s["code"]].update(dict.fromkeys(s.get("crooked", [])))
    return {c: list(v) for c, v in sorted(out.items()) if v}


def page(out_dir, rows, no_drawing, no_story, twice, crooked=None):
    rows = sorted(rows, key=lambda r: -r["score"])
    li = lambda xs: "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in xs) + "</ul>" if xs else "<p>None.</p>"
    body = [f"<h1>Drawings beside their stories</h1><p>{len(rows)} pairs, {sum(1 for r in rows if r['faults'])} with differences, most different first.</p>",
            "<h2>Variations with no drawing</h2>", li(no_drawing), "<h2>Drawings with no story</h2>", li(no_story)]
    if twice:
        body += ["<h2>Codes found in more than one story (the first is used)</h2>", li(twice)]
    if crooked:
        body += [f"<h2>Texts not on the same baseline (more than {BASELINE:g} px off)</h2>",
                 li([f"{c}: {x}" for c, xs in crooked.items() for x in xs])]
    for r in rows:
        body.append(f"<section><h3>{r['code']} {r['theme']} <small>({html.escape(r['story'])}, score {r['score']})</small></h3>"
                    f"{li(r['faults']) if r['faults'] else '<p>Same.</p>'}<img src=\"{r['png']}\" loading=\"lazy\"></section>")
    open(os.path.join(out_dir, "index.html"), "w").write(
        "<!DOCTYPE html><meta charset=utf-8><title>Drawings beside their stories</title>"
        "<style>body{font:14px system-ui;margin:24px}img{max-width:100%;border:1px solid #ddd}section{margin:28px 0}</style>" + "".join(body))


def match(design, story):
    """(both, no drawing, no story) of two sets of (code, theme)."""
    return sorted(design & story), sorted(story - design), sorted(design - story)


def main(path, url, out_dir, themes, under, title, code, glob):
    os.makedirs(out_dir, exist_ok=True)
    doc = json.loads(zipfile.ZipFile(path).read("document.json"))
    found = design_codes(doc["nodes"], code, under)
    for c, ids in found.items():
        if len(ids) > 1:
            print(f"! {c} is drawn {len(ids)} times: the first is used ({', '.join(ids)})")
    modes = {m["name"].lower(): (col["name"], m["name"]) for col in doc["variables"]["collections"] for m in col["modes"]}
    for t in themes:
        if t.lower() not in modes:
            print(f"! no variable mode named {t}: the drawings are as saved")
    url = url.rstrip("/")
    sts = stories(url, title)
    dr = drawings(path, {c: ids[0] for c, ids in found.items()}, themes, modes, out_dir)
    shots = shoot(url, sts, themes, glob, code, out_dir)
    st = {(s["code"], s["theme"]): s for s in shots if "png" in s}
    twice = sorted({s["code"] for s in shots if s.get("twice")})
    both, no_drawing, no_story = match(set(dr), set(st))
    rows = []
    for c, t in both:
        b = Image.open(st[(c, t)]["png"]).convert("RGB")
        a = flat(Image.open(dr[(c, t)]), b.getpixel((0, 0)))
        faults = [f"size {a.width}x{a.height} in the drawing, {b.width}x{b.height} in the story"] if a.size != b.size else []
        w, h = max(a.width, b.width), max(a.height, b.height)
        a, b = pad(a, w, h), pad(b, w, h)
        more, score, masks, boxes = compare(a, b)
        faults += more
        name = f"{c}-{t}.png"
        sheet(c, t, a, b, masks, boxes, faults).save(os.path.join(out_dir, name))
        rows.append({"code": c, "theme": t, "story": st[(c, t)]["story"], "faults": faults, "score": score + 100 * (a.size != b.size), "png": name})
    crooked = crooked_texts(shots)
    page(out_dir, rows, [f"{c} ({t})" for c, t in no_drawing], [f"{c} ({t})" for c, t in no_story], twice, crooked)
    flagged = sum(1 for r in rows if r["faults"])
    print(f"{len(rows)} pairs, {flagged} with differences; {len(no_drawing)} variations with no drawing, {len(no_story)} drawings with no story")
    for r in sorted(rows, key=lambda r: -r["score"])[:10]:
        if r["faults"]:
            print(f"  {r['code']} {r['theme']}: {r['faults'][0]}" + (f" (+{len(r['faults']) - 1})" if len(r["faults"]) > 1 else ""))
    if crooked:
        print(f"texts not on the same baseline (more than {BASELINE:g} px off), in {len(crooked)} codes:")
        for c, xs in crooked.items():
            print("\n".join(f"  {c}: {x}" for x in xs))
    print(os.path.join(out_dir, "index.html"))


def check():
    from PIL import ImageFont
    font = ImageFont.load_default()

    def card(block_y, noise=False):
        im = Image.new("RGB", (240, 120), (245, 245, 245))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((8, 8, 231, 111), 8, fill="white", outline=(220, 220, 224))
        d.rectangle((20, block_y, 60, block_y + 20), fill=(49, 104, 255))
        d.text((80, 24), "Invented title", fill=(24, 24, 27), font=font)
        d.text((80, 44), "A second line of text", fill=(113, 113, 122), font=font)
        px, k = im.load(), 0
        for y in range(20, 60):  # letters drawn a little differently: every third pixel of the strokes, lighter
            for x in range(78, 220):
                if px[x, y][0] < 200 and noise:
                    k += 1
                    if k % 3 == 0:
                        px[x, y] = tuple(255 - (255 - v) // 2 for v in px[x, y])
        return im

    same, letters, moved = card(30), card(30, noise=True), card(42, noise=True)
    f, s, _, _ = compare(same, letters)
    assert f == [], f
    f, s, _, boxes = compare(same, moved)
    assert any("moved by +0,+12" in x for x in f) and s >= 100, f
    assert not any(x.startswith(("block at 80", "block at 7")) for x in f), f  # the text lines are not faults
    recolored = card(30)
    ImageDraw.Draw(recolored).rectangle((20, 30, 60, 50), fill=(219, 59, 62))
    f, _, _, _ = compare(same, recolored)
    assert any("fill" in x and "#" in x for x in f), f
    nodes = {"1": {"name": "Board", "type": "frame", "parent": None}, "2": {"name": "C01", "type": "frame", "parent": 1},
             "3": {"name": "C01", "type": "text", "parent": 2}, "4": {"name": "C02", "type": "frame", "parent": 1},
             "5": {"name": "C02", "type": "frame", "parent": 4}, "6": {"name": "C03", "type": "frame", "parent": None},
             "7": {"name": "C1", "type": "frame", "parent": 1}}
    assert design_codes(nodes, r"C\d{2,}") == {"C01": ["2"], "C02": ["4"], "C03": ["6"]}
    assert design_codes(nodes, r"C\d{2,}", "Board") == {"C01": ["2"], "C02": ["4"]}
    both, no_d, no_s = match({("C01", "light"), ("C02", "light")}, {("C01", "light"), ("C09", "light")})
    assert both == [("C01", "light")] and no_d == [("C09", "light")] and no_s == [("C02", "light")]
    with tempfile.TemporaryDirectory() as d:
        a, b = same, moved
        fl, sc, masks, boxes = compare(a, b)
        sheet("C01", "light", a, b, masks, boxes, fl).save(os.path.join(d, "C01-light.png"))
        page(d, [{"code": "C01", "theme": "light", "story": "s", "faults": fl, "score": sc, "png": "C01-light.png"},
                 {"code": "C02", "theme": "light", "story": "s", "faults": [], "score": 0, "png": "x.png"}], ["C09 (light)"], ["C02 (dark)"], [])
        h = open(os.path.join(d, "index.html")).read()
        assert h.index("C01 light") < h.index("C02 light") and "C09 (light)" in h and "C02 (dark)" in h
        assert Image.open(os.path.join(d, "C01-light.png")).width == 240 * 3 + 48
        if not shutil.which("uv"):
            print("(no uv: the story pictures are not checked) ", end="")
        else:  # a card, and its menu drawn outside it (a portal), as a Storybook page; the second story shows two codes
            open(os.path.join(d, "iframe.html"), "w").write(
                "<!DOCTYPE html><body style='margin:0'><div id=storybook-root><div data-testid=C01 style='margin:20px;width:200px;height:60px;background:#ddd'></div></div>"
                "<div role=menu style='position:absolute;left:150px;top:70px;width:120px;height:90px;background:#333'></div>"
                "<script>if (location.search.includes('two')) document.querySelector('#storybook-root').insertAdjacentHTML('beforeend', "
                "'<div data-code=C02 style=\"margin:20px;width:100px;height:30px;background:#ccc\"></div>')</script>")
            shots = shoot("file://" + d, [("one", "One"), ("two", "Two")], ["light", "dark"], "theme", r"C\d{2,}", d)
            size = {(s["code"], s["theme"]): Image.open(s["png"]).size for s in shots if "png" in s}
            assert size[("C01", "light")] == (250, 140), size  # the card (20..220, 20..80) and its menu (150..270, 70..160)
            assert size[("C02", "dark")] == (100, 30), size    # two codes on the page: the menu is no one's
            # two rows of a large and a small text: centered (C05) and on their baseline (C06); only C05 is crooked
            rows = os.path.join(d, "rows")
            os.mkdir(rows)
            row = "<div data-testid={} style='display:flex;align-items:{};gap:8px;font-family:sans-serif'>" \
                  "<span style='font-size:28px'>Invented title</span><span style='font-size:12px'>3 items</span></div>"
            open(os.path.join(rows, "iframe.html"), "w").write(
                "<!DOCTYPE html><body style='margin:0'><div id=storybook-root>" + row.format("C05", "center") + row.format("C06", "baseline") + "</div>")
            crooked = crooked_texts(shoot("file://" + rows, [("rows", "Rows")], ["light"], "theme", r"C\d{2,}", rows))
            assert list(crooked) == ["C05"] and "Invented title" in crooked["C05"][0], crooked
    print("ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--check"]:
        check()
        sys.exit()
    opt = lambda k, default=None: a.pop(a.index(k) + 1) if k in a[:-1] else default
    themes, under, title = opt("--themes", "light,dark").split(","), opt("--under"), opt("--title")
    code, glob = opt("--code", r"C\d{2,}"), opt("--global", "theme")
    a = [x for x in a if x not in ("--themes", "--under", "--title", "--code", "--global")]
    if len(a) != 3:
        sys.exit(__doc__)
    main(a[0], a[1], a[2], themes, under, title, code, glob)
