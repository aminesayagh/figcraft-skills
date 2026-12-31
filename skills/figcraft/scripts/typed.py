#!/usr/bin/env python3
"""The values typed by hand in a design: a color, a text size, a font, a gap, a padding, a corner or an effect
that is linked to no variable and no style of the file.

  typed.py FILE       count them, by kind and value
  typed.py --check    test on invented data

change.py uses it: a change that adds one is refused, unless the change file says why:
  TYPED_OK = {"Shop page *": "an invented website", "Page/padding": "the sides of the page"}
A key is a layer's name, or "name/kind" (* and ? as in file names); it covers the layers inside it too.
A kind the file has no variable or style for can't be linked: it is only named (MISSING), so that the user can add one.
"""
import collections, fnmatch, json, sys, zipfile

SCOPE = {"text size": "FONT_SIZE", "font": "FONT_FAMILY", "gap": "GAP", "padding": "GAP", "corner": "CORNER_RADIUS",
         "border width": "STROKE_FLOAT", "font weight": "FONT_WEIGHT", "line height": "LINE_HEIGHT", "letter spacing": "LETTER_SPACING"}
SIDES = ("paddingTop", "paddingRight", "paddingBottom", "paddingLeft")


def load(path):
    return json.loads(zipfile.ZipFile(path).read("document.json"))


def kinds(doc):
    """The kinds this file has a variable or a style for."""
    vs = doc["variables"]["variables"]
    scopes = {s for v in vs for s in v.get("scopes") or []}
    styles = {s["type"] for s in doc.get("styles") or []}
    return {k for k, s in SCOPE.items() if s in scopes} | ({"color"} if any(v.get("resolvedType") == "color" for v in vs) else set()) \
        | ({"effect"} if "effect" in styles else set())


def values(doc):
    """{(layer id, field): (kind, value)} of what is typed. A layer inside an instance counts only for what it changes itself."""
    nodes, out, memo = doc["nodes"], {}, {}

    def full(k):
        if k not in memo:
            n = nodes[k]
            s = str(n.get("source"))
            memo[k] = {**full(s), **n} if s in nodes else n
        return memo[k]

    for k, own in nodes.items():
        n = full(k)
        if n.get("type") == "componentSet":
            continue  # FigCraft draws the outline of a component set itself
        b, st = n.get("bound") or {}, n.get("styles") or {}
        put = lambda field, kind, value: out.__setitem__((k, field), (kind, value))
        for many, one in (("fills", "fill"), ("strokes", "stroke")):
            for i, p in enumerate(own.get(many) or []):
                if not p.get("visible", True) or st.get(one) or any(f.startswith(f"{many}/{i}/") for f in b) or i == 0 and b.get(one):
                    continue
                if p.get("type") == "solid":
                    c = p["color"]
                    put(f"{many}/{i}", "color", "#%02X%02X%02X" % tuple(round(c[x] * 255) for x in "rgb"))
                elif p.get("type") != "image":
                    put(f"{many}/{i}", "color", str(p.get("type")))
        t = own.get("style")
        if isinstance(t, dict) and not st.get("text"):
            for field, kind, v in (("fontSize", "text size", t.get("font_size")), ("fontFamily", "font", t.get("font_family")), ("fontStyle", "font weight", t.get("font_style"))):
                if v is not None and field not in b and not (field == "fontStyle" and "fontWeight" in b):
                    put(field, kind, f"{v:g}" if isinstance(v, float) else v)
            for field, kind, v in (("lineHeight", "line height", t.get("line_height")), ("letterSpacing", "letter spacing", t.get("letter_spacing"))):
                if v and v.get("value") and field not in b:
                    put(field, kind, f"{v['value']:g} {v['unit']}")
        l = own.get("layout")
        if l:
            flow = [c for c in n.get("children", []) if full(str(c)).get("visible") is not False and not (full(str(c)).get("child_layout") or {}).get("absolute")]
            if len(flow) > 1 and l.get("gap") and "between" not in str(l.get("main_align")).lower() and "gap" not in b:
                put("gap", "gap", f"{l['gap']:g}")
            for side, v in zip(SIDES, l.get("padding") or []):
                if v and not {side, "padding", "paddingVertical" if side in SIDES[::2] else "paddingHorizontal"} & set(b):
                    put(side, "padding", f"{v:g}")
        radii = [r for r in (own.get("corners") or {}).get("radii", []) if r]
        circle = abs(n.get("width", 0) - n.get("height", 1)) < 1 and radii and min(radii) >= n.get("width", 0) / 2 - 1  # a full circle has no choice
        if radii and not circle and not any("orner" in f or "adius" in f for f in b):
            put("cornerRadius", "corner", f"{max(radii):g}")
        if own.get("strokes") and n.get("type") in ("frame", "component", "instance", "rectangle") and any(p.get("visible", True) for p in own["strokes"]) and "strokeWeight" not in b:
            put("strokeWeight", "border width", f"{(n.get('stroke') or {}).get('weight', 1):g}")
        seen = [e for e in own.get("effects") or [] if e.get("visible", True)]
        if seen and not st.get("effect") and not any(f.startswith("effects/") for f in b):
            put("effects", "effect", " + ".join(e["type"] + (f" {e['offset'][1]:g}/{e['radius']:g}" if e.get("offset") else "") for e in seen))
    return out


def excused(doc, k, kind, ok):
    while k in doc["nodes"]:
        n = doc["nodes"][k]
        name = n.get("name") or doc["nodes"].get(str(n.get("source")), {}).get("name") or ""
        for pattern, why in ok.items():
            if fnmatch.fnmatchcase(name, pattern) or fnmatch.fnmatchcase(f"{name}/{kind}", pattern):
                return why or None
        k = str(n.get("parent"))


def faded(before, after):
    """{(layer id, field): percent}: paints that were see-through and became solid when linked (a link resets a paint to 100%)."""
    out = {}
    for k, n in after["nodes"].items():
        old = before["nodes"].get(k, {})
        for many in ("fills", "strokes"):
            for i, (p, q) in enumerate(zip(old.get(many) or [], n.get(many) or [])):
                o, c = p.get("opacity", 1), (q.get("color") or {}).get("a", 1)  # a variable may carry its own transparency
                if o < .995 and q.get("opacity", 1) > .995 and c > .995 and (n.get("bound") or {}) != (old.get("bound") or {}):
                    out[k, f"{many}/{i}/opacity"] = ("lost transparency", f"{o:.0%}")
    return out


def added(before, after, ok=None):
    """What AFTER types that BEFORE didn't: (refused, excused, missing), three lists of (kind, value, reason or None, [layer ids])."""
    was, has = values(before), kinds(after) | {"lost transparency"}
    groups = [collections.defaultdict(list) for _ in range(3)]
    for key, (kind, value) in {**values(after), **faded(before, after)}.items():
        if was.get(key) == (kind, value):
            continue
        why = excused(after, key[0], kind, ok or {})
        g = groups[2] if kind not in has else groups[1] if why else groups[0]
        g[kind, value if kind in has else "", why if kind in has else None].append(key[0])
    return [[(*k, ids) for k, ids in sorted(g.items(), key=lambda x: str(x[0]))] for g in groups]


def check():
    text = {"type": "text", "name": "T", "style": {"font_size": 20.0, "font_family": "Inter", "font_style": "Bold"}}
    blue = [{"type": "solid", "color": {"r": 0, "g": 0, "b": 1}}]
    shadow = [{"type": "dropShadow", "offset": [0, 2], "radius": 4}]
    doc = lambda nodes: {"nodes": nodes, "styles": [{"type": "effect", "name": "s"}], "variables": {"variables": [
        {"resolvedType": "color"}, *({"resolvedType": "number", "scopes": [s]} for s in ("FONT_SIZE", "FONT_FAMILY", "GAP", "CORNER_RADIUS"))]}}
    box = {"type": "frame", "name": "Box", "width": 90, "height": 40, "children": [2, 3], "fills": blue, "effects": shadow,
           "corners": {"radii": [7.0] * 4}, "layout": {"gap": 5.0, "padding": [0, 3.0, 0, 3.0], "main_align": "min"}}
    linked = {**box, "bound": {"fill": "a", "cornerRadius": "b", "gap": "c", "paddingLeft": "d", "paddingRight": "d"}, "styles": {"effect": "s"}}
    good = {**text, "bound": {"fontSize": "e", "fontFamily": "f"}, "parent": 1}
    bad, _, miss = added(doc({}), doc({"1": box, "2": {**text, "parent": 1}, "3": good}))
    assert {b[0] for b in bad} == {"color", "effect", "corner", "gap", "padding", "text size", "font"}, bad
    assert {m[0] for m in miss} == {"font weight"}, miss  # the file has no variable for it: named, not refused
    ok = doc({"1": linked, "2": good, "3": good})
    assert not added(doc({}), ok)[0], added(doc({}), ok)[0]
    old = doc({"1": box, "2": good, "3": good})
    assert not added(old, old)[0]  # what was already there is not the change's fault
    bad, exc, _ = added(doc({}), old, {"Box/gap": "layout", "B*/color": "decoration", "Box/padding": ""})
    assert {e[0] for e in exc} == {"gap", "color"} and "padding" in {b[0] for b in bad}, (bad, exc)  # no reason, no excuse
    inside = lambda **p: doc({"1": linked, "2": good, "3": good, "9": {"source": 1, "parent": 8, **p}})
    assert not added(ok, inside())[0]
    assert [b[0] for b in added(ok, inside(fills=blue, bound={}))[0]] == ["color"]  # an instance that types its own color
    glass = lambda o, **p: doc({"1": {"type": "frame", "name": "G", "fills": [{**blue[0], "opacity": o}], **p}})
    assert [b[:2] for b in added(glass(.6), glass(1, bound={"fills/0/color": "a"}))[0]] == [("lost transparency", "60%")]
    assert not added(glass(.6), glass(.6, bound={"fills/0/color": "a"}))[0]
    circle = {"type": "frame", "name": "O", "width": 40, "height": 40, "corners": {"radii": [20.0] * 4}}
    assert not added(doc({}), doc({"1": circle}))[0]
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    elif len(sys.argv) == 2:
        d = load(sys.argv[1])
        has = kinds(d)
        c = collections.Counter(v for v in values(d).values())
        for kind in sorted({k for k, _ in c}):
            print(kind + ("" if kind in has else " (no variable in the file)"), sum(n for (k, _), n in c.items() if k == kind),
                  "·", ", ".join(f"{v} ×{n}" for (k, v), n in c.most_common() if k == kind)[:260])
    else:
        sys.exit(__doc__)
