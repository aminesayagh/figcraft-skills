---
name: figcraft-responsive
description: The rules to generate the responsive version of a FigCraft screen (laptop, tablet, mobile) — plan what changes at the new width with a script, have the plan validated, draw it, and review what goes out of the screen. Use when the user asks for the mobile, tablet or laptop version of a FigCraft screen, to make a design responsive, or gives or changes a rule about screen sizes. Not for CSS or code, and not for wireframes on Excalidraw (board-layout, feature-wireframe).
---

# FigCraft responsive

> **Demo version (2026-11-30).** The script was never run on a real design. The first time it is used, say so, and trust the picture over the script.

Follow the `figcraft` skill for the work in the window.

## 1. Rules

**Validated by the user (2026-11-30)**

1. Only the sizes the user asked for. Never an extra screen.
2. On mobile, the logo, icons and text get smaller.
3. One icon size and one round-button size per screen.
4. Cards side by side keep the same height.
5. The wireframe of the user is followed, when they give one.

**Validated on Tarif Public only. Ask before using them elsewhere.**

6. Filters and categories stay out of the mobile main screen. They are in the search.
7. The category row shows what fills the line. An icon opens the rest.

**Proposed by Claude, accepted by the user (2026-11-30), not tried yet. Say it in the plan each time one is used.**

8. The order of the content stays the same. Columns become rows from left to right.
9. Sizes come from the variables, by the mode of the screen. No value is typed by hand when a variable has it.
10. A row that doesn't fit: first let it shrink, then wrap it in two lines, then keep what fills the line with an icon for the rest. No text gets cut.
11. A button stays at least 44 px high on mobile and tablet.
12. Nothing is removed without a yes. What has no place is asked.

**Refused as a general rule:** content shared by several sizes is one component. Ask each time.

A new rule from the user: proposed at the end of the answer, and written here only after a yes, like in the `figcraft` skill.

## 2. Plan, then wait

- The user gives the source screen and the size to make. Widths on Tarif Public: laptop 1440, tablet 768, mobile 390. Elsewhere, ask.
- Unsaved changes (`live.py status FILE`): ask to save.
- `python3 scripts/responsive.py plan FILE "Source" MODE WIDTH`, and render the source. The script says what doesn't fit, which texts follow the mode, and which stay as they are.
- Show, from the top of the screen to the bottom: **block, at this size, rule number**. Then the questions (Q1, Q2…), each with a recommendation: what has no place, text with no variable, content that could be shared.
- No variables in the file: say it, and propose `figcraft-design-variables` first.

Wait for a yes. The user may draw a wireframe instead.

## 3. Draw

- Build the commands (`commands.json`) and try them on a copy (`change.py try commands.json FILE`, in `figcraft/scripts`): duplicate the source, put the copy at the next free place of its row, set the width, then `variable.setMode`. A copy of a main component is an instance: check what the duplicate gives.
- **The source screen must not move:** `compare.py` of the `figcraft` skill on all the other screens.
- Look at the picture of the try and show it. After the user's yes, live with `change.py apply commands.json FILE` (backup and save). Name: `Home / Mobile`, as the other screens of the file.
- Links of the prototype: the copy keeps the links of the source. List the ones that still go to the other size.

## 4. Review

- `python3 scripts/responsive.py review FILE "New screen"`: what goes out of the screen, and icon and button sizes. A part that scrolls sideways or is cut by its frame on purpose is listed too.
- Render the new screen and the source, and look at both: text that wraps or touches, cards of other heights, what disappeared.

Report block by block: what changed, the rules used, those not tried yet among them, what is left. Propose `figcraft-design-consistency` on the new screen; don't run it.
