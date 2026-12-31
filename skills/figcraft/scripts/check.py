#!/usr/bin/env python3
"""List the faults of a FigCraft design. Reads only: every test runs on a copy, FILE is never changed.

  check.py FILE [NAME ...]    NAME: a page, or a layer (its name or id); none: every page
  check.py --check            test on an invented file, without the window

Each fault has its layer (a link), what is wrong and the measure; the most serious come first.
  overlap   frames of a page, or variants of a component set, on top of each other
  group     a top-level frame that groups (it starts with a title text, or holds a main component) has a background
  out       a layer goes out of its frame (hidden when the frame clips)
  cut       a text is cut without "…"
  baseline  texts of different sizes side by side in a horizontal auto layout, not aligned on their baseline
  contrast  text on its background under 4.5 (3 for large text and small icons), in each theme
  long      with long names and texts in the text properties, something goes out or is cut
  space     uneven empty space around the variants of a component set
  unlinked  a value a variable has, not linked to it
  text      a text size, or a font family, not linked to a variable, whether one has that value or not (serious)
A fault the user accepted is skipped with its reason. They are kept beside the design, in
FILE without .figcraft + ".accepted.json": {"<key of the fault>": "reason"}.
"""
import hashlib, importlib.util, io, itertools, json, os, shutil, sys, tempfile, zipfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import change, live

TOL = 1  # px: less than this out of a frame, or on top of another, is not a fault
BOXES = {"FRAME", "COMPONENT", "INSTANCE", "COMPONENT_SET", "SECTION"}
SEV = {1: "serious", 2: "check", 3: "minor"}
LONG_NAME = "Maximiliana Featherstonehaugh-Wolfeschlegel"


def accepted_path(file):
    return os.path.splitext(os.path.abspath(os.path.expanduser(file)))[0] + ".accepted.json"


def consistency():
    """check-part.py of figcraft-design-consistency: its facts() and judge() find the unlinked values."""
    path = os.path.join(HERE, "..", "..", "figcraft-design-consistency", "scripts", "check-part.py")
    spec = importlib.util.spec_from_file_location("check_part", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def saved_nodes(doc):
    """The nodes of document.json. An instance (and each layer in it) is saved with only `source`, its main's
    layer, and what it changes: the main's keys are merged under its own."""
    nodes = doc["nodes"]

    def full(n):
        return {**full(nodes[str(n["source"])]), **n} if "source" in n and str(n["source"]) in nodes else n
    return {k: full(n) for k, n in nodes.items()}


class Copy:
    """A headless session on a copy of FILE, in its own folder."""

    def __init__(self, file, tmp, name):
        copy = os.path.join(tmp, name + ".figcraft")
        shutil.copy2(file, copy)
        self.s = change.Headless(tmp)
        if not (r := self.s.tool("open_file", {"path": copy}))["ok"]:
            sys.exit(f"cannot open a copy of {file}: {r['error']}")

    def __call__(self, command, params):
        r = self.s.call(command, params)
        if not r["ok"]:
            raise RuntimeError(f"{command} {params}: {r['error']}")
        return r["result"]

    def tree(self, i):
        n = self("node.get", {"id": i})
        n["children"] = [self.tree(c["id"]) for c in n.get("children", [])]
        return n

    def close(self):
        self.s.close()


# ---------- reading a tree of node.get

def box(n):
    b = n["absoluteBounds"]
    return b["x"], b["y"], b["x"] + b["width"], b["y"] + b["height"]


def kids(n):
    return [c for c in n.get("children", []) if c.get("visible") is not False]


def main_of(n, main):
    """The main component a layer's content comes from: itself, the main of an instance, or its parent's."""
    return n["id"] if n["type"] == "COMPONENT" else n.get("mainComponent") if n["type"] == "INSTANCE" else main


def walk(n, main=None):
    """Every visible layer under n (n too) with the main component it is part of, in paint order."""
    if n.get("visible") is False:
        return
    yield n, main
    for c in n.get("children", []):
        yield from walk(c, main_of(n, main))


def fault(sev, key, layer, what, size, other=None, group=None):
    """WHAT names OTHER (a layer, or None: the page) with {}. Faults of one GROUP are one fault."""
    return {"sev": sev, "key": key, "id": layer["id"], "name": layer["name"], "what": what, "size": size,
            "other": other and {"id": other["id"], "name": other["name"]}, "group": group}


# ---------- 1. overlap and empty space

def overlaps(layers, only=None, what="frame"):
    """Pairs of layers on top of each other (only those with a layer of ONLY, when given)."""
    found = []
    for a, b in itertools.combinations(layers, 2):
        (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = box(a), box(b)
        w, h = min(ax1, bx1) - max(ax0, bx0), min(ay1, by1) - max(ay0, by0)
        if w > TOL and h > TOL and (only is None or a["id"] in only or b["id"] in only):
            a, b = sorted((a, b), key=lambda n: n["id"])
            found.append(fault(1, f"overlap {a['id']} {b['id']}", a, f"is on top of the {what} {{}} by {w:g} × {h:g} px", w * h, b))
    return found


def group_fill(n):
    """A top-level frame that only groups has no fill: only a component or a screen has a background, the page is the
    background of a group. A group starts with a text (its title), or holds a main component or a set at any depth
    (instances not entered). Agreed with the user, 2026-12-31; fitted on one file: a screen that starts with a text is reported too."""
    def mains(m):
        return any(c["type"] in ("COMPONENT", "COMPONENT_SET") or c["type"] != "INSTANCE" and mains(c) for c in kids(m))
    k = kids(n)
    if n["type"] == "FRAME" and top_paint(n)[1] and (k and k[0]["type"] == "TEXT" or mains(n)):
        return [fault(2, f"group {n['id']}", n, "groups components or screens and has a background: remove its fill, the page is their background", 0)]
    return []


def spaces(s):
    """Overlapping variants, and uneven empty space around them, in a component set."""
    vs = [v for v in kids(s) if v["type"] == "COMPONENT"]
    found = overlaps(vs, what="variant")
    if vs:
        x0, y0, x1, y1 = box(s)
        u = [box(v) for v in vs]
        m = {"left": min(b[0] for b in u) - x0, "top": min(b[1] for b in u) - y0,
             "right": x1 - max(b[2] for b in u), "bottom": y1 - max(b[3] for b in u)}
        spread = max(m.values()) - min(m.values())
        if spread > 40:
            found.append(fault(3, f"space {s['id']}", s, "has uneven empty space around its variants: "
                               + ", ".join(f"{k} {v:g}" for k, v in m.items()) + " px", spread))
    return found


# ---------- 2. content that goes out, text cut

def outs(n, frame=None, main=None):
    """Layers that go out of their frame. A layer out is reported, not what it holds."""
    found, main = [], main_of(n, main)
    if n["type"] in BOXES:
        frame = n
    for c in kids(n):
        if frame:
            (x0, y0, x1, y1), (f0, g0, f1, g1) = box(c), box(frame)
            side, px = max((("left", f0 - x0), ("top", g0 - y0), ("right", x1 - f1), ("bottom", y1 - g1)), key=lambda s: s[1])
            if px > TOL:
                clip = frame.get("clip")
                found.append(fault(1 if clip else 2, f"out {c['id']}", c, f"goes out of {{}} by {px:g} px on the {side}"
                                   + (", and is cut there" if clip else ""), px, frame, main and ("out", main, c["name"], round(px))))
                continue
        found += outs(c, frame, main)
    return found


def cuts(call, tree):
    """Texts of fixed size whose words need more height: cut without "…". Measured on the copy, then put back."""
    found = []
    for n, main in walk(tree):
        if n["type"] == "TEXT" and n.get("textAutoResize") == "none" and n.get("characters", "").strip():
            call("node.set", {"ids": [n["id"]], "textAutoResize": "height"})
            need = call("node.get", {"id": n["id"]})["height"]
            call("node.set", {"ids": [n["id"]], "textAutoResize": "none", "height": n["height"]})
            if need > n["height"] + TOL:
                found.append(fault(1, f"cut {n['id']}", n, f"is cut without \"…\": its text needs {need:g} px of height, it has {n['height']:g}",
                                   need - n["height"], group=main and ("cut", main, n["name"], round(need - n["height"]))))
    return found


def boxed(n):
    """A layer that makes a box of its own: a visible fill or stroke (a badge, a picture, a button)."""
    return any(p.get("visible", True) for k in ("fills", "strokes") if isinstance(n.get(k), list) for p in n[k])


def lone_text(n):
    """The single text a layer holds, outside boxes of its own, or None (none, several, or in a box)."""
    def texts(m):
        if m["type"] == "TEXT":
            return [m] if m.get("characters", "").strip() else []
        return [] if boxed(m) else [t for c in kids(m) for t in texts(c)]
    found = texts(n)
    return found[0] if len(found) == 1 else None


def baselines(tree):
    """Horizontal auto layouts whose children hold single texts of different sizes, not aligned on the baseline:
    the smaller text sits a pixel or two off the larger one's line. Only inside a component or an instance: the rule is
    for an app's parts; a landing page or a graphic design may align texts another way (the user, 2026-12-25)."""
    found = []
    for n, main in walk(tree):
        layout = n.get("layout") or {}
        if layout.get("mode") != "horizontal" or layout.get("crossAlign") == "baseline":
            continue
        if main_of(n, main) is None:
            continue  # not part of a component: a landing page or a graphic design
        texts = [t for t in map(lone_text, kids(n)) if t and isinstance(t.get("fontSize"), (int, float))]
        sizes = sorted({t["fontSize"] for t in texts}, reverse=True)
        if len(sizes) > 1:
            main = main_of(n, main)
            found.append(fault(1, f"baseline {n['id']}", n, f"has texts of {' and '.join(f'{x:g}' for x in sizes)} px side by side, aligned "
                               f"{layout.get('crossAlign')}, not on their baseline: put the texts in their own horizontal frame with "
                               "cross align baseline, and keep the icons centered around it", sizes[0] - sizes[-1],
                               group=main and ("baseline", main, n["name"])))
    return found


# ---------- 3. values not linked: figcraft-design-consistency decides

def unlinked(doc, roots):
    cp = consistency()
    modes = list(dict.fromkeys(m["name"] for c in doc["variables"]["collections"] for m in c["modes"]))
    if not modes:
        return []
    with redirect_stdout(io.StringIO()):
        vs = {f"{k}@{m}": v for m in modes for k, v in cp.variables(doc, m).items()}
    # an instance shows its main's layers: they are checked on the main
    full = saved_nodes(doc)
    nodes = {k: ({"visible": False, "name": "", "type": "instance", "width": full[k].get("width", 0), "height": full[k].get("height", 0)}
                 if "source" in n else n) for k, n in doc["nodes"].items()}
    found = {}
    for r in roots:
        for kind, value, n, field, link in cp.facts(nodes, r):
            status, hint = cp.judge(kind, value, link, vs)
            if status == "link" and kind != "text size":  # typed() has them all
                key = f"unlinked {r} {kind} {cp.show(value)}"
                if key not in found:
                    found[key] = fault(3, key, n, f"has the {kind} {cp.show(value)}, not linked to "
                                       + " or ".join(dict.fromkeys(hint.replace(",", " or ,", 1).split(" or "))).replace(" or ,", ","), 0)
                found[key]["size"] += 1
    for f in found.values():
        f["what"] += f" ({f['size']} layers in this frame)" if f["size"] > 1 else ""
    return list(found.values())


def typed(doc, roots):
    """Text sizes and font families typed by hand, one fault per value and frame. A kind the file has no variable for is left out."""
    found, seen = {}, set()
    vs = doc["variables"]["variables"]
    has = {f: any(s in (v.get("scopes") or []) for v in vs) for f, s in (("fontSize", "FONT_SIZE"), ("fontFamily", "FONT_FAMILY"))}
    def walk(i, r):
        n = doc["nodes"].get(str(i))
        if not n or i in seen:
            return
        seen.add(i)
        st = n.get("style")
        if n.get("type") == "text" and isinstance(st, dict):
            for field, kind, value in (("fontSize", "text size", st.get("font_size")), ("fontFamily", "font", st.get("font_family"))):
                if has[field] and value is not None and field not in (n.get("bound") or {}):
                    value = f"{value:g}" if field == "fontSize" else value
                    key = f"typed {r} {kind} {value}"
                    found.setdefault(key, fault(1, key, n, f"has the {kind} {value} typed by hand, not linked to a variable", 0))["size"] += 1
        for c in n.get("children", []):
            walk(c, r)
    for r in roots:
        walk(r, r)
    for f in found.values():
        f["what"] += f" ({f['size']} texts in this frame)" if f["size"] > 1 else ""
    return list(found.values())


# ---------- 4. contrast

def rgba(paint):
    """A solid paint of node.get as (r, g, b, a), or None for a gradient or an image."""
    if paint.get("type") != "solid":
        return None
    h = paint["color"].lstrip("#")
    a = int(h[6:8], 16) / 255 if len(h) == 8 else 1
    return tuple(int(h[k:k + 2], 16) / 255 for k in (0, 2, 4)) + (a * paint.get("opacity", 1),)


def top_paint(n):
    """(the top visible fill as rgba or None, whether the layer has a visible fill)."""
    fills = n.get("fills")
    fills = [f for f in fills if f.get("visible", True)] if isinstance(fills, list) else []
    return (rgba(fills[-1]), True) if fills else (None, False)


def over(fg, bg, a):
    return tuple(a * f + (1 - a) * b for f, b in zip(fg[:3], bg))


def luminance(c):
    c = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def ratio(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + .05) / (lb + .05)


def contrasts(tree, page_bg):
    """{layer id: (ratio, need, layer, background layer, the two colours)} of the texts and small icons under the WCAG need.
    The background is what the layers painted below show at the layer's centre; unknown (an image) is skipped.
    Skipped too, as WCAG does: what is disabled. In a main component, only its own layers are a background:
    what lies behind it on the page is not where it will be used."""
    order, found = [], {}

    def flat(n, opacity, comp, off):
        if n.get("visible") is not False:
            opacity, off = opacity * n.get("opacity", 1), off or "disabled" in n["name"].lower()
            order.append((n, opacity, comp, off))
            for c in n.get("children", []):
                flat(c, opacity, n["id"] if n["type"] == "COMPONENT" else comp, off)
    flat(tree, 1, None, False)
    # the layers that can be a background, read once: a text or an icon is never one, nor a layer without a fill
    backs = [(k, box(m), *top_paint(m), mo, mc, m) for k, (m, mo, mc, _) in enumerate(order)
             if m["type"] not in ("TEXT", "VECTOR", "LINE") and top_paint(m)[1]]
    for k, (n, opacity, comp, off) in enumerate(order):
        x0, y0, x1, y1 = box(n)
        if off:
            continue
        if n["type"] == "TEXT" and n.get("characters", "").strip():
            size, weight = n.get("fontSize", 0), n.get("fontWeight", 400)
            big = size >= 24 or size >= 18.66 and weight >= 700
        elif n["type"] in ("VECTOR", "BOOLEAN_OPERATION") and 0 < x1 - x0 <= 32 and 0 < y1 - y0 <= 32:
            big = True  # an icon
        else:
            continue
        fg, _ = top_paint(n)
        if not fg:
            continue
        cx, cy, bg, under = (x0 + x1) / 2, (y0 + y1) / 2, None if comp else page_bg, None
        for j, (a0, b0, a1, b1), paint, _, mo, mc, m in backs:  # painted before it, bottom to top
            if j >= k:
                break
            if not (a0 <= cx <= a1 and b0 <= cy <= b1) or comp and comp not in (m["id"], mc):
                continue
            if paint is None:  # an image or a gradient: unknown, until an opaque layer covers it
                bg, under = None, m
            elif bg is not None or paint[3] * mo > .99:
                bg, under = over(paint, bg or (0, 0, 0), paint[3] * mo), m
        if bg is None:
            continue
        r, need = ratio(over(fg, bg, fg[3] * opacity), bg), 3 if big else 4.5
        if r < need:
            pair = tuple(round(x * 255) for x in over(fg, bg, fg[3] * opacity) + bg)
            found[n["id"]] = (r, need, n, under, pair)
    return found


def themes(doc):
    """[(collection id, mode id, mode name)] of the collections that hold colours and have several modes."""
    colored = {v["collection"] for v in doc["variables"]["variables"] if v.get("resolvedType") == "color"}
    return [(c["id"], m["id"], m["name"]) for c in doc["variables"]["collections"]
            if c["id"] in colored and len(c["modes"]) > 1 for m in c["modes"]]


# ---------- 5. difficult content

def long_value(v):
    return " ".join([v] * 4) if len(v.split()) >= 4 else LONG_NAME


def stress(c, trees, page_of):
    """Long names and texts in every text property: in the instances of the trees, and in a new instance of each
    variant. The faults that were not there before, each on a layer of the file."""
    made, filled, sets = {}, [], set()  # made: new instance id -> its variant
    right, y = max(box(t)[2] for t in trees) + 400, min(box(t)[1] for t in trees)
    for t in trees:
        for n, main in walk(t):
            variants = []
            if n["type"] == "COMPONENT_SET":
                variants = [v for v in kids(n) if v["type"] == "COMPONENT"]
                sets.update(v["id"] for v in variants)
            elif n["type"] == "COMPONENT" and n["id"] not in sets:
                variants = [n]
            for v in variants:
                if any(p["type"] == "text" for p in c("component.properties", {"id": v["id"]})["properties"]):
                    i = c("instance.create", {"component": v["id"], "x": right, "y": y, "parent": page_of[t["id"]]})["id"]
                    made[i], y = (v, n), y + v["height"] + 100
            if n["type"] == "INSTANCE" and main is None:  # inside another, its own properties hold
                filled.append(n["id"])
    if not made and not filled:
        return []

    def faults():
        found, under = [], {}
        for i in list(made) + [t["id"] for t in trees]:
            tree = c.tree(i)
            under.update({n["id"]: i for n, _ in walk(tree) if i in made})
            found += outs(tree) + cuts(c, tree)
        return found, under
    before = {f["key"] for f in faults()[0]}
    for i in list(made) + filled:
        now = c("node.get", {"id": i}).get("componentProperties", {})
        values = {p["name"]: long_value(str(now.get(p["name"], p.get("default", ""))))
                  for p in c("component.properties", {"id": i})["properties"] if p["type"] == "text"}
        if values:
            c("instance.setProperties", {"ids": [i], "properties": values})
    found, seen = [], set()
    after, under = faults()
    for f in after:
        if f["key"] in before:
            continue
        if f["id"] in under:  # in a new instance: on its variant, without links into the instance
            (v, owner), kind = made[under[f["id"]]], f["key"].split()[0]
            key = f"long {v['id']} {kind} {f['name']}"
            other = "its frame" if f["other"] and f["other"]["id"] in made else repr(f["other"]["name"]) if f["other"] else ""
            if key not in seen:
                seen.add(key)
                found.append(fault(2, key, v, f"with long content: its layer {f['name']!r} " + f["what"].replace("{}", other), f["size"],
                                   group=("long", owner["id"], kind, f["name"])))
        else:
            found.append(dict(f, sev=2, key="long " + f["key"], what="with long content " + f["what"], group=None))
    return found


# ---------- the whole check

def scope(doc, names):
    """[(page id, root id)] of the names (every page when none). A layer inside another root is checked with it."""
    nodes = saved_nodes(doc)
    pages = [n for n in nodes.values() if n.get("type") == "page"]
    if not names:
        return [(p["id"], c) for p in pages for c in p.get("children", [])]
    out = []
    for name in map(str, names):
        page = next((p for p in pages if p["name"] == name), None)
        if page:
            out += [(page["id"], c) for c in page.get("children", [])]
            continue
        hits = [name] if name in nodes else [i for i, n in nodes.items() if n.get("name") == name]
        if len(hits) != 1:
            sys.exit(f"{len(hits)} layers are named {name!r}: give an id. {', '.join(hits[:12])}")
        p = hits[0]
        while nodes[p].get("type") != "page":
            p = str(nodes[p]["parent"])
        out.append((int(p), int(hits[0])))
    ids = {r for _, r in out}

    def inside(r):
        p = nodes[str(r)].get("parent")
        while p is not None and nodes[str(p)].get("type") != "page":
            if p in ids:
                return True
            p = nodes[str(p)].get("parent")
        return False
    return [(p, r) for p, r in dict.fromkeys(out) if not inside(r)]


def run(file, names=()):
    """The faults of the scope, unsorted. FILE is only read: the tests run on copies."""
    file = os.path.abspath(os.path.expanduser(file))
    doc = json.loads(zipfile.ZipFile(file).read("document.json"))
    nodes, roots = saved_nodes(doc), scope(doc, names)
    if not roots:
        return []
    page_of = {r: p for p, r in roots}
    bg = {p["id"]: tuple(p["background"][k] for k in "rgb") for p in nodes.values() if p.get("type") == "page"}
    ids, found = {r for _, r in roots}, []
    with tempfile.TemporaryDirectory() as tmp:
        c = Copy(file, tmp, "read")
        try:
            trees = [c.tree(r) for r in ids]
            for parent in {nodes[str(r)]["parent"] for r in ids}:
                if nodes[str(parent)].get("type") in ("page", "section"):
                    found += overlaps([n for n in c("node.get", {"id": parent}).get("children", []) if n.get("visible") is not False], ids)
            base = {}
            for t in trees:
                if nodes[str(t["id"])]["parent"] is not None and nodes[str(nodes[str(t["id"])]["parent"])].get("type") in ("page", "section"):
                    found += group_fill(t)
                for n, _ in walk(t):
                    found += spaces(n) if n["type"] == "COMPONENT_SET" else overlaps(kids(n)) if n["type"] == "SECTION" else []
                found += outs(t) + baselines(t)
                base.update({i: v + (t["id"],) for i, v in contrasts(t, bg[page_of[t["id"]]]).items()})
            for t in trees:
                found += cuts(c, t)
        finally:
            c.close()
        # one fault per pair of colours in a frame
        for i, (r, need, n, under, pair, root) in base.items():
            found.append(fault(1, f"contrast {i}", n, f"has a contrast of {r:.2f} on {{}}, needs {need:g}", need - r, under, ("contrast", root, pair)))
        for k, (col, mode, name) in enumerate(themes(doc)):
            c = Copy(file, tmp, f"mode{k}")
            try:
                for t in trees:
                    try:
                        c("variable.setMode", {"ids": [t["id"]], "collection": col, "mode": mode})
                    except RuntimeError:
                        continue  # a layer that takes no mode
                    for i, (r, need, n, under, pair) in contrasts(c.tree(t["id"]), bg[page_of[t["id"]]]).items():
                        if i not in base or abs(base[i][0] - r) > .01:  # else the same as without a theme
                            found.append(fault(1, f"contrast {i} {name}", n, f"has a contrast of {r:.2f} on {{}} in {name}, needs {need:g}",
                                               need - r, under, ("contrast", t["id"], pair, name)))
            finally:
                c.close()
        c = Copy(file, tmp, "long")
        try:
            found += stress(c, trees, page_of)
        finally:
            c.close()
    found += unlinked(doc, ids) + typed(doc, ids)
    merged = {}  # the same fault in a main component and its instances is one fault
    for f in found:
        g = f["group"] or f["key"]
        if g in merged:
            merged[g]["more"] += 1
        else:
            merged[g] = dict(f, more=0)
    return list(merged.values())


def report(file, names=(), link=None, accepted=None):
    """The list to print, the most serious first. LINK: the file the links open (a try checks a copy)."""
    link = link or file
    accepted = accepted or accepted_path(link)
    ok = json.load(open(accepted)) if os.path.exists(accepted) else {}
    faults = sorted(run(file, names), key=lambda f: (f["sev"], -f["size"], f["key"]))
    todo, lines = [f for f in faults if f["key"] not in ok], []
    for k, f in enumerate(todo, 1):
        o = f["other"]
        what = f["what"].replace("{}", f"[{o['name']}]({live.url(link, o['id'])})" if o else "the page")
        more = f" (and {f['more']} more like it)" if f["more"] else ""
        lines.append(f"{k}. {SEV[f['sev']]}: [{f['name']}]({live.url(link, f['id'])}) {what}{more}. Key `{f['key']}`")
    lines.append(f"{len(todo)} faults" if todo else "no fault")
    lines += [f"accepted, skipped: `{f['key']}`: {ok[f['key']]}" for f in faults if f["key"] in ok]
    return "\n".join(lines)


def sample(path):
    """Write an invented file with one example of each fault, a clean frame, and a fault to accept. Returns their ids."""
    s, ids = change.Headless(os.path.dirname(path)), {}

    def c(command, params):
        r = s.call(command, params)
        assert r["ok"], (command, params, r["error"])
        return r["result"]

    def frame(name, x, y=0, w=300, h=200, parent=None, **props):
        at = {"parent": parent} if parent else {}
        ids[name] = c("node.create", {"type": "frame", "name": name, "x": x, "y": y, "width": w, "height": h, **at, "props": {"fill": "#FAFAFA", **props}})["id"]
        return ids[name]

    def text(name, parent, x, y, words, **props):
        ids[name] = c("text.create", {"text": words, "name": name, "parent": parent, "x": x, "y": y, "props": {"fontSize": 16, "fill": "#111111", **props}})["id"]
        return ids[name]

    theme = c("variable.createCollection", {"name": "Theme", "modes": ["Light", "Dark"]})["id"]
    for name, light, dark in (("bg", "#FFFFFF", "#1A1A1A"), ("ink", "#1A1A1A", "#2A2A2A"), ("brand", "#3366FF", "#3366FF")):
        c("variable.create", {"collection": theme, "name": name, "type": "color", "values": {"Light": light, "Dark": dark}})
    f = frame("Clean", 0)  # nothing to report: fits, readable, no colour a variable has, a cut text with "…"
    text("Hello", f, 16, 16, "Hello")
    text("Ellipsis", f, 16, 60, "A long sentence that does not fit in one line", width=120, height=20, textAutoResize="truncate")
    c("node.create", {"type": "rectangle", "name": "Inside", "parent": f, "x": 16, "y": 100, "width": 100, "height": 40, "props": {"fill": "#E0E0E0"}})
    f = frame("Out", 400)
    ids["Badge"] = c("node.create", {"type": "rectangle", "name": "Badge", "parent": f, "x": 250, "y": 20, "width": 100, "height": 30, "props": {"fill": "#E0E0E0"}})["id"]
    f = frame("Cut", 800)
    text("Cut text", f, 16, 16, "A sentence much too long for this small box", width=100, height=20, textAutoResize="none")
    f = frame("Unlinked", 1200)
    ids["Brand"] = c("node.create", {"type": "rectangle", "name": "Brand", "parent": f, "x": 16, "y": 16, "width": 60, "height": 60, "props": {"fill": "#3366FF"}})["id"]
    f = frame("Contrast", 1600, fill={"$var": "bg"})
    text("Dim in dark", f, 16, 16, "Dim in dark", fill={"$var": "ink"})
    ids["Pale icon"] = c("vector.create", {"path": "M0 0 L16 0 L16 16 Z", "name": "Pale icon", "parent": f, "x": 16, "y": 60})["id"]
    c("node.set", {"ids": [ids["Pale icon"]], "fill": "#DDDDDD"})
    frame("Over A", 2000, 400)
    frame("Over B", 2200, 500)
    a, b = frame("Small", 3000, w=100, h=40), frame("Large", 3000, w=100, h=40)
    ids["Tags"] = c("component.createSet", {"ids": [a, b]})["id"]
    c("node.set", {"ids": [ids["Tags"]], "width": 440})
    chip = frame("Chip", 3600, w=120, h=32)
    text("Label", chip, 8, 6, "Label", fontSize=14)
    c("component.create", {"ids": [chip]})
    c("component.addProperty", {"id": chip, "name": "label", "type": "text", "layer": ids["Label"]})
    f = frame("Row", 4000, w=200, h=60)
    ids["Chip in row"] = c("instance.create", {"component": chip, "x": 8, "y": 8, "parent": f})["id"]
    def row(name, x, align, small_in_badge=False, small=12):  # a 14 px text and a smaller one, side by side
        f = frame(name, x, w=300, h=40, layout="horizontal", crossAlign=align, gap=8)
        text(name + " title", f, 0, 0, "Invented title", fontSize=14)
        if small_in_badge:
            f = ids[name + " badge"] = c("node.create", {"type": "frame", "name": "Badge", "parent": f, "width": 60, "height": 20,
                                                          "props": {"fill": "#E0E0E0", "layout": "horizontal", "padding": 2}})["id"]
        text(name + " count", f, 0, 0, "3 items", fontSize=small)
        return ids[name]
    c("component.create", {"ids": [row("Crooked row", 4800, "center")]})  # an app's part
    row("Landing row", 6400, "center")  # not in a component: a landing page may align texts another way
    row("Baseline row", 5200, "baseline")
    row("Badge row", 5600, "center", small_in_badge=True)
    row("Same size row", 6000, "center", small=14)
    f = frame("Screens", 7000, w=700, h=300, fill="#EEEEEE", layout="vertical")  # a group with a background: a title, then screens
    text("Screens title", f, 0, 0, "Screens", fill={"$var": "ink"})
    for k in range(2):
        frame(f"Screen {k}", 0, 0, w=300, h=100, parent=f)
    f = frame("Parts", 7800, w=300, h=200)  # a group with a background: a component, deeper down
    c("component.create", {"ids": [frame("Part", 20, 20, w=100, h=40, parent=frame("Parts row", 0, 0, w=200, h=80, parent=f, fill=None))]})
    f = frame("Phone", 8200, w=300, h=600)  # a screen: a header and a list, each with a fill
    frame("Phone header", 0, 0, w=300, h=60, parent=f)
    frame("Phone list", 0, 60, w=300, h=500, parent=f)
    f = frame("Bare group", 8600, w=700, h=300, fill=None, layout="vertical")  # no background: right
    text("Bare title", f, 0, 0, "Bare", fill={"$var": "ink"})
    f = frame("Accepted", 4400, clip=False)
    ids["Bleed"] = c("node.create", {"type": "rectangle", "name": "Bleed", "parent": f, "x": -20, "y": 20, "width": 60, "height": 30, "props": {"fill": "#E0E0E0"}})["id"]
    assert s.tool("save_file", {"path": path})["ok"]
    s.close()
    return ids


def check():
    """Invented data, no window: each fault found, nothing on the clean frame, an accepted fault skipped, the file unchanged."""
    with tempfile.TemporaryDirectory() as t:
        file = f"{t}/sample.figcraft"
        ids = sample(file)
        json.dump({f"out {ids['Bleed']}": "it bleeds on purpose"}, open(accepted_path(file), "w"))
        before = hashlib.sha256(open(file, "rb").read()).hexdigest()
        faults = {f["key"]: f for f in run(file)}
        text = report(file)
        assert hashlib.sha256(open(file, "rb").read()).hexdigest() == before, "the check changed the file"
        i = ids.get
        want = [f"overlap {i('Over A')} {i('Over B')}", f"overlap {i('Small')} {i('Large')}", f"space {i('Tags')}",
                f"out {i('Badge')}", f"cut {i('Cut text')}", f"contrast {i('Dim in dark')} Dark", f"contrast {i('Pale icon')}",
                f"long {i('Chip')} out Label", f"baseline {i('Crooked row')}", f"group {i('Screens')}", f"group {i('Parts')}"]
        assert f"baseline {i('Landing row')}" not in faults, sorted(faults)
        for key in want:
            assert key in faults, (key, sorted(faults))
        assert any(k.startswith(f"unlinked {i('Unlinked')} ") for k in faults), sorted(faults)
        t1 = {"type": "text", "id": 2, "name": "A", "style": {"font_size": 20.0, "font_family": "Inter"}, "bound": {}}
        doc = {"variables": {"variables": [{"scopes": ["FONT_SIZE"]}, {"scopes": ["FONT_FAMILY"]}]},
               "nodes": {"1": {"type": "frame", "name": "F", "children": [2, 3]}, "2": t1,
                         "3": {**t1, "id": 3, "bound": {"fontSize": "v", "fontFamily": "w"}}}}
        assert sorted((f["key"], f["id"]) for f in typed(doc, [1])) == [("typed 1 font Inter", 2), ("typed 1 text size 20", 2)]
        assert [k for k, f in faults.items() if k.startswith("long out ") and f["name"] == "Label"], sorted(faults)  # in the instance in Row
        # a frame that starts with a text counts as a group (the rule's known edge case): the frames below test the other faults
        assert not [k for k, f in faults.items() if f["id"] in (i("Bare group"), i("Phone"))], sorted(faults)
        listed = len(faults) - 1  # the accepted one is skipped
        faults = {k: f for k, f in faults.items() if not k.startswith("group ") or f["id"] in (i("Screens"), i("Parts"))}
        clean = {i("Row"), i("Out"), i("Clean"), i("Hello"), i("Ellipsis"), i("Baseline row"), i("Badge row"), i("Badge row badge"), i("Same size row")}
        assert not [k for k, f in faults.items() if f["id"] in clean], [k for k, f in faults.items() if f["id"] in clean]
        assert f"accepted, skipped: `out {i('Bleed')}`: it bleeds on purpose" in text and f"Key `out {i('Bleed')}`" not in text, text
        lines = text.splitlines()
        assert lines[0].startswith("1. serious") and f"{listed} faults" in lines, text
        assert f"[Badge]({live.url(file, i('Badge'))}) goes out of [Out]({live.url(file, i('Out'))}) by 50 px on the right, and is cut there" in text, text
    print("ok")


def main(a):
    if a == ["--check"]:
        check()
    elif a and a[0].endswith(".figcraft"):
        print(report(a[0], a[1:]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
