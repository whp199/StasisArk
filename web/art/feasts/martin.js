// Saint Martin: home-made lanterns on sticks, a red cloak cut in two, and geese wherever one looks.

import { WHITE, box, circle, star, mix, write } from '../sketch.js';
import { FLOOR } from '../parts.js';

const INK_ = '#1b1a22', RED = '#cf3a43', GOLD = '#ffc93c', AMBER = '#ff9433', STICK = '#a8703c', FIRE = '255,185,90', ORANGE = '#ff8a2a', BISCUIT = '#dc9c50';

// ---- a goose --------------------------------------------------------------------------------
// Looks to the left; her feet are at (0,0), she is about 100 wide and 86 high.
const GOOSE = 'M-20 -21C-32 -33 -30 -50 -36 -65C-40 -78 -28 -87 -19 -80C-11 -74 -16 -60 -11 -47C4 -51 28 -51 45 -62C50 -38 36 -14 8 -13C-6 -12 -14 -15 -20 -21Z', WING = 'M1 -41C13 -47 29 -44 37 -50C35 -33 20 -23 7 -25C-4 -27 -7 -37 1 -41Z', BEAK = 'M-34 -78L-53 -70L-33 -67Z';
function goose(s, x, y, k = 1, { c = '#fffaf0', wing = '#e3e0ea', beak = ORANGE, flip = 1, ink = .85, feet = true, a = 0, eye = INK_ } = {}) {
  s.at(x, y, k, a, flip, () => { if (feet) { s.line('M2 -14L0 -3M16 -15L17 -3', ink * 1.1, beak); s.shape('M-11 0L3 0L1 -6ZM6 0L20 0L18 -6Z', beak, { ink: ink * .6 }); } s.shape(BEAK, beak, { ink: ink * .8 }); s.shape(GOOSE, c, { ink }); if (wing) s.shape(WING, wing, { ink: ink * .7 }); s.flat(circle(-27, -76, 2.7), eye); });
}

// ---- lanterns ---------------------------------------------------------------------------------
// Coloured paper with a light inside. (x, y) is the middle, R half the height; `glow` says how far the light reaches.
const smile = (s, x, y, k = 1) => { s.flat(circle(x - 7 * k, y - 3 * k, 2.4 * k) + circle(x + 7 * k, y - 3 * k, 2.4 * k), INK_); s.line(`M${x - 5 * k} ${y + 4 * k}Q${x} ${y + 9.5 * k} ${x + 5 * k} ${y + 4 * k}`, .6 * k); s.flat(circle(x - 12.5 * k, y + 3.5 * k, 3 * k) + circle(x + 12.5 * k, y + 3.5 * k, 3 * k), '#ff9a7a'); };
const KINDS = {
  sun(s) { s.shape(star(0, 0, 41, .68, 12), AMBER, { ink: .8 }); s.shape(circle(0, 0, 25), '#ffdc55', { ink: .7 }); smile(s, 0, 0, 1.2); },
  moon(s) { s.shape('M14 -39C-24 -42 -41 -17 -39 4C-37 28 -15 42 14 37C-5 25 -13 13 -13 0C-13 -15 -4 -29 14 -39Z', '#ffe680', { ink: .8 }); s.line('M-31 -5Q-27 -9 -23 -5M-26 13Q-20 15 -17 9', .6); s.flat(circle(-31, 7, 3.4), '#ff9a7a'); s.line('M14 -38L14 -13', .4); s.shape(star(14, -2, 12, .5), AMBER, { ink: .6 }); },
  star(s) { const p = i => { const a = i / 10 * 6.283 - 1.571, q = i % 2 ? 19 : 42; return `${(Math.cos(a) * q).toFixed(1)} ${(Math.sin(a) * q).toFixed(1)}`; }; let lit = '', dim = ''; for (let i = 0; i < 10; i += 2) { lit += `M0 0L${p(i)}L${p(i + 1)}Z`; dim += `M0 0L${p(i + 9)}L${p(i)}Z`; } s.shape(dim, '#ffa63a', { ink: .34 }); s.shape(lit, '#ffd95a', { ink: .34 }); s.shape(circle(0, 0, 6), '#fff6cc', { ink: 0 }); s.shape(star(0, 0, 42, .452), null, { ink: .85, cover: false }); },
  ball(s, c = RED, c2 = GOLD, face = false) { const d = 'M-22 -31Q-42 -18 -42 0Q-42 18 -22 31L22 31Q42 18 42 0Q42 -18 22 -31Z'; s.shape(d, c, { ink: 0 }); s.clip(d, () => { for (const [a, b] of [[-36, -20], [-8, 8], [20, 36]]) s.flat(`M${a * .55} -32Q${a * 1.2} 0 ${a * .55} 32L${b * .55} 32Q${b * 1.2} 0 ${b * .55} -32Z`, c2); }); s.line('M-12 -31Q-22 0 -12 31M12 -31Q22 0 12 31M0 -31L0 31', .34, mix(c, INK_, .35)); s.shape(d, null, { ink: .85, cover: false }); s.shape(box(-15, -38, 30, 8, 2) + box(-15, 30, 30, 8, 2), '#33303a', { ink: .5 }); if (face) { s.shape(circle(0, 0, 21), '#fff0b8', { ink: .55 }); smile(s, 0, 0, 1.15); } },
  goose(s) { s.at(2, 43, 1.02, 0, 1, () => { s.shape(BEAK, ORANGE, { ink: .7 }); s.shape(GOOSE, '#fff3c0', { ink: .9 }); s.shape(WING, '#ffd768', { ink: .7 }); s.line('M-31 -58L-13 -58M-28 -40L-12 -38M-20 -21L2 -34M20 -24L30 -16M8 -25L8 -13', .5); s.flat(circle(-27, -76, 3), INK_); s.shape('M-8 -13L2 -13L-2 -3L-12 -3ZM12 -13L21 -15L20 -4L10 -4Z', ORANGE, { ink: .55 }); }); },
};
function lantern(s, kind, x, y, R, flames, glow = 0, { flip = 1, a = 0, args = [] } = {}) { s.at(x, y, R / 40, a, flip, () => KINDS[kind](s, ...args)); if (glow) flames.push([x, y, glow, FIRE]); }
// The stick it hangs from: from (x0, y0) up to (x1, y1), and a bit of wire down to the lantern.
const pole = (s, x0, y0, x1, y1, drop, w = 5, ink = .65) => { s.tube(`M${x0} ${y0}Q${(x0 + x1) / 2 + (x1 - x0) * .12} ${(y0 + y1) / 2 - 6} ${x1} ${y1}`, w, STICK, { ink }); s.line(`M${x1} ${y1}L${x1} ${y1 + drop}`, ink * .8); };
// Jam jars with leaves stuck to them.
function jar(s, x, y, c, flames, glow) { s.shape(`M${x - 11} ${y}Q${x - 14} ${y - 3} ${x - 14} ${y - 22}Q${x - 13} ${y - 29} ${x - 9} ${y - 31}L${x + 9} ${y - 31}Q${x + 13} ${y - 29} ${x + 14} ${y - 22}Q${x + 14} ${y - 3} ${x + 11} ${y}Z`, '#ffe6a8', { ink: .7 }); s.shape(box(x - 11, y - 35, 22, 5, 2), '#c9ccd8', { ink: .5 }); s.shape(star(x, y - 14, 10, .5, 6), c, { ink: .4 }); flames.push([x, y - 15, glow, FIRE]); }

// ---- the soldier's things ---------------------------------------------------------------------------
// The helmet is a saucepan and the plume on it a scrubbing brush. (0,0) is the middle of its rim.
function helmet(s, x, y, k = 1, a = 0) {
  s.at(x, y, k, a, 1, () => { let d = 'M-21 -38'; for (let i = 0; i <= 14; i++) d += `L${-21 + i * 3} ${i % 2 ? -57 : -50}`; s.shape(d + 'L21 -38Z', RED, { ink: .7 }); s.shape(box(-23, -41, 46, 8, 3), '#d9a55c', { ink: .7 }); s.tube('M20 -8L46 -11', 6, '#4a4a5c', { ink: .6 }); s.shape('M-22 0L-22 -26Q-22 -33 -14 -33L14 -33Q22 -33 22 -26L22 0Z', '#c3cad8', { ink: .85 }); s.shape(box(-25, -4, 50, 7, 3), '#e4e8f0', { ink: .7 }); s.mark('M-15 -9L-15 -26', WHITE, 1.1); s.line('M-9 -34L-9 -4M9 -34L9 -4', .45, '#8a5a3a'); });
}
// Half a cloak, (0,0) is where the cut begins at the collar. `q` is 1 for the half on the left, -1 for the one on the right.
function half(s, x, y, q, k = 1) {
  s.at(x, y, k, 0, q, () => {
    const d = 'M0 0L-20 2Q-24 10 -42 18Q-62 28 -64 50L-74 122Q-38 142 0 140Z'; s.shape(d, RED, { ink: .95 }); s.clip(d, () => { s.flat('M0 -4L-13 0L-7 144L4 144Z', '#f0c9a8'); s.flat('M-64 40Q-50 60 -52 136L-84 132Z', mix(RED, '#5a1420', .25)); s.mark('M-24 20Q-32 70 -30 128M-46 30Q-56 80 -54 122', mix(RED, '#5a1420', .35), .8); s.mark('M-76 114Q-38 134 2 132', GOLD, 1.9); }); s.shape(d, null, { ink: .95, cover: false });
    s.shape('M2 -3L-24 0Q-28 8 -24 15L2 11Z', GOLD, { ink: .7 }); if (q > 0) s.shape(circle(-5, 7, 7), '#5aa6e8', { ink: .6 }); s.line('M-12 -2Q-14 -14 -11 -16', .7, '#8a5a3a'); s.shape(circle(-11, -17, 3.6), '#c9ccd8', { ink: .6 });
  });
}

export const martin = {
  lounge(s, w, h) {
    const f = h - FLOOR, flames = [];
    // the two halves of the cloak, and one of them is spoken for
    half(s, 90, 66, 1, .76); half(s, 106, 66, -1, .76); s.at(133, 120, .95, .08, 1, () => { s.shape(box(-23, -13, 46, 29, 2), '#fff3d0', { ink: .65 }); write(s, 'for', 0, -5, 9, '#2a2733', .54); write(s, 'you', 0, 7.6, 9, '#2a2733', .54); s.shape(circle(0, -14, 3), '#5aa6e8', { ink: .45 }); });
    // The lanterns stand behind the sofa until it is dark. The round one hangs exactly before the planet.
    for (const [kind, x, y, R, lean, opt, foot = 93] of [['sun', 276, 103, 43, 40, {}], ['moon', 392, 100, 40, -30, {}], ['star', 512, 104, 48, 34, {}], ['ball', 654, 97, 47, -40, { args: ['#e2584f', '#ffb73c', true] }], ['ball', 764, 100, 31, 26, { args: ['#4f9e8a', '#bfe59a'] }, 67]]) { s.clip(box(0, 0, w, f - foot, 0), () => pole(s, x + lean, f - foot + 9, x + (kind === 'moon' ? 5 : 0), 40, y - R - 38, 5.4)); lantern(s, kind, x, y, R, flames, R * 1.75, opt); }
    pole(s, 906, f - 86, 922, 44, 14, 5.4); lantern(s, 'goose', 916, 112, 58, flames, 96); [[306, '#e8702a'], [512, '#c8343c'], [716, '#e8a02a']].forEach(([x, c]) => jar(s, x, f - 125, c, flames, 36));
    helmet(s, 147, f - 98, .72, -.03); return { flames };
  },
  galley(s, w, h, o) {
    const f = h - FLOOR, y = f - 196, flames = [];
    // geese straight from the oven
    s.shape(box(384, y - 6, 106, 7, 3), '#b97b45', { ink: .8 }); for (const [x, k, a] of [[463, .66, .03], [413, .74, -.03]]) { goose(s, x, y - 4, k, { c: BISCUIT, wing: null, beak: BISCUIT, feet: false, a, ink: 1, eye: '#4a2a1a' }); s.at(x, y - 4, k, a, 1, () => { s.shape('M-8 -13L6 -13L4 0L-10 0ZM12 -14L22 -17L22 0L10 0Z', BISCUIT, { ink: .8 }); s.mark('M-29 -62Q-26 -40 -16 -28M4 -39Q18 -44 34 -47Q30 -32 16 -29M-6 -20Q10 -16 26 -25', WHITE, 1); s.flat(circle(11, -36, 2) + circle(19, -38, 2), WHITE); }); }
    // whatever there is today is cut down the middle
    s.at(212, f - 146, 1, 0, 1, () => { s.shape(box(-62, -6, 124, 8, 3), '#d9a55c', { ink: .75 }); for (const q of [-1, 1]) s.at(q * 6, -6, 1, 0, -q, () => { s.shape('M0 0L0 -36C-24 -39 -50 -26 -50 -7Q-50 0 -44 0Z', '#c47a34', { ink: .85 }); s.shape('M0 0L0 -36L-10 -36Q-15 -18 -10 0Z', '#ffe9b8', { ink: .55 }); s.mark('M-20 -30L-26 -18M-32 -26L-38 -15', '#ffdca0', 1); }); s.line('M44 -30L47 -60', .7, '#8a5a3a'); s.at(56, -60, 1, .04, 1, () => { s.shape(box(-49, -8.5, 98, 17, 2), '#fff3d0', { ink: .65 }); write(s, 'half is yours', 0, .3, 7.4, '#a8323c', .46); }); });
    // a lantern on the coffee machine, or a smaller one beside it if a birthday cake stands there
    const [X, Y, R] = o.looks?.some(k => k === 'birthday' || k === 'ark') ? [131, f - 106, 15] : [77, f - 172, 22], q = R / 22; lantern(s, 'ball', X, Y, R, flames, 46 * q, { args: ['#e2584f', '#ffb73c'] }); s.line(`M${X} ${Y - R}Q${X - 9 * q} ${Y - 34 * q} ${X} ${Y - 36 * q}Q${X + 9 * q} ${Y - 34 * q} ${X} ${Y - R}`, .5);
    return { flames };
  },
  garden(s, w, h, o) {
    const c = w / 2, y = h - 8, glow = o.night ? 125 : 30, flames = [];
    // Sticks in the ground, a little higher than a head, so that everybody who comes walks under a light.
    const all = [['star', -648, 150, 31, {}], ['ball', -548, 134, 29, { args: ['#5f8fe0', '#bfe0ff'] }], ['moon', -446, 120, 33, {}], ['ball', -346, 108, 30, { args: ['#4f9e8a', '#bfe59a'] }], ['sun', -257, 114, 34, {}], ['star', -166, 88, 35, {}], ['ball', -64, 96, 34, { args: ['#e2584f', '#ffb73c', true] }], ['moon', 66, 82, 34, {}], ['ball', 170, 98, 31, { args: ['#8f6ad0', '#f0b8e0'] }], ['sun', 262, 90, 34, {}], ['goose', 376, 116, 46, {}]];
    all.forEach(([kind, dx, b, R, opt], i) => { const x = c + dx, q = i % 2 ? 1 : -1; pole(s, x + q * 20, y, x + (kind === 'moon' ? 3 : 0), b - R - 10, 10, 6.4, .5); lantern(s, kind, x, b, R, flames, glow, opt); });
    // The geese want to come along, and the smallest one carries the light.
    const X = 1494; goose(s, X, y, 1.02); goose(s, X + 92, y, .62, { c: '#ffe27a', wing: '#f6c944' }); goose(s, X + 154, y, .56, { c: '#ffe27a', wing: '#f6c944', a: -.05 }); goose(s, X + 212, y, .5, { c: '#ffe27a', wing: '#f6c944' });
    const u = X + 282; s.tube(`M${u - 21} ${y - 29}L${u - 44} ${y - 58}`, 3, STICK, { ink: .5 }); s.line(`M${u - 44} ${y - 58}l0 7`, .5); lantern(s, 'ball', u - 44, y - 38, 12.5, flames, glow * .6, { args: ['#e2584f', '#ffd65c'] }); goose(s, u, y, .42, { c: '#ffe27a', wing: '#f6c944' });
    return { flames, taken: [[1440, 1850]] };
  },
  // The lantern in the library has got a face for tonight, and the blanket has been shared.
  library(s, w, h) {
    const f = h - FLOOR, flames = [[312, f - 20, 84, FIRE]]; smile(s, 312, f - 19, 1.15); s.shape(`M196 ${f - 62}Q196 ${f - 104} 237 ${f - 106}L238 ${f - 24}Q226 ${f - 20} 217 ${f - 25}Q206 ${f - 20} 194 ${f - 27}Z`, RED, { ink: .85 }); s.mark(`M197 ${f - 76}Q216 ${f - 82} 237 ${f - 82}M196 ${f - 50}Q216 ${f - 54} 237 ${f - 54}M208 ${f - 92}L206 ${f - 26}M224 ${f - 102}L223 ${f - 26}`, GOLD, .8); lantern(s, 'star', 196, 118, 40, flames, 74); s.line('M196 78L196 48', .6, '#fff3d0'); return { flames };
  },
  bridge(s, w, h) {
    const f = h - FLOOR, flames = []; for (const [kind, x, y, R, t, opt] of [['moon', 92, 116, 32, 46, {}], ['sun', 236, 112, 34, 52, {}]]) { s.line(`M${x + (kind === 'moon' ? 6 : 0)} ${t}L${x + (kind === 'moon' ? 6 : 0)} ${y - R + 1}`, .6, '#fff3d0'); lantern(s, kind, x, y, R, flames, 62, opt); } helmet(s, w * .4 + 1, f - 96, 1.12, .02); return { flames };
  },
  // Paper, paste and a stick: the last ones are nearly done. The robot has his already.
  workshop(s, w, h, o) {
    const f = h - FLOOR, y = f - 89, flames = []; [['#5aa6e8', 0], ['#ffd65c', 1], ['#e2584f', 2]].forEach(([c, i]) => s.shape(box(58 + i * 5, y - 5 - i * 4, 62, 5, 1), c, { ink: .55 })); s.shape(box(140, y - 22, 20, 22, 3), '#f2efe6', { ink: .7 }); s.shape(box(141, y - 14, 18, 8, 0), '#ffb73c', { ink: .4 }); s.tube(`M148 ${y - 22}L143 ${y - 42}`, 3.4, STICK, { ink: .5 });
    lantern(s, 'ball', 206, y - 27, 28, flames, 56, { args: ['#ffb73c', '#ffe27a', true] }); s.shape(star(276, y - 16, 17, .5), null, { ink: .7, inkColor: '#8a5a3a', cover: false }); s.line(`M276 ${y - 33}L276 ${y - 16}L292 ${y - 21}M276 ${y - 16}L286 ${y - 2}M276 ${y - 16}L266 ${y - 2}M276 ${y - 16}L260 ${y - 21}`, .5, '#8a5a3a');
    // The robot carries one, too, and changes hands on the ark's birthday, when a flag stands at its right.
    const c = w - 118, q = o.looks?.includes('ark') ? -1 : 1, x = a => c + q * (a - 386); s.tube(`M${x(408)} ${y - 22}Q${x(420)} ${y - 60} ${x(436)} ${y - 78}`, 4, STICK, { ink: .6 }); s.line(`M${x(436)} ${y - 78}l0 10`, .5); lantern(s, 'moon', x(434), y - 48, 19, flames, 48); return { flames };
  },
  radio(s, w, h) { const flames = []; s.line('M181 0L181 46', .7, '#fff3d0'); lantern(s, 'star', 181, 78, 32, flames, 66); return { flames }; },
  // The Ark walks along, with four of them.
  hull(s, P) {
    const G = P.by.garden, c = G.x + G.w / 2, lamps = [], at = q => G.y + 16 + q * q / 3336; for (const [kind, q, R, opt] of [['star', -500, 92, {}], ['moon', -170, 96, {}], ['sun', 160, 98, {}], ['goose', 490, 112, { flip: -1 }]]) { const x = c + q, y = at(q) - 174 - R * .2, tip = y - R - 24; s.tube(`M${x - 74} ${at(q - 74) + 4}Q${x - 58} ${tip + 60} ${x + (kind === 'moon' ? 14 : 0)} ${tip}`, 15, STICK, { ink: 1.2 }); s.line(`M${x + (kind === 'moon' ? 14 : 0)} ${tip}l0 24`, 1.4); lantern(s, kind, x, y, R, [], 0, opt); lamps.push([x + (kind === 'moon' ? -40 : 0), y, '#ffc15a', 15]); }
    return { lamps };
  },
};
