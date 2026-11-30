#!/usr/bin/env python3
"""Find the repeated parts of a saved .figcraft file that could be components. Reads only.

  propose.py FILE [--min USES] ["Part name or id" ...]     (no part: the whole file; default 2 uses)
  propose.py --check

SAME: same layers inside, in the same order. ALIKE: same name, other layers inside.
"""
import collections, json, sys, zipfile

BOXES = ("frame", "group", "component", "instance", "componentSet")
SMALL = 3  # layers: a part with fewer is not worth a component


def build(nodes):
    sig, size = {}, {}

    def go(i):
        n = nodes[str(i)]
        if n["type"] == "instance":  # its inside is the business of its main
            main = nodes.get(str(n.get("component")), {})
            top = nodes.get(str(main.get("parent")), {})
            s, z = ("instance", top["id"] if top.get("type") == "componentSet" else n.get("component")), SMALL
        else:
            kids = [c for c in n.get("children", []) if nodes[str(c)].get("visible") is not False]
            for c in n.get("children", []):
                go(c)
            s = ("frame" if n["type"] in BOXES else n["type"], (n.get("layout") or {}).get("mode"), tuple(sig[c] for c in kids))
            z = 1 + sum(size[c] for c in kids)
        sig[n["id"]], size[n["id"]] = s, z
    for n in nodes.values():
        if n["type"] == "page":
            go(n["id"])
    return sig, size


def texts(nodes, i):
    n = nodes[str(i)]
    return [n.get("characters")] if n["type"] == "text" else [t for c in n.get("children", []) for t in texts(nodes, c)]


def paints(nodes, i, images=False):
    n = nodes[str(i)]
    own = [json.dumps(p.get("image") if images else p.get("color"), sort_keys=True) for p in n.get("fills") or []
           if (p.get("type") == "image") == images and p.get("visible", True)]
    return own + [x for c in n.get("children", []) for x in paints(nodes, c, images)]


def differs(nodes, ids):
    """What changes between the copies: text and image become properties; color and size become variants."""
    out = []
    for name, f in (("text", lambda i: texts(nodes, i)), ("image", lambda i: paints(nodes, i, True)),
                    ("color", lambda i: paints(nodes, i)),
                    ("size", lambda i: (round(nodes[str(i)]["width"]), round(nodes[str(i)]["height"])))):
        if len({json.dumps(f(i)) for i in ids}) > 1:
            out.append(name)
    return out


def screen(nodes, i):
    n = nodes[str(i)]
    while str(n.get("parent")) in nodes and nodes[str(n["parent"])]["type"] != "page":
        n = nodes[str(n["parent"])]
    return n["name"]


def inside(nodes, i, roots):
    while str(i) in nodes:
        if i in roots:
            return True
        i = nodes[str(i)].get("parent")
    return False


def skip(nodes, i):
    """In an instance, or the inside of a main, a logo or an icon: never proposed."""
    n = nodes[str(i)]
    if n.get("exports") or max(n.get("width", 0), n.get("height", 0)) <= 32:
        return True
    while n and n["type"] != "page":
        if n.get("visible") is False or n["type"] in ("instance", "component", "componentSet") or n["name"].lower().startswith("logo"):
            return True
        n = nodes.get(str(n.get("parent")))
    return False


def propose(nodes, roots, least):
    sig, size = build(nodes)
    mains = {sig[n["id"]]: n for n in nodes.values() if n["type"] == "component"}
    pool = [n["id"] for n in nodes.values() if n["type"] in ("frame", "group") and n["id"] in sig
            and size[n["id"]] >= SMALL and not skip(nodes, n["id"]) and (not roots or inside(nodes, n["id"], roots))]
    same = collections.defaultdict(list)
    for i in pool:
        same[sig[i]].append(i)
    groups = [(s, ids) for s, ids in same.items() if len(ids) >= least or s in mains]
    groups.sort(key=lambda g: -size[g[1][0]])
    covered, out = set(), []
    for s, ids in groups:  # the biggest part first; a part that only repeats inside it is not proposed again
        if all(i in covered for i in ids):
            continue
        for i in ids:
            stack = list(nodes[str(i)].get("children", []))
            while stack:
                c = stack.pop()
                covered.add(c)
                stack += nodes[str(c)].get("children", [])
        out.append({"kind": "SAME", "ids": ids, "layers": size[ids[0]], "differs": differs(nodes, ids),
                    "main": mains[s]["name"] if s in mains else None})
    taken = {i for o in out for i in o["ids"]}
    heads = collections.defaultdict(list)
    for i in pool:
        if i not in taken and " / " in nodes[str(i)]["name"]:
            heads[nodes[str(i)]["name"].split(" / ")[0]].append(i)
    tops = {n["id"] for p in nodes.values() if p["type"] == "page" for n in map(lambda c: nodes[str(c)], p.get("children", []))}
    for h, ids in heads.items():
        ids = [i for i in ids if i not in tops]  # screens of one page share a name on purpose
        if len(ids) >= least:
            out.append({"kind": "ALIKE", "ids": ids, "layers": max(size[i] for i in ids), "differs": ["layers inside"], "main": None, "head": h})
    return out


def check():
    def card(i, t, w=100):
        return {str(i): {"id": i, "type": "frame", "name": f"Card / {t}", "parent": 1, "children": [i + 1, i + 2], "width": w, "height": 80},
                str(i + 1): {"id": i + 1, "type": "text", "name": "t", "characters": t, "parent": i, "width": 40, "height": 10},
                str(i + 2): {"id": i + 2, "type": "rectangle", "name": "r", "parent": i, "width": 40, "height": 40}}
    nodes = {"0": {"id": 0, "type": "page", "name": "P", "children": [1]},
             "1": {"id": 1, "type": "frame", "name": "Screen", "parent": 0, "children": [10, 20], "width": 400, "height": 400},
             **card(10, "A"), **card(20, "B", 120)}
    r = propose(nodes, set(), 2)
    assert len(r) == 1 and r[0]["ids"] == [10, 20] and r[0]["differs"] == ["text", "size"], r
    nodes["22"]["type"] = "text"
    nodes["22"]["characters"] = "x"
    assert [x["kind"] for x in propose(nodes, set(), 2)] == ["ALIKE"]
    nodes["20"]["visible"] = False
    assert propose(nodes, set(), 2) == []
    nodes["10"]["type"] = "component"
    assert propose(nodes, set(), 2) == []
    print("ok")


def main(path, least, parts):
    nodes = json.loads(zipfile.ZipFile(path).read("document.json"))["nodes"]
    roots = set()
    for p in parts:
        hits = [p] if p in nodes else [i for i, n in nodes.items() if n["name"] == p]
        if len(hits) != 1:
            sys.exit(f"{len(hits)} layers are named {p!r}: give an id. {', '.join(hits[:12])}")
        roots.add(int(hits[0]))
    rows = propose(nodes, roots, least)
    for k, o in enumerate(rows, 1):
        where = collections.Counter(screen(nodes, i) for i in o["ids"])
        print(f"P{k} {o['kind']:5} {o.get('head') or nodes[str(o['ids'][0])]['name']}: {len(o['ids'])} uses, {o['layers']} layers, differs: {', '.join(o['differs']) or 'nothing'}"
              + (f"  ! same layers as the component {o['main']!r}" if o["main"] else ""))
        print("   in " + ", ".join(f"{s} x{c}" for s, c in where.items()))
        print("   ids " + " ".join(map(str, o["ids"][:20])) + (" ..." if len(o["ids"]) > 20 else ""))
    used = collections.Counter(n.get("component") for n in nodes.values() if n["type"] == "instance")
    lone = [n["name"] for n in nodes.values() if n["type"] == "component" and not used[n["id"]]]
    print(f"{len(rows)} proposals. Components without a copy: {', '.join(lone) or '-'}")


if __name__ == "__main__":
    a, least = sys.argv[1:], 2
    if a == ["--check"]:
        check()
        sys.exit()
    if "--min" in a[:-1]:
        k = a.index("--min")
        least = int(a[k + 1])
        del a[k:k + 2]
    if not a:
        sys.exit(__doc__)
    main(a[0], least, a[1:])
