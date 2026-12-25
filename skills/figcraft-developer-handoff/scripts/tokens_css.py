#!/usr/bin/env python3
"""Write the CSS file of a FigCraft file's variables, or list how a CSS file differs from them. Never writes FILE.

  tokens_css.py FILE OUT.css [--prefix app] [--rem text,space] [--force]
        write OUT.css (unchanged if already the same); stops, changing nothing, when OUT.css holds
        declarations the design doesn't have (they would be lost), unless --force
  tokens_css.py FILE OUT.css [--prefix app] [--rem text,space] --check [--scan DIR]
        change nothing; list each variable missing, extra or different in OUT.css (exit 1 if any),
        and each value against the rule: a font size in px, a color not in oklch (exit 1 if any).
        Values are compared, not text: #3168ff = oklch(0.5756 0.2319 264.65), 14px = 0.875rem.
        OUT may also be a built file (a minifier can rewrite light-dark(): check what ships),
        and, with --scan, the colors and px font sizes written by hand in DIR's .css, .ts, .tsx and .html files
  tokens_css.py --check                                      self-check on invented data

Names: the design's, with the prefix: color/text/muted -> --app-color-text-muted.
Units (user, 2026-12-25): colors in oklch(), font sizes in rem (16px = 1rem); other sizes in px,
unless --rem names their kind: space, radius, border (text is always rem).
A collection with a Light and a Dark mode gives light-dark(light, dark), or one value when both are the same.
Other modes go in [data-<collection>="<mode>"] blocks; the first mode is in :root, :host.
"""
import colorsys, contextlib, io, json, math, os, re, sys, tempfile, zipfile

PREFIX = "app"  # also the default of handoff.py
REM = 16  # px in 1rem
UNITLESS = re.compile(r"weight|opacity|ratio|scale|z-?index|line-?height|^z/", re.I)
SKIP_DIRS = {"node_modules", "dist", "build", "storybook-static", "coverage"}
COLOR = re.compile(r"(?<![\w&/])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|\b(?:rgba?|hsla?|oklch|oklab)\([^)]*\)")
NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)"
SCOPE_KINDS = {"FONT_SIZE": "text", "GAP": "space", "CORNER_RADIUS": "radius", "STROKE_FLOAT": "border"}
NAME_KINDS = {"text": "text", "font-size": "text", "space": "space", "radius": "radius", "border": "border"}
FONT_PX = re.compile(r"(?<![\w-])font-size\s*:\s*(" + NUM + r")px|(?<![\w-])font\s*:[^;{}]*?(?<![\w.-])(" + NUM + r")px"
                     r"|\bfontSize\s*:\s*['\"]?(" + NUM + r")(?:px)?['\"]?(?![\w.%])|\btext-\[(" + NUM + r")px\]")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def oklch(c):
    """The same sRGB color in CSS oklch(L C H), with / alpha when not opaque. c: r, g, b (and a) from 0 to 1.
    4 decimals for L, 5 for C, 2 for the hue: read back, it gives the same 8-bit color
    (4 for C missed 1 color in 1,200)."""
    r, g, b = (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in (c["r"], c["g"], c["b"]))
    l, m, s = (math.cbrt(x) for x in (.4122214708 * r + .5363325363 * g + .0514459929 * b,
                                      .2119034982 * r + .6806995451 * g + .1073969566 * b,
                                      .0883024619 * r + .2817188376 * g + .6299787005 * b))
    L = .2104542553 * l + .7936177850 * m - .0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s
    B = .0259040371 * l + .7827717662 * m - .8086757660 * s
    C = f"{math.hypot(A, B):.5f}"
    h = 0 if C == "0.00000" else math.degrees(math.atan2(B, A)) % 360  # a gray has no hue
    a = c.get("a", 1)
    return f"oklch({max(L, 0):.4f} {C} {h:.2f}" + ("" if a > .995 else f" / {round(a, 3):g}") + ")"


def rgba8(text):
    """(r, g, b, a) from 0 to 255 of a CSS color: hex, rgb(), hsl() or oklch(), short or minified. None if not one."""
    s = text.strip().lower()
    if s.startswith("#"):
        h = s[1:]
        h = "".join(x * 2 for x in h) if len(h) in (3, 4) else h
        if len(h) not in (6, 8) or not re.fullmatch(r"[0-9a-f]+", h):
            return None
        return tuple(int((h + "ff")[i:i + 2], 16) for i in (0, 2, 4, 6))
    m = re.fullmatch(r"(rgba?|hsla?|oklch)\((.*)\)", s, re.S)
    parts = re.findall(NUM + r"%?|none", m.group(2)) if m else []
    if len(parts) not in (3, 4):
        return None
    num = lambda p, full: float(p[:-1]) / 100 * full if p.endswith("%") else float("0" if p == "none" else p)
    a = num(parts[3], 1) if len(parts) == 4 else 1
    if m.group(1).startswith("rgb"):
        rgb = [num(p, 255) / 255 for p in parts[:3]]
    elif m.group(1).startswith("hsl"):
        s_, l_ = (float(p.rstrip("%").replace("none", "0")) / 100 for p in parts[1:3])
        rgb = colorsys.hls_to_rgb(num(parts[0], 1) / 360 % 1, l_, s_)
    else:
        L, C, H = num(parts[0], 1), num(parts[1], .4), math.radians(num(parts[2], 1))
        A, B = C * math.cos(H), C * math.sin(H)
        l, m_, s_ = ((L + p * A + q * B) ** 3 for p, q in ((.3963377774, .2158037573), (-.1055613458, -.0638541728),
                                                          (-.0894841775, -1.2914855480)))
        lin = (4.0767416621 * l - 3.3077115913 * m_ + .2309699292 * s_, -1.2684380046 * l + 2.6097574011 * m_ - .3413193965 * s_,
               -.0041960863 * l - .7034186147 * m_ + 1.7076147010 * s_)
        rgb = [12.92 * x if x <= .0031308 else 1.055 * x ** (1 / 2.4) - .055 for x in (max(y, 0) for y in lin)]
    return tuple(round(min(max(x, 0), 1) * 255) for x in (*rgb, a))


def kind(v):
    """text, space, radius, border or None: from the scopes, else (no scope, or all) from the name."""
    scopes = v.get("scopes") or ["ALL_SCOPES"]
    if "ALL_SCOPES" not in scopes:
        return next((SCOPE_KINDS[s] for s in scopes if s in SCOPE_KINDS), None)
    return NAME_KINDS.get(v["name"].split("/")[0].lower())


def unitless(v):
    return bool(UNITLESS.search(v["name"])) and "FONT_SIZE" not in (v.get("scopes") or [])


def value(v, x, names, prefix, rem=("text",)):
    """CSS text of one value, or None when it can't be written (said in the report)."""
    t = x.get("type")
    if t == "color":
        return oklch(x["value"])
    if t == "number":
        n = x["value"]
        return f"{n:g}" if unitless(v) else f"{n / REM:g}rem" if kind(v) in rem else f"{n:g}px"
    if t == "string":
        return json.dumps(x["value"])
    if t == "alias":  # another variable: a reference, so the CSS keeps the link the design has
        target = next((x.get(k) for k in ("id", "value", "variable") if x.get(k) in names), None)
        return f"var(--{prefix}-{slug(names[target])})" if target else None
    return None


def design(doc, prefix, rem=("text",)):
    """{scope: [(collection, name, css value)]} and the values not written. Scope ':root' or '[data-x="y"]'."""
    rem = {"text", *rem}  # a font size is never in px (user, 2026-12-25)
    names = {v["id"]: v["name"] for v in doc["variables"]["variables"]}
    cols = {c["id"]: c for c in doc["variables"]["collections"]}
    blocks, skipped = {":root": []}, []
    for v in doc["variables"]["variables"]:
        c = cols[v["collection"]]
        modes = {m["name"].lower(): m for m in c["modes"]}
        name = f"--{prefix}-{slug(v['name'])}"
        val = lambda m: value(v, v["values"].get(m["id"]) or {}, names, prefix, rem)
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


def css(doc, prefix, source, rem=("text",)):
    blocks, _ = design(doc, prefix, rem)
    out = [f"/* The variables of the design ({source}), written by tokens_css.py. The design leads:\n"
           "   change a value in the design, then run the script again. Colors in oklch(), font sizes in rem.\n"
           "   light-dark() needs Chrome 123+ and a color-scheme on the element that uses it. */\n"]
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


def hex8(text):
    c = rgba8(text)
    return "#%02x%02x%02x%02x" % c if c else text


def canon(v):
    """A value as comparable text: spacing and case set, each color as 8-bit #rrggbbaa, rem as px."""
    v = re.sub(r"\s*,\s*", ", ", re.sub(r"\s+", " ", v.strip().lower()))  # a minifier drops the spaces
    v = COLOR.sub(lambda m: hex8(m.group()), v)
    v = re.sub(r"(?<![\w.])(" + NUM + r")rem\b", lambda m: f"{float(m.group(1)) * REM:g}px", v)
    m = re.fullmatch(r"light-dark\((.+?), ?(.+)\)", v)
    return m.group(1) if m and m.group(1) == m.group(2) else v


def parse(text, prefix=None):
    """{(scope, name): value} of the prefixed variables of a CSS text, or of every declaration when prefix is None.
    :root and :host are one scope."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    name = r"--" + re.escape(prefix) + r"-[\w-]+" if prefix else r"-*[\w-]+"
    out = {}
    for sel, body in re.findall(r"([^{}]*)\{([^{}]*)\}", text):
        sel = re.sub(r"\s+", " ", sel.strip())
        scope = ":root" if re.search(r":root|:host", sel) else sel
        for decl in body.split(";"):
            m = re.fullmatch(r"\s*(" + name + r")\s*:\s*(.+?)\s*", decl, re.S)
            if m:
                out[(scope, m.group(1))] = m.group(2)
    return out


def text_names(doc, prefix):
    """CSS names of the font-size variables of the design."""
    return {f"--{prefix}-{slug(v['name'])}" for v in doc["variables"]["variables"] if kind(v) == "text" and not unitless(v)}


def against_rule(have, texts, prefix):
    """Values of a CSS file against the rule: (where, what). Font sizes in rem or em, colors in oklch."""
    out = []
    for k, val in have.items():
        if (k[1] in texts or re.match(rf"--{re.escape(prefix)}-(text|font-size)-", k[1])) and re.search(NUM + r"px\b", val):
            out.append((k, "font size in px"))
        if any(not m.group().lower().startswith("oklch") for m in COLOR.finditer(val)):
            out.append((k, "color not in oklch"))
    return out


# /* */, <!-- --> and // to the end of the line (not the // of a URL: "https://")
COMMENT = re.compile(r"/\*.*?\*/|<!--.*?-->|(?<![:\w\"'/])//[^\n]*", re.S)


def hand_values(root, skip, colors, sizes):
    """Colors and px font sizes written by hand in .css, .ts, .tsx and .html files of root:
    two lists of (path:line, value, the variable it equals)."""
    found, px = [], []
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
        for f in sorted(files):
            p = os.path.join(d, f)
            if not f.endswith((".css", ".ts", ".tsx", ".html")) or os.path.abspath(p) == skip:
                continue
            text = COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), open(p, encoding="utf-8", errors="replace").read())
            for i, line in enumerate(text.splitlines(), 1):  # comments blanked: "(#184)" there is an issue, not a color
                where = f"{os.path.relpath(p, root)}:{i}"
                for m in COLOR.finditer(line):
                    if re.search(r"href=[\"']$", line[:m.start()]):  # a link to an anchor, not a color
                        continue
                    found.append((where, m.group(), colors.get(hex8(m.group()), "")))
                for m in FONT_PX.finditer(line):
                    n = next(g for g in m.groups() if g is not None)
                    px.append((where, m.group(), sizes.get(f"{float(n):g}px", "")))
    return found, px


def check_css(doc, prefix, out, scan=None, rem=("text",)):
    """Print the differences; return how many variables differ or break the rule."""
    want = parse(css(doc, prefix, "", rem), prefix)
    have = parse(open(out, encoding="utf-8").read(), prefix) if os.path.exists(out) else {}
    label = lambda k: k[1] if k[0] == ":root" else f"{k[0]} {k[1]}"
    missing = [k for k in want if k not in have]
    extra = [k for k in have if k not in want]
    diff = [k for k in want if k in have and canon(want[k]) != canon(have[k])]
    for k in missing:
        print(f"missing   {label(k)}: {want[k]}")
    for k in extra:
        print(f"extra     {label(k)}: {have[k]}")
    for k in diff:
        print(f"different {label(k)}: design {want[k]}, CSS {have[k]}")
    print(f"{len(want)} variables in the design, {len(have)} in {out}: {len(missing)} missing, {len(extra)} extra, {len(diff)} different")
    texts = text_names(doc, prefix)
    bad = against_rule(have, texts, prefix)
    if bad:
        print(f"\nAgainst the rule (font sizes in rem or em, colors in oklch; run the script to write them): {len(bad)}")
        for k, what in bad:
            print(f"  {what}: {label(k)}: {have[k]}")
    if scan:
        colors, sizes = {}, {}
        for (_, name), val in want.items():
            for m in re.finditer(r"#[0-9a-f]{8}", canon(val)):
                colors.setdefault(m.group(), name)
            if name in texts:
                sizes.setdefault(canon(val), name)
        hv, px = hand_values(scan, os.path.abspath(out), colors, sizes)
        print(f"\nColors written by hand in {scan} ({len(hv)}; a variable named when the value is one of the design's):")
        for where, val, var in hv:
            print(f"  {where}  {val}" + (f"  (= {var})" if var else ""))
        print(f"\nFont sizes written by hand in px in {scan} ({len(px)}; in code a font size is in rem or em):")
        for where, val, var in px:
            print(f"  {where}  {val}" + (f"  (= {var})" if var else ""))
    return len(missing) + len(extra) + len(diff) + len(bad)


def main(path, out, prefix, check, scan, rem=("text",), force=False):
    doc = json.loads(zipfile.ZipFile(path).read("document.json"))
    blocks, skipped = design(doc, prefix, rem)
    for s in skipped:
        print("! not written:", s)
    if check:
        sys.exit(1 if check_css(doc, prefix, out, scan, rem) else 0)
    text = css(doc, prefix, os.path.basename(path), rem)
    if os.path.exists(out):
        old = open(out, encoding="utf-8").read()
        if old == text:
            print(f"{out}: unchanged")
            return
        before, after = parse(old), parse(text)
        lost = [k for k in before if k not in after]
        if lost and not force:
            print(f"{out}: not written. Not in the design, these declarations would be lost ({len(lost)}):")
            for k in lost:
                print(f"  {k[0]} {k[1]}: {before[k]}")
            print("Move them to another file (or into the design), or run again with --force to drop them.")
            sys.exit(1)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"{out}: written, {sum(len(r) for r in blocks.values())} variables")


def check():
    # colors: hex -> oklch -> the same 8-bit color, on a spread with grays (hue 0) and an alpha
    for h in ("#000000", "#ffffff", "#808080", "#3168ff", "#ff0000", "#00ff00", "#0000ff", "#ffff00", "#00ffff", "#ff00ff",
              "#010203", "#fefdfc", "#7f3f1f", "#123456", "#c0ffee", "#08e8af", "#0066ff80", "#11111100"):
        c = dict(zip("rgba", (int((h[1:] + "ff")[i:i + 2], 16) / 255 for i in (0, 2, 4, 6))))
        assert rgba8(oklch(c)) == rgba8(h), (h, oklch(c))
    assert oklch({"r": .5, "g": .5, "b": .5}).endswith(" 0.00000 0.00)") and oklch({"r": 1, "g": 1, "b": 1}) == "oklch(1.0000 0.00000 0.00)"
    assert oklch({"r": 0, "g": 0, "b": 0, "a": .5}) == "oklch(0.0000 0.00000 0.00 / 0.5)"
    assert hex8("#3168ff") == hex8("oklch(0.5756 0.2319 264.65)") == hex8("oklch(57.56% .2319 264.65deg)") == hex8("rgb(49 104 255)") \
        == hex8("rgba(49,104,255,1)") == hex8("#3168FFFF") == "#3168ffff" and hex8("hsl(0 100% 50%)") == "#ff0000ff"
    assert canon("light-dark(#000, oklch(1 0 0))") == "light-dark(#000000ff, #ffffffff)" and canon(".875rem") == canon("14px")
    col = lambda r, g, b, a=1: {"type": "color", "value": {"r": r, "g": g, "b": b, "a": a}}
    num = lambda n: {"type": "number", "value": n}
    doc = {"variables": {
        "collections": [{"id": "c", "name": "Colors", "modes": [{"id": "l", "name": "Light"}, {"id": "d", "name": "Dark"}]},
                        {"id": "s", "name": "Sizes", "modes": [{"id": "m", "name": "Mobile"}, {"id": "w", "name": "Wide"}]}],
        "variables": [
            {"id": "v1", "name": "color/ink", "collection": "c", "values": {"l": col(0, 0, 0), "d": col(1, 1, 1)}},
            {"id": "v2", "name": "color/brand", "collection": "c", "values": {"l": col(0, .4, 1), "d": col(0, .4, 1)}},
            {"id": "v3", "name": "color/veil", "collection": "c", "values": {"l": col(0, 0, 0, .5), "d": {"type": "alias", "id": "v1"}}},
            {"id": "v4", "name": "text/body", "collection": "s", "values": {"m": num(14), "w": num(16)}},
            {"id": "v5", "name": "font/weight", "collection": "s", "values": {"m": num(600), "w": num(600)}},
            {"id": "v6", "name": "odd", "collection": "s", "values": {"m": {"type": "expression"}}},
            {"id": "v7", "name": "space/gap", "collection": "s", "values": {"m": num(8), "w": num(12)}},
            {"id": "v8", "name": "label", "collection": "s", "scopes": ["FONT_SIZE"], "values": {"m": num(12), "w": num(12)}},
            {"id": "v9", "name": "text/line-height", "collection": "s", "values": {"m": num(1.4), "w": num(1.4)}}]}}
    with tempfile.TemporaryDirectory() as d:
        fig, out = os.path.join(d, "t.figcraft"), os.path.join(d, "t.css")
        with zipfile.ZipFile(fig, "w") as z:
            z.writestr("document.json", json.dumps(doc))
        run = lambda *a: _capture(main, fig, out, "app", *a)
        code, said = run(False, None)
        first = open(out).read()
        assert code == 0 and "written" in said and "! not written: odd (Mobile)" in said, said
        for line in ("  --app-color-ink: light-dark(oklch(0.0000 0.00000 0.00), oklch(1.0000 0.00000 0.00));",
                     "  --app-color-brand: oklch(0.5635 0.24081 260.82);",
                     "  --app-color-veil: light-dark(oklch(0.0000 0.00000 0.00 / 0.5), var(--app-color-ink));",
                     "  --app-text-body: 0.875rem;", "  --app-label: 0.75rem;", "  --app-space-gap: 8px;",
                     "  --app-font-weight: 600;", "  --app-text-line-height: 1.4;",
                     '[data-sizes="wide"] {\n  /* Sizes */\n  --app-text-body: 1rem;'):
            assert line in first, line
        assert "#" not in first and not re.search(r"\d+px", first.replace("--app-space-gap: 8px", "").replace("12px", ""))
        code, said = run(False, None)
        assert code == 0 and "unchanged" in said and open(out).read() == first, said
        code, said = run(True, None)
        assert code == 0 and "0 missing, 0 extra, 0 different" in said and "Against the rule" not in said, said
        # --rem adds kinds; text stays rem
        code, said = _capture(main, fig, os.path.join(d, "r.css"), "app", False, None, ("space",))
        assert "--app-space-gap: 0.5rem;" in open(os.path.join(d, "r.css")).read() and "--app-text-body: 0.875rem;" in open(os.path.join(d, "r.css")).read()
        # the same values in other notations are not differences; a real difference is
        same = first.replace("oklch(0.5635 0.24081 260.82)", "OKLCH(56.35% .24081 260.82deg)").replace("0.875rem", ".875rem")
        open(out, "w").write(same)
        code, said = run(True, None)
        assert code == 0 and "0 different" in said, said
        open(out, "w").write(first.replace("0.875rem", "14px").replace("oklch(0.5635 0.24081 260.82)", "#0066ff"))
        code, said = run(True, None)  # equal values, but against the rule
        assert code == 1 and "0 missing, 0 extra, 0 different" in said, said
        assert "font size in px: --app-text-body: 14px" in said and "color not in oklch: --app-color-brand: #0066ff" in said, said
        # one missing, one extra, one different
        edited = first.replace("  --app-color-brand: oklch(0.5635 0.24081 260.82);\n", "")
        edited = edited.replace("--app-text-body: 0.875rem;", "--app-text-body: 0.9375rem;\n  --app-old: red;")
        open(out, "w").write(edited)
        os.makedirs(os.path.join(d, "src"))
        open(os.path.join(d, "src", "a.html"), "w").write('<i style="color:#0066FF;font-size:14px">x</i> <a href="#add">')
        open(os.path.join(d, "src", "b.tsx"), "w").write("import x from '#i18n'; const c = 'rgb(1, 2, 3)', s = {fontSize: 12};")
        open(os.path.join(d, "src", "c.css"), "w").write(".a{color:oklch(56.35% .24081 260.82);font:600 13px/1.4 serif}"
                                                       ".b{color:rgb(0 102 255);font-size:.875rem}\n<p class='text-[14px]'>")
        open(os.path.join(d, "src", "d.ts"), "w").write("/* see #123 */\nconst k = '#00ff00'; // fixes #184\n<!-- #456 --> const u = 'https://x.y/#abc' // (#179)\n")
        code, said = _capture(main, fig, out, "app", True, os.path.join(d, "src"))
        assert code == 1, said
        assert "d.ts:2  #00ff00" in said and not any(x in said for x in ("#123", "#184", "#456", "#179")), said
        assert "missing   --app-color-brand: oklch(0.5635 0.24081 260.82)" in said and "extra     --app-old: red" in said, said
        assert "different --app-text-body: design 0.875rem, CSS 0.9375rem" in said and "1 missing, 1 extra, 1 different" in said, said
        assert "--app-color-ink" not in said.split("variables in the design")[0], said
        for x in ("a.html:1  #0066FF  (= --app-color-brand)", "b.tsx:1  rgb(1, 2, 3)\n", "c.css:1  oklch(56.35% .24081 260.82)  (= --app-color-brand)",
                  "c.css:1  rgb(0 102 255)  (= --app-color-brand)", "(4;", "a.html:1  font-size:14px  (= --app-text-body)",
                  "b.tsx:1  fontSize: 12  (= --app-label)", "c.css:1  font:600 13px\n", "c.css:2  text-[14px]  (= --app-text-body)", "(4; in code"):
            assert x in said, (x, said)
        # writing again: refuses to lose what the design doesn't have, unless forced
        dev = first.replace("  --app-font-weight: 600;", "  --app-font-weight: 600;\n  --app-font-sans: \"Invented Sans\";")
        open(out, "w").write(dev)
        code, said = run(False, None)
        assert code == 1 and ":root --app-font-sans: \"Invented Sans\"" in said and open(out).read() == dev, said
        code, said = _capture(main, fig, out, "app", False, None, ("text",), True)
        assert code == 0 and open(out).read() == first, said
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
    prefix, scan, rem = opt("--prefix", PREFIX), opt("--scan"), opt("--rem", "text").split(",")
    check_, force = "--check" in a, "--force" in a
    a = [x for x in a if x not in ("--check", "--force", "--prefix", "--scan", "--rem")]
    if len(a) != 2 or not (check_ or a[1].endswith(".css")):  # --check also reads a built file (.js holding the CSS)
        sys.exit(__doc__)
    main(a[0], a[1], prefix, check_, scan, tuple(rem), force)
