#!/usr/bin/env python3
"""Write the commands that link a part to the variables of its file. Never writes FILE.

  link.py FILE "Part name or id" MODE commands.json [PICK ...]
  link.py --check

Without a pick: colors, radius and border are linked when exactly one variable has their value.
Text sizes, gaps and paddings may equal a variable made for another use, so they wait for a pick.

Picks   L3                     accept the proposal of line L3
        L3=space/gap/small     link line L3 to that variable
        794.fontSize=text/body one layer (the id printed)
        -L2   or  -794.fontSize   leave it
"""
import collections, importlib.util, json, os, re, sys, zipfile

spec = importlib.util.spec_from_file_location("check_part", os.path.join(os.path.dirname(os.path.abspath(__file__)), "check-part.py"))
cp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cp)
AUTO = ("text color", "box color", "shape color", "stroke color", "radius", "border")
PAINT = re.compile(r"^(fills|strokes)/(\d+)/color$")


def main_of(nodes, n):
    while n.get("source") and str(n["source"]) in nodes:
        n = nodes[str(n["source"])]
    return n


def own(nodes, n):
    """The values of one layer: {field: value}."""
    return {f: v for _, v, m, f, _ in cp.facts(nodes, n["id"]) if m is n and f}


def trouble(n, field):
    """Why a link would move the look even with the same value, or ''."""
    m = PAINT.match(field)
    if m and n[m[1]][int(m[2])]["color"].get("a", 1) < 1:
        return "the transparency is in the color"
    if field == "cornerRadius" and len(set((n.get("corners") or {}).get("radii", []))) > 1:
        return "corners are not all the same"
    if field == "cornerRadius" and min(n["width"], n["height"]) / 2 - 1 <= n["corners"]["radii"][0] < 99:
        return "looks fully round: the use decides"
    return ""


def plan(nodes, root, vs):
    """Return [(line, kind, value, status, hint, [(id, field, name, note)])], one entry per distinct finding."""
    rows, seen = collections.OrderedDict(), set()
    for kind, value, n, field, link in cp.facts(nodes, root):
        status, hint = cp.judge(kind, value, link, vs)
        if status in ("ok", "compare", "look") or not field:
            continue
        m, note = main_of(nodes, n), ""
        if m is not n and own(nodes, m).get(field) != value:
            m, note = n, "differs from its main component"
        note = note or trouble(m, field)
        if (str(m["id"]), field) in seen:
            continue
        seen.add((str(m["id"]), field))
        rows.setdefault((kind, value, status, hint), []).append((str(m["id"]), field, m["name"], note))
    return [(f"L{i}", *k, v) for i, (k, v) in enumerate(rows.items(), 1)]


def choose(lines, picks, vs):
    """Return {(id, field): variable name}."""
    names, out = {n for n, _, _ in vs.values()}, {}
    by_line = {l[0]: l for l in lines}
    for line, kind, value, status, hint, where in lines:
        name = hint.replace(", own transparency kept", "")
        if status == "link" and kind in AUTO and name in names:
            out.update({(i, f): name for i, f, _, note in where if not note})
    for p in sorted(picks, key=lambda p: "." in p.split("=")[0]):  # one layer wins over its line
        drop, (key, eq, name) = p.startswith("-"), p.lstrip("-").partition("=")
        if key in by_line:
            _, _, _, status, hint, where = by_line[key]
            targets = [(i, f) for i, f, _, _ in where]
            name = name or hint.replace(", own transparency kept", "")
        else:
            targets = [(i, f) for l in lines for i, f, _, _ in l[5] if f"{i}.{f}" == key]
        if not targets:
            sys.exit(f"{p}: no such line or layer")
        for t in targets:
            if drop:
                out.pop(t, None)
            elif name in names:
                out[t] = name
            else:
                sys.exit(f"{p}: no variable is named {name!r}")
    return out


def commands(nodes, chosen, vs, root, sizes, mode):
    steps, by = [], collections.OrderedDict()
    if sizes:
        steps.append({"command": "variable.setMode", "params": {"ids": [int(root)], "collection": sizes, "mode": mode}})
    ids = {n: (i, v) for i, (n, v, _) in vs.items()}
    for (i, field), name in chosen.items():
        by.setdefault((field, name), []).append(int(i))
    for (field, name), layers in by.items():
        var, value = ids[name]
        steps.append({"command": "variable.bind", "params": {"ids": layers, "field": field, "variable": var}})
        m = PAINT.match(field)
        if m and value[3] < 100:  # the variable carries the transparency: not twice
            for i in layers:
                if nodes[str(i)][m[1]][int(m[2])].get("opacity", 1) < 1:
                    steps.append({"command": m[1][:-1] + ".set", "params": {"ids": [i], "index": int(m[2]), "opacity": 1.0}})
    return steps


def others(nodes, root, chosen):
    """Top-level layers outside the part that follow a changed main component."""
    def top(n):
        while nodes.get(str(n.get("parent")), {}).get("type") not in (None, "page"):
            n = nodes[str(n["parent"])]
        return n
    changed, found = {i for i, _ in chosen}, set()
    for n in nodes.values():
        if n["type"] == "page":
            continue
        ids, k = {str(n["id"])}, n
        while k.get("source") and str(k["source"]) in nodes:
            k = nodes[str(k["source"])]
            ids.add(str(k["id"]))
        if ids & changed:
            found.add(f"{top(n)['name']} ({top(n)['id']})")
    return sorted(x for x in found if not x.endswith(f"({root})"))


def check():
    white = {"r": 1, "g": 1, "b": 1, "a": 1}
    paint = lambda **k: [{"type": "solid", "color": dict(white), **k}]
    vs = {"1": ("color/surface", (255, 255, 255, 100), {"FRAME_FILL"}), "2": ("color/veil", (255, 255, 255, 20), {"STROKE_COLOR"}),
          "3": ("space/gap/small", 8, {"GAP"}), "4": ("space/padding", 8, {"GAP"}), "5": ("text/body", 14, {"FONT_SIZE"})}
    nodes = {"1": {"id": "1", "type": "frame", "name": "P", "children": [2, 4], "width": 99, "height": 50, "parent": 0},
             "2": {"id": "2", "type": "frame", "name": "A", "children": [], "width": 99, "height": 50, "fills": paint(), "source": 3, "parent": 1},
             "3": {"id": "3", "type": "frame", "name": "M", "children": [], "width": 99, "height": 50, "fills": paint(), "parent": 9},
             "4": {"id": "4", "type": "text", "name": "T", "width": 9, "height": 9, "style": {"font_size": 14.0}, "parent": 1,
                   "strokes": paint(opacity=.2)},
             "9": {"id": "9", "type": "frame", "name": "Other", "children": [3], "width": 9, "height": 9, "parent": 0}, "0": {"id": "0", "type": "page", "name": "Pg"}}
    lines = plan(nodes, "1", vs)
    got = choose(lines, [], vs)
    assert got == {("3", "fills/0/color"): "color/surface", ("4", "strokes/0/color"): "color/veil"}, got  # main, not instance; no text size
    got = choose(lines, ["4.fontSize=text/body", "-3.fills/0/color"], vs)
    assert got == {("4", "strokes/0/color"): "color/veil", ("4", "fontSize"): "text/body"}, got
    steps = commands(nodes, got, vs, "1", "Sizes", "Mobile")
    assert [s["command"] for s in steps] == ["variable.setMode", "variable.bind", "stroke.set", "variable.bind"], steps
    assert others(nodes, "1", {("3", "x"): "y"}) == ["Other (9)"]
    pill = {"width": 80, "height": 35, "corners": {"radii": [20] * 4}}
    assert trouble(pill, "cornerRadius") and not trouble({**pill, "height": 90}, "cornerRadius")
    nodes["3"]["fills"] = paint(opacity=.5)
    assert plan(nodes, "1", vs)[0][5][0][3] == "differs from its main component"
    print("ok")


def main(path, part, mode, out, *picks):
    doc = json.loads(zipfile.ZipFile(path).read("document.json"))
    nodes, vs = doc["nodes"], cp.variables(doc, mode)
    roots = [part] if part in nodes else [i for i, n in nodes.items() if n["name"] == part]
    if len(roots) != 1:
        sys.exit(f"{len(roots)} layers are named {part!r}: give an id. {', '.join(roots[:12])}")
    root = roots[0]
    lines = plan(nodes, root, vs)
    chosen = choose(lines, picks, vs)
    sizes = next(c for c in doc["variables"]["collections"] if any(m["name"] == mode for m in c["modes"]))
    want = next(m["id"] for m in sizes["modes"] if m["name"] == mode)
    is_set = (nodes[root].get("var_modes") or {}).get(sizes["id"]) == want
    steps = commands(nodes, chosen, vs, root, None if is_set else sizes["name"], mode)
    json.dump(steps, open(out, "w"), ensure_ascii=False)
    for line, kind, value, status, hint, where in lines:
        done = [w for w in where if (w[0], w[1]) in chosen]
        names = sorted({chosen[w[0], w[1]] for w in done})
        state = "LINKED" if len(done) == len(where) else f"{len(done)} of {len(where)}" if done else "to pick"
        print(f"{line:4} {state:8} {kind:12} {cp.show(value):14} x{len(where):<3} {status}: {hint}" + (f" => {', '.join(names)}" if names else ""))
        left = collections.OrderedDict()
        for i, f, name, note in where:
            if (i, f) not in chosen:
                left.setdefault((i, name, note), []).append(f)
        notes = collections.OrderedDict()
        for (i, name, note), fields in left.items():
            notes.setdefault((note, " ".join(sorted(fields))), []).append(f"{i} {name[:22]}")
        for (note, fields), layers in notes.items():
            print(f"       {fields}{' (' + note + ')' if note else ''}: {', '.join(layers)}")
    print(f"{len(chosen)} links, {len(steps)} commands{'' if is_set else f', mode {mode} set on the part'}")
    print("also follow (render them, and check their mode):", ", ".join(others(nodes, root, chosen)) or "-")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    elif len(sys.argv) > 4:
        main(*sys.argv[1:])
    else:
        sys.exit(__doc__)
