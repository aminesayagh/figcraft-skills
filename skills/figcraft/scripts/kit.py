#!/usr/bin/env python3
"""A small drawing kit for change files (see change.py): it works on any design file.

    from kit import Kit, frame, text, inst, icon, rect
    def go(call):
        k = Kit(call)                                  # reads the file's variables and components, by name
        card = k.vary("Card", "kind=full", kind="short")   # a new variant, made from an existing one, placed in its set
        call("edit.delete", {"ids": [k.find(card, "Button")]})
        k.tidy("Card")                                 # the set's variants in rows, no overlap, no empty space
        k.make_room(id, old_w, old_h)                  # a top-level frame grew: the frames on its right, and below it, move

Drawing: k.draw(frame("Row", text("Hi", size="text/body", fill="color/ink"), gap="space/s", pad="space/m"), parent=id).
A space, a color, a corner or a text size given as a string is the name of a variable: the value stays linked to it.
A color may also be "#rrggbb" (not linked) and a space a number (not linked).
A text size is always a variable's name: a number, or no size, stops the change. The font family is linked by itself
to the file's font family variable (a text variable with the scope FONT_FAMILY). Only a text that isn't part of the
product (an invented website, a label of a temporary comparison) may say outside=True and take a number.
A frame that only groups components or screens is drawn with frame(), which has no fill: the page is its background.
A shadow or a blur is an effect style of the file: frame("Card", effect="shadow/card").
The try of change.py lists every value typed by hand, and apply refuses it (typed.py).
A name that doesn't exist stops the change with the close names.
`python3 kit.py --check` draws on two invented files without the window.
"""
import difflib, os, sys

COLORS = {"fill", "stroke"}  # take {"$var": id} in node.set
NUMBERS = {"gap", "crossGap", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "cornerRadius",
           "fontSize", "fontWeight", "lineHeight", "strokeWeight", "width", "height"}  # set to the value, then linked with variable.bind
SHAPES = {"VECTOR", "BOOLEAN_OPERATION", "ELLIPSE", "RECTANGLE", "POLYGON", "STAR", "LINE"}


class Missing(LookupError):
    pass


def pick(kind, name, names):
    close = difflib.get_close_matches(str(name), [str(n) for n in names], n=5, cutoff=0.5)
    raise Missing(f'no {kind} named "{name}". Close names: {", ".join(close) or "none"}')


def parse(variant):
    """'state=on, size=s' -> {'state': 'on', 'size': 's'}"""
    return dict(p.split("=", 1) for p in (x.strip() for x in variant.split(",")) if "=" in p)


def fmt(props):
    return ", ".join(f"{k}={v}" for k, v in props.items())


# ---- what to draw: plain dicts, drawn by Kit.draw

def frame(name, *kids, dir="horizontal", gap=None, pad=None, r=None, w=None, h=None, **props):
    """A frame, with auto layout unless dir=None, and no fill unless one is given. pad is one value or [top, right, bottom, left].
    Without w or h, it hugs its content."""
    p = {"fill": None, **props}
    if dir:
        p.setdefault("layout", dir)
    if gap is not None:
        p["gap"] = gap
    if pad is not None:
        pad = pad if isinstance(pad, (list, tuple)) else [pad] * 4
        p.update(zip(("paddingTop", "paddingRight", "paddingBottom", "paddingLeft"), pad))
    if r is not None:
        p["cornerRadius"] = r
    for size, key, sizing in ((w, "width", "sizingH"), (h, "height", "sizingV")):
        if size is not None:
            p[key] = size
            p.setdefault(sizing, "fixed")
        elif dir:
            p.setdefault(sizing, "hug")
    return {"type": "frame", "name": name, "props": p, "kids": [k for k in kids if k]}


def text(s, size=None, name=None, prop=None, outside=False, **props):
    """A text. size: the name of a text size variable. prop: in a component, a text property of this name.
    outside=True: not part of the product, so its size may be a number."""
    p = dict(props)
    if size is not None:
        p["fontSize"] = size
    if "width" in p:
        p.setdefault("textAutoResize", "height")
    return {"type": "text", "name": name or prop or s, "text": s, "props": p, "kids": [], "prop": prop, "outside": outside}


def rect(name, **props):
    return {"type": "rectangle", "name": name, "props": props, "kids": []}


def inst(component, values=None, name=None, swap=None, inner=None, **props):
    """An instance of a component or a set. values: its properties (variants, texts, booleans).
    swap: {layer name: component name}, done after the values (a variant change puts the main's icon back).
    inner: {layer name: props} for layers inside it."""
    return {"type": "instance", "component": component, "values": values or {}, "swap": swap or {},
            "inner": inner or {}, "name": name, "props": props, "kids": []}


def icon(component, color=None, size=None, **props):
    """An instance of an icon component; color (a variable's name) goes on its strokes, or on its fills when it has none."""
    return {**inst(component, **props), "color": color, "size": size}


class Kit:
    def __init__(self, call):
        self.call = call
        listed = call("variable.list", {})
        default = {c["id"]: c["modes"][0]["id"] for c in listed["collections"]}
        self.vars = {}
        for v in listed["variables"]:
            self.vars.setdefault(v["name"], {**v, "value": v["values"][default[v["collection"]]].get("value")})
        fonts = [n for n, v in self.vars.items() if "FONT_FAMILY" in (v.get("scopes") or [])]
        self.family = fonts[0] if len(fonts) == 1 else None  # several: the text says which one
        self.comps, self.sets = {}, {}
        for c in call("component.list", {}):
            if c["type"] == "COMPONENT_SET":
                self.sets.setdefault(c["name"], c["id"])
            elif "=" not in c["name"]:
                self.comps.setdefault(c["name"], c["id"])

    # ---- reading, by name

    def var(self, name):
        return self.vars.get(name) or pick("variable", name, self.vars)

    def component(self, name):
        """The id of a component or of a set."""
        if isinstance(name, int):
            return name
        return self.comps.get(name) or self.sets.get(name) or pick("component", name, [*self.comps, *self.sets])

    def set(self, name):
        return name if isinstance(name, int) else self.sets.get(name) or pick("component set", name, self.sets)

    def get(self, id):
        return self.call("node.get", {"id": id})

    def variants(self, set):
        """{variant name: id} of a set."""
        return {k["name"]: k["id"] for k in self.get(self.set(set)).get("children", [])}

    def variant(self, set, which):
        """A variant by its properties: "state=on, size=s" or {"state": "on", "size": "s"}, in any order."""
        want = parse(which) if isinstance(which, str) else dict(which)
        vs = self.variants(set)
        for n, i in vs.items():
            if parse(n) == want:
                return i
        pick(f"variant in {set}", fmt(want), vs)

    def find(self, root, *names):
        """The layer named names[-1], inside names[-2]... inside root (an id, or a component or set name)."""
        node = self.get(root if isinstance(root, int) else self.component(root))
        for name in names:
            seen = self.under(node["id"])
            found = [n for n in seen if n["name"] == name]
            if not found:
                pick(f'layer in "{node["name"]}"', name, {n["name"] for n in seen})
            if len(found) > 1:
                raise Missing(f'{len(found)} layers named "{name}" in "{node["name"]}": give the layer around it too, find(root, "Parent", "{name}")')
            node = found[0]
        return node["id"]

    def under(self, id):
        """Every layer inside a layer, at any depth: [{id, name, type, strokes}]."""
        return [self.call("node.get", {"id": i, "fields": ["name", "type", "strokes"]})
                for i in self.call("node.find", {"root": id, "limit": 10000})["ids"]]

    # ---- drawing

    def resolve(self, props, outside=False):
        """Props ready for node.set, and the links to make: {field: variable id}."""
        p, links = {}, {}
        if not outside and not isinstance(props.get("fontSize", ""), str):
            sizes = [f"{n} {v['value']:g}" for n, v in self.vars.items() if "FONT_SIZE" in (v.get("scopes") or [])]
            raise Missing(f"text size {props['fontSize']:g} is typed by hand: give a variable's name ({', '.join(sizes) or 'none has the scope FONT_SIZE'}). "
                          "No variable fits: ask the user before adding one")
        for k, v in props.items():
            if isinstance(v, str) and k in COLORS and not v.startswith("#") and v != "none":
                p[k] = {"$var": self.var(v)["id"]}
            elif isinstance(v, str) and (k in NUMBERS or k == "fontFamily" and not outside):
                var = self.var(v)
                p[k], links[k] = var["value"], var["id"]
            else:
                p[k] = v
        return p, links

    def link(self, id, links):
        for field, var in links.items():
            self.call("variable.bind", {"ids": [id], "field": field, "variable": var})

    def draw(self, node, parent=None, x=0, y=0, index=None, _texts=None):
        """Draw a node made with frame, text, rect, inst or icon. Returns the new layer's id."""
        at = {"parent": parent} if parent else {"x": x, "y": y}
        if index is not None:
            at["index"] = index
        if node["type"] == "text" and not node["outside"]:
            if "fontSize" not in node["props"]:
                raise Missing(f'the text "{node["text"]}" has no size: give a variable\'s name')
            if self.family:
                node = {**node, "props": {"fontFamily": self.family, **node["props"]}}
        props, links = self.resolve(node["props"], node.get("outside", False))
        style = props.pop("effect", None)  # an effect style, by its name
        later = {k: props.pop(k) for k in ("sizingH", "sizingV") if props.get(k) not in (None, "fixed")}  # hug and fill: once the children exist
        if node["type"] == "instance":
            i = self.call("instance.create", {"component": self.component(node["component"]), **at})["id"]
            if node["values"]:
                self.call("instance.setProperties", {"ids": [i], "properties": node["values"]})
            for layer, comp in node["swap"].items():
                self.call("instance.swap", {"ids": [self.find(i, layer)], "component": self.component(comp)})
            for layer, p in node["inner"].items():
                q, l = self.resolve(p)
                j = self.find(i, layer)
                self.call("node.set", {"ids": [j], "props": q})
                self.link(j, l)
            if node.get("color"):
                for n in self.under(i):
                    if n["type"] in SHAPES:
                        q, _ = self.resolve({"stroke" if n.get("strokes") else "fill": node["color"]})
                        self.call("node.set", {"ids": [n["id"]], "props": q})
            if node.get("size"):
                self.call("transform.scale", {"ids": [i], "factor": node["size"] / self.get(i)["width"]})
            if node["name"]:
                props["name"] = node["name"]
            if props:
                self.call("node.set", {"ids": [i], "props": props})
        else:
            q = {"type": node["type"], "name": node["name"], "select": False, **at, "props": props}
            if node["type"] == "text":
                q["text"] = node["text"]
            else:
                q["width"], q["height"] = props.pop("width", 10), props.pop("height", 10)
            i = self.call("node.create", q)["id"]
            for kid in node["kids"]:
                self.draw(kid, i, _texts=_texts)
        if later:
            self.call("node.set", {"ids": [i], "props": later})
        if style:
            self.call("style.apply", {"ids": [i], "style": style})
        self.link(i, links)
        if node.get("prop") and _texts is not None:
            _texts.append((i, node["prop"]))
        return i

    def make_component(self, name, node, x=0, y=0):
        """Draw node as a component named name. Texts drawn with prop= become its text properties."""
        texts = []
        i = self.call("component.create", {"ids": [self.draw(node, x=x, y=y, _texts=texts)]})["id"]
        self.call("node.set", {"ids": [i], "props": {"name": name}})
        self.text_props(i, texts)
        self.comps[name] = i
        return i

    def make_set(self, name, rows, x=0, y=0):
        """A component set: rows is {"state=a": node, ...} for one row, or a list of such dicts, one per row."""
        texts, ids = [], []
        for row in [rows] if isinstance(rows, dict) else rows:
            left, bottom = x, y
            for variant, node in row.items():  # side by side, rows one under the other: tidy then packs them
                i = self.call("component.create", {"ids": [self.draw(node, x=left, y=y, _texts=texts)]})["id"]
                self.call("node.set", {"ids": [i], "props": {"name": variant}})
                ids.append(i)
                b = self.get(i)
                left, bottom = left + b["width"] + 20, max(bottom, y + b["height"] + 20)
            y = bottom
        s = self.call("component.combineVariants", {"ids": ids})["id"]
        self.call("node.set", {"ids": [s], "props": {"name": name, "clip": False}})  # a set clips by default
        self.text_props(s, texts)
        self.sets[name] = s
        self.tidy(s)
        return s

    def text_props(self, comp, texts):
        names = {}
        for layer, prop in texts:
            if prop not in names:
                names[prop] = self.call("component.addProperty", {"id": comp, "name": prop, "type": "text", "layer": layer})["name"]
            else:
                self.call("component.bindProperty", {"layer": layer, "property": names[prop], "field": "characters"})

    # ---- variations

    def vary(self, set, source, existing=None, **values):
        """Add a variant to a set, made from the variant `source`, with some property values changed.
        A property the set doesn't have yet needs existing={property: the value the other variants take}.
        The new variant goes right after its source; call tidy(set) after changing it."""
        s, src = self.set(set), self.variant(set, source)
        props = {}
        for n in self.variants(s):
            props.update(parse(n))
        new = [k for k in values if k not in props]
        lacking = [k for k in new if k not in (existing or {})]
        if lacking:
            raise Missing(f"{set} has no property {', '.join(lacking)}: give existing={{{', '.join(repr(k) + ': ...' for k in lacking)}}}, "
                          f"the value the variants already there take. Its properties: {', '.join(props)}")
        if new:  # addVariant refuses a property the set doesn't have: every variant gets it first
            for n, i in self.variants(s).items():
                self.call("node.set", {"ids": [i], "props": {"name": fmt({**parse(n), **{k: existing[k] for k in new}})}})
        want = {**parse(self.get(src)["name"]), **values}
        if any(parse(n) == want for n in self.variants(s)):
            raise ValueError(f"{set} already has the variant {fmt(want)}")
        k, v = next(iter(values.items()))
        i = self.call("component.addVariant", {"id": src, "property": k, "value": v})["id"]
        self.call("node.set", {"ids": [i], "props": {"name": fmt(want)}})
        b = self.get(src)
        self.call("node.set", {"ids": [i], "props": {"x": b["x"] + b["width"] + 1, "y": b["y"]}})  # in its source's row, right after it
        self.tidy(s)
        return i

    def make_room(self, id, old_width, old_height=None):
        """After the top-level frame ID grew from OLD_WIDTH (and OLD_HEIGHT): every top-level frame of its page that started
        at or after its old right edge moves right by the growth in width; then every frame of its column (sharing its x span)
        that started at or after its old bottom edge moves down by the growth in height. Nothing is covered; order, gaps
        and columns stay. Returns the ids moved.
        b = k.get(card); ...the change that makes card bigger...; k.make_room(card, b["width"], b["height"])"""
        for page in self.call("page.list", {}):
            tops = self.get(page["id"]).get("children", [])
            me = next((n for n in tops if n["id"] == id), None)
            if me:
                break
        else:
            raise Missing(f"{id} is not a top-level frame")
        others = [dict(n) for n in tops if n["id"] != id]
        moved = []
        grow, edge = me["width"] - old_width, me["x"] + old_width
        for n in others if grow > 0 else []:
            if n["x"] >= edge - 1:
                n["x"] += grow
                moved.append(n)
        grow = me["height"] - old_height if old_height is not None else 0
        edge = me["y"] + (old_height or 0)
        for n in others if grow > 0 else []:
            if n["y"] >= edge - 1 and n["x"] < me["x"] + me["width"] and me["x"] < n["x"] + n["width"]:
                n["y"] += grow
                moved.append(n)
        for n in {n["id"]: n for n in moved}.values():
            self.call("node.set", {"ids": [n["id"]], "props": {"x": n["x"], "y": n["y"]}})
        return sorted({n["id"] for n in moved})

    def tidy(self, set, gap=20):
        """Place the variants of a set in their rows, gap apart and gap from the edge, and fit the set around them."""
        s = self.set(set)
        kids = sorted(self.get(s).get("children", []), key=lambda k: (k["y"], k["x"]))
        rows = []
        for k in kids:  # a variant that starts above the bottom of the current row is in that row
            if rows and k["y"] < max(r["y"] + r["height"] for r in rows[-1]):
                rows[-1].append(k)
            else:
                rows.append([k])
        y = width = gap
        for row in rows:
            x = gap
            for k in sorted(row, key=lambda k: k["x"]):
                if (k["x"], k["y"]) != (x, y):
                    self.call("node.set", {"ids": [k["id"]], "props": {"x": x, "y": y}})
                x += k["width"] + gap
            width = max(width, x)
            y += max(k["height"] for k in row) + gap
        self.call("node.set", {"ids": [s], "props": {"width": width, "height": y}})  # position first, then size


# ---- self-check: two invented files, no window

def check():
    import io, tempfile
    from contextlib import redirect_stdout
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from change import Headless, run

    # two invented design systems: different collections, names, values and components
    FILES = {
        "one": {"collection": "Theme", "colors": {"color/surface": "#fafafa", "color/ink": "#202020", "color/accent": "#3366ff"},
                "numbers": {"space/s": 6, "space/m": 14, "radius/m": 10, "text/body": 15},
                "set": "Card", "button": "Button", "icon": "Glyph / star", "prop": "kind", "values": ["full", "plain", "wide"]},
        "two": {"collection": "Brand", "colors": {"bg": "#101418", "fg": "#f0e8d8", "hot": "#e0552b"},
                "numbers": {"pad": 9, "gutter": 5, "round": 3, "font/m": 13},
                "set": "Tile", "button": "Action", "icon": "Mark", "prop": "tone", "values": ["calm", "loud", "mute"]},
    }
    with tempfile.TemporaryDirectory() as t:
        for key, d in FILES.items():
            file = f"{t}/{key}.figcraft"
            s = Headless(t)

            def call(command, params=None):
                r = s.call(command, params or {})
                assert r["ok"], f"{command} {params} -> {r['error']}"
                return r["result"]

            call("variable.createCollection", {"name": d["collection"]})
            for n, v in d["colors"].items():
                call("variable.create", {"collection": d["collection"], "name": n, "type": "color", "value": v})
            for n, v in d["numbers"].items():
                call("variable.create", {"collection": d["collection"], "name": n, "type": "number", "value": v})
            call("variable.create", {"collection": d["collection"], "name": "face", "type": "string", "value": "Inter"})
            call("variable.update", {"variable": "face", "scopes": ["FONT_FAMILY"]})
            (c1, c2, c3), (n1, n2, n3, n4) = d["colors"], d["numbers"]
            glyph = call("node.create", {"type": "vector", "name": "Shape", "path": "M0 0 L12 12 M12 0 L0 12", "x": 0, "y": -200,
                                         "props": {"stroke": "#000000", "strokeWeight": 2}})["id"]
            call("node.set", {"ids": [call("component.create", {"ids": [glyph]})["id"]], "props": {"name": d["icon"]}})

            k = Kit(call)  # it reads what is in the file
            assert d["icon"] in k.comps and set(d["colors"]) <= set(k.vars)
            k.make_component(d["button"], frame("Body", text("Go", size=n4, fill=c1, prop="label"), pad=n1, r=n3, fill=c3), x=0, y=-100)

            def card(word, icon_color):
                return frame(d["set"], icon(d["icon"], color=icon_color, size=24),
                             frame("Words", text(word, size=n4, fill=c2, prop="title"), dir="vertical", gap=n1),
                             inst(d["button"], {"label": word}),
                             gap=n2, pad=[n2, n1, n2, n1], r=n3, fill=c1, stroke=c2, crossAlign="center")

            v1, v2, v3 = d["values"]
            S = k.make_set(d["set"], {f"{d['prop']}={v1}": card("First", c3), f"{d['prop']}={v2}": card("Second, longer", c2)})
            # a third variant, from an existing one: it is placed in the set without overlap or empty space
            k.vary(d["set"], f"{d['prop']}={v1}", **{d["prop"]: v3})

            def linked(node, field, var):
                assert node.get("boundVariables", {}).get(field) == k.var(var)["id"], f'{node["name"]}.{field} is not linked to {var}: {node.get("boundVariables")}'

            def packed(set_id, n):
                g = k.get(set_id)
                vs = g["children"]
                assert len(vs) == n, [v["name"] for v in vs]
                for a in vs:
                    for b in vs:
                        assert a is b or a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"] \
                            or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"], f'{a["name"]} overlaps {b["name"]}'
                right, bottom = max(v["x"] + v["width"] for v in vs), max(v["y"] + v["height"] for v in vs)
                assert (g["width"], g["height"]) == (right + 20, bottom + 20), f'empty space in {g["name"]}: {g["width"]}x{g["height"]}, content ends at {right}x{bottom}'
                xs = sorted(vs, key=lambda v: v["x"])
                assert xs[0]["x"] == 20 and all(b["x"] == a["x"] + a["width"] + 20 for a, b in zip(xs, xs[1:])), "gaps between variants"
                return vs

            vs = packed(S, 3)
            assert sorted(parse(v["name"])[d["prop"]] for v in vs) == sorted(d["values"])
            body = k.get(k.variant(S, {d["prop"]: v3}))
            for field, var in (("fill", c1), ("stroke", c2), ("gap", n2), ("paddingTop", n2), ("paddingLeft", n1), ("cornerRadius", n3)):
                linked(body, field, var)
            title = k.get(k.find(body["id"], "Words", "title"))
            linked(title, "fontSize", n4)
            linked(title, "fill", c2)
            linked(title, "fontFamily", "face")
            # a text size typed by hand, or none, stops the change, unless the text isn't part of the product
            for bad in (text("Hi", size=20), text("Hi")):
                try:
                    k.draw(bad)
                    raise AssertionError("a text without a size variable was drawn")
                except Missing as e:
                    assert "variable" in str(e), e
            call("edit.delete", {"ids": [k.draw(text("Hi", size=20, outside=True))]})
            shape = k.get(k.find(body["id"], d["icon"], "Shape"))
            linked(shape, "stroke", c3)
            linked(k.get(k.find(d["button"], "label")), "fontSize", n4)

            # an unknown name stops with the close names
            for f, a, close in ((k.var, (c1[:-1] + "x",), c1), (k.set, (d["set"] + "s",), d["set"]),
                                (k.find, (body["id"], d["button"][:-1]), d["button"])):
                try:
                    f(*a)
                    raise AssertionError(f"{a} found")
                except Missing as e:
                    assert close in str(e) and "Close names" in str(e), e
            assert s.tool("save_file", {"path": file})["ok"]
            s.close()

            # "Add a variation of this card, without that button": a change file of fewer than 10 lines
            change = f"{t}/{key}-change.py"
            lines = ["from kit import Kit",
                     "def go(call):",
                     "    k = Kit(call)",
                     f"    card = k.vary({d['set']!r}, {d['prop'] + '=' + v2!r}, button='no', existing={{'button': 'yes'}})",
                     f"    call('edit.delete', {{'ids': [k.find(card, {d['button']!r})]}})",
                     f"    k.tidy({d['set']!r})"]
            assert len(lines) < 10
            open(change, "w").write("\n".join(lines) + "\n")
            s = Headless(t)
            assert s.tool("open_file", {"path": file})["ok"]
            with redirect_stdout(io.StringIO()):
                done, err = run(change, s.call)
            assert err is None, err
            k = Kit(call)
            vs = packed(k.set(d["set"]), 4)
            assert all(parse(v["name"]).get("button") in ("yes", "no") for v in vs), [v["name"] for v in vs]
            new = k.variant(d["set"], {d["prop"]: v2, "button": "no"})
            old = k.variant(d["set"], {d["prop"]: v2, "button": "yes"})
            k.find(old, d["button"])
            try:
                k.find(new, d["button"])
                raise AssertionError("the button is still there")
            except Missing:
                pass
            linked(k.get(new), "fill", c1)
            s.close()
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    else:
        sys.exit(__doc__)
