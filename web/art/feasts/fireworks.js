// The captain's national day in the three colours of that flag, whichever they are: pleated
// fans and pennants, paper windmills, sparklers in a bucket of sand, fireworks painted on
// the big window, and a picnic that has to do without a meadow.

import { INK, WHITE, box, circle, mix, star, twinkle } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { duck } from './midsummer.js';

const GOLD = '#ffd65c', TIN = '#b7c3d6', SHADE = '#20183a', f = h => h - FLOOR;
const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)), lum = c => { const [r, g, b] = rgb(c); return (r * .3 + g * .59 + b * .11) / 255; };
const flag = o => (o.colours?.length > 2 ? o.colours : ['#c8313e', '#fffefa', '#3c4a8f']);
const strong = c => c.find(k => lum(k) < .8) || '#c8313e';                                     // the first one that shows on white paper
// The same colour as light: a dark blue would be lost against the night, and black has no light at all.
const bright = c => { const v = rgb(c), m = Math.max(...v); return m < 70 ? '#ffe9b0' : mix('#' + v.map(n => Math.round(n * 255 / m).toString(16).padStart(2, '0')).join(''), '#ffffff', .16); };
const outside = c => c.map(k => (lum(k) < .36 ? mix(k, '#ffffff', .24) : k));                      // paint for things that hang before a dark sky
const round = (x, y) => (a, r) => `${(x + Math.cos(a) * r).toFixed(1)} ${(y + Math.sin(a) * r).toFixed(1)}`;

// ---- paper things ------------------------------------------------------------------------
// Pleated paper in three rings. Half of one hangs from its straight side at (x, y); a whole one is a rosette.
export function fan(s, x, y, r, c, { from = 0, to = Math.PI, n = 10, ink = .9 } = {}) {
  const P = round(x, y), step = (to - from) / n, whole = to - from > 6.2;
  const edge = q => { let d = `M${P(from, q)}`; for (let i = 0; i < n; i++) d += `Q${P(from + (i + .5) * step, q * 1.1)} ${P(from + (i + 1) * step, q)}`; return whole ? d + 'Z' : `${d}L${x} ${y}Z`; };
  [[1, c[0]], [.71, c[1]], [.42, c[2]]].forEach(([q, k], i) => s.shape(edge(r * q), k, { ink: i ? .42 : ink }));
  let dark = '', fold = ''; for (let i = 0; i < n; i++) { if (i % 2) dark += `M${x} ${y}L${P(from + i * step, r)}L${P(from + (i + 1) * step, r)}Z`; if (i || whole) fold += `M${P(from + i * step, r * .2)}L${P(from + i * step, r * .97)}`; }
  s.flat(dark, SHADE + '2a'); s.line(fold, .26, '#54405e');
}
// One pennant between two points of a string.
const pennant = (s, a, b, e, g, h, c, ink = .65) => { const X = (a + e) / 2 - (g - b) * .3, Y = (b + g) / 2 + h; s.shape(`M${a} ${b}L${e} ${g}Q${(e * 2 + X) / 3 - 1} ${(g + Y) / 2} ${X} ${Y}Q${(a * 2 + X) / 3 + 1} ${(b + Y) / 2} ${a} ${b}Z`, c, { ink }); };
// A whole string of them, sagging between the points.
export function pennants(s, points, c, { w = 26, h = 32, gap = 7, sag = 18, rope = '#6b4a35', ink = .65 } = {}) {
  let k = 0, d = ''; for (let i = 0; i < points.length - 1; i++) {
    const [x0, y0] = points[i], [x1, y1] = points[i + 1], l = Math.hypot(x1 - x0, y1 - y0), n = Math.max(1, Math.round((l - gap) / (w + gap))), at = t => [x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)], q = w / 2 / l;
    for (let j = 0; j < n; j++, k++) { const t = (j + .5) / n; pennant(s, ...at(t - q), ...at(t + q), h, c[k % c.length], ink); } d += `M${x0} ${y0}Q${(x0 + x1) / 2} ${(y0 + y1) / 2 + sag * 2} ${x1} ${y1}`;
  }
  s.line(d, ink * .95, rope);
}
// A windmill of paper on a stick `stick` long.
export function windmill(s, x, y, r, c, { turn = 0, stick = 0, lean = 0 } = {}) {
  if (stick) s.tube(`M${x} ${y}L${x + lean} ${y + stick}`, Math.max(3, r * .14), '#e0b074', { ink: .5 });
  const P = round(x, y); let fold = ''; for (let i = 0; i < 6; i++) { const a = turn + i * Math.PI / 3; s.shape(`M${x} ${y}L${P(a, r)}Q${P(a + .62, r * 1.02)} ${P(a + .98, r * .6)}Z`, c[i % 3], { ink: .6 }); fold += `M${x} ${y}L${P(a + .98, r * .6)}L${P(a + .3, r * .62)}Z`; }
  s.flat(fold, SHADE + '38'); s.shape(circle(x, y, Math.max(2.6, r * .13)), GOLD, { ink: .5 });
}
// Fireworks for people who cannot wait: brush strokes and dots on the inside of the glass.
function painted(s, x, y, r, a, b, n = 12) {
  const P = round(x, y); let long = '', short = '', dots = ''; for (let i = 0; i < n; i++) { const t = (i + .3) / n * 6.283, q = t + Math.PI / n; long += `M${P(t, r * .3)}L${P(t, r * .82)}`; dots += `M${P(t, r)}l.1 0`; short += `M${P(q, r * .26)}L${P(q, r * .54)}M${P(q, r * .7)}l.1 0`; }
  s.line(long, .9, a); s.line(dots, 1.5, a); s.line(short, .8, b); s.flat(twinkle(x, y, r * .2), WHITE);
  return [...Array(n / 2)].map((_, i) => { const t = (i * 2 + .3) / n * 6.283; return [x + Math.cos(t) * r, y + Math.sin(t) * r, a, r / 40]; });
}
// A sparkler from its handle to its tip; a burning one, r wide, gives light.
function sparkler(s, x0, y0, x1, y1, r = 0) {
  s.pen([[x0, y0], [x1, y1]], .5, r ? .5 : 1.3, '#6d6a78'); if (!r) return []; const P = round(x1, y1); let d = ''; for (let i = 0; i < 12; i++) { const a = i / 12 * 6.283 + x1; d += i % 2 ? `M${P(a, r * 1.45)}l.1 0` : `M${P(a, r * .9)}L${P(a, r * 1.5)}`; }
  s.line(d, .75, '#ef7f22'); s.shape(star(x1, y1, r, .5, 10), '#ffd235', { ink: .5, inkColor: '#d9641c' }); s.flat(star(x1, y1, r * .6, .5, 10), '#fffbe6'); return [[x1, y1, '#ffe08a', r / 6]];
}
// Five in a bucket of sand, three of them burning.
export function sparklers(s, x, y, k, c) {
  const lamps = []; s.at(x, y, k, 0, 1, () => {
    for (const [a, X, Y, r] of [[-14, -46, -84, 0], [12, 44, -88, 0], [-9, -31, -122, 17], [9, 31, -134, 19], [-1, -5, -166, 16]]) lamps.push(...sparkler(s, a, -44, X, Y, r));
    s.line('M-32 -46C-42 -14 42 -14 32 -46', .7, '#59627a'); s.shape('M-32 -50L32 -50L24 -3Q0 6 -24 -3Z', TIN); s.flat('M17 -50L32 -50L24 -3L12 1Z', '#94a3bd'); s.mark('M-25 -38L-20 -12', WHITE, 1); s.shape('M-32 -50C-32 -59 32 -59 32 -50C32 -41 -32 -41 -32 -50Z', '#efdcae', { ink: .9 }); if (k < .6) s.shape(star(0, -26, 15), strong(c), { ink: .7 }); else fan(s, 0, -37, 21, c, { n: 8, ink: .6 });
  }); return lamps.map(([a, b, q, z]) => [x + a * k, y + b * k, q, z * k]);
}

// ---- the picnic ------------------------------------------------------------------------------
function melon(s, x, y, r, turn = 0) { s.at(x, y, 1, turn, 1, () => { s.shape(`M${-r} 0A${r} ${r} 0 0 0 ${r} 0Z`, '#3c8f63', { ink: .7 }); s.flat(`M${-r * .88} 0A${r * .88} ${r * .88} 0 0 0 ${r * .88} 0Z`, '#e4f2c4'); s.flat(`M${-r * .78} 0A${r * .78} ${r * .78} 0 0 0 ${r * .78} 0Z`, '#f0605f'); let d = ''; for (const [a, b] of [[-.45, .2], [0, .24], [.45, .2], [-.24, .48], [.24, .48]]) d += `M${a * r} ${b * r}l${a * 3} ${r * .1}`; s.line(d, .55, '#4a2028'); }); }
// Whoever keeps a picnic has ants, even out here.
const ant = (s, x, y, flip = 1, k = 1) => s.at(x, y, k, 0, flip, () => { s.line('M-4 0l-3 5M0 0l0 5.5M4 0l3 5M7 -4l4 -4M7 -4l5 -1', .26); s.shape(circle(-6, -2.4, 3.4) + circle(0, -2, 2.2) + circle(6, -3, 2.6), INK, { ink: .2 }); });
function basket(s, x, y, w, h, c) {
  const a = w / 2, k = strong(c); s.shape(`M${x - a} ${y - h}L${x + a} ${y - h}L${x + a * .86} ${y - 4}Q${x} ${y + 3} ${x - a * .86} ${y - 4}Z`, '#d9a05c'); let d = ''; for (let i = 1; i < 4; i++) { d += `M${x - a * .94} ${y - h + i * h / 4}`; for (let j = 0; j < 6; j++) d += `q${w * .078} ${j % 2 ? 5 : -5} ${w * .156} 0`; } s.line(d, .42, '#8a5a3a');
  let e = `M${x - a - 3} ${y - h - 5}L${x + a + 3} ${y - h - 5}L${x + a + 2} ${y - h + 7}`, q = ''; for (let i = 0; i < 6; i++) { e += `L${x + a - (i + .5) * w / 6} ${y - h + 15}L${x + a - (i + 1) * w / 6} ${y - h + 7}`; q += box(x - a + 3 + i * w / 6, y - h - 4, w / 12, 11, 0); } s.shape(e + 'Z', WHITE, { ink: .7 }); s.flat(q, k);
}
// Chequered cloth, darker where the stripes cross.
function chequer(s, d, x, y, w, h, k, step = 26) { let a = '', b = ''; for (let q = x + step / 4; q < x + w; q += step) a += `M${q} ${y}h${step / 2}v${h}h${-step / 2}Z`; for (let q = y + step / 4; q < y + h; q += step) b += `M${x} ${q}h${w}v${step / 2}h${-w}Z`; s.shape(d, WHITE, { ink: .8 }); s.clip(d, () => { s.flat(a, k + '88'); s.flat(b, k + '88'); }); s.shape(d, null, { ink: .8, cover: false }); }

export const fireworks = {
  lounge(s, w, h, o) {
    const F = f(h), c = flag(o), g = c.map(bright), lamps = [];
    for (const [x, y, r, a, b] of [[.375, 118, 50, 0, 1], [.5, 92, 38, 2, 0], [.768, 130, 36, 1, 2], [.268, 152, 23, 2, 1], [.585, 150, 20, 1, 0]]) lamps.push(...painted(s, w * x, y, r, g[a], g[b], r > 30 ? 12 : 8));
    // a pennant between every two of the lounge's own lamps, on the same string
    const gap = (w - 40) / 19, at = x => { const k = ((x - 20) / (w - 40) * 4) % 1; return 12 + 68 * k * (1 - k); }; for (let i = 3; i < 15; i++) { const x = 20 + (i + 1) * gap; pennant(s, x - 17, at(x - 17), x + 17, at(x + 17), 37, c[i % 3]); }
    for (const x of [92, w - 92]) { fan(s, x, 15, 80, c); s.shape(box(x - 88, 7, 176, 12, 4), GOLD, { ink: .8 }); }
    for (const [x, y, r, a, q] of [[36, 176, 24, .2, 6], [98, 156, 29, .7, -14]]) windmill(s, x, y, r, c, { turn: a, stick: F - 20 - y, lean: q });
    for (const [x, k, a] of [[w * .285, 0, -.1], [w * .718, 2, .12]]) s.at(x, F - 58, 1, a, 1, () => { s.shape('M-26 -22Q0 -28 26 -22Q31 0 26 22Q0 27 -26 22Q-31 0 -26 -22Z', c[k], { ink: .8 }); s.flat(star(0, 0, 14), lum(c[k]) > .8 ? strong(c) : WHITE); });
    lamps.push(...sparklers(s, w - 60, F + 53, 1.2, c)); return { lamps, taken: [[w - 124, w]] };
  },
  galley(s, w, h, o) {
    const F = f(h), c = flag(o), k = strong(c); pennants(s, [[6, 4], [120, 8], [230, 8], [340, 8], [w - 6, 4]], c, { w: 19, h: 21, gap: 6, sag: 7, ink: .55 });
    // a cloth for the counter; what there is to eat waits in the basket on the fridge
    let d = `M15 ${F - 91}L367 ${F - 91}L367 ${F - 46}`; for (let i = 0; i < 11; i++) d += 'q-16 13 -32 0'; chequer(s, d + 'Z', 14, F - 92, 354, 62, k, 32);
    s.shape(`M116 ${F - 128}L140 ${F - 128}L138 ${F - 88}L118 ${F - 88}Z`, '#fff3b0', { ink: .7 }); s.flat(`M118 ${F - 116}L138 ${F - 116}L137 ${F - 90}L119 ${F - 90}Z`, '#ffe14f'); s.line(`M140 ${F - 120}c13 0 11 20 -1 20`, .7); s.shape(circle(128, F - 128, 8), '#fff9d8', { ink: .5 }); s.line(`M130 ${F - 126}l8 -22`, 1, k); melon(s, 297, F - 107, 16); const lamps = sparklers(s, 180, F - 147, .42, c);
    const x = w - 70; s.at(x - 14, 84, 1, -.5, 1, () => { s.shape(box(-9, -50, 18, 62, 9), '#e0a050', { ink: .75 }); s.line('M-6 -34l11 -6M-6 -20l11 -6', .5, '#a86a2c'); }); windmill(s, x + 20, 42, 23, c, { turn: .3, stick: 54, lean: -4 }); melon(s, x + 7, 78, 23, -2.9); basket(s, x, 127, 82, 42, c);
    // they have found it, and they are taking their share home along the wall
    for (const [X, Y] of [[376, 137], [341, 139], [323, 138], [284, 139], [250, 137], [212, 139]]) ant(s, X, Y, -1, 1.25); melon(s, 332, 118, 14); s.shape(circle(284, 125, 8.5), '#d98a3a', { ink: .5 }); s.flat(circle(281, 122, 1.9) + circle(287, 127, 1.9) + circle(280, 129, 1.5), '#6b3a1c'); s.line('M212 135l0 -19', .5); s.shape('M212 115l17 6l-17 6Z', k, { ink: .5 });
    return { lamps };
  },
  garden(s, w, h, o) {
    const c = o.night ? outside(flag(o)) : flag(o), m = w * .5, lamps = [], poles = [[-536, 116], [-246, 88], [0, 56], [240, 88], [536, 116]];
    for (const [x, y] of poles) { const X = m + x, foot = x ? h - 26 : h - 176; let d = ''; for (let q = y + 14; q < foot - 6; q += 15) d += `M${X - 2.6} ${q + 5}l5.2 -7`; s.tube(`M${X} ${foot}L${X} ${y}`, 7, WHITE, { ink: .7, cap: 'butt' }); s.mark(d, strong(c), 1.1); } pennants(s, poles.map(([x, y]) => [m + x, y + 8]), c, { w: 27, h: 34, gap: 9, sag: 16 }); poles.forEach(([x, y], i) => windmill(s, m + x, y - 4, 25, c, { turn: i * .4 }));
    const x = m + 62, y = h - 30; chequer(s, `M${x + 24} ${y}L${x + 158} ${y}L${x + 182} ${h - 7}L${x} ${h - 7}Z`, x, y - 4, 190, 40, strong(c), 24); basket(s, x + 92, h - 14, 54, 28, c); melon(s, x + 40, h - 31, 17);
    duck(s, m - 338, h - 15, 1.1, () => { s.shape('M-7 -46L16 -72L39 -46Z', c[1], { ink: .8 }); s.flat('M-7 -46L5 -60L11 -46ZM39 -46L27 -60L21 -46Z', c[0]); s.shape('M-9 -47Q16 -40 41 -47L39 -54Q16 -47 -7 -54Z', c[2], { ink: .7 }); });
    lamps.push(...sparklers(s, m - 82, h - 10, .92, c)); return { lamps, taken: [[m - 150, m - 90]] };
  },
  // The railing upstairs is the balcony of the ship.
  library(s, w, h, o) { const y = h * .47 + 15, c = flag(o); for (let i = 0; i < 7; i++) fan(s, w * (i + .5) / 7, y, 27, c, { n: 7, ink: .75 }); return {}; },
  bridge(s, w, h, o) { const c = flag(o), F = f(h); pennants(s, [[14, 14], [w * .33, 34], [w * .64, 46], [w - 14, 40]], c, { w: 22, h: 25, sag: 7, ink: .6 }); fan(s, w * .4, F - 74, 27, c, { to: 6.283, n: 14, ink: .8 }); s.shape(star(w * .4, F - 74, 9), GOLD, { ink: .5 }); windmill(s, w * .62, F - 146, 24, c, { turn: .5, stick: 60, lean: -5 }); return {}; },
  // This is where they come from. The string on the bench still wants one pennant.
  workshop(s, w, h, o) {
    const c = flag(o), y = f(h) - 88; pennants(s, [[58, y + 13], [176, y + 13], [294, y + 13]], c, { w: 24, h: 29, sag: 9, ink: .6 }); s.line(`M294 ${y + 13}Q340 ${y + 24} 352 ${y - 3}`, .6, '#6b4a35');
    for (const [x, a, k] of [[168, -.16, 1], [176, .02, 2], [186, .2, 0]]) s.at(x, y - 4, 1, a, 1, () => s.shape(box(-24, -4, 48, 6, 1), c[k], { ink: .5 }));
    s.at(248, y - 3, 1, -.12, 1, () => { s.shape('M-4 -2L30 -9L31 -6L-3 3Z', '#c3cbd8', { ink: .45 }); s.shape('M-4 2L30 -1L31 -4L-3 -3Z', '#dfe5ee', { ink: .45 }); s.line(circle(-11, 0, 6) + circle(-9, -9, 5.4), .8, strong(c)); });
    windmill(s, 312, y - 62, 21, c, { turn: .2, stick: 38, lean: 3 }); windmill(s, 342, y - 47, 16, c, { turn: .8, stick: 26, lean: -4 }); s.shape(`M308 ${y - 30}L346 ${y - 30}L342 ${y - 1}L312 ${y - 1}Z`, '#d3ecfa', { ink: .7 }); s.mark(`M315 ${y - 24}l2 15`, WHITE, .8); return {};
  },
  radio(s, w, h, o) { pennants(s, [[6, 5], [w * .5, 9], [w - 6, 5]], flag(o), { w: 19, h: 20, gap: 6, sag: 6, ink: .6 }); return {}; },
  // First prize for the ship herself, and pennants from rib to rib along her belly.
  hull(s, P, o) {
    const c = outside(flag(o)), w = P.width, x = w + 236, y = 142, step = w / P.segments, at = [[190, 1530], ...Array.from({ length: P.segments }, (_, i) => [(i + 1) * step, 1494]), [w + 176, 1486]];          // from her keel to her nose
    pennants(s, at, c, { w: 58, h: 74, gap: 15, sag: 17, ink: 1.1 });
    for (const q of [-1, 1]) s.shape(`M${x + q * 8} ${y + 40}L${x + q * 74} ${y + 176}L${x + q * 40} ${y + 164}L${x + q * 18} ${y + 192}L${x - q * 22} ${y + 60}Z`, c[q < 0 ? 0 : 2], { ink: 1.1 });
    fan(s, x, y, 104, c, { to: 6.283, n: 20, ink: 1.2 }); s.shape(star(x, y, 50, .46), GOLD, { ink: 1.1 }); return {};
  },
};
