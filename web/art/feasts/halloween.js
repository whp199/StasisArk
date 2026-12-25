// Halloween: pumpkins with the faces people cut into them, paper bats on threads, and
// ghosts that are plainly bedsheets. Spooky the way five-year-olds like it.

import { WHITE, box, circle, dice, mix, write } from '../sketch.js';
import { FLOOR, prop } from '../parts.js';
import { drawMade, known } from '../made.js';

const ORANGE = '#ee7c33', GOLD = '#ffd65c', PAPER = '#40315f', LILAC = '#a48ae2', WOOL = '#f3ecff', VIOLET = '#8a68c8', STRAW = '#efcb6b', SLIME = '#9fd64e', DARK = '#2b2636', FIRE = '255,168,64';
const SWEETS = ['#ff7a6a', '#8fd8ff', '#ffd65c', '#a7e6b0', '#ffb3e0'], f = h => h - FLOOR;

// ---- what it is made of -----------------------------------------------------------------
// Warm light on the wall behind a candle, painted, so that a still picture has it as well.
export function shine(s, x, y, r, a = .5, c = FIRE) { const g = s.fill.createRadialGradient(x, y, r * .12, x, y, r); g.addColorStop(0, `rgba(${c},${a})`); g.addColorStop(1, `rgba(${c},0)`); s.flat(circle(x, y, r), g); }
// The lamps are turned down: dark under the ceiling, and lighter where the candles are.
function dusk(s, w, h, a = .5) { const g = s.fill.createLinearGradient(0, 0, 0, h); g.addColorStop(0, `rgba(70,24,140,${a})`); g.addColorStop(.62, `rgba(84,28,130,${a * .42})`); g.addColorStop(1, `rgba(90,30,110,${a * .3})`); s.flat(box(0, 0, w, h, 10), g); }
// A lamp like a pumpkin, for a long string.
function kin(s, x, y, r, lean) { s.at(x, y, r / 27, lean, 1, () => { s.shape('M-3 -20L-5 -32L6 -31L4 -20Z', '#5f8a45', { ink: .7 }); s.shape('M0 -21C-24 -27 -34 -12 -33 2C-32 18 -18 24 0 23C18 24 32 18 33 2C34 -12 24 -27 0 -21Z', ORANGE, { ink: .9 }); s.line('M-13 -20Q-22 2 -12 21M13 -20Q22 2 12 21', .45, '#c95d1e'); s.shape('M-18 -2L-11 -12L-5 -2ZM18 -2L11 -12L5 -2ZM-20 6Q0 12 20 6Q14 18 0 18Q-14 18 -20 6Z', '#ffe27a', { ink: .4, inkColor: '#7a2f12' }); }); }
// Somebody's pumpkin, or a plain one. Small ones keep the thick line. Gives back its candle.
export function pumpkin(s, x, y, k, m, lean = 0) { const q = Math.min(2.4, .62 / k + .4); s.at(x, y, k, lean, 1, () => { s.lineWidth *= q; drawMade(s, m, 'pumpkin'); s.lineWidth /= q; }); return [x, y - 58 * k, 175 * k, '255,120,34']; }
const cut = (...d) => ({ box: [0, 0, 200, 150], ops: d.map(d => ({ d, f: GOLD })) });
export const FACES = [cut('M52 66L74 34L90 66Z', 'M110 66L126 34L148 66Z', 'M94 82L100 70L106 82Z', 'M40 88Q100 118 160 88Q152 128 118 134L114 122L102 124L98 137Q50 130 40 88Z'), cut('M56 50A15 17 0 1 0 86 50A15 17 0 1 0 56 50Z', 'M114 50A15 17 0 1 0 144 50A15 17 0 1 0 114 50Z', 'M46 86L64 96L80 88L100 98L120 88L136 96L154 86Q148 130 100 134Q52 130 46 86Z')];

const BAT = 'M0 -11C-3 -13 -6 -19 -10 -24C-12 -18 -13 -13 -12 -8C-20 -15 -34 -21 -53 -16C-46 -10 -44 -2 -46 9C-38 2 -30 2 -24 11C-20 5 -14 5 -9 9C-6 15 -3 18 0 20C3 18 6 15 9 9C14 5 20 5 24 11C30 2 38 2 46 9C44 -2 46 -10 53 -16C34 -21 20 -15 12 -8C13 -13 12 -18 10 -24C6 -19 3 -13 0 -11Z';
export function bat(s, x, y, k = 1, lean = 0, c = PAPER, from = null) {
  if (from !== null) s.line(`M${x} ${from}L${x} ${y - 9 * k}`, .3, '#6b5a86');
  s.at(x, y, k, lean, 1, () => { s.shape(BAT, c, { ink: .8 }); s.mark('M-19 -7Q-28 -8 -38 -11M19 -7Q28 -8 38 -11', mix(c, '#ffffff', .28), .55); for (const q of [-1, 1]) { s.dab(q * 5.4, -3, 4, 4.4, WHITE); s.line(`M${q * 4.8} -2.6l0 .6`, .62, DARK); } s.line('M-4.5 6.5Q0 10.5 4.5 6.5', .42, c === PAPER ? '#fff3c0' : DARK); });
}
// A web of wool in an upper corner. `side` 1: the corner is on the left.
export function web(s, x, y, r, side = 1, c = WOOL) {
  const n = 4, P = (i, t) => { const a = i / n * 1.571, l = r * t * [1, .84, .96, .84, 1][i]; return [Math.cos(a) * l, Math.sin(a) * l]; }; let d = ''; for (let i = 0; i <= n; i++) d += `M0 0L${P(i, 1).join(' ')}`;
  for (const t of [.3, .52, .74, .95]) for (let i = 0; i < n; i++) { const [a, b] = P(i, t), [p, q] = P(i + 1, t); d += `M${a} ${b}Q${(a + p) * .41} ${(b + q) * .41} ${p} ${q}`; } s.at(x, y, 1, 0, side, () => s.line(d, .5, c));
}
// Where the wool comes from.
function spool(s, x, y0, y, c = WOOL) { s.line(`M${x} ${y0}L${x} ${y - 14}`, .5, c); s.at(x, y, 1, .12, 1, () => { s.shape(box(-10, -10, 20, 21, 3), c, { ink: .6 }); s.mark('M-9 -4l18 3M-9 1l18 3M-9 6l18 3', mix(c, '#6a4aa8', .4), .45); for (const q of [-16, 9]) s.shape(box(-14, q, 28, 7, 3), '#d9a05a', { ink: .65 }); s.pen([[-23, 14], [22, -10]], .75, .3, '#e8e6ee'); }); }

// A sheet with two holes in it. (0,0) is between the pegs that hold up its corners.
export function sheet(s, { line = 0 } = {}) {
  if (line) s.line(`M${-line} -8Q0 6 ${line} -8`, .5, '#8a6a4a');
  const d = 'M-64 -3C-58 12 -46 22 -33 24C-37 -2 -24 -22 0 -22C24 -22 37 -2 33 24C46 22 58 12 64 -3C70 6 62 26 55 42C50 66 52 96 57 120Q46 130 36 119Q25 109 15 120Q4 131 -8 120Q-19 109 -30 121Q-42 131 -54 119C-50 96 -50 66 -55 42C-62 26 -70 6 -64 -3Z';
  s.shape(d, '#fdfbf4', { ink: 1 }); s.clip(d, () => { for (const [x, y] of [[-40, 54], [38, 60], [-20, 78], [16, 92], [-40, 100], [44, 104], [-46, 20], [50, 22]]) { s.mark(`M${x - 5} ${y}l10 0M${x} ${y - 5}l0 10`, '#9cc4ee', .95); s.flat(circle(x, y, 2), '#ffd65c'); } s.mark('M-70 111Q-42 121 -30 111T-8 110T15 110T36 109T64 110', '#9cc4ee', .8); s.mark('M-40 34Q-34 60 -39 88M36 34Q31 62 38 92', '#d9d3e4', .9); });
  s.shape('M-17 -3C-17 -12 -6 -12 -6 -3C-6 7 -17 7 -17 -3ZM6 -3C6 -12 17 -12 17 -3C17 7 6 7 6 -3Z', DARK, { ink: .3 }); s.line('M-7 14Q0 20 7 14', .65, DARK); for (const q of [-1, 1]) s.mark(`M${q * 24 - 3} 12l3 -5M${q * 24 + 1} 13l3 -5`, '#f4888c', .6);
  s.at(24, 48, 1, .16, 1, () => { s.shape(box(-10, -10, 20, 20, 1), '#ffb3a0', { ink: .4 }); s.mark('M-10 -3l20 0M-10 4l20 0M-3 -10l0 20M4 -10l0 20', '#ee7c63', .35); s.line('M-13 -6l5 0M-13 5l5 0M8 -6l5 0M8 5l5 0', .35); });
}
const peg = (s, x, y, lean) => s.at(x, y, 1, lean, 1, () => { s.shape(box(-4, -13, 8, 22, 2), '#d9a05a', { ink: .55 }); s.line('M-4 -3l8 0', .35); });

export function bale(s, x, y, w, h = 46, seed = 1) {
  const r = dice(seed * 97 + 5); s.shape(box(x, y - h, w, h, 5), STRAW, { ink: .85 }); let d = ''; for (let i = 0; i < 13; i++) { const X = x + 7 + r() * (w - 26), Y = y - h + 7 + r() * (h - 13); d += `M${X} ${Y}l${8 + r() * 10} ${r() * 4 - 2}`; } s.mark(d, '#cf9f3e', .55);
  for (const q of [.27, .73]) s.line(`M${x + w * q} ${y - h}l0 ${h}`, .5, '#a8553a'); for (const [q, a] of [[.1, -9], [.52, 7], [.9, 9]]) s.pen([[x + w * q, y - h + 1], [x + w * q + a, y - h - 7]], .5, .25, '#cf9f3e');
}
// Eyes to stick on things that have none. `dx, dy`: where it looks.
function eyes(s, x, y, r = 5, gap = 1.1, dx = 0, dy = 0) { for (const q of [-1, 1]) { s.shape(circle(x + q * r * gap, y, r), WHITE, { ink: .45 }); s.shape(circle(x + q * r * gap + dx * r * .4, y + dy * r * .4, r * .42), DARK, { ink: .1 }); } }
const bubble = (s, x, y, r, c = SLIME) => { s.shape(circle(x, y, r), mix(c, '#ffffff', .3), { ink: .5, inkColor: '#4f7a28' }); s.mark(`M${x - r * .5} ${y - r * .2}q${r * .1} ${-r * .35} ${r * .45} ${-r * .4}`, WHITE, .5); };
// Something green for the galley. The card on it takes the fright out of it.
function cauldron(s, x, y) {
  s.save().move(x, y); for (const q of [-46, 46]) s.shape(`M${q - 9} -14L${q + 9} -14L${q + 5} 1L${q - 5} 1Z`, '#322d40', { ink: .7 }); s.tube('M34 -84L58 -130Q62 -138 70 -134', 7, '#c9ccd8', { ink: .7 });
  s.shape('M-60 -78C-84 -40 -66 -3 0 -3C66 -3 84 -40 60 -78Z', '#4a4460', { ink: 1 }); s.mark('M-58 -58Q-68 -34 -48 -17', '#7d76a0', 1.6);
  s.shape('M-60 -82C-66 -98 -46 -106 -38 -98C-34 -112 -12 -112 -8 -100C-2 -110 18 -110 22 -99C30 -109 50 -106 50 -96C62 -98 66 -88 60 -82Z', SLIME, { ink: .8 }); s.shape(box(-68, -86, 136, 14, 7), '#5d5678', { ink: .9 });
  s.shape('M-46 -87C-48 -70 -46 -58 -40 -58C-34 -58 -35 -68 -34 -72C-32 -66 -25 -66 -24 -73L-22 -87ZM40 -87C39 -74 42 -64 47 -64C52 -64 53 -74 52 -87Z', SLIME, { ink: .55 }); for (const [a, b, r] of [[-28, -101, 7], [8, -104, 8.5], [38, -100, 6]]) bubble(s, a, b, r);
  s.line('M-16 -72L-22 -54M30 -72L36 -53', .4); s.at(7, -42, 1, .05, 1, () => { s.shape(box(-41, -13, 82, 27, 3), '#fffaf0', { ink: .65 }); write(s, 'PEA SOUP', 0, 0, 9.6, '#4f7a28', .72); }); s.restore();
}
// Everybody is good at counting when it comes to sweets.
function sweets(s, x, y) {
  s.save().move(x, y); s.pen([[-10, -30], [-12, -66]], .9, .8, '#8a5a3a'); s.at(-13, -80, 1, -.07, 1, () => { s.shape(box(-27, -24, 54, 44, 3), WHITE, { ink: .7 }); write(s, 'TAKE', 0, -11, 11, '#3a3450', .75); write(s, '1', -7, 7, 16, '#3a3450', .85); write(s, '0', 9, 7, 17, '#e2464a', 1.25); });
  const r = dice(23); for (let i = 0; i < 13; i++) { const X = -30 + (i % 7) * 10 + r() * 4, Y = -31 - (i > 6 ? 9 : 0) - r() * 4; s.shape(circle(X, Y, 6.4), SWEETS[i % 5], { ink: .45 }); if (i % 3 === 0) s.shape(`M${X - 6} ${Y}l-8 -5l1 9ZM${X + 6} ${Y}l8 -5l-1 9Z`, SWEETS[i % 5], { ink: .4 }); }
  s.shape('M-42 -31L42 -31C41 -10 28 0 0 0C-28 0 -41 -10 -42 -31Z', VIOLET, { ink: .85 }); s.mark('M-37 -20Q0 -12 37 -20', GOLD, 1.3); s.restore();
}
function jar(s, x, y) { s.shape(box(x - 15, y - 34, 30, 34, 7), '#ffb45c', { ink: .8 }); s.flat(box(x - 13, y - 14, 26, 12, 5), '#ffd98a'); s.shape(`M${x} ${y - 25}q6 8 0 14q-6 -6 0 -14Z`, '#fff3c0', { ink: .4, inkColor: '#a8553a' }); s.shape(box(x - 16, y - 38, 32, 7, 3), '#e8dcc4', { ink: .65 }); s.mark(`M${x - 9} ${y - 26}l0 14`, WHITE, .7); return [x, y - 18, 58, FIRE]; }
function spoon(s, x, y, k, lean) { s.at(x, y, k, lean, 1, () => { s.tube('M0 0L0 -74', 8, '#c98b52', { ink: .8 }); s.shape('M0 -66C-17 -74 -19 -104 0 -109C19 -104 17 -74 0 -66Z', '#dba86c', { ink: .85 }); s.mark('M-8 -80Q-10 -96 0 -102', '#f4d09c', .9); }); }

// ---- the rooms ----------------------------------------------------------------------------
// Where a pumpkin can stand in the lounge, the best places first: on the straw in the corner, and in the window. x, y, size, lean.
const HEAP = [[946, 199, .58, 0], [862, 376, .57, -.03], [966, 374, .54, .03], [836, 291, .42, -.05], [984, 289, .42, .05], [968, 241, .35, .03]], SILL = [[470, .4], [300, .4], [640, .4], [385, .37], [555, .37], [215, .37], [725, .37], [806, .34]];
const TURN = [0, 1, 6, 2, 7, 8, 3, 4, 9, 10, 5, 11, 12, 13];

export const halloween = {
  lounge(s, w, h, o) {
    const F = f(h), own = (o.pumpkins || []).map(p => known(p.made)).filter(Boolean).slice(-14), flames = [], at = {}; own.forEach((m, i) => { at[TURN[i]] = m; });
    dusk(s, w, h);
    web(s, 4, 4, 118, 1); web(s, w - 4, 4, 84, -1); spool(s, 43, 94, 150);
    for (const [x, y, k, a, c] of [[262, 78, .95, -.1, LILAC], [398, 116, .8, .1, LILAC], [520, 74, 1.1, -.04, LILAC], [772, 92, .85, .12, LILAC], [890, 74, .95, -.08], [972, 76, .6, .1]]) bat(s, x, y, k, a, c, 0);
    s.at(122, 74, .92, 0, 1, () => sheet(s, { line: 88 })); for (const [x, a] of [[63, .1], [181, -.1]]) peg(s, x, 70, a); for (const x of [41, 203]) s.shape(circle(x, 66, 3), '#8a7440', { ink: .5 });
    // the window: every other new face goes here, and while there are few of them, candles in jars
    SILL.forEach(([x, k], i) => { const m = at[6 + i]; if (m) { shine(s, x, F - 150, 70, .4); flames.push(pumpkin(s, x, F - 124, k, m)); } else if (i < 3) flames.push(jar(s, x, F - 124)); });
    // the straw in the corner
    bale(s, 808, F + 14, 108, 48, 1); bale(s, 914, F + 12, 108, 46, 2); bale(s, 850, F - 34, 126, 46, 3); bale(s, 906, F - 79, 92, 40, 4); sweets(s, 860, F - 80);
    HEAP.forEach(([x, y, k, a], i) => { if (at[i]) shine(s, x, y - 60 * k, 150 * k, .45); const fl = pumpkin(s, x, y, k, at[i], a); if (at[i]) flames.push(fl); }); if (!own.length) spoon(s, 916, F + 58, 1.3, -.07);
    return { flames, hot: { pumpkins: [806, 100, 214, 278] }, taken: [[806, w]] };
  },
  galley(s, w, h) {
    const F = f(h); dusk(s, w, h, .36); web(s, 4, 4, 84, 1); web(s, w - 4, 4, 62, -1); bat(s, 116, 86, .72, -.12, LILAC);
    for (const [x, y, dx, dy] of [[219, 86, 1, 0], [251, 80, 0, 1], [285, 90, -1, -.6], [320, 82, 1, .6], [355, 87, -1, 0]]) eyes(s, x, y, 5.2, 1.1, dx, dy);
    cauldron(s, 232, F - 90); for (const [x, y, r] of [[184, 118, 9], [160, 144, 6], [187, 84, 6.5], [176, 52, 8], [194, 22, 5], [262, 122, 6], [310, 124, 7.5], [288, 66, 5]]) bubble(s, x, y, r);
    shine(s, w - 70, F - 224, 80, .5); const lit = pumpkin(s, w - 70, F - 195, .42, FACES[0]); bat(s, w - 62, 30, .62, .08, PAPER, 0);
    return { flames: [lit, [232, F - 176, 90, '150,240,80']] };
  },
  garden(s, w, h, o) {
    const c = w * .5, own = (o.pumpkins || []).map(p => known(p.made)).filter(Boolean).slice(-9), flames = [], ROPE = '#b98a5a';
    // a paper moon, because the real one is a long way off
    s.line(`M${c + 74} -20L${c + 74} 30`, .4, ROPE); s.shape(circle(c + 74, 73, 45), '#ffeeb0', { ink: .9 }); for (const [x, y, r] of [[-20, -12, 9], [14, 18, 11], [18, -22, 6], [-14, 22, 5]]) s.flat(circle(c + 74 + x, 73 + y, r), '#f3d98a');
    if (own.length) s.line(`M${c - 520} 84Q${c - 330} 92 ${c - 92} 34${own.length > 2 ? `M${c + 150} 34Q${c + 250} 96 ${c + 520} 104` : ''}`, .55, ROPE);
    for (const [x, y, k, a, q] of [[84, 74, .8, -.12, PAPER], [-34, 66, .8, .1, LILAC], [-128, 46, .55, -.1, LILAC], [178, 52, .55, .1, LILAC], [-420, 96, .75, .1, LILAC], [446, 100, .72, -.1, LILAC]]) bat(s, c + x, y, k, a, q);
    // the lemon tree is afraid of the dark, so tonight it goes as something the dark is afraid of
    s.save().move(c, h); for (const [x, y] of [[-50, -30], [22, -26]]) { s.line(`M${x} ${y - 20}l0 12`, .5); s.shape(`M${x - 9} ${y}C${x - 8} ${y - 9} ${x + 6} ${y - 9} ${x + 11} ${y}C${x + 6} ${y + 9} ${x - 8} ${y + 9} ${x - 9} ${y}Z`, '#ffe14f', { ink: .5 }); }
    const d = 'M-82 -100C-92 -152 -52 -196 0 -196C52 -196 92 -152 82 -100C86 -80 91 -62 96 -46Q82 -32 68 -45Q55 -58 41 -45Q28 -32 14 -45Q0 -58 -14 -45Q-28 -32 -41 -45Q-55 -58 -68 -45Q-82 -32 -96 -46C-91 -62 -86 -80 -82 -100Z'; s.shape(d, '#fdfbf4'); s.clip(d, () => { for (let i = 0; i < 9; i++) s.mark(`M${-88 + i * 22} -200Q${-96 + i * 24} -120 ${-104 + i * 26} -30`, '#f6c3cf', 1.1); });
    s.shape('M-36 -146C-36 -164 -16 -164 -16 -146C-16 -126 -36 -126 -36 -146ZM16 -146C16 -164 36 -164 36 -146C36 -126 16 -126 16 -146Z', DARK, { ink: .4 }); s.shape('M-9 -116C-9 -126 9 -126 9 -116C9 -102 -9 -102 -9 -116Z', DARK, { ink: .4 }); for (const q of [-1, 1]) s.mark(`M${q * 48 - 5} -124l5 -8M${q * 48 + 2} -123l5 -8`, '#f4888c', .9);
    s.pen([[78, -98], [104, -104], [122, -98]], 1.1, .8, '#8a5a3a'); s.line('M120 -98l0 14', .5); s.restore(); prop(s, 'lantern', c + 120, h - 36, .66);
    // lanterns on ropes, one out on the pond, two who have found a seat
    const at = [[-264, 134, .38], [-178, 124, .34], [212, 134, .36], [306, 160, .34], [-330, h - 13, .46], [302, h - 42, .42], [372, h - 42, .4], [-446, h - 11, .5], [470, h - 11, .5]];
    at.forEach(([x, y, k], i) => { const m = own[i]; if (!m && i < 4) return; if (i < 4) s.line(`M${c + x} ${y - 160 * k}L${c + x} ${[75, 62, 67, 86][i]}`, .55, ROPE); if (m) shine(s, c + x, y - 60 * k, 170 * k, .5); const fl = pumpkin(s, c + x, y, k, m); if (m) flames.push(fl); if (i === 4) { s.flat(`M${c + x - 56} ${y - 7}Q${c + x - 28} ${y - 13} ${c + x} ${y - 7}T${c + x + 56} ${y - 7}L${c + x + 50} ${y + 6}L${c + x - 50} ${y + 6}Z`, o.night ? '#6fb4dc' : '#7cc6ea'); s.mark(`M${c + x - 60} ${y - 6}q15 -6 30 0t30 0t30 0t30 0`, WHITE, .7); } });
    return { flames: [...flames, [c + 120, h - 58, 70, FIRE]], hot: { pumpkins: [c + 252, h - 116, 268, 112] } };
  },
  // Somebody has been at the big window with black paper, and the ship is being followed.
  bridge(s, w, h) {
    const F = f(h); dusk(s, w, h, .3); shine(s, w * .81, F - 122, 74, .42); web(s, 0, 0, 96); web(s, w, 0, 70, -1); spool(s, 58, 0, 92);
    bat(s, w * .3, 92, .62, -.14, DARK); bat(s, w * .47, 72, .46, .1, DARK); bat(s, w * .56, 112, .38, -.05, DARK); eyes(s, w * .74, 78, 8, 1.15, -1, 1);
    pumpkin(s, w * .81, F - 96, .3, FACES[1], .04); jar(s, w * .67, F - 97); jar(s, w * .72, F - 97); return { lamps: [[w * .81, F - 114, '#ffb45c', 1.5]], flames: [[w * .81, F - 112, 60, FIRE]] };
  },
  library(s, w, h) {
    const F = f(h), mid = h * .47; dusk(s, w, h, .5); web(s, w - 6, 6, 104, -1); web(s, 6, mid + 18, 74, 1); bat(s, 152, 232, .72, -.1, PAPER, 200); bat(s, 238, 250, .6, .1, PAPER, 196); eyes(s, 92, mid + 118, 5.4, 1.1, 1, 0); eyes(s, 136, mid + 220, 5, 1.1, -1, .4);
    // somebody small with a good book, on the ladder under the suggestion box
    s.at(w - 58, mid + 226, 1, .05, 1, () => { s.shape('M0 -78C-22 -78 -29 -60 -29 -42C-30 -24 -35 -10 -38 1Q-29 8 -20 1Q-10 -6 -1 1Q9 8 18 1Q27 -6 38 1C35 -10 30 -24 29 -42C29 -60 22 -78 0 -78Z', '#fdfbf4', { ink: .95 }); s.mark('M-34 -9Q-24 -3 -14 -8T4 -8T22 -8T34 -9', '#ffb3a0', .8); for (const q of [-1, 1]) { s.shape(circle(q * 10.5, -52, 8.6), '#eaf6ff', { ink: .6 }); s.shape(circle(q * 10.5, -50, 3), DARK, { ink: .2 }); } s.line('M-2 -53Q0 -55 2 -53', .5); });
    s.at(w - 60, mid + 218, 1, -.06, 1, () => { s.shape(box(-27, -28, 54, 35, 3), '#c8434a', { ink: .8 }); s.shape(box(-19, -21, 38, 20, 2), '#fff3d6', { ink: .4 }); write(s, 'BOO', 0, -11, 11, DARK, .8); }); for (const q of [-31, 24]) s.shape(circle(w - 57 + q, mid + 212, 6), '#fdfbf4', { ink: .6 });
    shine(s, 64, F - 8, 90, .5); return { flames: [pumpkin(s, 62, F + 34, .46, FACES[1])] };
  },
  radio(s, w, h) {
    const F = f(h); web(s, w - 4, 4, 66, -1); bat(s, 181, 44, .62, .06, LILAC, 0);
    for (const x of [46, w - 46]) { for (const q of [-1, 1]) s.shape(`M${x + q * 25} ${F - 88}Q${x + q * 34} ${F - 98} ${x + q * 27} ${F - 112}Q${x + q * 18} ${F - 104} ${x + q * 12} ${F - 92}Z`, '#ff9a4a', { ink: .6 }); eyes(s, x, F - 92, 11, 1.12, x < 99 ? 1 : -1, .5); let d = ''; for (let i = 0; i < 4; i++) d += `M${x - 17 + i * 9} ${F - 43 - [0, 4, 4, 0][i]}l8 0l-4 11Z`; for (let i = 0; i < 3; i++) d += `M${x - 13 + i * 9} ${F - 13 + [0, 3, 0][i]}l8 0l-4 -10Z`; s.shape(d, WHITE, { ink: .4 }); } return {};
  },
  // It was nearly a ghost already.
  reactor(s, w, h) {
    const c = w / 2; dusk(s, w, h, .4); web(s, 4, 4, 72, 1); s.shape(`M${c - 47} ${f(h) - 60}Q${c - 35} ${f(h) - 78} ${c - 24} ${f(h) - 60}Q${c - 12} ${f(h) - 44} 0 0`.replace(' 0 0', ` ${c} ${f(h) - 60}`) + `Q${c + 12} ${f(h) - 78} ${c + 24} ${f(h) - 60}Q${c + 36} ${f(h) - 44} ${c + 47} ${f(h) - 60}L${c + 47} ${f(h) - 35}L${c - 47} ${f(h) - 35}Z`, '#26304f', { ink: .8 });
    for (const q of [-1, 1]) { s.shape(`M${c + q * 21 - 11} 122C${c + q * 21 - 11} 98 ${c + q * 21 + 11} 98 ${c + q * 21 + 11} 122C${c + q * 21 + 11} 146 ${c + q * 21 - 11} 146 ${c + q * 21 - 11} 122Z`, DARK, { ink: .5 }); s.flat(circle(c + q * 21 + 3, 113, 4), WHITE); s.mark(`M${c + q * 36 - 6} 154l5 -9M${c + q * 36 + 2} 155l5 -9`, '#ff8fa8', 1); } s.shape(`M${c - 12} 166C${c - 12} 152 ${c + 12} 152 ${c + 12} 166C${c + 12} 186 ${c - 12} 186 ${c - 12} 166Z`, DARK, { ink: .5 }); return {};
  },
  workshop(s, w, h) {
    const F = f(h); dusk(s, w, h, .4); web(s, 4, 4, 76, 1); web(s, w - 4, 4, 58, -1);
    // the robot has understood the idea
    s.at(w - 118, F - 88, 1, 0, 1, () => { const d = 'M0 -62C-24 -62 -30 -44 -31 -28C-32 -18 -36 -10 -38 -4Q-28 2 -19 -5Q-9 -11 0 -5Q9 2 19 -5Q28 -11 38 -4C36 -10 32 -18 31 -28C30 -44 24 -62 0 -62Z'; s.shape(d, '#fdfbf4'); s.clip(d, () => { for (const y of [-52, -38, -24, -10]) s.mark(`M-40 ${y}L40 ${y}`, '#bfe0c4', 1); }); for (const q of [-1, 1]) s.shape(circle(q * 11, -34, 7.6), '#28396b', { ink: .6 }); s.mark('M-15 -32l4 -4l4 4M7 -32l4 -4l4 4', GOLD, .8); s.shape(circle(0, -67, 6), '#e2584f', { ink: .5 }); });
    // one in progress, on an old newspaper
    const x = w * .44; s.shape(`M${x - 92} ${F - 90}L${x + 84} ${F - 90}L${x + 96} ${F - 74}L${x - 78} ${F - 78}Z`, '#f2ede0', { ink: .6 }); s.line(`M${x - 74} ${F - 86}l40 0M${x - 70} ${F - 82}l34 0M${x + 40} ${F - 86}l36 0M${x + 46} ${F - 81}l34 0`, .25, '#7a7688'); pumpkin(s, x, F - 86, .5, cut('M56 66L74 40L90 66Z')); s.line(`M${x + 6} ${F - 119}l9 -13l9 13ZM${x - 22} ${F - 106}q22 16 44 0`, .35, DARK);
    s.shape(`M${x + 58} ${F - 101}l40 0q-2 16 -20 16q-18 0 -20 -16Z`, '#5aa6e8', { ink: .7 }); for (let i = 0; i < 5; i++) s.shape(circle(x + 64 + i * 7, F - 103 - (i % 2) * 3, 3.4), '#fff0c0', { ink: .35 }); return {};
  },
  // Pumpkins in the windows of the nose, a string of small ones over the dome, and three bats who like the radio.
  hull(s, P) {
    const G = P.by.garden, w = P.width, lamps = [], top = t => [G.x + G.w * (3 * t * t - 2 * t * t * t), G.y + G.h * (1 - 3.81 * t * (1 - t))], over = []; for (let i = 1; i < 18; i++) { const [x, y] = top(.045 + i * .0505); over.push([x, y - 26]); }
    const runs = [[[-436, -300], [-330, -296], [-210, -291], [-90, -296], [22, -300], [66, -160], [88, -40], ...over], [[w + 190, -30], [w + 316, 6], [w + 436, 86], [w + 530, 200], [w + 590, 330], [w + 628, 470]]];
    for (const run of runs) { s.line('M' + run.map(p => p.join(' ')).join('L'), .7, '#4a3a5c'); run.forEach(([x, y], i) => { kin(s, x, y, 27, (i % 3 - 1) * .14); lamps.push([x, y, '#ffa03c', 4.2]); }); }
    for (const [x, y, r, i] of [[w + 92, 140, 72, 0], [w + 384, 188, 66, 1], [w + 556, 698, 76, 0]]) {
      s.shape(circle(x, y, r + 15), '#d9d3c4', { ink: 1.1 }); s.shape(circle(x, y, r), '#3a2466', { ink: .9 }); s.clip(circle(x, y, r - 1), () => { shine(s, x, y, r * 1.2, .7); pumpkin(s, x, y + r * .86, r / 104, FACES[i]); }); s.shape(circle(x, y, r), null, { ink: .9, cover: false }); s.mark(`M${x - r * .74} ${y - r * .3}L${x - r * .42} ${y - r * .7}`, WHITE, 1.4); lamps.push([x, y + 8, '#ffa03c', 8]);
    }
    for (const [x, y, k, a] of [[-546, -478, 2, -.16], [-250, -548, 1.5, .1], [30, -470, 2.3, .14]]) bat(s, x, y, k, a, LILAC); return { lamps };
  },
};
