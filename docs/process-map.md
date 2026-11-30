# How the treasure map was made

![The map](process.png)

## Where the image comes from

Claude (Claude Code, model Opus 5.5) wrote a Python script that draws it, shape by shape, on 2026-11-30. **No picture was downloaded, no image library was used, and no image generator was used.** The idea of the treasure map, going left and right with a helper at each step, is the user's.

The drawing has 259 elements: 118 lines, 86 ellipses, 34 texts and 21 rectangles. It holds no image file.

| Part | How it is drawn |
| -- | -- |
| Paper | One closed line, with small random moves on the edge |
| Path | One dashed curved line, through the seven stops |
| Helper | Ellipses for the body, eyes and feet; a line for the smile; a closed line for the bandana |
| Tools, trees, boat, chest | Rectangles, ellipses and closed lines |
| Hand-drawn look | Excalidraw's "roughness" setting |
| Letters | Excalifont, the hand-drawn font that comes with Excalidraw |

## The steps

1. The script writes an Excalidraw file. No Excalidraw account is used.
2. `mcp-excalidraw-server` (2.1.2, MIT) turns the file into a PNG, on this machine.
3. Claude looked at the picture and fixed what was wrong: uneven text, a tree on the rays, a cross with no purpose.

## Make it again

```sh
python3 docs/process.py docs/process.excalidraw
npx -y mcp-excalidraw-server render docs/process.excalidraw --out docs/process.png --scale 1.5
```

The random seed is fixed: run again on 2026-11-30, it gave exactly the same two files.

## Change it

* **Words, colors, stops:** the list `S` in [process.py](process.py), then the two commands.
* **By hand:** open [process.excalidraw](process.excalidraw) in Excalidraw. The script doesn't know those changes, and running it again erases them.
