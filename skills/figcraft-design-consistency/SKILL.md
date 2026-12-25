---
name: figcraft-design-consistency
description: Review one finished part of a FigCraft design (a screen, section or component) against the local variables of the file (colors, text sizes, gaps, padding, radius, border) and compare its icon sizes, button sizes and shadows; list each difference for the user to fix in the design or add to the variables, then apply only what they picked and link the layers. Use when the user says a part of a design is done, or asks to check its consistency, its variables, its tokens or its UI kit. Not for creating the first variables (figcraft-design-variables), drawing, or Excalidraw boards (board-components).
---

# Design consistency

Review **one part** of a FigCraft design that is basically done. It ends with the variables of the file up to date, and the layers of the part linked to them.

## 1. Gather

- The user says **which part**; ask if it is missing. Review nothing outside the part.
- The UI kit is always **the local variables of the same file**. Don't ask. (2026-11-30: "every design should reference to variable of it own file".)
- No variables yet: stop, and propose `figcraft-design-variables`.
- Follow the `figcraft` skill in the window. If the open file has unsaved changes, ask the user to save (Ctrl+S): the script reads the saved file.
- Choose the mode (screen size) from the part: Mobile, Tablet or Desktop. A part seen on several sizes is checked in each.
- Run `python3 scripts/check-part.py FILE "Part" MODE` (in this skill's folder), read the variables with their descriptions (`variable.list`), and render the part. The script compares numbers; only the picture shows the use.

What the script says:

| Word | Meaning |
| -- | -- |
| `link` | Same value as a variable, not linked |
| `close` | Up to 2 px (text), 4 px (space, radius) or 1 px (border) from one |
| `see` | Nearest color; look at the two side by side |
| `far` | Nothing close |
| `wrong use` | Linked to a variable made for something else |
| `look` | Linked, but the value differs; usually the mode isn't set on the part |
| `none` | No variable of that kind |
| `compare` | Icon size, button size, shadow: no variable is checked, so compare the layers with each other |

Leave out the logo, the drawing inside an icon, and the photos. `<- main 590` means the layer is in an instance: the finding belongs to the main component, once, and says which other screens it changes.

## 2. Decide what each finding is

Read [examples/good.md](examples/good.md) and [examples/refused.md](examples/refused.md) first.

- **The use decides, not the number.** 12 may match `space/gap/default` and `space/padding/control`: read the descriptions and the picture.
- **Same value, same use:** group them all in one finding, "link".
- **Transparent color:** the layer uses the plain variable and keeps its own transparency. No new variable.
- **Text size used once:** always a fix. Never proposed as an addition.
- **Color, space or other size used once:** discussed, with the existing value that could replace it.
- **Few variables.** Propose an addition only for a value used at least twice, when changing the design would change the look considerably. A new text size gets smaller on a smaller screen.
- **Variable that no layer of the file uses:** listed. The user decides: use it, or reduce the palette.
- Icons and round buttons: one size per screen, unless the user says otherwise.

## 3. Report, then wait

Change nothing yet. In the chat, in this order:

1. **Count:** layers checked, already right, to link, to decide.
2. **To link** (the look doesn't move): one row per variable, with the number of layers. One answer for all of them.
3. **To decide:** one row per finding, numbered F1, F2…: where (layer, in words), value now, closest existing value, what would move, and Claude's recommendation. The user picks for each:
   - **D, change the design:** use the existing value.
   - **S, change the design system:** add the value, with the proposed name (`kind/use`), or change the value of a variable. Say what else a changed value moves.
   - **leave** it.
4. **Variables with no use.**

Continue the numbering in a second report on the same part. A finding the user left is not raised again on that part.

## 4. Apply only what was picked

- Check that nothing is unsaved (`collab.diff {"against":"saved"}`), then try the commands on a copy first (`change.py try`, below).
- Variables first (`figcraft-design-variables` rules for names), live in the window, and saved; then links.
- **Mode:** `variable.setMode {ids:[part], collection:"Sizes", mode}`. Instances follow the mode of the screen they are in (checked).
- **Link with the script, not by hand:** `python3 scripts/link.py FILE "Part" MODE cmds.json PICKS`. It sets the mode, links in the main component, removes the double transparency, and writes the commands.
  - Colors, radius and border are linked when exactly one variable fits. Text sizes, gaps, paddings, and fully round corners wait for a pick, because an equal value may be made for another use.
  - Run it without picks at the report (step 3): its `LINKED` lines are "To link", its `to pick` lines are the rest. Run it again with the user's answers: `L3`, `L3=space/gap/small`, `794.fontSize=text/body`, `-L2`.
  - It still needs a look: an auto link may be the wrong use (checked: 155 of 158 were right on Tarif Public).
- **Try and apply:** `change.py try cmds.json FILE`, look at the picture, `compare.py FILE cmds.try/copy.figcraft`, then `change.py apply cmds.json FILE` after the user's yes (both scripts in `figcraft/scripts`). Not in the script: `node.set` changes (sizes, icons), and variables to add.
- **Transparency is applied twice** if a layer at 90% is linked to a variable at 90% (checked: it becomes 81%). When the variable carries the transparency, set the paint to 100% as well. Strokes too (checked: a 20% outline became 4% and disappeared). The script doesn't see it; only the picture does.
- Link in the main component, not in its instances. A linked instance is an override.
- Set the mode on every other screen that uses a changed component, or it takes the first mode.
- Delete a variable only if the user named it.
- `file.save`, run the script again, and render the part and every other screen that uses a changed component or variable. Links must not move anything; a picked change must move only what was said. Look at what moved: text that wraps, a line that no longer fits.

Report: what changed, finding by finding, the script's count before and after, what is left, and anything that moved unexpectedly.
