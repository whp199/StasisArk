// Mid-Autumn: lanterns, cakes that look like full moons, and a moon of their own, because there
// is none out here. It is made of paper and hangs on a string, and nobody minds.

import { WHITE, box, circle, smooth, star } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { along, crowns, dot, glass, skyline } from './hearts.js';
import { blank, bumps, lantern, ribbon, wishes } from './lunar.js';

const MOON = '#ffeaa8', DIM = '#dfae55', CREAM = '#fff8e6', GOLD = '#ffcf52', AMBER = '#d9942a', RED = '#e0454a', CRUST = '#c98440', WOOD = '#8a5a3a', NIGHT = '#2c3a78', LEAF = '#3f9a5a', PEEL = '#c5da62';
const COLORS = ['#f58a3c', '#3fa58a', '#ef7396', '#8a68c8'], GLOWS = ['255,170,90', '150,235,190', '255,160,180', '200,170,255'];
const f = h => h - FLOOR, oval = (x, y, a, b) => `M${x - a} ${y}A${a} ${b} 0 1 0 ${x + a} ${y}A${a} ${b} 0 1 0 ${x - a} ${y}Z`;
const hung = (s, x, y, r, i, up = 12) => lantern(s, x, y, r, { up, c: COLORS[i % 4], glow: GLOWS[i % 4] });

// ---- the moon and its rabbit -----------------------------------------------------------------------
// One can see the string and the tape. The rabbit has been on the moon for two thousand years, so it had to be on this one too.
export function paperMoon(s, x, y, r, up = 20) {
  if (up) s.line(`M${x} ${y - r - up}L${x} ${y - r * .9}`, .7, '#e8dcb8');
  s.at(x, y, r / 100, 0, 1, () => {
    s.shape(circle(0, 0, 100), MOON, { ink: 1 }); for (const [a, b, c] of [[-66, -36, 14], [-76, 14, 9], [64, -46, 12], [78, 2, 8], [22, -72, 10], [70, 46, 13], [-34, 84, 8]]) s.flat(circle(a, b, c), '#f8d683');
    const cut = d => dot(s, d, DIM); cut('M-54 68C-64 42 -54 12 -30 8C-8 4 4 20 4 44C4 56 2 64 -2 68Z'); cut(circle(-56, 54, 9)); cut(oval(-20, -12, 21, 19)); cut(ribbon([[-26, -24], [-38, -48], [-58, -60]], t => 4 + 5 * Math.sin(Math.PI * t))); cut(ribbon([[-14, -28], [-18, -54], [-30, -76]], t => 4 + 5 * Math.sin(Math.PI * t))); cut(ribbon([[-14, 20], [10, 8], [38, -4]], t => 8 - 3 * t));
    cut(ribbon([[44, -38], [42, 0], [40, 36]], t => t < .55 ? 2.6 : 5.4)); cut('M16 28L66 28C64 48 56 54 50 57L55 68L27 68L32 57C26 54 18 48 16 28Z'); dot(s, circle(-10, -14, 3), MOON); dot(s, 'M20 33L62 33L61 38L21 38Z', MOON);
    if (up) s.at(0, -90, 1, -.12, 1, () => s.shape(box(-19, -8, 38, 16, 2), '#fffdf4', { ink: .35 }));
  }); return [x, y, r * 1.8, '190,160,90'];
}
// A rabbit of white paper strips with a light in its belly. The big one has wheels and comes along on a string. It looks to the left; y is the ground.
export function rabbit(s, x, y, k = 1, { wheels, hat, bare, look = 1 } = {}) {
  s.at(x, y, k, 0, look, () => {
    if (wheels) { s.pen([[-42, -13], [-66, -4], [-84, 0], [-98, -3]], .8, .8, RED); for (const q of [-26, 26]) { s.shape(circle(q, -9, 9), RED, { ink: .7 }); s.shape(circle(q, -9, 3.4), GOLD, { ink: .35 }); } s.shape(box(-46, -20, 92, 9, 3), WOOD, { ink: .7 }); }
    s.at(0, wheels ? -18 : 0, 1, 0, 1, () => {
      const body = 'M-30 0C-40 -22 -20 -48 8 -48C36 -48 50 -22 42 0Z'; if (bare) { s.line(body, 1.1, '#b98a3e'); s.line('M-12 0C-18 -20 -8 -42 2 -48M8 0C4 -20 6 -36 8 -48M27 0C30 -20 22 -40 14 -48M-35 -16L45 -16M-24 -34L38 -34', .8, '#c99a4a'); s.shape('M22 -46C36 -40 48 -20 42 0L28 0C31 -18 28 -34 22 -46Z', CREAM, { ink: .6 }); }
      else { s.shape(bumps(45, -15, 8, 8, 7, 1.35), WHITE, { ink: .6 }); s.shape(body, CREAM, { ink: .85 }); s.flat(oval(6, -20, 26, 19), '#ffe7a0'); s.line('M-18 -14l3 6M-6 -16l2 6M6 -16l1 6M18 -16l-1 6M30 -14l-2 6M-12 -26l3 6M0 -28l2 6M12 -28l0 6M24 -26l-2 6M36 -24l-2 5M6 -40l1 5M18 -39l-1 5M28 -35l-2 5', .35, '#d3a868'); for (const q of [-24, -9]) s.shape(`M${q - 8} 0C${q - 9} -10 ${q + 8} -10 ${q + 8} 0Z`, WHITE, { ink: .5 }); }
      for (const [way, pink] of [[[[-28, -66], [-35, -86], [-32, -106]], [[-29.5, -72], [-34, -86], [-32.5, -99]]], [[[-12, -68], [-7, -88], [2, -104]], [[-11, -74], [-7, -87], [-.5, -98]]]]) { s.shape(ribbon(way, t => 3 + 6.4 * Math.sin(Math.PI * (.12 + .84 * t))), WHITE, { ink: .7 }); dot(s, ribbon(pink, t => 3.2 * Math.sin(Math.PI * (.1 + .86 * t))), '#ffb3c0'); }
      s.shape('M-46 -48C-48 -66 -34 -74 -21 -74C-6 -74 4 -62 2 -48C0 -34 -12 -28 -22 -28C-34 -28 -45 -36 -46 -48Z', WHITE, { ink: .85 }); for (const q of [-33, -13]) { dot(s, oval(q, -52, 2.9, 3.9), '#a8283c'); dot(s, circle(q - .9, -53.6, 1), WHITE); } for (const q of [-39, -6]) s.flat(oval(q, -43, 4.6, 3), '#ffc2c8'); dot(s, 'M-26 -46.5L-20 -46.5L-23 -43.4Z', '#ef7396'); s.line('M-28 -40.5Q-24 -37.6 -23 -42Q-22 -37.6 -18 -40.5', .45);
      if (!bare) { s.shape('M-36 -31C-24 -24 -12 -25 -4 -32L-2 -27C-12 -20 -26 -19 -37 -26Z', RED, { ink: .5 }); s.shape(circle(-23, -22, 4.4), GOLD, { ink: .45 }); }
      // half a pomelo peel makes a good hat
      if (hat) { s.shape('M-43 -61C-46 -84 -28 -91 -20 -91C-8 -91 3 -82 1 -61L-5 -54L-12 -64L-21 -55L-30 -64L-37 -54Z', PEEL, { ink: .75 }); s.line('M-21 -89C-22 -80 -21 -72 -21 -66M-27 -88C-35 -82 -37 -72 -37 -64M-14 -88C-7 -82 -4 -72 -5 -64', .3, '#8fa53a'); s.shape('M-21 -91C-18 -101 -8 -102 -3 -98C-8 -92 -14 -90 -21 -91Z', LEAF, { ink: .5 }); }
    });
  }); return [x + 6 * k * look, y - (wheels ? 38 : 20) * k, 70 * k, '255,220,140'];
}

// ---- lanterns, cakes, fruit ----------------------------------------------------------------------------
// The star in a hoop that children carry through the streets of Vietnam.
export function starLantern(s, x, y, r, up = 14) {
  if (up) s.line(`M${x} ${y - r - up}L${x} ${y - r}`, .5, WOOD); hoop(s, x, y, r); s.shape(star(x, y, r * .98, .44), '#ff6a55', { ink: .8 }); s.shape(star(x, y, r * .56, .44), GOLD, { ink: .45, inkColor: '#c0392f' }); let d = ''; for (let i = 0; i < 5; i++) { const a = i * 1.2566 - 1.5708; d += `M${x} ${y}L${x + Math.cos(a) * r * .92} ${y + Math.sin(a) * r * .92}`; } s.line(d, .35, '#c0392f'); return [x, y, r * 1.6, '255,190,90'];
}
function hoop(s, x, y, r, k = 1) { s.line(circle(x, y, r), 2.6 * k); s.line(circle(x, y, r), 1.3 * k, GOLD); for (const q of [-1, 1]) { const a = x + q * r * .56, b = y + r * .84; s.line(`M${a} ${b}l${q * r * .05} ${r * .22}`, .5 * k, RED); s.shape(`M${a} ${b + r * .2}l${q * r * .1} 0l${q * r * .1} ${r * .42}l${-q * r * .28} 0Z`, RED, { ink: .5 * k }); } }
function mooncake(s, x, y, r) {
  const t = y - r * .62, b = r * .42; s.shape(`M${x - r} ${t}L${x - r * .97} ${y - b * .5}C${x - r * .6} ${y + b * .75} ${x + r * .6} ${y + b * .75} ${x + r * .97} ${y - b * .5}L${x + r} ${t}Z`, CRUST, { ink: .65 }); s.line([-.6, -.2, .2, .6].map(q => `M${x + q * r} ${t + b * 1.15}l0 ${r * .3}`).join(''), .35, '#9a5a24');
  s.shape(bumps(x, t, r * .97, b, 14, 1.12), '#ffcf86', { ink: .55 }); if (r < 15) return s.line(oval(x, t, r * .5, b * .42), .4, '#c07a34'); s.line(oval(x, t, r * .72, b * .66), .4, '#c07a34'); let d = ''; for (let i = 0; i < 6; i++) { const a = i * 1.0472; d += oval(x + Math.cos(a) * r * .36, t + Math.sin(a) * b * .32, r * .15, b * .15); } dot(s, d + oval(x, t, r * .13, b * .14), '#c07a34');
}
// Cut in two one sees why it is called a mooncake: the yolk inside.
function half(s, x, y, r) { s.shape(`M${x - r} ${y}L${x - r} ${y - r * .84}Q${x - r} ${y - r} ${x - r * .84} ${y - r}L${x + r * .84} ${y - r}Q${x + r} ${y - r} ${x + r} ${y - r * .84}L${x + r} ${y}Z`, '#eab05e', { ink: .65 }); dot(s, box(x - r * .82, y - r * .84, r * 1.64, r * .7, r * .1), '#7a4527'); dot(s, circle(x, y - r * .49, r * .31), '#ffb63e'); dot(s, circle(x - r * .1, y - r * .59, r * .08), '#fff0b8'); }
function plate(s, x, y, w) { s.shape(`M${x - w * .16} ${y}L${x + w * .16} ${y}L${x + w * .1} ${y - 6}L${x - w * .1} ${y - 6}Z`, WHITE, { ink: .5 }); s.shape(`M${x - w / 2} ${y - 14}L${x + w / 2} ${y - 14}C${x + w * .4} ${y - 1} ${x - w * .4} ${y - 1} ${x - w / 2} ${y - 14}Z`, '#f2f6ff', { ink: .55 }); }
function heap(s, x, y, r) { plate(s, x, y, r * 4.7); for (const [a, b] of [[-1, 0], [1, 0], [0, 1]]) mooncake(s, x + a * r * 1.02, y - 13 - b * r * .86, r); }
// Upright, and somebody could not wait.
function bitten(s, x, y, r) {
  const cake = bumps(x, y, r, r, 14, 1.12), gap = (q, z = '') => z + circle(x + r * .74, y - r * .74, r * .42 + q) + circle(x + r * 1.08, y - r * .08, r * .36 + q), rest = `M${x - r * 2} ${y - r * 2}L${x + r * 2} ${y - r * 2}L${x + r * 2} ${y + r * 2}L${x - r * 2} ${y + r * 2}Z`;
  s.clip(gap(0, rest), () => { s.shape(cake, '#ffcf86', { ink: .9 }); s.line(circle(x, y, r * .78) + bumps(x, y, r * .34, r * .34, 6, 1.75), .5, '#c07a34'); dot(s, circle(x, y, r * .13), '#c07a34'); s.clip(cake, () => { dot(s, gap(r * .3), '#8a4a26'); dot(s, gap(2.6)); }); });
}
export function pomelo(s, x, y, r, lean = 0) { s.at(x, y - r * .92, r / 20, lean, 1, () => { s.shape('M0 -23C7 -22 20 -4 19 7C16 24 -16 24 -19 7C-20 -4 -7 -22 0 -23Z', PEEL, { ink: .7 }); s.mark('M-11 2C-11 -5 -7 -10 -4 -13', '#f2f8c4', .8); s.shape('M0 -22C3 -32 13 -34 18 -30C14 -23 7 -20 0 -22Z', LEAF, { ink: .5 }); }); }
function teapot(s, x, y, k = 1) { s.at(x, y, k, 0, 1, () => { s.line('M14 -16C28 -18 26 -2 13 -5', 1.1, '#3f6fc4'); s.shape('M-14 -14L-27 -21L-25 -24L-12 -19Z', '#dfe9fa', { ink: .55 }); s.shape('M-16 -10C-16 -22 16 -22 16 -10C16 -3 10 0 0 0C-10 0 -16 -3 -16 -10Z', '#f4f8ff', { ink: .7 }); s.shape('M-9 -18C-6 -23 6 -23 9 -18Z', '#3f6fc4', { ink: .5 }); s.shape(circle(0, -24, 2.4), GOLD, { ink: .4 }); s.line('M-9 -8q4 -5 8 0t8 0', .55, '#3f6fc4'); }); }
// Osmanthus: small and golden, and one smells it before one sees it.
function osmanthus(s, way) {
  s.pen(way, 1.6, .5, WOOD); const p = smooth(way, 8), n = p.length - 1; for (let i = 4; i <= n; i += 4) { const [x, y] = p[i], [a, b] = p[i - 1], t = Math.atan2(y - b, x - a), q = i % 8 ? 1 : -1; s.at(x, y, 1 - i / n * .25, t + q * .9, 1, () => s.shape('M0 0C6 -9 20 -10 27 -3C20 5 7 6 0 0Z', q > 0 ? LEAF : '#58b06a', { ink: .5 })); s.shape([0, 1, 2, 3, 4].map(j => circle(x - 4 + Math.cos(j * 1.256 + i) * 5.4, y - q * 5 + Math.sin(j * 1.256 + i) * 5, 3.3)).join(''), '#ffc53d', { ink: .3, inkColor: AMBER }); }
}
// From new to full and back again: the lit part of the moon. p goes from 0 to 1, side says where the light comes from.
function lit(x, y, r, p, side) { const q = side > 0 ? 1 : 0; return `M${x} ${y - r}A${r} ${r} 0 0 ${q} ${x} ${y + r}A${Math.max(.1, Math.abs(1 - 2 * p) * r)} ${r} 0 0 ${p < .5 ? 1 - q : q} ${x} ${y - r}Z`; }
function lotus(s, x, y, r) { for (const [a, k, c] of [[-1.15, 1, '#f29ab4'], [1.15, 1, '#f29ab4'], [-.6, 1.1, '#ffb7ca'], [.6, 1.1, '#ffb7ca'], [0, 1.15, '#ffd3de']]) s.at(x, y, r / 10 * k, a, 1, () => s.shape('M0 0C-6 -4 -5 -10 0 -14C5 -10 6 -4 0 0Z', c, { ink: .5 })); return [x, y - r * .9, r * 3, '255,190,110']; }

export const moon = {
  lounge(s, w, h) {
    const F = f(h), flames = []; flames.push(paperMoon(s, 414, 98, 70, 26)); osmanthus(s, [[610, 1], [572, 18], [540, 44], [508, 52], [478, 74]]); flames.push(starLantern(s, 86, 100, 50, 52));
    for (const [x, y, r, i] of [[186, 62, 19, 1], [272, 84, 30, 2], [770, 80, 31, 0], [858, 62, 21, 3]]) flames.push(hung(s, x, y, r, i, y - r * .9));
    heap(s, 872, F - 86, 21); flames.push(rabbit(s, 962, F + 46, 1.12, { wheels: true, hat: true })); pomelo(s, 218, F - 124, 15); pomelo(s, 248, F - 124, 12, .3); return { flames, taken: [[800, 1016]] };
  },
  galley(s, w, h) {
    const F = f(h), flames = [120, 230, 340].map((x, i) => hung(s, x, 31, 17, i, 16)); heap(s, 212, F - 146, 25); half(s, 299, F - 90, 13); pomelo(s, 412, F - 196, 17, -.1); pomelo(s, 446, F - 196, 14, .12);
    // the wooden mould that gives the cakes their flower
    s.at(446, 58, 1, .12, 1, () => { s.shape('M-5 -44L5 -44L7 -18L-7 -18Z', '#b97b45', { ink: .6 }); s.shape(circle(0, 2, 24), '#c98a4e', { ink: .8 }); s.shape(bumps(0, 2, 15, 15, 8, 1.3), '#8f5a2c', { ink: .5 }); dot(s, bumps(0, 2, 5, 5, 5, 1.7), '#dca566'); });
    s.shape(`M34 ${F - 71}L352 ${F - 71}L352 ${F - 28}Q343 ${F - 20} 334 ${F - 28}${Array.from({ length: 16 }, (_, i) => `T${334 - (i + 1) * 18.75} ${F - 28}`).join('')}L34 ${F - 28}Z`, NIGHT, { ink: .7 }); [.18, .5, .8, 1, .8, .5, .18].forEach((p, i) => { const x = 58 + i * 45, y = F - 51; dot(s, circle(x, y, 13), '#3d4d92'); dot(s, lit(x, y, 13, p, i < 3 ? 1 : -1), MOON); }); return { flames };
  },
  garden(s, w, h, o) {
    const flames = [], C = crowns(w, h, o.season); flames.push(paperMoon(s, w * .628, 106, 78, 16)); C.forEach(([x, y, k], i) => { for (const [a, b, r] of i % 2 ? [[-.45, 10, 17], [.5, 2, 14]] : [[0, 16, 19]]) if (glass(w, h, x + a * k) < y + b - r * 3) flames.push(hung(s, x + a * k, y + b, r, i * 2 + (a > 0), 14)); });
    for (const [x, r] of [[636, 13], [712, 11], [792, 13]]) flames.push(lotus(s, x, h - 24, r)); const X = w * .63 + 66, Y = h - 42; pomelo(s, X - 46, Y, 13, -.1); teapot(s, X - 16, Y, .9); heap(s, X + 26, Y, 12); flames.push(rabbit(s, 1196, h - 4, .62, { look: -1 }), rabbit(s, 1152, h - 4, .44, { look: -1 }));
    if (o.lantern) flames.push(...wishes(s, w, h, Math.min(o.lantern, 44), [[610, 1150, 34, 62, 10, .92], [1400, 1540, 56, 104, 4, .92], [200, 560, 90, 150, 7, .85], [1580, 1880, 100, 160, 7, .85], [440, 1180, 24, 110, 16, .46]], ['#ffb45c', '#ffa3b4', '#9ad9bb', '#ffd35c']));
    if (o.lantern === undefined) return { flames }; blank(s, 1452, h - 3); return { flames, hot: { lanterns: o.lantern ? [590, 18, 590, 74] : [1418, h - 62, 100, 62] } };
  },
  // The round window looks at the moon now, wherever the ship is.
  library(s, w, h) { const mid = h * .47, flames = [paperMoon(s, w / 2, 118, 65, 0)]; for (let i = 0; i < 6; i++) flames.push(hung(s, 32 + i * (w - 64) / 5, mid + 32, 11, i, 6)); return { flames }; },
  bridge(s, w, h) { const F = f(h), flames = [hung(s, 66, 72, 17, 1, 24), hung(s, 398, 88, 15, 2, 20)]; bitten(s, 312, F - 122, 25); for (const [a, b] of [[344, -100], [351, -99], [347, -104]]) dot(s, circle(a, F + b, 1.7), CRUST); return { flames }; },
  // This one still needs its paper.
  workshop(s, w, h) { const F = f(h); rabbit(s, 306, F - 88, .92, { bare: true }); s.shape(`M196 ${F - 106}L222 ${F - 106}L220 ${F - 88}L198 ${F - 88}Z`, WHITE, { ink: .6 }); s.line(`M197 ${F - 100}l24 0`, .5, '#5a86d6'); s.pen([[212, F - 106], [224, F - 134]], .9, .8, '#b97b45'); for (const [x, a] of [[158, -.1], [168, .16], [178, -.05]]) s.at(x, F - 91, 1, a, 1, () => s.shape(box(-16, -3, 32, 5, 1), CREAM, { ink: .4 })); return {}; },
  reactor(s, w) { return { flames: [36, w - 60].map((x, i) => hung(s, x, 112, 19, i, 20)) }; },
  radio(s) { return { flames: [hung(s, 181, 52, 21, 0, 32)] }; },
  // On the roof of the radio tower somebody has caught the moon, and the star on her nose has got a hoop.
  hull(s, P) {
    const S = skyline(P), lamps = [], up = (x, y, a, q) => [x + Math.sin(a) * q, y - Math.cos(a) * q]; s.pen([[2, -330], [70, -500], [210, -610], [330, -636], [418, -622]], 3.4, 1.2, WOOD); s.shape(circle(24, -384, 13), GOLD, { ink: .8 }); const [x, y] = paperMoon(s, 424, -462, 138, 22); lamps.push([x, y, '#b89a5c', 22]); rabbit(s, -30, -300, 1.08, { look: -1 });
    let rope = ''; const at = []; along(S.dome, 122, (x, y, a, i) => { const [X, Y] = up(x, y, a, 104); at.push([X, Y, x, y]); }, .36, .9); at.forEach(([X, Y, x, y], i) => { if (!(i % 4)) { s.pen([[x, y], [X, Y - 10]], 2.2, 1.6, WOOD); s.shape(circle(X, Y - 14, 8), GOLD, { ink: .8 }); } if (i) { const [A, B] = at[i - 1]; rope += `${rope ? '' : `M${A} ${B}`}Q${(A + X) / 2} ${(B + Y) / 2 + 16} ${X} ${Y}`; } }); s.line(rope, 1, WOOD);
    at.forEach(([X, Y], i) => { if (i % 4) { const c = (i + (i >> 2) * 2) % 4; hung(s, X, Y + 42, 32, c, 10); lamps.push([X, Y + 42, ['#ffb060', '#8fe8c0', '#ff9db4', '#c8aaff'][c], 5]); } }); hoop(s, P.width + 236, 142, 92, 1.5); along(S.nose, 210, (x, y, a, i) => { s.pen([[x - 6, y], [x + 38, y - 14]], 2, 1.6, WOOD); hung(s, x + 38, y + 34, 28, i, 18); lamps.push([x + 38, y + 34, ['#ffb060', '#8fe8c0', '#ff9db4'][i % 3], 5]); }, .3, .92); return { lamps };
  },
};
