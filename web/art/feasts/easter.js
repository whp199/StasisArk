// Easter: spring branches full of painted eggs, the basket that fills while people search, bells
// that have come back, and somebody who goes round and puts rabbit ears on things.

import { INK, WHITE, box, circle, petals, star, mix, write } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { drawMade, eggShape, known } from '../made.js';
import { bow } from './christmas.js';

const YELLOW = '#ffd84a', BUTTER = '#ffefb0', GOLD = '#ffc53d', LEAF = '#8ccf6e', DEEP = '#3f8450', BARK = '#8a6248', ROSE = '#ff9fb8', SKY = '#8ccff2', LILAC = '#c9b0ec', MINT = '#a7e6c0', CORAL = '#ff8f7a', STRAW = '#e6bd6a';
const f = h => h - FLOOR;
export const oval = (x, y, a, b) => `M${x - a} ${y}A${a} ${b} 0 1 0 ${x + a} ${y}A${a} ${b} 0 1 0 ${x - a} ${y}Z`;

// A patch on the ink layer, where edges stay sharp: eyes and the like.
export const dot = (s, d, c = INK) => { s.ink.fillStyle = c; s.ink.fill(new Path2D(d)); };
// Two loops and a knot, for things too small for a real bow.
export const knot = (s, x, y, k, c) => { s.shape(`M${x} ${y}C${x - 5 * k} ${y - 11 * k} ${x - 17 * k} ${y - 10 * k} ${x - 16 * k} ${y}C${x - 17 * k} ${y + 9 * k} ${x - 6 * k} ${y + 9 * k} ${x} ${y}C${x + 5 * k} ${y - 11 * k} ${x + 17 * k} ${y - 10 * k} ${x + 16 * k} ${y}C${x + 17 * k} ${y + 9 * k} ${x + 6 * k} ${y + 9 * k} ${x} ${y}Z`, c, { ink: .5 }); s.shape(circle(x, y, 3.4 * k), c, { ink: .45 }); };

// ---- flowers and leaves -------------------------------------------------------------------
// One leaf as a path: its foot at (x, y), `l` long, pointing to `a`. Many of them make one shape.
export const leaf = (x, y, l, a, w = .3) => { const c = Math.cos(a), d = Math.sin(a), p = (u, v) => `${(x + c * u - d * v).toFixed(1)} ${(y + d * u + c * v).toFixed(1)}`; return `M${p(0, 0)}Q${p(l * .42, -l * w)} ${p(l, 0)}Q${p(l * .42, l * w)} ${p(0, 0)}Z`; };
export function daffodil(s, x, y, r = 12, a = 0) { s.at(x, y, r / 12, a, 1, () => { s.shape(petals(0, 0, 11, 7.2, 6, .26, 1.42), YELLOW, { ink: .46 }); s.shape(circle(0, 0, 5), '#ff9a3c', { ink: .4 }); dot(s, circle(0, .3, 1.7), '#a8480f'); }); }
// Any path made of capital letters, moved and made bigger or smaller, so that many copies fit into one shape.
export const put = (d, x, y, k = 1) => { let i = 0; return d.replace(/-?\d+(\.\d+)?/g, v => (+v * k + (i++ % 2 ? y : x)).toFixed(1)); };
const TULIP = 'M0 0C-9 0 -13 -7 -12 -15C-12 -21 -11 -26 -9 -29L-4 -21L0 -31L4 -21L9 -29C11 -26 12 -21 12 -15C13 -7 9 0 0 0Z';
export function tulip(s, x, y, k, c, a = 0) { s.at(x, y, k, a, 1, () => { s.shape(TULIP, c, { ink: .55 }); s.line('M-4 -21Q-7 -12 -3 -5M4 -21Q7 -12 3 -5', .3, mix(c, '#5a1030', .5)); }); }
// A patch of spring flowers in the meadow, standing on y: tulips of one colour and a few daffodils.
export function patch(s, x, y, i = 0, k = 1) {
  const c = [ROSE, '#ff6f5e', '#c39af0', YELLOW, WHITE][i % 5], T = [[-22, -25], [-6, -36], [11, -28]].map(([a, b], j) => [x + (a + (i * 7 + j * 5) % 5) * k, y + (b - (i * 3 + j) % 7) * k]), D = [[-34, -19], [2, -17], [26, -34]].slice(0, 2 + i % 2).map(([a, b]) => [x + a * k, y + b * k]);
  s.line([...T, ...D].map(([a, b]) => `M${(a + x) / 2} ${y}Q${a} ${(b + y) / 2} ${a} ${b}`).join(''), .7, DEEP); let g = ''; for (let j = 0; j < 7; j++) g += leaf(x + (-30 + j * 9.500) * k, y + 1, (18 + (j * 5 + i) % 9) * k, -1.570 + (j - 3) * .15, .17); s.shape(g, LEAF, { ink: .42 });
  s.shape(T.map(([a, b]) => put(TULIP, a, b + 9 * k, .58 * k)).join(''), c, { ink: .45 }); s.shape(D.map(([a, b]) => petals(a, b, 7.500 * k, 4 * k, 6, .4, 1.42)).join(''), i % 5 === 3 ? WHITE : YELLOW, { ink: .42 }); s.flat(D.map(([a, b]) => circle(a, b, 3.400 * k)).join(''), '#ff8a2c');
}
// Little flowers of one colour, all of them in two strokes: [[x, y, r], …].
export function blossoms(s, at, c = WHITE, eye = GOLD) { if (!at.length) return; s.shape(at.map(([x, y, r = 10]) => petals(x, y, r * .86, r * .5, 5, .5, 1.42)).join(''), c, { ink: .45 }); s.flat(at.map(([x, y, r = 10]) => circle(x, y, r * .36)).join(''), eye); }
// A garland of young leaves, sagging from point to point. It gives back where a flower would look good.
export function leafy(s, points, { sag = 14, size = 21, gap = 15, color = LEAF, every = 4 } = {}) {
  const free = []; for (let j = 0; j < points.length - 1; j++) {
    const [x0, y0] = points[j], [x1, y1] = points[j + 1], n = Math.max(3, Math.round(Math.hypot(x1 - x0, y1 - y0) / gap)), at = t => [x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + 4 * sag * t * (1 - t), Math.atan2(y1 - y0 + 4 * sag * (1 - 2 * t), x1 - x0)];
    let up = '', low = ''; for (let k = 0; k < n; k++) { const [x, y, a] = at((k + .3) / n); up += leaf(x, y, size, a - .62 - (k % 2) * .2, .4); low += leaf(x, y, size, a + .62 + (k % 2) * .2, .4); }
    s.shape(up, mix(color, DEEP, .3), { ink: .45 }); s.shape(low, color, { ink: .45 }); for (let k = Math.floor(every / 2); k < n; k += every) { const [x, y] = at((k + .3) / n); free.push([x, y]); }
  }
  return free;
}
// White and yellow in turns, the colours of Easter.
const inTurns = (s, at, r) => { blossoms(s, at.filter((_, i) => i % 2).map(([x, y]) => [x, y, r]), YELLOW, '#ff9a3c'); blossoms(s, at.filter((_, i) => i % 2 === 0).map(([x, y]) => [x, y, r])); };

// A paper ribbon with a word on it: `half` as wide as it is long, the letters `size` tall, or `tall` and a little lower, where something has to stand over them.
export function banner(s, x, y, half, word, size, { paper = WHITE, tails = YELLOW, ink = '#a8741a', weight = .75, tall = size } = {}) {
  const k = size / 11, tail = d => `M${x + d * (half - 4 * k)} ${y - 5 * k}L${x + d * (half + 16 * k)} ${y + k}L${x + d * (half + 7 * k)} ${y + 10 * k}L${x + d * (half + 16 * k)} ${y + 21 * k}L${x + d * (half - 10 * k)} ${y + 16 * k}Z`;
  s.shape(tail(-1) + tail(1), tails, { ink: .6 }); s.shape(`M${x - half} ${y - 11 * k}Q${x} ${y + 3 * k} ${x + half} ${y - 11 * k}L${x + half} ${y + 11 * k}Q${x} ${y + 25 * k} ${x - half} ${y + 11 * k}Z`, paper, { ink: .7 }); write(s, word, x, y + 6 * k + (size - tall) * .8, tall, ink, weight);
}

// ---- eggs -----------------------------------------------------------------------------------
const zig = (y, h, d = 7) => { let a = '', b = ''; for (let i = -4; i <= 4; i++) { a += `${i > -4 ? 'L' : 'M'}${i * 10} ${y + (i % 2 ? -d : 0)}`; b = `L${i * 10} ${y + h + (i % 2 ? -d : 0)}` + b; } return a + b + 'Z'; };
export const spots = (r, at) => at.map(([x, y]) => circle(x, y, r)).join('');
const PAINT = [
  (s, p, q) => { s.flat(zig(-10, 7) + zig(26, 7), p); s.flat(zig(8, 9), q); },
  (s, p, q) => { s.flat(spots(5, [[-24, 2], [0, -4], [24, 2], [-14, 30], [14, 30], [0, -30]]), p); s.flat(spots(4, [[-13, -14], [13, -14], [-13, 14], [13, 14], [-30, 20], [30, 20]]), q); },
  (s, p, q) => { s.flat('M-40 -16Q0 -2 40 -16L40 -4Q0 10 -40 -4ZM-40 20Q0 34 40 20L40 26Q0 40 -40 26Z', p); s.flat('M-40 0Q0 14 40 0L40 8Q0 22 -40 8Z', q); },
  (s, p, q) => { s.flat(petals(0, 6, 19, 8, 6, .24, 1.25), p); s.flat(circle(0, 6, 6) + spots(3.4, [[-22, -16], [22, -16], [-25, 32], [25, 32], [0, -31]]), q); },
  (s, p, q) => { s.flat('M-40 -6q10 -10 20 0t20 0t20 0t20 0l0 8q-10 10 -20 0t-20 0t-20 0t-20 0ZM-40 26q10 -10 20 0t20 0t20 0t20 0l0 7q-10 10 -20 0t-20 0t-20 0t-20 0Z', p); s.flat(spots(3.6, [[-20, 13], [0, 13], [20, 13], [0, -22], [-13, -20], [13, -20]]), q); },
  (s, p) => { s.flat('M-4.500 -28L4.500 -28L4.500 -10L18 -10L18 -1L4.500 -1L4.500 27L-4.500 27L-4.500 -1L-18 -1L-18 -10L-4.500 -10Z', p); s.flat('M-40 32L40 32L40 37L-40 37Z', p); },
  (s, p, q) => { s.flat(star(0, 4, 17, .45) + star(-23, -10, 7, .45) + star(23, -10, 7, .45) + star(-21, 26, 7, .45) + star(21, 26, 7, .45), p); s.flat(circle(0, 5, 4), q); },
];
const DYES = [[SKY, WHITE, YELLOW, 0], [ROSE, WHITE, '#e8557a', 1], [YELLOW, WHITE, '#ff9a3c', 2], [LILAC, WHITE, GOLD, 3], [MINT, WHITE, DEEP, 4], [WHITE, GOLD, GOLD, 5], [CORAL, BUTTER, WHITE, 0], ['#7fb2e8', YELLOW, WHITE, 6], [BUTTER, ROSE, '#4f9a54', 3], ['#a9dc7c', WHITE, YELLOW, 1]];
// The ship's own eggs, for where nobody's are at hand. Its middle at (x, y), 72 k wide and 92 k high.
export function painted(s, x, y, k, i = 0, a = 0) {
  const [c, p, q, n] = DYES[i % DYES.length], d = eggShape(), w = s.lineWidth; s.at(x, y, k, a, 1, () => { s.lineWidth = w * Math.min(2.2, Math.max(.8, .66 / k)); s.shape(d, c, { ink: 0 }); s.clip(d, () => PAINT[n](s, p, q)); s.shape(d, null, { cover: false }); s.mark('M-18 -14Q-14 -28 -5 -34', WHITE, .8); }); s.lineWidth = w;
}
// … on a thread, with the end of the thread at (x, y).
const hung = (s, x, y, k, i, a = 0, l = 9) => { s.line(`M${x} ${y}l0 ${l}`, .35, '#6b4a35'); painted(s, x, y + l + 45 * k, k, i, a); };

// ---- ears for everybody, and the one who has them by birth ------------------------------------------
// Two ears on a band, the foot of the band's middle at (0,0); one of them has never stood up properly.
export function ears(s, x, y, k = 1, gap = 14, a = 0) {
  s.at(x, y, k, a, 1, () => {
    for (const [d, lean] of [[-1, -.14], [1, .16]]) s.at(d * gap, 0, 1, lean, d, () => {
      if (d < 0) { s.shape('M-7 2C-17 -22 -15 -58 0 -74C15 -58 17 -22 7 2Z', WHITE, { ink: .8 }); s.flat('M-3 -8C-9 -24 -8 -46 0 -60C8 -46 9 -24 3 -8Z', ROSE); return; }
      s.shape('M-7 2C-17 -16 -16 -36 -10 -50L11 -48C15 -32 15 -16 7 2Z', WHITE, { ink: .8 }); s.flat('M-3 -8C-9 -20 -9 -34 -5 -44L5 -43C8 -30 8 -18 3 -8Z', ROSE); s.shape('M-11 -47C-13 -66 10 -72 20 -58C28 -46 30 -32 27 -22C16 -26 2 -36 -11 -47Z', WHITE, { ink: .8 });
    });
  });
}
const FUR = '#f3e7d6', PALE = '#fffaf0';
// It has its paws over its eyes. If it cannot see anybody, nobody can see it.
function rabbit(s, x, y, k = 1) {
  s.at(x, y, k, 0, 1, () => {
    s.shape(circle(27, -13, 9), WHITE, { ink: .7 }); for (const d of [-1, 1]) s.at(d * 9, -58, 1, d * .16, d, () => { s.shape('M-7 6C-13 -10 -11 -32 -1 -38C9 -32 12 -10 6 6Z', FUR, { ink: .8 }); s.flat('M-3 0C-7 -10 -6 -24 -1 -30C5 -24 6 -10 3 0Z', ROSE); });
    s.shape('M-25 -8C-28 -28 -15 -36 0 -36C15 -36 28 -28 25 -8C24 1 -24 1 -25 -8Z', FUR, { ink: .85 }); s.flat(oval(0, -13, 14, 12), PALE);
    s.shape(oval(-15, -2, 12, 6), FUR, { ink: .7 }); s.shape(oval(15, -2, 12, 6), FUR, { ink: .7 });
    s.shape('M-24 -47C-24 -62 -12 -68 0 -68C12 -68 24 -62 24 -47C24 -33 12 -28 0 -28C-12 -28 -24 -33 -24 -47Z', FUR, { ink: .85 }); s.flat(oval(0, -37, 11, 7), PALE); s.shape('M-4 -42Q0 -45 4 -42Q2 -37 0 -37Q-2 -37 -4 -42Z', '#e8708a', { ink: .4 }); s.line('M0 -37L0 -35M-5 -35Q-2.500 -31 0 -35Q2.500 -31 5 -35', .4); s.shape('M-2.500 -33.500L2.500 -33.500L2 -29L-2 -29Z', WHITE, { ink: .3 });
    for (const d of [-1, 1]) { s.tube(`M${d * 21} -20Q${d * 27} -38 ${d * 11} -49`, 9.500, FUR, { ink: .7 }); s.line(`M${d * 6} -52l${d * 5} 1M${d * 5} -48l${d * 5} 1`, .35); }
  });
}

// ---- the lounge ---------------------------------------------------------------------------------------
// They are silent from Maundy Thursday until the night of Easter, and then all of them ring.
const bell = (s, x, y, k, a) => s.at(x, y, k, a, 1, () => { s.shape(circle(0, 45, 8.500), '#c0802a', { ink: .7 }); s.shape('M0 -44C-27 -44 -23 -8 -38 27L38 27C23 -8 27 -44 0 -44Z', GOLD, { ink: .9 }); s.flat('M12 -42C26 -34 22 -4 38 27L20 27C14 0 18 -26 12 -42Z', '#efa92e'); s.shape(box(-43, 24, 86, 13, 6), '#ffd46a', { ink: .85 }); s.line('M-28 6L28 6', .4, '#b5741f'); s.mark('M-14 -28C-18 -16 -19 -6 -23 4', '#fff6d0', 1.4); });
function bells(s, x, y) {
  s.line(`M${x} ${y - 58}L${x - 30} ${y - 14}M${x} ${y - 58}L${x + 30} ${y - 14}`, .9, '#c0802a'); bell(s, x + 33, y + 18, .9, -.3); bell(s, x - 33, y + 18, .9, .3);
  s.shape(`M${x - 4} ${y - 52}C${x - 22} ${y - 30} ${x - 62} ${y - 30} ${x - 66} ${y - 4}L${x - 56} ${y - 10}L${x - 52} ${y + 2}C${x - 46} ${y - 18} ${x - 16} ${y - 22} ${x + 2} ${y - 46}Z`, YELLOW, { ink: .6 }); s.shape(`M${x + 4} ${y - 52}C${x + 22} ${y - 30} ${x + 62} ${y - 30} ${x + 66} ${y - 4}L${x + 56} ${y - 10}L${x + 52} ${y + 2}C${x + 46} ${y - 18} ${x + 16} ${y - 22} ${x - 2} ${y - 46}Z`, WHITE, { ink: .6 }); bow(s, x, y - 54, 1.15, YELLOW);
  banner(s, x, y + 86, 62, 'Alleluia', 11);
}
// Twelve places in the basket, the front ones first.
const NEST = [[0, -70], [-28, -68], [28, -69], [-53, -70], [53, -71], [-14, -92], [15, -93], [-41, -92], [41, -91], [0, -113], [-27, -111], [27, -112]];
function basket(s, x, y, found) {
  s.save().move(x, y); s.tube('M-64 -54C-66 -163 66 -163 64 -54', 9, '#c98f4e', { ink: .9 }); s.line('M-67 -76l9 -4M-65 -92l10 -4M-59 -107l10 -2M-49 -120l8 2M49 -120l-8 2M59 -107l-10 -2M65 -92l-10 -4M67 -76l-9 -4', .5, '#7a4e22');
  s.shape(oval(0, -54, 70, 13), '#7d5430', { ink: .8 }); let hay = 'M-66 -52'; for (let i = 0; i <= 22; i++) hay += `L${-64 + i * 5.800} ${-52 - (i % 2 ? 6 + i * 7 % 5 : 17 + i * 5 % 9)}`; s.shape(hay + 'L66 -52Z', '#a6dc7c', { ink: .45 });
  const n = Math.min(12, found.length); for (let i = n - 1; i >= 0; i--) { const m = known(found[i].made), [X, Y] = NEST[i]; s.at(X, Y, .46, ((i * 5 + 2) % 7 - 3) * .1, 1, () => { s.lineWidth *= 1.5; if (m) drawMade(s, m, 'egg'); else painted(s, 0, 0, 1, i); s.lineWidth /= 1.5; }); }
  s.shape('M-70 -54L70 -54C69 -30 63 -10 55 0L-55 0C-63 -10 -69 -30 -70 -54Z', STRAW, { ink: 1 }); s.line('M-67 -38Q0 -31 67 -38M-64 -23Q0 -16 64 -23M-60 -10Q0 -4 60 -10', .45, '#8a5c2a'); s.line('M-46 -48l3 13M-23 -47l2 13M0 -46l0 13M23 -47l-2 13M46 -48l-3 13M-55 -34l3 12M-33 -32l2 12M-11 -31l1 12M11 -31l-1 12M33 -32l-2 12M55 -34l-3 12M-43 -18l2 11M-21 -16l1 11M0 -16l0 11M21 -16l-1 11M43 -18l-2 11', .4, '#8a5c2a');
  s.shape('M-75 -60Q0 -50 75 -60Q78 -53 74 -47Q0 -37 -74 -47Q-78 -53 -75 -60Z', '#f0cd84', { ink: .85 }); let twist = ''; for (let i = 0; i < 13; i++) twist += `M${-66 + i * 11} ${-55.500 + 7 * (1 - ((i - 6) / 6) ** 2)}l5 6`; s.line(twist, .4, '#8a5c2a'); s.restore();
  bow(s, x - 62, y - 62, 1.05, YELLOW);
}
// Pussy willow and forsythia in the big jug, with an egg wherever a twig can carry one.
const TWIGS = [[[-6, 0], [-30, -52], [-72, -92], [-116, -112]], [[-4, 0], [-22, -70], [-60, -138], [-88, -168]], [[-1, 0], [-8, -86], [-22, -148], [-36, -192]], [[3, 0], [8, -80], [12, -140], [8, -196]], [[6, 0], [20, -64], [33, -118], [36, -168]], [[8, 0], [22, -38], [37, -66], [42, -100]], [[-7, 0], [-26, -30], [-58, -50], [-88, -56]]];
function bouquet(s, x, y) {
  s.save().move(x, y); for (const t of TWIGS) s.pen(t, 1.150, .5, BARK);
  s.pen([[-52, -74], [-60, -100], [-84, -128]], .8, .4, BARK); s.pen([[-14, -110], [2, -136], [-8, -170]], .8, .4, BARK); s.pen([[27, -90], [14, -112], [20, -150]], .8, .4, BARK); let cats = '', gold = '', green = '';
  const on = (p, k) => { const i = Math.min(p.length - 2, Math.floor(k)), t = k - i; return [p[i][0] + (p[i + 1][0] - p[i][0]) * t, p[i][1] + (p[i + 1][1] - p[i][1]) * t, Math.atan2(p[i + 1][1] - p[i][1], p[i + 1][0] - p[i][0])]; };
  TWIGS.forEach((t, j) => { for (let k = 0; k < 8; k++) { const [X, Y, a] = on(t, .95 + k * .29), side = k % 2 ? 1 : -1; if (j % 2 === 0) { if (k % 4 === 3) green += leaf(X, Y, 18, a + side * .7, .4); else cats += leaf(X, Y, 15, a + side * .5, .5); } else if (k % 4 === 3) green += leaf(X, Y, 18, a + side * .7, .4); else gold += petals(X + side * 5, Y, 5.500, 2.800, 4, .62, 1.5); } });
  s.shape(cats, '#ece6dc', { ink: .42 }); s.shape(green, LEAF, { ink: .42 }); s.shape(gold, YELLOW, { ink: .4 });
  for (const [X, Y, k, i] of [[-112, -110, .33, 1], [-84, -166, .33, 0], [-34, -188, .34, 2], [9, -190, .33, 3], [37, -162, .33, 6], [-66, -96, .34, 5], [-20, -138, .34, 4], [31, -100, .33, 7]]) hung(s, X, Y, k, i, (i % 3 - 1) * .06);
  s.shape('M-21 -4C-19 18 -45 26 -46 66C-46 104 -30 122 0 122C30 122 46 104 46 66C45 26 19 18 21 -4Z', '#6fb8ea', { ink: 1 }); s.clip('M-21 -4C-19 18 -45 26 -46 66C-46 104 -30 122 0 122C30 122 46 104 46 66C45 26 19 18 21 -4Z', () => { s.flat('M-50 52Q0 66 50 52L50 82Q0 96 -50 82Z', WHITE); for (const X of [-30, 0, 30]) { s.flat(petals(X, 71 + (X ? 0 : 3), 10, 4, 5, .26, 1.25), YELLOW); s.flat(circle(X, 71 + (X ? 0 : 3), 3.200), '#ff9a3c'); } s.flat('M22 20C44 40 46 96 14 122L50 122L50 20Z', '#1b1a5018'); }); s.mark('M-31 44Q-24 30 -17 24', WHITE, 1.300); s.shape(box(-26, -11, 52, 12, 6), '#8ccdf4', { ink: .85 }); s.restore();
}
const sill = {
  daffodils(s, x, y) { const at = [[-40, -46, -.2], [-21, -65, -.1], [0, -47, .05], [20, -68, .1], [41, -49, .2]]; s.line(at.map(([a, b]) => `M${a * .8 + x} ${y - 18}Q${a * .8 + x} ${y + b * .6} ${x + a} ${y + b}`).join(''), .75, DEEP); let g = ''; for (let i = 0; i < 11; i++) g += leaf(x - 45 + i * 9, y - 16, 30 + i * 7 % 13, -1.570 + (i % 3 - 1) * .24, .16); s.shape(g, LEAF, { ink: .45 }); for (const [a, b, r] of at) daffodil(s, x + a, y + b, 14, r); s.shape(box(x - 53, y - 22, 106, 22, 4), '#f08a5d', { ink: .85 }); s.flat(spots(3, [-40, -24, -8, 8, 24, 40].map(a => [x + a, y - 11])), BUTTER); },
  // hatched this morning, and already looking out of the window
  chick(s, x, y) { s.shape(circle(x, y - 24, 14), YELLOW, { ink: .75 }); s.line(`M${x - 2} ${y - 38}l-3 -6M${x + 1} ${y - 38}l2 -7`, .5); dot(s, circle(x - 5, y - 26, 1.900) + circle(x + 5, y - 26, 1.900)); s.shape(`M${x - 3.500} ${y - 21}L${x + 3.500} ${y - 21}L${x} ${y - 16}Z`, '#ff9a3c', { ink: .4 }); s.flat(oval(x - 9, y - 21, 2.600, 1.800) + oval(x + 9, y - 21, 2.600, 1.800), ROSE); painted(s, x - 21, y - 17, .28, 1, -.2); painted(s, x + 21, y - 17, .28, 4, .25); s.shape(`M${x - 34} ${y - 15}Q${x} ${y - 5} ${x + 34} ${y - 15}C${x + 32} ${y - 4} ${x + 20} ${y} ${x} ${y}C${x - 20} ${y} ${x - 32} ${y - 4} ${x - 34} ${y - 15}Z`, '#b98a56', { ink: .85 }); s.line(`M${x - 30} ${y - 10}l14 5M${x - 14} ${y - 8}l12 5M${x + 4} ${y - 6}l12 -3M${x + 18} ${y - 5}l12 -7M${x - 34} ${y - 14}l-6 -3M${x + 33} ${y - 14}l7 -4`, .4, '#6b4a2a'); },
  hyacinths(s, x, y) { let g = ''; for (const [a, l] of [[-.5, 28], [-.2, 34], [.25, 34], [.55, 26]]) g += leaf(x, y - 20, l, a - 1.570, .15); s.shape(g, LEAF, { ink: .45 }); for (const [a, b, c] of [[-13, -36, '#8f8be6'], [13, -34, '#8f8be6'], [0, -44, '#a9a5f2']]) { s.at(x + a, y + b, 1, a * .012, 1, () => { s.shape('M-4 6C-13 5 -12 -4 -9 -6C-13 -11 -10 -17 -6 -18C-8 -25 0 -31 0 -31C0 -31 8 -25 6 -18C10 -17 13 -11 9 -6C12 -4 13 5 4 6Z', c, { ink: .55 }); s.flat(spots(2, [[-5, 0], [4, 1], [0, -6], [-5, -11], [5, -10], [0, -17], [0, -24]]), '#dcdcff'); }); } s.shape(`M${x - 17} ${y - 22}L${x + 17} ${y - 22}L${x + 13} ${y}L${x - 13} ${y}Z`, WHITE, { ink: .8 }); s.flat(box(x - 15, y - 15, 30, 5, 0), YELLOW); },
};

// ---- the other rooms --------------------------------------------------------------------------------------
export const fluff = (x, y, a, b, n, q = 1.300) => { let d = ''; for (let i = 0; i <= n; i++) { const t = i / n * 6.283, m = t - 3.1416 / n; d += i ? `Q${(x + Math.cos(m) * a * q).toFixed(1)} ${(y + Math.sin(m) * b * q).toFixed(1)} ${(x + Math.cos(t) * a).toFixed(1)} ${(y + Math.sin(t) * b).toFixed(1)}` : `M${x + a} ${y}`; } return d + 'Z'; };
// The Easter lamb: sponge cake under powdered sugar, with its ribbon and its flag.
function lamb(s, x, y) {
  s.save().move(x, y); s.shape(oval(0, -4, 55, 6), WHITE, { ink: .7 }); s.line('M23 -14L31 -58', .8, '#a06a3a'); s.shape('M31 -58Q44 -62 60 -55L53 -48L58 -40Q42 -46 28.500 -42Z', WHITE, { ink: .5 }); s.flat('M39 -59.500L43 -59.500L41 -43.500L37 -44Z', '#e2483d'); s.flat('M30.500 -53Q44 -56 54.500 -50L52.500 -47Q43 -51 30 -49Z', '#e2483d');
  s.shape(fluff(9, -22, 33, 15, 10, 1.360), '#e6b068', { ink: .85 }); s.flat(fluff(8, -29, 28, 8, 8, 1.360), WHITE); s.scribble(-14, -12, 44, 9, '#c98a42', { n: 7, width: .6 }); s.shape(oval(-12, -7, 10, 5), '#e6b068', { ink: .6 }); s.shape(oval(27, -7, 10, 5), '#e6b068', { ink: .6 });
  s.shape(leaf(-37, -38, 17, 2.700, .34) + leaf(-17, -39, 17, .420, .34), '#e6b068', { ink: .6 }); s.shape(oval(-27, -33, 13, 14), '#f2c988', { ink: .8 }); s.shape(fluff(-27, -45, 11, 5, 6), WHITE, { ink: .5 }); s.line('M-35 -34q3 -3 5 0M-24 -34q3 -3 5 0M-30 -26q3 3 6 0', .45); s.flat(circle(-27, -29, 1.800), '#8a4a2a'); s.flat(oval(-35, -29, 2.400, 1.600) + oval(-19, -29, 2.400, 1.600), ROSE);
  s.shape('M-37 -23Q-26 -15 -15 -23L-14 -18Q-26 -9 -38 -18Z', YELLOW, { ink: .5 }); s.shape(circle(-26, -12, 4.200), GOLD, { ink: .5 }); s.restore();
}
// Hatched in space, and its shell is as good as any space ship.
function cosmonaut(s, x, y, k, a) { s.at(x, y, k, a, 1, () => { s.shape(circle(0, -5, 16), YELLOW, { ink: .8 }); dot(s, circle(-6, -8, 2.300) + circle(6, -8, 2.300)); s.shape('M-4 -4L4 -4L0 2Z', '#ff9a3c', { ink: .45 }); s.flat(oval(-11, -3, 2.800, 2) + oval(11, -3, 2.800, 2), ROSE); s.shape('M-14 -17L-9 -21L-4 -16L1 -21L6 -16L10 -21L14 -17C15 -30 7 -37 0 -37C-7 -37 -15 -30 -14 -17Z', WHITE, { ink: .75 }); s.shape('M-19 8L-13 2L-6 8L0 2L6 8L13 2L19 8C20 21 10 28 0 28C-10 28 -20 21 -19 8Z', WHITE, { ink: .8 }); s.flat(spots(2.600, [[-10, 15], [2, 13], [11, 17], [-3, 22], [-5, -26], [5, -28]]), SKY); s.shape(leaf(-15, 7, 13, 2.700, .4) + leaf(15, 7, 13, .440, .4), GOLD, { ink: .5 }); }); }
// Chocolate. Somebody could not wait, and ears are where everybody starts.
function chocolate(s, x, y) { s.at(x, y, .94, 0, 1, () => {
  s.shape('M-3 -36C-7 -44 -8 -50 -6 -55Q-3 -51 -1 -54Q1 -50 4 -52C5 -46 5 -40 4 -35Z', '#7d4a2c', { ink: .7 }); s.flat('M-6 -55Q-3 -51 -1 -54Q1 -50 4 -52L4 -49Q0 -46 -2 -50Q-4 -48 -6.500 -51Z', '#c99468'); s.shape('M5 -34C6 -46 10 -57 15 -57C19 -52 16 -40 11 -32Z', '#7d4a2c', { ink: .7 });
  s.shape('M-12 0C-17 -10 -14 -21 -6 -23C-13 -28 -10 -40 3 -39C15 -39 18 -28 11 -23C17 -18 17 -6 14 0Z', '#8a5433', { ink: .85 }); s.shape(circle(-14, -5, 5), '#8a5433', { ink: .6 }); s.mark('M-7 -14Q-6 -19 -2 -20M-4 -32Q-2 -36 3 -36', '#b9805a', .9); s.shape(circle(6, -31, 2.200), WHITE, { ink: .35 }); s.shape('M-7 -24Q3 -18 13 -24L13 -19Q3 -13 -7 -19Z', GOLD, { ink: .5 }); s.shape(circle(4, -14, 3.600), '#ffe08a', { ink: .5 }); s.flat(spots(1.600, [[-22, -1], [-26, -2], [20, -1]]), '#7d4a2c');
}); }
function hen(s, x, y) { s.at(x, y, 1, 0, 1, () => {
  s.shape('M-24 -20C-42 -32 -40 -50 -31 -52C-33 -44 -24 -38 -18 -36Z', WHITE, { ink: .8 }); s.shape('M17 -58C13 -66 19 -69 22 -64C22 -71 29 -71 29 -64C33 -69 38 -64 34 -57Z', '#e2483d', { ink: .6 }); s.shape('M-29 -8C-34 -28 -20 -40 -4 -34C8 -30 8 -46 12 -54C18 -64 38 -62 38 -46C38 -38 34 -34 35 -24C36 -12 28 -2 14 -2L-16 -2C-24 -2 -28 -4 -29 -8Z', WHITE, { ink: .95 });
  s.shape('M37 -50L47 -45L37 -42Z', '#ff9a3c', { ink: .55 }); s.shape('M33 -42C30 -36 32 -31 36 -32C40 -34 38 -40 36 -42Z', '#e2483d', { ink: .5 }); s.line('M23 -47q4 3 8 0', .55); s.flat(oval(23, -41, 3.500, 2.200), ROSE); s.shape('M-20 -20C-14 -30 2 -30 8 -22C8 -12 -4 -6 -14 -10C-10 -14 -16 -14 -20 -20Z', '#f3ead8', { ink: .7 });
  let hay = 'M-44 -10'; for (let i = 0; i <= 12; i++) hay += `L${-40 + i * 6.700} ${-10 - (i % 2 ? 0 : 7 + i * 5 % 4)}`; s.shape(hay + 'L44 -10C40 4 22 8 0 8C-22 8 -40 4 -44 -10Z', STRAW, { ink: .85 }); s.line('M-34 -2l16 4M-14 -4l14 6M6 -3l16 1M22 0l14 -6M-46 -12l-6 -4M44 -12l7 -5', .4, '#8a5c2a');
}); }
function duck(s, x, y, k, c, flip = 1) { s.at(x, y, k, 0, flip, () => { s.shape('M23 -23L35 -19L23 -16Z', '#ff9a3c', { ink: .5 }); s.shape('M-22 0C-30 -14 -20 -18 -16 -12C-10 -15 2 -11 5 -15C2 -20 4 -32 14 -32C25 -32 27 -20 22 -14C27 -6 22 4 10 4L-10 4C-17 4 -20 3 -22 0Z', c, { ink: .8 }); s.line('M-9 -6Q-1 -9 6 -6Q3 1 -6 0', .5); dot(s, circle(16, -24, 2)); }); }

export const easter = {
  lounge(s, w, h, o) {
    const F = f(h), S = F - 124, X = w - 144, B = o.basket || [];
    inTurns(s, leafy(s, [[14, 14], [264, 10], [w / 2, 8], [w - 264, 10], [w - 14, 14]], { sag: 8 }), 10.500); for (const [x, y, c] of [[264, 12, YELLOW], [w / 2, 10, WHITE], [w - 264, 12, YELLOW]]) bow(s, x, y, 1, c);
    // big ones in the great window, where they turn a little whenever the ship does
    for (const [x, y, k, i, a] of [[284, 92, .5, 0, .08], [366, 66, .42, 1, -.06], [452, 110, .5, 2, .05], [548, 76, .44, 3, -.08], [780, 90, .5, 6, .07]]) { s.line(`M${x} 24L${x} ${y - 46 * k}`, .5, WHITE); painted(s, x, y, k, i, a); knot(s, x, y - 46 * k - 1, .62, i % 2 ? WHITE : YELLOW); }
    sill.daffodils(s, 348, S); sill.chick(s, 598, S); sill.hyacinths(s, 766, S); bells(s, 98, 92);
    rabbit(s, 148, F + 33, .95); tulip(s, 150, F + 27, .62, ROSE); s.line(`M150 ${F + 27}L150 ${F + 38}`, .7, DEEP); s.shape(leaf(150, F + 38, 14, -2.300, .22) + leaf(150, F + 38, 14, -.840, .22), LEAF, { ink: .45 }); s.shape(`M141 ${F + 36}L159 ${F + 36}L156 ${F + 48}L144 ${F + 48}Z`, '#d9764a', { ink: .7 });
    bouquet(s, w - 52, F - 88); basket(s, X, F + 54, B);
    return { hot: { basket: [X - 76, F - 88, 152, 146] }, taken: [[w - 224, w]] };
  },
  galley(s, w, h) {
    const F = f(h), C = [SKY, YELLOW, ROSE, MINT, WHITE, CORAL, LILAC]; lamb(s, 208, F - 146); chocolate(s, 295, F - 90); s.clip(circle(116, 82, 43), () => cosmonaut(s, 95, 92, .8, -.3));
    let green = ''; for (let i = 0; i < 24; i++) { const a = i / 24 * 6.283; green += leaf(454 + Math.cos(a) * 27, 48 + Math.sin(a) * 27, 16, a + (i % 2 ? .9 : -.7), .3); } s.shape(green, LEAF, { ink: .4 });
    for (let i = 0; i < 11; i++) { const a = i / 11 * 6.283 - 1.570; s.at(454 + Math.cos(a) * 27, 48 + Math.sin(a) * 27, 1, a + 1.350, 1, () => s.shape(eggShape(15, 20), C[i % 7], { ink: .6 })); } s.flat(Array.from({ length: 11 }, (_, i) => { const a = i / 11 * 6.283 - 1.570; return circle(454 + Math.cos(a) * 27, 48 + Math.sin(a) * 27, 2.400); }).join(''), BUTTER); bow(s, 454, 20, .8, YELLOW);
    s.line(`M34 ${F - 66}Q110 ${F - 40} 190 ${F - 62}Q270 ${F - 40} 348 ${F - 66}`, .5, '#6b4a35'); [[58, 0], [96, 1], [136, 2], [176, 4], [216, 3], [256, 6], [296, 9], [330, 7]].forEach(([x, i], j) => painted(s, x, F - 38 - [4, 0, 0, 5, 5, 0, 0, 4][j], .3, i, (j % 3 - 1) * .08)); return {};
  },
  garden(s, w, h, o) {
    // the glass from the left edge of the meadow to the right one, t from 0 to 1
    const bez = (t, a, b, c, d) => a * (1 - t) ** 3 + 3 * b * t * (1 - t) ** 2 + 3 * c * t * t * (1 - t) + d * t ** 3, dome = t => [bez(t, 0, 10, w - 10, w), bez(t, h, -h * .27, -h * .27, h) + 13], n = 2 * Math.round(w / 400), at = Array.from({ length: n + 1 }, (_, i) => dome(.16 + .68 * i / n)), sag = 20;
    for (let i = 0; i < n; i++) { const [x0, y0] = at[i], [x1, y1] = at[i + 1]; painted(s, (x0 + x1) / 2, (y0 + y1) / 2 + sag + 34, .5, i + 3, .06); s.line(`M${(x0 + x1) / 2} ${(y0 + y1) / 2 + sag}l0 12`, .5, WHITE); } at.forEach(([x, y], i) => { s.line(`M${x} ${y}l0 26`, .5, WHITE); painted(s, x, y + 52, .64, i * 3 + 2, (i % 3 - 1) * .05); });
    inTurns(s, leafy(s, at, { sag, size: 25, gap: 19 }), 12); at.forEach(([x, y], i) => knot(s, x, y, 1.250, i % 2 ? WHITE : YELLOW));
    for (const [i, q] of [.02, .058, .094, .15, .185, .215, .262, .455, .478, .56, .582, .612, .72, .755, .81, .845, .9, .935, .975].entries()) patch(s, w * q, h + 1, i, .9 + (i * 3 % 4) * .1);
    // the pond: a family outing, and the mother has been given ears as well
    const p = w * .35; duck(s, p - 29, h - 18, 1, WHITE); ears(s, p - 15, h - 49, .4, 9); for (const [x, k] of [[-69, .5], [-97, .46], [-123, .5]]) duck(s, p + x, h - 17, k, YELLOW); s.mark(`M${p - 59} ${h - 11}l58 0M${p - 81} ${h - 12}l20 0M${p - 133} ${h - 12}l18 0`, WHITE, .5);
    const lamps = []; if (o.night) for (let i = 0; i < n; i++) for (const t of [.2, .8]) { const x = at[i][0] + (at[i + 1][0] - at[i][0]) * t, y = at[i][1] + (at[i + 1][1] - at[i][1]) * t + 4 * sag * t * (1 - t) + 13, c = t < .5 ? '#ffe08a' : '#fff6d0'; s.shape(circle(x, y, 4.500), c, { ink: .4 }); lamps.push([x, y, c, 1.500]); } return { lamps };
  },
  workshop(s, w, h) {
    const F = f(h), J = [['#5aa6e8', 0], ['#f0c02c', 2], ['#ef6a5a', 6], ['#62b765', 9]]; ears(s, w - 118, F - 125, .78, 15);
    // fresh from the dye, and hung up to dry like the washing
    s.line(`M213 ${F - 184}Q280 ${F - 160} 356 ${F - 191}`, .55, '#6b4a35'); [[232, -146, 0], [262, -142, 3], [292, -142, 4], [322, -146, 1]].forEach(([x, y, i], j) => { painted(s, x, F + y - 6, .33, i, (j % 3 - 1) * .07); s.shape(box(x - 3, F + y - 32, 6, 15, 2), '#e0b070', { ink: .45 }); });
    J.forEach(([c, i], j) => { const x = 206 + j * 37, y = F - 88; if (j % 2) { s.line(`M${x + 6} ${y - 24}l10 -20`, .8, '#9aa3b8'); painted(s, x - 2, y - 32, .28, i, .2); } s.shape(box(x - 13, y - 30, 26, 30, 4), '#eef6fb', { ink: .75 }); s.flat(box(x - 11, y - 21, 22, 19, 3), c); s.mark(`M${x - 7} ${y - 25}l0 12`, WHITE, .7); }); s.flat(spots(2.200, [[196, F - 84], [238, F - 82], [268, F - 85], [305, F - 82]]), '#5aa6e8'); s.flat(spots(2.200, [[222, F - 83], [287, F - 82], [334, F - 84]]), '#ef6a5a'); return {};
  },
  // Long enough to show above any cap: whoever sits down here has ears.
  bridge(s, w, h) { const F = f(h); s.shape(box(147, F - 103, 68, 10, 5), YELLOW, { ink: .8 }); s.lineWidth /= 1.500; ears(s, 181, F - 100, 2.100, 15.500); s.lineWidth *= 1.500; const x = 312, y = F - 93; s.line(`M${x - 5} ${y - 10}Q${x - 12} ${y - 26} ${x - 13} ${y - 38}M${x} ${y - 10}L${x + 1} ${y - 50}M${x + 5} ${y - 10}Q${x + 12} ${y - 24} ${x + 14} ${y - 36}`, .7, DEEP); s.shape(leaf(x - 3, y - 10, 28, -2, .16) + leaf(x + 3, y - 10, 30, -1.200, .16), LEAF, { ink: .45 }); daffodil(s, x - 13, y - 38, 11, -.2); daffodil(s, x + 1, y - 51, 11); daffodil(s, x + 15, y - 36, 11, .2); s.shape(`M${x - 13} ${y - 17}L${x + 13} ${y - 17}L${x + 10} ${y}L${x - 10} ${y}Z`, '#6fb8ea', { ink: .75 }); return {}; },
  // The warmest place on board, and the hens know it.
  reactor(s, w, h) { const F = f(h); hen(s, w / 2 + 36, F + 40); painted(s, w / 2 + 84, F + 38, .26, 1, .5); painted(s, w / 2 - 14, F + 40, .26, 0, -.4); s.line(`M${w / 2 + 82} ${F - 30}l8 0l-8 9l8 0M${w / 2 + 94} ${F - 46}l6 0l-6 7l6 0`, .5); return {}; },
  // The whole ship has ears now, and hens would like the dish. Its nose is painted like an egg.
  hull(s, P) {
    const C = P.by.chapel, w = P.width, R = w + 640, lw = s.lineWidth, B = '#efe6d2'; s.lineWidth = lw * .46; ears(s, -204, -290, 3.600, 50); s.lineWidth = lw;
    for (const [x, y, i, a] of [[-150, -434, 2, .1], [-194, -424, 0, -.2], [-104, -414, 1, .25]]) painted(s, x, y, .82, i, a); let hay = 'M-226 -400'; for (let i = 0; i <= 12; i++) hay += `L${-220 + i * 13} ${-402 + i * 2.600 - (i % 2 ? 2 : 14 + i * 5 % 7)}`; s.shape(hay + 'L-58 -370L-140 -350Z', STRAW, { ink: .9 }); s.shape('M-222 -404C-222 -336 -96 -314 -62 -372Z', B, { ink: 1.100 });
    const nose = `M${w + 24} -27L${w + 90} -28C${w + 430} -10 ${R} 380 ${R + 10} 700C${R - 16} 1160 ${w + 390} 1486 ${w + 60} 1496L${w + 24} 1496Z`, band = (y, h, d, c, ink = .8) => { let a = `M${w} ${y}`, b = ''; for (let i = 0; i <= 11; i++) { a += `L${w + i * 62} ${y + (i % 2 ? -d : 0) - i * 5}`; b = `L${w + i * 62} ${y + h + (i % 2 ? -d : 0) - i * 5}` + b; } s.shape(a + b + 'Z', c, { ink }); };
    s.clip(nose, () => { band(1110, 50, 40, YELLOW, 1); band(1160, 44, 40, WHITE, 1); band(1206, 14, 40, CORAL, .8); band(1388, 46, 34, SKY, 1); band(1434, 80, 34, YELLOW, 1); }); s.shape(spots(23, [58, 142, 226, 310, 394, 478].map((x, i) => [w + x, 792 - i * 3])), ROSE, { ink: 1 }); s.flat(spots(9, [58, 142, 226, 310, 394, 478].map((x, i) => [w + x, 792 - i * 3])), WHITE); s.line(nose.replace(/L[^L]*Z$/, ''), 1.600);
    for (const run of [[[C.x - 50, C.y + C.h * .43 + 8], [C.x + C.w * .22, C.y + 34], [C.x + C.w / 2 - 22, C.y - 42]], [[C.x + C.w / 2 + 22, C.y - 42], [C.x + C.w * .78, C.y + 34], [C.x + C.w + 50, C.y + C.h * .43 + 8]]]) inTurns(s, leafy(s, run, { sag: 5, size: 34, gap: 25, every: 3 }), 17); return {};
  },
};
