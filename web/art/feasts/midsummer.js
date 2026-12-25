// The longest day: young birches beside the great window, wreaths of leaves and daisies, a
// pole for dancing in the garden, strawberries with cream, and paper lanterns that hang about
// all day because nobody needs them before late.

import { WHITE, box, circle, dice, mix, petals, write } from '../sketch.js';
import { FLOOR } from '../parts.js';

const LEAF = '#84c15c', DEEP = '#4c9553', FRESH = '#b3dc7c', GOLD = '#ffd23f', BLUE = '#4f7fe0', POPPY = '#e8574a', PINK = '#ff9db0', BERRY = '#e2403c', PAPER = ['#ffd9e0', '#fff0a8', '#cfe9fb', '#d8f0cf', '#eadcfb'], LIT = ['#ff9db0', '#ffd65c', '#8fd8ff', '#a7f0b0', '#d9b8ff'], f = h => h - FLOOR;

// ---- leaves and flowers -----------------------------------------------------------------------
const leaf = (x, y, l, a) => { const c = Math.cos(a), d = Math.sin(a), P = (t, q) => `${(x + c * t - d * q).toFixed(1)} ${(y + d * t + c * q).toFixed(1)}`; return `M${P(0, 0)}Q${P(l * .3, -l * .5)} ${P(l, 0)}Q${P(l * .3, l * .5)} ${P(0, 0)}Z`; };
const disc = (x, y, r) => `M${x - r} ${y}A${r} ${r} 0 1 1 ${x + r} ${y}A${r} ${r} 0 1 1 ${x - r} ${y}Z`;             // runs the same way round as `petals`, so that both can be one shape
// One outline round a whole heap of small shapes, instead of a line round each of them.
const heap = (s, d, c, ink) => { s.shape(d, c, { ink: ink * 1.7 }); s.shape(d, c, { ink: 0 }); };
export function daisy(s, x, y, r, ink = .5) { heap(s, petals(x, y, r, r * .5, 8, .25, 1.16) + disc(x, y, r * .72), WHITE, ink); s.shape(circle(x, y, r * .4), GOLD, { ink: ink * .8 }); }
const cornflower = (s, x, y, r, ink = .5) => { heap(s, petals(x, y, r, r * .5, 8, .26, .9) + disc(x, y, r * .66), BLUE, ink); s.flat(circle(x, y, r * .34), '#28396b'); };
const poppy = (s, x, y, r, ink = .5) => { heap(s, petals(x, y, r, r * .72, 4, .5, 1.24), POPPY, ink); s.shape(circle(x, y, r * .3), '#3a2430', { ink: ink * .5 }); };
const FLOWERS = [daisy, cornflower, daisy, poppy];
// Places along a string that sags between the points: x, y and the way it runs.
function along(points, sag, gap) {
  const out = []; for (let i = 0; i < points.length - 1; i++) { const [x0, y0] = points[i], [x1, y1] = points[i + 1], n = Math.max(2, Math.round(Math.hypot(x1 - x0, y1 - y0) / gap)); for (let k = 0; k < n + (i === points.length - 2); k++) { const t = k / n; out.push([x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + sag * 4 * t * (1 - t), Math.atan2(y1 - y0 + sag * 4 * (1 - 2 * t), x1 - x0)]); } } return out;
}
// Leaves on both sides of a line of places, and a flower at every `every`th of them.
function leafy(s, at, l, { every = 5, r = l * .6, first = 2, kinds = FLOWERS, ink = .55 } = {}) {
  let all = '', low = '', up = ''; at.forEach(([x, y, a], i) => { const q = l * (i % 2 ? 1 : .84); all += leaf(x, y, q, a + 1.05) + leaf(x, y, q, a - 1.05) + leaf(x, y, q, a + .3) + leaf(x, y, q, a - .3); low += leaf(x, y, q * .94, a + 1.05); if (i % 2) up += leaf(x, y, q * .9, a - 1) + leaf(x, y, q * .9, a - .1); });
  heap(s, all, LEAF, ink); s.flat(low, DEEP); s.flat(up, FRESH); let k = 0; for (let i = first; i < at.length; i += every) kinds[k++ % kinds.length](s, at[i][0], at[i][1], r, ink * .9);
}
export function vine(s, points, { l = 17, sag = 16, gap = l * .6, ...more } = {}) { leafy(s, along(points, sag, gap), l, more); }
// A wreath, with ribbons at its foot if it has something to be proud of.
export function kranz(s, x, y, r, { l = r * .42, ribbons, n = Math.round(r * 9 / l), flowers = 6, size = l * .62, kinds = FLOWERS, ink = .6 } = {}) {
  if (ribbons) for (const [q, c] of [[-1, ribbons[0]], [1, ribbons[1]]]) s.shape(`M${x} ${y + r}C${x + q * r * .3} ${y + r * 1.3} ${x + q * r * .1} ${y + r * 1.55} ${x + q * r * .42} ${y + r * 1.95}L${x + q * r * .16} ${y + r * 1.98}C${x - q * r * .1} ${y + r * 1.6} ${x + q * r * .04} ${y + r * 1.3} ${x - q * r * .16} ${y + r}Z`, c, { ink: .6 });
  leafy(s, [...Array(n)].map((_, i) => { const a = i / n * 6.2832 - 1.5708; return [x + Math.cos(a) * r, y + Math.sin(a) * r, a + 1.5708]; }), l, { first: 1e9, ink });
  for (let i = 0; i < flowers; i++) { const a = i / flowers * 6.2832 - 1.5708; kinds[i % kinds.length](s, x + Math.cos(a) * r, y + Math.sin(a) * r, size, ink * .85); }
}
// Half a wreath, to be worn: from (x - w, y) up and over to (x + w, y).
function flowerCrown(s, x, y, w, up, { l = 13, n = 7, r = 7.5, ink = .55 } = {}) { const at = t => [x - w + 2 * w * t, y - up * 4 * t * (1 - t), Math.atan2(-up * 4 * (1 - 2 * t), 2 * w)]; leafy(s, [...Array(n * 2 - 1)].map((_, i) => at(i / (n * 2 - 2))), l, { every: 2, first: 0, r, ink }); }

// ---- the birch ------------------------------------------------------------------------------
// White bark with black marks, and long thin branches that hang. It stands at (x, y).
function birch(s, x, y, k, flip = 1) {
  s.at(x, y, k, 0, flip, () => {
    let crown = '', dark = '', light = ''; for (const [a, b, r] of [[-38, -204, 34], [40, -206, 36], [0, -190, 34], [-24, -246, 34], [28, -250, 34], [2, -280, 26]]) crown += petals(a, b, r, r * .86, 10, .2, 1.1);
    for (const [a, b, n] of [[-66, -206, 5], [-50, -184, 5], [-31, -172, 6], [-12, -164, 5], [14, -164, 6], [33, -172, 8], [52, -186, 7], [70, -208, 6]]) for (let i = 0; i < n; i++) { const X = a + Math.sin(a + i * .5) * 3, Y = b + i * 8.5; crown += leaf(X, Y, 14, i % 2 ? .95 : 2.2) + leaf(X, Y, 13, 1.57); if (i % 2) dark += leaf(X, Y, 11, 1.57); }
    for (let i = 0; i < 46; i++) { const a = i * 2.4, r = 9.6 * Math.sqrt(i), d = leaf(2 + Math.cos(a) * r, -230 + Math.sin(a) * r * .86, 13, 1.2 + (i % 3) * .4); if (i % 2) light += d; else dark += d; }
    s.tube('M0 0C3 -60 -2 -110 2 -160', 13, '#fbf8ee', { ink: .85, cap: 'butt' }); heap(s, crown, LEAF, .8); s.tube('M2 -150C3 -190 6 -230 3 -272M4 -200L-24 -238M5 -214L30 -246', 5, '#fbf8ee', { ink: .4 }); s.flat(dark, DEEP); s.flat(light, FRESH);
    s.line('M-5 -22l6 1M6 -48l-6 1M-5 -76l7 0M-6 -104l5 1M5 -128l-7 1', .8); s.shape(light.split('Z').filter((_, i) => i % 3 === 1).join('Z') + 'Z', FRESH, { ink: 0 });
  });
}
// A paper lantern on a string. By day it only looks pretty.
function lantern(s, x, y, r, from, i, lit) {
  s.line(`M${x} ${from}L${x} ${y - r}`, .4, '#7a6a86'); s.shape(circle(x, y, r), (lit ? LIT : PAPER)[i % 5], { ink: .75 }); s.line(`M${x - r * .8} ${y - r * .5}Q${x} ${y - r * .26} ${x + r * .8} ${y - r * .5}M${x - r} ${y}Q${x} ${y + r * .26} ${x + r} ${y}M${x - r * .82} ${y + r * .5}Q${x} ${y + r * .76} ${x + r * .82} ${y + r * .5}`, .3, mix(LIT[i % 5], '#20183a', .35)); s.shape(box(x - r * .38, y - r * 1.12, r * .76, r * .26, 1), '#6b4a35', { ink: .5 }); s.shape(box(x - r * .34, y + r * .9, r * .68, r * .22, 1), '#6b4a35', { ink: .5 }); s.line(`M${x} ${y + r * 1.12}l0 ${r * .5}`, .6, LIT[i % 5]);
  return [x, y, LIT[i % 5], r / 6];
}

// The duck of the pond. `dress` puts something on her head, which is at (16, -40) and 14 wide.
export function duck(s, x, y, k, dress) { s.at(x, y, k, 0, 1, () => { s.shape('M-30 -14C-40 -26 -32 -30 -26 -24C-14 -30 0 -26 4 -26C-2 -50 32 -52 30 -30C36 -8 20 2 0 2C-18 2 -28 -4 -30 -14Z', GOLD, { ink: .85 }); s.shape('M-16 -14Q-4 -26 8 -13Q-4 -2 -16 -14Z', '#ffe58a', { ink: .55 }); s.shape('M28 -36Q44 -38 42 -31Q36 -27 28 -29Z', '#ee7c33', { ink: .6 }); s.line('M20 -37l.1 0', 1.3); dress?.(s); s.mark('M-46 1q8 5 16 0M34 2q8 5 16 0', WHITE, .8); }); }

// ---- strawberries and cream --------------------------------------------------------------------
const strawberry = (s, x, y, r, turn = 0) => s.at(x, y, r / 12, turn, 1, () => { s.shape('M0 13C-10 8 -14 -2 -10 -8C-6 -13 6 -13 10 -8C14 -2 10 8 0 13Z', BERRY, { ink: .7 }); s.line('M-5 -2l.1 1.5M3 -3l.1 1.5M-1 4l.1 1.5M6 3l.1 1.5', .45, '#ffd9a0'); s.shape('M0 -8L-9 -7L-6 -11L-8 -15L-1 -12L3 -17L4 -12L10 -13L6 -8Z', DEEP, { ink: .45 }); });
function bowl(s, x, y, w, c = '#8fd0ff') { const a = w / 2, h = w * .42; for (const [q, b, r, t] of [[-.62, 1.06, .17, .3], [-.24, 1.12, .18, -.2], [.18, 1.12, .18, .2], [.6, 1.06, .17, -.4], [-.42, 1.42, .17, -.3], [0, 1.5, .18, .1], [.4, 1.42, .17, .4], [-.18, 1.82, .16, .2], [.2, 1.84, .16, -.2]]) strawberry(s, x + a * q, y - h * b, w * r * .72, t); s.shape(`M${x - a} ${y - h}Q${x} ${y - h * .72} ${x + a} ${y - h}C${x + a * .96} ${y - h * .3} ${x + a * .5} ${y} ${x + a * .4} ${y}L${x - a * .4} ${y}C${x - a * .5} ${y} ${x - a * .96} ${y - h * .3} ${x - a} ${y - h}Z`, c); for (const q of [-.55, 0, .55]) s.flat(circle(x + a * q, y - h * .46, w * .05), WHITE); }
function cream(s, x, y, k) { s.at(x, y, k, 0, 1, () => { s.line('M14 -30C30 -32 28 -8 13 -10', 1.1); s.shape('M-13 -40L-20 -46L-10 -48L14 -46L12 -34C20 -22 18 0 10 0L-10 0C-18 0 -20 -22 -12 -34Z', WHITE); s.flat('M-17 -20Q0 -14 17 -20L17 -12Q0 -6 -17 -12Z', '#8fc4ff'); s.shape('M-14 -45Q0 -52 13 -45Q0 -39 -14 -45Z', '#fff3d6', { ink: .6 }); }); }

export const midsummer = {
  lounge(s, w, h) {
    const F = f(h), x = w - 78; vine(s, [[250, 22], [w * .42, 12], [w * .58, 12], [w - 250, 22]], { l: 17, sag: 16 });
    // even the planet has something on its head today
    flowerCrown(s, w * .64, 76, 35, 18, { l: 13, n: 5, r: 9.5 }); for (const [i, [X, y, r]] of [[336, 92, 20], [430, 66, 22], [548, 84, 19]].entries()) lantern(s, X, y, r, i === 1 ? 12 : 20, i);
    birch(s, 205, F + 8, 1.02); birch(s, w - 205, F + 8, 1.02, -1); kranz(s, 78, 92, 42, { ribbons: ['#ffd65c', '#8fc4ff'] }); kranz(s, w - 78, 92, 42, { ribbons: ['#ff9db0', '#ffd65c'] });
    // strawberries, cream, and a small table that was carried up for them
    s.shape(`M${x - 74} ${F - 26}Q${x} ${F - 40} ${x + 74} ${F - 26}L${x + 80} ${F + 46}Q${x + 60} ${F + 58} ${x + 40} ${F + 47}T${x} ${F + 50}T${x - 40} ${F + 47}T${x - 80} ${F + 46}Z`, '#fffaf0'); s.line(`M${x - 72} ${F - 22}Q${x} ${F - 8} ${x + 72} ${F - 22}`, .4, '#c9bfae'); for (const q of [-52, -18, 18, 52]) daisy(s, x + q, F + 24, 10, .4); bowl(s, x - 16, F - 22, 84); cream(s, x + 48, F - 22, .82);
    // seven kinds of flowers under the pillow, and then you dream of somebody
    for (const [i, a] of [-26, -17, -8, 1, 10, 19, 28].entries()) FLOWERS[i % 4](s, 704 + a, F - 33 + (i % 2) * 5, 8, .4); s.shape(`M676 ${F - 74}Q704 ${F - 82} 734 ${F - 73}Q742 ${F - 56} 733 ${F - 39}Q704 ${F - 34} 675 ${F - 40}Q667 ${F - 56} 676 ${F - 74}Z`, '#fffaf0', { ink: .85 }); s.line(`M684 ${F - 44}q20 5 42 0`, .3, '#b9b2c4');
    return { taken: [[w - 160, w]] };
  },
  galley(s, w, h) {
    const F = f(h), x = w - 70; kranz(s, 116, 82, 52, { l: 19, n: 24, flowers: 10, size: 10.5 }); s.line('M120 0L120 20', .6); s.shape('M100 38L110 18L130 18L140 38Z', GOLD, { ink: .7 }); flowerCrown(s, 77, F - 146, 31, 11, { l: 14, n: 5, r: 8.5 });
    for (const [i, X] of [244, 274, 303].entries()) lantern(s, X, 132, 10.5, 116, i); bowl(s, 190, F - 147, 58, '#ffd65c'); cream(s, 293, F - 90, .8);
    // the cake of the longest day
    s.shape(`M${x - 13} 127L${x + 13} 127L${x + 6} 112L${x - 6} 112Z`, '#cfe8e2', { ink: .7 }); s.shape(box(x - 46, 106, 92, 8, 4), '#eaf6f2', { ink: .8 }); s.shape(box(x - 37, 62, 74, 44, 6), '#f0c98a'); s.flat(box(x - 37, 80, 74, 9, 0), WHITE); s.shape(`M${x - 40} 72L${x - 40} 62Q${x - 38} 55 ${x - 28} 55L${x + 28} 55Q${x + 38} 55 ${x + 40} 62L${x + 40} 72q-6 9 -11 0q-6 11 -13 1q-7 9 -14 0q-7 10 -14 -1q-7 10 -14 0q-6 8 -14 0Z`, WHITE, { ink: .7 }); for (const [a, b, r] of [[-26, 47, 11], [26, 47, 11], [-9, 45, 12], [10, 45, 12]]) strawberry(s, x + a, b, r, a / 90); daisy(s, x, 31, 12); return {};
  },
  garden(s, w, h, o) {
    const m = w * .5, X = m - 190, r = dice(624), lamps = []; for (let i = 0; i < 22; i++) { const a = m - 500 + i * 47 + r() * 26, b = h - 24 - r() * 22; if (a > m - 458 && a < m - 158) continue; s.pen([[a, h - 6], [a + 3, b + 6]], .6, .4, '#3a8a52'); FLOWERS[i % 4](s, a + 3, b, 8 + r() * 3, .45); }
    // the lanterns wait for their turn
    const rope = [[X + 6, 46], [m - 18, 40], [m + 146, 48], [m + 310, 70], [m + 470, 104]]; s.line(rope.map(([a, b], i) => (i ? `Q${(a + rope[i - 1][0]) / 2} ${(b + rope[i - 1][1]) / 2 + 34} ${a} ${b}` : `M${a} ${b}`)).join(''), .6, '#6b4a35'); let k = 0; for (let i = 0; i < 4; i++) for (const t of [.27, .73]) { const y = rope[i][1] + (rope[i + 1][1] - rope[i][1]) * t + 68 * t * (1 - t); if (i * 2 + (t > .5) in { 0: 1, 3: 1, 7: 1 }) continue; const c = lantern(s, rope[i][0] + (rope[i + 1][0] - rope[i][0]) * t, y + 25, 15 + k % 2 * 2, y, k++, o.night); if (o.night) lamps.push(c); }
    s.at(m + 102, 58, 1, .05, 1, () => { s.line('M-20 -2L-20 10M20 -2L20 10', .4, '#6b4a35'); s.shape(box(-36, 8, 72, 25, 3), '#ecc994', { ink: .75 }); write(s, o.night ? 'NOW' : 'NOT YET', 0, 21, 9.5, '#28396b', .75); });
    // the pole
    s.shape(`M${X - 62} ${h - 4}Q${X - 34} ${h - 32} ${X} ${h - 33}Q${X + 36} ${h - 32} ${X + 66} ${h - 4}Z`, o.night ? '#2f7a5a' : '#8fd08a', { ink: .7 }); leafy(s, along([[X, h - 26], [X, 44]], 0, 10), 19, { every: 1e9, first: 1e9, ink: .7 }); for (let i = 0; i < 6; i++) s.tube(`M${X - 12} ${h - 50 - i * 34}Q${X} ${h - 50 - i * 34} ${X + 12} ${h - 63 - i * 34}`, 6, i % 2 ? '#5aa6e8' : GOLD, { ink: .5, cap: 'butt' }); vine(s, [[X - 74, 84], [X, 74], [X + 74, 84]], { l: 17, sag: 0, every: 6, first: 3, ink: .65 }); for (const q of [-1, 1]) kranz(s, X + q * 62, 113, 22, { l: 12, flowers: 5, size: 7.5, ribbons: q < 0 ? [GOLD, '#8fc4ff'] : [PINK, GOLD] }); daisy(s, X, 40, 17, .7);
    flowerCrown(s, m + 2, h - 148, 56, 30, { l: 17, n: 7, r: 11 }); duck(s, m - 338, h - 15, 1.15, () => flowerCrown(s, 16, -43, 15, 6, { l: 9, n: 3, r: 7, ink: .5 }));
    // strawberries on the grass
    s.shape(`M${m + 72} ${h - 34}Q${m + 140} ${h - 40} ${m + 214} ${h - 34}L${m + 236} ${h - 8}Q${m + 144} ${h - 3} ${m + 50} ${h - 8}Z`, '#fffaf0', { ink: .8 }); for (const a of [76, 208]) daisy(s, m + a, h - 15, 7, .35); bowl(s, m + 112, h - 12, 80); cream(s, m + 171, h - 14, .86); return { lamps, taken: [[m - 250, m - 160]] };
  },
  library(s, w, h) { const F = f(h); kranz(s, w / 2, 118, 77, { l: 25, n: 30, flowers: 12, size: 14 }); flowerCrown(s, 236, F - 92, 36, 18, { l: 15, n: 5, r: 9.5 }); return {}; },
  bridge(s, w, h) { vine(s, [[16, 26], [w * .33, 32], [w * .64, 46], [w - 16, 58]], { l: 17, sag: 12 }); flowerCrown(s, w * .4, f(h) - 88, 42, 19, { l: 17, n: 5, r: 11 }); return {}; },
  // The robot has been given one as well. More are on their way.
  workshop(s, w, h) { const y = f(h) - 88; flowerCrown(s, w - 118, y - 34, 23, 9, { l: 11, n: 5, r: 6.3 }); kranz(s, 292, y - 26, 22, { l: 13, flowers: 4, size: 8.5, n: 13 }); for (const [i, [a, q]] of [[176, -.1], [196, .16], [216, -.05]].entries()) { s.pen([[a - 22, y - 4], [a + 16, y - 8 - i * 2]], .7, .4, '#3a8a52'); s.shape(leaf(a - 6, y - 6, 12, q - .8), LEAF, { ink: .4 }); FLOWERS[i](s, a + 20, y - 10 - i * 2, 9, .45); } return {}; },
  radio(s, w, h) { const F = f(h); for (const x of [46, w - 46]) flowerCrown(s, x, F - 88, 27, 11, { l: 13, n: 5, r: 8 }); return {}; },
  reactor(s, w) { flowerCrown(s, w / 2, 78, 66, 44, { l: 23, n: 7, r: 14.5, ink: .7 }); return {}; },
  // The ship herself wears the largest one, on top of the dome.
  hull(s, P) {
    const G = P.by.garden, q = [[0, G.h], [10, -G.h * .27], [G.w - 10, -G.h * .27], [G.w, G.h]], at = []; let last; for (let t = .042; t < .952; t += .0015) { const u = 1 - t, B = [u ** 3, 3 * u * u * t, 3 * u * t * t, t ** 3], D = [-3 * u * u, 3 * u * u - 6 * u * t, 6 * u * t - 3 * t * t, 3 * t * t], [x, y, X, Y] = [B, D].flatMap(k => [0, 1].map(j => k.reduce((n, v, i) => n + v * q[i][j], 0))), a = Math.atan2(Y, X), p = [G.x + x + Math.sin(a) * 18, G.y + y - Math.cos(a) * 18, a]; if (!last || Math.hypot(p[0] - last[0], p[1] - last[1]) > 27) at.push(last = p); }
    leafy(s, at, 48, { every: 5, first: 3, r: 33, ink: 1.15 }); kranz(s, P.width + 236, 142, 90, { l: 40, n: 20, flowers: 8, size: 25, ink: 1.15, ribbons: [GOLD, '#8fc4ff'] }); return {};
  },
};
