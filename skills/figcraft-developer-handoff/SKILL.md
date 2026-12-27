---
name: figcraft-developer-handoff
description: Report a FigCraft design to a developer in one zip file — tokens from the variables and variants, images, icons, pictures of the screens, grid, fonts, prototype links and the rules of the design — without changing the design. Also writes the CSS file of the variables (light and dark) and checks the code against it, and puts each drawing beside its Storybook story with the differences marked. Use when the user asks to hand off, export, deliver or report a FigCraft design to a developer, asks for its tokens, media or resources in a zip, asks to write or check the CSS variables of a design, or to compare the drawings with the stories. Not for writing the code, for a design in Figma, or for sharing the file itself.
---

# FigCraft developer handoff

> **Tested on a real design (2026-12-27):** 4 boards of a 31-board file, 31 tokens, 205 components, 5 images, 151 icons, 4 screens and 4 font files, in about 30 seconds. What is marked *proposed* was not validated by the user. The first time it is used on a project, say so, and look at every file of the zip.

The script packs. Claude writes one file, the rules, and reads the result.

## 1. Gather

- The user says **which screens** go in. Ask if they don't. Don't add a screen, a state or a size.
- A name that several layers share (a board and a component often do) stops the script with the ids: pass the board's id, from `figcraft-cli info FILE`.
- `python3 ~/.claude/skills/figcraft/scripts/live.py status FILE`: other unsaved changes than comments: ask the user to save (Ctrl+S), because the zip is made from the saved file. Open comments: say how many; they may be changes still to do.

## 2. Write the rules

`rules.md`, in the scratchpad, short, in the language the user asks for (English by default). *Proposed* content:

- What each variable is for: the descriptions in the file.
- What changes from one screen size to another.
- The choices the user made on this design (memory, the issues of the project). Each one must come from the user's words or from the file. Never invent a rule, a breakpoint, a hover or an error state.
- **Not in the design:** what a developer will ask and the design doesn't say.

Show it to the user, and wait for a yes. Personal details, client comments and links to private tools stay out.

## 3. Pack

`python3 scripts/handoff.py FILE OUT.zip --rules rules.md --prefix app "Screen" "Screen" ...`

`--prefix` is the project's prefix for the CSS names, the same as in step 5 (`app` when not given).

The script converts; nothing is converted by hand. (User, 2026-11-30: media in a format the developer can explore, like WebP; colors in hex and OKLCH; the font families.)

| In the zip | From | Format |
| -- | -- | -- |
| `tokens/tokens.json`, `tokens/components.json` | Variables, per mode; color styles; components and their variants | JSON; each color in hex and OKLCH |
| `tokens/tokens.css` | Variables, with the project's prefix | The CSS file of step 5 |
| `fonts.json`, `tokens/fonts.css` | The font families, with their weights and sizes | JSON and CSS |
| `fonts/` | The font files of these styles, from this machine | As installed |
| `media/images/` | Images used in these screens | WebP, quality 90, same size in pixels |
| `media/icons/` | Layers with an export setting, one per component | The format of the setting (SVG) |
| `screens/` | The screens | WebP, 2x |
| `grid.json`, `links.json` | Layout grids, prototype links | JSON |
| `rules.md`, `README.md` | Step 2; the contents and the warnings | Text |

- All the variables of the file go in, also the ones the screens don't use.
- `tokens.css` is what `tokens_css.py` writes (step 5): colors in oklch, font sizes in rem, Light and Dark in `light-dark()`. `tokens.json` keeps each color in hex and OKLCH. Color styles are not variables: they are in `tokens.json` only, and the script warns about it.
- The modes are in the zip, the breakpoints are not: the design doesn't have them.
- Icons stay SVG: it is sharp at every size, and opens in a browser.
- The font files found on this machine go in `fonts/` (user, 2026-11-30). A file that isn't here is a warning: the developer gets it from its source. The license of each font is for the user to check.
- The zip is never overwritten. Nothing is uploaded or sent: the user sends it.

## 4. Check, then report

Open the zip in a new folder of the scratchpad. Look at the pictures of the screens, and at two or three icons. Read each `!` line: a token not written, an image missing or not converted, a font weight not understood, a font file not found, a link to a missing frame, a layer not exported.

Report: the path of the zip and its size, the counts, the warnings, what the developer will still have to ask.

## 5. Variables in the code

The CSS file of the variables comes from the design (user, 2026-12-25: the design leads; the script reports and never changes the design).

**Units in code** (user, 2026-12-25): a font size is in rem or em, never px. A color is in oklch, never hex. The design keeps its px and hex. The script converts; nothing is converted by hand, and there is no flag to remember.

- Write: `python3 scripts/tokens_css.py FILE src/theme/tokens.css --prefix app`. Names are the design's with the project's prefix: `color/text/muted` becomes `--app-color-text-muted`. A collection with a Light and a Dark mode gives `light-dark(light, dark)`, or one value when both are the same. Run twice, the second run says `unchanged`.
  - Font sizes in rem, 16px = 1rem (14 gives `0.875rem`). A font size is a variable with the Font size scope, or named `text/…` or `font-size/…` when no scope says otherwise.
  - Other sizes stay in px. `--rem text,space` also puts these kinds in rem: `space`, `radius`, `border`.
  - The file is written again only if nothing would be lost. A declaration the design doesn't have (a font family the developer added) stops the script, file unchanged, with the list. Move it to another file, or add `--force` to drop it.
- Check: the same command with `--check`, and `--scan src` to list the colors and px font sizes written by hand in `.css`, `.ts`, `.tsx` and `.html` files. Nothing changes. Values are compared, not text: `#3168ff` equals `oklch(0.5756 0.2319 264.65)`, `14px` equals `0.875rem`. Each missing, extra or different variable is listed, then each unit against the rule; either fails the command (exit 1). The lists from `--scan` (colors in any notation, `font-size`, `font`, `fontSize`, Tailwind `text-[14px]`) do not fail: say which ones equal a variable.
- `light-dark()` needs Chrome 123+ and a `color-scheme` on the element. A minifier can rewrite it: also run `--check` on the built file (`.css`, or the `.js` that holds the CSS of a shadow root). Variables of the project that aren't the design's show as extra: say so, don't count them as faults.

## 6. Each drawing beside its story

`python3 scripts/story_compare.py FILE http://127.0.0.1:PORT OUT_DIR --under "Board" --title "Story title"`

- A story finds its drawing by the same short code (user, 2026-12-25): a layer named `C01` in the design (the outermost one), an element with `data-testid="C01"` in a story, or a story whose name starts with `C01`. Other codes: `--code REGEX`.
- The story's picture also holds the menus and tooltips open on the page, even drawn outside the element (popover, `role=menu`, `listbox`, `tooltip`, `dialog`), when the story shows a single code; with several codes, give the menu the code too.
- Serve a built Storybook (`storybook build`, then `python3 -m http.server` on a free port); stop the server by its pid afterwards. The theme is a variable mode of the design and a Storybook global (`--themes light,dark`, `--global theme`).
- `OUT_DIR/index.html`: the variations with no drawing, the drawings with no story, then one picture per variation and theme (drawing | story | differences), the most different first. In the differences, yellow is tolerated (letters), red is a fault, and a red box is a block that moved, changed size, changed color, or is on one side only.
- Look at the first pictures before reporting: a fault can be a fake picture or a fake text of the story, not the code.
- Texts side by side, of two sizes, that are more than 0.5 px off the same baseline are listed per code (in the output and `index.html`). To fail the stories themselves on it, the project copies `assets/baselines.ts` into `.storybook/`: its header shows the `afterEach` to add in `preview.ts`.

## To decide with the user

D1. Which rules. D2. Other resources (states, texts). D3. What one report covers: screens, a page, or the file.
