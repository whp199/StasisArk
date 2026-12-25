// A cabin whose door is shut. The ship is open at the side like a doll's house, so what
// one sees of a shut door is a curtain in her colour, and the sign she hung on it.

import { INK, WHITE, box, breadth, circle, mix, write } from './sketch.js';

const ROOM = 21, SIZES = [[19, 3], [15, 4], [12.5, 5]];              // letters on a line for the largest writing, then: how large, how many lines

// Letters as one sees them, and how many of ours each is worth: a Chinese one is wider, and so is a small picture.
const CUT = new Intl.Segmenter(undefined, { granularity: 'grapheme' }), cut = t => [...CUT.segment(t)].map(x => x.segment), wide = t => cut(t).reduce((n, c) => n + (/[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}\p{Extended_Pictographic}\u3000-\u303f\uff00-\uffef]/u.test(c) ? 1.2 : 1), 0);
const pieces = (w, fit) => { const out = ['']; for (const c of cut(w)) if (wide(out.at(-1) + c) <= fit) out[out.length - 1] += c; else out.push(c); return out; };
// Her words, as large as they fit on the board.
export function lines(text) {
  const words = String(text || '').replace(/\s+/g, ' ').trim().split(' ').filter(Boolean); let out = [];
  for (const [size, most] of SIZES) {
    const fit = Math.floor(ROOM * SIZES[0][0] / size); out = [''];
    for (const w of words.flatMap(w => pieces(w, fit))) { const l = out.at(-1); if (!l) out[out.length - 1] = w; else if (wide(l) + 1 + wide(w) <= fit) out[out.length - 1] = `${l} ${w}`; else out.push(w); }
    if (out.length <= most) return { size, rows: out };
  }
  return { size: SIZES.at(-1)[0], rows: out.slice(0, SIZES.at(-1)[1]) };
}

// One of the two halves. `side`: -1 left, 1 right. It is drawn where it hangs when the curtain is closed.
export function half(s, w, h, side, { color = '#8fb4ea', light = false } = {}) {
  const x0 = side < 0 ? 4 : w / 2 - 5, x1 = side < 0 ? w / 2 + 5 : w - 4, hem = h - 24, n = 6, f = (x1 - x0) / n, dark = mix(color, '#1c2656', .2), pale = mix(color, '#ffffff', .22); let d = `M${x0} 20L${x1} 20L${x1} ${hem - 5}`;
  for (let i = n; i > 0; i--) { const x = x0 + i * f; d += `Q${x - f / 2} ${hem + 12} ${x - f} ${hem - 5}`; }
  s.shape(`${d}Z`, color, { ink: 1.05 });
  s.clip(`${d}Z`, () => { for (let i = 0; i < n; i++) { const x = x0 + (i + .5) * f; s.flat(`M${x - f * .2} 20C${x - f * .28} ${h * .4} ${x - f * .1} ${h * .7} ${x - f * .3} ${hem + 12}L${x + f * .16} ${hem + 12}C${x + f * .24} ${h * .7} ${x + f * .04} ${h * .4} ${x + f * .12} 20Z`, pale); s.flat(`M${x + f * .34} 20C${x + f * .3} ${h * .45} ${x + f * .44} ${h * .7} ${x + f * .32} ${hem + 12}L${x + f * .56} ${hem + 12}L${x + f * .56} 20Z`, dark); } if (light) s.flat(box(x0, hem - 26, x1 - x0, 40, 0), '#ffe2a03d'); });
  for (let i = 0; i <= n; i++) s.line(circle(x0 + 4 + i * (x1 - x0 - 8) / n, 16, 6), .7, '#d9a441');
}

// What never moves: the rail above and the strip of floor below, warm when she is up.
export function rail(s, w, h, { light = false } = {}) {
  s.flat(box(3, 3, w - 6, h - 6, 9), light ? '#6a4a3a' : '#2a2c52'); s.flat(box(6, h - 30, w - 12, 25, 6), light ? '#f2b45c' : '#343761'); s.shape(box(6, 8, w - 12, 9, 4), '#8a5a3a', { ink: .8 }); s.line(box(2, 2, w - 4, h - 4, 10), 1.3);
}

// The board on its string, with her words or, without any, only a small moon.
export function board(s, w, h, { sign = '' } = {}) {
  const { size, rows } = lines(sign), any = rows[0] !== '', W = any ? Math.max(120, Math.max(...rows.map(r => breadth(s, r, size))) + 44) : 96, H = any ? rows.length * size * 1.55 + 30 : 74, x = w / 2, y = h * .47;
  s.line(`M${x - W * .34} ${y - H / 2 + 4}L${x} ${y - H / 2 - 40}L${x + W * .34} ${y - H / 2 + 4}`, .8, '#efe2c4'); s.shape(circle(x, y - H / 2 - 41, 5), '#d9a441', { ink: .6 });
  s.at(x, y, 1, any ? -.022 : .03, 1, () => {
    s.shape(box(-W / 2, -H / 2, W, H, 9), '#d8a86c', { ink: 1.1 }); s.line(`M${-W / 2 + 12} ${-H / 2 + 9}L${W / 2 - 20} ${-H / 2 + 8}M${-W / 2 + 20} ${H / 2 - 9}L${W / 2 - 12} ${H / 2 - 8}`, .35, '#a87440'); for (const q of [-1, 1]) s.flat(circle(q * W * .34, -H / 2 + 7, 2.6), INK);
    if (any) rows.forEach((r, i) => write(s, r, 0, (i - (rows.length - 1) / 2) * size * 1.55, size, INK, size / 13)); else { s.shape('M9 -19C-15 -17 -17 15 7 19C-2 11 -4 -9 9 -19Z', '#fff3c4', { ink: .7 }); s.shape('M-22 12l3 -6l3 6l6 1l-5 4l1 6l-5 -3l-5 3l1 -6l-5 -4Z', WHITE, { ink: .35 }); }
  });
}

// All of it at once, for a picture on a card.
export function curtain(s, w, h, o) { rail(s, w, h, o); half(s, w, h, -1, o); half(s, w, h, 1, o); board(s, w, h, o); }
