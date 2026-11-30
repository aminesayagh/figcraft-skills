#!/usr/bin/env python3
"""Work in the open FigCraft window (control port 47800).

  live.py status FILE                  unsaved changes and open comments
  live.py call FILE COMMAND [JSON]     one command
  live.py apply commands.json FILE     back up FILE, run every command, save; stops at the first error, unsaved

Every command names FILE: without it, FigCraft uses the tab in front, which may be another file.
"""
import datetime, glob, json, os, shutil, socket, sys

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
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
