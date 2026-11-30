# What we learned about FigCraft

FigCraft 0.19.0, alpha, on WSL2 (Ubuntu). Checked on 2026-11-30, unless it says otherwise. Another version may differ.

## The window and the CLI

* `figcraft --control 47800 FILE` opens the window with a control channel, on this machine only. `live.py` speaks to it.
* Every control request must name the file: `"document": PATH`, next to `command`. Without it, the tab in front gets the command. This went wrong once, when another tab was opened.
* Never write a file with the CLI while the window has it open: they become two versions.
* `collab.diff {"against":"saved"}` lists the unsaved changes. Unsaved comments are only in the window (`comment.list`).
* `figcraft-cli run` applies a whole script as one step, or nothing.
* `figcraft-cli convert a.fig b.figcraft` reads a local copy from Figma. Prototype links and Plus Jakarta Sans were kept in the one file tried.
* WSL draws with the processor: the window may be slow.

## The file

* A `.figcraft` is a zip: `document.json`, `images/` (named by hash), `versions/`, `thumbnail.png`.
* `document.json`: `nodes` (flat, by id), `pages`, `styles`, `variables` (`collections` with modes, then `variables` with one value per mode), `comments`.
* An instance has `component`, the id of its main; the layers inside have `source`. A variant is a component inside a `componentSet`, named `Property=Value`.
* A linked layer has `bound`: field → id of the variable. A frame with a mode has `var_modes`.
* The prototype start ("Flow") is stored on its page.

## Behavior

* Renaming a layer of a main component renames it in the copies that didn't change it.
* Instances follow the mode of the screen they are in.
* A layer at 90% linked to a variable at 90% becomes 81%: the transparency is applied twice.
* Deleting a variable keeps the color of its layers, and loses the link. Renaming one keeps the links.
* `page.add` moves the window to the new page. `object.moveToPage` wants the node id of the page.
* Some positions change by a rounding, and a few pixels on the edge of a text may change after a move (19 pixels seen). Not a mistake.
* Inter is drawn by FigCraft, but it is not installed on the machine: the handoff can't include its file.

## Not checked

* Playing the prototype after the changes.
* `section` layers.
* Aliases between variables: reported by the scripts, not handled.
