---
name: deck-export
description: Export one deck of slides from a FigCraft file as a single file — a PDF (vector, text stays text) or a PowerPoint (one picture per slide) — and check that every slide is in it. Use when the user asks to export, share, send or download a deck, a presentation or slides as PDF, PowerPoint or pptx, or to export it again after a change. Not for one frame as an image (figcraft-cli export with the figcraft skill) or a developer zip (figcraft-developer-handoff).
---

# Deck export

> **First version (2026-12-15).** Tested on the "Thinking process" deck: PDF 16/16 slides, 11.8 MB; PowerPoint with JPEG pictures 16/16, 5.1 MB (33 MB in PNG).

A **deck** is one row of slides on the first page of the file: the frames and instances at the same height, from the slide named "01 …" to the end of the row, left to right. The templates on the same row are components and are left out.

## 1. Before

- **Unsaved changes:** the export reads the file on disk. Run `python3 ~/.claude/skills/figcraft/scripts/live.py status FILE` when the window is open; if it shows unsaved changes, ask the user to save (Ctrl+S) and wait.
- **Which deck:** the user names it. Find its row, then list it and check the list with the user the first time a deck is exported, or when slides were added or moved:

```
python3 ~/.claude/skills/deck-export/scripts/deck_export.py FILE --row Y --list
```

Known rows in `/home/amine/projects/factory/factory_content/factory_content.figcraft`: the meeting deck "Software factory" at y 0 (21 slides on 2026-12-15), "Thinking process in the AI era" at y 2560 (16).

## 2. Export

Choose the format with the user, or take the one they named:

| Format | When | Command |
| -- | -- | -- |
| **PDF** | To send, print or present from a PDF reader. Vector: sharp at any size, text can be selected. | `python3 …/deck_export.py FILE --row Y -o OUT.pdf` |
| **PowerPoint** | To present in PowerPoint or to add slides there. Each slide is one picture: the text can't be edited in PowerPoint. | `uv run -q --with python-pptx python …/deck_export.py FILE --row Y -o OUT.pptx --jpg 90` |

- `--jpg 90` makes the PowerPoint file several times smaller with no visible loss. Leave it out (PNG) only if the user asks for the sharpest pictures. `--scale 2` doubles the resolution, for a very large screen.
- Output: `<project>/exports/<deck-name>.pdf` or `.pptx`, in lowercase with hyphens (`exports/thinking-process-deck.pptx`). Exporting again overwrites the same file.

## 3. Check, then report

- The script ends with `OK  OUT  N/N slides, size`. `MISMATCH` or an error: don't report it as done.
- Look at the first and last slide of the result (Read tool), to see that the right slides came out. No PDF viewer is installed; render them in a scratch folder:
  - PDF: `uv run -q --with pypdfium2 --with pillow python -c "import pypdfium2 as p; d=p.PdfDocument('OUT.pdf'); [d[i].render(scale=0.5).to_pil().save(f'page{i+1}.png') for i in (0, len(d)-1)]"`
  - PowerPoint: `unzip -o -q OUT.pptx 'ppt/media/*' -d pics`. The pictures are `image1` to `imageN`, in slide order.
- Report: the full path, the format, the number of slides, the size, and for PowerPoint that the text is a picture.
- Commit the export only if the user asks. Never commit PowerPoint's lock file `~$….pptx`, which exists while the file is open in PowerPoint.
