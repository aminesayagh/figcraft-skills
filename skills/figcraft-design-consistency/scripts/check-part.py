#!/usr/bin/env python3
"""Compare one part of a saved .figcraft file with the variables of the file. Reads only.

  check-part.py FILE "Layer name or id" MODE     (MODE: Mobile, Tablet, Desktop...)
  check-part.py --check
"""
import collections, json, sys, zipfile

CLOSE = {"text size": 2, "gap": 4, "padding": 4, "radius": 4, "border": 1}
SCOPES = {"text color": {"TEXT_FILL"}, "box color": {"FRAME_FILL"}, "shape color": {"SHAPE_FILL"},
          "stroke color": {"STROKE_COLOR"}, "text size": {"FONT_SIZE"}, "gap": {"GAP"}, "padding": {"GAP"},
          "radius": {"CORNER_RADIUS"}, "border": {"STROKE_FLOAT"}}
SIDES = ("paddingTop", "paddingRight", "paddingBottom", "paddingLeft")  # order of the stored list
BOXES = ("frame", "component", "instance", "componentSet")


def rgba(c, opacity=1):
    return tuple(round(c[k] * 255) for k in "rgb") + (round(c.get("a", 1) * opacity * 100),)


def show(v):
    if isinstance(v, tuple):
        return "#%02X%02X%02X" % v[:3] + ("" if v[3] == 100 else " %d%%" % v[3])
    return v if isinstance(v, str) else "%g" % v


def variables(doc, mode):
    cols = {c["id"]: c["modes"] for c in doc["variables"]["collections"]}
    names = {m["name"] for ms in cols.values() for m in ms}
    if mode not in names:
        sys.exit(f"no mode is named {mode!r}; modes: {', '.join(sorted(names))}")
    out = {}
    for v in doc["variables"]["variables"]:
        ms = cols[v["collection"]]
        m = next((x for x in ms if x["name"] == mode), ms[0])["id"]
        val = v["values"].get(m, {})
        if val.get("type") not in ("color", "number"):
            continue  # an alias or a calculation: look at it by hand
        out[v["id"]] = (v["name"], rgba(val["value"]) if val["type"] == "color" else val["value"],
                        set(v["scopes"]) if v.get("scopes") else {"ALL_SCOPES"})
    return out


def round_button(n):
    radii = (n.get("corners") or {}).get("radii") or [0]
    return n["type"] in BOXES and abs(n["width"] - n["height"]) < 1 and n["width"] <= 64 and min(radii) >= n["width"] / 2 - 1


def facts(nodes, root):
    """Yield (kind, value, layer, name of its variable field, id of the linked variable)."""
    def walk(i):
        n = nodes[str(i)]
        if n.get("visible") is False or n["name"].lower() == "logo" or n.get("mask") or n.get("is_mask"):
            return
        yield n
        for c in n.get("children", []):
            yield from walk(c)

    for n in walk(root):
        b, t = n.get("bound") or {}, n["type"]
        for field, one in (("fills", "fill"), ("strokes", "stroke")):
            for i, p in enumerate(n.get(field) or []):
                if p.get("type") == "solid" and p.get("visible", True):
                    f = f"{field}/{i}/color"
                    kind = "stroke color" if one == "stroke" else "text color" if t == "text" else \
                        "box color" if t in BOXES else "shape color"
                    yield kind, rgba(p["color"], p.get("opacity", 1)), n, f, b.get(f) or (b.get(one) if i == 0 else None)
        if t == "text":
            yield "text size", n["style"]["font_size"], n, "fontSize", b.get("fontSize")
        l = n.get("layout")
        if l:
            flow = [c for c in n.get("children", []) if nodes[str(c)].get("visible") is not False
                    and not (nodes[str(c)].get("child_layout") or {}).get("absolute")]
            if len(flow) > 1 and "between" not in str(l.get("main_align", "")).lower():
                yield "gap", l["gap"], n, "gap", b.get("gap")
            for side, p in zip(SIDES, l["padding"]):
                if p and not round_button(n):  # inside a round button, the padding follows the button size
                    short = "paddingVertical" if side in SIDES[::2] else "paddingHorizontal"
                    yield "padding", p, n, side, b.get(side) or b.get(short) or b.get("padding")
        if t in BOXES + ("rectangle",):
            radii = set((n.get("corners") or {}).get("radii", [])) - {0}
            for r in radii:
                yield "radius", r, n, "cornerRadius", b.get("cornerRadius")
            if any(p.get("visible", True) for p in n.get("strokes") or []):
                yield "border", (n.get("stroke") or {}).get("weight", 1), n, "strokeWeight", b.get("strokeWeight")
            if round_button(n):
                yield "button size", "%g" % round(n["width"]), n, "", None
                for c in n.get("children", [])[:1]:
                    k = nodes[str(c)]
                    if k["width"] <= 32:
                        yield "icon size", "%g" % round(max(k["width"], k["height"])), n, "", None
        for e in n.get("effects") or []:
            if "hadow" in e["type"] and e.get("visible", True):
                yield "shadow", "%s %s blur %g %s" % (e["type"], e["offset"], e["radius"], show(rgba(e["color"]))), n, "", None


def judge(kind, value, link, vs):
    if kind not in SCOPES:
        return "compare", ""
    fits = lambda s: bool(s & (SCOPES[kind] | {"ALL_SCOPES"}))
    if link:
        if link not in vs:
            return "look", f"linked to {link}, which is an alias or missing"
        name, val, sc = vs[link]
        if not fits(sc):
            return "wrong use", f"linked to {name}"
        same = val[:3] == value[:3] if isinstance(value, tuple) else abs(val - value) < .05
        return ("ok", name) if same else ("look", f"linked to {name} = {show(val)}: mode not set on the part?")
    pool = [(n, v) for n, v, s in vs.values() if fits(s) and isinstance(v, tuple) == isinstance(value, tuple)]
    if not pool:
        return "none", ""
    if isinstance(value, tuple):
        exact = [n for n, v in pool if v == value]
        if exact:
            return "link", " or ".join(exact)
        alpha = [n for n, v in pool if v[:3] == value[:3] and v[3] == 100]
        if alpha:
            return "link", " or ".join(alpha) + ", own transparency kept"
        d, n, v = min((sum((a - b) ** 2 for a, b in zip(v[:3], value[:3])) ** .5, n, v) for n, v in pool)
        return "see", f"nearest {n} {show(v)}, distance {d:.0f}"
    if kind == "radius" and value >= 99:
        value = 999
    exact = [n for n, v in pool if abs(v - value) < .05]
    if exact:
        return "link", " or ".join(exact)
    d = min(abs(v - value) for _, v in pool)
    near = " or ".join(f"{n} {v:g}" for n, v in pool if abs(v - value) == d)
    return ("close" if d <= CLOSE[kind] else "far"), near


def check():
    solid = {"type": "solid", "color": {"r": 1, "g": 1, "b": 1, "a": 1}}
    var = lambda i, n, t, v, s: {"id": i, "name": n, "collection": "c", "values": {"m": {"type": t, "value": v}}, "scopes": s}
    doc = {"variables": {"collections": [{"id": "c", "modes": [{"id": "m", "name": "Mobile"}]}], "variables": [
        var("1", "color/surface", "color", solid["color"], ["FRAME_FILL"]), var("2", "text/body", "number", 14, ["FONT_SIZE"]),
        var("3", "radius/full", "number", 999, ["CORNER_RADIUS"]), var("4", "space/gap", "number", 8, ["GAP"])]}}
    vs = variables(doc, "Mobile")
    w = (255, 255, 255, 100)
    assert judge("box color", w, None, vs) == ("link", "color/surface")
    assert judge("box color", w[:3] + (60,), None, vs)[1].endswith("own transparency kept")
    assert judge("text color", w, "1", vs)[0] == "wrong use"
    assert judge("text size", 15, None, vs)[0] == "close" and judge("text size", 32, None, vs)[0] == "far"
    assert judge("text size", 11, "2", vs)[0] == "look" and judge("text size", 14, "2", vs)[0] == "ok"
    assert judge("radius", 9999, None, vs) == ("link", "radius/full")
    nodes = {"1": {"type": "frame", "name": "A", "width": 44, "height": 44, "children": [2], "fills": [solid],
                   "corners": {"radii": [99] * 4}, "layout": {"gap": 8, "padding": [4, 0, 4, 0]}},
             "2": {"type": "text", "name": "T", "width": 16, "height": 16, "style": {"font_size": 14.0}}}
    k = collections.Counter(f[0] for f in facts(nodes, 1))
    assert k == {"box color": 1, "radius": 1, "button size": 1, "icon size": 1, "text size": 1}, k
    print("ok")


def main(path, part, mode):
    doc = json.loads(zipfile.ZipFile(path).read("document.json"))
    nodes, vs = doc["nodes"], variables(doc, mode)
    roots = [part] if part in nodes else [i for i, n in nodes.items() if n["name"] == part]
    if len(roots) != 1:
        sys.exit(f"{len(roots)} layers are named {part!r}: give an id. {', '.join(roots[:12])}")
    rows = collections.defaultdict(list)
    total = collections.Counter()
    for kind, value, n, field, link in facts(nodes, roots[0]):
        status, hint = judge(kind, value, link, vs)
        total[status] += 1
        if status != "ok":
            src = " <- main %s" % n["source"] if n.get("source") else ""
            rows[status, kind, show(value), hint].append(f"{n['name'][:24]} ({n['id']}{'.' + field if field else ''}){src}")
    print(", ".join(f"{k} {v}" for k, v in total.items()))
    order = ["wrong use", "far", "none", "see", "close", "look", "link", "compare"]
    for (status, kind, value, hint), where in sorted(rows.items(), key=lambda r: (order.index(r[0][0]), r[0][1], -len(r[1]))):
        print(f"{status:9} {kind:12} {value:14} x{len(where):<3} {hint}\n" + "".join(f"            {w}\n" for w in where), end="")
    used = {v for n in nodes.values() for v in map(str, (n.get("bound") or {}).values())}
    print("no layer of the file uses:", ", ".join(n for i, (n, _, _) in vs.items() if i not in used) or "-")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    elif len(sys.argv) == 4:
        main(*sys.argv[1:])
    else:
        sys.exit(__doc__)
