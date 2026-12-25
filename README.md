# figcraft-skills

Claude Code skills to work on a design in FigCraft, the ArtCraft design app. Scripts do the reading, changing and checking. Claude decides the few things a script can't, and the user validates before anything changes.

## Process

![A treasure map: seven stops from an idea to a design ready to be built, with a helper skill at each stop](docs/process.png)

The drawing can be changed in Excalidraw: [docs/process.excalidraw](docs/process.excalidraw). How it was made: [docs/process-map.md](docs/process-map.md).

## Skills

| Skill | What it does | State |
| -- | -- | -- |
| [figcraft](skills/figcraft/SKILL.md) | How the user and Claude work together, and the facts of the machine | Used |
| [figcraft-design-variables](skills/figcraft-design-variables/SKILL.md) | Creates and names the first variables of a file | Used |
| [figcraft-design-consistency](skills/figcraft-design-consistency/SKILL.md) | Reviews one part against the variables, then fixes and links it | Used |
| [figcraft-layers-organization](skills/figcraft-layers-organization/SKILL.md) | One page in titled columns, names for the essential layers | Used |
| [figcraft-developer-handoff](skills/figcraft-developer-handoff/SKILL.md) | A zip for the developer: tokens, media, fonts, grid, links, rules; the CSS of the variables, checked; each drawing beside its story | Demo: invented files only |
| [figcraft-component-proposal](skills/figcraft-component-proposal/SKILL.md) | Proposes new components; creates none | Demo: self-check only |
| [figcraft-responsive](skills/figcraft-responsive/SKILL.md) | Rules and plan for another screen size | Demo: self-check only |
| [deck-export](skills/deck-export/SKILL.md) | Exports one deck of slides as a PDF or a PowerPoint | Used |
| [style-patterns](skills/style-patterns/SKILL.md) | Concludes the style patterns of a set of images | Used |
| [template-from-pattern](skills/template-from-pattern/SKILL.md) | Redoes someone else's slide or layout as our own template | Used |

## Install

```sh
./install.sh   # links each skill of skills/ into ~/.claude/skills; reports a name already taken there
./check.sh     # runs the self-checks, on invented data
```

Needs Claude Code, Python 3 with Pillow, and FigCraft 0.19.0 with `figcraft` and `figcraft-cli` in the path. `fc-list` (fontconfig) for the font files of the handoff. `uv` (it fetches Playwright, with Chromium installed) to compare the drawings with the stories.

## Docs

* [docs/method.md](docs/method.md): how a change is made without breaking the design.
* [docs/discoveries.md](docs/discoveries.md): what we learned about FigCraft.
* [docs/decisions.md](docs/decisions.md): what the user decided, and what they refused.

Design files are not in this repository.
