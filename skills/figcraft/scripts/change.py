#!/usr/bin/env python3
"""Make a design change: first on a copy, then in the open FigCraft window.

  change.py try CHANGE FILE         run the change on a copy of FILE; FILE is not touched.
                                    Writes CHANGE.try/changes-N.png (CHANGE without .py or .json): each changed area, before | after,
                                    lists the layers that moved or changed size without the change naming them,
                                    then lists the faults of the changed frames of the copy (check.py).
                                    The changed frames are read from the two documents, and each is rendered alone, at full size.
                                    A frame the change puts on top of another top-level frame comes first, and apply refuses it.
  change.py apply CHANGE FILE       run the same change in the open window: back up FILE, run, save,
                                    check the changed frames are the same picture as the try, print links to them
                                    and the same list of unasked moves.

CHANGE is one of:
  a .py file with one function, go(call). call(command, params) runs one FigCraft command and returns
  its result (the id of a new layer, a size...);
  a .json list of {"command", "params"}, run in order (what the scripts of the other skills write).
A failing command stops the change.
A change may add no value typed by hand (typed.py: colors, text sizes, fonts, gaps, paddings, corners, effects): try lists
them, and apply refuses. A real exception is written in the change file with its reason: TYPED_OK = {"layer name": "reason"}.
apply refuses when the window has unsaved changes (comments aside), or when FILE or CHANGE changed
since the try. When a command fails, it stops, saves nothing, and says how to go back.
"""
import concurrent.futures, datetime, functools, hashlib, importlib.util, io, json, os, shutil, subprocess, sys, tempfile, zipfile
from contextlib import redirect_stdout
from PIL import Image, ImageChops

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live

BIGGEST, PIXELS = 16000, 40_000_000  # under the 16384 px a side of a PNG export; a picture of 160 MB at most
CELL, MARGIN, PIECE, SHEET = 32, 48, 1000, 3000  # pixels: grid of the diff, context around a change, tallest piece, tallest picture


class Headless:
    """A FigCraft session without a window, confined to one folder. call() answers as the window does."""

    def __init__(self, root):
        self.p = subprocess.Popen(["figcraft-cli", "mcp", "--headless", "--automation-read-root", root, "--automation-write-root", root],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.n = 0
        self.rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "change.py", "version": "1"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def send(self, message):
        self.p.stdin.write(json.dumps(message) + "\n")
        self.p.stdin.flush()

    def rpc(self, method, params):
        self.n += 1
        self.send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            line = self.p.stdout.readline()
            if not line:
                sys.exit("figcraft-cli mcp stopped")
            if (m := json.loads(line)).get("id") == self.n:
                return m

    def tool(self, name, args):
        r = self.rpc("tools/call", {"name": name, "arguments": args}).get("result", {})
        text = "".join(c.get("text", "") for c in r.get("content", []))
        try:
            value = json.loads(text)
        except ValueError:
            value = text
        return {"ok": "content" in r and not r.get("isError"), "result": value, "error": text}

    def call(self, command, params=None):
        return self.tool("run_command", {"command": command, "params": params or {}})

    def close(self):
        self.p.stdin.close()
        self.p.wait()


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def ids(value, keys):
    """The layer ids under KEYS, at any depth of a command's params or result."""
    out = set()
    if isinstance(value, dict):
        for k, v in value.items():
            if k in keys:
                out |= {int(x) for x in (v if isinstance(v, list) else [v]) if str(x).isdigit()}
            out |= ids(v, keys)
    elif isinstance(value, list):
        for v in value:
            out |= ids(v, keys)
    return out


def run(change, raw, named=None):
    """Run CHANGE (go(call), or a .json list of commands) with raw (the window or a session). Returns (commands done, error or None).
    NAMED, a set, receives the ids the change names: the layers its commands target and the ones they create."""
    done = [0]

    def call(command, params=None):
        r = raw(command, params or {})
        if not r.get("ok"):
            raise RuntimeError(f"{command} {json.dumps(params, ensure_ascii=False)[:300]} -> {r.get('error') or r}")
        done[0] += 1
        if named is not None:
            named.update(ids(params, ("id", "ids", "parent")) | ids(r.get("result"), ("id",)))
        return r.get("result")

    try:
        if change.endswith(".json"):
            for step in json.load(open(change)):
                call(step["command"], step.get("params"))
        else:
            spec = importlib.util.spec_from_file_location("change", change)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.go(call)
    except Exception as e:  # a failing command, or an error in the change's own code
        return done[0], f"{type(e).__name__}: {e}"
    return done[0], None


@functools.lru_cache(maxsize=8)
def _frames(path, mtime):
    return frames_uncached(path)


def frames(path):
    """{page name: [(id, name, (x0, y0, x1, y1)) of each top-level layer]}, in page units; read once per version of the file."""
    return _frames(os.path.abspath(path), os.path.getmtime(path))


@functools.lru_cache(maxsize=8)
def _parts(path, mtime):
    nodes = json.loads(zipfile.ZipFile(path).read("document.json"))["nodes"]
    full = lambda n: {**nodes[str(n["source"])], **n} if "source" in n else n
    matrix = lambda n: n.get("transform", [1, 0, 0, 1, 0, 0])
    out = {}
    for page in (n for n in nodes.values() if n.get("type") == "page"):
        for top in page.get("children", []):
            pa, pb, pc, pd, pe, pf = matrix(full(nodes[str(top)]))
            out[top] = []
            for c in full(nodes[str(top)]).get("children", []):
                n = full(nodes[str(c)])
                a, b, cc, d, e, f = matrix(n)
                # the child's corners in its parent, then in the page
                pts = [(a * x + cc * y + e, b * x + d * y + f) for x in (0, n.get("width", 0)) for y in (0, n.get("height", 0))]
                pts = [(pa * x + pc * y + pe, pb * x + pd * y + pf) for x, y in pts]
                xs, ys = zip(*pts)
                out[top].append((c, n.get("name", ""), (min(xs), min(ys), max(xs), max(ys))))
    return out


def box_of(path, page, i):
    """The box in page units of I: a top-level layer of PAGE, or a direct child of one (None: not there)."""
    tops = frames(path).get(page, [])
    found = next((b for j, _, b in tops if j == i), None)
    if found is None:
        parts = _parts(os.path.abspath(path), os.path.getmtime(path))
        found = next((b for t, _, _ in tops for j, _, b in parts.get(t, []) if j == i), None)
    return found


def too_large(box):
    w, h = box[2] - box[0], box[3] - box[1]
    return max(w, h) > BIGGEST or w * h > PIXELS


def frames_uncached(path):
    """{page name: [(id, name, (x0, y0, x1, y1)) of each top-level layer]}, in page units."""
    nodes = json.loads(zipfile.ZipFile(path).read("document.json"))["nodes"]
    out = {}
    for page in (n for n in nodes.values() if n.get("type") == "page"):  # layers inside an instance have no type
        out[page["name"]] = []
        for c in page.get("children", []):
            n = nodes[str(c)]
            if "source" in n:  # an instance is saved with its position only: its name and size are its main's
                n = {**nodes[str(n["source"])], **n}
            a, b, cc, d, e, f = n.get("transform", [1, 0, 0, 1, 0, 0])
            xs, ys = zip(*[(a * x + cc * y + e, b * x + d * y + f) for x in (0, n["width"]) for y in (0, n["height"])])
            out[page["name"]].append((c, n["name"], (min(xs), min(ys), max(xs), max(ys))))
    return out


def layers(path):
    """{id: (name, parent id or None, (x, y, width, height) in its parent, children ids)} of every layer and page, an instance's copies included."""
    nodes = json.loads(zipfile.ZipFile(path).read("document.json"))["nodes"]

    def full(n):  # a copy in an instance is saved with what it changes only: the rest is its source's
        return {**full(nodes[str(n["source"])]), **n} if "source" in n else n
    out = {}
    for k, n in nodes.items():
        n = full(n)
        t = n.get("transform", [1, 0, 0, 1, 0, 0])
        out[int(k)] = (n.get("name", ""), n.get("parent"), (t[4], t[5], n.get("width", 0), n.get("height", 0)), n.get("children", []))
    return out


def unasked(before, after, named, link):
    """Lines, in words, of the layers that moved or changed size in their parent while the change didn't name them.
    The siblings that only follow a neighbor's new size make one line; the others are grouped by name, parent and move."""
    a, b = layers(before), layers(after)
    delta = {i: tuple(round(q - p, 2) for p, q in zip(a[i][2], b[i][2])) for i in b if i in a and a[i][1] == b[i][1] is not None}
    moved = {i: d for i, d in delta.items() if any(d) and i not in named}
    follow = []
    for i, (_, _, dw, dh) in sorted(delta.items()):
        kids = b[b[i][1]][3]
        later = kids[kids.index(i) + 1:] if i in kids else []
        for axis, grow, size, where in ((1, dh, "height", "below"), (0, dw, "width", "right of")):
            shift = tuple(grow if k == axis else 0 for k in range(4))
            if grow and (f := [j for j in later if moved.get(j) == shift]):
                for j in f:
                    del moved[j]
                follow.append(f"{len(f)} layers {where} [{b[i][0]}]({link(i)}) follow its new {size}: {'xy'[axis]} {grow:+g}")
    groups = {}
    for i, d in moved.items():
        groups.setdefault((b[i][0], b[b[i][1]][0], d), []).append(i)
    lines = []
    for (name, parent, d), group in sorted(groups.items(), key=lambda g: (-len(g[1]), g[0][0])):
        what = ", ".join(f"{k} {v:+g}" for k, v in zip("xywh", d) if v)
        where = " ".join(f"[{k + 1}]({link(i)})" for k, i in enumerate(sorted(group)[:10])) + (" …" if len(group) > 10 else "")
        lines.append(f"{len(group)} × {name}, in {parent}: {what} ({where})")
    return lines + follow


def changes(before, after):
    """({page name: [ids of the top-level layers whose content differs]}, {top-level id: its direct children that differ,
    or None when the layer itself differs}), read from the documents.
    An instance looks like its main: a change in the main touches the frames of its instances too."""
    a, b = (json.loads(zipfile.ZipFile(p).read("document.json"))["nodes"] for p in (before, after))
    nodes = {**a, **b}
    changed = {k for k in nodes if a.get(k) != b.get(k) and nodes[k].get("type") != "page"}
    while more := {k for k, n in nodes.items() if str(n.get("source")) in changed} - changed:
        changed |= more
    out, inner = {}, {}
    for k in changed:
        doc, child = b if k in b else a, None
        while (p := doc[k].get("parent")) is not None and doc[str(p)].get("type") != "page":
            k, child = str(p), k
        if p is None:
            continue
        if int(k) not in out.setdefault(doc[str(p)]["name"], []):
            out[doc[str(p)]["name"]].append(int(k))
        mine = lambda d: {f: v for f, v in d.get(k, {}).items() if f != "children"}
        if child is None and (k not in a or k not in b or mine(a) != mine(b)
                              or set(a[k].get("children", [])) == set(b[k].get("children", []))):  # itself, or only an order of children
            inner[int(k)] = None
        elif inner.get(int(k), set()) is not None and child is not None:
            inner.setdefault(int(k), set()).add(int(child))
    return {page: sorted(ids) for page, ids in out.items() if ids}, inner


def touched(before, after):
    """{page name: [ids of the top-level layers whose content differs between the two files]}."""
    return changes(before, after)[0]


def shot(path, page, i, out):
    """The layer I (top-level, or a direct child of one) alone as a picture, the page units of its top-left corner, and its scale
    (below 1 when the layer is wider or taller than the largest picture); (None, None, 1) when the file has no such layer.
    A layer that can't be rendered stops with RuntimeError: never read as "nothing changed"."""
    box = box_of(path, page, i)
    if box is None:
        return None, None, 1
    w, h = box[2] - box[0], box[3] - box[1]
    scale = min(1, BIGGEST / max(w, h, 1), (PIXELS / max(w * h, 1)) ** .5)  # a larger layer is drawn smaller
    r = subprocess.run(["figcraft-cli", "export", path, "--page", page, "--node", str(i), "--scale", f"{scale:.6f}", "-o", out],
                       capture_output=True, text=True)
    if not os.path.exists(out):
        raise RuntimeError(f"cannot render layer {i} on {page}: {(r.stderr or r.stdout).strip()[:200]}")
    img = Image.open(out).convert("RGBA")
    os.remove(out)
    return img, (box[0], box[1]), min(scale, img.width / w if w else 1, img.height / h if h else 1)


def areas(a, b):
    """The changed areas between two pictures of the same size, grouped, with some context around."""
    diff = ImageChops.difference(a, b)
    if not diff.getbbox(alpha_only=False):
        return []
    w, h = a.size
    cells = {(x, y) for y in range(0, h, CELL) for x in range(0, w, CELL)
             if diff.crop((x, y, x + CELL, y + CELL)).getbbox(alpha_only=False)}
    found = []
    while cells:
        stack, group = [cells.pop()], []
        while stack:
            x, y = stack.pop()
            group.append((x, y))
            for near in [(x + i * CELL, y + j * CELL) for i in range(-2, 3) for j in range(-2, 3)]:
                if near in cells:
                    cells.remove(near)
                    stack.append(near)
        xs, ys = [x for x, _ in group], [y for _, y in group]
        found.append((max(min(xs) - MARGIN, 0), max(min(ys) - MARGIN, 0), min(max(xs) + CELL + MARGIN, w), min(max(ys) + CELL + MARGIN, h)))
    return sorted(found, key=lambda r: (r[1], r[0]))


def compared(before, after, where, inner):
    """{page: [ids to render]}: each touched top-level layer, or, for one too large for a picture whose own properties
    didn't change, its direct children that differ, each at full size."""
    out = {}
    for page, ids in where.items():
        for i in ids:
            boxes = [b for b in (box_of(before, page, i), box_of(after, page, i)) if b]
            parts = inner.get(i)
            out.setdefault(page, []).extend(sorted(parts) if parts and any(too_large(b) for b in boxes) else [i])
    return out


def pictures(before, after, out, where):
    """Compare the layers of WHERE ({page: [ids]}) in two files, each layer rendered alone.
    Writes after-ID.png and changes-N.png into OUT. Returns ({page: [areas in page units]}, the pictures)."""
    changed, rows, small = {}, [], []
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [(page, i) for page, ids in sorted(where.items()) for i in ids]
        both = lambda job: (shot(before, *job, f"{tmp}/b{job[1]}.png"), shot(after, *job, f"{tmp}/a{job[1]}.png"))
        with concurrent.futures.ThreadPoolExecutor(4) as pool:  # each export reads the whole file: 4 at a time, 4 in memory
            for k in range(0, len(jobs), 4):
                for (page, i), ((a, oa, sa), (b, ob, sb)) in zip(jobs[k:k + 4], pool.map(both, jobs[k:k + 4])):
                    if b:
                        b.save(f"{out}/after-{i}.png")
                    if not a and not b:
                        continue
                    if min(sa, sb) < 1:
                        small.append(f"{page} {i} (at {min(sa, sb):.2f})")
                    # both on one canvas, at the smaller scale, its corner at the top-left of the two
                    s = min(sa, sb)
                    fit = lambda img, sc: img if sc == s else img.resize((max(1, round(img.width * s / sc)), max(1, round(img.height * s / sc))))
                    a, b = (fit(img, sc) if img else None for img, sc in ((a, sa), (b, sb)))
                    corners = [o for o in (oa, ob) if o]
                    x0, y0 = min(o[0] for o in corners), min(o[1] for o in corners)
                    at = lambda o: (round((o[0] - x0) * s), round((o[1] - y0) * s))
                    w = max(at(o)[0] + img.width for o, img in ((oa, a), (ob, b)) if img)
                    h = max(at(o)[1] + img.height for o, img in ((oa, a), (ob, b)) if img)
                    ca, cb = (Image.new("RGBA", (w, h)) for _ in "ab")
                    for canvas, o, img in ((ca, oa, a), (cb, ob, b)):
                        if img:
                            canvas.paste(img, at(o))
                    found = areas(ca, cb)
                    changed.setdefault(page, []).extend((l / s + x0, t / s + y0, r / s + x0, btm / s + y0) for l, t, r, btm in found)
                    for l, t, r, btm in found:
                        for top in range(t, btm, PIECE):  # a tall area is cut into pieces that stay readable
                            box = (l, top, r, min(top + PIECE, btm))
                            rows.append((ca.crop(box), cb.crop(box)))
    sheets, sheet = [], []
    for row in rows + [None]:
        if row is None or sheet and sum(r[0].height + 24 for r in sheet) + row[0].height > SHEET:
            if sheet:
                width = max(a.width + b.width for a, b in sheet) + 24
                img = Image.new("RGBA", (width, sum(a.height + 24 for a, _ in sheet) - 24), (128, 128, 128, 255))
                y = 0
                for a, b in sheet:
                    for x, i in ((0, a), (a.width + 24, b)):
                        img.paste(Image.alpha_composite(Image.new("RGBA", i.size, "white"), i), (x, y))
                    y += a.height + 24
                sheets.append(f"{out}/changes-{len(sheets) + 1}.png")
                img.convert("RGB").save(sheets[-1])
            sheet = []
        if row:
            sheet.append(row)
    if small:
        print("compared smaller than full size (too large for one picture), small differences may not show:", ", ".join(small))
    return changed, sheets


def new_overlaps(before, after, where, link):
    """Lines, in words, of the visible top-level layers on top of each other in AFTER and not in BEFORE, one of them touched."""
    def pairs(path):
        nodes = json.loads(zipfile.ZipFile(path).read("document.json"))["nodes"]
        out = {}
        for page, layers in frames(path).items():
            shown = [(i, n, b) for i, n, b in layers if nodes[str(i)].get("visible") is not False]
            for k, (i, ni, (ax0, ay0, ax1, ay1)) in enumerate(shown):
                for j, nj, (bx0, by0, bx1, by1) in shown[k + 1:]:
                    w, h = min(ax1, bx1) - max(ax0, bx0), min(ay1, by1) - max(ay0, by0)
                    if w > 1 and h > 1:  # check.TOL
                        out[(page, *sorted((i, j)))] = (ni, nj, i, j, w, h)
        return out
    was, ids = pairs(before), {i for v in where.values() for i in v}
    return [f"[{ni}]({link(i)}) is on top of [{nj}]({link(j)}) by {w:g} × {h:g}, on {page}"
            for (page, *_), (ni, nj, i, j, w, h) in sorted(pairs(after).items())
            if (page, *sorted((i, j))) not in was and (i in ids or j in ids)]


def typed_by_hand(change, before, after):
    """The lines to print, and how many typed values the change adds without a reason."""
    import typed
    ok = {}
    if change.endswith(".py"):
        spec = importlib.util.spec_from_file_location("change", change)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        ok = getattr(module, "TYPED_OK", {})
    bad, excused, missing = typed.added(typed.load(before), typed.load(after), ok)
    say = lambda rows: [f"- {kind} {value} × {len(i)}{': ' + why if why else ''} (layers {', '.join(i[:4])}{'…' if len(i) > 4 else ''})" for kind, value, why, i in rows]
    lines = []
    if bad:
        lines += ["TYPED BY HAND, apply will refuse: link each to a variable or a style. None fits: use the nearest, or ask the user before adding one"] + say(bad)
    if excused:
        lines += ["typed by hand with a reason (tell the user):"] + say(excused)
    if missing:
        lines += ["no variable or style in the file for: " + ", ".join(kind for kind, *_ in missing)]
    return lines, sum(len(b[3]) for b in bad)


def rehearse(change, file):
    change, file = os.path.abspath(change), os.path.abspath(os.path.expanduser(file))
    out = os.path.splitext(change)[0] + ".try"
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    copy = os.path.join(out, "copy.figcraft")
    shutil.copy2(file, copy)
    s = Headless(out)
    try:
        if not (r := s.tool("open_file", {"path": copy}))["ok"]:
            sys.exit(f"cannot open the copy: {r['error']}")
        named = set()
        done, err = run(change, s.call, named)
        if err:
            sys.exit(f"the try stopped after {done} commands: {err}")
        if not (r := s.tool("save_file", {"path": copy}))["ok"]:
            sys.exit(f"cannot save the copy: {r['error']}")
    finally:
        s.close()
    where, inner = changes(file, copy)
    parts = compared(file, copy, where, inner)
    changed, sheets = pictures(file, copy, out, parts)
    moves = unasked(file, copy, named, lambda i: live.url(file, i))
    lines, typed = typed_by_hand(change, file, copy)
    covers = new_overlaps(file, copy, where, lambda i: live.url(file, i))
    json.dump({"typed": typed, "file": file, "file_sha": sha(file), "change_sha": sha(change), "changed": changed, "touched": where, "compared": parts,
               "overlaps": covers, "unasked": moves}, open(f"{out}/state.json", "w"), indent=1)
    if covers:
        print("NEW OVERLAP, apply will refuse: the change puts a frame on top of another. Make room first (Kit.make_room):")
        for line in covers:
            print("-", line)
    print(done, "commands on a copy. Changed:", ", ".join(f"{p} ({len(ids)} frames, {len(changed.get(p, []))} areas that look different)"
                                                          for p, ids in where.items()) or "nothing")
    for p in sheets:
        print("picture (before | after):", p)
    say_unasked(moves)
    print(*lines, sep="\n")
    # here: check.py imports this file. By its path: a change file may have put another copy of the skill first on sys.path
    spec = importlib.util.spec_from_file_location("check", os.path.join(os.path.dirname(os.path.abspath(__file__)), "check.py"))
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    touched_ids = [i for page, ids in where.items() for i in ids if any(j == i for j, _, _ in frames(copy).get(page, []))]
    if touched_ids:  # the links open the user's file: a layer the change adds is there only after apply
        print("checks of the changed frames (on the copy):")
        print(check.report(copy, touched_ids, link=file))
    return changed, sheets


def say_unasked(moves):
    if moves:
        print("moved without being asked (the change didn't name these layers; look at them):")
        for line in moves:
            print("-", line)


def apply(change, file, raw=None, backups=live.BACKUPS):
    change, file = os.path.abspath(change), os.path.abspath(os.path.expanduser(file))
    out = os.path.splitext(change)[0] + ".try"
    try:
        state = json.load(open(f"{out}/state.json"))
    except FileNotFoundError:
        sys.exit(f"no try for this change: run `change.py try {change} {file}` first")
    if state["file"] != file:
        sys.exit(f"the try was made on {state['file']}, not on {file}")
    if sha(file) != state["file_sha"]:
        sys.exit(f"{file} changed since the try. Nothing was done: run the try again.")
    if sha(change) != state["change_sha"]:
        sys.exit(f"{change} changed since the try. Nothing was done: run the try again.")
    if state.get("overlaps"):
        sys.exit(f"{len(state['overlaps'])} new overlaps in this change (listed by the try). Nothing was done: make room, then try again.")
    if state.get("typed", 1):
        sys.exit(f"{state.get('typed', 'unknown')} values typed by hand in this change (listed by the try). Nothing was done: link them, or give the reason in TYPED_OK.")
    raw = raw or live.connect(file)
    other = [c for c in live.unsaved(raw) if not live.is_comment(c)]
    if other:
        for c in other:
            print("unsaved:", json.dumps(c, ensure_ascii=False)[:300])
        sys.exit(f"{len(other)} unsaved changes in the window (above). Nothing was done: ask the user to save (Ctrl+S) or undo them, then try again.")
    os.makedirs(backups, exist_ok=True)
    backup = os.path.join(backups, f"{os.path.basename(file)[:-len('.figcraft')]}-{datetime.datetime.now():%Y%m%d-%H%M%S}.figcraft")
    shutil.copy2(file, backup)
    print("backup:", backup)
    done, err = run(change, raw)
    if err:
        sys.exit(f"STOPPED after {done} commands, nothing saved: {err}\n"
                 f"To go back: undo {done} times in the window (Ctrl+Z), or close the file without saving. "
                 f"The file on disk is as it was; a copy is in {backup}")
    if not (r := raw("file.save", {})).get("ok"):
        sys.exit(f"{done} commands done, but the save failed: {r}. Backup: {backup}")
    print(done, "commands done, saved")
    differ = []
    with tempfile.TemporaryDirectory() as tmp:
        for page, ids in state.get("compared", {}).items():
            for i in ids:
                now, _, _ = shot(file, page, i, f"{tmp}/p.png")
                was = f"{out}/after-{i}.png"
                was = Image.open(was).convert("RGBA") if os.path.exists(was) else None
                if (now is None) != (was is None) or now and (now.size != was.size or ImageChops.difference(now, was).getbbox(alpha_only=False)):
                    differ.append(f"{page} {i}")
        for page, ids in state.get("touched", {}).items():
            names = {j: n for j, n, _ in frames(file).get(page, [])}
            for i in ids:
                if i in names:
                    print(f"[{names[i]}]({live.url(file, i)})")
    say_unasked(state.get("unasked"))
    if differ:
        sys.exit(f"saved, but NOT the same picture as the try on: {', '.join(differ)}. Look before going on; backup: {backup}")
    print("same picture as the try")


def check():
    """Invented data, no window: a small file, a change, and every refusal of apply."""
    with tempfile.TemporaryDirectory() as t:
        file, change, backups = f"{t}/small.figcraft", f"{t}/change.py", f"{t}/backups"
        s = Headless(t)
        for name, y in (("Top", 0), ("Bottom", 3000)):  # a tall page: the picture must show the top only
            assert s.call("node.create", {"type": "frame", "name": name, "x": 0, "y": y, "width": 300, "height": 200})["ok"]
        # an instance: the copies of its layers are saved without a type
        inner = s.call("node.create", {"type": "frame", "name": "Chip", "x": 600, "y": 0, "width": 60, "height": 30})["result"]["id"]
        s.call("node.create", {"type": "frame", "name": "Chip dot", "parent": inner, "x": 610, "y": 5, "width": 10, "height": 10})
        main = s.call("component.create", {"ids": [inner]})["result"]["id"]
        assert s.call("instance.create", {"component": main, "x": 600, "y": 3000})["ok"]
        assert s.tool("save_file", {"path": file})["ok"]
        s.close()
        open(change, "w").write('def go(call):\n'
                                '    i = call("node.create", {"type": "frame", "name": "Dot", "parent": 2, "x": 20, "y": 20, "width": 40, "height": 40})["id"]\n'
                                '    call("node.set", {"ids": [i], "fill": "#ff0000"})\n')
        before = sha(file)

        def quiet(f, *a, **k):
            """Run f; return (its output, its exit message or None)."""
            buf = io.StringIO()
            with redirect_stdout(buf):
                try:
                    f(*a, **k)
                except SystemExit as e:
                    return buf.getvalue(), str(e.code)
            return buf.getvalue(), None

        printed, err = quiet(rehearse, change, file)
        assert err is None, err
        assert "checks of the changed frames" in printed and printed.rstrip().endswith("no fault"), printed
        assert "without being asked" not in printed, "nothing moved unasked: no list"
        changed, sheets = json.load(open(f"{t}/change.try/state.json"))["changed"], os.listdir(f"{t}/change.try")
        assert sha(file) == before, "the try touched the file"
        assert list(changed) == ["Page 1"] and len(changed["Page 1"]) == 1, changed
        l, top, r, btm = changed["Page 1"][0]
        assert 0 <= l < 20 and 0 <= top < 20 and 60 < r <= 300 and 60 < btm < 200, "the area is around the dot only"
        pic = Image.open(f"{t}/change.try/changes-1.png")
        assert pic.height < 300 and "changes-2.png" not in sheets, "only the changed area, not the whole page"

        def window(unsaved=(), fail_at=None, file=file):
            """A fake window: a session on FILE itself, with chosen unsaved changes and a command that fails."""
            s, log = Headless(t), {"saved": False, "n": 0}
            s.tool("open_file", {"path": file})

            def raw(command, params):
                if command == "collab.diff":
                    return {"ok": True, "result": {"changes": list(unsaved)}}
                if command == "file.save":
                    log["saved"] = True
                    return s.tool("save_file", {"path": file})
                log["n"] += 1
                return {"ok": False, "error": "boom"} if log["n"] == fail_at else s.call(command, params)
            return s, raw, log

        # a try lists the faults of the frames it changed, the others aside
        bad = f"{t}/bad.py"
        open(bad, "w").write('def go(call):\n'
                             '    call("node.create", {"type": "rectangle", "name": "Wide", "parent": 3, "x": 250, "y": 20, "width": 100, "height": 40})\n')
        printed, err = quiet(rehearse, bad, file)
        assert err is None and "[Wide](" in printed and "goes out of [Bottom](" in printed and "1 faults" in printed, (printed, err)
        assert "Key `out" in printed and "[Top](" not in printed and sha(file) == before, printed

        # the same change as a .json list of commands: the same file, the same changed areas as go()
        doc = lambda name: json.loads(zipfile.ZipFile(f"{t}/{name}.try/copy.figcraft").read("document.json"))
        dot = next(int(i) for i, n in doc("change")["nodes"].items() if n.get("name") == "Dot")
        listed = f"{t}/listed.json"
        json.dump([{"command": "node.create", "params": {"type": "frame", "name": "Dot", "parent": 2, "x": 20, "y": 20, "width": 40, "height": 40}},
                   {"command": "node.set", "params": {"ids": [dot], "fill": "#ff0000"}}], open(listed, "w"))
        printed, err = quiet(rehearse, listed, file)
        assert err is None and printed.startswith("2 commands"), (printed, err)
        assert doc("listed")["nodes"] == doc("change")["nodes"], "a .json change differs from its go()"
        assert json.load(open(f"{t}/listed.try/state.json"))["changed"] == changed

        # what moved without being asked: siblings that follow a taller neighbor in an auto layout make one line,
        # the copies of an icon moved in its component another; the layers the change names are not listed
        card = f"{t}/card.figcraft"
        s = Headless(t)
        new = lambda **p: s.call("node.create", p)["result"]["id"]
        box = new(type="frame", name="Card", x=0, y=0, width=300, height=400, props={"layout": "vertical"})
        head = new(type="frame", name="Card head", parent=box, width=300, height=50)
        for n in ("Body", "Foot"):
            new(type="frame", name=n, parent=box, width=300, height=50)
        btn = new(type="frame", name="Btn", x=600, y=0, width=60, height=30)
        icon = new(type="rectangle", name="Icon", parent=btn, x=5, y=5, width=10, height=10)
        main = s.call("component.create", {"ids": [btn]})["result"]["id"]
        copies = [s.call("instance.create", {"component": main, "x": 600, "y": y})["result"]["id"] for y in (100, 200)]
        assert s.tool("save_file", {"path": card})["ok"]
        s.close()
        copies = [layers(card)[i][3][0] for i in copies]  # the copy of Icon in each instance
        moves = f"{t}/moves.py"
        open(moves, "w").write('def go(call):\n'
                               f'    call("node.set", {{"ids": [{head}], "height": 66}})\n'
                               f'    call("node.set", {{"ids": [{icon}], "x": 13}})\n')
        url = lambda i: live.url(card, i)
        expected = [f"2 × Icon, in Btn: x +8 ([1]({url(copies[0])}) [2]({url(copies[1])}))",
                    f"2 layers below [Card head]({url(head)}) follow its new height: y +16"]
        printed, err = quiet(rehearse, moves, card)
        assert err is None and json.load(open(f"{t}/moves.try/state.json"))["unasked"] == expected, (printed, err)
        assert "moved without being asked" in printed and all(f"- {line}" in printed for line in expected), printed
        s, raw, log = window(file=card)
        printed, err = quiet(apply, moves, card, raw, f"{t}/backups-card")
        s.close()
        assert err is None and all(f"- {line}" in printed for line in expected), (printed, err)

        # unsaved changes in the window: refused, shown, nothing done
        padding = {"set": {"id": 2, "prop": "paddingTop", "value": 8}}
        comment = {"put": {"entry": {"comment": {"text": "hi"}}}}
        s, raw, log = window(unsaved=[padding, comment])
        printed, err = quiet(apply, change, file, raw, backups)
        s.close()
        assert err and "1 unsaved" in err and "paddingTop" in printed, (printed, err)
        assert not log["saved"] and log["n"] == 0 and not os.path.exists(backups) and sha(file) == before

        # the file changed since the try: refused
        shutil.copy2(file, f"{t}/keep")
        open(file, "ab").write(b"\0")
        s, raw, log = window()
        printed, err = quiet(apply, change, file, raw, backups)
        s.close()
        shutil.copy2(f"{t}/keep", file)
        assert err and "changed since the try" in err and log["n"] == 0 and not log["saved"], (printed, err)

        # a command fails: stop, save nothing, say how to go back
        s, raw, log = window(fail_at=2)
        printed, err = quiet(apply, change, file, raw, backups)
        s.close()
        assert err and "STOPPED after 1" in err and "Ctrl+Z" in err and backups in err, (printed, err)
        assert not log["saved"] and sha(file) == before

        # all is well: saved, the same picture as the try, a link to the changed frame
        s, raw, log = window()
        printed, err = quiet(apply, change, file, raw, backups)
        s.close()
        assert err is None and log["saved"] and sha(file) != before, (printed, err)
        assert "same picture as the try" in printed and f"[Top]({live.url(file, 2)})" in printed and "Bottom" not in printed, printed
        # a change file that puts another folder first on sys.path: the try still runs the check.py beside it
        os.makedirs(f"{t}/other")
        open(f"{t}/other/check.py", "w").write("def report(*a, **k):\n    return 'OTHER CHECK'\n")
        open(f"{t}/pathy.py", "w").write(f"import sys\nsys.path.insert(0, {t + '/other'!r})\n" + open(change).read())
        sys.modules.pop("check", None)  # as in a new process: no check loaded yet
        printed, err = quiet(rehearse, f"{t}/pathy.py", file)
        sys.path.remove(f"{t}/other")
        assert err is None and "OTHER CHECK" not in printed and printed.rstrip().endswith("no fault"), (printed, err)

        # a page wider than the largest picture (16384 px): the change and its overlap are found where they are
        wide = f"{t}/wide.figcraft"
        s = Headless(t)
        ids = {n: s.call("node.create", {"type": "frame", "name": n, "x": x, "y": 0, "width": 300, "height": 200})["result"]["id"]
               for n, x in (("Left", 0), ("Far", 30000), ("Next", 30400))}
        assert s.tool("save_file", {"path": wide})["ok"]
        s.close()
        grow = f"{t}/grow.py"
        open(grow, "w").write(f'def go(call):\n    call("node.set", {{"ids": [{ids["Far"]}], "props": {{"width": 600}}}})\n')
        printed, err = quiet(rehearse, grow, wide)
        state = json.load(open(f"{t}/grow.try/state.json"))
        assert err is None and printed.startswith("NEW OVERLAP") and "[Far](" in printed.splitlines()[1] and "[Next](" in printed.splitlines()[1], printed
        assert state["touched"] == {"Page 1": [ids["Far"]]} and len(state["overlaps"]) == 1, state
        assert all(29900 < l and r < 30800 for l, _, r, _ in state["changed"]["Page 1"]), state["changed"]
        assert "is on top of the frame [Next](" in printed, "check.py runs on the changed frame"
        s, raw, log = window(file=wide)
        printed, err = quiet(apply, grow, wide, raw, f"{t}/backups-wide")
        s.close()
        assert err and "1 new overlaps" in err and log["n"] == 0 and not log["saved"], (printed, err)
        roomy = f"{t}/roomy.py"
        open(roomy, "w").write("from kit import Kit\n"
                               "def go(call):\n"
                               f"    k = Kit(call)\n    w = k.get({ids['Far']})['width']\n"
                               f"    call('node.set', {{'ids': [{ids['Far']}], 'props': {{'width': 600}}}})\n"
                               f"    assert k.make_room({ids['Far']}, w) == [{ids['Next']}]\n")
        printed, err = quiet(rehearse, roomy, wide)
        assert err is None and "NEW OVERLAP" not in printed and not json.load(open(f"{t}/roomy.try/state.json"))["overlaps"], (printed, err)
        assert layers(f"{t}/roomy.try/copy.figcraft")[ids["Next"]][2][0] == 30700, "Next moved right by the growth"
        s = Headless(t)
        col = {n: s.call("node.create", {"type": "frame", "name": n, "x": x, "y": y, "width": 300, "height": 200})["result"]["id"]
               for n, x, y in (("Top", 0, 0), ("Under", 0, 300), ("Aside", 1000, 300))}
        assert s.tool("save_file", {"path": f"{t}/column.figcraft"})["ok"]
        s.close()
        open(f"{t}/taller.py", "w").write("from kit import Kit\n"
                                          "def go(call):\n"
                                          f"    k = Kit(call)\n    b = k.get({col['Top']})\n"
                                          f"    call('node.set', {{'ids': [{col['Top']}], 'props': {{'height': 400}}}})\n"
                                          f"    assert k.make_room({col['Top']}, b['width'], b['height']) == [{col['Under']}]\n")
        printed, err = quiet(rehearse, f"{t}/taller.py", f"{t}/column.figcraft")
        assert err is None and "NEW OVERLAP" not in printed, (printed, err)
        moved = layers(f"{t}/taller.try/copy.figcraft")
        assert moved[col["Under"]][2][:2] == (0, 500) and moved[col["Aside"]][2][:2] == (1000, 300), "Under moved down, Aside stayed"
        # a frame taller than the largest picture: drawn smaller, its change still found, and said so
        s = Headless(t)
        tall = s.call("node.create", {"type": "frame", "name": "Tall", "x": 0, "y": 0, "width": 400, "height": 20000})["result"]["id"]
        assert s.tool("save_file", {"path": f"{t}/tall.figcraft"})["ok"]
        s.close()
        open(f"{t}/low.py", "w").write('def go(call):\n'
                                       f'    i = call("node.create", {{"type": "rectangle", "name": "Low", "parent": {tall}, "x": 50, "y": 19000, "width": 200, "height": 200}})["id"]\n'
                                       '    call("node.set", {"ids": [i], "fill": "#ff0000"})\n')
        printed, err = quiet(rehearse, f"{t}/low.py", f"{t}/tall.figcraft")
        found = json.load(open(f"{t}/low.try/state.json"))["changed"]
        state = json.load(open(f"{t}/low.try/state.json"))
        low = state["compared"]["Page 1"]
        assert err is None and "compared smaller" not in printed and "1 areas that look different" in printed, (printed, err)
        assert len(low) == 1 and low[0] != tall, "only the new child is rendered, at full size"
        assert any(18900 < top < 19050 for _, top, _, _ in found["Page 1"]), found
        s, raw, log = window(file=f"{t}/tall.figcraft")
        printed, err = quiet(apply, f"{t}/low.py", f"{t}/tall.figcraft", raw, f"{t}/backups-tall")
        s.close()
        assert err is None and "same picture as the try" in printed and f"[Tall](" in printed, (printed, err)
        # the large frame's own fill changes: the whole frame, smaller, and said so
        open(f"{t}/paint.py", "w").write(f'def go(call):\n    call("node.set", {{"ids": [{tall}], "fill": "#00ff00"}})\n')
        printed, err = quiet(rehearse, f"{t}/paint.py", f"{t}/tall.figcraft")
        assert err is None and "compared smaller than full size" in printed, (printed, err)
        assert json.load(open(f"{t}/paint.try/state.json"))["compared"] == {"Page 1": [tall]}
    print("ok")


def main(a):
    if a == ["--check"]:
        check()
    elif len(a) == 3 and a[0] in ("try", "apply"):
        (rehearse if a[0] == "try" else apply)(a[1], a[2])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
