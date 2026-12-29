// Saint Patrick's Day. Everything that can be green is green, the painter is not finished yet, and
// whoever stood still too long is wearing a hat. The rainbow gets up in the garden, climbs over the
// radio tower and comes down in the Life Boat, where the pot stands.

import { INK, WHITE, box, circle, dice, mix } from '../sketch.js';
import { FLOOR, prop } from '../parts.js';
import { side } from '../lifeboat.js';
import { bow } from './christmas.js';
import { banner, dot, fluff, leaf, oval, spots } from './easter.js';
import { crowns, glass } from './hearts.js';

const GREEN = '#4fb163', FRESH = '#93d67c', PALE = '#cdefb0', DEEP = '#2f7d46', PAINT = '#3cc062', GOLD = '#f5bd3d', AMBER = '#c98a2a', ORANGE = '#ff9d47';
const f = h => h - FLOOR, n1 = v => v.toFixed(1), turn = (x, y, r, a) => (u, v) => `${n1(x + (u * Math.cos(a) - v * Math.sin(a)) * r)} ${n1(y + (u * Math.sin(a) + v * Math.cos(a)) * r)}`;

// ---- clover ---------------------------------------------------------------------------------------
// The shamrock has three leaves. As a path: its middle at (x, y), each leaf r long.
export const clover = (x, y, r, a = 0, n = 3) => { let d = ''; for (let i = 0; i < n; i++) { const p = turn(x, y, r, a + i / n * 6.2832), b = n > 3 ? .82 : 1, q = (u, v) => p(u * b, v); d += `M${q(0, 0)}C${q(-.26, -.12)} ${q(-.8, -.36)} ${q(-.65, -.8)}C${q(-.55, -1.1)} ${q(-.12, -1.1)} ${q(0, -.84)}C${q(.12, -1.1)} ${q(.55, -1.1)} ${q(.65, -.8)}C${q(.8, -.36)} ${q(.26, -.12)} ${q(0, 0)}Z`; } return d; };
const stalk = (x, y, r, a = 0) => { const p = turn(x, y, r, a); return `M${p(0, 0)}Q${p(.02, .6)} ${p(.22, 1.15)}`; };
// Paper ones, all of a colour in one go: [[x, y, r, a], …].
function shamrocks(s, at, c = GREEN, ink = .55) { s.line(at.map(([x, y, r, a = 0]) => stalk(x, y, r, a)).join(''), 1.050, DEEP); s.shape(at.map(([x, y, r, a = 0]) => clover(x, y, r, a)).join(''), c, { ink }); s.flat(at.map(([x, y, r, a = 0]) => clover(x, y, r * .56, a)).join(''), mix(c, '#ffffff', .3)); }
// A cushion of clover in the meadow, with a few of its white flowers.
function tuft(s, x, y, i, k = 1) {
  const r = dice(i * 131 + 7), at = Array.from({ length: 6 }, (_, j) => [x + (j - 2.500) * 13 * k + r() * 6, y - (11 + r() * 13) * k, (7.500 + r() * 2.500) * k, (r() - .5) * .7]), up = [-1, 1].slice(i % 2).map(d => [x + d * (9 + r() * 14) * k, y - (29 + r() * 7) * k]);
  s.line([...at, ...up].map(([a, b]) => `M${n1(a)} ${n1(b)}Q${n1(a)} ${n1((b + y) / 2)} ${n1((a + x) / 2)} ${y + 2}`).join(''), .5, DEEP); s.shape(up.map(([a, b]) => fluff(a, b, 6 * k, 5.500 * k, 8, 1.350)).join(''), WHITE, { ink: .4 }); s.flat(up.map(([a, b]) => oval(a, b + 2.500 * k, 5 * k, 3.200 * k)).join(''), '#ffc4d2'); for (const m of [0, 1]) s.shape(at.filter((_, j) => j % 2 === m).map(([a, b, q, t]) => clover(a, b, q, t)).join(''), m ? FRESH : GREEN, { ink: .38 });
}

// ---- the rainbow --------------------------------------------------------------------------------------
const COLOURS = ['#9d86e4', '#57b2f0', '#62c768', '#ffdb4d', '#ff9f47', '#f0625c'];                               // from the inside to the outside
const curve = (n, ...p) => Array.from({ length: n + 1 }, (_, i) => { const t = i / n, u = 1 - t; return [0, 1].map(j => p[0][j] * u ** 3 + 3 * p[1][j] * t * u * u + 3 * p[2][j] * t * t * u + p[3][j] * t ** 3); });
export function rainbow(s, line, wide, { clear = '', pale = 0, ink = .8 } = {}) {
  const side = line.map(([x, y], i) => { const [a, b] = line[Math.max(0, i - 1)], [c, d] = line[Math.min(line.length - 1, i + 1)], l = Math.hypot(c - a, d - b) || 1, q = typeof wide === 'function' ? wide(i / (line.length - 1)) : wide; return [x, y, (b - d) / l * q, (c - a) / l * q]; }), edge = q => side.map(([x, y, u, v]) => `${n1(x + u * q)} ${n1(y + v * q)}`);
  COLOURS.forEach((c, i) => s.flat(`M${[...edge(i / 6 - .5), ...edge((i + 1) / 6 - .5).reverse()].join('L')}Z`, mix(c, '#ffffff', pale) + clear)); if (ink) s.line(`M${edge(-.5).join('L')}M${edge(.5).join('L')}`, ink);
}
// Its way in the ship's own units: from the meadow, left of the lemon tree, to the pot. The garden begins at 110, -324, the hall of the Life Boat at -400, 358.
const way = w => { const x = 110 + w / 2 - 66; return [...curve(24, [x, 14], [x - 50, -390], [x - 300, -560], [480, -560]), ...curve(24, [480, -560], [180, -560], [-165, -300], [-165, 640]).slice(1)]; };

// ---- things ---------------------------------------------------------------------------------------------
// The harp of Ireland. Its foot at (0, 0), 206 high.
function harp(s, x, y, k = 1) {
  s.at(x, y, k, 0, 1, () => {
    const top = [-196, -197, -193, -187, -181, -175, -172, -171, -173], low = [-10, -12, -30, -50, -70, -90, -110, -128, -146]; for (const [c, m] of [['#b07c2a', 0], [GREEN, 1]]) s.line(top.map((a, i) => (i % 3 === 2) === !!m ? `M${-37 + i * 9} ${a + 5}L${-37 + i * 9} ${low[i]}` : '').join(''), .38, c);
    s.shape('M42 -184C54 -190 65 -180 63 -166C57 -100 36 -40 6 -4L-42 -4C-18 -40 26 -110 42 -184Z', GOLD, { ink: 1 }); s.flat('M58 -160C52 -100 32 -44 4 -8L-10 -8C20 -44 42 -104 50 -164Z', '#e0a02e'); s.flat(clover(38, -126, 8, .3) + clover(24, -84, 9.500, .4) + clover(3, -42, 11, .5), DEEP);
    s.tube('M-40 -8C-74 -46 -84 -128 -60 -176', 13, GOLD, { ink: .95 }); s.tube('M-60 -176C-56 -208 -26 -208 -9 -188C8 -168 30 -172 52 -180', 14, GOLD, { ink: .95 }); s.mark('M-46 -30C-66 -62 -72 -120 -60 -160M-48 -194C-34 -204 -22 -200 -12 -188', '#ffe9a8', .9); s.shape(circle(-62, -180, 12), GOLD, { ink: .9 }); s.line('M-62 -180m0 4a4.500 4.500 0 1 1 4 -5', .5);
    s.shape(box(-56, -8, 76, 13, 6), AMBER, { ink: .9 }); bow(s, -72, -92, .95, GREEN);
  });
}
// Saint Patrick, who showed the people of Ireland with one leaf how three can be one. The middle at (x, y), 84 by 104 with its frame.
function saint(s, x, y) {
  s.at(x, y, 1, 0, 1, () => {
    s.shape(box(-42, -52, 84, 104, 4), '#d9a441', { ink: .9 }); s.flat(box(-34, -44, 68, 88, 2), '#d3eef0'); s.flat('M-34 14Q-16 0 4 10T34 6L34 44L-34 44Z', '#a9dc92'); s.flat('M-34 28Q-6 16 34 26L34 44L-34 44Z', '#7cc47a'); s.shape(circle(0, -14, 19), '#ffe28a', { ink: .4 });
    s.line('M22 44L22 -14C22 -30 36 -29 34 -19C33 -13 26 -14 27.500 -19', 1.500, '#a8741a'); s.shape('M-19 44C-21 16 -13 5 0 5C13 5 21 16 19 44Z', '#3f9c58', { ink: .65 }); s.shape('M-5 8L5 8L7.500 44L-7.500 44Z', WHITE, { ink: .45 }); s.line('M-5 8L-7.500 44M5 8L7.500 44', .8, GOLD);
    s.shape(circle(-1, -11, 11), '#f6cfae', { ink: .6 }); s.shape('M-12 -11C-13 4 -6 13 -1 15C5 12 11 4 10 -11C7 -5 3 -6 -1 -6C-5 -6 -9 -5 -12 -11Z', WHITE, { ink: .5 }); s.line('M-3.500 -2Q-1 0 1.500 -2', .45, '#a8584a'); dot(s, circle(-5, -11, 1.300) + circle(3, -11, 1.300));
    s.shape('M-11 -17L-13 -26Q-9 -36 -1 -42Q7 -36 11 -26L9 -17Q-1 -14 -11 -17Z', WHITE, { ink: .6 }); s.line('M-1 -39L-1 -21M-6 -29L4 -29', .8, GOLD); s.line('M-11.500 -19.500Q-1 -16 9.500 -19.500', .8, GOLD);
    s.shape('M-14 14C-20 16 -23 12 -23 6L-17 4C-16 8 -13 8 -10 10Z', '#3f9c58', { ink: .55 }); s.shape(circle(-20.500, 3, 3.600), '#f6cfae', { ink: .45 }); s.line('M-20 4L-21 -6', .7, DEEP); s.shape(clover(-21, -9, 9, .05), PAINT, { ink: .45 }); s.shape(circle(22, 20, 3.600), '#f6cfae', { ink: .45 }); s.shape(box(-34, -44, 68, 88, 2), null, { ink: .55, cover: false });
  });
}
function sheep(s, x, y, k, wool = WHITE, flip = 1) {
  s.at(x, y, k, 0, flip, () => { s.line('M-15 -10L-15 0M-6 -8L-6 0M10 -8L10 0M18 -10L18 0', 1.150); s.shape(fluff(2, -22, 24, 13, 10, 1.300), wool, { ink: .85 }); s.scribble(-8, -18, 22, 7, mix(wool, '#6a6a80', .3), { n: 5, width: .6 }); s.shape(leaf(-22, -34, 12, 2.700, .4), '#3a3642', { ink: .5 }); s.shape(oval(-25, -29, 8, 10), '#3a3642', { ink: .7 }); s.shape(fluff(-22, -39, 7, 4, 6, 1.300), wool, { ink: .55 }); s.shape(leaf(-18, -34, 12, .450, .4), '#3a3642', { ink: .5 }); dot(s, circle(-28, -31, 1.800) + circle(-22, -31, 1.800), WHITE); });
}
// Mind the paint. The middle of its foot at (0, 0).
function bucket(s, x, y, k = 1, a = 0) { s.at(x, y, k, a, 1, () => { s.line('M-15 -28C-14 -50 14 -50 15 -28', .55, '#6b7186'); s.shape('M-16 -30L16 -30L13 0L-13 0Z', '#c3cbd8', { ink: .8 }); s.shape(oval(0, -30, 16, 5), PAINT, { ink: .7 }); s.shape('M-14 -28L4 -26L3 -16Q1 -11 -1 -16L-2 -21Q-5 -18 -6 -12Q-9 -7 -11 -13Z', PAINT, { ink: .45 }); }); }
// The middle of its drum at (0, 0), the grip below.
function roller(s, x, y, k, a) { s.at(x, y, k, a, 1, () => { s.line('M18 0L26 0L26 15L4 15L4 24', .7, '#6b7186'); s.shape(box(-18, -8, 36, 16, 6), PAINT, { ink: .75 }); s.shape(box(-1, 23, 10, 24, 4), ORANGE, { ink: .65 }); }); }
// Chocolate in gold paper. Somebody had to make sure.
function pot(s, x, y, k = 1) {
  s.at(x, y, k, 0, 1, () => {
    for (const [a, b, t] of [[-22, -62, -.2], [2, -68, .1], [24, -61, .3], [-12, -75, .2], [13, -77, -.2]]) s.at(a, b, 1, t, 1, () => { s.shape(oval(0, 0, 13, 10), GOLD, { ink: .65 }); s.flat(clover(0, .5, 5.500), AMBER); });
    s.shape('M-34 -50C-50 -34 -46 0 0 0C46 0 50 -34 34 -50Z', '#3d4152', { ink: 1 }); s.mark('M-33 -34C-35 -24 -31 -16 -24 -11', '#8d93a8', 1.300); s.shape(box(-41, -58, 82, 12, 6), '#525870', { ink: .9 }); s.line('M-26 -2L-31 7M26 -2L31 7', 1.300); s.shape(clover(4, -20, 14), PAINT, { ink: .4 });
    for (const [a, b, t] of [[-48, 1, -.1], [52, 3, .15]]) s.at(a, b, 1, t, 1, () => { s.shape(oval(0, 0, 11, 6), GOLD, { ink: .6 }); s.line('M-5 0L5 0', .4, AMBER); }); s.shape(oval(72, 5, 11, 6), '#7a4a2c', { ink: .6 }); s.shape('M61 5C61 -2 70 -3 74 -1L71 2L74 5L70 7L72 11C66 11 61 9 61 5Z', GOLD, { ink: .5 });
  });
}
// The middle of its brim at (x, y).
function hat(s, x, y, k, a = 0) { s.at(x, y, k, a, 1, () => { s.shape('M-19 -4L-16 -38Q0 -43 17 -38L20 -4Z', GREEN, { ink: .85 }); s.shape('M-18.500 -16L-19.500 -5L20.500 -5L19 -16Z', '#28342c', { ink: .5 }); s.shape(box(-7, -17, 15, 12, 2), GOLD, { ink: .5 }); s.flat(box(-3, -13.500, 7, 5, 1), '#28342c'); s.shape('M-33 -5Q0 3 34 -5Q37 2 31 4Q0 11 -31 4Q-37 2 -33 -5Z', GREEN, { ink: .85 }); s.shape(clover(17, -27, 9, .3), FRESH, { ink: .4 }); }); }
// Music from Ireland has heads like this.
function note(s, x, y, k, c, two) { s.at(x, y, k, .08, 1, () => { s.line(two ? 'M8 -2L8 -34L36 -40L36 -8' : 'M8 -2L8 -36Q10 -26 20 -22', 1.300); if (two) s.pen([[8, -34], [36, -40]], 2, 2); s.shape(clover(0, 1, 10, -.3) + (two ? clover(28, -5, 10, -.2) : ''), c, { ink: .55 }); }); }
const cake = (x, y, a, b) => `M${x - a} ${y}Q${x - a} ${y - b} ${x - a + b} ${y - b}L${x + a - b} ${y - b}Q${x + a} ${y - b} ${x + a} ${y}Q${x + a} ${y + b} ${x + a - b} ${y + b}L${x - a + b} ${y + b}Q${x - a} ${y + b} ${x - a} ${y}Z`;

export const shamrock = {
  lounge(s, w, h) {
    const F = f(h), S = F - 124, x0 = w * .25, x1 = w * .75, lamps = [];
    // a green cover for the sofa
    s.shape(`M${x0} ${F + 6}L${x0} ${F - 66}Q${x0} ${F - 94} ${x0 + 34} ${F - 94}L${x1 - 34} ${F - 94}Q${x1} ${F - 94} ${x1} ${F - 66}L${x1} ${F + 6}Z`, GREEN); let sprig = ''; for (let i = 0; i < 12; i++) sprig += clover(x0 + 30 + i * (x1 - x0 - 60) / 11, F - 74 + (i % 2) * 22, 8, i * .9); s.flat(sprig, '#7ccb7c'); for (const t of [.375, .5, .625]) s.line(`M${w * t} ${F - 92}L${w * t} ${F - 34}`, .5, '#21603a');
    s.shape(box(x0 - 12, F - 36, x1 - x0 + 24, 40, 12), '#70c67d'); for (const x of [x0 - 34, x1 - 14]) s.shape(box(x, F - 64, 48, 72, 13), GREEN);
    // all the lamps on the string, and between them clover
    const on = i => { const t = i / 19 * 4, k = t % 1; return [20 + t * (w - 40) / 4, 12 + 68 * k * (1 - k)]; }, bulbs = Array.from({ length: 19 }, (_, i) => on(i + .5)), hung = Array.from({ length: 18 }, (_, i) => { const [x, y] = on(i + 1), r = i % 2 ? 11.500 : 17; return [x, y + r + 4, r, ((i * 3) % 5 - 2) * .07]; });
    for (const m of [0, 1, 2]) s.shape(spots(6, bulbs.filter((_, i) => i % 3 === m).map(([x, y]) => [x, y + 5])), [PAINT, PALE, FRESH][m], { ink: .45 }); for (const [x, y] of bulbs) lamps.push([x, y + 5, '#8dff9a']); s.line(hung.map(([x, y, r]) => `M${n1(x)} ${n1(y - r - 4)}l0 6`).join(''), .5); shamrocks(s, hung.filter((_, i) => i % 2 === 0), GREEN); shamrocks(s, hung.filter((_, i) => i % 2), FRESH);
    // the planet outside is next, as far as the roller has come
    const X = w * .64, Y = 96; s.shape(circle(X, Y, 39), '#f59a86', { ink: 0 }); s.clip(circle(X, Y, 38.500), () => s.shape(`M${X - 44} ${Y - 44}L${X + 44} ${Y - 44}L${X + 44} ${Y + 16}L${X - 4} ${Y + 6}q-3 14 -7 14q-5 0 -5 -14q-5 -6 -9 0q0 22 -6 22q-6 0 -5 -22q-5 -4 -11 2Z`, PAINT, { ink: .3, inkColor: DEEP })); s.shape(circle(X, Y, 40), null, { ink: .7, cover: false }); s.mark(`M${X - 27} ${Y - 14}Q${X - 20} ${Y - 28} ${X - 6} ${Y - 31}`, PALE, 1.200); s.pen([[X - 68, Y + 24], [X, Y + 5], [X + 68, Y - 30]], .9, .6, '#ffe9b0');
    roller(s, X + 22, Y + 17, 1, -.5); bucket(s, X - 84, Y + 56, .95, -.28); s.shape(spots(3.500, [[X - 58, Y + 6], [X - 98, Y + 8]]) + spots(2.400, [[X - 70, Y - 6], [X - 86, Y + 4]]), PAINT, { ink: .4 });
    // on the window sill: two sheep, one of them already done, and a pot of the real thing
    sheep(s, 236, S, 1); sheep(s, 306, S, 1, '#8ee07f', -1); for (const [a, b, c] of [[-26, -36, DEEP], [24, -38, DEEP], [-1, -48, GREEN], [-15, -27, FRESH], [14, -27, GREEN]]) { s.line(`M770 ${S - 14}Q${770 + a * .3} ${S + b * .7} ${770 + a} ${S + b}`, .7, DEEP); s.shape(clover(770 + a, S + b, 13, a * .012), c, { ink: .5 }); } s.shape(`M752 ${S - 17}L788 ${S - 17}L783 ${S}L757 ${S}Z`, ORANGE, { ink: .8 });
    // "welcome", as they write it in Ireland, and the drum that goes with every song
    banner(s, 98, 82, 60, 'Failte', 15, { tails: GREEN, ink: DEEP, weight: 1.100, tall: 12.500 }); s.line('M78.800 81.900l3.600 -3.100', .95, DEEP); s.shape(circle(98, 150, 32), '#a86f42', { ink: .95 }); s.shape(circle(98, 150, 26), '#fbeed2', { ink: .6 }); shamrocks(s, [[98, 152, 15]], GREEN, .45); s.pen([[124, 128], [140, 160], [148, 174]], 1.300, 1.500, '#8a5a3a');
    saint(s, w - 96, 122); hat(s, 146, F - 99, .72, -.12); harp(s, w - 63, F + 46, .9); return { lamps, taken: [[w - 150, w]] };
  },
  galley(s, w, h) {
    const F = f(h);
    s.flat(circle(129.200, 95, 14.500), PAINT); for (const [x, c] of [[214, GREEN], [242, FRESH], [270, PAINT], [300, PALE], [330, DEEP], [360, FRESH]]) prop(s, 'mug', x, 44, .9, c); for (const x of [120, 230, 340]) s.shape(`M${x - 20} 38L${x - 10} 18L${x + 10} 18L${x + 20} 38Z`, FRESH, { ink: .7 }); for (const x of [84, 178, 272, 356]) s.flat(box(x - 23, F + 4, 46, 13, 6), GREEN);
    // the tea comes out green today, and so does the machine
    s.shape(box(44, F - 150, 66, 62, 7), GREEN); s.shape(box(54, F - 124, 46, 34, 4), '#26242e', { ink: .7 }); s.pen([[77, F - 122], [77, F - 106]], 1.300, 1.200, FRESH); s.shape(box(66, F - 108, 22, 18, 3), WHITE, { ink: .5 }); s.flat(box(67.500, F - 104, 19, 13, 2), FRESH); for (const x of [58, 74, 90]) s.shape(circle(x, F - 137, 4.500), GOLD, { ink: .4 }); hat(s, 77, F - 153, .86, .06);
    // a cloth on the counter
    let d = `M22 ${F - 80}L360 ${F - 80}L360 ${F - 62}`; for (let i = 0; i < 13; i++) d += `q-13 17 -26 0`; s.shape(d + 'Z', '#bfe8a6', { ink: .65 }); s.flat(Array.from({ length: 13 }, (_, i) => clover(35 + i * 26, F - 66, 7, (i % 3 - 1) * .3)).join(''), GREEN);
    // the pancakes, with butter and honey, and the one that was turned too well
    const x = 212, Y = F - 146; s.shape(cake(x, Y - 4, 58, 4), WHITE, { ink: .65 }); for (const [i, a] of [[0, 44], [1, 46], [2, 42], [3, 43]]) { s.shape(cake(x + [0, 3, -3, 1][i], Y - 13 - i * 10.500, a, 5.500), '#c9ec8c', { ink: .6 }); s.line(`M${x + [0, 3, -3, 1][i] - a + 8} ${Y - 15 - i * 10.500}L${x + [0, 3, -3, 1][i] + a - 8} ${Y - 15 - i * 10.500}`, .8, '#7dbb4c'); }
    s.shape(`M${x - 33} ${Y - 50}Q${x} ${Y - 56} ${x + 31} ${Y - 50}L${x + 30} ${Y - 30}q-4 7 -8 0l0 -9q-5 -5 -9 1l0 22q-4 7 -8 0l0 -20q-7 -6 -12 -1l0 8q-4 7 -8 0l0 -9q-6 -4 -10 2Z`, '#ffb93d', { ink: .5 }); s.shape(`M${x - 11} ${Y - 50}L${x - 8} ${Y - 58}L${x + 11} ${Y - 58}L${x + 9} ${Y - 50}Z`, '#fff3a6', { ink: .55 });
    s.shape('M140 -2L212 -2C216 6 210 12 200 10C194 9 192 17 186 24C181 28 176 22 178 15C178 10 170 11 164 13C154 15 138 10 140 -2Z', '#c9ec8c', { ink: .7 }); s.line('M150 5Q172 9 202 4', .8, '#7dbb4c');
  },
  garden(s, w, h, o) {
    const n = o.night, lamps = [];
    rainbow(s, way(w).slice(0, 14).map(([x, y]) => [x - 110, y + 324]), 120, { clear: n ? '96' : 'c8', pale: n ? .3 : 0, ink: n ? .4 : .55 });
    // three of the lemons have been seen to
    s.flat([[-34, -112], [8, -100], [-18, -154]].map(([x, y]) => oval(w / 2 + x + 1, h + y, 9, 7)).join(''), '#8fd64a');
    for (const [i, x] of [40, 150, 300, 420, 590, 706, 896, 1000, 1096, 1190, 1268, 1462, 1580, 1700, 1850, 1960].entries()) tuft(s, x * w / 2048, h - 5 - (i % 3) * 3, i, 1.150 + (i % 2) * .15);
    sheep(s, w * .24, h - 9, 1.550); sheep(s, w * .5 - 38, h - 12, 1.350, WHITE, -1); sheep(s, w * .755, h - 10, 1.600, n ? '#6fc46c' : '#8ee07f', -1); hat(s, w * .755 + 36, h - 77, .8, .16);
    // the big one goes to the tree that has the head for it, and the room under the glass
    const [X, Y, k] = crowns(w, h, o.season).filter(([x]) => x > w / 2).map(([x, y, k]) => [x - 3, y - 1.2 * k + 5, Math.min(k / 44, (y - 1.2 * k - glass(w, h, x) - 10) / 43)]).reduce((a, b) => b[2] > a[2] ? b : a); hat(s, X, Y, k, -.06);
    // four leaves: one in the whole garden
    s.line(`M${w / 2 + 172} ${h - 25}Q${w / 2 + 173} ${h - 14} ${w / 2 + 169} ${h - 6}`, .5, DEEP); s.shape(clover(w / 2 + 172, h - 26, 11, .45, 4), PAINT, { ink: .42 });
    return { lamps };
  },
  // Straight through two ceilings, and no better place for a pot of gold than a boat.
  lifeboat(s, w) {
    const line = way(2048).slice(24).map(([x, y]) => [x + 400, y - 358]).filter(([, y]) => y > -60 && y < 80); rainbow(s, [...line, [232, 112]], t => 96 - 40 * t * t, { clear: 'cc', ink: .5 }); pot(s, 230, 142, .74); side(s, w / 2);
  },
  reactor(s, w) { hat(s, w / 2, 32, .62, -.1); },
  bridge(s, w, h) { s.flat(circle(w * .74, 116, 31), PAINT); hat(s, w * .4, f(h) - 102, 1.450, .07); },
  library(s, w, h) { s.flat(circle(w / 2 + 21, 137.600, 22.800), PAINT); hat(s, 312, f(h) - 51, .74, .1); },
  radio(s, w, h) {
    const F = f(h); for (const x of [18, w - 74]) { s.flat(circle(x + 28, F - 66, 12) + circle(x + 28, F - 28, 19), PAINT); s.flat(circle(x + 28, F - 28, 7), '#28342c'); }
    note(s, 92, F - 76, .86, FRESH, true); note(s, 146, F - 38, .84, PALE); note(s, 162, F - 122, .98, PAINT, true); note(s, 238, F - 33, .72, FRESH);
  },
  workshop(s, w, h) {
    const F = f(h), T = F - 88; s.flat(box(w - 140, T - 34, 44, 26, 6), '#8ee07f'); s.flat(box(w - 133, T - 28, 30, 15, 3), '#28396b'); hat(s, w - 118, T - 35, .66, -.1);
    // cut out of a board, and half of it is done
    s.line(`M262 ${T - 40}L286 ${T}`, 1.500, '#8a5a3a'); const d = clover(236, T - 36, 38, 0); s.shape(`M230 ${T - 36}L242 ${T - 36}Q243 ${T - 12} 252 ${T}L232 ${T}Q229 ${T - 14} 230 ${T - 36}Z`, '#e3b878', { ink: .8 }); s.shape(d, '#e3b878', { ink: .9 }); s.clip(d, () => s.shape(`M190 ${T - 90}L247 ${T - 90}q6 14 -2 26q8 12 -4 24q6 14 -6 24L190 ${T}Z`, PAINT, { ink: 0 })); s.shape(d, null, { ink: .9, cover: false }); bucket(s, 318, T, 1); s.pen([[322, T - 30], [340, T - 58]], 1.700, 1.300, '#c08a4a');
  },
  hull(s, P) {
    const w = P.width, R = w + 640, G = P.by.garden, lw = s.lineWidth;
    rainbow(s, way(G.w), 120, { ink: .9 });
    // the red parts are next: the edge of the tower is done, the stripe on the nose nearly
    s.flat('M-434 -284Q-430 -298 -398 -298L-16 -298Q14 -298 20 -284Z', GREEN); s.flat(circle(-338, -404, 12), GREEN);
    s.clip(`M${w - 30} -27L${w + 90} -28C${w + 430} -10 ${R} 380 ${R + 10} 700C${R - 16} 1160 ${w + 390} 1486 ${w + 60} 1496L${w - 30} 1496Z`, () => s.flat(`M${w - 20} 267C${w + 110} 263 ${w + 220} 273 ${w + 318} 289q-12 10 2 17q-10 12 5 23C${w + 240} 316 ${w + 130} 309 ${w - 20} 313Z`, PAINT));
    s.lineWidth = lw * .55; s.line(`M${w + 338} 62C${w + 346} 120 ${w + 344} 190 ${w + 336} 262`, 1.600, '#8a5a3a'); roller(s, w + 334, 310, 2.700, 1.720); s.lineWidth = lw;
    s.shape(circle(w + 236, 142, 88), WHITE, { ink: 1.100 }); s.line(stalk(w + 236, 146, 66, 0), 4, DEEP); s.shape(clover(w + 236, 146, 66), GREEN, { ink: 1 }); s.flat(clover(w + 236, 146, 38), FRESH);
  },
};
