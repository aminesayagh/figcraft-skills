#!/usr/bin/env python3
"""Facts for the responsive version of a screen of a saved .figcraft file. Reads only.

  responsive.py plan FILE "Source screen or id" MODE WIDTH    what must change to go to WIDTH, with the values of MODE
  responsive.py review FILE "New screen or id"                what goes out of the screen; the icon and button sizes
  responsive.py --check
"""
import collections, json, sys, zipfile

BOXES = ("frame", "component", "instance", "group")


def kids(nodes, n):
    return [nodes[str(c)] for c in n.get("children", []) if nodes[str(c)].get("visible") is not False]


def walk(nodes, n, x=0.0, y=0.0):
    """Yield (layer, left, top) inside the screen. Rotated layers: origin only."""
    yield n, x, y
    for k in kids(nodes, n):
        t = k.get("transform") or [1, 0, 0, 1, 0, 0]
        yield from walk(nodes, k, x + t[4], y + t[5])


def minimum(nodes, n):
    """Smallest width a layer can take without a change: texts and filling layers can shrink, the rest can't."""
    l, cl = n.get("layout"), n.get("child_layout") or {}
    if n["type"] == "text":
        return 0 if cl.get("sizing_h") == "fill" else n["width"]
    ks = kids(nodes, n)
    if cl.get("sizing_h") == "fixed" or not l or not ks:
        return 0 if cl.get("sizing_h") == "fill" and not ks else n["width"]
    flow = [k for k in ks if not (k.get("child_layout") or {}).get("absolute")]
    each = [minimum(nodes, k) for k in flow] or [0]
    inner = sum(each) + l["gap"] * (len(each) - 1) if l.get("mode") == "horizontal" and not l.get("wrap") else max(each)
    return inner + l["padding"][1] + l["padding"][3]


def values(doc, mode):
    """Variable id -> (name, value in the mode), for the collections that have this mode."""
    ids = {c["id"]: m["id"] for c in doc["variables"]["collections"] for m in c["modes"] if m["name"] == mode}
    if not ids:
        sys.exit(f"no mode is named {mode!r}: " + ", ".join(m["name"] for c in doc["variables"]["collections"] for m in c["modes"]))
    return {v["id"]: (v["name"], v["values"][ids[v["collection"]]].get("value")) for v in doc["variables"]["variables"]
            if v["collection"] in ids and ids[v["collection"]] in v["values"]}


def plan(doc, root, mode, width):
    nodes, vals = doc["nodes"], values(doc, mode)
    wide, smaller, stay = [], collections.Counter(), collections.defaultdict(list)
    for n, x, y in walk(nodes, root):
        if n["type"] in BOXES and n is not root and n.get("type") != "instance":
            m = minimum(nodes, n)
            if m > width:
                wide.append((n, m))
        if n["type"] == "text":
            size, link = n["style"]["font_size"], (n.get("bound") or {}).get("fontSize")
            if link in vals:
                name, to = vals[link]
                smaller[f"{name}: {size:g} -> {to:g}" + ("" if to <= size else "  ! gets BIGGER")] += 1
            else:
                stay[size].append(n)
    parents = {n.get("parent") for n, _ in wide}
    return [(n, m) for n, m in wide if n["id"] not in parents], smaller, stay  # the innermost row says why


def review(nodes, root):
    out, icons, buttons = [], collections.defaultdict(list), collections.defaultdict(list)
    for n, x, y in walk(nodes, root):
        if n is root:
            continue
        if n["type"] in BOXES + ("text", "rectangle") and (x < -1 or x + n["width"] > root["width"] + 1):
            out.append((n, x))
        radii = (n.get("corners") or {}).get("radii") or [0]
        if n["type"] in BOXES and abs(n["width"] - n["height"]) < 1 and n["width"] <= 64 and min(radii) >= n["width"] / 2 - 1:
            buttons[round(n["width"])].append(n)
        if n["type"] in BOXES and max(n["width"], n["height"]) <= 32 and (n.get("exports") or "/Line/" in n["name"]):
            icons[round(max(n["width"], n["height"]))].append(n)
    return out, icons, buttons


def find(nodes, part):
    hits = [part] if part in nodes else [i for i, n in nodes.items() if n["name"] == part]
    if len(hits) != 1:
        sys.exit(f"{len(hits)} layers are named {part!r}: give an id. {', '.join(hits[:12])}")
    return nodes[hits[0]]


def show(ns):
    return ", ".join(f"{n['name'][:24]} ({n['id']})" for n in ns[:6]) + (" ..." if len(ns) > 6 else "")


def check():
    lay = lambda mode, gap=10: {"mode": mode, "gap": gap, "padding": [0, 5, 0, 5], "wrap": False}
    nodes = {"1": {"id": 1, "type": "frame", "name": "S", "width": 400, "height": 100, "children": [2], "layout": lay("vertical")},
             "2": {"id": 2, "type": "frame", "name": "Row", "parent": 1, "width": 400, "height": 50, "children": [3, 4], "layout": lay("horizontal"), "child_layout": {"sizing_h": "fill"}},
             "3": {"id": 3, "type": "rectangle", "name": "a", "parent": 2, "width": 150, "height": 50},
             "4": {"id": 4, "type": "text", "name": "b", "parent": 2, "width": 150, "height": 20, "transform": [1, 0, 0, 1, 260, 0], "style": {"font_size": 20}, "bound": {"fontSize": "v"}}}
    doc = {"nodes": nodes, "variables": {"collections": [{"id": "c", "modes": [{"id": "m", "name": "Mobile"}]}],
           "variables": [{"id": "v", "name": "text/title", "collection": "c", "values": {"m": {"type": "number", "value": 16}}}]}}
    assert minimum(nodes, nodes["2"]) == 320
    wide, smaller, stay = plan(doc, nodes["1"], "Mobile", 300)
    assert [(n["id"], m) for n, m in wide] == [(2, 320)] and smaller == {"text/title: 20 -> 16": 1} and not stay
    assert not plan(doc, nodes["1"], "Mobile", 320)[0]
    assert [n["id"] for n, _ in review(nodes, nodes["1"])[0]] == [4]
    print("ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--check"]:
        check()
    elif len(a) == 5 and a[0] == "plan":
        doc = json.loads(zipfile.ZipFile(a[1]).read("document.json"))
        root = find(doc["nodes"], a[2])
        wide, smaller, stay = plan(doc, root, a[3], float(a[4]))
        print(f"{root['name']}: {root['width']:g} -> {a[4]} ({a[3]})\n## Doesn't fit the width")
        for n, m in wide:
            print(f"  needs {m:g}  {show([n])}: {', '.join(k['name'][:20] for k in kids(doc['nodes'], n)[:8])}")
        print("## Text that follows the mode")
        for t, c in smaller.most_common():
            print(f"  x{c:<3} {t}")
        print("## Text with no variable in this mode: stays as it is")
        for s, ns in sorted(stay.items(), reverse=True):
            print(f"  {s:g}: {show(ns)}")
    elif len(a) == 3 and a[0] == "review":
        nodes = json.loads(zipfile.ZipFile(a[1]).read("document.json"))["nodes"]
        root = find(nodes, a[2])
        out, icons, buttons = review(nodes, root)
        print(f"Out of the screen ({len(out)}): {show([n for n, _ in out]) or '-'}")
        for name, g in (("Icon", icons), ("Round button", buttons)):
            print(f"{name} sizes: " + ("; ".join(f"{s} x{len(ns)}: {show(ns)}" for s, ns in sorted(g.items())) or "-") + ("  ! more than one" if len(g) > 1 else ""))
    else:
        sys.exit(__doc__)
