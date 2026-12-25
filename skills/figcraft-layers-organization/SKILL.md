---
name: figcraft-layers-organization
description: Put a FigCraft file in order without changing its look — set the top-level frames in titled columns of one page (logo legacy, visual identity, components, then one per page), give the essential layers clear English names, and list what looks unused — with scripts that do the work, after the user validates the plan. Use when the user asks to organize, tidy, sort, clean up or rename the layers, frames or pages of a FigCraft file. Not for its variables (figcraft-design-variables), the consistency of a part (figcraft-design-consistency), drawing, or Excalidraw boards.
---

# FigCraft layers organization

The scripts do the reading, naming, placing and checking. Claude reads their output, corrects the few lines that are wrong, and talks with the user. Don't name layers one by one, and don't read `document.json` by hand.

`O` = `scripts/organize.py` of this skill. `LIVE`, `CHANGE` and `COMPARE` = `scripts/live.py`, `scripts/change.py` and `scripts/compare.py` of the `figcraft` skill.

## 1. Scan

- The user names the file. The whole file is planned at once.
- `python3 LIVE status FILE`: other unsaved changes than comments: ask the user to save (Ctrl+S). Open comments: say so.
- Copy the file to the scratchpad, then `python3 O scan copy.figcraft plan.json`. It prints the plan:
  - **One page of one file, for the whole project,** so that it shares one design standard. Never split it in pages. (2026-11-30, user: "put all my design of the project on a single file board".)
  - **Columns, left to right, each under a big title** (Inter Bold 220), measured on the board the user organized (2026-11-30):

    | Column | What it holds, from top to bottom |
    | -- | -- |
    | LOGO LEGACY | The logos of older versions, two per row |
    | VISUAL IDENTITY | The current logos, two per row; the colors; the type sample; the logo marks |
    | Components | The menus; the components |
    | Home page (then one per page) | Its screens in one row, laptop, tablet, mobile. A screen with one size only (such as Search / Mobile) goes in Home page, under the Home screen of that size |

  - **A file that already has such titles is organized by the user.** Nothing is moved, and no name given by the user changes. Only unnamed layers get a proposal.
  - **Names:** the essential layers, by rules. More is better than less, but a layer without a rule may keep its name.
  - **No rule fits**, and **Not in names.json**: the only lines that need a decision.
- `left where it is`: looks like a leftover. It is listed, never moved or deleted.
- **All versions of a logo are kept, used or not.** Versions come from client reviews and are normal. Never propose to archive, delete or merge them, even when they look alike. (2026-11-30, user.) Which ones are older is the user's knowledge: if the names don't say "legacy", ask, then `set` them in LOGO LEGACY.

## 2. Correct

- `python3 O set plan.json 245=Header "85@LOGO LEGACY" 812=`: a new name, another column, or the name as it was. All corrections in one call.
- Correct what reads wrong: a `Block / …` or `Card / …` that is a known part, such as a header. Don't polish the rest.
- A French name missing from `scripts/names.json`: add its English name there. The next file reuses it.
- The same correction twice in two files is a rule: add it to `role()` in `organize.py`, with an assert in `check()`.
- Names are English. Text of the screen quoted in a name keeps its language. Never renamed: variants (`Property=Value`), the inside of logos and icons, texts, drawn shapes, hidden layers.

## 3. Try on a copy, then show

- `python3 O build plan.json cmds.json`, then `python3 CHANGE try cmds.json FILE`. The changed copy is `cmds.try/copy.figcraft` (`after` below). Look at its pictures.
- `python3 O verify copy.figcraft after` must say "nothing else changed". `python3 COMPARE copy.figcraft after` must say 0 not the same. If not, look: a few pixels on the edge of a text are smoothing after a move (seen: 19 pixels). Anything else: stop and say what differs.
- Show in the chat: the columns with their counts, the names grouped by kind with a few examples, and **To decide** (numbered O1, O2…, each with a recommendation): what looks like a leftover (never a logo or brand version), and the names Claude is not sure of.

Wait. The user may validate a part: use `set` for the rest.

## 4. Apply

- After the user's yes: `python3 CHANGE apply cmds.json FILE`. It refuses unsaved work, backs up the file in `~/.local/share/figcraft-backups`, runs the steps, saves, and checks the picture is the same as the try. If `plan.json` or FILE changed, build and try again first.
- Then `verify` and `COMPARE` between the backup and the saved file, and `scan` again: it must propose nothing new.
- Delete nothing. A layer that the user names for deletion is deleted after the rest, on its own.

Report: what moved, how many names changed, the backup path, what is left. Ask the user to play the prototype once.

## Facts

- The prototype start ("Flow") is stored on its page, so everything moves to the page of the screens.
- The script moves items between pages but never adds or deletes a page. Pages left empty are listed to the user.
- An arrow button takes the name of its icon, so a left arrow made with a turned right icon is named "Arrow Right": correct it with `set`.
- Renaming a layer of a main component renames it in the copies that didn't change it.
- Not handled: `section` layers. Look at the plan by hand there.
