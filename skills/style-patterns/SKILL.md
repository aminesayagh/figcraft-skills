---
name: style-patterns
description: From a list of images (screenshots, references, inspirations), conclude two things and keep them apart — the style patterns that hold in any format (color, type, shapes, texture), and the format they were made for (slide, profile cover, video, poster…) with its canvas, grid and template descriptions — compare them with the existing YAML files, and write what the user validates in a style file and one file per format, so that the next templates and assets follow them. Use when the user gives images and asks what style, format, template or patterns they show, asks for a template description or a suite of patterns from references, or says "use this as a reference". Describes only: it doesn't build the template in FigCraft (figcraft) or the colors as variables (figcraft-design-variables).
---

# Style patterns and formats from images

> **First version (2026-12-15).** Not used yet. The first time, say so, and ask the user what to change in it afterwards.

Two kinds of findings come out of the images, and they are kept in separate files:

- **Style:** the rules that hold whatever the format. Colors and where the accent goes, texture, title voice and punctuation, labels, corners, shapes, numbering instead of icons. "Every big title ends with a period" is style: it is true on a slide, a profile cover or a video title.
- **Format:** what depends on the canvas. Its size and ratio, its grid and margins, its safe zones (where a profile photo or a video's captions cover the canvas), and its **templates**: the layouts made for it. "Twelve columns, 120 px margins" is a format rule: a profile cover has another grid.

The test: **would this rule still hold on another format?** Yes: style. No: format. When unsure, propose it as format; it can move to style once a second format shows it.

The user decides what is kept. This skill proposes, then writes only what they validate.

## Patterns are an abstraction, not an algorithm

Finding a pattern is not a computation. No script finds one, and no threshold decides one. A pattern is a judgment: looking at several images, seeing what they have in common under their different content, and naming the intent behind it in one sentence someone else can apply. "Text sits at the bottom of its cell" is not in any measurement; it is what the measurements of three different slides mean together.

The scripts only **measure** (colors, lines, boxes, shared edges), so the judgment starts from facts instead of impressions. They don't conclude. So:

- A measurement is evidence for a pattern, never a pattern. "Lines at 4.6% and 95.3%" becomes "the grid has 5% side margins" only after looking at the images.
- What the scripts miss (texture, voice, intent, the feeling of space) is still part of the work. Look for it.
- When a measurement and the picture disagree, the picture wins: a script can see grain as a line, or merge a portrait into a box.
- Name the intent, not the numbers: "Blue is a small mark on light surfaces" says more than "#2468E5 covers 2% of the pixels".

## 1. Gather

- The user gives the images: paths, a folder, or images pasted in the chat. Number them I1, I2… in the order given, and keep the list with their paths.
- **The format of each image:** slide, profile cover, video, poster, web page… Infer it from the size and ratio, and confirm in one line if it isn't clear. One run can hold several formats.
- **Where the results go:** a folder the user names for this run (for example `<project>/patterns/`). Inside it, `style.yaml` and one file per format in `formats/` (`formats/slide.yaml`, `formats/profile-cover.yaml`). If they didn't name a folder, ask, and propose `<project>/patterns/`. Never pick one on your own.
- **What to compare with:** the files already in that folder, and any other file the user names (a Markdown identity file such as `visual-identity.md`, read only). Read their patterns, templates and `declined` lists. A declined item is never proposed again.

## 2. Look and measure

- Look at every image (Read tool), whole, then by area.
- Measure the size, ratio and colors: `python3 ~/.claude/skills/style-patterns/scripts/palette.py IMAGE...`. A screenshot's size may be scaled: trust the ratio more than the pixels. Name a color by its measured hex, and match it with known colors when it is close.
- Measure the structure: `uv run -q --with opencv-python-headless python ~/.claude/skills/style-patterns/scripts/measure.py IMAGE... --out <results folder>/overlays`. It prints, in px and in % of the image:
  - **lines:** thin straight lines over 40% of the image or more (grid lines, dividers), with where they start and end, even faint ones under grain;
  - **boxes:** solid areas that differ from the page color (media, colored cells, tags). Small tags and text are left out;
  - **shared x / shared y:** positions where two or more lines or box edges meet: the alignment.
- It also writes an **overlay** per image: lines in red, boxes in green (B1, B2…), shared edges in blue. Look at each overlay: it shows what was measured and what was missed. Show the overlays to the user with the proposal, so they validate a pattern by seeing it.
- Take notes per image under these headings:
  - Style: `color` (background, texture, share of each color, where the accent goes), `typography` (case, weight, punctuation, labels, numbering), `elements` (shapes, corners, buttons, tags, images, icons), `alignment` (what lines elements share).
  - Format: canvas, grid (columns, margins, visible lines), safe zones, where content sits, the layout.
- Only what is seen. A guess (a size, a font) is marked "about".

## 3. Conclude

- **Style patterns:** a pattern needs at least **two images**, or one image and an existing template that already does it. Something seen once is listed as "seen once", not proposed.
- **Format rules:** the canvas, grid and safe zones, from the images of that format. Also needs two images, unless the size itself shows it.
- **Templates**, one per distinct layout, under its format: a name (one or two words: Showcase, Split media), the surface, the grid columns each part takes, the parts in order, and the image that shows it. A layout that matches an existing template is a **variant** of it.
- Each item gets its place against what exists: **new**, **confirms** an id (only mentioned), **changes** an id (say what changes), or **contradicts** an id (the user picks one; the new one replaces the old).

## 4. Propose, then stop

In the chat, two parts:

1. **Style:** patterns S1, S2…, grouped by heading: the sentence, the images, new / changes / contradicts. Then confirmed patterns in one line, and items seen once.
2. **Formats**, one block per format: canvas, grid, safe zones (F1, F2…), then templates T1, T2… with surface, parts and columns, source images, new or variant.
3. **Overlays:** the full path of each overlay image, next to the items it supports.

Then stop and wait. The user answers per item: yes, no, reworded, or "move to style / to format".

## 5. Write what is validated

Create the files if they don't exist; otherwise add to them and keep what is there. Ids keep counting after the last one in each file. Use the user's words when they reworded. A changed or contradicted item is edited in place, with `changed` filled in. Refused items go in that file's `declined`.

`style.yaml`:

```yaml
name: Portfolio style
rounds:                         # one per run of this skill that added to this file
  - id: 1
    date: 2026-12-15
    source: LINGOWP project page, contact band   # a few words
    images: [references/lingowp-header.png]
patterns:
  - id: S1
    group: typography           # color | typography | elements | alignment
    rule: Every big title ends with a period.
    images: [I1, I3]
    round: 1
    changed: null               # date and what changed, when a later round changes it
declined:                       # never proposed again
  - rule: One surface per role.
    date: 2026-12-15
```

`formats/slide.yaml`:

```yaml
format: Slide
canvas: {width: 1920, height: 1080, ratio: "16:9", unit: px}
grid: {columns: 12, gutter: 24, margin_x: 120, margin_y: 96}
safe_zones: []                  # areas covered on the platform: {name, x, y, width, height}
rounds:
  - id: 1
    date: 2026-12-15
    source: user's own slides
    images: [references/slide-cover.png]
rules:
  - id: F1
    rule: Grid lines run edge to edge and stay visible.
    images: [I2, I4]
    round: 1
    changed: null
templates:
  - id: T1
    name: Showcase
    variant_of: null            # or the id of an existing template
    surface: light
    round: 1
    parts:
      - {part: title, columns: 1-12, note: "giant, sentence case"}
      - {part: media, columns: 1-6}
declined: []
```

- Copy outside images into `references/` in the results folder, with short names, and list them in the round of each file they fed.
- Check every file against its schema: `python3 ~/.claude/skills/style-patterns/scripts/validate.py <results folder>/style.yaml <results folder>/formats/*.yaml`. It prints `OK` or each error with its place (`patterns/0/group: ...`), and must print only `OK` before you report. The schemas are in `~/.claude/skills/style-patterns/schemas/`: a file with a `format` key is checked as a format file, otherwise as a style file. A new field is added to the schema first, never forced into the file.
- Commit the files and the images if commits are approved in that project.

Building a validated template in FigCraft is the next step, with the `figcraft` skill: it is not done here.
