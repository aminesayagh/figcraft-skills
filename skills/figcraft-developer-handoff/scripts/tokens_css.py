#!/usr/bin/env python3
"""Write the CSS file of a FigCraft file's variables, or list how a CSS file differs from them. Never writes FILE.

  tokens_css.py FILE OUT.css [--prefix app]                  write OUT.css (unchanged if already the same)
  tokens_css.py FILE OUT.css [--prefix app] --check [--scan DIR]
        change nothing; list each variable missing, extra or different in OUT.css (exit 1 if any);
        OUT may also be a built file (a minifier can rewrite light-dark(): check what ships),
        and, with --scan, the colors written by hand in DIR's .css, .ts, .tsx and .html files
  tokens_css.py --check                                      self-check on invented data

Names: the design's, with the prefix: color/text/muted -> --app-color-text-muted.
A collection with a Light and a Dark mode gives light-dark(light, dark), or one value when both are the same.
Other modes go in [data-<collection>="<mode>"] blocks; the first mode is in :root, :host.
"""
import contextlib, io, json, os, re, sys, tempfile, zipfile

PREFIX = "app"  # also the default of handoff.py
UNITLESS = re.compile(r"weight|opacity|ratio|scale|z-?index|line-?height|^z/", re.I)
SKIP_DIRS = {"node_modules", "dist", "build", "storybook-static", "coverage"}
COLOR = re.compile(r"(?<![\w&/])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|\b(?:rgba?|hsla?|oklch|oklab)\([^)]*\)")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def hexa(c):
    a = c.get("a", 1)
    return "#" + "".join("%02x" % round(c[k] * 255) for k in "rgb") + ("" if a > .995 else "%02x" % round(a * 255))


def value(v, x, names, prefix):
    """CSS text of one value, or None when it can't be written (said in the report)."""
    t = x.get("type")
    if t == "color":
        return hexa(x["value"])
    if t == "number":
        n = x["value"]
        return f"{n:g}" if UNITLESS.search(v["name"]) else f"{n:g}px"
    if t == "string":
        return json.dumps(x["value"])
    if t == "alias":  # another variable: a reference, so the CSS keeps the link the design has
        target = next((x.get(k) for k in ("id", "value", "variable") if x.get(k) in names), None)
        return f"var(--{prefix}-{slug(names[target])})" if target else None
    return None


def design(doc, prefix):
    """{scope: [(collection, name, css value)]} and the values not written. Scope ':root' or '[data-x="y"]'."""
    names = {v["id"]: v["name"] for v in doc["variables"]["variables"]}
    cols = {c["id"]: c for c in doc["variables"]["collections"]}
    blocks, skipped = {":root": []}, []
    for v in doc["variables"]["variables"]:
        c = cols[v["collection"]]
        modes = {m["name"].lower(): m for m in c["modes"]}
        name = f"--{prefix}-{slug(v['name'])}"
        val = lambda m: value(v, v["values"].get(m["id"]) or {}, names, prefix)
        if "light" in modes and "dark" in modes:
            light, dark = val(modes["light"]), val(modes["dark"])
            if light is None or dark is None:
                skipped.append(f"{v['name']}: not a plain value in Light or Dark")
                continue
            blocks[":root"].append((c["name"], name, light if light == dark else f"light-dark({light}, {dark})"))
            rest = [m for k, m in modes.items() if k not in ("light", "dark")]
        else:
            rest = c["modes"]
        for i, m in enumerate(rest):
            x = val(m)
            if x is None:
                skipped.append(f"{v['name']} ({m['name']}): {(v['values'].get(m['id']) or {}).get('type', 'no value')}")
                continue
            scope = ":root" if i == 0 and rest is c["modes"] else f'[data-{slug(c["name"])}="{slug(m["name"])}"]'
            blocks.setdefault(scope, []).append((c["name"], name, x))
    return blocks, skipped


def css(doc, prefix, source):
    blocks, _ = design(doc, prefix)
    out = [f"/* The variables of the design ({source}), written by tokens_css.py. The design leads:\n"
           "   change a value in the design, then run the script again. light-dark() needs Chrome 123+\n"
           "   and a color-scheme on the element that uses it. */\n"]
    for scope, rows in blocks.items():
        if not rows:
            continue
        out.append((":root,\n:host" if scope == ":root" else scope) + " {\n")
        last = None
        for col, name, val in rows:
            if col != last:
                out.append(("\n" if last else "") + f"  /* {col} */\n")
                last = col
            out.append(f"  {name}: {val};\n")
        out.append("}\n\n")
    return "".join(out).rstrip("\n") + "\n"


def norm(v):
    v = re.sub(r"\s*,\s*", ", ", re.sub(r"\s+", " ", v.strip().lower()))  # a minifier drops the spaces
    v = re.sub(r"#([0-9a-f])([0-9a-f])([0-9a-f])\b", r"#\1\1\2\2\3\3", v)
    v = re.sub(r"#([0-9a-f]{6})ff\b", r"#\1", v)
    m = re.fullmatch(r"light-dark\((.+?), ?(.+)\)", v)
    return m.group(1) if m and m.group(1) == m.group(2) else v


def parse(text, prefix):
    """{(scope, --name): value} of the prefixed variables of a CSS text. :root and :host are one scope."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    out = {}
    for sel, body in re.findall(r"([^{}]*)\{([^{}]*)\}", text):
        sel = re.sub(r"\s+", " ", sel.strip())
        scope = ":root" if re.search(r":root|:host", sel) else sel
        for name, val in re.findall(r"(--" + re.escape(prefix) + r"-[\w-]+)\s*:\s*([^;]+)", body):
            out[(scope, name)] = val.strip()
    return out


def hand_values(root, skip, colors):
    """Color literals in .css, .ts, .tsx and .html files of root: (path:line, value, the variable it equals)."""
    found = []
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
        for f in sorted(files):
            p = os.path.join(d, f)
            if not f.endswith((".css", ".ts", ".tsx", ".html")) or os.path.abspath(p) == skip:
                continue
            for i, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
                for m in COLOR.finditer(line):
                    if re.search(r"href=[\"']$", line[:m.start()]):  # a link to an anchor, not a color
                        continue
                    found.append((f"{os.path.relpath(p, root)}:{i}", m.group(), colors.get(norm(m.group()), "")))
    return found


def check_css(doc, prefix, out, scan=None):
    """Print the differences; return how many variables differ."""
    want = parse(css(doc, prefix, ""), prefix)
    have = parse(open(out, encoding="utf-8").read(), prefix) if os.path.exists(out) else {}
    label = lambda k: k[1] if k[0] == ":root" else f"{k[0]} {k[1]}"
    missing = [k for k in want if k not in have]
    extra = [k for k in have if k not in want]
    diff = [k for k in want if k in have and norm(want[k]) != norm(have[k])]
    for k in missing:
        print(f"missing   {label(k)}: {want[k]}")
    for k in extra:
        print(f"extra     {label(k)}: {have[k]}")
    for k in diff:
        print(f"different {label(k)}: design {want[k]}, CSS {have[k]}")
    print(f"{len(want)} variables in the design, {len(have)} in {out}: {len(missing)} missing, {len(extra)} extra, {len(diff)} different")
    if scan:
        colors = {}
        for (_, name), val in want.items():
            for part in re.split(r"light-dark\(|, |\)", norm(val)):
                if part.startswith("#"):
                    colors.setdefault(part, name)
        hv = hand_values(scan, os.path.abspath(out), colors)
        print(f"\nColors written by hand in {scan} ({len(hv)}; a variable named when the value is one of the design's):")
        for where, val, var in hv:
            print(f"  {where}  {val}" + (f"  (= {var})" if var else ""))
    return len(missing) + len(extra) + len(diff)


def main(path, out, prefix, check, scan):
    doc = json.loads(zipfile.ZipFile(path).read("document.json"))
    _, skipped = design(doc, prefix)
    for s in skipped:
        print("! not written:", s)
    if check:
        sys.exit(1 if check_css(doc, prefix, out, scan) else 0)
    text = css(doc, prefix, os.path.basename(path))
    if os.path.exists(out) and open(out, encoding="utf-8").read() == text:
        print(f"{out}: unchanged")
        return
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"{out}: written, {sum(len(r) for r in design(doc, prefix)[0].values())} variables")


def check():
    col = lambda r, g, b, a=1: {"type": "color", "value": {"r": r, "g": g, "b": b, "a": a}}
    doc = {"variables": {
        "collections": [{"id": "c", "name": "Colors", "modes": [{"id": "l", "name": "Light"}, {"id": "d", "name": "Dark"}]},
                        {"id": "s", "name": "Sizes", "modes": [{"id": "m", "name": "Mobile"}, {"id": "w", "name": "Wide"}]}],
        "variables": [
            {"id": "v1", "name": "color/ink", "collection": "c", "values": {"l": col(0, 0, 0), "d": col(1, 1, 1)}},
            {"id": "v2", "name": "color/brand", "collection": "c", "values": {"l": col(0, .4, 1), "d": col(0, .4, 1)}},
            {"id": "v3", "name": "color/veil", "collection": "c", "values": {"l": col(0, 0, 0, .5), "d": {"type": "alias", "id": "v1"}}},
            {"id": "v4", "name": "text/body", "collection": "s", "values": {"m": {"type": "number", "value": 14}, "w": {"type": "number", "value": 16}}},
            {"id": "v5", "name": "font/weight", "collection": "s", "values": {"m": {"type": "number", "value": 600}, "w": {"type": "number", "value": 600}}},
            {"id": "v6", "name": "odd", "collection": "s", "values": {"m": {"type": "expression"}}}]}}
    with tempfile.TemporaryDirectory() as d:
        fig, out = os.path.join(d, "t.figcraft"), os.path.join(d, "t.css")
        with zipfile.ZipFile(fig, "w") as z:
            z.writestr("document.json", json.dumps(doc))
        run = lambda *a: _capture(main, fig, out, "app", *a)
        code, said = run(False, None)
        first = open(out).read()
        assert code == 0 and "written" in said and "! not written: odd (Mobile)" in said, said
        for line in ("  --app-color-ink: light-dark(#000000, #ffffff);", "  --app-color-brand: #0066ff;",
                     "  --app-color-veil: light-dark(#00000080, var(--app-color-ink));", "  --app-text-body: 14px;",
                     "  --app-font-weight: 600;", '[data-sizes="wide"] {\n  /* Sizes */\n  --app-text-body: 16px;'):
            assert line in first, line
        code, said = run(False, None)
        assert code == 0 and "unchanged" in said and open(out).read() == first, said
        code, said = run(True, None)
        assert code == 0 and "0 missing, 0 extra, 0 different" in said, said
        # one missing, one extra, one different; spacing, case and #rgb shorthands are not differences
        edited = first.replace("  --app-color-brand: #0066ff;\n", "").replace("#000000, #ffffff", "#000,#FFF")
        edited = edited.replace("--app-text-body: 14px;", "--app-text-body: 15px;\n  --app-old: red;")
        open(out, "w").write(edited)
        os.makedirs(os.path.join(d, "src"))
        open(os.path.join(d, "src", "a.html"), "w").write('<i style="color:#0066FF">x</i> <a href="#add">')
        open(os.path.join(d, "src", "b.tsx"), "w").write("import x from '#i18n'; const c = 'rgb(1, 2, 3)';")
        code, said = _capture(main, fig, out, "app", True, os.path.join(d, "src"))
        assert code == 1, said
        assert "missing   --app-color-brand: #0066ff" in said and "extra     --app-old: red" in said, said
        assert "different --app-text-body: design 14px, CSS 15px" in said and "1 missing, 1 extra, 1 different" in said, said
        assert "--app-color-ink" not in said.split("variables in the design")[0], said
        assert "a.html:1  #0066FF  (= --app-color-brand)" in said and "b.tsx:1  rgb(1, 2, 3)" in said and "(2;" in said, said
    print("ok")


def _capture(f, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            f(*a)
            code = 0
        except SystemExit as e:
            code = e.code or 0
    return code, buf.getvalue()


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--check"]:
        check()
        sys.exit()
    opt = lambda k, default=None: a.pop(a.index(k) + 1) if k in a[:-1] else default
    prefix, scan = opt("--prefix", PREFIX), opt("--scan")
    check_ = "--check" in a
    a = [x for x in a if x not in ("--check", "--prefix", "--scan")]
    if len(a) != 2 or not (check_ or a[1].endswith(".css")):  # --check also reads a built file (.js holding the CSS)
        sys.exit(__doc__)
    main(a[0], a[1], prefix, check_, scan)
