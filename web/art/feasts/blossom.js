// The first of May and everything that is in flower. A branch of cherry reaches across the great
// window, the ribbons of the maypole fly in the garden, the swallows have young ones, and because
// it is the day of the workers the tools have the day off.

import { INK, WHITE, box, circle, dice, mix, petals, star, write } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { dot, knot, leaf, leafy, oval, spots } from './easter.js';
import { crowns, glass } from './hearts.js';

const PINK = '#ffbdd2', ROSE = '#f791b2', PALE = '#fff1f5', GREEN = '#8fd07a', DEEP = '#4f9a5a', BARK = '#94644a', BLUE = '#3f5fa8', PAPER = '#fffdf0';
const RIBBONS = ['#ff9db8', '#8fd0f5', '#ffd65c', '#b5e08c', '#cbb0f0', '#ff9f6e'];
const f = h => h - FLOOR, n1 = v => v.toFixed(1);

// ---- flowers --------------------------------------------------------------------------------------
// 0 cherry, 1 daisy, 2 poppy, 3 cornflower, 4 buttercup, 5 a small lilac one: colour, petals, eye, how large the eye is.
const KINDS = [
  [PINK, (x, y, r) => petals(x, y, r * .86, r * .56, 5, .5, 1.42), '#e2557f', .24], [WHITE, (x, y, r) => r > 10.8 ? petals(x, y, r * .95, r * .64, 9, .21, 1.18) : petals(x, y, r * .92, r * .7, 8, .27, 1.24), '#ffc93d', .4],
  ['#f4614f', (x, y, r) => petals(x, y, r * .8, r * .66, 4, .62, 1.48), '#3a2a30', .27], ['#7f9ff6', (x, y, r) => petals(x, y, r * .98, r * .64, 8, .15, 1.06), '#2f3f9a', .3],
  ['#ffd84f', (x, y, r) => petals(x, y, r * .84, r * .6, 5, .52, 1.4), '#e09a2a', .26], ['#cbb0f0', (x, y, r) => petals(x, y, r * .84, r * .58, 6, .4, 1.4), '#fff0a8', .3],
];
// [[x, y, r, kind], …], all of a kind in one go.
function flowers(s, at, ink = .44) { KINDS.forEach(([c, d, eye, q], i) => { const mine = at.filter(p => p[3] === i); if (!mine.length) return; s.shape(mine.map(([x, y, r]) => d(x, y, r)).join(''), c, { ink }); dot(s, mine.map(([x, y, r]) => circle(x, y, r * q)).join(''), eye); }); }
// Cherry blossom, darker ones behind and pale ones in front: [[x, y, r, layer], …].
function cherry(s, at) { [ROSE, PINK, PALE].forEach((c, i) => { const mine = at.filter(p => p[3] === i); if (!mine.length) return; s.shape(mine.map(([x, y, r]) => petals(x, y, r * .86, r * .52, 5, .5, 1.42)).join(''), c, { ink: .48 }); s.line(mine.map(([x, y, r]) => [0, 1, 2, 3, 4].map(k => { const a = k * 1.2566 + .628; return `M${n1(x)} ${n1(y)}L${n1(x + Math.cos(a) * r * .42)} ${n1(y + Math.sin(a) * r * .42)}`; }).join('')).join(''), .28, '#c94a74'); dot(s, mine.map(([x, y, r]) => circle(x, y, r * .17)).join(''), '#c94a74'); }); }
const fallen = at => at.map(([x, y, a, l = 11]) => leaf(x, y, l, a, .5)).join('');
// A bunch of wild flowers standing on y.
function wild(s, x, y, i, k = 1) {
  const r = dice(i * 97 + 5), at = [-1, 0, 1].map((d, j) => [x + d * 16 * k + r() * 6 - 3, y - (24 + r() * 16 + (d ? 0 : 7)) * k, (d ? 9 : 11) * k, [2, 1, 3, 4, 5, 1, 2][(i * 2 + j * 3) % 7]]);
  s.line(at.map(([a, b]) => `M${n1(a)} ${n1(b)}Q${n1(a)} ${n1((b + y) / 2)} ${n1((a + x) / 2)} ${y + 2}`).join(''), .7, DEEP); s.shape(leaf(x - 5, y, 20 * k, -2.3, .34) + leaf(x + 6, y, 18 * k, -.8, .34), GREEN, { ink: .4 }); flowers(s, at);
}
// A wreath, or part of one, seen as flat as you like: green, with leaves on both sides and `many` flowers.
function hoop(s, x, y, a, b, t0, t1, fat, r, many, kinds = [0, 1, 5, 1], ink = .6) {
  const at = t => [x + Math.cos(t) * a, y + Math.sin(t) * b], T = (i, n) => t0 + (t1 - t0) * i / n;
  s.shape(Array.from({ length: many + 1 }, (_, i) => { const t = T(Math.min(Math.max(i, .2), many - .2), many), [u, v] = at(t), out = Math.atan2(Math.sin(t) * a, Math.cos(t) * b); return leaf(u, v, fat * 1.75, out + .45, .5) + leaf(u, v, fat * 1.75, out + Math.PI - .45, .5); }).join(''), GREEN, { ink: ink * .7 });
  s.tube('M' + Array.from({ length: 25 }, (_, i) => at(T(i, 24)).map(n1).join(' ')).join('L'), fat * .8, DEEP, { ink, cap: 'butt' }); flowers(s, Array.from({ length: many }, (_, i) => [...at(T(i + .5, many)), r, kinds[i % kinds.length]]), ink * .75);
}

// ---- ribbons -----------------------------------------------------------------------------------------
const ribbon = (s, d, i, w = 6, ink = .5) => s.tube(d, w, RIBBONS[i % 6], { ink, cap: 'butt' });
// The end of one, hanging down, with a notch.
const tail = (x, y, l, lean, b) => `M${n1(x - b)} ${y}Q${n1(x - b + lean * .2 - 4)} ${n1(y + l * .5)} ${n1(x - b + lean)} ${n1(y + l)}L${n1(x + lean)} ${n1(y + l - b * 1.2)}L${n1(x + b + lean)} ${n1(y + l)}Q${n1(x + b + lean * .2 - 4)} ${n1(y + l * .5)} ${n1(x + b)} ${y}Z`;
const swag = (s, at, i, sag, w) => ribbon(s, at.map(([x, y], j) => j ? `Q${(x + at[j - 1][0]) / 2} ${(y + at[j - 1][1]) / 2 + sag * 2} ${x} ${y}` : `M${x} ${y}`).join(''), i, w);
const striped = (s, d, x, y0, y1, w, step) => { s.shape(d, WHITE, { ink: 1 }); s.clip(d, () => { for (let Y = y0 - step, i = 0; Y < y1; Y += step, i++) s.flat(`M${x - w} ${Y + step * .5}L${x + w} ${Y}L${x + w} ${Y + step * .42}L${x - w} ${Y + step * .92}Z`, RIBBONS[i % 2]); }); s.shape(d, null, { ink: 1, cover: false }); };
// The pole stands on y and is `up` high. From its wreath the ribbons go out to where somebody holds them: [[where it starts, x, y, colour], …].
function maypole(s, x, y, up, to) {
  const top = y - up, w = top + 48, a = 62, b = 14; hoop(s, x, w, a, b, Math.PI, Math.PI * 2, 11, 8, 5);
  for (const [d, X, Y, c] of to) { const q = Math.sign(X - x), x0 = x + d, l = X - x0, t = Y - w; ribbon(s, `M${x0} ${w + 2}C${n1(x0 + l * .06)} ${n1(w + t * .62)} ${n1(x0 + l * .4)} ${n1(Y + 10)} ${n1(X - q * 34)} ${n1(Y - 3)}C${n1(X - q * 20)} ${n1(Y - 8)} ${n1(X - q * 10)} ${n1(Y + 12)} ${n1(X + q * 10)} ${n1(Y - 1)}`, c, 6.5); }
  striped(s, box(x - 7, top, 14, up, 3), x, top, y, 8, 26); s.line(`M${x} ${top + 6}L${x - a * .9} ${w}M${x} ${top + 6}L${x + a * .9} ${w}M${x} ${top + 6}L${x - a * .36} ${w + b * .8}M${x} ${top + 6}L${x + a * .36} ${w + b * .8}`, .7, '#d9709a'); hoop(s, x, w, a, b, 0, Math.PI, 11, 9.5, 6);
  s.shape(circle(x, top - 5, 9), '#ffd65c', { ink: .8 }); knot(s, x, top + 9, 1.15, '#ff9db8');
}

// ---- those who came with the spring -----------------------------------------------------------------------
function swallow(s, x, y, k, a = 0, flip = 1, post = false) {
  s.at(x, y, k, a, flip, () => {
    if (post) { s.shape(box(-52, -9, 23, 16, 1.5), WHITE, { ink: .7 }); s.line('M-51 -8L-40.500 0L-30 -8', .5); s.flat(circle(-40.5, 1, 3), '#e2584f'); }
    s.shape('M4 -4C-8 -16 -8 -34 4 -48C6 -34 12 -20 14 -6Z', mix(BLUE, '#1a1a3a', .3), { ink: .7 }); s.shape('M-24 -1C-22 -11 -8 -12 2 -8C12 -6 20 -4 26 -5L52 -17L32 -1L56 7L24 5C8 13 -16 12 -24 -1Z', BLUE, { ink: .85 }); s.flat('M-19 5C-8 12 8 11 20 5C10 2 -6 1 -19 5Z', WHITE); s.flat(oval(-17, 2, 5.5, 4.5), '#d9704a');
    s.shape('M-2 -5C2 -20 18 -36 40 -40C32 -26 22 -10 12 -2Z', mix(BLUE, '#ffffff', .12), { ink: .75 }); s.line('M-24 -2L-31 -1', 1); dot(s, circle(-15, -5, 1.9), WHITE);
  });
}
function butterfly(s, x, y, k, c, a = 0) { s.at(x, y, k, a, 1, () => { s.shape('M0 2C-10 0 -17 6 -13 13C-9 19 -1 12 0 2ZM0 2C10 0 17 6 13 13C9 19 1 12 0 2Z', mix(c, '#ffffff', .4), { ink: .5 }); s.shape('M0 2C-3 -13 -19 -20 -21 -9C-22 -1 -10 4 0 2ZM0 2C3 -13 19 -20 21 -9C22 -1 10 4 0 2Z', c, { ink: .55 }); s.flat(circle(-14, -7, 3) + circle(14, -7, 3), WHITE); s.line('M0 -5L0 10', 1.2); s.line('M0 -5Q-2 -12 -6 -14M0 -5Q2 -12 6 -14', .4); }); }
// Asleep, in the place where it had its breakfast.
function bee(s, x, y, k, a = 0) { s.at(x, y, k, a, 1, () => { s.shape(leaf(1, -5, 17, -2.1, .36) + leaf(4, -5, 17, -1.15, .36), '#e4f4ff', { ink: .45 }); s.shape(oval(0, 0, 12.5, 8.5), '#ffcb3a', { ink: .75 }); s.line('M.5 -7.500Q3 0 .5 7.500M7 -6Q9 0 7 6', 1); s.line('M-9.500 -1q2 2 4 0M-8 3q2 1.600 4 0', .5); s.line('M-10 -6Q-12 -11 -16 -11M-7 -7.500Q-8 -12 -11 -14', .4); }); }
function snail(s, x, y, k) { s.at(x, y, k, 0, 1, () => { s.line('M-22 -14L-26 -25M-17 -15L-15 -26', .6); dot(s, circle(-26, -26, 2) + circle(-15, -27, 2)); s.shape('M-27 0L-27 -11Q-26 -18 -19.500 -18Q-13 -18 -12 -11L-10 -5L16 -5Q25 -4 28 0Z', '#f2d3a4', { ink: .75 }); s.shape(circle(5, -15, 13), '#ff9f6e', { ink: .85 }); s.line('M5 -15m0 5a5 5 0 1 1 5 -5a8 8 0 1 1 -8.500 -8', .65, '#a8502a'); s.line('M-23.500 -8Q-20 -5 -17 -8', .5); }); }
// A very loud family. The rim of the nest is at (x, y).
function nest(s, x, y) {
  for (const [d, a] of [[-24, -.2], [24, .2], [0, 0]]) s.at(x + d, y - 10, 1, a, 1, () => { s.shape(circle(0, 0, 11.5), '#8fa9ea', { ink: .65 }); s.shape('M-8 2.500L0 -5.500L8 2.500L0 10Z', '#ffc93d', { ink: .5 }); dot(s, 'M-4.500 2.500L0 -2L4.500 2.500L0 7Z', '#e2584f'); dot(s, circle(-6.5, -4.8, 1.7) + circle(6.5, -4.8, 1.7)); });
  s.shape(`M${x - 39} ${y}Q${x - 36} ${y + 14} ${x} ${y + 16}Q${x + 36} ${y + 14} ${x + 39} ${y}Q${x + 18} ${y + 4} ${x} ${y + 3}T${x - 39} ${y}Z`, '#b08a62', { ink: .8 }); s.line(`M${x - 28} ${y + 6}l9 2M${x - 8} ${y + 7}l10 1M${x + 14} ${y + 8}l9 -1M${x - 16} ${y + 11}l8 1M${x + 4} ${y + 12}l9 -1M${x - 38} ${y + 1}l-7 -3M${x + 37} ${y + 1}l8 -2`, .5, '#6b4f34');
}

// ---- and what is made of flowers -----------------------------------------------------------------------------
const pot = (s, x, y, c = '#ff9f6e') => { s.shape(`M${x - 11} ${y - 13}L${x + 11} ${y - 13}L${x + 8} ${y}L${x - 8} ${y}Z`, c, { ink: .7 }); s.shape(box(x - 13, y - 18, 26, 6, 2), c, { ink: .65 }); };
// A paper cone with flowers, to be hung on somebody's door in the night before May. The middle of its rim at (x, y).
function basket(s, x, y, k) {
  s.at(x, y, k, 0, 1, () => {
    s.line('M-31 0Q-30 -44 0 -56Q30 -44 31 0', 1.2, '#d9709a'); s.shape(circle(0, -57, 3.6), '#ffd65c', { ink: .5 }); s.shape(leaf(-20, -8, 26, -2.5, .34) + leaf(20, -8, 26, -.64, .34) + leaf(-6, -20, 27, -1.9, .34) + leaf(12, -20, 26, -1.15, .34), GREEN, { ink: .45 });
    flowers(s, [[-31, -7, 12, 3], [31, -8, 12, 4], [-17, -21, 13, 2], [18, -22, 13, 0], [1, -33, 13, 1], [0, -12, 14, 5], [-14, -2, 11, 1], [15, -3, 12, 2]]); const cone = 'M-38 0Q0 9 38 0Q22 52 3 92Q0 96 -3 92Q-22 52 -38 0Z'; s.shape(cone, PAPER, { ink: .85 }); s.clip(cone, () => s.flat('M-30 0L-20 0L2 96L-2 96ZM-8 0L4 0L4 96L0 96ZM18 0L30 0L4 96L2 96Z', '#a9dcf5'));
    s.shape('M-40 -3' + [5, 5, 5, 5, -5, -5, -5, -5].map((d, i) => `q5 ${[12, 11, 10, 9, 7, 6, 5, 4][i]} 10 ${d * .5}`).join('') + 'Q0 6 -40 -3Z', WHITE, { ink: .55 }); s.shape(tail(-3, 88, 24, -10, 4) + tail(3, 88, 27, 9, 4), '#ff9db8', { ink: .5 }); knot(s, 0, 88, .8, '#ff9db8');
  });
}
// A basket that hangs from the ceiling, with more in it than it can hold. The middle of its rim at (x, y).
function hanging(s, x, y) {
  s.line(`M${x - 36} ${y}L${x} -4L${x + 36} ${y}`, .6, BARK); s.shape([[-34, 2.3], [-20, 1.9], [20, 1.25], [34, .85]].map(([a, t]) => leaf(x + a, y + 6, 30, t, .34)).join('') + [[-30, -2.5], [-10, -1.9], [12, -1.2], [30, -.65]].map(([a, t]) => leaf(x + a * .8, y, 24, t, .36)).join(''), GREEN, { ink: .45 });
  s.shape(`M${x - 38} ${y}L${x + 38} ${y}Q${x + 30} ${y + 34} ${x} ${y + 35}Q${x - 30} ${y + 34} ${x - 38} ${y}Z`, '#c98b52', { ink: .85 }); s.line(`M${x - 33} ${y + 12}L${x + 33} ${y + 12}M${x - 24} ${y + 24}L${x + 24} ${y + 24}M${x - 16} ${y + 2}L${x - 12} ${y + 33}M${x} ${y + 2}L${x} ${y + 34}M${x + 16} ${y + 2}L${x + 12} ${y + 33}`, .4, '#7a4a2a');
  flowers(s, [[x - 34, y - 3, 11, 0], [x - 18, y - 11, 12, 1], [x, y - 15, 12, 0], [x + 18, y - 11, 12, 5], [x + 34, y - 3, 11, 1], [x - 9, y + 1, 11, 5], [x + 10, y + 2, 11, 0], [x - 28, y + 13, 9.5, 1], [x + 29, y + 14, 9.5, 0], [x - 41, y + 25, 8, 0], [x + 42, y + 27, 8.5, 1]]);
}
const sign = (s, x, y, w, h, words, size, a, weight) => s.at(x, y, 1, a, 1, () => { s.shape(box(-w / 2, -h / 2, w, h, 2), PAPER, { ink: .7 }); write(s, words, 0, 0, size, INK, weight); });

export const blossom = {
  lounge(s, w, h) {
    const F = f(h), S = F - 124, lamps = [], X = w - 74;
    // ribbons on the wall, three at a time
    const at = [[-8, 26], [92, 40], [220, 38], [346, 42]]; for (const [i, sag] of [[1, 28], [2, 17], [0, 6]]) swag(s, at, i, sag, 6);
    at.slice(1).forEach(([x, y], i) => { if (i) { s.shape(tail(x - 4, y, 44, -9, 4), RIBBONS[1], { ink: .5 }); s.shape(tail(x + 5, y, 52, 8, 4), RIBBONS[0], { ink: .5 }); } flowers(s, [[x - 9, y - 2, 12, 1], [x + 9, y - 1, 12, 5], [x, y + 9, 12, 0]]); });
    // a vase as tall as a small girl, with half a tree in it
    s.pen([[X, F - 60], [X - 5, F - 116], [X - 38, F - 172], [X - 98, F - 210], [X - 180, F - 230], [X - 262, F - 248], [X - 344, F - 254], [X - 420, F - 236], [X - 486, F - 206]], 3.6, 1, BARK);
    for (const p of [[[X - 6, F - 116], [X + 22, F - 160], [X + 42, F - 196]], [[X - 38, F - 172], [X - 18, F - 214], [X - 14, F - 240]], [[X - 98, F - 210], [X - 90, F - 238], [X - 74, F - 256]], [[X - 180, F - 230], [X - 204, F - 206], [X - 246, F - 186]], [[X - 230, F - 242], [X - 226, F - 262], [X - 212, F - 270]], [[X - 344, F - 254], [X - 376, F - 226], [X - 402, F - 190]], [[X - 300, F - 252], [X - 322, F - 226], [X - 330, F - 204]]]) s.pen(p, 1.9, .8, BARK);
    s.shape([[X - 24, F - 192, -2.6], [X - 70, F - 200, 2.2], [X - 150, F - 224, -1.2], [X - 214, F - 236, -2], [X - 290, F - 252, -1], [X - 392, F - 246, -1.7], [X + 14, F - 150, 0], [X - 452, F - 222, 2.6]].map(([x, y, a]) => leaf(x, y, 20, a, .38)).join(''), '#a9d977', { ink: .45 });
    cherry(s, [[X + 24, F - 168, 14, 0], [X + 44, F - 198, 13, 1], [X + 32, F - 142, 11, 2], [X - 26, F - 178, 14, 2], [X - 8, F - 206, 13, 0], [X - 20, F - 236, 13, 1], [X + 3, F - 246, 11, 2], [X - 58, F - 188, 13, 0], [X - 82, F - 216, 14, 1], [X - 100, F - 194, 12, 2], [X - 74, F - 250, 12, 0], [X - 108, F - 236, 12, 2], [X - 134, F - 214, 13, 0], [X - 156, F - 238, 13, 1], [X - 178, F - 216, 14, 2], [X - 204, F - 198, 12, 0], [X - 226, F - 204, 11, 1], [X - 250, F - 182, 13, 2], [X - 206, F - 262, 12, 1], [X - 234, F - 252, 13, 0], [X - 262, F - 238, 14, 1], [X - 288, F - 258, 13, 2], [X - 318, F - 240, 13, 0], [X - 332, F - 206, 13, 1], [X - 318, F - 194, 10, 2], [X - 346, F - 262, 13, 1], [X - 370, F - 240, 14, 2], [X - 392, F - 214, 13, 0], [X - 404, F - 188, 13, 1], [X - 386, F - 182, 9, 2], [X - 398, F - 250, 12, 0], [X - 424, F - 238, 13, 1], [X - 448, F - 216, 14, 0], [X - 472, F - 220, 11, 2], [X - 486, F - 200, 12, 1], [X - 466, F - 196, 10, 2]]);
    cherry(s, [[X - 132, F - 192, 20, 1]]); bee(s, X - 133, F - 197, 1.15, -.1); write(s, 'z', X - 163, F - 182, 8, WHITE, .65); write(s, 'z', X - 176, F - 171, 6, WHITE, .6);
    const r = dice(41); dot(s, fallen(Array.from({ length: 16 }, (_, i) => [446 + i * 23 + r() * 14, 136 + r() * 50, r() * 6.3, 9 + r() * 3])), PINK); s.shape(fallen(Array.from({ length: 11 }, (_, i) => [562 + i * 26 + r() * 9, S - 2 - (i % 3 === 1 ? 4 : 0), r() * .7 - (i % 2 ? .3 : 3.3), 13])), PALE, { ink: .36 }); s.shape(fallen(Array.from({ length: 11 }, (_, i) => [X - 134 + i * 18 + r() * 8, F + 14 + r() * 36, r() * 6.3, 12])), PINK, { ink: .38 });
    s.shape(`M${X - 14} ${F - 72}L${X + 14} ${F - 72}Q${X + 11} ${F - 54} ${X + 22} ${F - 38}Q${X + 40} ${F - 8} ${X + 18} ${F + 46}L${X - 18} ${F + 46}Q${X - 40} ${F - 8} ${X - 22} ${F - 38}Q${X - 11} ${F - 54} ${X - 14} ${F - 72}Z`, '#fdfbf4', { ink: 1 }); s.shape(box(X - 17, F - 77, 34, 8, 3), '#fdfbf4', { ink: .8 }); const c = '#5a86d8';
    s.line(`M${X - 13} ${F - 58}Q${X} ${F - 54} ${X + 13} ${F - 58}M${X - 21} ${F + 34}Q${X} ${F + 40} ${X + 21} ${F + 34}M${X - 20} ${F + 40}Q${X} ${F + 46} ${X + 20} ${F + 40}`, .8, c); s.line(`M${X - 22} ${F + 22}Q${X - 6} ${F + 8} ${X + 2} ${F - 22}`, 1, c); dot(s, petals(X + 4, F - 24, 9, 5, 5, .5, 1.42) + petals(X - 12, F - 2, 8, 4.5, 5, .5, 1.42) + petals(X + 13, F + 6, 7, 4, 5, .5, 1.42) + leaf(X - 6, F + 8, 15, .2, .34) + leaf(X - 1, F - 10, 14, -2.9, .34), c); s.mark(`M${X + 22} ${F - 24}Q${X + 30} ${F - 6} ${X + 24} ${F + 16}`, WHITE, 1.4);
    // on the wall a basket for May, in the window what was sown in March. One of the seeds was a star
    basket(s, 92, 107, .92); for (const [x, y, d] of [[284, 26, 1], [328, 36, 1], [372, 22, -1]]) { s.pen([[x, S - 16], [x + 2 * d, S - 16 - y * .5], [x, S - 16 - y]], 1, .8, DEEP); s.shape(leaf(x, S - 16 - y, 15, -.5, .4) + leaf(x, S - 16 - y, 15, -2.64, .4) + (y > 30 ? leaf(x, S - 30, 12, -.3, .4) + leaf(x, S - 26, 12, -2.84, .4) : ''), GREEN, { ink: .45 }); pot(s, x, S); }
    s.pen([[236, S - 16], [231, S - 32], [240, S - 44], [235, S - 54]], 1.1, .8, DEEP); s.shape(leaf(233, S - 30, 16, -2.7, .4) + leaf(238, S - 40, 15, -.5, .4), GREEN, { ink: .45 }); s.shape(star(234, S - 66, 14, .5), '#ffe45c', { ink: .7 }); dot(s, circle(230.5, S - 67, 1.3) + circle(237.5, S - 67, 1.3)); s.line(`M231.500 ${S - 63}q2.500 2.500 5 0`, .45); pot(s, 236, S, '#8fd0f5'); lamps.push([234, S - 66, '#ffe45c', 1.5]);
    // the globe has changed its weather
    const g = [w - 146, F - 109.4]; s.flat(spots(1.9, [[-9, -8], [-2, -11], [6, -9], [11, -2], [-12, 1], [-6, -2], [3, -4], [9, 5], [-8, 7]].map(([a, b]) => [g[0] + a, g[1] + b])), ROSE);
    butterfly(s, 246, F - 78, .8, '#ff9f6e', -.2); butterfly(s, 420, 172, .9, '#cbb0f0', .35); butterfly(s, w - 116, F - 78, .7, '#ffd65c', .1); return { lamps, taken: [[w - 150, w]] };
  },
  galley(s, w, h) {
    const F = f(h), y = F - 146;
    // some petals got out
    s.clip(circle(116, 82, 42), () => dot(s, fallen([[86, 66, .5, 10], [98, 100, 2.2, 11], [122, 56, 4, 10], [146, 74, 1, 11], [104, 80, 5.6, 9], [88, 112, 3, 10]]), PINK));
    // wild flowers in a jug, and a wreath that waits for more of them
    s.shape(leaf(164, y - 34, 30, -2.3, .34) + leaf(186, y - 34, 30, -.85, .34) + leaf(170, y - 38, 30, -1.9, .34) + leaf(182, y - 38, 32, -1.25, .34), GREEN, { ink: .45 }); s.line(`M168 ${y - 34}L158 ${y - 52}M174 ${y - 34}L175 ${y - 60}M180 ${y - 34}L193 ${y - 52}`, .7, DEEP); flowers(s, [[149, y - 48, 11, 3], [166, y - 57, 12, 1], [184, y - 58, 12, 2], [201, y - 49, 11, 4], [158, y - 38, 11, 2], [192, y - 39, 11, 0], [175, y - 43, 12, 5]]);
    s.line(`M190 ${y - 27}Q206 ${y - 25} 192 ${y - 9}`, 1.4, BLUE); s.shape(`M158 ${y - 34}L192 ${y - 34}Q190 ${y - 28} 195 ${y - 18}Q196 ${y - 4} 187 ${y}L163 ${y}Q154 ${y - 4} 155 ${y - 18}Q160 ${y - 28} 158 ${y - 34}Z`, '#fdfbf4', { ink: .85 }); s.shape(`M155 ${y - 20}Q175 ${y - 15} 195 ${y - 20}Q196 ${y - 13} 194.500 ${y - 9}Q175 ${y - 4} 155.500 ${y - 9}Q154 ${y - 13} 155 ${y - 20}Z`, '#8fb4ee', { ink: .35 });
    s.line(circle(243, y - 26, 21), .9, BARK); hoop(s, 243, y - 26, 21, 21, 2.3, 6.8, 9, 8.5, 7, [0, 1, 3, 1]); s.shape(fallen([[212, y - 2, 3.3, 13], [272, y - 2, .1, 13]]), PALE, { ink: .36 });
    // along the counter
    const at = [24, 94, 164, 234, 304, 360].map(x => [x, F - 72]); for (const [i, sag] of [[4, 15], [3, 6]]) swag(s, at, i, sag, 5.5); at.forEach(([x, v], i) => { if (i % 2) s.shape(tail(x - 4, v, 27, -6, 3.5) + tail(x + 4, v, 31, 5, 3.5), RIBBONS[3], { ink: .5 }); flowers(s, [[x - 7, v, 9.5, i % 2 ? 5 : 1], [x + 8, v + 1, 9.5, i % 2 ? 1 : 0]]); });
    // somebody was at the door in the night
    basket(s, 398, F - 92, .56); hanging(s, 448, F - 236);
  },
  garden(s, w, h, o) {
    const m = w / 2, x = m + 102, lamps = [], trees = crowns(w, h, o.season), L = trees.filter(t => t[0] < m).reverse(), R = trees.filter(t => t[0] > m), bow = (X, Y) => { s.shape(tail(X - 4, Y, 40, -8, 4) + tail(X + 5, Y, 46, 9, 4), '#ff9db8', { ink: .5 }); knot(s, X, Y, 1.1, '#ff9db8'); };
    // from tree to tree, always three of them, as long as the glass leaves room for the bows
    const threes = [0, 3, 6].map(i => [L[i + 2], L[i + 1], L[i]]).concat([1, 4, 7].map(i => [R[i], R[i + 1], R[i + 2]])).filter(l => l[0] && l[2]);
    for (const line of threes) {
      const l = line.map(([X, Y, k]) => [X, Math.max(Y - 1.1 * k, glass(w, h, X) + 30)]); if (l.some(([, Y], i) => Y > line[i][1] - 12)) continue; l[1][1] = Math.max(l[1][1], (l[0][1] + l[2][1]) / 2 + 34);
      const at = leafy(s, l, { sag: 17, size: 22, gap: 17, color: GREEN, every: 3 }); flowers(s, at.map(([X, Y], i) => [X, Y + 2, i % 2 ? 12 : 13.5, [0, 1, 0, 5][i % 4]])); if (o.night) at.forEach(([X, Y], i) => { if (i % 2) lamps.push([X, Y + 2, i % 4 === 1 ? '#ffb0d0' : '#ffd98a', 2.4]); }); bow(...l[0]); bow(...l[2]);
    }
    for (const [i, X] of [36, 170, 330, 520, 598, 880, 976, 1244, 1462, 1560, 1690, 1840, 1980].entries()) wild(s, X * w / 2048, h - 5 - (i % 3) * 3, i, 1.05 + (i % 2) * .15);
    s.shape(fallen(Array.from({ length: 8 }, (_, i) => [x - 66 + i * 14, h - 11 - (i * 5) % 9, i * 1.3, 12])), PINK, { ink: .36 });
    // the smallest dancer has already gone round once
    ribbon(s, `M${x + 16} ${h - 236}C${x + 20} ${h - 150} ${x + 66} ${h - 130} ${x + 58} ${h - 40}`, 1, 6.5); snail(s, x + 50, h - 8, 1.15); knot(s, x + 57, h - 40, 1, RIBBONS[1]);
    maypole(s, x, h - 6, h - 46, [[-54, x - 362, 262, 4], [-38, x - 272, 248, 2], [-20, x - 182, 262, 0], [38, x + 155, 248, 3], [54, x + 243, 262, 5]]); if (o.night) for (const d of [-54, -20, 20, 54]) lamps.push([x + d, 92, '#ffd98a', 2.4]);
    swallow(s, m - 176, 66, .95, -.12); swallow(s, m + 258, 76, .85, .1, -1); swallow(s, m - 402, 102, .78, .08); butterfly(s, m - 276, 96, .95, '#ff9f6e', .4); butterfly(s, R[1][0] + 42, (glass(w, h, R[1][0]) + R[1][1] - 1.2 * R[1][2]) / 2, 1, '#cbb0f0', -.3); butterfly(s, L[2][0] + 99, 238, 1, '#ffd65c', .3);
    return { lamps, taken: [[x - 28, x + 74]] };
  },
  // The mail comes in at the rack, so that is where they built. One of the parents helps.
  library(s, w, h) { const y = h * .47 + 38; nest(s, 238, y); swallow(s, 312, y + 158, .7, .95, 1, true); s.at(172, y - 11.5, 1, -.05, 1, () => { s.shape(box(-22, -9, 44, 18, 2), PAPER, { ink: .7 }); [...'Shh'].forEach((c, i) => write(s, c, i * 12.5 - 12.5, 0, 10, INK, .7)); }); },
  // It is the day of the workers. The tools have it off.
  workshop(s, w, h) {
    const T = f(h) - 88; flowers(s, [[61, 52, 11, 1], [85, 52, 11, 0], [110, 50, 11, 4], [164, 70, 12, 5], [60, 140, 10, 2], [156, 140, 10, 3]]); s.line('M146 118L146 124M182 118L182 124', .5); sign(s, 166, 122, 76, 20, 'Day off', 9.5, -.05, .75);
    hoop(s, w - 118, T - 39, 21, 5, 0, Math.PI, 4.5, 7.5, 4, [1, 0]); ribbon(s, `M294 ${T - 3}Q312 ${T - 16} 324 ${T - 6}T352 ${T - 9}`, 2, 5); for (const [x, i, k] of [[222, 0, 1], [252, 1, 1.15], [286, 2, .9]]) { s.shape(circle(x, T - 14 * k, 14 * k), RIBBONS[i], { ink: .7 }); s.shape(circle(x, T - 14 * k, 5 * k), WHITE, { ink: .55 }); s.line(`M${x} ${T - 14 * k}m0 ${-9 * k}a${9 * k} ${9 * k} 0 1 1 ${-9 * k} ${9 * k}`, .4, mix(RIBBONS[i], '#5a2040', .5)); }
  },
  bridge(s, w, h) {
    const x = w * .4, y = f(h) - 98, at = leafy(s, [[14, 30], [148, 38], [292, 47], [w - 14, 52]], { sag: 9, size: 20, gap: 17, color: GREEN, every: 3 }); flowers(s, at.map(([X, Y], i) => [X, Y + 1, i % 2 ? 11 : 12.5, [0, 1, 5, 1, 4][i % 5]])); dot(s, fallen([[60, 78, .4], [92, 112, 2], [122, 88, 4.2], [178, 96, 1.1], [226, 84, 5], [250, 128, .6], [272, 96, 2.7], [322, 172, 4], [390, 98, 1.6], [404, 152, .2], [66, 166, 3.4], [210, 150, 2.3]].map(p => [...p, 14])), PINK);
    s.shape(tail(x - 40, y, 58, -10, 4.5) + tail(x + 40, y, 58, 12, 4.5), RIBBONS[0], { ink: .55 }); s.shape(tail(x - 48, y, 44, -12, 4) + tail(x + 48, y, 46, 14, 4), RIBBONS[1], { ink: .55 }); hoop(s, x, y - 4, 48, 11, -.35, 3.49, 11, 11, 6, [0, 1, 5, 4, 1, 0]);
  },
  hull(s, P, o) {
    // On the Ark's birthday her flags cross the sky or the keel: then the ribbons fly higher and the keel stays free.
    const w = P.width, lw = s.lineWidth, flags = (o.looks || []).includes('ark'), up = flags ? 100 : 0;
    // the tower has a maypole of its own, and the wind of the voyage takes its ribbons
    s.lineWidth = lw * .6; s.at(-20, -300, 1, 0, 1, () => {
      hoop(s, 0, -218, 92, 24, Math.PI, Math.PI * 2, 19, 13, 5, [0, 1, 5, 1], 1); for (const [X, Y, c] of [[-92, -150, 0], [-60, -104, 1], [70, -150, 2], [92, -104, 3], [40, -66, 4]]) ribbon(s, `M${X * .9} ${-206 + Math.abs(X) * .02}C${X + 60} ${Y - up - 10} ${X + 130} ${Y - up - 76} ${X + 210} ${Y - up - 34}S${X + 330} ${Y - up + 34} ${X + 420} ${Y - up - 14}`, c, 15, .9);
      striped(s, box(-9, -300, 18, 300, 4), 0, -300, 0, 10, 44); hoop(s, 0, -218, 92, 24, 0, Math.PI, 19, 16, 6, [0, 1, 5, 1], 1); s.shape(circle(0, -306, 17), '#ffd65c', { ink: 1.1 });
    });
    // a wreath round the star
    hoop(s, w + 236, 142, 90, 90, 0, Math.PI * 2, 20, 21, 14, [0, 1, 5, 1, 4, 1, 0], 1);
    // flowers along the keel, four between every two clamps, and petals in her wake
    if (!flags) flowers(s, Array.from({ length: P.segments * 4 + 4 }, (_, i) => [-325 + i * 130, 1472, 22, [0, 1, 5, 1][i % 4]]), .9); s.shape(fallen([[-600, 350, .4, 58], [-600, 640, 2.2, 52], [-560, 900, 4, 56], [-690, 1010, 1, 50], [-570, 1060, 5.6, 54], [-600, 1330, 3, 56], [-600, 1430, 1.2, 50], [-650, 110, 2.7, 54], [-540, -70, .9, 56], [-600, -330, 4.4, 52]]), PINK, { ink: .9 }); cherry(s, [[-650, 540, 40, 1], [-640, 1200, 44, 2], [-620, -160, 42, 0]]); s.lineWidth = lw;
  },
};
