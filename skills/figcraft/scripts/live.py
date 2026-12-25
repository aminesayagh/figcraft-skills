#!/usr/bin/env python3
"""Work in the open FigCraft window (control port 47800).

  live.py status FILE                  unsaved changes and open comments
  live.py call FILE COMMAND [JSON]     one command
  live.py apply commands.json FILE     back up FILE, run every command, save; stops at the first error, unsaved
  live.py link FILE "NAME" [...]       Markdown links to the layers with these names, for the chat
  live.py show LINK                    go to the layer of a link, in the open window (a click on it does this)

A change written in Python (results read as it goes) goes through change.py instead: a try on a copy, then here.
Every command names FILE: without it, FigCraft uses the tab in front, which may be another file.
"""
import datetime, glob, json, os, shutil, socket, sys
from urllib.parse import parse_qs, quote, urlsplit

BACKUPS = os.path.expanduser("~/.local/share/figcraft-backups")


def connect(file, port=47800):
    tokens = [t for base in ("~/.config", "~/.local/share", "~/.local/state")
              for t in glob.glob(os.path.expanduser(base) + f"/**/control/{port}.token", recursive=True)]
    if not tokens:
        sys.exit("no control token: open the file with `figcraft --control 47800 FILE`")
    token, f, n = open(tokens[0]).read().strip(), socket.create_connection(("127.0.0.1", port), timeout=90).makefile("rw"), [0]

    file = os.path.abspath(os.path.expanduser(file))

    def call(command, params=None):
        n[0] += 1
        f.write(json.dumps({"id": n[0], "method": "engine.execute", "token": token,
                            "params": {"command": command, "params": params or {}, "document": file}}) + "\n")
        f.flush()
        r = json.loads(f.readline())
        if "no open document" in str(r.get("error")):
            sys.exit(f"{file} is not open in the window. Nothing was done.")
        return r
    call("page.list")  # stops here when FILE is not open
    return call


def unsaved(call):
    r = call("collab.diff", {"against": "saved"})
    if not r.get("ok"):
        sys.exit(f"cannot read the unsaved changes: {r}")
    return r["result"]["changes"]


def is_comment(change):
    return "comment" in (change.get("put") or {}).get("entry", {})


def apply(path, file):
    call = connect(file)
    other = [c for c in unsaved(call) if not is_comment(c)]
    if other:
        sys.exit(f"{len(other)} unsaved changes in the window. Ask the user to save (Ctrl+S). First: {str(other[0])[:300]}")
    os.makedirs(BACKUPS, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = os.path.join(BACKUPS, f"{os.path.basename(file)[:-len('.figcraft')]}-{stamp}.figcraft")
    shutil.copy2(file, backup)
    print("backup:", backup)
    steps = json.load(open(path))
    for i, s in enumerate(steps):
        r = call(s["command"], s["params"])
        if not r.get("ok"):
            sys.exit(f"STOPPED at step {i} of {len(steps)}, not saved: {s} -> {r}")
        if "page" in s and r["result"]["id"] != s["page"]:
            sys.exit(f"STOPPED at step {i}: the new page is {r['result']['id']}, expected {s['page']}. Not saved.")
    r = call("file.save")
    if not r.get("ok"):
        sys.exit(f"all steps done, but the save failed: {r}")
    print(len(steps), "steps done, saved")


def url(file, node):
    """A link to one layer. It names its file: a layer's number alone could match another tab's."""
    return f"figcraft://node/{node}?file={quote(os.path.abspath(os.path.expanduser(file)))}"


def link(file, names):
    """The largest layer of each name."""
    call = connect(file)
    for name in names:
        found = [n for i in call("node.find", {"name": name, "limit": 500})["result"]["ids"]
                 if (n := call("node.get", {"id": i})["result"])["name"] == name]
        best = max(found, key=lambda n: n["width"] * n["height"], default=None)
        print(f"[{name}]({url(file, best['id'])})" if best else f"{name}: no layer has this name")


def show(url):
    u = urlsplit(url)
    node, file = u.path.strip("/"), parse_qs(u.query).get("file", [""])[0]
    if u.scheme != "figcraft" or u.netloc != "node" or not node.isdigit() or not file.endswith(".figcraft"):
        sys.exit(f"not a link to a layer of a file: {url}")
    call = connect(file)
    # ponytail: window 0 is the main one; ask window.list if files are ever kept in several windows
    for command, params in (("file.open", {"path": file}), ("select.set", {"ids": [int(node)]}), ("view.zoomSelection", {}), ("window.focus", {"id": 0})):
        r = call(command, params)
        if not r.get("ok"):
            sys.exit(f"{command}: {r.get('error')}")


def main(a):
    if a[:1] == ["status"] and len(a) == 2:
        call = connect(a[1])
        ch = unsaved(call)
        print("unsaved:", len(ch), "of which comments:", sum(map(is_comment, ch)))
        for c in call("comment.list", {"page": "all", "filter": "open"})["result"]["comments"]:
            if not c.get("resolved"):
                print("open comment", c["id"], "|", c.get("frameName"), "|", c["text"], "|", [x["text"] for x in c.get("replies", [])])
    elif a[:1] == ["call"] and len(a) in (3, 4):
        print(json.dumps(connect(a[1])(a[2], json.loads(a[3]) if len(a) == 4 else {}), ensure_ascii=False))
    elif a[:1] == ["apply"] and len(a) == 3:
        apply(a[1], a[2])
    elif a[:1] == ["link"] and len(a) > 2:
        link(a[1], a[2:])
    elif a[:1] == ["show"] and len(a) == 2:
        show(a[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
