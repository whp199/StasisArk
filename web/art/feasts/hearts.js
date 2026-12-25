// Valentine's Day the way a school class keeps it: paper hearts on strings, and one big red box
// into which everybody puts a card for everybody else, so that nobody is left out.

import { INK, WHITE, box, circle, dice, mix, star, write } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { CAST } from '../cast.js';

const RED = '#e23b4b', ROSE = '#ff7d95', PINK = '#ffb9ca', CREAM = '#fff3e4', PLUM = '#5a1030', CARD = '#c98f5a', THREAD = '#9a5a6a', PAPER = [RED, PINK, ROSE, CREAM];
const f = h => h - FLOOR, bez = (t, a, b, c, d) => a * (1 - t) ** 3 + 3 * b * t * (1 - t) ** 2 + 3 * c * t * t * (1 - t) + d * t ** 3;

// ---- hanging things up: other looks use these too ------------------------------------------
// A string that sags from point to point. `hang(x, y, lean, i)` puts something where each thing belongs on it.
export function strung(s, points, { sag = 20, gap = 48, color = THREAD, width = .5 }, hang) {
  let i = 0; for (let j = 0; j < points.length - 1; j++) {
    const [x0, y0] = points[j], [x1, y1] = points[j + 1], n = Math.max(1, Math.round(Math.hypot(x1 - x0, y1 - y0) / gap)); s.line(`M${x0} ${y0}Q${(x0 + x1) / 2} ${(y0 + y1) / 2 + sag * 2} ${x1} ${y1}`, width, color);
    for (let k = 0; k < n; k++) { const t = (k + .5) / n; hang(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + 4 * sag * t * (1 - t), Math.atan2(y1 - y0 + 4 * sag * (1 - 2 * t), x1 - x0), i++); }
  }
}
// The crowns of the garden's trees, by the same dice as in rooms.js: [x, lower edge, half as wide].
export function crowns(w, h, season) {
  const r = dice(31), n = Math.round(w / 190), dots = { spring: 6, autumn: 4 }[season] || 3, out = []; for (let i = 0; i < n; i++) { const x = 60 + i * (w - 120) / (n - 1), k = 52 + r() * 46, y = h - 84 - r() * 44; if (Math.abs(x - w * .5) < 150) continue; for (let j = 0; j < dots * 2; j++) r(); out.push([x, y, k]); } return out;
}
// How high up the glass of the garden is at x.
export function glass(w, h, x) { let a = 0, b = 1; for (let i = 0; i < 16; i++) { const t = (a + b) / 2; if (bez(t, 0, 10, w - 10, w) < x) a = t; else b = t; } return bez(a, h, -h * .27, -h * .27, h); }
// The ship's outline where no room is painted over it: the roof of the radio tower, the dome, the nose. Each goes from 0 to 1.
export function skyline(P) {
  const G = P.by.garden, w = P.width; return { roof: t => [-424 + 436 * t, -300], dome: t => [G.x + bez(t, 0, 10, G.w - 10, G.w), G.y + bez(t, G.h, -G.h * .27, -G.h * .27, G.h)], nose: t => [w + bez(t, 90, 430, 640, 650), bez(t, -28, -10, 380, 700)] };
}
// Evenly along such a curve: `on(x, y, lean, i)`. Whoever leans that way stands upright on the ship.
export function along(curve, gap, on, from = 0, to = 1) {
  const p = Array.from({ length: 121 }, (_, i) => curve(from + (to - from) * i / 120)), d = [0]; for (let i = 1; i < 121; i++) d.push(d[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1])); const n = Math.max(1, Math.round(d[120] / gap));
  for (let k = 0, i = 1; k < n; k++) { const q = (k + .5) / n * d[120]; while (d[i] < q) i++; const t = (q - d[i - 1]) / (d[i] - d[i - 1]), [a, b] = p[i - 1], [e, g] = p[i]; on(a + (e - a) * t, b + (g - b) * t, Math.atan2(g - b, e - a), k); }
}

// ---- paper hearts ------------------------------------------------------------------------
export const heart = (x, y, r) => `M${x} ${y + r}C${x - r * .34} ${y + r * .62} ${x - r * 1.12} ${y + r * .22} ${x - r} ${y - r * .36}C${x - r * .9} ${y - r * .96} ${x - r * .2} ${y - r} ${x} ${y - r * .42}C${x + r * .2} ${y - r} ${x + r * .9} ${y - r * .96} ${x + r} ${y - r * .36}C${x + r * 1.12} ${y + r * .22} ${x + r * .34} ${y + r * .62} ${x} ${y + r}Z`;
// Cut out of folded paper, so one half lies in the shade.
export function folded(s, x, y, r, c, a = 0, ink = .65) { s.at(x, y, 1, a, 1, () => { s.shape(heart(0, 0, r), c, { ink }); s.flat(`M0 ${r}C${r * .34} ${r * .62} ${r * 1.12} ${r * .22} ${r} ${-r * .36}C${r * .9} ${-r * .96} ${r * .2} ${-r} 0 ${-r * .42}Z`, mix(c, PLUM, .17)); s.line(`M0 ${-r * .36}L0 ${r * .84}`, .28, mix(c, PLUM, .5)); }); }
// A solid patch on the ink layer, where edges stay sharp: for eyes and the like.
export const dot = (s, d, c = INK) => { s.ink.fillStyle = c; s.ink.fill(new Path2D(d)); };
const small = (s, x, y, r, c) => s.shape(heart(x, y, r), c, { ink: .28, inkColor: mix(c, PLUM, .45) });
// One thread from the ceiling with a few hearts on it: [[y, r], ...].
const drop = (s, x, y0, on, i = 0) => { s.line(`M${x} ${y0}L${x} ${on.at(-1)[0]}`, .35, '#d9a0ae'); on.forEach(([y, r], k) => folded(s, x, y, r, PAPER[(i + k) % 4], ((i * 5 + k * 3) % 5 - 2) * .06)); };
// The big one with a border of paper lace.
export function lace(s, x, y, r, c = RED, ink = .65) {
  const right = [[0, -.42, .2, -1, .9, -.96, 1, -.36], [1, -.36, 1.12, .22, .34, .62, 0, 1]].flatMap(q => [0, 1, 2, 3, 4, 5].map(i => [bez(i / 6, q[0], q[2], q[4], q[6]), bez(i / 6, q[1], q[3], q[5], q[7])])), all = [[0, -.6], ...right.slice(1), [0, 1], ...right.slice(1).reverse().map(([a, b]) => [-a, b])];
  let d = ''; all.forEach(([a, b], i) => { const [e, g] = all[(i + 1) % all.length]; d += `${i ? 'L' : 'M'}${x + a * r} ${y + b * r}Q${x + ((a + e) / 2 + (g - b) * .95) * r} ${y + ((b + g) / 2 - (e - a) * .95) * r} ${x + e * r} ${y + g * r}`; }); s.shape(d + 'Z', WHITE, { ink });
  for (const [a, b] of all) s.flat(circle(x + a * r * .97, y + b * r * .97, r * .045), '#ee8ea2'); folded(s, x, y + r * .02, r * .78, c, 0, ink);
}

// ---- cards ---------------------------------------------------------------------------------
const COVERS = [[CREAM, 1], [PINK], ['#ffe08a'], ['#bfe3ff', 1], [WHITE], ['#c9efd6', 1], [ROSE], ['#dccdf7']];
function valentine(s, x, y, i, a = 0, k = 1) {
  const [c, letter] = COVERS[i % COVERS.length]; s.at(x, y, k, a, 1, () => { s.shape(box(-18, -13, 36, 26, 2), c, { ink: .55 }); if (letter) { s.line('M-17 -12L0 3L17 -12', .35, mix(c, PLUM, .55)); small(s, 0, 2, 5.5, RED); } else if (i % 8 === 2) s.shape(star(0, 0, 9.5), '#ee7c33', { ink: .28, inkColor: '#a8481a' }); else small(s, 0, 0, 8, i % 8 === 1 || i % 8 === 4 ? RED : WHITE); });
}
// The box itself. It has a slot like a mouth, so somebody gave it eyes too, and now everybody feeds it.
function letterbox(s, x, y, n = 0) {
  const W = 67, H = 112, D = 21, open = n > 4, full = n > 12, r = dice(5); s.save().move(x, y);
  if (open) {
    s.shape(`M${-W + D} ${-H - D}L${W + D} ${-H - D}L${W + D + 9} ${-H - D - 25}L${-W + D + 6} ${-H - D - 28}Z`, CARD, { ink: .8 }); s.shape(`M${-W} ${-H}L${-W + D} ${-H - D}L${W + D} ${-H - D}L${W} ${-H}Z`, '#5f1c2a', { ink: .8 });
    s.shape(`M${W} ${-H}L${W + D} ${-H - D}L${W + D + 27} ${-H - D + 5}L${W + 27} ${-H + 9}Z`, CARD, { ink: .8 });
    for (const [m, up] of full ? [[8, 24], [6, 5]] : [[Math.min(5, n - 3), 3]]) for (let i = 0; i < m; i++) { const t = m > 1 ? i / (m - 1) : .5; valentine(s, -W + 27 + t * (2 * W - 36), -H - 9 - up * (.75 + r() * .5) - (full ? 9 * Math.sin(t * 3.14) : 0), i * 3 + (up > 5 ? 1 : 2), (t - .5) * .9 + (r() - .5) * .34, 1.06); }
    s.shape(`M${-W} ${-H}L${-W + D} ${-H - D}L${-W + D - 29} ${-H - D - 3}L${-W - 28} ${-H + 7}Z`, CARD, { ink: .8 });
  }
  s.shape(`M${W} ${-H}L${W + D} ${-H - D}L${W + D} ${-D}L${W} 0Z`, '#b32a3b', { ink: .9 }); if (!open) { s.shape(`M${-W} ${-H}L${-W + D} ${-H - D}L${W + D} ${-H - D}L${W} ${-H}Z`, '#f0686e', { ink: .9 }); s.shape(`M-14 ${-H}L${D - 14} ${-H - D}L${D + 8} ${-H - D}L8 ${-H}Z`, '#ffe9b8', { ink: .3 }); }
  s.shape(`M${-W} ${-H}L${W} ${-H}L${W} 0L${-W} 0Z`, RED); for (const [a, b, q] of [[-W + 10, -H + 14, 40], [-6, -H + 11, 58], [-W + 12, -20, 48], [16, -26, 40]]) s.scribble(a, b, q, 13, '#ee5a62', { n: 5, width: .9 });
  for (const q of [-1, 1]) s.shape(`M${q * W} 0L${q * (W - 17)} 0L${q * (W - 6)} -6L${q * W} -15Z`, CARD, { ink: .3 }); s.shape(`M${-W} ${-H}L${W} ${-H}L${W} 0L${-W} 0Z`, null, { cover: false });
  // the eyes look out for whoever comes with a card, and up at the heap when there is one
  for (const [a, b, q] of [[-25, -85, 14], [24, -87, 12.5]]) { s.shape(circle(a, b, q), WHITE, { ink: .7 }); dot(s, circle(a + (full ? 2 : -4), b + (full ? -5 : 3), q * .5)); dot(s, circle(a + (full ? 0 : -6), b + (full ? -7.4 : .8), q * .17), WHITE); } for (const q of [-1, 1]) small(s, q * 54, -66, 6, '#ff9aa8');
  s.shape('M-46 -64C-20 -55 20 -55 46 -64C46 -52 40 -48 26 -45C10 -42 -10 -42 -26 -45C-40 -48 -46 -52 -46 -64Z', '#3a1420', { ink: .8 });
  if (n) s.clip('M-60 -56Q0 -44 60 -56L80 30L-80 30Z', () => { for (const [a, b, i, e] of [[4, -39, 0, .1], [-24, -42, 1, .32], [30, -42, 3, -.3]].slice(0, n)) valentine(s, a, b, i, e, .92); });
  [...'VALENTINES'].forEach((g, i) => s.at(-51 + i * 11.6, -13 + (i % 3 - 1) * 1.6, 1, ((i * 7) % 5 - 2) * .05, 1, () => write(s, g, 0, 0, 11.5, CREAM, .8))); s.shape(star(W + 11, -72, 7.5), '#ffd65c', { ink: .3 }); small(s, W + 11, -40, 7, PINK); s.restore();
  if (full) for (const [a, b, i, e] of [[-92, -9, 5, -.16], [-74, -3, 2, .12], [98, -4, 0, .1]]) valentine(s, x + a, y + b, i, e, .95);
}
// Everybody aboard, cut out of one long strip of paper. They hold hands.
function dolls(s, x, y, gap = 40) {
  const all = Object.values(CAST).flat(), n = all.length + 1, mid = n >> 1; for (let i = 0; i < n; i++) {
    const cap = i === mid, L = cap ? { hair: { color: '#6b4a35' }, wear: { color: '#2b3c70' } } : all[i - (i > mid)], g = gap / 2, hair = L.hair.color; s.at(x + (i - (n - 1) / 2) * gap, y, 1, 0, 1, () => {
      s.shape(`M${-g} -31L-8 -29C-5 -33 5 -33 8 -29L${g} -31L${g} -25L10 -21L16 -6L8 -5L8 0L2 0L1 -5L-1 -5L-2 0L-8 0L-8 -5L-16 -6L-10 -21L${-g} -25Z`, CREAM, { ink: .4 }); s.flat('M-6 -28L6 -28L12 -8L-12 -8Z', L.wear.color); small(s, 0, -17, 4.6, cap ? '#ffd65c' : RED);
      s.shape(circle(0, -39, 9.5), CREAM, { ink: .4 }); s.shape('M-9.5 -37C-12 -54 12 -54 9.5 -37C5 -43 -5 -43 -9.5 -37Z', hair, { ink: .3 }); if (cap) { s.shape('M-11 -45C-14 -56 14 -56 11 -45Z', WHITE, { ink: .35 }); s.shape(box(-11, -47, 22, 4, 1.5), '#28396b', { ink: .25 }); } s.line('M-3.4 -37l0 .6M3.4 -37l0 .6', .62, '#3a2a35');
    });
  }
}

// ---- small things for the other rooms ------------------------------------------------------------
function cookie(s, x, y, r, c, a = 0) { s.at(x, y, 1, a, 1, () => { s.shape(heart(0, 0, r), '#dba25c', { ink: .5 }); small(s, 0, -.4, r * .68, c); }); }
// Red paper that has a hole in it now, and the scissors that made it.
function scraps(s, x, y, k, under) { s.at(x, y, k, -.08, 1, () => { s.shape('M-30 8L-22 -13L24 -13L20 8Z', RED, { ink: .5 }); s.shape(heart(-2, -3, 8.5), under, { ink: .4 }); s.pen([[33, 6], [64, -5]], 1.1, .5, '#5f6a86'); s.pen([[34, -4], [65, 5]], 1.1, .5, '#5f6a86'); for (const [a, b] of [[29, 8], [29, -6]]) s.line(circle(a, b, 4.6), .8, '#3f86c4'); }); }
function balloon(s, x, y, r, c, [a, b]) { s.line(`M${x} ${y + r}C${x - 12} ${y + r + 40} ${(x + a) / 2 + 14} ${(y + b) / 2 + 20} ${a} ${b}`, .4, '#a58a9c'); s.shape(`M${x - 5} ${y + r + 6}L${x} ${y + r - 3}L${x + 5} ${y + r + 6}Z`, c, { ink: .5 }); s.shape(heart(x, y, r), c, { ink: .85 }); s.mark(`M${x - r * .66} ${y - r * .28}q${r * .06} ${-r * .3} ${r * .32} ${-r * .34}`, WHITE, 1.1); }
function robin(s, x, y, flip = 1) { s.at(x, y, 1, 0, flip, () => { s.line('M-1 9l0 7M5 9l0 7', .4); s.shape('M-9 0L-25 -4L-23 4L-8 7Z', '#7a5236', { ink: .5 }); s.shape('M-12 2C-12 -8 -4 -12 2 -12C4 -20 17 -20 18 -10C18 -5 16 -4 15 0C13 8 6 11 -1 11C-8 11 -12 8 -12 2Z', '#9a6b4a', { ink: .6 }); s.shape('M17 -8C17 2 11 10 2 10C5 5 6 -4 11 -9Z', '#f0673a', { ink: .3 }); s.shape('M17 -12L24 -10L17 -7Z', '#ffc84a', { ink: .35 }); s.line('M11 -12l0 .6', .8); }); }

export const hearts = {
  lounge(s, w, h, o) {
    const F = f(h); dolls(s, w / 2, F - 124);
    for (const [q, on, i] of [[.222, [[92, 13], [126, 9]], 0], [.27, [[80, 10], [118, 16]], 2], [.32, [[74, 14], [104, 9]], 1], [.68, [[74, 14], [104, 9]], 3], [.73, [[80, 10], [118, 16]], 0], [.778, [[92, 13], [126, 9]], 2]]) drop(s, w * q, 0, on, i);
    strung(s, [[4, 4], [w * .34, 5], [w * .66, 5], [w - 4, 4]], { sag: 21, gap: 43 }, (x, y, a, i) => folded(s, x, y + (i % 2 ? 9 : 14), i % 2 ? 11.5 : 18, PAPER[(i * 3) % 4], a * .7));
    lace(s, 102, 108, 40); folded(s, 28, 150, 11, ROSE, -.3); folded(s, 172, 80, 10, PINK, .25);
    // the rule of the day, above the box
    s.at(906, 112, 1, -.03, 1, () => { s.shape(box(-76, -28, 152, 56, 3), CREAM, { ink: .7 }); write(s, 'ONE FOR', 0, -11, 15, RED, 1); write(s, 'EVERYBODY', 0, 12, 15, RED, 1); for (const q of [-1, 1]) s.at(q * 73, -26, 1, q * .7, 1, () => s.shape(box(-12, -5, 24, 10, 1), '#ffe6a8', { ink: .35 })); });
    letterbox(s, 896, F + 44, o.box || 0); scraps(s, 344, F + 46, 1.05, '#8fd0c0'); s.line(`M106 ${F - 126}l0 5`, .35, THREAD); folded(s, 106, F - 113, 8.5, RED, .1, .5);
    return { hot: { box: [826, F - 98, 166, 144] }, taken: [[800, 990]] };
  },
  galley(s, w, h) {
    const F = f(h); for (let i = 0; i < 8; i++) { const x = 206 + i * 24.4; s.line(`M${x} 56l0 6`, .35, THREAD); folded(s, x, 68, 8, PAPER[(i * 3) % 4], (i % 3 - 1) * .1, .5); } lace(s, 442, 64, 38);
    strung(s, [[20, F - 66], [132, F - 66], [244, F - 66], [356, F - 66]], { sag: 12, gap: 37 }, (x, y, a, i) => folded(s, x, y + (i % 2 ? 10 : 14), i % 2 ? 10 : 15, [CREAM, ROSE, PINK][i % 3], a * .6));
    // hearts straight from the oven, and one more that the coffee machine made by itself
    s.shape(`M200 ${F - 146}L206 ${F - 156}L218 ${F - 156}L224 ${F - 146}Z`, WHITE, { ink: .5 }); for (const [x, y, c, a] of [[-19, -38, WHITE, -.2], [3, -40, ROSE, .1], [24, -38, RED, .25], [-32, -23, RED, -.35], [-11, -23, PINK, .05], [11, -23, WHITE, -.1], [33, -23, ROSE, .3]]) cookie(s, 212 + x, F - 146 + y, 12.5, c, a); s.shape(box(164, F - 162, 96, 8, 4), WHITE, { ink: .65 });
    s.shape(heart(76, F - 164, 10), WHITE, { ink: .4, inkColor: '#b89a88' }); for (const [x, y] of [[410, 34], [451, 27], [426, 20]]) small(s, x, F - 196 + y, 7, x > 440 ? ROSE : RED);
    return {};
  },
  garden(s, w, h, o) {
    const C = crowns(w, h, o.season); C.forEach(([x, y, k], i) => { for (const [a, b, r, q] of [[-.52, -.4, 13, 1], [.08, -.82, 17, 0], [.56, -.3, 14, 2]]) folded(s, x + a * k, y + b * k, r, PAPER[(i + q) % 4], (q - 1) * .2); if (i % 2 && i !== 3) { const X = x + k * .42; s.line(`M${X} ${y - 2}l0 24`, .4, THREAD); folded(s, X, y + 31, 11, PAPER[(i + 1) % 4], .08); } });
    const l = w / 2; for (const [a, b, r, i] of [[-40, 132, 11, 0], [-6, 164, 13, 1], [38, 148, 12, 0], [20, 112, 9, 2]]) folded(s, l + a, h - b, r, PAPER[i], a / 200);
    // breakfast for the birds
    const [x, y, k] = C[3], X = x + k * .3; s.line(`M${X} ${y}l0 26`, .5, THREAD); s.shape(heart(X, y + 42, 19), '#dba25c', { ink: .7 }); for (const [a, b] of [[-9, -6], [-2, 3], [8, -5], [4, -1], [-6, 1], [1, 10], [11, 0]]) s.flat(circle(X + a, y + 42 + b, 1.9), a % 2 ? '#7a4a2a' : '#fff0c0'); robin(s, X - 24, y + 23); robin(s, X + 36, h - 26, -1);
    // balloons on the bench, except for the one that is up at the glass
    const tie = [w * .63 + 117, h - 68]; for (const [a, b, r, c] of [[1326, 134, 23, PINK], [1484, 120, 24, ROSE], [1393, 96, 29, RED]]) balloon(s, a, b, r, c, tie); balloon(s, 1104, 44, 22, RED, [1090, 118]); return {};
  },
  library(s, w, h) {
    const mid = h * .47, F = f(h); for (let i = 0; i < 13; i++) { const x = 18 + i * (w - 36) / 12; s.line(`M${x} ${mid + 16}l0 6`, .35, '#5a2a2a'); folded(s, x, mid + (i % 2 ? 29 : 32), i % 2 ? 8 : 11, PAPER[(i * 3) % 4], (i % 3 - 1) * .1, .5); } drop(s, w / 2 - 20, 48, [[74, 9], [104, 15]], 1); drop(s, w / 2 + 22, 50, [[92, 12], [128, 8]], 0);
    // a card for everybody means that no pigeonhole stays empty
    for (let i = 0; i < 9; i++) { const X = 204 + (i % 3) * 26, Y = mid + 54 + Math.floor(i / 3) * 30; if (![1, 3, 4, 8].includes(i)) s.shape(box(X + 3, Y + 5, 16, 14, 1), [PINK, '#ffe08a', '#bfe3ff', ROSE, '#c9efd6'][i % 5], { ink: .4 }); small(s, X + 11, Y + (i % 5 ? 11 : 12), 4, i % 4 === 3 ? CREAM : RED); }
    s.shape(heart(236, F - 46, 24), ROSE, { ink: .75 }); s.mark(`M221 ${F - 54}q2 -8 9 -9`, WHITE, .8); return {};
  },
  bridge(s, w, h) {
    const F = f(h); strung(s, [[30, 34], [w * .33, 46], [w * .64, 52], [w - 36, 60]], { sag: 11, gap: 33 }, (x, y, a, i) => folded(s, x, y + (i % 2 ? 8 : 12), i % 2 ? 9 : 14, PAPER[(i * 3) % 4], a * .7));
    // the captain is one of everybody
    lace(s, w * .4, F - 72, 22, RED, .5); valentine(s, w * .7, F - 112, 0, -.08, 1.15); return {};
  },
  workshop(s, w, h) {
    const F = f(h), T = F - 88; strung(s, [[214, 156], [w - 36, 142]], { sag: 12, gap: 47 }, (x, y, a, i) => { valentine(s, x, y + 15, [1, 5, 2, 0, 6][i % 5], a * .8); s.shape(box(x - 2.5, y - 5, 5, 11, 1), '#d9a866', { ink: .35 }); });
    scraps(s, 186, T - 6, 1.15, '#cf9259'); s.shape(box(262, T - 26, 24, 27, 4), WHITE, { ink: .6 }); s.shape(box(264, T - 17, 20, 11, 1), '#5aa6e8', { ink: .35 }); s.pen([[275, T - 26], [283, T - 48]], 1, .7, '#b97b45'); s.shape(box(300, T - 22, 22, 22, 4), '#e3f3fb', { ink: .6 }); s.flat(box(302, T - 14, 18, 12, 3), ROSE); s.shape(box(299, T - 27, 24, 7, 2), RED, { ink: .5 }); for (const [x, c, a] of [[128, RED, .3], [142, PINK, -.2], [338, ROSE, .15]]) folded(s, x, T - 5, 8, c, a, .45); return {};
  },
  gallery(s, w) { for (const [x, l, r, i] of [[142, 14, 9, 0], [255, 22, 12, 2], [14, 30, 8, 1], [w - 13, 26, 9, 3]]) { s.line(`M${x} 12l0 ${l}`, .4, THREAD); folded(s, x, 14 + l + r * .4, r, PAPER[i], (i % 3 - 1) * .12, .55); } return {}; },
  radio(s, w, h) { const F = f(h); strung(s, [[4, 2], [w * .5, 5], [w - 4, 2]], { sag: 10, gap: 31 }, (x, y, a, i) => folded(s, x, y + (i % 2 ? 7 : 10), i % 2 ? 7.5 : 11, PAPER[(i * 3) % 4], a * .7, .5)); for (const x of [46, w - 46]) folded(s, x, F - 28, 15, ROSE); return {}; },
  // The ship has a heart, down here. Somebody made that clear, and left her a card.
  reactor(s, w, h) { const F = f(h); lace(s, w / 2, 108, 47, RED, .8); valentine(s, w / 2 - 52, F - 37, 1, -.1, 1); return {}; },
  cinema(s, w) { for (const x of [20, w - 20]) { s.shape(box(x - 21, 186, 42, 10, 3), CREAM, { ink: .6 }); folded(s, x, 194, 15, PINK); } return {}; },
  // Hearts and small lamps along the top of the ship, and she wears her largest one over the star.
  hull(s, P) {
    const S = skyline(P), lamps = [], row = (x, y, a, i) => { const up = q => [x + Math.sin(a) * q, y - Math.cos(a) * q], r = i % 4 ? 27 : 38; if (i % 2) { const [X, Y] = up(15); s.shape(circle(X, Y, 11), '#ffe3a0', { ink: .7 }); lamps.push([X, Y, '#ffb3a0', 2.8]); } else folded(s, ...up(r + 5), r, PAPER[(i / 2) % 4], a, 1); };
    for (const [x, r, i] of [[-404, 38, 0], [-258, 25, 1], [-22, 34, 2]]) folded(s, x, -304 - r, r, PAPER[i], 0, 1); along(S.dome, 62, row, .05, .95); along(S.nose, 66, row, .24, .95);
    s.shape(heart(-338, -414, 32), RED, { ink: 1.1 }); lace(s, P.width + 236, 146, 92, RED, 1.1); return { lamps };
  },
};
