#!/usr/bin/env python3
"""Pack parts of a saved .figcraft file for a developer, in one zip. Never writes FILE, sends nothing.

  handoff.py FILE OUT.zip [--rules rules.md] [--prefix app] "Screen name or id" ...
  handoff.py --check
"""
import collections, contextlib, io, json, os, re, subprocess, sys, tempfile, zipfile
from PIL import Image, ImageOps
import tokens_css

BOXES = ("frame", "component", "instance", "componentSet")
QUALITY = 90  # WebP
WEIGHTS = {"thin": 100, "hairline": 100, "extralight": 200, "ultralight": 200, "light": 300, "regular": 400, "normal": 400, "book": 400,
           "medium": 500, "semibold": 600, "demibold": 600, "bold": 700, "extrabold": 800, "ultrabold": 800, "black": 900, "heavy": 900}
KINDS = ((b"\x89PNG", "png"), (b"\xff\xd8", "jpg"), (b"GIF8", "gif"), (b"RIFF", "webp"), (b"<svg", "svg"))


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "unnamed"


def hexa(c):
    a = c.get("a", 1)
    return "#" + "".join("%02X" % round(c[k] * 255) for k in "rgb") + ("" if a > .995 else "%02X" % round(a * 255))


def color(c):
    return {"hex": hexa(c), "oklch": tokens_css.oklch(c)}  # both (user, 2026-11-30)


def webp(data):
    """(bytes, extension). SVG stays SVG. Too big for WebP, or unreadable: the original."""
    ext = extension(data)
    if ext in ("svg", "webp"):
        return data, ext
    try:
        im = Image.open(io.BytesIO(data))
        out, icc = io.BytesIO(), im.info.get("icc_profile") or b""
        if getattr(im, "is_animated", False):
            im.save(out, "WEBP", save_all=True, quality=QUALITY)
        else:
            im = ImageOps.exif_transpose(im)
            alpha = "A" in im.mode or "transparency" in im.info
            im = im if im.mode in ("RGB", "RGBA") else im.convert("RGBA" if alpha else "RGB")
            im.save(out, "WEBP", quality=QUALITY, method=6, icc_profile=icc)
        return out.getvalue(), "webp"
    except (OSError, ValueError):
        return data, ext


def fonts(found):
    out = []
    for fam in sorted({f for f, _ in found}):
        styles = []
        for (f, s), sizes in sorted(found.items()):
            if f == fam:
                w = re.sub(r"[^a-z]|italic|oblique", "", s.lower()) or "regular"
                styles.append({"style": s, "weight": WEIGHTS.get(w), "italic": bool(re.search("italic|oblique", s, re.I)), "sizes": sorted(sizes)})
        out.append({"family": fam, "css": f"--font-{slug(fam)}", "styles": styles})
    return out


def plain(s):
    return re.sub(r"[^a-z]", "", s.lower())


def pick(rows, style):
    """The file of a style among (file, styles, variable) rows: the exact style, else a variable font (its italic for an italic)."""
    want, italic = plain(style), bool(re.search("italic|oblique", style, re.I))
    # its own style name first: fontconfig gives Inter-Black.otf the styles "Black,Regular"
    for names in (lambda st: st.split(",")[:1], lambda st: st.split(",")):
        for f, styles, var in rows:
            if not var and want in [plain(x) for x in names(styles)]:
                return f
    for f, styles, var in rows:
        if var and bool(re.search("italic|oblique", styles + os.path.basename(f), re.I)) == italic:
            return f
    return None


def installed(family):
    r = subprocess.run(["fc-list", "--format", "%{file}\t%{style}\t%{variable}\t%{family}\n"], capture_output=True, text=True).stdout
    rows = [x.split("\t") for x in r.splitlines() if x.count("\t") == 3]
    return sorted((f, st, v == "True") for f, st, v, fam in rows if family.lower() in [x.strip().lower() for x in fam.split(",")])


def tokens(doc):
    """(tokens, skipped): one entry per variable, one value per mode. Names are the ones of the file."""
    out, skipped = [], []
    cols = {c["id"]: c for c in doc["variables"]["collections"]}
    for v in doc["variables"]["variables"]:
        c, vals = cols[v["collection"]], {}
        for m in c["modes"]:
            x = v["values"].get(m["id"]) or {}
            if x.get("type") == "color":
                vals[m["name"]] = color(x["value"])
            elif x.get("type") in ("number", "string", "boolean"):
                vals[m["name"]] = x["value"]
            else:  # an alias or a calculation: said in the report, never guessed
                skipped.append(f"{v['name']} ({m['name']}): {x.get('type', 'no value')}")
        out.append({"name": v["name"], "type": v.get("resolvedType"), "collection": c["name"],
                    "values": vals, "description": v.get("description", "")})
    for st in doc.get("styles") or []:  # color styles are colors of the design too
        if st.get("type") == "paint":
            ps = [p for p in st["paints"] if p.get("visible", True)]
            if len(ps) == 1 and ps[0]["type"] == "solid":
                c = dict(ps[0]["color"])
                c["a"] = c.get("a", 1) * ps[0].get("opacity", 1)
                out.append({"name": "style/" + st["name"], "type": "color", "collection": "Styles",
                            "values": {"Default": color(c)}, "description": st.get("description", "")})
            else:
                skipped.append(f"style {st['name']}: not one plain color")
    return out, skipped


def saved_nodes(doc):
    """The nodes of document.json. A layer inside an instance is saved as a mirror: only `source`, its main's
    layer, and what it changes. The main's keys are merged under its own, as in figcraft's check.py."""
    nodes = doc["nodes"]

    def full(n):
        if "source" in n and str(n["source"]) in nodes:
            n = {**full(nodes[str(n["source"])]), **n}
        return {**n, **n["kind"]} if isinstance(n.get("kind"), dict) else n  # kind: {type: instance, component}
    return {k: full(n) for k, n in nodes.items()}


def walk(nodes, i):
    n = nodes[str(i)]
    if n.get("visible") is False:
        return
    yield n
    for c in n.get("children", []):
        yield from walk(nodes, c)


def find(nodes, part):
    hits = [part] if part in nodes else [i for i, n in nodes.items() if n["name"] == part]
    if len(hits) != 1:
        sys.exit(f"{len(hits)} layers are named {part!r}: give an id. {', '.join(hits[:12])}")
    return nodes[hits[0]]


def gather(nodes, roots):
    """What the parts use: images, exported layers, fonts, grids, links, components."""
    g = {k: {} for k in ("images", "assets", "fonts", "components")}
    g["grids"], g["links"] = [], []
    for r in roots:
        for n in walk(nodes, r["id"]):
            for p in n.get("fills") or []:
                if p.get("type") == "image" and p.get("visible", True):
                    g["images"].setdefault(p["image"], set()).add(f"{r['name']}: {n['name']}")
            if n.get("exports"):
                g["assets"].setdefault(n.get("component") or n.get("source") or n["id"], n)  # an icon once, not once per copy
            if n["type"] == "text":
                s = n["style"]
                g["fonts"].setdefault((s["font_family"], s["font_style"]), set()).add(s["font_size"])
            for x in n.get("grids") or []:
                keep = {k: x[k] for k in ("kind", "count", "size", "gutter", "offset", "align", "visible") if k in x}
                g["grids"].append({"screen": r["name"], "layer": n["name"], "layer width": n["width"], **keep})
            for it in n.get("interactions") or []:
                for a in it.get("actions", []):
                    d = a.get("dest")
                    to = nodes[str(d)]["name"] if str(d) in nodes else f"MISSING ({d})" if d is not None else None
                    g["links"].append({"screen": r["name"], "from": n["name"], "on": it["trigger"]["type"], "does": a["type"], "to": to})
            c = nodes.get(str(n.get("component")))
            if n["type"] == "component":
                c = n
            if c:
                top = nodes.get(str(c.get("parent")))
                top = top if top and top["type"] == "componentSet" else c
                g["components"][top["id"]] = {
                    "name": top["name"], "description": top.get("description", ""), "properties": top.get("props") or {},
                    "variants": [{"name": k["name"], "width": k["width"], "height": k["height"]} for k in
                                 (nodes[str(x)] for x in top.get("children", []))] if top["type"] == "componentSet" else []}
    return g


def extension(data):
    return next((e for sig, e in KINDS if data.lstrip()[:8].startswith(sig)), "bin")


def export(path, i, out, *more):
    r = subprocess.run(["figcraft-cli", "export", path, "--node", str(i), "-o", out, *more], capture_output=True, text=True)
    return os.path.exists(out), r.stderr.strip()


def main(path, out, parts, rules, prefix=tokens_css.PREFIX):
    if os.path.exists(out):
        sys.exit(f"{out} exists: give another name")
    src = zipfile.ZipFile(path)
    doc = json.loads(src.read("document.json"))
    nodes, warn = saved_nodes(doc), []
    roots = [find(nodes, p) for p in parts]
    g = gather(nodes, roots)
    toks, skipped = tokens(doc)
    warn += [f"Not in tokens.json: {s}" for s in skipped]
    warn += [f"Not in tokens.css: {s}" for s in tokens_css.design(doc, prefix)[1]]
    styles = sum(t["collection"] == "Styles" for t in toks)
    warn += [f"Color styles in tokens.json only, not in tokens.css: {styles}"] if styles else []
    warn += [f"Link to a missing frame: {l['screen']}, {l['from']}" for l in g["links"] if str(l["to"]).startswith("MISSING")]
    cols = {c["name"]: [m["name"] for m in c["modes"]] for c in doc["variables"]["collections"]}
    cols.update({"Styles": ["Default"]} if any(t["collection"] == "Styles" for t in toks) else {})
    fam = fonts(g["fonts"])
    warn += [f"Font weight to read by hand: {f['family']} {s['style']}" for f in fam for s in f["styles"] if s["weight"] is None]
    js = lambda x: json.dumps(x, indent=2, ensure_ascii=False)
    media, files = {}, {
        "tokens/tokens.json": js({"modes": cols, "tokens": toks}), "tokens/tokens.css": tokens_css.css(doc, prefix, os.path.basename(path)),
        "tokens/fonts.css": ":root {\n" + "".join(f"  {f['css']}: \"{f['family']}\";\n" for f in fam) + "}\n",
        "tokens/components.json": js(list(g["components"].values())), "grid.json": js(g["grids"]), "links.json": js(g["links"]),}
    for f in fam:
        rows = installed(f["family"])
        for st in f["styles"]:
            file = pick(rows, st["style"])
            st["file"] = f"fonts/{os.path.basename(file)}" if file else None
            if file:
                files[st["file"]] = open(file, "rb").read()
            else:
                warn.append(f"Font file not on this machine: {f['family']} {st['style']}")
    files["fonts.json"] = js(fam)
    for h, where in g["images"].items():
        try:
            data = src.read(f"images/{h}")
        except KeyError:
            warn.append(f"Image not in the file: {h[:8]} ({sorted(where)[0]})")
            continue
        data, ext = webp(data)
        name = f"media/images/{slug(sorted(where)[0].split(': ')[-1])}-{h[:8]}.{ext}"
        if ext not in ("webp", "svg"):
            warn.append(f"Not converted to WebP: {name}")
        files[name], media[name] = data, sorted(where)
    with tempfile.TemporaryDirectory() as d:
        seen = collections.Counter()
        def take(i, name, ext, *more):
            seen[name] += 1
            full = f"{name}{'' if seen[name] == 1 else '-%d' % seen[name]}"
            tmp = os.path.join(d, full.replace("/", "_") + "." + ext)
            ok, err = export(path, i, tmp, *more)
            if not ok:
                warn.append(f"Not exported: {full} (layer {i}) {err[:120]}")
                return
            data = open(tmp, "rb").read()
            if ext in ("png", "jpg"):
                data, ext = webp(data)
                if ext != "webp":
                    warn.append(f"Not converted to WebP: {full}.{ext}")
            files[f"{full}.{ext}"] = data
        for r in roots:
            take(r["id"], f"screens/{slug(r['name'])}", "png", "--scale", "2")
        for n in g["assets"].values():
            for e in {e.get("format", "png") for e in n["exports"]}:
                take(n["id"], f"media/icons/{slug(n['name'].split('/')[-1])}", e)
    if media:
        files["media/images.json"] = js(media)
    if rules:
        files["rules.md"] = open(rules, encoding="utf-8").read()
    else:
        warn.append("No rules file")
    size = lambda k: sum(f.startswith(k) for f in files)
    files["README.md"] = (f"# {doc['name']}: developer handoff\n\nScreens: "
        + ", ".join(f"{r['name']} ({r['width']:g} x {r['height']:g})" for r in roots)
        + "\n\n| Folder or file | What it holds |\n| -- | -- |\n| `tokens/` | Variables: every mode in JSON (colors in hex and OKLCH), and the CSS file; font families (`fonts.css`); components and variants |\n"
          "| `media/` | Images (WebP) and icons (SVG); `images.json` says where each image is used |\n| `screens/` | Pictures of the screens, WebP at 2x |\n"
          "| `grid.json` | Layout grids of the frames. `visible: false`: hidden in the design |\n| `fonts.json` | Font families, weights, sizes, and the file of each style |\n| `fonts/` | The font files. Check the license of each font before publishing it |\n"
          "| `links.json` | Prototype links |\n| `rules.md` | Rules of the design |\n\n"
          f"`tokens.css`: the variables, with the prefix `--{prefix}-`; colors in `oklch()`, font sizes in rem (16px = 1rem), other sizes in px; Light and Dark are in `light-dark()`, the other first modes in `:root`. The design gives modes, not breakpoints.\n\n## To know\n\n"
        + ("\n".join(f"* {w}" for w in warn) or "* Nothing is missing.") + "\n")
    with zipfile.ZipFile(out, "x", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    print(f"{out}: {len(toks)} tokens, {len(g['components'])} components, {len(g['images'])} images, {size('media/icons')} icons, "
          f"{size('screens')} screens, {size('fonts/')} font files, {len(g['grids'])} grids, {len(g['links'])} links")
    print("\n".join("! " + w for w in warn))


def check():
    col = {"type": "color", "value": {"r": 1, "g": 0, "b": 0, "a": 1}}
    doc = {"variables": {"collections": [{"id": "c", "name": "Sizes", "modes": [{"id": "m", "name": "Mobile"}, {"id": "d", "name": "Desktop"}]}],
           "variables": [{"name": "text/body", "collection": "c", "resolvedType": "number", "values": {"m": {"type": "number", "value": 14}, "d": {"type": "number", "value": 16}}},
                         {"name": "color/a", "collection": "c", "resolvedType": "color", "values": {"m": col, "d": {"type": "alias"}}}]}}
    t, s = tokens(doc)
    assert t[0]["values"] == {"Mobile": 14, "Desktop": 16} and t[1]["values"] == {"Mobile": {"hex": "#FF0000", "oklch": "oklch(0.6280 0.25768 29.23)"}} and len(s) == 1
    nodes = {"1": {"id": 1, "type": "frame", "name": "S", "width": 9, "children": [2, 3], "interactions": [{"trigger": {"type": "onClick"}, "actions": [{"type": "navigate", "dest": 7}]}]},
             "2": {"id": 2, "type": "rectangle", "name": "P", "fills": [{"type": "image", "image": "abc"}]},
             "3": {"id": 3, "type": "text", "name": "T", "visible": False}}
    g = gather(nodes, [nodes["1"]])
    assert g["images"] == {"abc": {"S: P"}} and g["links"][0]["to"] == "MISSING (7)" and not g["fonts"]
    buf = io.BytesIO()
    Image.new("RGBA", (4, 4), (255, 0, 0, 128)).save(buf, "PNG")
    data, ext = webp(buf.getvalue())
    assert ext == "webp" and Image.open(io.BytesIO(data)).mode == "RGBA" and webp(b"<svg/>")[1] == "svg" and webp(b"??")[1] == "bin"
    f = fonts({("Inter", "Semi Bold Italic"): {14}, ("Inter", "Regular"): {12, 10}})
    assert len(f) == 1 and f[0]["styles"][0] == {"style": "Regular", "weight": 400, "italic": False, "sizes": [10, 12]}
    assert f[0]["styles"][1]["weight"] == 600 and f[0]["styles"][1]["italic"]
    rows = [("/a/X-Bold.ttf", "Bold,Gras", False), ("/a/X[wght].ttf", "Regular", True), ("/a/X-Italic[wght].ttf", "Italic", True)]
    assert pick(rows, "Bold") == "/a/X-Bold.ttf" and pick(rows, "Semi Bold") == "/a/X[wght].ttf"
    assert pick(rows, "Medium Italic") == "/a/X-Italic[wght].ttf" and pick(rows[:1], "Regular") is None
    # fontconfig lists "Regular" as a second style of Black: Regular is the Regular file
    assert pick([("/a/X-Black.otf", "Black,Regular", False), ("/a/X-Regular.otf", "Regular", False)], "Regular") == "/a/X-Regular.otf"
    # a mirror (a layer inside an instance) has only its source and what it changes
    mirrors = saved_nodes({"nodes": {"7": {"id": 7, "type": "component", "name": "Icon", "width": 4},
                                     "8": {"id": 8, "mirror": True, "source": 7, "parent": 1, "kind": {"type": "instance", "component": 7}}}})
    assert mirrors["8"]["name"] == "Icon" and mirrors["8"]["type"] == "instance" and mirrors["8"]["component"] == 7 and mirrors["8"]["parent"] == 1
    assert extension(b"\x89PNG\r\n") == "png"
    # the zip's CSS is the one tokens_css.py writes for the same file (no screen: no figcraft-cli needed)
    doc.update(name="Invented", nodes={})
    for i, v in enumerate(doc["variables"]["variables"]):
        v["id"] = f"v{i}"
    with tempfile.TemporaryDirectory() as d:
        fig, out, one = (os.path.join(d, f) for f in ("t.figcraft", "t.zip", "t.css"))
        with zipfile.ZipFile(fig, "w") as z:
            z.writestr("document.json", json.dumps(doc))
        with contextlib.redirect_stdout(io.StringIO()):
            main(fig, out, [], None, "x")
            tokens_css.main(fig, one, "x", False, None)
        with zipfile.ZipFile(out) as z:
            css = z.read("tokens/tokens.css").decode()
            assert css == open(one, encoding="utf-8").read() and "--x-text-body: 0.875rem;" in css and "oklch(0.6280 0.25768 29.23)" in css, css
            assert '"hex": "#FF0000"' in z.read("tokens/tokens.json").decode()
    print("ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--check"]:
        check()
        sys.exit()
    rules = None
    if "--rules" in a[:-1]:
        k = a.index("--rules")
        rules = a[k + 1]
        del a[k:k + 2]
    prefix = tokens_css.PREFIX
    if "--prefix" in a[:-1]:
        k = a.index("--prefix")
        prefix = a[k + 1]
        del a[k:k + 2]
    if len(a) < 3 or not a[1].endswith(".zip"):
        sys.exit(__doc__)
    main(a[0], a[1], a[2:], rules, prefix)
