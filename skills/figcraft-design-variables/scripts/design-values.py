#!/usr/bin/env python3
"""List the values a part of a saved .figcraft file uses. Reads only.

  design-values.py FILE "Desktop - 1" ["Mobile - 390" ...]
  design-values.py --check
"""
import collections, json, sys, zipfile


def hexa(p):
    c = p["color"]
    a = c.get("a", 1) * p.get("opacity", 1)
    return "#%02X%02X%02X" % tuple(round(c[k] * 255) for k in "rgb") + ("" if a > .995 else " %d%%" % round(a * 100))


def walk(nodes, i):
    n = nodes[str(i)]
    if n.get("visible") is False:
        return
    yield n
    for c in n.get("children", []):
        yield from walk(nodes, c)


def values(nodes, root):
    out = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, []]))

    def add(kind, value, n, *fields):
        e = out[kind][value]
        e[0] += 1
        e[1] += any(f in (n.get("bound") or {}) for f in fields)
        if n["name"] not in e[2] and len(e[2]) < 3:
            e[2].append(n["name"])

    for n in walk(nodes, root):
        text = n["type"] == "text"
        for field, kind in (("fills", "text color" if text else "fill"), ("strokes", "stroke")):
            for i, p in enumerate(n.get(field) or []):
                if p.get("type") == "solid" and p.get("visible", True):
                    one = field[:-1]
                    add(kind, hexa(p), n, f"{field}/{i}/color", *([one] if i == 0 else []))
        if text:
            s = n["style"]
            add("text size", "%g %s" % (s["font_size"], s.get("font_style", "")), n, "fontSize")
        if n["type"] in ("frame", "component", "instance", "rectangle"):
            for v in sorted(set((n.get("corners") or {}).get("radii", [])) - {0}):
                add("radius", "%g" % round(v, 1), n, "cornerRadius")
            if any(p.get("visible", True) for p in n.get("strokes") or []):
                add("border", "%g" % round((n.get("stroke") or {}).get("weight", 1), 2), n, "strokeWeight")
        l = n.get("layout")
        if l:
            if len(n.get("children", [])) > 1 and "between" not in str(l.get("main_align", "")).lower():
                add("gap", "%g" % l["gap"], n, "gap")
            for p in sorted(set(l["padding"]) - {0}):
                add("padding", "%g" % p, n, "padding", "paddingHorizontal", "paddingVertical",
                    "paddingLeft", "paddingRight", "paddingTop", "paddingBottom")
    return out


def check():
    solid = {"type": "solid", "color": {"r": 1, "g": 1, "b": 1, "a": 1}}
    nodes = {
        "1": {"type": "frame", "name": "A", "children": [2, 3], "fills": [solid], "bound": {"fill": "x"}, "corners": {"radii": [20, 20, 20, 20]}, "strokes": [solid],
              "layout": {"gap": 8, "padding": [4, 0, 4, 0]}},
        "2": {"type": "text", "name": "T", "fills": [solid], "style": {"font_size": 14.0, "font_style": "Bold"}},
        "3": {"type": "frame", "name": "hidden", "visible": False, "fills": [solid], "children": []},
    }
    v = values(nodes, 1)
    assert v["fill"]["#FFFFFF"][:2] == [1, 1]
    assert v["text color"]["#FFFFFF"][:2] == [1, 0]
    assert v["text size"]["14 Bold"][0] == v["gap"]["8"][0] == v["padding"]["4"][0] == 1
    assert v["radius"]["20"][0] == v["border"]["1"][0] == 1
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
        sys.exit()
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    nodes = json.loads(zipfile.ZipFile(sys.argv[1]).read("document.json"))["nodes"]
    for name in sys.argv[2:]:
        roots = [i for i, n in nodes.items() if n["name"] == name]
        if len(roots) != 1:
            sys.exit(f"{len(roots)} layers are named {name!r}: give a unique name")
        print("##", name)
        for kind, vals in values(nodes, roots[0]).items():
            print(kind)
            for v, (count, bound, where) in sorted(vals.items(), key=lambda x: -x[1][0]):
                print(f"  {v:16} {count:3} uses, {bound:3} bound  {', '.join(where)}")
