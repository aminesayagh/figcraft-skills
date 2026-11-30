---
name: figcraft-component-proposal
description: Propose the new components that would make a FigCraft design more generic — a script finds the parts that repeat or look alike across the screens, and Claude proposes components, variants and properties for the user to choose. Proposes only and creates nothing. Use when the user asks which components to create, what repeats, or how to make a FigCraft design more generic or reusable. Not for checking values against variables (figcraft-design-consistency), renaming layers (figcraft-layers-organization), or Excalidraw boards (board-components).
---

# FigCraft component proposal

> **Demo version (2026-11-30).** Never run on a real design. The user accepted its choices by reading it (2026-11-30). The first time it is used, say so, and look at each proposal in the picture.

A component is a main part with copies: a change on the main follows on the copies. The script finds what repeats. Claude decides what is worth proposing. The user decides what is created.

## 1. Scan

- The user names the file, and the part if it isn't the whole file. Unsaved changes (`live.py status FILE` of the `figcraft` skill): ask to save.
- `python3 scripts/propose.py FILE [--min 2] ["Part" ...]`

| Word | Meaning |
| -- | -- |
| `SAME` | Same layers inside, in the same order |
| `ALIKE` | Same name before the " / ", other layers inside: look at them side by side |
| `differs` | What changes between the uses |
| `! same layers as the component` | Probably a copy that lost its link |

Logos, icons, the inside of components, copies and hidden layers are left out.

## 2. Judge, in the picture

Render one use of each proposal (`figcraft-cli export FILE --node ID -o out.png`). Then:

- **Same role, or only same shape?** Two parts with the same layers and another role are not one component.
- **Worth it:** at least 2 uses, or on several screen sizes, and it will change again. A part used twice in one place may stay as it is: say so.
- **Text or image differs:** a property. **Color, size or order differs:** a variant. **More than half of the layers differ:** two components.
- **A component that exists and can take it:** propose a variant of it, not a new one.
- **Same content on several screen sizes** is proposed case by case. One component for all sizes is not a general rule (the user refused it, 2026-11-30).
- **A state** (open, selected) is a variant, not a frame of its own (validated, 2026-11-30: "use the main frame as a component").
- Names: English, `Card`, `Button`; variants `Property=Value`.
- Few components. Don't propose one for tidiness.

## 3. Propose, then stop

In the chat, numbered P1, P2…, the best first:

1. **New components:** name; where it is used and how many times; variants and properties; what it makes generic; what would move on the screens ("nothing", or what exactly); recommendation.
2. **To link again:** parts with the same layers as a component.
3. **Looked at, not proposed:** one line each, with the reason.
4. **Components without a copy:** listed only. Never propose to delete logos or brand versions.

This version **creates nothing**. If the user picks one, agree first on how to do it, with the method of the `figcraft` skill: a copy, a rehearsal, same pixels, then live with a backup.
