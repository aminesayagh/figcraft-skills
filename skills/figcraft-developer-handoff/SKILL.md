---
name: figcraft-developer-handoff
description: Report a FigCraft design to a developer in one zip file — tokens from the variables and variants, images, icons, pictures of the screens, grid, fonts, prototype links and the rules of the design — without changing the design. Use when the user asks to hand off, export, deliver or report a FigCraft design to a developer, or asks for its tokens, media or resources in a zip. Not for writing the code, for a design in Figma, or for sharing the file itself.
---

# FigCraft developer handoff

> **Demo version (2026-11-30).** Run on an invented file only, never on a real design. What is marked *proposed* was not validated by the user. The first time it is used, say so, and look at every file of the zip.

The script packs. Claude writes one file, the rules, and reads the result.

## 1. Gather

- The user says **which screens** go in. Ask if they don't. Don't add a screen, a state or a size.
- `python3 ~/.claude/skills/figcraft/scripts/live.py status FILE`: other unsaved changes than comments: ask the user to save (Ctrl+S), because the zip is made from the saved file. Open comments: say how many; they may be changes still to do.

## 2. Write the rules

`rules.md`, in the scratchpad, short, in the language the user asks for (English by default). *Proposed* content:

- What each variable is for: the descriptions in the file.
- What changes from one screen size to another.
- The choices the user made on this design (memory, the issues of the project). Each one must come from the user's words or from the file. Never invent a rule, a breakpoint, a hover or an error state.
- **Not in the design:** what a developer will ask and the design doesn't say.

Show it to the user, and wait for a yes. Personal details, client comments and links to private tools stay out.

## 3. Pack

`python3 scripts/handoff.py FILE OUT.zip --rules rules.md "Screen" "Screen" ...`

The script converts; nothing is converted by hand. (User, 2026-11-30: media in a format the developer can explore, like WebP; colors in hex and OKLCH; the font families.)

| In the zip | From | Format |
| -- | -- | -- |
| `tokens/` | Variables, per mode; color styles; components and their variants | JSON and CSS; each color in hex and OKLCH |
| `fonts.json`, `tokens/fonts.css` | The font families, with their weights and sizes | JSON and CSS |
| `fonts/` | The font files of these styles, from this machine | As installed |
| `media/images/` | Images used in these screens | WebP, quality 90, same size in pixels |
| `media/icons/` | Layers with an export setting, one per component | The format of the setting (SVG) |
| `screens/` | The screens | WebP, 2x |
| `grid.json`, `links.json` | Layout grids, prototype links | JSON |
| `rules.md`, `README.md` | Step 2; the contents and the warnings | Text |

- All the variables of the file go in, also the ones the screens don't use.
- The modes are in the zip, the breakpoints are not: the design doesn't have them.
- Icons stay SVG: it is sharp at every size, and opens in a browser.
- The font files found on this machine go in `fonts/` (user, 2026-11-30). A file that isn't here is a warning: the developer gets it from its source. The license of each font is for the user to check.
- The zip is never overwritten. Nothing is uploaded or sent: the user sends it.

## 4. Check, then report

Open the zip in a new folder of the scratchpad. Look at the pictures of the screens, and at two or three icons. Read each `!` line: a token not written, an image missing or not converted, a font weight not understood, a font file not found, a link to a missing frame, a layer not exported.

Report: the path of the zip and its size, the counts, the warnings, what the developer will still have to ask.

## To decide with the user

D1. Which rules. D2. Other resources (states, texts). D3. What one report covers: screens, a page, or the file.
