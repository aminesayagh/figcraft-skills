---
name: figcraft
description: How the user and Claude work together on a design in FigCraft (the ArtCraft design app), with the user's validated working rules and the technical facts of this machine. Use when the user mentions FigCraft or a .figcraft file, asks to open, draw, change, import, render or share a design in FigCraft, or gives an instruction or correction about how to work in it. Not for conception boards (excalidraw-skill) or for a design that stays in Figma.
---

# Working in FigCraft

The user leads the design. Claude does what is asked, and the user follows in the FigCraft window.

## 1. Rules

Only rules the user validated go here. Each has a date and where it comes from.

1. **Do only what was asked.** No extra screen, size, state or cleanup. An idea is proposed in one line, and done only after a yes. A plan that the user accepted as a whole does not make each of its extras a request. (2026-11-30: a tablet version was built without being asked.)
2. **The user follows in the window.** Open the FigCraft window on the file being worked on. (2026-11-30: "can I have the gui of the software, want to follow".)
3. **A design starts from the validated wireframe on the project's board.** Look for it first, read it in full and look at its drawings as pictures, not only at the box titles. Each variation carries the code of its wireframe box. Anything left out, added or changed is shown to the user as a difference, with its reason, before drawing. When there is no wireframe and an instruction is not clear, ask the user for one. (2026-11-30; 2026-12-25: "A design in FigCraft starts from the validated wireframe on the board", after a component was drawn from its code and replaced the drawing on the board without the user knowing.)
4. **Don't draw a state in its own frame, by preference.** If it is needed, make the main frame a component and use an instance of it, so that a change on the main frame follows on the second. (2026-11-30: "use the main frame as a component".)
5. **The user's changes come as comments on the file.** Read all the open ones in the open window (`comment.list`, because unsaved comments are not on disk), do them, and report comment by comment. Leave resolving to the user. (2026-11-30: "every time, i have a change, I'll make it on a comment".)
6. **One icon size and one round-button size per screen.** (2026-11-30: "consistency level, between all icons size".)
7. **On mobile, reduce the logo, icons and text** instead of keeping the desktop sizes. (2026-11-30: "so big", four comments.)
8. **A new message in a thread that is still open is a new required change.** Read the replies as well as the first message. (2026-11-30: "if I don't close the previous message and I add a new one".)
9. **Cards side by side keep the same height.** When one changes, the others in its row follow; say so in the report. (2026-11-30, proposed by Claude, accepted.)
10. **New design content goes on the first page.** Don't add a page unless the user asks for one. (2026-12-03: "make it on the first page", "I dropped the page you added".)
11. **Every element named in the chat is a link to it.** One click takes the user to that layer in their FigCraft window: a frame, a component, a variation, a commented layer. Get the links with `scripts/live.py link FILE "C36" "Comment card"` and paste them as they are, on the element's name: never a name alone, never a number to search for. Get them after the last change and the save, because a layer drawn again has a new number. (2026-12-25: "it allow me to go to the specific element you are highlighting on claude code from a single click", "it should be a rule".)
12. **In an app's components, texts side by side use baseline alignment, never center.** When two texts of different sizes sit in one row (a name and a time, a title and a count), their row aligns them on the baseline; icons stay centered around that row. `scripts/check.py` reports a row that breaks it. (2026-12-25: "this two text are not aligned [...] that something I hate", validated by the user. A landing page or a graphic design may align them another way, 2026-12-25: "this is correct for a design of a web component for an app, landing page, or graphic design can be different".)
13. **Every value that has a variable or a style is linked to it. Nothing is typed by hand:** color (fill and stroke), text size, font family, font weight, gap, padding, corner, effect (shadow, blur), line height, border width. (The nine kinds and their order: the user, 2026-12-29.) This holds for screens, components, their states, and the titles and notes of the boards.
    - Before drawing, read what the file has (`variable.list`, `style.list`) and choose among it. A shadow is an effect style (`effect="shadow/…"` in `kit.py`), never copied from another layer.
    - None fits: use the nearest one, or stop and ask the user before adding one (rules of `figcraft-design-variables`). Never type it "for now".
    - **The save is blocked:** `change.py try` lists each value the change types by hand, however it was drawn, and `apply` refuses it. Never go around it with `live.py call` or by hand in the window.
    - A real exception (an invented website, a decoration, the sides of a page) is written in the change file with its reason, `TYPED_OK = {"layer name/kind": "reason"}`, and told to the user each time. A full circle needs none.
    - Open, no variable needed: width and height, the sides of a page, the empty space around the boards, letter spacing, opacity, the lines inside an icon, a decoration, an invented website. Those of a blocked kind still need their written reason.
    - Linking a color sets the paint back to 100%: put its transparency back right after (`fill.set` or `stroke.set` with `ids, index, opacity`; the link stays). `apply` refuses a change that loses one.
    - A kind the file has no variable for (`try` names them) can't be linked. Say it to the user and propose the missing variables; don't add them alone.
    (2026-12-29: "you never use a font size or familly without refering to the token of the variations initiate on the figcraft file", then the same for "the gap, and the effect, and other main variation type".)

Refused, not to be proposed again: never change the original; "that first" means stop after it (the user's wording changes, so read the intent); always look at the render before saying it is done; ask when a word is unclear; small elements take the width of their content; "to draw" on an icon means a menu opened over the screen; content shared by several sizes is one component.

Waiting, the user will decide later: one small scale of text sizes per screen.

## 2. How the rules grow

1. When the user gives an instruction, a detail or a correction about the work in FigCraft, finish what they asked, then end the answer with **Proposed rules**.
2. Each proposed rule is numbered (R1, R2…): one sentence, and the words of the user that it comes from. Say if it adds, changes or contradicts a rule above. Nothing to conclude: no section.
3. A rule is about next time. A choice for one screen ("the search becomes an icon") is design content, and goes in the design, not here.
4. Write a rule in section 1 only after the user validates it. Reword it as they say. A refused rule is not proposed again.
5. A new rule that contradicts an old one replaces it. Keep the list short: merge rules that say the same thing.

Technical facts that were checked go in section 3 without asking. They are not rules.

### Look review, before giving a link

`check.py` and `story_compare.py` find what can be measured. A fault in the look itself can still get through, so before giving the user a link to a design or a part:

1. Export enlarged pictures (scale 2 or more) of what changed: the drawing, and its story when there is one.
2. Go through each point of the **global list** below, then each point of the **project's list**, on those pictures. Fix what fails, or name it in the answer.
3. The project's list is `Design rules.md`, in the project's folder of the notes vault (beside its `Index.md`, linked from it). It holds that project's own review points; there may be none yet.

When the user corrects the look, propose a review point after the answer, as for a rule (section 2): one sentence, with the user's words and the date. If the user approves, ask whether it is **global** (every project) or **for this project**.

- A global point goes in the list below, in general terms: this repository is public, so never a project's names.
- A project point goes in that project's `Design rules.md` (created with the user's yes the first time, and linked from `Index.md`).
- A point a script can measure goes in `check.py` instead, and leaves the list.

Global list (validated by the user, 2026-12-25):

- Two texts side by side sit on the same line: a time or a count beside a name is not a pixel higher or lower (rule 12).
- A text does not run past the edge of the icon or the element above it that it lines up with.

## 3. Facts of this machine

- FigCraft 0.19.0, in `~/.local/opt/figcraft`, with `figcraft` (window) and `figcraft-cli` in `~/.local/bin`. It is alpha software.
- Checked on 2026-12-20: the machine is now native Ubuntu 26.04 (Wayland), not WSL. FigCraft is 0.20.0, it has a desktop entry, and `zenity` is installed. The WSL facts below may no longer apply.
- Windows shows a penguin as the FigCraft icon (microsoft/wslg#1401). The user chose to keep it on 2026-12-01: X11 mode shows the right icon, but adds a window frame. Don't start it in X11.
- It draws with the processor (WSL), so the window may be slow. `fc-list` shows whether a font is there; a missing font is drawn in another one, so check with `figcraft-cli info <file>` before judging a render.
- **Window:** `figcraft --control 47800 <file>`, started detached. The control channel is on this machine only. Its requests are lines of JSON that carry a token from `<settings folder>/control/47800.token` (documented in `docs/control-protocol.md` of the repository). Used on 2026-11-30: `engine.execute` with `{"command", "params"}` edits the open file live, and `file.save` saves it.
- **Make a change: `scripts/change.py`, in two calls.** The change is a Python file with one function `go(call)`; `call(command, params)` runs one FigCraft command and returns its result (the id of a new layer, a size). It can also be a `.json` list of `{"command", "params"}`, run in order (what the scripts of the other skills write). A failing command stops it.
  - `change.py try CHANGE FILE` runs it on a copy, without the window (`figcraft-cli mcp --headless`); FILE is not touched. It writes `CHANGE.try/changes-N.png` (the changed copy is `CHANGE.try/copy.figcraft`): only the areas that changed, before on the left and after on the right, at scale 1, cut into readable pieces. Look at it, and show it to the user. The changed frames are read from the two documents, and each is rendered alone, so a page of any width is seen in full detail. A frame too large for one picture is compared through its direct children that changed, each at full size; only when its own properties changed is it compared whole, smaller, and the try says so. A change that puts a frame on top of another top-level frame is listed first (NEW OVERLAP), and `apply` refuses it: make room first. When a top-level frame grows, `k.make_room(id, old_width, old_height)` moves the frames on its right by the growth in width, and the frames below it in its column by the growth in height, keeping their order, gaps and columns. Under the pictures it lists, in words, the layers that moved or changed size without the change naming them (the layers its commands target or create), grouped by the same move with links ("2 × Icon, in Btn: x +8"); siblings that only follow a neighbor's new size make one line ("3 layers below Card head follow its new height: y +16"). Read that list: an unasked move is often a mistake the pictures hide. `apply` prints it again.
  - `change.py apply CHANGE FILE` runs the same change in the open window. It refuses to start when the window has unsaved changes (it lists them; comments don't count) or when FILE or CHANGE changed since the try. It backs up to `~/.local/share/figcraft-backups`, runs, saves, checks that the page is the same picture as the try, and prints the links to the changed frames (rule 11). When a command fails, it stops without saving and says how to go back (undo, or close without saving).
  - After the pictures, `try` lists the faults of the changed frames of the copy (`scripts/check.py`, below).
  - It replaces the manual try, backup, apply and compare. `python3 scripts/change.py --check` tests it on a small file, without the window.
- **Draw in a change: `scripts/kit.py`.** It reads the file's variables, components, sets and variants by name. Spaces, colors, corners and text sizes given by a variable's name stay linked to it. A text size typed as a number stops the change (rule 13); `outside=True` is only for a text that isn't part of the product. `effect=` takes an effect style's name. A name that doesn't exist stops the change with the close names. "Add a variation of this card, without its button":
  ```python
  from kit import Kit
  def go(call):
      k = Kit(call)
      card = k.vary("Card", "state=default", button="no", existing={"button": "yes"})  # a new property: the others take "yes"
      call("edit.delete", {"ids": [k.find(card, "Button")]})
      k.tidy("Card")  # the variants in rows, no overlap, the set fitted around them
  ```
  To draw: `k.draw(frame("Row", icon("Star", color="ink"), text("Hi", size="font/m", fill="ink"), gap="gap/s"), parent=id)`; `inst`, `rect`, `k.make_component` and `k.make_set` too. `python3 scripts/kit.py --check` tests it on two invented files.
- **Compare options of a component: `scripts/options.py`.** `options.py draw "Card" --option "narrower title" 'edit("Title", width=120)' --option "lighter background" 'edit(opacity=0.6)'` writes `compare.py`: one frame "Options · Card" beside the component, with Today and each option (a copy, A, B, C) under its label. Run it with `change.py try`, then `apply`. Once the user has chosen, `options.py clear "Card"` writes `clear.py`, which deletes that frame only (try, then apply). Drawing again replaces the comparison.
- **Find the faults of a design: `scripts/check.py FILE [NAME ...]`** (a page, a frame or a component set by name or id; none: every page). It prints a short list, the most serious first, each fault with a link to its layer, what is wrong, the measure and a key: frames or variants on top of each other, content that goes out of its frame, text cut without "…", texts of different sizes side by side in a horizontal auto layout not aligned on their baseline, inside a component or an instance only (a text in a box of its own, with a fill or a border, does not count; a landing page is not checked), text sizes and font families typed by hand, contrast under 4.5 (3 for large text and small icons) in each theme, what goes out with long names and texts in the text properties, uneven empty space in a component set, values a variable has but not linked to it (the rules of figcraft-design-consistency). It never changes FILE: every test runs on a copy, without the window.
  - A top-level frame that only groups components or screens has no background: the page is their background, and only a component or a screen has one. `frame()` of `kit.py` draws without a fill; `check.py` reports a group that has one (fault `group`: it starts with a text, its title, or holds a main component or a set at any depth, instances not entered; a screen that starts with a text is reported too, accept it then).
  - Run it before saying a design or a part is done, and on what the user asks to review. `change.py try` already runs it on the frames a change touched.
  - It does not replace looking at the picture: it finds measurable faults only, not an ugly or confusing design.
  - A fault the user accepts goes, with the user's reason, in `FILE without .figcraft + .accepted.json` beside the design (`{"<key>": "reason"}`): the list then shows it as skipped, with its reason. That file belongs to the user's design, not to this skill. Add a line to it only when the user accepts that fault.
  - The same fault in a main component and its instances, or with the same two colours in one frame, is one line ("and N more like it").
- **Count what is typed by hand: `scripts/typed.py FILE`**, by kind and value, for the whole file. `change.py` uses it to refuse a change (rule 13).
- **Other scripts of this skill:** `scripts/live.py` (status, one command, `link`, `show`) and `scripts/compare.py` (same pixels of each top-level layer of two files).
- **Links to a layer:** "Copy link to selection" (Ctrl+L) gives `figcraft://node/<layer number>`. When the user pastes one, that number is the layer's id. Opened by the system, such a link starts a second, empty window (seen on 2026-12-25, 0.20.0). So our links also carry the file (`?file=`), and the Herdr mod `~/.config/herdr-app/mods/figcraft-link` sends the click to `scripts/live.py show`, which goes to the layer in the open window. It needs the window started with `--control 47800` and the file open in it.
- **Without the window:** `figcraft-cli run script.json --in a.figcraft --out b.figcraft`. The script is a list of `{"command", "params"}`, applied as one step or not at all. `figcraft-cli commands` lists the commands. It can't feed a result back to the next command: `change.py try` uses `figcraft-cli mcp --headless` instead.
- **See a frame:** `figcraft-cli export <file> --node "<name>" -o out.png --scale 1`, then look at the picture. Text output alone proves nothing about the look.
- **From Figma:** the user saves a local copy (`.fig`), then `figcraft-cli convert a.fig b.figcraft`. Prototype links and Plus Jakarta Sans text were kept in the one file tried.
- **Name the file in every control command** (`document`: its path, next to `command`). Without it, FigCraft uses the tab in front, and the user may have opened another one (seen on 2026-11-30). `scripts/live.py` does it.
- A file open in the window and changed on disk by the CLI are two versions: never write to a file while the window has it open.
- **File dialogs (Open, Save as, Export, Import) fail in the window on this machine** when `zenity` is not installed: the log says "Failed to save file with zenity" (seen on 2026-12-01). Open files from the command line, or install zenity.
- **`file.import` of a design (.fig or .figcraft) drops the size of resized component instances**: they come back at the main component's size (seen on 2026-12-03, ten logo instances). After an import, compare each instance's width and height with the source and set them back with `node.set`, then compare the render of the page with `figcraft-cli render <source> -o a.png`. Opening the source alone (`run --in`, `convert`) keeps the sizes.
