#!/usr/bin/env python3
"""Organize a .figcraft file with rules, without a model. Never writes FILE.

One page, in columns with a big title: LOGO LEGACY, VISUAL IDENTITY, Components, then one per page ("Home page").
A file that already has big titles is organized by the user: nothing is moved, only unnamed layers get a name.

  organize.py scan FILE [plan.json]             propose columns, places and names; write them in plan.json
  organize.py set plan.json ID=NAME "ID@COLUMN" ...  correct the plan (ID= keeps the name as it is)
  organize.py build plan.json commands.json [PAGE NAME]   turn the plan into FigCraft commands
  organize.py verify BEFORE AFTER               only names, pages, places and new titles may differ
  organize.py --check
"""
import collections, json, os, re, sys, zipfile

GLOSSARY = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "names.json")))
GENERIC = re.compile(r"^(frame|group|rectangle|ellipse|vector|union|subtract|exclude|intersect|image|component|line|polygon|star|section)"
                     r"( \d+)?$|^[0-9a-f]{8}-[0-9a-f]{4}-", re.I)
SIZES = {"mobile": "Mobile", "tablet": "Tablet", "desktop": "Laptop", "laptop": "Laptop"}
SCREEN = re.compile(r"^(mobile|tablet|desktop|laptop)\s*-\s*\d+(?:\s*/\s*(.+))?$", re.I)
ROLES = {"Image", "Photo", "Illustration", "Texts", "Name and price", "Actions", "List", "Button", "Tag", "Card", "Row", "Block", "Wrapper"}
NAMED = re.compile(r"^(.+) / (Mobile|Tablet|Laptop)$")  # a screen already named by this script
LEGACY, IDENTITY, COMPONENTS, LEFT = "LOGO LEGACY", "VISUAL IDENTITY", "Components", "left where it is"
TITLE = 100  # a text of the page at least this big is the title of a column
BOXES = ("frame", "component", "instance", "componentSet", "group")
DRAWN = ("vector", "ellipse", "boolean", "booleanGroup", "line", "polygon", "star")
GAP, ROW_GAP, WRAP = 120, 240, 2800
COLUMN, COLUMN_GAP, UNDER_TITLE = 3760, 1000, 487  # measured on the board the user organized (2026-11-30)


def load(path):
    doc = json.loads(zipfile.ZipFile(path).read("document.json"))
    return doc, {int(i): n for i, n in doc["nodes"].items()}


def generic(name):
    return name not in ROLES and bool(GENERIC.match(name.strip()))


def english(name):
    return GLOSSARY.get(name, name)


class Reader:
    def __init__(self, N):
        self.N = N

    def kids(self, i):
        return [c for c in self.N[i].get("children", []) if self.N[c].get("visible") is not False]

    def walk(self, i):
        yield i
        for c in self.N[i].get("children", []):
            yield from self.walk(c)

    def texts(self, i):
        n = self.N[i]
        if n["type"] == "text":
            return [(n.get("style", {}).get("font_size", 0), " ".join((n.get("characters") or "").split()))]
        return [t for c in self.kids(i) for t in self.texts(c)]

    def title(self, i):
        t = self.texts(i)
        t = [x for x in t if "€" not in x[1]] or t
        return max(t, key=lambda x: x[0])[1][:32] if t else ""

    def leaves(self, i):
        k = self.kids(i)
        return [x for c in k for x in self.leaves(c)] if k else [i]

    def icon(self, i):
        n = self.N[i]
        if n["type"] not in BOXES or max(n["width"], n["height"]) > 32:
            return False
        if "/Line/" in n["name"]:
            return True
        # a small button holds an icon; an icon holds only drawn shapes
        return bool(self.kids(i)) and not n.get("interactions") and not any(self.icon(k) for k in self.kids(i)) \
            and all(self.N[x]["type"] in DRAWN for x in self.leaves(i))

    def photo(self, i):
        return any(f.get("type") == "image" for f in self.N[i].get("fills") or [])

    def painted(self, i):
        n = self.N[i]
        return any(f.get("visible") is not False for f in (n.get("fills") or []) + (n.get("strokes") or []))

    def radius(self, i):
        return min((self.N[i].get("corners") or {}).get("radii") or [0])

    def links(self, i):
        return any(self.N[x].get("interactions") for x in self.walk(i))

    def layers(self, i, depth=0):
        """Layers worth a name: not inside a logo, an icon or an instance; not drawn shapes, texts or hidden layers."""
        n = self.N[i]
        if n.get("visible") is False or n["name"].lower() == "logo" or n.get("is_mask") or n.get("mask"):
            return
        if depth and (n["type"] in DRAWN or n["type"] == "text" or n.get("source") and n["type"] != "instance" or self.icon(i)):
            return
        yield i
        if n["type"] != "instance":
            for c in n.get("children", []):
                yield from self.layers(c, depth + 1)


def role(r, i, named):
    """The rule name of an unnamed layer, or None."""
    n, kids = r.N[i], r.kids(i)
    if n["type"] == "rectangle":
        return "Image" if r.photo(i) else None
    if n["type"] not in BOXES:
        return None
    if not kids:
        return "Photo" if r.photo(i) else None
    texts, leaves = r.texts(i), r.leaves(i)
    icons = [x for x in r.walk(i) if r.icon(x)]
    if not texts and len(icons) == 1 and all(x in set(r.walk(icons[0])) for x in leaves):
        label = r.N[icons[0]]["name"].split("/")[-1].replace(" - ", " ").strip()
        return f"Button / {'Icon' if generic(label) else label}"
    if len(kids) > 1 and all(named.get(k, r.N[k]["name"]).startswith("Button / ") for k in kids):
        return "Actions"
    if all(r.icon(k) for k in kids) and n["width"] <= 64:  # two icons in one button: only one shows at a time
        return f"Button / {r.N[kids[-1]]['name'].split('/')[-1].replace(' - ', ' ').strip()}"
    if not texts and all(r.N[x]["type"] in DRAWN for x in leaves):
        return "Illustration"
    if not texts and any(r.photo(x) for x in r.walk(i)):
        return "Photo"
    if len(texts) == 1 and len(leaves) == 1 and r.painted(i) and n["height"] <= 64 and r.radius(i) >= 8:
        t = texts[0][1][:32]
        return f"Tag / {t}" if t.isupper() and not n.get("interactions") else f"Button / {t}"
    if len(texts) == len(leaves) and len(texts) > 1:
        return "Name and price" if any("€" in t for _, t in texts) else "Texts"
    heads = [named.get(k, r.N[k]["name"]).split(" / ")[0] for k in kids]
    if len(kids) >= 3 and len(set(heads)) == 1 and not generic(heads[0]):
        return f"{heads[0]} list"
    same = {(r.N[k]["type"], tuple(x["type"] for x in map(r.N.get, r.kids(k)))) for k in kids}
    if len(kids) >= 3 and len(same) == 1:
        return "List"
    t = r.title(i)
    if t and r.radius(i) >= 12 and (r.painted(i) or any(r.photo(x) for x in r.walk(i))):
        return f"Card / {t}"
    if t and len(kids) > 1:
        return f"{'Row' if (n.get('layout') or {}).get('direction') == 'horizontal' else 'Block'} / {t}"
    return f"Wrapper / {t}" if t else None


def scan(N):
    r = Reader(N)
    pages = [i for i, n in N.items() if n["type"] == "page" and n["name"] != "Library components"]
    acts = [a for n in N.values() for x in n.get("interactions") or [] for a in x.get("actions", [])]
    dests = {int(a["dest"]) for a in acts if str(a.get("dest", "")).isdigit()}
    overlays = {int(a["dest"]) for a in acts if a.get("type") == "openOverlay" and str(a.get("dest", "")).isdigit()}
    def place(i):
        return N[i].get("transform", [1, 0, 0, 1, 0, 0])[4:]

    items, number = [], collections.Counter()
    heads = [i for p in pages for i in N[p].get("children", []) if N[i]["type"] == "text" and N[i]["style"]["font_size"] >= TITLE]
    features = collections.Counter()
    feature_of, size_of = {}, {}
    for p in pages:
        for i in N[p].get("children", []):
            m, done = SCREEN.match(N[i]["name"]), NAMED.match(N[i]["name"])
            if i not in overlays and N[i]["type"] == "frame" and (m or done or i in dests or N[i].get("var_modes")):
                feature_of[i] = english(m.group(2)) if m and m.group(2) else done.group(1) if done else "Home"
                features[feature_of[i]] += 1
                size_of[i] = SIZES[m.group(1).lower()] if m else done.group(2) if done else ""
    for p in pages:
        for i in N[p].get("children", []):
            if i in heads:
                continue
            n, m = N[i], SCREEN.match(N[i]["name"])
            texts, kids = r.texts(i), r.kids(i)
            name, auto = english(n["name"]), None
            if i in overlays:
                page, row, why = COMPONENTS, "2 menus", "opened by a prototype link"
            elif i in feature_of:
                f = feature_of[i]
                page, row, why = f"{f} page", "1", "screen"
                if f != "Home" and features[f] == 1:  # one size only: under the Home screen of that size
                    under = [k for k in feature_of if feature_of[k] == "Home" and size_of[k] and size_of[k] == size_of[i]]
                    if under:
                        page, row, why = "Home page", f"under {under[0]}", "screen with one size"
                if m:
                    name = f"{f} / {SIZES[m.group(1).lower()]}"
            elif n["type"] in ("component", "componentSet", "instance"):
                page, row, why = COMPONENTS, "3 components", n["type"]
            elif r.links(i):
                page, row, why = COMPONENTS, "4 other", "has prototype links"
            elif max(n["width"], n["height"]) < 24:
                page, row, why = LEFT, "1", "tiny: a leftover?"
            elif not kids and n["type"] == "frame" and len(n.get("fills") or []) == 1 and n["fills"][0]["type"] == "solid":
                c = n["fills"][0]["color"]
                page, row, why = IDENTITY, "2 colors", "plain color"
                auto = "Color / #%02X%02X%02X" % tuple(round(c[k] * 255) for k in "rgb")
            elif len(texts) >= 4:
                page, row, why, auto = IDENTITY, "3 type", "only texts", "Type sample"
            elif not kids and not r.photo(i) and n["type"] == "frame":
                page, row, why = LEFT, "1", "empty: a leftover?"
            else:
                big = n["width"] >= 600
                page, row, why = IDENTITY, "1 logos" if big else "4 marks", "drawing without prototype links"
                if big and "legacy" in n["name"].lower():
                    page = LEGACY
                kind = "Logo" if big else "Logo mark"
                number[kind] += 1
                auto = f"{kind} / {number[kind]}"
            if auto and generic(n["name"]):  # a name given by someone stays
                name = auto
            it = {"id": i, "was": n["name"], "name": name, "page": page, "row": row, "why": why, "keep": False,
                  "size": [round(n["width"]), round(n["height"])], "from": p}
            own = [h for h in heads if place(h)[0] <= place(i)[0] + 1 and N[h].get("parent") == p]
            if own:
                it.update(page=N[max(own, key=lambda h: place(h)[0])]["characters"].strip(), keep=True, why="where the user put it")
            elif heads:
                it.update(page=LEFT, keep=True, why="outside the columns")
            items.append(it)
    names, hand = {}, []
    tops = [x["id"] for x in items if not x["row"][2:] in ("logos", "marks", "colors", "type") and x["page"] != LEFT]
    top_of = {}
    for t in tops:
        for x in r.walk(t):
            top_of[x] = t
    # Same texts on two screens: the unnamed one takes the name of the named one.
    sign = lambda i: tuple(sorted(t for _, t in r.texts(i)))
    known = collections.defaultdict(list)
    todo = [i for t in tops for i in r.layers(t) if i != t]
    for i in todo:
        if not generic(N[i]["name"]) and N[i]["type"] in BOXES and len(sign(i)) > 1:
            known[sign(i)].append(i)
    for i in reversed(todo):  # children before parents
        n = N[i]
        parent = N.get(n.get("parent"), {})
        if parent.get("type") == "componentSet":
            continue  # a variant: its name holds its property
        if not generic(n["name"]):
            if english(n["name"]) != n["name"]:
                names[i] = english(n["name"])
            continue
        if n["type"] == "instance":
            main = N.get(n.get("component"), {}).get("name", "")
            new = main if main and not generic(main) else None
            if not new:  # a copy of an unnamed component: same kind, its own text
                kind = (role(r, n["component"], names) or "").split(" / ")[0] if n.get("component") in N else ""
                new = f"{kind} / {r.title(i)}" if kind and r.title(i) else None
        else:
            new = role(r, i, names)
        same = [k for k in known.get(sign(i), []) if top_of[k] != top_of[i]]
        if same and n["type"] in BOXES and (new is None or new.split(" / ")[0] in ("Row", "Block", "Wrapper", "Card", "Texts")):
            new = english(N[same[0]]["name"])
        if new:
            names[i] = new
        else:
            hand.append(i)
    for i in todo:  # a layer never repeats the name of its parent
        p = N[i].get("parent")
        if i in names and names[i] == names.get(p, english(N.get(p, {}).get("name", ""))):
            names[i] = f"{names[i]} / Content"
    layers = [{"id": i, "was": N[i]["name"], "name": names[i], "in": N[top_of[i]]["name"]} for i in todo if i in names]
    unknown = sorted({N[i]["name"] for i in todo if not generic(N[i]["name"]) and "/Line/" not in N[i]["name"] and "=" not in N[i]["name"]
                      and N[i]["name"].split(" / ")[0] not in ROLES and N[i]["name"] not in GLOSSARY and N[i]["name"] not in GLOSSARY.values()
                      and N[i]["name"] not in {t for _, t in r.texts(i)}})
    b = N[pages[0]].get("background") or {}
    home = next((x["from"] for x in items if x["row"] == "1"), pages[0])
    return {"titles": bool(heads), "page": home, "dark": sum(b.get(k, 1) for k in "rgb") < 1.5, "items": items, "layers": layers,
            "by_hand": [{"id": i, "was": N[i]["name"], "in": N[top_of[i]]["name"], "text": r.title(i),
                         "size": [round(N[i]["width"]), round(N[i]["height"])]} for i in hand],
            "not_in_glossary": unknown}


def show(plan):
    if plan["titles"]:
        print("Organized by the user: nothing will be moved.")
    for page in columns(plan):
        rows = [x for x in plan["items"] if x["page"] == page]
        print(f"\n{page}: {len(rows)}")
        for x in sorted(rows, key=lambda x: (x["row"], x["size"][0])):
            print(f"  {x['id']:>5} {x['was'][:28]:28} -> {x['name'][:34]:34} {x['why']}")
    count = collections.Counter(x["in"] for x in plan["layers"])
    print(f"\nLayers to rename: {len(plan['layers'])} ({', '.join(f'{k} {v}' for k, v in count.items())})")
    groups = collections.defaultdict(list)
    for x in plan["layers"]:
        groups[x["name"]].append(x["was"])
    for k, v in sorted(groups.items()):
        print(f"  {k[:46]:46} x{len(v):<3} <- {', '.join(sorted(set(v)))[:70]}")
    print(f"\nNo rule fits: {len(plan['by_hand'])}")
    for x in plan["by_hand"]:
        print(f"  {x['id']:>5} {x['was'][:22]:22} {x['in'][:26]:26} {x['size']} {x['text']}")
    print("\nNot in names.json:", ", ".join(plan["not_in_glossary"]) or "-")


def change(plan, text):
    m = re.match(r"^(\d+)([=@])(.*)$", text)
    if not m:
        sys.exit(f"not understood: {text}")
    i, sign, value = int(m[1]), m[2], m[3]
    items = [x for x in plan["items"] if x["id"] == i]
    if sign == "@":
        if not items or items[0]["keep"]:
            sys.exit(f"{text}: not a layer that the script may place")
        items[0].update(page=value, why="decided by hand")
        return
    found = items + [x for x in plan["layers"] if x["id"] == i]
    late = [x for x in plan["by_hand"] if x["id"] == i]
    if late:
        plan["by_hand"].remove(late[0])
        found = [{**late[0], "name": value}]
        plan["layers"] += found
    if not found:
        sys.exit(f"{i} is not in the plan")
    found[0]["name"] = value or found[0]["was"]


def columns(plan):
    found = list(dict.fromkeys(x["page"] for x in plan["items"]))
    first = [c for c in (LEGACY, IDENTITY, COMPONENTS) if c in found]
    return first + sorted(c for c in found if c not in first and c != LEFT) + [c for c in found if c == LEFT]


def places(items, big_first=False):
    """Rows of one column, from (0, 0): {id: (x, y)}, width, height."""
    out, y, wide = {}, 0, 0
    below = {x["id"]: int(x["row"].split()[1]) for x in items if x["row"].startswith("under ")}
    for row in sorted({x["row"] for x in items if x["id"] not in below}):
        x, high = 0, 0
        for it in sorted((i for i in items if i["row"] == row), key=lambda i: (i["size"][0] * (-1 if big_first else 1), i["name"])):
            w, h = it["size"]
            if x and x + w > WRAP and not big_first:
                x, y, high = 0, y + high + GAP, 0
            out[it["id"]] = (x, y)
            wide, high = max(wide, x + w), max(high, h)
            x += w + (ROW_GAP if big_first else GAP)
        y += high + ROW_GAP
    high = {x["id"]: x["size"][1] for x in items}
    last = {}
    for i, over in below.items():  # several under the same screen: one under the other
        on = last.get(over, over)
        x, top = out.get(on, (0, y))
        out[i], last[over] = (x, top + high.get(on, 0) + GAP), i
    return out, wide


def build(plan, page_name=None):
    """Pages are never added or deleted. A file with titles keeps every place."""
    home, steps, x0 = plan["page"], [], 0
    if page_name:
        steps.append({"command": "page.rename", "params": {"id": home, "name": page_name}})
    if not plan["titles"]:
        steps.append({"command": "page.select", "params": {"id": home}})
        move = [x["id"] for x in plan["items"] if x["from"] != home and x["page"] != LEFT]
        if move:
            steps.append({"command": "object.moveToPage", "params": {"ids": move, "page": home}})
        for c in columns(plan):
            if c == LEFT:
                continue
            at, wide = places([x for x in plan["items"] if x["page"] == c], c.endswith(" page"))
            steps.append({"command": "node.create", "params": {"type": "text", "parent": home, "name": c, "characters": c, "x": x0, "y": 0, "props": {
                "fontFamily": "Inter", "fontStyle": "Bold", "fontSize": 220, "fill": "#FFFFFF" if plan["dark"] else "#1E1E1E"}}})
            for i, (x, y) in at.items():
                steps.append({"command": "node.set", "params": {"ids": [i], "x": x0 + x, "y": UNDER_TITLE + y}})
            x0 = max(x0 + COLUMN, x0 + wide + COLUMN_GAP)
    for x in plan["items"] + plan["layers"]:
        if x["name"] != x["was"]:
            steps.append({"command": "object.rename", "params": {"ids": [x["id"]], "name": x["name"]}})
    return steps


def equal(k, x, y):
    if k == "transform" and x and y:
        return all(abs(p - q) < 1e-6 for p, q in zip(x, y))  # rounding when an auto layout is computed again
    if k == "overrides":
        return set(x or []) ^ set(y or []) <= {"name"}
    return x == y


def verify(a, b):
    """Everything that is not a name, a page or the place of a top-level layer must be equal."""
    (da, A), (db, B) = a, b
    bad, count = [], collections.Counter()
    page = lambda N, i: N[i]["type"] == "page"
    for i in sorted(set(A) | set(B)):
        if i not in A:
            title = B[i]["type"] == "text" and B[i]["style"]["font_size"] >= TITLE and page(B, B[i].get("parent"))
            count["title"] += title
            if not page(B, i) and not title:
                bad.append(f"new layer {i} {B[i]['name']}")
            continue
        if i not in B:
            bad.append(f"lost layer {i} {A[i]['name']}")
            continue
        top = not page(A, i) and A[i].get("parent") in A and page(A, A[i]["parent"])
        ok = {"name"} | ({"children"} if page(A, i) else set()) | ({"transform", "parent"} if top else set())
        for k in set(A[i]) | set(B[i]):
            if not equal(k, A[i].get(k), B[i].get(k)):
                if k in ok:
                    count[k] += 1
                else:
                    bad.append(f"{i} {A[i]['name']}: {k} changed")
        if top and not page(B, B[i]["parent"]):
            bad.append(f"{i} {A[i]['name']}: not on a page any more")
    for k in ("styles", "variables"):
        if da.get(k) != db.get(k):
            bad.append(f"{k} changed")
    strip = lambda d: [{k: v for k, v in c.items() if k not in ("page", "x", "y")} for c in d.get("comments", [])]
    if strip(da) != strip(db):
        bad.append("comments changed (more than their page)")
    return bad, count


def check():
    t = lambda s, p, size=12: {"type": "text", "name": s, "characters": s, "width": 9, "height": 9, "parent": p, "style": {"font_size": size}}
    box = lambda name, kids, **k: {"type": "frame", "name": name, "children": kids, "width": 100, "height": 40, **k}
    solid = [{"type": "solid", "color": {"r": 1, "g": 0, "b": 0}}]
    N = {1: {"type": "page", "name": "Page 1", "children": [2, 20, 30, 40]},
         2: box("Mobile - 390", [3, 5, 8], parent=1, interactions=[{"actions": [{"type": "openOverlay", "dest": 40}]}]),
         3: box("Frame 5", [4], parent=2, corners={"radii": [20] * 4}, fills=solid), 4: t("View", 3),
         5: box("Compte", [6, 7], parent=2), 6: t("Nom", 5), 7: t("Mail", 5),
         8: box("Frame 9", [9], parent=2, width=32, height=32),
         9: {"type": "instance", "name": "COCO/Line/Heart", "children": [], "width": 16, "height": 16, "parent": 8, "component": 99},
         20: box("Frame 2", [], parent=1, fills=solid), 30: box("X", [], parent=1, width=10, height=10),
         40: box("Menu compte", [], parent=1)}
    p = scan(N)
    assert {x["id"]: x["page"] for x in p["items"]} == {2: "Home page", 20: IDENTITY, 30: LEFT, 40: COMPONENTS}, p["items"]
    assert {x["id"]: x["name"] for x in p["items"]}[20] == "Color / #FF0000"
    assert {x["id"]: x["name"] for x in p["layers"]} == {3: "Button / View", 5: "Account", 8: "Button / Heart"}, p["layers"]
    s = build(p, "All")
    assert s[0]["params"] == {"id": 1, "name": "All"} and not any(x["command"] in ("page.add", "object.moveToPage") for x in s)
    at = {x["params"]["ids"][0]: x["params"]["x"] for x in s if x["command"] == "node.set"}
    assert at == {20: 0, 40: COLUMN, 2: 2 * COLUMN}, at  # a leftover is not placed
    assert [x["params"]["name"] for x in s if x["command"] == "node.create"] == [IDENTITY, COMPONENTS, "Home page"]
    two = {int(k): v for k, v in json.loads(json.dumps(N)).items()}
    two[60] = box("Mobile - 390 / Recherche", [], parent=1)
    two[1]["children"].append(60)
    w = scan(two)
    it = {x["id"]: x for x in w["items"]}
    assert (it[60]["page"], it[60]["row"], it[60]["name"]) == ("Home page", "under 2", "Search / Mobile"), it[60]
    xy, _ = places([x for x in w["items"] if x["page"] == "Home page"], True)
    assert xy == {2: (0, 0), 60: (0, 40 + GAP)}, xy
    again = {int(k): v for k, v in json.loads(json.dumps(N)).items()}
    again[2]["name"], again[2]["var_modes"] = "Search / Mobile", {"c": "m"}
    again[50] = {**t("LOGO LEGACY", 1, 220), "transform": [1, 0, 0, 1, 0, 0]}
    again[1]["children"].append(50)
    q = scan(again)
    assert q["titles"] and all(x["keep"] and x["page"] == "LOGO LEGACY" for x in q["items"]), q["items"]
    assert not any(x["command"] in ("node.set", "node.create", "object.moveToPage") for x in build(q))
    again[40]["name"] = "Menu of mine"
    assert [x["name"] for x in scan(again)["items"] if x["id"] == 40] == ["Menu of mine"]
    p["items"][1]["from"] = 7
    assert any(x["command"] == "object.moveToPage" for x in build(p))
    assert generic("13b3b982-440b-474a-b8c8-eb822b852afb 1") and generic("image 7") and not generic("Frame of a photo")
    B = json.loads(json.dumps(N))
    B = {int(k): v for k, v in B.items()}
    B[3]["name"] = "Z"
    assert verify(({}, N), ({}, B))[0] == []
    B[3]["width"] = 7
    assert verify(({}, N), ({}, B))[0] == ["3 Frame 5: width changed"]
    assert equal("transform", [1, 69.70184], [1, 69.70184 + 1e-13]) and not equal("transform", [1, 2], [1, 2.1])
    assert equal("overrides", ["name", "size"], ["size"]) and not equal("overrides", ["size"], [])
    assert not generic("Image") and generic("image 1")
    xy, wide = places([{"id": 1, "row": "a", "size": [10, 10], "name": "b"}, {"id": 2, "row": "a", "size": [20, 10], "name": "a"}])
    assert xy == {1: (0, 0), 2: (10 + GAP, 0)} and wide == 30 + GAP
    plan = {"items": [{"id": 1, "was": "A", "name": "B", "page": IDENTITY, "row": "1", "keep": False}], "layers": [], "by_hand": [{"id": 2, "was": "F", "in": "A"}]}
    change(plan, "1@LOGO LEGACY"), change(plan, "1="), change(plan, "2=Row")
    assert plan["items"][0]["page"] == LEGACY and plan["items"][0]["name"] == "A" and plan["layers"][0]["name"] == "Row"
    N[8]["width"] = N[8]["height"] = 32
    N[9]["children"], N[10] = [10], {"type": "vector", "name": "Vector", "width": 9, "height": 9, "parent": 9}
    assert Reader(N).icon(9) and not Reader(N).icon(8)
    print("ok")


def main(a):
    if a == ["--check"]:
        check()
    elif a[:1] == ["scan"] and len(a) in (2, 3):
        plan = scan(load(a[1])[1])
        show(plan)
        if len(a) == 3:
            json.dump(plan, open(a[2], "w"), ensure_ascii=False, indent=1)
    elif a[:1] == ["build"] and len(a) in (3, 4):
        steps = build(json.load(open(a[1])), *a[3:])
        json.dump(steps, open(a[2], "w"), ensure_ascii=False)
        print(len(steps), "commands")
    elif a[:1] == ["set"] and len(a) > 2:
        plan = json.load(open(a[1]))
        for x in a[2:]:
            change(plan, x)
        json.dump(plan, open(a[1], "w"), ensure_ascii=False, indent=1)
        show(plan)
    elif a[:1] == ["verify"] and len(a) == 3:
        bad, count = verify(load(a[1]), load(a[2]))
        print("changed as planned:", dict(count))
        print("\n".join(bad) or "nothing else changed")
        sys.exit(bool(bad))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
