---
name: figcraft-design-variables
description: Create and name the first local variables of a FigCraft file (colors, text sizes, gaps and padding, corner radius, border size) from its UI kit and the values its design uses, after the user validates the list. Use when the user asks to start, initiate, name or clean up the variables, tokens or basic UI kit of a FigCraft design. Not for checking a finished part against the variables (figcraft-design-consistency), and not for Excalidraw boards (board-components).
---

# Design variables

Create the first **local variables** of one FigCraft file. A variable is a value with a name, such as `color/page = #F8F5F0`. Layers linked to it follow when it changes.

This skill creates and names variables. It doesn't change the look, and it doesn't link layers: linking is the job of `figcraft-design-consistency`.

## 1. Gather

- The user names the file, the part to read (one or several frames), and where the basic UI kit is (frames, or none). Ask for the one that is missing, and don't guess it.
- When the UI kit and the design disagree, ask which one leads. (Tarif Public: the design leads, 2026-11-30.)
- Follow the `figcraft` skill for the work in the window. Ask the user to save (Ctrl+S) if the open file has unsaved changes: the script reads the saved file.
- Read, without changing anything:
  - the variables that exist (`variable.list`) and the styles (`style.list`);
  - the UI kit: the picture, and its values;
  - the values in use: `python3 scripts/design-values.py FILE "Frame" ["Frame" ...]` (in this skill's folder). It gives each value, how many layers use it, how many are linked to a variable, and where;
  - a render of each frame, because only the picture shows what a value is used for.

## 2. Propose

Read [examples/good.md](examples/good.md) and [examples/refused.md](examples/refused.md) first.

**What becomes a variable**

- A value used in at least two places with the same use.
- A color, space or text size used once is discussed with the user, one by one: what it is, and the existing value that could replace it. It is not proposed as a variable.
- **Few variables.** Consistency comes first: merge uses and close values when it doesn't change the look considerably, and say what would move. Don't add a text size for one layer, or one that says the same as another on every screen. (2026-11-30.)
- A variable for something no screen uses is not created, and one that nothing ever used is proposed for deletion. (2026-11-30.)
- A text size gets smaller on a smaller screen, even by 2 px. (2026-11-30.)
- Not the inside of a logo, an icon or an illustration, even when the count is high.
- Existing variables and UI kit values that the design doesn't use are listed. The user decides for each: use it, or reduce the palette.
- The design uses one variation of the logo. The others are for external use: ignore them.
- Close values are shown side by side (`#0B1428` and `#090809`; 10, 11 and 12). Propose which one stays, with a recommendation. Never merge them silently.
- Colors, text sizes, gaps and padding, corner radius, border size. Not the line width inside an icon. Other kinds (shadow, icon size) only if the user asks.

**How to name**

- `kind/use`, or `kind/use/variation`. The kinds are `color`, `text`, `space`, `radius`, `border`.
- The use, not the look: `color/action/primary`, not `color/navy`, `col/2` or `color/17233A`.
- English, lowercase, with hyphens, the fewest words.
- A size in a name only when no use separates the values: `space/gap/small`.
- Each name has a description of one short sentence: where it is used.
- A variable that exists keeps its name if it already says the use. Otherwise propose a new one. Renaming keeps its layers linked (checked).

**How to group**

- The colors go in the collection that exists, or in one named "Colors".
- All the numbers go in "Sizes", with one mode per screen size (for example Mobile, Tablet, Desktop) when the same use has another value on another screen. A mode is a column of values: one name, one value per screen size.
- One level of names. No variable that only points to another one.

## 3. Show and validate

In the chat, in this order:

1. **Table:** number (V1, V2…), name, value (per mode), what it is for, number of uses, and **new**, **kept**, **renamed from** or **value changed from**.
2. **Left out:** values used once, kit values not used, existing variables with no use.
3. **Questions:** numbered (Q1, Q2…), each with a recommendation.

Wait. The list is validated only when the user says so. The user can accept a part: write only that part. Say which changes would change the look (a changed value of a variable that layers use).

## 4. Write

Only what was validated, live in the open window:

- Save the file and copy it to the scratchpad first.
- `variable.createCollection {name, modes}`, `variable.create {collection, name, type, values, description}`, `variable.update {variable, name, description, scopes}` for names and scopes, `variable.set` for a value. Scopes: where the variable is offered in the pickers, for example `TEXT_FILL`, `FRAME_FILL`, `SHAPE_FILL`, `STROKE_COLOR`, `FONT_SIZE`, `GAP`.
- Delete a variable only if the user named it. Its layers keep the color, but lose the link.
- `file.save`, then `variable.list` again and compare with the validated list. Render the frames before and after: nothing must move, except the validated look changes.

Report: the table as written, what differs from the validated list, and the open questions.
