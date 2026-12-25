// Two texts side by side sit on the same line: the bottom of their letters, their baseline. A row
// that centers them leaves the smaller one a pixel or two off. This check fails a story that does it,
// and says which texts and which row (give that row `align-items: baseline`).
//
// To use it, copy this file into .storybook/ and add to .storybook/preview.ts (Storybook 8.2 or later):
//
//   import { crookedTexts } from './baselines';
//   const preview: Preview = {
//     afterEach: async () => {               // after each story and its play function
//       await document.fonts.ready;
//       const crooked = crookedTexts(document.body);
//       if (crooked.length) throw new Error(`Texts not on the same baseline:\n${crooked.join('\n')}`);
//     },
//   };
//
// story_compare.py (figcraft-developer-handoff) runs the same measurement on each story it opens.

/** Less than what the eye, or a rounded pixel, can show. */
const TOLERANCE = 0.5;

type Line = { text: string; size: string; top: number; bottom: number; baseline: number };

/** The single line of a text, or nothing: hidden, or on several lines. */
function lineOf(node: Text, canvas: CanvasRenderingContext2D): Line | undefined {
  const range = document.createRange();
  range.selectNodeContents(node);
  const rects = [...range.getClientRects()].filter((r) => r.width > 0);
  const r = rects[0];
  if (!r || rects.some((x) => Math.abs(x.top - r.top) > 1)) return;
  const style = getComputedStyle(node.parentElement!);
  if (style.visibility === 'hidden') return;
  canvas.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  // The box of a line of text starts at the top of its font: its baseline is the ascent below.
  const baseline = r.top + Math.round(canvas.measureText('x').fontBoundingBoxAscent);
  return { text: node.data.trim(), size: style.fontSize, top: r.top, bottom: r.bottom, baseline };
}

/** Whether a text is in a box of its own below `row` (a badge, a picture, a menu): not the same line. */
function boxed(from: Element | null, row: Element): boolean {
  for (let el = from; el && el !== row; el = el.parentElement) {
    const s = getComputedStyle(el);
    const filled = !/^(transparent|rgba\(0, 0, 0, 0\))$/.test(s.backgroundColor);
    if (filled || parseFloat(s.borderTopWidth) > 0 || /absolute|fixed/.test(s.position)) return true;
  }
  return false;
}

/** The pairs of neighbouring texts under `root`, of two sizes, that don't sit on the same baseline. */
export function crookedTexts(root: Element): string[] {
  const canvas = document.createElement('canvas').getContext('2d')!;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const lines: { node: Text; line: Line }[] = [];
  while (walker.nextNode()) {
    const node = walker.currentNode as Text;
    if (!node.data.trim() || node.parentElement!.closest('script, style, svg, textarea')) continue;
    const line = lineOf(node, canvas);
    if (line) lines.push({ node, line });
  }
  return lines.slice(1).flatMap((b, i) => {
    const a = lines[i]!;
    if (a.line.size === b.line.size) return [];
    if (a.line.bottom <= b.line.top || b.line.bottom <= a.line.top) return []; // not side by side
    const range = document.createRange();
    range.setStart(a.node, 0);
    range.setEnd(b.node, 0);
    const row = range.commonAncestorContainer as Element;
    if (boxed(a.node.parentElement, row) || boxed(b.node.parentElement, row)) return [];
    const off = Math.abs(a.line.baseline - b.line.baseline);
    return off > TOLERANCE
      ? [`"${a.line.text}" (${a.line.size}) and "${b.line.text}" (${b.line.size}) are ${off.toFixed(1)} px off, in <${row.localName} class="${row.className}">`]
      : [];
  });
}
