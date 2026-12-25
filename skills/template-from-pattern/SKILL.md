---
name: template-from-pattern
description: Reproduce an external template (an image of someone else's slide, cover or layout) as a new template of our own — keep its layout, redo everything else with one of our pattern sets (style.yaml and a format file from the style-patterns skill) — build it as a component in FigCraft, and record it in the format file, ready to be used for the next slides or assets. A script lists the pattern sets that are ready. Use when the user gives an image of a template or layout and asks to reproduce it, make it ours, turn it into a template, or "make a template like this with our patterns". Not for concluding patterns from images (style-patterns) or making a slide from an existing template.
---

# Template from pattern

> **First version (2026-12-15).** Not used yet. The first time, say so, and ask the user what to change in it afterwards.

An **external template** is a layout someone else designed, given as an image. A **pattern set** is ours: a `style.yaml` (how everything looks) and a format file such as `formats/slide.yaml` (canvas, grid, rules, templates), made by the `style-patterns` skill. This skill keeps the **structure** of the external template and replaces its **style** with ours. The result is a component in FigCraft, recorded in the format file.

## Reproducing is an abstraction, not a copy

What we take from the reference is its idea of a layout: what parts there are, what each one is for, how they divide the page, what leads the eye. Not its look. Their colors, fonts, corners, icons, shadows and texts are theirs: each is replaced by the pattern of ours that does the same job. A copy that keeps their look is a failure even if it is pixel-perfect.

- Name the **intent** of each part first ("one big claim, three proofs under it"), then place it.
- Positions follow **our grid**, not theirs: a part at 37% of their width goes to our nearest column edge.
- Nothing of theirs is kept: no logo, text, picture or brand. Images become placeholders (gray boxes named "Image"), texts become our placeholder texts in our voice.
- When their layout needs something our patterns don't cover, or that is in our `declined` list, don't invent: ask.
- The measurements (`measure.py`, `grid.py`) are facts to start from. The decisions are judgment, and the picture wins over a number.

## 1. Choose the pattern set

```
python3 ~/.claude/skills/template-from-pattern/scripts/list_patterns.py [ROOT ...]
```

It finds every pattern set under `~/projects` (or the folders given) and says **READY** or **NOT READY** for each format: ready means the files pass their schema, the style has patterns, and the format has a canvas and a grid. Show the ready ones and let the user pick, unless they named one. Only a ready set is used. If none is ready, say so: the `style-patterns` skill comes first.

Read the chosen `style.yaml` and format file whole: patterns, rules, templates, `declined`, and `base` (the FigCraft file and the component every template starts from: background, texture, grid lines, corners). Without `base`, ask the user which file and component to build on, then add it to the format file.

## 2. Read the reference

- Look at the image (Read tool), whole, then by area.
- Measure it with the `style-patterns` scripts:
  - `python3 ~/.claude/skills/style-patterns/scripts/palette.py IMAGE` (ratio and colors);
  - `uv run -q --with opencv-python-headless python ~/.claude/skills/style-patterns/scripts/measure.py IMAGE --out <scratch>` (lines, boxes, shared edges in %, and an overlay).
- If its ratio isn't our format's ratio, say so: the layout is mapped in % and some parts will move.
- Map positions to our grid: `python3 ~/.claude/skills/template-from-pattern/scripts/grid.py FORMAT.yaml --snap 37.5% 61%` gives our nearest column edge for each % position; `grid.py FORMAT.yaml 2-6` gives the x and width of a column span.

## 3. Propose, then stop

In the chat:

1. **The template**, as it would be written in the format file: name (one or two words, not theirs if it is a brand name), surface, and the parts in order with their columns, their role, and a note. If it is close to one of our templates, propose a **variant** of it instead.
2. **What changes**, a table: their element → our version → the pattern or rule that decides it (S3, F2…). Example: "rounded photo card → square box, media edge to edge (S7, F4)".
3. **Open questions:** what our patterns don't cover or have declined.
4. The reference and its overlay, by full path.

Then stop and wait for the user's yes, no or changes.

## 4. Build in FigCraft

Follow the `figcraft` skill: its rules, and its method. Never write over unsaved changes in the window.

1. **Rehearse on a copy:** start from an instance of the `base` component (detached when parts must move), add the parts with `frame.create`, `shape.rectangle`, `text.create`, `node.set`, at the x and widths `grid.py` gives, with our colors and text styles (the file's variables when it has them). Make it a component (`component.create`), named as validated, with its texts as properties (`component.addProperty`, `component.bindProperty`). `python3 ~/.claude/skills/figcraft/scripts/change.py try script.json FILE`: it runs on a copy (`script.try/copy.figcraft`, the `copy.figcraft` below) and pictures what changed.
2. **Place it** on the format's template row (`base.row`), at the next free position, on the first page.
3. **Look at it:** `figcraft-cli export copy.figcraft --node ID -o out.png --scale 0.5`, side by side with the reference. Same structure, our style: check both.
4. **Alignment:** every edge on a grid line or another element's edge. In `factory_content`, `python3 /home/amine/projects/factory/factory_content/tools/align_check.py copy.figcraft ID`.
5. Show the render to the user. After their yes, **apply live** with `python3 ~/.claude/skills/figcraft/scripts/change.py apply script.json FILE` (it backs up and saves), export the new component again and check it is the same as the rehearsal (`cmp`).

## 5. Record

- Copy the reference into the pattern set's `references/` folder with a short name.
- Add the template to the format file's `templates`: next T id, the validated parts, `source` (the reference path), `figcraft` (the component's name or id), and the current round. Then check it: `python3 ~/.claude/skills/style-patterns/scripts/validate.py FORMAT.yaml` must print `OK`.
- Commit the FigCraft file, the format file and the reference together, if commits are approved in that project. Give the component's name and id in the report.
