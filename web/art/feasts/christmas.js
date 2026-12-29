// Christmas: a tree with everybody's own baubles, a gingerbread house, a wreath here and
// there, and lights along the whole ship.

import { WHITE, box, circle, star, twinkle, petals, dice, mix } from '../sketch.js';
import { FLOOR, prop } from '../parts.js';
import { drawMade, known } from '../made.js';
import { magi } from '../chapel.js';

const PINE = '#2f7d55', DEEP = '#256848', RED = '#d8434a', GOLD = '#ffd65c', LAMPS = ['#ffd65c', '#ff7a6a', '#8fd8ff', '#a7f0b0', '#ffb3e0'];

// ---- greenery -------------------------------------------------------------------------
// A garland along points, sagging between them.
export function garland(s, points, { sag = 16, bows = true, color = PINE } = {}) {
  for (let i = 0; i < points.length - 1; i++) {
    const [x0, y0] = points[i], [x1, y1] = points[i + 1], n = Math.max(4, Math.round(Math.hypot(x1 - x0, y1 - y0) / 13)), at = t => [x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)];
    let up = '', low = ''; for (let k = 0; k <= n; k++) { const [x, y] = at(k / n), q = k % 2 ? 9 : 5; up += `${k ? 'L' : 'M'}${x} ${y - q}`; low = `L${x + 3} ${y + (k % 2 ? 6 : 10)}` + low; }
    s.shape(up + low + 'Z', color, { ink: .7 }); for (let k = 1; k < n; k += 2) { const [x, y] = at(k / n); s.flat(circle(x, y + 1, 3), k % 4 === 1 ? RED : GOLD); }
  }
  if (bows) for (const [x, y] of points) bow(s, x, y, 1);
}
export function bow(s, x, y, k = 1, c = RED) { s.at(x, y, k, 0, 1, () => { s.shape('M0 2L-9 24L-3 21L1 26ZM0 2L9 24L4 21L-1 26Z', mix(c, '#5a1420', .25), { ink: .5 }); s.shape('M0 0C-8 -13 -21 -11 -19 0C-21 10 -8 11 0 0C8 -13 21 -11 19 0C21 10 8 11 0 0Z', c, { ink: .6 }); s.shape(circle(0, 0, 4.5), c, { ink: .5 }); }); }
export function wreath(s, x, y, r) { s.shape(petals(x, y, r, r * .82, 14, .13, 1.1), PINE, { ink: .7 }); s.shape(circle(x, y, r * .52), null, { ink: .6, cover: false }); for (let i = 0; i < 7; i++) { const a = i / 7 * 6.283; s.flat(circle(x + Math.cos(a) * r * .75, y + Math.sin(a) * r * .75, r * .09), i % 2 ? GOLD : RED); } bow(s, x, y + r * .8, r / 34); }
const snowflake = (s, x, y, r) => { for (let i = 0; i < 3; i++) { const a = i / 3 * Math.PI, c = Math.cos(a) * r, d = Math.sin(a) * r; s.mark(`M${x - c} ${y - d}L${x + c} ${y + d}`, WHITE, .8); } for (let i = 0; i < 6; i++) { const a = i / 6 * 6.283, c = Math.cos(a), d = Math.sin(a), q = r * .6; s.mark(`M${x + c * q} ${y + d * q}L${x + Math.cos(a + .5) * r * .85} ${y + Math.sin(a + .5) * r * .85}M${x + c * q} ${y + d * q}L${x + Math.cos(a - .5) * r * .85} ${y + Math.sin(a - .5) * r * .85}`, WHITE, .6); } };

// ---- the tree -----------------------------------------------------------------------------
// Where a bauble can hang, from the foot of the tree at (0,0). Everybody's own go on first,
// the ship's plain ones fill the rest.
export const TREE = { w: 196, h: 272 };
export const HOOKS = [[-34, -118], [30, -132], [-8, -176], [58, -84], [-62, -72], [6, -92], [-24, -48], [36, -44], [-72, -34], [76, -40], [14, -214], [-30, -150], [44, -112], [-48, -100], [12, -140], [-12, -74], [64, -58], [-84, -50], [-4, -36], [22, -70], [-14, -204], [28, -172], [-52, -44], [50, -140]];
export function tree(s, x, y, t = {}) {
  s.save().move(x, y); s.shape(box(-12, -34, 24, 36, 3), '#8a5a3a', { ink: .8 }); s.shape('M-30 -10L30 -10L24 14L-24 14Z', RED, { ink: .8 }); s.mark('M-24 0L25 0', GOLD, 1);
  // four skirts of branches, the lowest first
  for (const [top, low, half] of [[-128, -22, 98], [-178, -74, 80], [-222, -124, 60], [-258, -174, 38]]) {
    let d = `M0 ${top}C${half * .3} ${top + 40} ${half * .62} ${low - 26} ${half} ${low}`; const n = 7; for (let i = 0; i < n; i++) { const a = half - (i + .5) * 2 * half / n, b = half - (i + 1) * 2 * half / n; d += `Q${a} ${low + 15 + (i % 2) * 4} ${b} ${low + (i === n - 1 ? 0 : 3)}`; }
    s.shape(`${d}C${-half * .62} ${low - 26} ${-half * .3} ${top + 40} 0 ${top}Z`, PINE, { ink: .95 }); s.scribble(-half * .55, low - 24, half * 1.1, 18, DEEP, { n: 8, width: .9 });
  }
  // a string of lights that winds round it
  const lamps = []; for (const [y0, half] of [[-34, 92], [-86, 72], [-136, 54], [-186, 33]]) { s.line(`M${-half} ${y0 - 14}Q0 ${y0 + 20} ${half} ${y0 - 12}`, .32, '#1c4a34'); for (let i = 0; i < Math.round(half / 11); i++) { const q = (i + .5) / Math.round(half / 11), X = -half + 2 * half * q, Y = y0 - 13 + 66 * q * (1 - q); s.shape(circle(X, Y + 2, 3.8), LAMPS[(i + lamps.length) % 5], { ink: .3 }); lamps.push([x + X, y + Y + 2, LAMPS[(i + lamps.length) % 5]]); } }
  const own = t.ornaments || [], used = new Set();
  for (const o of own.slice(-HOOKS.length)) { let i = o.hook ?? 0; while (used.has(i % HOOKS.length)) i++; i %= HOOKS.length; used.add(i); const [X, Y] = HOOKS[i], m = known(o.made); s.line(`M${X} ${Y - 15}l0 -5`, .35); if (m) s.at(X, Y, .3, 0, 1, () => { s.lineWidth *= 2.1; drawMade(s, m, 'ornament'); s.lineWidth /= 2.1; }); }
  HOOKS.forEach(([X, Y], i) => { if (used.has(i) || i % 3 === (own.length ? 1 : 3)) return; s.line(`M${X} ${Y - 9}l0 -4`, .35); s.shape(circle(X, Y, 8.5), [RED, GOLD, '#5aa6e8', '#c9b0ec', WHITE][i % 5], { ink: .5 }); s.mark(`M${X - 4} ${Y - 3}q2 -3 5 -3`, WHITE, .6); });
  if (t.star) { s.shape(star(0, -268, 25, .47), GOLD, { ink: .9 }); s.flat(star(0, -268, 11, .47), '#fff3c0'); lamps.push([x, y - 268, '#ffe58a', 2.6]); } else s.pen([[0, -256], [0, -268]], .6, .4, DEEP);
  s.restore(); return lamps;
}
const WRAP = [[RED, GOLD], ['#5aa6e8', WHITE], [GOLD, RED], ['#7cc7a4', WHITE], ['#c9b0ec', GOLD], ['#ff9db0', WHITE]];
export function present(s, x, y, w, h, i = 0) { const [c, r] = WRAP[i % WRAP.length]; s.shape(box(x, y - h, w, h, 3), c, { ink: .75 }); s.flat(box(x + w * .42, y - h, w * .16, h, 0), r); s.flat(box(x, y - h * .62, w, h * .2, 0), r); s.shape(box(x, y - h, w, h, 3), null, { ink: .75, cover: false }); bow(s, x + w / 2, y - h - 2, Math.min(w, h) / 52, r); }

// the cards that were read, on a string, held by clothes pegs
function strung(s, cards, [x0, y0], [x1, y1]) {
  const gap = Math.min(33, (x1 - x0) / cards.length), sag = 15; s.line(`M${x0} ${y0}Q${(x0 + x1) / 2} ${(y0 + y1) / 2 + sag * 2} ${x1} ${y1}`, .5, '#8a5a3a'); for (const [x, y] of [[x0, y0], [x1, y1]]) s.shape(circle(x, y, 3), RED, { ink: .4 });
  cards.forEach((c, i) => { const x = (x0 + x1) / 2 + (i - (cards.length - 1) / 2) * gap, t = (x - x0) / (x1 - x0), y = y0 + (y1 - y0) * t + sag * 4 * t * (1 - t), m = known(c.made); if (!m) return; s.at(x, y + 19, .212, [-.05, .06, .01, -.08, .04][i % 5], 1, () => { s.lineWidth *= 2.3; drawMade(s, m, 'card'); s.lineWidth /= 2.3; }); s.shape(box(x - 2.2, y - 5, 4.4, 10, 1), '#d9a866', { ink: .35 }); });
}

const f = h => h - FLOOR, kings = (s, o, x, y, k = 1.05) => { if (o.magi) s.at(x, y, k, 0, 1, () => magi(s)); };         // where they have got to by today
export const christmas = {
  lounge(s, w, h, o) {
    const F = f(h), x = w - 96, t = o.tree || {}; garland(s, [[14, 22], [w * .17, 14], [w * .34, 20], [w * .5, 12], [w * .66, 20], [w * .83, 14], [w - 14, 22]], { sag: 13 });
    s.flat(`M${x - 96} ${F + 34}C${x - 70} ${F + 12} ${x + 70} ${F + 12} ${x + 92} ${F + 34}C${x + 70} ${F + 50} ${x - 70} ${F + 50} ${x - 96} ${F + 34}Z`, '#b4363a'); const lamps = tree(s, x, F + 26, t);
    const n = Math.min(9, t.presents?.length ?? 0), at = [[-88, 44, 40, 30], [44, 46, 44, 26], [-46, 52, 34, 24], [-14, 54, 46, 28], [66, 40, 24, 40], [-104, 34, 30, 40], [22, 56, 30, 20], [-70, 22, 32, 26], [40, 24, 34, 30]]; for (let i = n - 1; i >= 0; i--) { const [X, Y, W, H] = at[i]; present(s, x + X, F + Y, W, H, t.presents[i].wrap ?? i); }
    // candles in the great window, one for every week of Advent and then some
    const flames = []; for (const q of [.24, .5, .76]) { const X = w * q, Y = F - 124; s.shape(box(X - 5, Y - 24, 10, 24, 2), '#fffaf0', { ink: .5 }); s.shape(`M${X} ${Y - 38}q6 7 0 13q-6 -6 0 -13Z`, '#ffc84a', { ink: .4 }); flames.push([X, Y - 32, 34, '255,190,96']); }
    if (o.cards?.length) strung(s, o.cards, [15, 74], [w * .235, 64]);
    kings(s, o, w * .37, F - 124, 1.15); return { lamps, flames, hot: { ...(o.cards?.length ? { cards: [10, 60, w * .235, 66] } : {}), tree: [x - 88, F - 236, 176, 250], presents: [x - 100, F + 10, 196, 48] }, taken: [[x - 118, x + 110]] };
  },
  galley(s, w, h, o) {
    const F = f(h); kings(s, o, 262, 44, 1.05); garland(s, [[w * .4, 98], [w * .77, 98]], { sag: 4 });
    // a gingerbread house on the pastry case, already nibbled at one corner
    s.at(212, F - 147, .92, 0, 1, () => { s.shape('M-34 0L-34 -30L0 -58L34 -30L34 0Z', '#c98042', { ink: .8 }); s.shape('M-42 -26L0 -62L42 -26L36 -20L0 -50L-36 -20Z', WHITE, { ink: .7 }); s.shape(box(-8, -22, 16, 22, 5), '#8a4a2a', { ink: .55 }); for (const [x, y, c] of [[-22, -16, RED], [22, -16, '#7cc7a4'], [0, -36, GOLD]]) s.shape(circle(x, y, 4.6), c, { ink: .4 }); s.shape(box(16, -62, 9, 18, 1), RED, { ink: .5 }); });
    for (const [x, c] of [[320, '#c98042'], [342, '#c98042'], [364, '#c98042']]) s.at(x, F - 92, .5, 0, 1, () => { s.shape('M0 -44C-12 -44 -12 -28 -5 -27L-22 -22L-20 -12L-9 -14L-14 4L-4 4L0 -6L4 4L14 4L9 -14L20 -12L22 -22L5 -27C12 -28 12 -44 0 -44Z', c, { ink: 1.1 }); for (const y of [-20, -12]) s.flat(circle(0, y, 2.4), WHITE); });
    for (const [x, y, r] of [[116, 82, 20], [92, 60, 11], [138, 104, 12]]) snowflake(s, x, y, r); wreath(s, w - 70, F - 86, 25); return {};
  },
  workshop(s, w, h) { garland(s, [[14, 12], [w * .33, 18], [w * .66, 12], [w - 14, 18]], { sag: 10 }); s.at(w - 118, f(h) - 136, .62, -.12, 1, () => { s.shape('M-28 6C-24 -28 8 -52 30 -34C18 -34 16 -14 28 6Z', RED, { ink: 1 }); s.shape(box(-34, 0, 68, 14, 7), WHITE, { ink: .9 }); s.shape(circle(32, -32, 9), WHITE, { ink: .8 }); }); return {}; },
  library(s, w, h, o) { const mid = h * .47; kings(s, o, w * .5, mid - 51, .95); garland(s, [[8, mid - 44], [w * .25, mid - 48], [w * .5, mid - 44], [w * .75, mid - 48], [w - 8, mid - 44]], { sag: 12 }); snowflake(s, w / 2 - 22, 96, 17); snowflake(s, w / 2 + 26, 136, 13); return {}; },
  bridge(s, w, h, o) { kings(s, o, w * .6, f(h) - 95, 1.2); garland(s, [[18, 24], [w * .33, 34], [w * .64, 48], [w - 22, 62]], { sag: 9 }); bow(s, w * .4, f(h) - 108, 1.1); return {}; },
  gallery(s, w) { garland(s, [[8, 16], [w * .33, 20], [w * .66, 20], [w - 8, 16]], { sag: 7 }); return {}; },
  // Bulbs along the rim of the boat, and a wreath at her bow.
  lifeboat(s, w) {
    garland(s, [[44, 8], [w * .5, 14], [w - 8, 8]], { sag: 8 }); const lamps = [], y = t => 116 + 44 * t * (1 - t) * .9; let d = ''; for (let i = 0; i <= 20; i++) d += `${i ? 'L' : 'M'}${70 + (w - 140) * i / 20} ${y(i / 20)}`; s.line(d, .5, '#22402f');
    for (let i = 0; i < 10; i++) { const t = (i + .5) / 10, x = 70 + (w - 140) * t, c = LAMPS[i % 5]; s.shape(circle(x, y(t) + 6, 5), c, { ink: .4 }); lamps.push([x, y(t) + 6, c]); } wreath(s, 98, 156, 15); return { lamps };
  },
  nursery(s, w, h) { garland(s, [[8, 10], [w * .33, 16], [w * .66, 16], [w - 8, 10]], { sag: 8 }); bow(s, 27, f(h) - 166, .95); return {}; },          // the giraffe is dressed for it as well
  radio(s, w) { garland(s, [[8, 10], [w * .5, 14], [w - 8, 10]], { sag: 8 }); wreath(s, w * .5, 72, 24); return {}; },
  reactor(s, w, h) { bow(s, w / 2, 62, 2.6); garland(s, [[14, 14], [w * .5, 20], [w - 14, 14]], { sag: 9, bows: false }); return {}; },
  cinema(s, w) { garland(s, [[46, 14], [w * .5, 10], [w - 46, 14]], { sag: 5 }); return {}; },
  garden(s, w, h, o) {
    kings(s, o, w * .5 - 176, h - 8, 1.35);
    // a snowman with a borrowed cap, and lights in the lemon tree
    const x = w * .72, y = h - 14; s.shape(circle(x, y - 26, 30), WHITE, { ink: .9 }); s.shape(circle(x, y - 72, 22), WHITE, { ink: .9 }); s.shape(circle(x, y - 106, 16), WHITE, { ink: .9 }); for (const [a, b] of [[-5, -110], [6, -110], [0, -78], [0, -66]]) s.flat(circle(x + a, y + b, 2.4), '#26242e'); s.shape(`M${x} ${y - 106}l17 3l-16 4Z`, '#ee7c33', { ink: .45 }); s.shape(`M${x - 15} ${y - 92}q15 8 30 0l1 8q-16 8 -32 0Z`, RED, { ink: .5 }); s.shape(`M${x + 8} ${y - 87}l8 24l-9 1l-6 -23Z`, RED, { ink: .5 });
    s.shape(`M${x - 17} ${y - 116}C${x - 20} ${y - 134} ${x + 20} ${y - 134} ${x + 17} ${y - 116}Z`, WHITE, { ink: .7 }); s.shape(box(x - 18, y - 119, 36, 6, 3), '#28396b', { ink: .5 }); s.pen([[x - 20, y - 76], [x - 44, y - 92]], .8, .5, '#6b4a35'); s.pen([[x + 20, y - 76], [x + 42, y - 96]], .8, .5, '#6b4a35');
    const lx = w * .5, lamps = []; for (const [i, [a, b]] of [[-48, -104], [-28, -126], [-6, -118], [18, -134], [40, -110], [54, -128], [-40, -146], [4, -160], [30, -158]].entries()) { s.shape(circle(lx + a, h + b, 4), LAMPS[i % 5], { ink: .3 }); lamps.push([lx + a, h + b, LAMPS[i % 5]]); } return { lamps, ...(o.magi ? { taken: [[w * .5 - 252, w * .5 - 102]] } : {}) };
  },
  // a string of bulbs from the radio tower over the dome and the chapel down to the nose
  hull(s, P) {
    const G = P.by.garden, C = P.by.chapel, w = P.width, line = [[-440, -300], [-220, -306], [18, -300], [G.x - 6, -10]], n = 14, lamps = []; for (let i = 1; i < n; i++) { const t = i / n, x = G.x + G.w * t; line.push([x, 6 - 330 * 1.0 * (1 - (2 * t - 1) ** 2) * .955 - 8]); }
    line.push([G.x + G.w + 4, -14], [C.x - 50, C.y + C.h * .43 + 8], [C.x + C.w * .22, C.y + 34], [C.x + C.w / 2 - 22, C.y - 42]); const right = [[C.x + C.w / 2 + 22, C.y - 42], [C.x + C.w * .78, C.y + 34], [C.x + C.w + 50, C.y + C.h * .43 + 8], [w + 250, 20], [w + 430, 150], [w + 560, 340], [w + 632, 560]];
    for (const run of [line, right]) for (let i = 0; i < run.length - 1; i++) { const [x0, y0] = run[i], [x1, y1] = run[i + 1], d = Math.hypot(x1 - x0, y1 - y0), sag = Math.min(16, d * .07), m = Math.max(1, Math.round(d / 74)); s.line(`M${x0} ${y0}Q${(x0 + x1) / 2} ${(y0 + y1) / 2 + sag * 2} ${x1} ${y1}`, .7, '#22402f'); for (let k = 0; k < m; k++) { const t = (k + .5) / m, x = x0 + (x1 - x0) * t, y = y0 + (y1 - y0) * t + 4 * sag * t * (1 - t) + 11, c = LAMPS[lamps.length % 5]; s.shape(circle(x, y, 12), c, { ink: .8 }); lamps.push([x, y, c, 3.4]); } }
    return { lamps };
  },
};
