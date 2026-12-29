// The day the captain said "set sail" for the first time. The Ark dresses as ships do, with
// signal flags from the stern over the mast to the bow. They can be read, by those who can.

import { WHITE, box, circle, star, mix, write } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { bow } from './christmas.js';
import { DOME, RIBS, free, hat, nameplate, place, tops } from './birthday.js';

const RED = '#e2584f', GOLD = '#ffd65c', NAVY = '#2a3768', CREAM = '#fff6e0', ROSE = '#ff9db0', ROPE = '#8a6f5a', DARK = '#2b2636', f = h => h - FLOOR, on = (o, ...k) => k.some(x => (o.looks || []).includes(x));

// ---- the flags -------------------------------------------------------------------------------
// The International Code of Signals, 40 wide and 32 high: the ground, then what is on it.
const Y = '#ffd23c', R = '#dc3f47', B = '#2f62b8', W = '#fffdf6', K = '#2b2833', half = 'M20 0L40 0L40 32L20 32Z', square = 'M12 8L28 8L28 24L12 24Z';
const CODE = {
  A: [W, ['M18 0L40 0L40 32L18 32Z', B]], B: [R], D: [Y, ['M0 8L40 8L40 24L0 24Z', B]], E: [B, ['M0 16L40 16L40 32L0 32Z', R]], H: [W, [half, R]], I: [Y, [circle(20, 16, 8.5), K]], K: [Y, [half, B]], N: [B, [[0, 1, 2, 3].flatMap(j => [0, 1].map(i => `M${(i * 2 + 1 - j % 2) * 10} ${j * 8}h10v8h-10Z`)).join(''), W]], O: [Y, ['M0 0L40 0L40 32Z', R]], P: [B, [square, W]],
  R: [R, ['M15 0L25 0L25 11L40 11L40 21L25 21L25 32L15 32L15 21L0 21L0 11L15 11Z', Y]], T: [R, ['M13 0L27 0L27 32L13 32Z', W], ['M27 0L40 0L40 32L27 32Z', B]], U: [W, ['M0 0L20 0L20 16L0 16ZM20 16L40 16L40 32L20 32Z', R]], Y: [Y, [[-28, -12, 4, 20, 36].map(a => `M${a} 32L${a + 8} 32L${a + 40} 0L${a + 32} 0Z`).join(''), R]],
};
// One flag. Its upper edge has its middle at (0,0). A and B have a cut in them.
function signal(s, ch) { const [ground, ...rest] = CODE[ch], d = `M-20 0L20 0L${ch < 'C' ? '10 16L20 32' : '20 32'}L-20 32Z`; s.shape(d, ground, { ink: rest.length ? 0 : .8 }); if (!rest.length) return; s.clip(d, () => { s.save().move(-20, 0); for (const [p, c] of rest) s.shape(p, c, { ink: .28 }); s.restore(); }); s.shape(d, null, { ink: .8, cover: false }); }
// A word on a rope between two points that passes near a third one.
export function hoist(s, [x0, y0], [mx, my], [x1, y1], text, k, thread = ROPE) {
  const at = t => [(1 - t) ** 2 * x0 + 2 * t * (1 - t) * mx + t * t * x1, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * my + t * t * y1], N = 60, len = [0]; for (let i = 1; i <= N; i++) { const [a, b] = at((i - 1) / N), [c, d] = at(i / N); len.push(len[i - 1] + Math.hypot(c - a, d - b)); }
  s.line(`M${x0} ${y0}Q${mx} ${my} ${x1} ${y1}`, .55, thread); const units = [...text].reduce((n, c) => n + (c === ' ' ? .55 : 1), 0), step = len[N] / units; let u = 0;
  for (const ch of text) { if (ch === ' ') { u += .55; continue; } const goal = (u + .5) * step; let i = 1; while (len[i] < goal) i++; const t = (i - 1 + (goal - len[i - 1]) / (len[i] - len[i - 1])) / N, [x, y] = at(t), dx = 2 * (1 - t) * (mx - x0) + 2 * t * (x1 - mx), dy = 2 * (1 - t) * (my - y0) + 2 * t * (y1 - my); s.at(x, y, k, Math.atan2(dy, dx), 1, () => { s.lineWidth *= Math.min(1.5, 1 / k); signal(s, ch); s.lineWidth /= Math.min(1.5, 1 / k); }); u++; }
}

// ---- the ship in small -------------------------------------------------------------------------
// 160 long, with her keel at y = 0: on paper, in a bottle, and in marzipan.
function small(s, { hull = CREAM, keel = NAVY, band = RED, glass = '#a9defa', sweet = false } = {}) {
  for (const y of [-34, -14]) { s.shape(`M-86 ${y - 8}L-66 ${y - 6}L-66 ${y + 6}L-86 ${y + 8}Q-90 ${y} -86 ${y - 8}Z`, sweet ? '#a8683a' : keel, { ink: .7 }); if (sweet) s.line(`M-82 ${y - 3}q4 -2 6 2t-4 3`, .4, '#ffe3b8'); }
  s.pen([[-52, -66], [-52, -78]], .8, .6); s.shape(circle(-52, -81, 3.4), band, { ink: .5 }); s.shape('M-46 -82C-46 -68 -26 -66 -22 -74Z', sweet ? '#f0b060' : CREAM, { ink: .6 }); s.shape('M-66 -44L-63 -65Q-62 -68 -58 -68L-34 -68Q-30 -68 -29 -65L-26 -44Z', hull, { ink: .8 }); s.flat('M-63 -67L-29 -67L-28 -62L-64 -62Z', band);
  const dome = 'M-20 -44C-18 -80 40 -80 42 -44Z'; s.shape(dome, glass, { ink: .8 }); s.clip(dome, () => { for (const [x, y, r] of [[-4, -53, 7], [11, -57, 9], [27, -53, 7]]) { s.pen([[x, -42], [x, y]], .8, .6, '#8a5a3a'); s.shape(circle(x, y, r), x === 11 ? '#57b06a' : '#e88a3a', { ink: .45 }); } }); s.mark('M-11 -56Q-6 -66 2 -69', WHITE, 1);
  const body = 'M-68 -46L46 -46C68 -45 80 -31 80 -22C78 -8 64 0 46 0L-62 0C-72 -12 -74 -34 -68 -46Z'; s.shape(body, hull, { ink: 0 }); s.clip(body, () => { s.shape('M-80 -13L52 -13C64 -14 74 -19 84 -25L84 6L-80 6Z', keel, { ink: .4 }); s.mark('M46 -37Q66 -36 80 -28', band, 1.6); }); s.shape(body, null, { ink: .95, cover: false });
  const c = [RED, GOLD, '#7cc7a4', '#5aa6e8', ROSE, '#c9b0ec']; for (let i = 0; i < 10; i++) s.shape(circle(-56 + (i % 5) * 19, i < 5 ? -36 : -23, sweet ? 4.6 : 4.2), sweet ? c[(i * 5) % 6] : i % 3 ? '#ffe08a' : '#26357a', { ink: .45 }); s.shape(star(52, -25, 8.5, .48), GOLD, { ink: .5 });
}
// A cake for somebody who cannot eat it, so everybody helps.
function shipCake(s, x, y, k) {
  const out = []; s.at(x, y, k, 0, 1, () => {
    s.shape('M-92 -4L88 -4Q82 5 60 5L-64 5Q-86 5 -92 -4Z', WHITE, { ink: .8 }); s.save().move(0, -4); small(s, { hull: '#fff0cf', keel: '#5b4a9e', band: ROSE, glass: '#b6ecc0', sweet: true }); s.shape('M-70 -45C-70 -51 -62 -50 -24 -49C10 -51 44 -51 60 -44C66 -40 62 -34 58 -37C54 -41 50 -33 45 -38C40 -43 34 -35 29 -40C24 -45 18 -36 12 -41C6 -45 0 -37 -6 -41C-12 -45 -18 -36 -24 -41C-30 -45 -36 -37 -42 -41C-48 -45 -54 -37 -60 -40C-66 -44 -70 -40 -70 -45Z', WHITE, { ink: .6 });
    for (const [i, [a, b]] of [[-23, -50], [11, -72], [46, -50], [58, -46]].entries()) { s.shape(box(a - 2.8, b - 15, 5.6, 17, 1), [ROSE, GOLD, '#5aa6e8', '#7cc7a4'][i], { ink: .45 }); s.shape(`M${a} ${b - 28}q5 7 0 11.5q-5 -4.500 0 -11.5Z`, '#ffb52e', { ink: .4 }); out.push([x + a * k, y + (b - 26) * k, 24 * k, '255,190,96']); } s.restore();
  }); return out;
}
// How the smallest of them sees her. One letter looks the other way.
function drawing(s, x, y, k = 1) {
  s.at(x, y, k, .025, 1, () => {
    s.shape(box(-64, -46, 128, 92, 2), '#e9f4fb', { ink: .8 }); s.save().move(5, 20, .6); small(s); for (const q of [-34, -14]) s.shape(`M-90 ${q - 7}Q-101 ${q - 5} -109 ${q}Q-101 ${q + 5} -90 ${q + 7}Z`, '#ff9a3c', { ink: .5 }); s.restore();
    for (const [a, b, r] of [[-50, -34, 5], [-30, -38, 4], [50, -8, 5], [54, 34, 4], [-55, 34, 4]]) s.shape(star(a, b, r, .45), GOLD, { ink: .3 }); s.shape('M43 -22C35 -28 36 -36 41 -36C43 -36 44 -34 44 -33C45 -35 47 -37 49 -36C54 -34 51 -26 43 -22Z', RED, { ink: .45 }); for (const [c, a, z] of [['O', -20, 1], ['U', -8, 1], ['R', 4, -1]]) s.at(a, -34, 1, (a % 3) * .05, z, () => write(s, c, 0, 0, 9.5, '#cf3b42', .85)); for (const [c, a] of [['A', -21], ['R', -8], ['K', 5]]) s.at(a, 34, 1, (a % 4) * .04, 1, () => write(s, c, 0, 0, 10.5, B, .95)); for (const [a, b] of [[-58, -41], [58, -41]]) s.shape(circle(a, b, 2.6), GOLD, { ink: .35 });
  });
}
function bottle(s, x, y, k) {
  s.at(x, y, k, 0, 1, () => {
    for (const a of [-36, 26]) s.shape(`M${a - 12} 0L${a - 7} -14L${a + 7} -14L${a + 12} 0Z`, '#a8683a', { ink: .7 }); const d = 'M-66 -34C-66 -56 -54 -62 -40 -62L34 -62C52 -62 58 -48 66 -44L88 -43L88 -25L66 -24C58 -20 52 -6 34 -6L-40 -6C-54 -6 -66 -12 -66 -34Z'; s.shape(d, '#dff3f7', { ink: 0 }); s.clip(d, () => { s.flat('M-70 -16Q-58 -21 -46 -16T-22 -16T2 -16T26 -16T50 -16T74 -16L74 0L-70 0Z', '#7cc6ea'); s.save().move(-8, -13, .5); s.lineWidth *= 1.35; small(s); s.lineWidth /= 1.35; s.restore(); });
    s.shape(d, null, { ink: .85, cover: false }); s.shape(box(86, -42, 14, 16, 3), '#c98b52', { ink: .7 }); s.mark('M-54 -46Q-50 -55 -38 -56L-14 -56', WHITE, 1.5);
  });
}
// The ship's bell, polished for the day.
function bell(s, x, y) {
  s.at(x, y, 1, 0, 1, () => {
    s.shape('M-50 -70L50 -70L44 -56Q18 -56 12 -44L-12 -44Q-18 -56 -44 -56Z', '#a8683a', { ink: .85 }); for (const q of [-40, 40]) s.flat(circle(q, -63, 2.4), GOLD); s.pen([[0, 26], [1, 44], [-1, 62]], 1.1, 1.1, '#e9dcc0'); s.line('M-3 44l7 -3M-4 52l7 -3', .3); s.shape('M-5 58Q0 54 5 58L8 74L-8 74Z', RED, { ink: .6 }); s.shape(circle(0, 24, 9), '#b9822c', { ink: .7 });
    const d = 'M-13 -44C-31 -40 -31 -12 -37 4L-47 16Q-48 23 -40 23L40 23Q48 23 47 16L37 4C31 -12 31 -40 13 -44Z'; s.shape(d, '#f2bd3e', { ink: 0 }); s.clip(d, () => { s.flat('M14 -50C34 -40 30 -10 40 8L54 26L24 26C26 4 24 -30 8 -46Z', '#d99a2b'); s.mark('M-38 5Q0 12 38 5M-28 -20Q0 -14 28 -20', '#b9822c', .9); s.mark('M-19 -32Q-24 -20 -26 -8', '#fff3c0', 2); }); s.shape(d, null, { ink: 1, cover: false }); write(s, 'ARK', 0, -5, 12, '#7a4a14', 1); bow(s, 0, -46, 1.15, RED);
  });
}

// ---- the first day ---------------------------------------------------------------------------------
// Everybody who was aboard by then, the captain in the middle, and whoever pressed the button.
function face(s, x, y, hair, coat, { cap = false, on: extra = null, away = false } = {}) {
  s.save().move(x, y); s.shape('M-12 22C-12 11 -7 9 0 9C7 9 12 11 12 22Z', coat, { ink: .5 }); s.shape('M-12 4C-14 -12 -7 -15 0 -15C7 -15 14 -12 12 4C11 11 7 10 6 7L-6 7C-7 10 -11 11 -12 4Z', hair, { ink: .55 }); s.shape('M-8.500 -1C-8.500 8 -4 10 0 10C4 10 8.500 8 8.500 -1C8.500 -7 -8.500 -7 -8.500 -1Z', '#ffe3d2', { ink: .35 }); s.shape('M-10 -1C-11 -13 -5 -14 0 -14C5 -14 11 -13 10 -1C7 -4 5 -6 3 -7C1 -4 -3 -3 -10 -1Z', hair, { ink: .4 });
  if (cap) { s.shape('M-13 -9C-17 -20 17 -20 13 -9Z', WHITE, { ink: .5 }); s.shape(box(-12, -10, 24, 5, 2), NAVY, { ink: .4 }); s.dab(0, -11, 2, 2, GOLD); } extra?.(); s.line(away ? 'M-1 2l0 1.6M5 2l0 1.600M2 6.500l2.500 -.4' : 'M-5.500 3q1.700 -2.400 3.400 0M2.100 3q1.700 -2.400 3.400 0M-2.200 5.800q2.200 2.400 4.400 0', .36, DARK); s.restore();
}
function photograph(s, x, y, hung = true) {
  if (hung) { s.line(`M${x - 30} ${y - 36}L${x} ${y - 58}L${x + 30} ${y - 36}`, .5, RED); bow(s, x, y - 58, .9, RED); } s.at(x, y, 1, hung ? -.015 : .02, 1, () => {
    s.shape(box(-65, -41, 130, 82, 3), '#d9a441', { ink: .9 }); s.mark('M-61 -36L-61 30M-60 -37L40 -37', '#f8df96', .8); const d = box(-57, -33, 114, 62, 1); s.shape(d, '#cfe3ee', { ink: 0 }); s.clip(d, () => {
      s.shape('M-46 -40C-40 -16 40 -16 46 -40Z', '#26357a', { ink: .4 }); for (const [a, b] of [[-26, -29], [-6, -26], [18, -29], [32, -31]]) s.flat(star(a, b, 2.6, .4), GOLD); for (const [i, c] of [RED, GOLD, '#5aa6e8', '#7cc7a4'].entries()) for (const q of [-1, 1]) s.flat(`M${q * (52 - i * 2)} ${-33 + i * 0}l${-q * 7} 0l${q * 3.5} 8Z`, c);
      face(s, -40, -4, '#f3f1f9', '#fbfaff', { on: () => s.line('M-6 -14l-3 -5M6 -14l3 -5', .8, '#cfc8e6') }); face(s, -14, -7, '#3b3a8f', '#3fd0e6', { on: () => s.mark('M-11 -9l-5 -3l1 6ZM11 -9l5 -3l-1 6Z', '#e754b4', .8) }); face(s, 14, -7, '#8261cf', '#f2edfc'); face(s, 41, -4, '#33303d', '#2f5fd8', { on: () => { for (const q of [-9, 9]) s.shape(circle(q, -13, 4.6), '#33303d', { ink: .4 }); }, away: true });
      face(s, -28, 13, '#ee7c33', '#fbf0d6', { on: () => s.line('M8 -10l0 5M5.500 -9l5 3M5.500 -6l5 -3', .45, '#a8451f') }); face(s, 0, 12, '#6b4a35', '#2b3c70', { cap: true }); face(s, 28, 13, '#7cc8fb', '#2b3c70', { on: () => s.shape('M-12 -8C-15 -17 9 -21 13 -10Q2 -12 -12 -8Z', '#28396b', { ink: .45 }) });
      // the thumb
      s.shape('M60 34L22 34C26 20 34 8 45 4C55 2 60 10 62 18Z', '#f5bfa0', { ink: .5, inkColor: '#a8674c' }); s.shape('M38 13C42 7 50 6 53 10C54 16 48 22 41 22C37 20 36 16 38 13Z', '#ffdcc8', { ink: .35, inkColor: '#a8674c' });
    }); s.shape(d, null, { ink: .55, cover: false }); s.shape(box(-34, 28, 68, 15, 2), '#fff0b8', { ink: .6 }); write(s, 'DAY ONE', 0, 35.6, 7.6, '#5a3c14', .62);
  });
}

// The paper boats on the pond: how far from the middle of the garden, how big. Where a feast has put lights into the grass, they sail between them.
const FLEET = [[-398, .8], [-316, 1], [-226, .82]], FLEETS = { kings: [[-407, .8], [-304, .7], [-213, .6]], lucy: [[-370, .62], [-290, .62], [-209, .62]], nicholas: [[-391, .95], [-243, .95]], hearts: [FLEET[0], FLEET[2]], halloween: [[-206, .8]], harvest: [[-206, .8]] };
// The captain's cap, on whatever is the head of the garden today.
function cap(s, x, y, k) { s.at(x, y, k, -.06, 1, () => { s.shape('M-34 -14C-48 -46 48 -46 34 -14Z', WHITE, { ink: .9 }); s.shape(box(-32, -16, 64, 12, 3), NAVY, { ink: .8 }); s.shape('M-30 -5Q0 8 30 -5Q20 -8 0 -7Q-20 -8 -30 -5Z', DARK, { ink: .6 }); s.shape(circle(0, -14, 7), GOLD, { ink: .6 }); s.flat(star(0, -14, 5), NAVY); }); }

export const ark = {
  lounge(s, w, h, o) {
    const F = f(h), cards = on(o, 'christmas') && o.cards?.length, both = on(o, 'birthday');
    // Under the ceiling, or, when somebody's name hangs there, on both sides of it.
    const line = (text, x0, x1, dip = 8) => hoist(s, [x0, 7], [(x0 + x1) / 2, 7 + dip], [x1, 7], text, .6), left = on(o, 'stars') ? 122 : 3;
    if (both && !free(o) && !(free(o, 'christmas') && !cards)) { const { x0, x1, big } = nameplate(o); if (big && !on(o, 'christmas')) line('HAPPY BIRTHDAY DEAR ARK', left, w - 3, 14); else { if (x0 - 66 - left > 120) line('DEAR', left, x0 - 66); if (w - x1 > 150) line('ARK', x1 + 66, w - 3); } }
    else if (both) hoist(s, [4, 50], [146, 66], [284, 50], 'DEAR ARK', .74);
    else if (!free(o, 'christmas', 'hearts')) line('HAPPY BIRTHDAY DEAR ARK', left, w - 3, 14);
    else if (cards || on(o, 'hearts')) hoist(s, [250, 48], [528, 78], [806, 46], 'HAPPY BIRTHDAY', .8);
    else { hoist(s, [4, 46], [146, 68], [288, 42], 'HAPPY', .8); hoist(s, [288, 42], [442, 66], [596, 42], 'BIRTH', .8); hoist(s, [596, 42], [702, 62], [806, 44], 'DAY', .8); if (free(o)) { hoist(s, [806, 44], [912, 64], [1020, 46], 'ARK', .8); bell(s, 932, 158); } }
    if (free(o, 'christmas', 'hearts')) drawing(s, ...(on(o, 'hearts') ? [53, 168, .62] : cards ? [70, 161, .66] : [84, 134])); if (free(o, 'kings', 'nicholas', 'christmas') && !free(o, 'christmas')) bottle(s, 446, F - 124, .56); else if (!on(o, 'lucy', 'martin', 'hearts', 'halloween', 'harvest')) bottle(s, on(o, 'easter') ? 480 : on(o, 'fireworks') ? 688 : on(o, 'meteors') ? 626 : 642, F - 124, on(o, 'easter') ? .6 : .74); return {};
  },
  galley(s, w, h, o) {
    // the cake with the name on it goes first, and this one takes the next place that is left
    const F = f(h), top = tops(o)[on(o, 'birthday') ? 1 : 0], [X, Y, q] = top ? place(o, top, F) : [212, F - 90, 1], beside = top === 'case' && on(o, 'midsummer', 'fireworks'), x = beside ? 247 : X + (top === 'case' ? 2 : 0), k = beside ? .47 : q * .84;
    if (o.magi) { hoist(s, [4, 7], [105, 14], [206, 7], 'HAPPY', .56); hoist(s, [322, 7], [410, 14], [500, 7], 'ARK', .56); } else if (free(o, ...RIBS, 'newyear', 'martin', 'hearts', 'easter', 'midsummer', 'meteors', 'pirate', 'halloween', 'harvest')) hoist(s, [4, 7], [250, 15], [500, 7], 'HAPPY BIRTHDAY ARK', .56); return { flames: shipCake(s, x, Y - 1, k), hot: { cake: [x - 94 * k, Y - 104 * k, 188 * k, 108 * k] } };
  },
  garden(s, w, h, o) {
    const c = w * .5, r = o.night ? '#b9a88a' : ROPE, flames = []; if (free(o, ...RIBS)) [['HAPPY', -467, 58, -270, 43], ['BIRTH', -270, 43, -74, 29], ['DAY', -74, 29, 123, 33], ['DEAR', 123, 33, 320, 46], ['ARK', 320, 46, 491, 60]].forEach(([t, a, b, p, q]) => hoist(s, [c + a, b], [c + (a + p) / 2, (b + q) / 2 + 26], [c + p, q], t, .86, r));
    else if (free(o, ...RIBS, 'newyear', 'kings', 'hearts', 'shamrock', 'easter', 'stars', 'midsummer', 'fireworks', 'meteors', 'pirate', 'harvest')) hoist(s, [c + 272, h - 66], [c + 331, h - 54], [c + 390, h - 66], 'ARK', .66, r);
    // paper boats, each with a light in it
    if (free(o, ...RIBS, 'newyear', 'kings', 'martin', 'hearts', 'lunar', 'carnival', 'halloween', 'harvest', 'blossom', 'shamrock')) (FLEETS[Object.keys(FLEETS).find(k => on(o, k))] || FLEET).slice(0, o.magi ? 2 : 3).forEach(([x, k], i) => { const X = c + x, y = h - (k > .9 ? 8 : 12.5), col = ['#ff9d8a', WHITE, '#8fd0ff'][i]; s.at(X, y, k, 0, i === 2 ? -1 : 1, () => { s.shape('M-9 -34L0 -58L15 -30Z', mix(col, '#ffffff', .35), { ink: .7 }); s.shape('M-46 -28L-10 -26L0 -34L12 -26L46 -28L28 -2L-28 -2Z', col, { ink: .9 }); s.line('M-28 -2L0 -27L28 -2', .4); }); s.mark(`M${X - 40 * k} ${y}q10 -5 20 0t20 0t20 0t20 0`, WHITE, .7); flames.push([X, y - 26 * k, 54 * k, '255,190,96']); });
    if (!on(o, 'birthday')) { if (free(o, ...RIBS, 'newyear', 'martin', 'hearts', 'lunar', 'moon', 'easter', 'meteors', 'stars', 'halloween', 'harvest')) cap(s, c + 2, h - 168, on(o, 'easter') ? 1.1 : 1.25); else if (free(o, 'fool')) cap(s, c - 296, h - 121, 1); } return { flames };
  },
  // The photograph hangs in the window. When something else hangs there, it stands on the console.
  bridge(s, w, h, o) { if (free(o, ...RIBS, 'moon', 'hearts', 'carnival', 'midsummer', 'fireworks', 'meteors', 'pirate', 'halloween', 'harvest')) photograph(s, w * .498, 77); else photograph(s, ...(on(o, 'easter') ? [352, 104] : [on(o, 'christmas') && o.magi ? 372 : 330, f(h) - 134, false])); return {}; },
  // Nobody ever asks her how she is.
  reactor(s, w, h, o) {
    const F = f(h), c = w / 2, tied = on(o, 'christmas'); // a heart for her, stuck on with tape, or tied to the ribbon that hangs there at Christmas
    if (free(o, ...RIBS, 'newyear', 'kings', 'martin', 'easter', 'midsummer', 'fireworks', 'meteors', 'pirate', 'stars', 'harvest')) s.at(c - 2, tied ? 154 : 122, tied ? .92 : 1, -.05, 1, () => { s.shape('M0 34C-46 8 -40 -34 -16 -32C-6 -31 -1 -23 0 -18C1 -23 6 -31 16 -32C40 -34 46 8 0 34Z', RED, { ink: .9 }); write(s, 'FOR YOU', 0, -5, 8.4, WHITE, .75); if (!tied) s.shape(box(-9, -42, 18, 11, 1), 'rgba(255,250,225,.85)', { ink: .35, inkColor: '#b9a88a' }); });
    if (on(o, 'harvest')) return {}; const x = on(o, 'shamrock', 'easter') ? c : c + 30; s.shape(`M${x - 34} ${F - 28}L${x + 34} ${F - 28}Q${x + 30} ${F - 21} ${x + 16} ${F - 21}L${x - 16} ${F - 21}Q${x - 30} ${F - 21} ${x - 34} ${F - 28}Z`, WHITE, { ink: .7 }); s.shape(`M${x - 22} ${F - 28}L${x + 22} ${F - 28}L${x + 22} ${F - 50}Q${x + 14} ${F - 55} ${x + 6} ${F - 54}L${x - 22} ${F - 38}Z`, '#f7d9a0', { ink: .8 }); s.mark(`M${x - 18} ${F - 35}L${x + 20} ${F - 38}`, '#d8434a', 1.3); s.shape(`M${x - 23} ${F - 37}L${x + 5} ${F - 55}Q${x + 16} ${F - 58} ${x + 23} ${F - 52}L${x + 22} ${F - 44}Q${x + 17} ${F - 40} ${x + 13} ${F - 45}Q${x + 8} ${F - 49} ${x + 3} ${F - 43}Q${x - 3} ${F - 38} ${x - 8} ${F - 41}Q${x - 14} ${F - 42} ${x - 23} ${F - 37}Z`, ROSE, { ink: .6 });
    s.shape(box(x + 9, F - 75, 6, 19, 1), GOLD, { ink: .5 }); s.shape(`M${x + 12} ${F - 90}q5.500 8 0 13q-5.500 -5 0 -13Z`, '#ffb52e', { ink: .45 }); return { flames: [[x + 12, F - 82, 34, '255,190,96']] };
  },
  workshop(s, w, h, o) {
    const F = f(h); s.pen([[w - 92, F - 96], [w - 78, F - 148]], .9, .7, '#8a5a3a'); s.at(w - 57, F - 146, .92, .12, 1, () => signal(s, 'A'));
    // What does one give a ship? A can of the good oil.
    if (free(o, 'christmas', 'newyear', 'meteors') && !on(o, 'birthday')) s.at(w * .5, F - 88, 1.12, 0, 1, () => {
      s.tube('M-21 -9Q-47 -11 -40 -32Q-34 -45 -14 -37', 5, '#c9d3dc', { ink: .6 }); s.tube('M4 -45Q30 -48 58 -76', 5, '#c9d3dc', { ink: .6 }); s.shape('M-28 0Q-31 -15 -23 -24L-8 -46Q0 -52 8 -46L23 -24Q31 -15 28 0Z', '#7cc7a4', { ink: .9 }); s.line('M-28 -11Q0 -5 28 -11', .45); s.mark('M-15 -25L-6 -39', '#c4ecd9', 1.6);
      bow(s, 0, -25, .8, RED); s.shape('M69 -69Q76 -58 69 -54Q62 -58 69 -69Z', GOLD, { ink: .5 });
    }); return {};
  },
  hull(s, P, o) {
    const w = P.width, G = P.by.garden, C = P.by.chapel, L = '#cdbfa8', mx = G.x + G.w / 2, mast = [-338, -394], head = [mx, -486], port = [C.x - 46, C.y + C.h * .43 + 4], star_ = [C.x + C.w + 46, C.y + C.h * .43 + 4];
    s.pen([[-462, 96], [-572, 128]], 1.3, .9, '#c9822f'); s.pen([[w + 622, 640], [w + 672, 584]], 1.3, .9, '#c9822f'); hoist(s, mast, [-560, -270], [-570, 126], 'YPPAH', 2.25, L); hoist(s, star_, [w + 560, -150], [w + 672, 584], 'THANK YOU', 2.25, L);
    if (free(o, ...RIBS, 'newyear', 'kings', 'easter', 'meteors', 'martin', 'stars', 'halloween')) hat(s, w + 238, 98, 1.7, .12, RED, WHITE);
    // something else sits on the dome today, so she wears the rest from her keel to her nose
    if (!free(o, ...DOME)) { hoist(s, [30, 1462], [1200, 1610], [w + 400, 1262], 'HAPPY BIRTHDAY DEAR ARK', 2.25, L); return {}; }
    // her own colours at the top
    s.pen([[mx, -300], [mx, -628]], 1.4, 1, '#d9d3c4'); s.shape(circle(mx, -634, 9), GOLD, { ink: .8 });
    const d = `M${mx + 4} -618C${mx + 50} -640 ${mx + 88} -596 ${mx + 176} -620L${mx + 172} -516C${mx + 92} -492 ${mx + 52} -536 ${mx + 4} -514Z`; s.shape(d, NAVY, { ink: 0 }); s.clip(d, () => { s.shape(`M${mx} -640L${mx + 36} -640L${mx + 36} -480L${mx} -480Z`, RED, { ink: .4 }); s.mark(`M${mx + 40} -528C${mx + 70} -548 ${mx + 100} -506 ${mx + 180} -532`, CREAM, 3); s.shape(star(mx + 104, -572, 32, .46), GOLD, { ink: .7 }); }); s.shape(d, null, { ink: 1.1, cover: false });
    hoist(s, mast, [500, -440], head, '     BIRTHDAY', 2.25, L); hoist(s, head, [1720, -392], port, 'DEAR ARK', 2.25, L); return { lamps: [[mx, -634, '#ffe08a', 5]] };
  },
};
