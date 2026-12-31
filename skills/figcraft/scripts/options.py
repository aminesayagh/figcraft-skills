#!/usr/bin/env python3
"""Compare a few options of a component, side by side, through change.py (a copy first, then the window).

  options.py draw COMPONENT [--variant "kind=full"] --option LABEL CODE [--option LABEL CODE ...] [-o compare.py]
  options.py clear COMPONENT [--variant "kind=full"] [-o clear.py]

draw writes a change file. Run it with `change.py try compare.py FILE`, then `change.py apply compare.py FILE`.
It draws one frame named "Options · COMPONENT", in free space beside the component: "Today" (an instance of the
component) and each option (a detached copy with CODE applied), side by side, each under its label "A · LABEL".
The component itself is never edited. Drawing again replaces the comparison of that component.
clear writes a change that deletes that frame, and only it (run it with change.py try, then apply).

CODE is Python run on the option's copy, with:
  edit(*layers, **props)   set props on the layer named layers[-1] inside layers[-2]... inside the copy (no layer: the copy).
                           A color, space, corner or text size given as a name is a variable, kept linked (see kit.py).
  c, k, call               the copy's id, a kit.Kit, and call(command, params).
  options.py draw "Card" --option "narrower title" 'edit("Title", width=120, textAutoResize="height")' \\
                         --option "lighter background" 'edit(opacity=0.6)'
`python3 options.py --check` tests it on an invented file, without the window.
"""
import argparse, os, string, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import Kit, frame, text, inst

GAP = 100  # page units between the comparison and the layers around it


def title(component, variant=None):
    return f"Options · {component}" + (f" ({variant})" if variant else "")


def top(call, page):
    """[(id, name, (x0, y0, x1, y1))] of the top-level layers of a page."""
    out = []
    for kid in call("node.get", {"id": page, "fields": ["children"]}).get("children", []):
        n = call("node.get", {"id": kid["id"], "fields": ["name", "absoluteBounds"]})
        b = n["absoluteBounds"]
        out.append((n["id"], n["name"], (b["x"], b["y"], b["x"] + b["width"], b["y"] + b["height"])))
    return out


def comparisons(call, name):
    """The ids of the top-level layers named name, on every page."""
    return [i for p in call("page.list", {}) for i, n, _ in top(call, p["id"]) if n == name]


def free(box, others):
    """box (x0, y0, x1, y1) moved right, past every box it overlaps, GAP apart."""
    x0, y0, x1, y1 = box
    while hit := [b for b in others if x0 < b[2] + GAP and b[0] - GAP < x1 and y0 < b[3] + GAP and b[1] - GAP < y1]:
        dx = max(b[2] for b in hit) + GAP - x0
        x0, x1 = x0 + dx, x1 + dx
    return x0, y0


def draw(call, component, variant, options):
    """options: [(label, fn(k, c, call, edit))]. Draws (or redraws) the comparison of the component."""
    k = Kit(call)
    target = k.variant(component, variant) if variant else k.component(component)
    name = title(component, variant)
    if old := comparisons(call, name):
        call("edit.delete", {"ids": old})
    page = next(c["page"] for c in call("component.list", {}) if c["id"] == target)
    call("page.select", {"id": page})
    t = k.get(target)["absoluteBounds"]
    layers = top(call, page)
    # beside the top-level layer that holds the component (its set, its board), at the component's height
    holder = next((b for _, _, b in layers if b[0] <= t["x"] < b[2] and b[1] <= t["y"] < b[3]), None)
    x = (holder[2] if holder else t["x"] + t["width"]) + GAP
    box = k.draw(frame(name, gap=40, pad=40, fill="#ffffff"), x=x, y=t["y"])
    labels = ["Today"] + [f"{string.ascii_uppercase[n]} · {label}" for n, (label, _) in enumerate(options)]
    for n, label in enumerate(labels):
        col = k.draw(frame(label, text(label, size=14, outside=True, fill="#333333"), inst(target), dir="vertical", gap=12), parent=box)
        if n:
            copy = k.get(col)["children"][1]["id"]
            call("component.detach", {"ids": [copy]})
            options[n - 1][1](k, copy, call, editor(k, copy))
    b = k.get(box)["absoluteBounds"]
    x, y = free((b["x"], b["y"], b["x"] + b["width"], b["y"] + b["height"]), [bb for i, _, bb in layers if i != box])
    call("node.set", {"ids": [box], "props": {"x": x, "y": y}})
    return box


def editor(k, copy):
    def edit(*layers, **props):
        i = k.find(copy, *layers) if layers else copy
        p, links = k.resolve(props)
        k.call("node.set", {"ids": [i], "props": p})
        k.link(i, links)
    return edit


def clear(call, component, variant=None):
    name = title(component, variant)
    ids = comparisons(call, name)
    if not ids:
        raise LookupError(f'no frame named "{name}": nothing to clear')
    call("edit.delete", {"ids": ids})


def write_draw(component, variant, options, out):
    lines = ["from options import draw", ""]
    for n, (label, code) in enumerate(options):
        compile(code, f"option {label}", "exec")  # a typo stops here, not in the window
        lines += [f"def option_{string.ascii_lowercase[n]}(k, c, call, edit):  # {label}"]
        lines += ["    " + line for line in code.splitlines()] + [""]
    pairs = ", ".join(f"({label!r}, option_{string.ascii_lowercase[n]})" for n, (label, _) in enumerate(options))
    lines += ['TYPED_OK = {"Options · *": "a temporary comparison, deleted after the choice"}', "", "def go(call):", f"    draw(call, {component!r}, {variant!r}, [{pairs}])", ""]
    open(out, "w").write("\n".join(lines))


def write_clear(component, variant, out):
    open(out, "w").write(f"from options import clear\n\ndef go(call):\n    clear(call, {component!r}, {variant!r})\n")


# ---- self-check: an invented file, no window

def check():
    import io, json, tempfile
    from contextlib import redirect_stdout
    from change import Headless, run

    def overlap(a, b):
        return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

    with tempfile.TemporaryDirectory() as t:
        file = f"{t}/shop.figcraft"
        s = Headless(t)

        def call(command, params=None):
            r = s.call(command, params or {})
            assert r["ok"], f"{command} {params} -> {r['error']}"
            return r["result"]

        call("node.create", {"type": "frame", "name": "Home", "x": 0, "y": 0, "width": 400, "height": 300})
        card = call("node.create", {"type": "frame", "name": "Card", "x": 500, "y": 0, "width": 200, "height": 100, "props": {"fill": "#eeeeee"}})["id"]
        call("node.create", {"type": "text", "text": "Plum jam", "name": "Title", "parent": card, "x": 10, "y": 10})
        card = call("component.create", {"ids": [card]})["id"]
        # right where the comparison would go first: it must move past it
        call("node.create", {"type": "frame", "name": "Basket", "x": 760, "y": -50, "width": 300, "height": 300})
        assert s.tool("save_file", {"path": file})["ok"]
        before = {i: call("node.get", {"id": i}) for i in [card] + call("node.find", {"root": card})["ids"]}
        start = {i for i, _, _ in top(call, 1)}

        compare, wipe = f"{t}/compare.py", f"{t}/clear.py"
        write_draw("Card", None, [("narrower title", 'edit("Title", width=40, textAutoResize="height")'),
                                  ("lighter background", "edit(opacity=0.5)")], compare)
        write_clear("Card", None, wipe)

        def go(change):
            with redirect_stdout(io.StringIO()):
                return run(change, s.call)

        for time in (1, 2):  # drawing again replaces the comparison
            done, err = go(compare)
            assert err is None, err
            layers = top(call, 1)
            found = [(i, b) for i, n, b in layers if n == "Options · Card"]
            assert len(found) == 1, f"draw {time}: {len(found)} comparison frames"
            box, bb = found[0]
            hits = [n for i, n, b in layers if i != box and overlap(b, bb)]
            assert not hits, f"the comparison overlaps {hits}"
            cols = [call("node.get", {"id": c["id"]}) for c in call("node.get", {"id": box})["children"]]
            assert [c["name"] for c in cols] == ["Today", "A · narrower title", "B · lighter background"], [c["name"] for c in cols]
            assert all(a["y"] == b["y"] and a["x"] + a["width"] < b["x"] for a, b in zip(cols, cols[1:])), "not side by side"
            for c in cols:
                label, shown = c["children"]
                assert label["type"] == "TEXT" and label["characters"] == c["name"], label
                assert shown["type"] == ("INSTANCE" if c["name"] == "Today" else "FRAME"), (c["name"], shown["type"])
            after = {i: call("node.get", {"id": i}) for i in before}
            assert after == before, "the component itself changed"
            a, b = (call("node.get", {"id": c["children"][1]["id"]}) for c in cols[1:])
            assert a["children"][0]["width"] == 40 and a.get("opacity", 1) == 1, "option A"
            assert b["opacity"] == 0.5 and b["children"][0]["width"] != 40, "option B"

        done, err = go(wipe)
        assert err is None, err
        assert {i for i, _, _ in top(call, 1)} == start, "clear did not remove exactly the comparison"
        assert {i: call("node.get", {"id": i}) for i in before} == before, "clear changed the component"
        done, err = go(wipe)
        assert err and "nothing to clear" in err, err
        s.close()
    print("ok")


def main():
    if sys.argv[1:] == ["--check"]:
        return check()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["draw", "clear"])
    p.add_argument("component")
    p.add_argument("--variant")
    p.add_argument("--option", nargs=2, action="append", metavar=("LABEL", "CODE"), default=[])
    p.add_argument("-o", "--out")
    a = p.parse_args()
    out = a.out or f"{a.what if a.what == 'clear' else 'compare'}.py"
    if a.what == "draw":
        if not a.option:
            p.error("give at least one --option LABEL CODE")
        write_draw(a.component, a.variant, a.option, out)
    else:
        write_clear(a.component, a.variant, out)
    print(f"wrote {out}. Next: change.py try {out} FILE, then change.py apply {out} FILE")


if __name__ == "__main__":
    main()
