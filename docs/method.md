# How a change is made

1. **Read.** `live.py status FILE`: unsaved work stops everything. Open comments are read, replies too.
2. **Copy** the saved file. The scripts read the copy.
3. **Plan.** A script proposes. Claude corrects the few wrong lines. The user validates, all or part.
4. **Try**: `change.py try commands.json FILE`. It runs on a copy (`commands.try/copy.figcraft`), pictures what changed, before and after, and lists the faults of the changed frames. `FILE` is not touched.
5. **Look** at the picture, and compare the copy before and after: the data (`organize.py verify`, for an organization) and the pixels (`compare.py`).
6. **Apply live**, after the user's yes: `change.py apply commands.json FILE`. It makes a backup in `~/.local/share/figcraft-backups`, runs, saves, and checks the picture is the same as the try. It stops at the first error, without saving.
7. **Compare again**, the backup with the saved file.
8. **Report** what changed, what didn't, and what was not tested.

Scripts first: the model is used for a decision, not for reading 800 layers.
