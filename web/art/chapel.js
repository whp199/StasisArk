// The chapel on the upper deck. Small and Catholic, as on the sister ship: an altar and
// the red lamp, Our Lady with candles before her, the Divine Mercy, and the Church's
// year in the colour of the cloth. What day it is comes from stasisark/church.py.

import { WHITE, box, circle, twinkle, petals, mix, dice, write } from './sketch.js';
import { FLOOR, wood } from './parts.js';

const GOLD = '#e0ae48', STONE = '#f2e6cf', SKIN = '#ffe3cf', VAULT = '#33438c', BROWN = '#8a5a3a';
export const CLOTH = { violet: '#7d58b4', rose: '#ef9fb6', white: '#fdf4dd', red: '#cf4040', green: '#4c9c66' };
// The room is a pointed arch. The hull builds its roof round the same line.
export const ogive = (w, h) => `M0 ${h}L0 ${h * .43}C${w * .02} ${h * .2} ${w * .25} ${h * .05} ${w / 2} 0C${w * .75} ${h * .05} ${w * .98} ${h * .2} ${w} ${h * .43}L${w} ${h}Z`;
const arch = (x, y, w, h) => `M${x - w / 2} ${y}L${x - w / 2} ${y - h * .56}C${x - w / 2} ${y - h * .8} ${x - w * .2} ${y - h * .94} ${x} ${y - h}C${x + w * .2} ${y - h * .94} ${x + w / 2} ${y - h * .8} ${x + w / 2} ${y - h * .56}L${x + w / 2} ${y}Z`;

export function chapel(s, w, h, _, o = {}) {
  const f = h - FLOOR, c = w / 2, cloth = CLOTH[o.colour] || CLOTH.green, room = ogive(w, h), flames = [], r = dice(1531);
  // No flowers by the altar while the wreath stands there, and none where the cloth is violet (Lent, All Souls). The rose Sunday and the feasts in Lent have them, the Last Supper too, and Palm Sunday has its branches.
  const palm = o.season === 'lent' && o.colour === 'red', bloom = !o.wreath && o.colour !== 'violet';
  const empty = o.bare || o.season === 'triduum', shown = o.veiled === 'images';      // empty: the tabernacle, from the evening of the Last Supper to the Easter Vigil. shown: after the Good Friday liturgy the cross is uncovered again, between four candles
  const lit = (x, y, k = 1, glow = 34, rgb = '255,196,96') => { flame(s, x, y, k); flames.push([x, y - 3 * k, glow, rgb]); };
  s.shape(room, STONE);
  s.clip(room, () => {
    // walls of pale stone, and a painted heaven over them
    for (let y = h * .44, k = 0; y < f; y += 26, k++) { s.line(`M0 ${y}L${w} ${y}`, .16, '#cdb98f'); for (let x = k % 2 ? 24 : 0; x < w; x += 48) s.line(`M${x} ${y}l0 26`, .16, '#cdb98f'); }
    s.flat(`M0 0L${w} 0L${w} ${h * .5}C${w * .82} ${h * .33} ${w * .66} ${h * .3} ${c} ${h * .3}C${w * .34} ${h * .3} ${w * .18} ${h * .33} 0 ${h * .5}Z`, VAULT);
    for (let i = 0; i < 46; i++) { const x = r() * w, y = 14 + r() * h * .33, d = Math.abs(x - c) / c; if (y > h * (.27 + d * d * .16) || Math.abs(x - c) < 74) continue; s.flat(twinkle(x, y, 3.4 + r() * 4), '#ffd98a'); }
    s.line(`M0 ${h * .5}C${w * .18} ${h * .33} ${w * .34} ${h * .3} ${c} ${h * .3}C${w * .66} ${h * .3} ${w * .82} ${h * .33} ${w} ${h * .5}`, .9, GOLD); for (const q of [-1, 1]) s.line(`M${c} 0C${c + q * w * .13} ${h * .08} ${c + q * w * .23} ${h * .18} ${c + q * w * .26} ${h * .32}`, .7, GOLD);
    // floor: old tiles, and two steps up to the altar
    s.flat(`M0 ${f}L${w} ${f}L${w} ${h}L0 ${h}Z`, '#a8745a'); s.line(`M0 ${f}L${w} ${f}`, .7); for (let x = -40; x < w + 40; x += 44) s.line(`M${x + (c - x) * .16} ${f}L${x} ${h}`, .24, '#7a4c3c'); for (const y of [20, 42]) s.line(`M0 ${f + y}L${w} ${f + y}`, .24, '#7a4c3c');
    s.shape(box(c - 134, f + 8, 268, 14, 3), '#e3d3b2', { ink: .7 }); s.shape(box(c - 110, f - 5, 220, 15, 3), '#efe2c6', { ink: .7 });
  });
  window_(s, c, f - 116, 124, 160, o.night);

  // Our Lady in her niche, and before her the stand of little candles
  s.shape(arch(62, f - 56, 74, 128), '#8fb2e6', { ink: .8 }); s.shape(box(34, f - 60, 56, 10, 2), '#e3d3b2', { ink: .7 }); if (o.veiled) veil(s, 62, f - 60, 40, 100); else s.at(62, f - 60, 1, 0, 1, () => ourLady(s));
  const n = Math.min(15, o.candles || 0), cups = ['#d8434a', '#4a78c8', '#e0a040', '#d8434a', '#5aa37a'];
  for (const [x, y] of [[20, f + 16], [100, f + 16]]) s.shape(box(x, y - 58, 5, 58, 2), '#4a4652', { ink: .6 });
  for (let t = 0; t < 3; t++) { const y = f - 34 + t * 18; s.shape(box(14, y, 96, 5, 2), '#5d5866', { ink: .6 }); for (let i = 0; i < 5; i++) { const x = 25 + i * 18.6, k = t * 5 + i, on = [7, 2, 11, 5, 13, 0, 9, 4, 14, 6, 1, 10, 3, 12, 8].indexOf(k) < n; s.shape(`M${x - 5.5} ${y - 11}L${x + 5.5} ${y - 11}L${x + 4} ${y}L${x - 4} ${y}Z`, on ? mix(cups[(k * 3) % 5], '#fff2c0', .28) : mix(cups[(k * 3) % 5], '#cfc6bc', .5), { ink: .45 }); if (on) lit(x, y - 13, .74, 21); } }

  // the Divine Mercy, and under it the old book on its stand
  if (o.veiled) { frame(s, w - 70, f - 194, 66, 98); veil(s, w - 70, f - 98, 58, 90); } else { mercy(s, w - 70, f - 194); write(s, 'JESUS,', w - 64, f - 84, 7.2, '#7a4a2e', .55); write(s, 'I TRUST IN YOU', w - 60, f - 72, 7.2, '#7a4a2e', .55); }
  s.shape(`M${w - 50} ${f - 20}L${w - 34} ${f - 20}L${w - 30} ${f + 22}L${w - 54} ${f + 22}Z`, BROWN, { ink: .8 }); s.shape(`M${w - 72} ${f - 22}L${w - 12} ${f - 22}L${w - 18} ${f - 34}L${w - 66} ${f - 34}Z`, '#a9713f', { ink: .8 });
  s.shape(`M${w - 42} ${f - 31}C${w - 50} ${f - 38} ${w - 62} ${f - 38} ${w - 67} ${f - 34}L${w - 64} ${f - 50}C${w - 58} ${f - 54} ${w - 48} ${f - 53} ${w - 42} ${f - 47}C${w - 36} ${f - 53} ${w - 26} ${f - 54} ${w - 20} ${f - 50}L${w - 17} ${f - 34}C${w - 22} ${f - 38} ${w - 34} ${f - 38} ${w - 42} ${f - 31}Z`, WHITE, { ink: .7 }); s.line(`M${w - 42} ${f - 47}l0 16`, .4); for (const y of [-47, -43, -39]) { s.line(`M${w - 61} ${f + y}l14 1`, .18, '#6b6b80'); s.line(`M${w - 37} ${f + y + 1}l14 -1`, .18, '#6b6b80'); }

  // the altar
  if (o.bare) { s.shape(box(c - 74, f - 70, 148, 15, 3), '#d9c7a4', { ink: .9 }); s.shape(box(c - 62, f - 56, 124, 52, 2), '#e8dabb', { ink: .8 }); } else {
    s.shape(box(c - 68, f - 56, 136, 52, 2), cloth, { ink: .8 }); for (const x of [-58, 58]) s.mark(`M${c + x} ${f - 50}l0 42`, GOLD, .5); cross(s, c, f - 30, 13, GOLD, .7); s.mark(`M${c - 58} ${f - 9}l116 0`, GOLD, .5);
    let d = `M${c - 78} ${f - 70}L${c + 78} ${f - 70}L${c + 78} ${f - 54}`; for (let i = 0; i < 13; i++) d += `q-6 8 -12 0`; s.shape(d + 'Z', WHITE, { ink: .75 });
  }
  // the house of the Sacrament. While it is empty it stands open, and the lamp is out.
  s.shape(`M${c - 21} ${f - 70}L${c - 21} ${f - 100}C${c - 19} ${f - 111} ${c - 8} ${f - 115} ${c} ${f - 116}C${c + 8} ${f - 115} ${c + 19} ${f - 111} ${c + 21} ${f - 100}L${c + 21} ${f - 70}Z`, GOLD, { ink: .8 });
  if (empty) s.shape(box(c - 13, f - 98, 26, 26, 2), '#4a3a34', { ink: .6 }); else { s.shape(`M${c - 14} ${f - 71}L${c - 14} ${f - 98}L${c + 14} ${f - 98}L${c + 14} ${f - 71}Q${c + 7} ${f - 76} ${c} ${f - 71}Q${c - 7} ${f - 76} ${c - 14} ${f - 71}Z`, cloth, { ink: .55 }); cross(s, c, f - 86, 7, GOLD, .5); }
  if (o.veiled && !shown) veil(s, c, f - 116, 26, 46); else crucifix(s, c, f - 116);
  if (!o.bare || shown) for (const x of [-58, -40, 40, 58]) { const t = Math.abs(x) > 50 ? 34 : 27; s.shape(box(c + x - 6, f - 75, 12, 5, 2), GOLD, { ink: .5 }); s.shape(box(c + x - 3, f - 74 - t, 6, t, 1.5), '#fffbee', { ink: .5 }); lit(c + x, f - 79 - t, .8, 40); }
  if (bloom && !o.bare) for (const x of o.crib ? [-1] : [-1, 1]) (palm ? palms : flowers)(s, c + x * 92, f - 5, o.season, x);

  // the lamp that burns while the Sacrament is there
  const lx = c - 104, ly = f - 128; for (const x of [-8, 0, 8]) s.line(`M${lx + x} ${ly - 4}L${lx} ${ly - 40}`, .3, '#a87a2a'); s.line(`M${lx} ${ly - 40}L${lx} ${h * .11}`, .3, '#a87a2a'); s.shape(`M${lx - 10} ${ly - 8}L${lx + 10} ${ly - 8}C${lx + 11} ${ly + 8} ${lx + 6} ${ly + 16} ${lx} ${ly + 18}C${lx - 6} ${ly + 16} ${lx - 11} ${ly + 8} ${lx - 10} ${ly - 8}Z`, empty ? '#8a6a6a' : '#e23b3b', { ink: .7 }); s.shape(box(lx - 13, ly - 12, 26, 6, 2), GOLD, { ink: .6 }); s.shape(circle(lx, ly + 21, 3), GOLD, { ink: .5 }); if (!empty) lit(lx, ly - 14, .8, 58, '255,86,70');

  if (o.wreath) wreath(s, c - 114, f + 16, o.wreath, lit);
  if (o.crib) { const x = c + 121; s.shape(box(x - 41, f - 22, 82, 42, 2), '#fbf3df', { ink: .8 }); s.mark(`M${x - 35} ${f - 12}l70 0`, cloth, .8); s.at(x, f - 21, .88, 0, 1, () => crib(s, o.crib === 'child')); if (o.crib === 'child') flames.push([x - 4, f - 36, 52, '255,226,150']); if (o.kings) { s.shape(box(x - 116, f + 10, 88, 13, 2), '#fbf3df', { ink: .8 }); s.at(x - 72, f + 11, .92, 0, 1, () => magi(s)); } }
  if (o.paschal) { const x = c + 112; s.shape(`M${x - 13} ${f + 14}L${x + 13} ${f + 14}L${x + 4} ${f - 8}L${x + 4} ${f - 34}L${x - 4} ${f - 34}L${x - 4} ${f - 8}Z`, GOLD, { ink: .7 }); s.shape(box(x - 7, f - 118, 14, 86, 3), '#fffbee', { ink: .7 }); cross(s, x, f - 84, 10, '#cf4040', .8); s.line(`M${x - 3.4} ${f - 98}l3.4 -8l3.4 8M${x - 2.2} ${f - 100.6}l4.4 0M${x - 4.6} ${f - 60.6}l2.6 0C${x - 5.6} ${f - 64.6} ${x - 4.2} ${f - 69.6} ${x} ${f - 69.6}C${x + 4.2} ${f - 69.6} ${x + 5.6} ${f - 64.6} ${x + 2} ${f - 60.6}l2.6 0`, .36, '#cf4040'); lit(x, f - 123, 1.15, 62); }
  s.line(room, 1.4);
  const back = (t, y) => ({ x: w * t, y: h + y, pose: 'back', clip: true });
  return {
    spots: { seat: [back(.33, 114), back(.16, 116), back(.84, 116), back(.41, 74), back(.75, 74), back(.24, 72), back(.92, 72)], stand: [{ x: 30, y: f + 58, pose: 'back' }, { x: w - 28, y: f + 58, pose: 'back' }, back(.5, 96)], captain: back(.655, 128) },
    screens: {}, floor: f, front: 'pews', frontY: h + 140, flames, hot: { candles: [12, f - 56, 100, 76], rosary: [26, f - 186, 74, 124], book: [w - 76, f - 58, 68, 82] },
  };
}

export function pews(s, w, h) {
  const f = h - FLOOR; for (const [a, b] of [[14, w / 2 - 32], [w / 2 + 32, w - 14]]) { s.shape(box(a, f + 26, b - a, 52, 4), '#a9713f'); s.shape(box(a - 3, f + 20, b - a + 6, 10, 4), '#c08a52', { ink: .8 }); for (let x = a + 40; x < b - 20; x += 44) s.line(`M${x} ${f + 32}L${x} ${h}`, .3, '#6e4526'); for (const x of [a - 7, b - 9]) { s.shape(`M${x} ${h + 6}L${x} ${f + 22}C${x} ${f + 8} ${x + 16} ${f + 8} ${x + 16} ${f + 22}L${x + 16} ${h + 6}Z`, BROWN, { ink: .8 }); cross(s, x + 8, f + 34, 5, '#c08a52', .5); } }
}

// ---- what stands and hangs in it ----------------------------------------------------
function flame(s, x, y, k = 1) { s.shape(`M${x} ${y - 10 * k}C${x + 6 * k} ${y - 3 * k} ${x + 5 * k} ${y + 4 * k} ${x} ${y + 4 * k}C${x - 5 * k} ${y + 4 * k} ${x - 6 * k} ${y - 3 * k} ${x} ${y - 10 * k}Z`, '#ffc24a', { ink: .34 * Math.min(1, k + .2), inkColor: '#e0762a' }); s.flat(circle(x, y, 2.4 * k), '#fffbe0'); }
const cross = (s, x, y, r, color, width = 1) => s.line(`M${x} ${y - r}L${x} ${y + r}M${x - r * .68} ${y - r * .3}L${x + r * .68} ${y - r * .3}`, width, color);
function veil(s, x, y, w, h) { s.shape(`M${x - w / 2} ${y}L${x - w * .42} ${y - h * .8}C${x - w * .3} ${y - h} ${x + w * .3} ${y - h} ${x + w * .42} ${y - h * .8}L${x + w / 2} ${y}Q${x + w * .25} ${y - 5} ${x} ${y}Q${x - w * .25} ${y - 5} ${x - w / 2} ${y}Z`, CLOTH.violet, { ink: .8 }); for (const q of [-.2, .05, .28]) s.line(`M${x + w * q} ${y - h * .78}L${x + w * q * 1.25} ${y - 6}`, .3, '#573a86'); }

// The flood is over: the ark on the water, the dove with the olive twig, the bow in the clouds. (Genesis 8 and 9)
function window_(s, x, y, w, h, night) {
  const glass = arch(x, y, w, h), k = t => (night ? mix(t, '#24306e', .3) : t); s.shape(arch(x, y + 7, w + 18, h + 18), '#dcc89c', { ink: .8 }); s.shape(glass, k('#a8dcfa'), { ink: 1 });
  s.clip(glass, () => {
    s.flat(`M${x - 70} ${y - h}L${x + 70} ${y - h}L${x + 70} ${y - h * .62}C${x + 30} ${y - h * .5} ${x - 30} ${y - h * .5} ${x - 70} ${y - h * .62}Z`, k('#5d86dc')); for (let i = 0; i < 9; i++) { const a = -2.9 + i * .34; s.flat(`M${x} ${y - h * .7}L${x + Math.cos(a) * 80} ${y - h * .7 + Math.sin(a) * 80}L${x + Math.cos(a + .17) * 80} ${y - h * .7 + Math.sin(a + .17) * 80}Z`, k('#ffe9a0')); }
    for (const [i, q] of ['#e2584f', '#f5a04a', '#ffe06a', '#6fc07a', '#5a94e0', '#8f6fd0'].entries()) s.mark(`M${x - 58 + i * 5} ${y - 22}C${x - 52 + i * 5} ${y - 100 + i * 5} ${x + 52 - i * 5} ${y - 100 + i * 5} ${x + 58 - i * 5} ${y - 22}`, k(q), 1.25);
    s.flat(`M${x - 70} ${y - 40}Q${x - 52} ${y - 50} ${x - 35} ${y - 40}T${x} ${y - 40}T${x + 35} ${y - 40}T${x + 70} ${y - 40}L${x + 70} ${y}L${x - 70} ${y}Z`, k('#3f7fd0')); for (const q of [26, 11]) s.mark(`M${x - 60} ${y - q}q10 -8 20 0t20 0t20 0t20 0t20 0t20 0`, k('#a8dcfa'), .6);
    s.save().move(0, -15);
    s.shape(`M${x - 25} ${y - 38}L${x + 25} ${y - 38}L${x + 21} ${y - 54}L${x - 21} ${y - 54}Z`, k('#f2dcae'), { ink: .45 }); s.shape(`M${x - 28} ${y - 53}L${x} ${y - 66}L${x + 28} ${y - 53}Z`, k('#d8554c'), { ink: .45 }); s.shape(`M${x - 40} ${y - 39}L${x + 40} ${y - 39}C${x + 34} ${y - 14} ${x - 34} ${y - 14} ${x - 40} ${y - 39}Z`, k('#a8703c'), { ink: .5 }); s.flat(box(x - 5, y - 50, 10, 11, 1), k('#5a3a24')); s.restore();
    // lead between the panes
    for (const d of [`M${x - 70} ${y - h * .62}C${x - 30} ${y - h * .5} ${x + 30} ${y - h * .5} ${x + 70} ${y - h * .62}`, `M${x} ${y - h}L${x} ${y - h * .84}`, `M${x - 62} ${y - 58}L${x - 40} ${y - 50}`, `M${x + 62} ${y - 58}L${x + 40} ${y - 50}`]) s.line(d, .42, '#3a3a52');
    s.at(x, y - h * .7, 1, 0, 1, () => { s.shape('M-21 3C-13 -4 -6 -4 0 -1C2 -13 -4 -22 -15 -27C1 -28 12 -19 13 -5C18 -9 25 -7 25 -2C25 2 21 4 17 5C11 14 -3 16 -13 11C-19 12 -26 11 -30 8C-27 7 -23 5 -21 3Z', '#fffefa', { ink: .5 }); s.flat(circle(20, -3, 1.3), '#1b1a22'); s.line('M25 -1C31 0 35 3 38 7', .34, '#4a7a3a'); for (const [a, b] of [[31, -2], [36, 2], [33, 5]]) s.flat(circle(a, b, 2.6), '#5aa35a'); });
  });
  s.line(glass, 1);
}

// White veil, blue mantle, joined hands, twelve stars. (Revelation 12:1)
function ourLady(s) {
  for (let i = 0; i < 12; i++) { const a = -Math.PI * (i + .5) / 12; s.flat(twinkle(Math.cos(a) * 21, -80 + Math.sin(a) * 21, 3.4), '#ffcf4a'); }
  s.shape('M0 -96C-14 -96 -17 -84 -16 -72C-25 -56 -29 -24 -25 0L25 0C29 -24 25 -56 16 -72C17 -84 14 -96 0 -96Z', '#4a7fd6', { ink: .7 }); s.shape('M-8 -66C-13 -42 -13 -18 -11 0L11 0C13 -18 13 -42 8 -66Z', '#fffaf0', { ink: .5 });
  s.shape('M0 -95C-10 -95 -13.6 -87 -13 -78C-12.6 -70 -14 -64 -17 -58C-10 -60 -5 -62 0 -62C5 -62 10 -60 17 -58C14 -64 12.6 -70 13 -78C13.6 -87 10 -95 0 -95Z', WHITE, { ink: .5 }); s.shape('M0 -89C-6 -89 -8.4 -84 -8.2 -79C-8 -73 -4 -69.6 0 -69.6C4 -69.6 8 -73 8.2 -79C8.4 -84 6 -89 0 -89Z', SKIN, { ink: .34 }); s.line('M-5 -80q1.8 1.6 3.4 0M1.6 -80q1.8 1.6 3.4 0', .26); s.line('M-1.6 -75.6q1.6 1.2 3.2 0', .24, '#b85a52');
  s.shape('M-4.5 -51C-4 -58 -1.5 -63 0 -65C1.5 -63 4 -58 4.5 -51Z', SKIN, { ink: .42 }); s.mark('M-10 -43q10 3 20 0', GOLD, .5); s.line('M2 -52C6 -40 5 -28 1 -22', .22, '#a87a2a'); s.line('M1 -22l0 6M-1.4 -20l4.8 0', .22, '#a87a2a');
}

function frame(s, x, y, w, h) { s.shape(box(x - w / 2, y, w, h, 3), GOLD, { ink: .9 }); s.shape(box(x - w / 2 + 6, y + 6, w - 12, h - 12, 1), '#2f2744', { ink: .5 }); }
// After the picture Saint Faustina asked for: one hand blessing, one at the heart, and from the heart the red ray and the pale one.
function mercy(s, x, y) {
  frame(s, x, y, 66, 98);
  s.clip(box(x - 27, y + 6, 54, 86, 1), () => s.at(x, y + 88, 1, 0, 1, () => {
    s.flat(circle(0, -66, 12), '#f3d58a'); s.shape('M-9 -52C-14 -32 -16 -12 -15 6L15 6C16 -12 14 -32 9 -52C4 -56 -4 -56 -9 -52Z', '#fffaf0', { ink: .5 });
    s.shape('M-8 -50C-16 -48 -19 -56 -17 -64L-12 -64C-12 -58 -10 -56 -6 -55Z', '#fffaf0', { ink: .45 }); s.shape(circle(-14.4, -66, 2.8), SKIN, { ink: .35 });
    s.shape('M-7.5 -56C-10 -68 -6 -76 0 -76C6 -76 10 -68 7.5 -56C5 -53 -5 -53 -7.5 -56Z', '#7a4a2e', { ink: .4 }); s.flat('M-4.6 -64C-5 -71 5 -71 4.6 -64C4.4 -58 2 -55 0 -55C-2 -55 -4.4 -58 -4.6 -64Z', SKIN); s.flat('M-4 -61C-3 -56 -1.4 -53.6 0 -53C1.4 -53.6 3 -56 4 -61C2 -59.4 -2 -59.4 -4 -61Z', '#7a4a2e'); s.line('M-3 -65q1.1 .9 2.2 0M.8 -65q1.1 .9 2.2 0', .2);
    s.flat('M-1 -42L-27 4L-9 4Z', '#e8564e'); s.flat('M1 -42L9 4L27 4Z', '#dcecff'); s.shape('M10 -50C15 -46 10 -41 2 -41L1 -44C6 -45 7 -47 6 -51Z', '#fffaf0', { ink: .4 }); s.shape(circle(1.4, -42.6, 2.6), SKIN, { ink: .32 });
  }));
}
function crucifix(s, x, y) {
  s.shape(box(x - 9, y - 4, 18, 6, 2), GOLD, { ink: .5 }); s.tube(`M${x} ${y - 4}L${x} ${y - 47}`, 6.4, '#6e4526', { ink: .5 }); s.tube(`M${x - 17} ${y - 36}L${x + 17} ${y - 36}`, 6.4, '#6e4526', { ink: .5 });
  s.mark(`M${x - 15.5} ${y - 37}L${x} ${y - 33}L${x + 15.5} ${y - 37}`, SKIN, .5); s.mark(`M${x} ${y - 33}L${x} ${y - 9}`, SKIN, .72); s.mark(`M${x - .6} ${y - 21}l1.2 1.4`, WHITE, 1.15); s.shape(circle(x + .8, y - 39.6, 3.3), SKIN, { ink: .28 });
}

// Four candles for four weeks: three violet and, on the Sunday called Gaudete, the rose one.
function wreath(s, x, y, n, lit) {
  s.shape(`M${x - 17} ${y}L${x + 17} ${y}L${x + 4} ${y - 10}L${x + 4} ${y - 40}L${x - 4} ${y - 40}L${x - 4} ${y - 10}Z`, '#6b5a4a', { ink: .7 }); const at = [[-22, 0, 'violet'], [8, -6, 'violet'], [24, 0, 'rose'], [-7, 5, 'violet']], Y = y - 46;
  const candle = ([dx, dy, c], i) => { s.shape(box(x + dx - 3.6, Y + dy - 33, 7.2, 30, 1.5), CLOTH[c], { ink: .5 }); if (i < n) lit(x + dx, Y + dy - 38, .8, 34); };
  candle(at[1], 1); s.shape(`M${x - 36} ${Y}C${x - 34} ${Y - 14} ${x + 34} ${Y - 14} ${x + 36} ${Y}C${x + 34} ${Y + 15} ${x - 34} ${Y + 15} ${x - 36} ${Y}Z`, '#3f8a58', { ink: .8 }); for (let i = 0; i < 15; i++) { const a = i / 15 * 6.283; s.mark(`M${x + Math.cos(a) * 27} ${Y + Math.sin(a) * 9}l${Math.cos(a * 3) * 7} ${Math.sin(a * 3) * 4 - 2}`, i % 2 ? '#63b06f' : '#2b6a42', .6); } for (const i of [0, 2, 3]) candle(at[i], i); for (const [a, b] of [[-14, 7], [14, 8], [30, 3]]) s.flat(circle(x + a, Y + b, 2.6), '#d8434a');
}

// The wise men and a camel, a hand high, on their way to the crib. (0,0) is the ground under the middle one.
export function magi(s) {
  const king = (x, robe, trim, skin, beard, crown, gift) => s.at(x, 0, 1, 0, 1, () => {
    s.shape('M-10 0C-10 -14 -8 -24 0 -25C8 -24 10 -14 10 0Z', robe, { ink: .5 }); s.mark('M0 -22L0 -1', trim, .8); s.shape(circle(0, -26, 5.2), skin, { ink: .4 }); if (beard) s.flat('M-4.8 -24.4C-4.4 -18.6 -2 -16.8 0 -16.4C2 -16.8 4.4 -18.6 4.8 -24.4C2 -21.8 -2 -21.8 -4.8 -24.4Z', beard); s.line('M-2.8 -26.4q1.1 1 2.1 0M.8 -26.4q1.1 1 2.1 0', .2);
    crown(); s.shape('M4 -14L11 -14L11 -8L4 -8Z', gift, { ink: .4 }); s.shape(circle(5, -10, 2.1), skin, { ink: .3 });
  });
  s.at(-34, 0, 1, 0, 1, () => { for (const x of [-9, -4, 5, 9]) s.pen([[x, -12], [x + (x < 0 ? -1 : 1), 0]], .85, .7, '#b98a52'); s.shape('M-14 -11C-15 -20 -8 -20 -5 -24C-2 -29 3 -29 5 -23C10 -21 13 -18 12 -11Z', '#d3a466', { ink: .5 }); s.shape('M10 -17C16 -17 15 -27 17 -31C17 -36 25 -36 26 -32L25 -29L20 -28C20 -20 19 -13 11 -12Z', '#d3a466', { ink: .5 }); s.flat(circle(21, -32, .9), '#1b1a22'); s.shape('M-6 -23C-3 -29 4 -29 6 -22L7 -14L-7 -14Z', '#b4363a', { ink: .4 }); s.mark('M-7 -16L7 -16', GOLD, .7); });
  const points = c => () => s.shape('M-5.4 -29.4L-6.4 -36L-2.8 -32.6L0 -37L2.8 -32.6L6.4 -36L5.4 -29.4Z', c, { ink: .4 }), turban = c => () => { s.shape('M-6.4 -28C-8 -36 8 -36 6.4 -28C3 -30.4 -3 -30.4 -6.4 -28Z', c, { ink: .4 }); s.flat(circle(0, -32.2, 1.6), GOLD); };
  king(-8, '#7d58b4', GOLD, '#ffe3cf', '#efece6', points(GOLD), GOLD); king(12, '#3f8f63', '#fff3d0', '#8a5a3a', null, turban(WHITE), '#cfe0ea'); king(32, '#c8434a', GOLD, '#dca77c', '#4a3324', points('#f0c95a'), '#8a5a3a');
}

// The stable. Until the night of Christmas the manger is empty.
function crib(s, child) {
  s.shape('M-40 0L-40 -34L40 -34L40 0Z', '#c9a06a', { ink: .7 }); s.flat('M-34 -2L-34 -32L34 -32L34 -2Z', '#5a4038'); s.shape('M-50 -30L0 -58L50 -30L44 -24L0 -47L-44 -24Z', '#d8b04e', { ink: .8 }); s.scribble(-24, -38, 50, 12, '#a8823a', { n: 9, width: .5 }); s.flat(twinkle(0, -66, 13), '#ffd65c'); s.line(twinkle(0, -66, 13), .4);
  const face = (x, y, r) => { s.shape(circle(x, y, r), SKIN, { ink: .4 }); s.line(`M${x - r * .5} ${y}q${r * .22} ${r * .2} ${r * .42} 0M${x + r * .1} ${y}q${r * .22} ${r * .2} ${r * .42} 0`, .2); };
  s.shape('M-31 -3C-31 -14 -28 -20 -21 -21C-13 -20 -11 -13 -11 -3Z', '#4a7fd6', { ink: .5 }); face(-21, -20, 5); s.shape('M-28 -14C-29 -25 -26 -29 -21 -29C-16 -29 -13 -25 -14 -14C-15 -22 -17 -24.5 -21 -24.5C-25 -24.5 -27 -22 -28 -14Z', WHITE, { ink: .4 });
  s.shape('M12 -3C12 -15 15 -23 22 -24C29 -23 32 -14 32 -3Z', '#8a6a4a', { ink: .5 }); face(22, -23, 5); s.flat('M17.4 -21C18 -15.5 20 -14 22 -13.6C24 -14 26 -15.5 26.6 -21C24 -19 20 -19 17.4 -21Z', '#6e4526'); s.flat('M16.6 -24C16 -30 28 -30 27.4 -24C25 -27 19 -27 16.6 -24Z', '#6e4526'); s.pen([[34, -2], [33, -33]], .5, .4, '#6e4526');
  s.shape('M-9 -10L10 -10L7 -3L-6 -3Z', '#a9713f', { ink: .5 }); s.line('M-7 -3l-2 4M8 -3l2 4', .5, '#6e4526'); s.mark('M-9 -11l5 -2l4 2l5 -2l5 2', '#ffe08a', .8);
  if (child) { s.flat(circle(-4, -15, 5.4), '#ffe9a0'); s.shape('M-4 -11C2 -16 8 -14 9 -11Z', WHITE, { ink: .4 }); s.shape(circle(-4, -14, 3.1), SKIN, { ink: .34 }); }
  s.at(46, 1, 1, 0, 1, () => { s.shape('M-9 0C-13 -8 -7 -14 0 -13C7 -14 12 -8 9 0Z', WHITE, { ink: .45 }); s.shape(circle(-9, -9, 3.6), '#4a4652', { ink: .3 }); });
}
// Palm Sunday: green branches, blessed and carried in, instead of flowers.
function palms(s, x, y) {
  for (const a of [-.46, .46, 0]) s.at(x, y - 15, 1, a, 1, () => { s.pen([[0, 0], [1.5, -26], [0, -52]], .75, .3, '#2f7a4a'); for (let i = 0; i < 9; i++) for (const q of [-1, 1]) s.pen([[.6, -15 - i * 4.2], [q * (10.5 - i * .9), -23 - i * 4.4]], .6, .15, i % 2 ? '#4c9c66' : '#2f7a4a'); });
  s.shape(`M${x - 8} ${y - 18}L${x + 8} ${y - 18}L${x + 6} ${y}L${x - 6} ${y}Z`, GOLD, { ink: .6 });
}
function flowers(s, x, y, season, side) {
  s.shape(`M${x - 8} ${y - 18}L${x + 8} ${y - 18}L${x + 6} ${y}L${x - 6} ${y}Z`, GOLD, { ink: .6 }); const c = season === 'christmas' ? '#dd3a42' : season === 'easter' ? WHITE : ['#ffb9cf', '#ffe58a'][side > 0 ? 1 : 0], at = [[-11, -30], [11, -29], [0, -40], [0, -25]];
  for (const [a, b] of [[-15, -20], [14, -21], [-6, -46], [8, -44]]) s.pen([[x + a * .3, y - 18], [x + a, y + b]], .8, .4, '#3f8a58'); for (const [a, b] of at) { s.shape(petals(x + a, y + b, 8.4, 3.4, season === 'christmas' ? 6 : 5, .3), c, { ink: .36 }); s.flat(circle(x + a, y + b, 2.2), '#ffc84a'); }
}
