// The shared rooms. Each one draws itself into a w×h box and says where people can be
// (spots), which surfaces show something live (screens) and what can be clicked (hot).
//
// A spot is where a girl's feet go, plus how she is there.

import { WHITE, box, circle, star, twinkle, mix, dice, petals, write } from './sketch.js';
import { TREASURES } from './treasures.js';
import { FLOOR, RED, SKY, lights, planet, porthole, prop, rug, shell, stars, wood } from './parts.js';
import { cabin } from './cabin.js';
import { inFrame } from './made.js';
import { chapel, pews } from './chapel.js';
import { ladder, lifeboat } from './lifeboat.js';
import { cradles, nursery } from './nursery.js';

// ---- shared rooms -----------------------------------------------------------
function lounge(s, w, h) {
  const f = shell(s, w, h, '#ffe9c4', '#c48650', 'plain'), arch = `M${w * .19} ${f - 118}C${w * .19} -58 ${w * .81} -58 ${w * .81} ${f - 118}Z`;
  s.shape(arch, SKY); s.clip(arch, () => { stars(s, w * .19, 20, w * .62, f - 150, 44, 99); planet(s, w * .64, 96, 40, '#f59a86'); });
  s.shape(box(w * .17, f - 124, w * .66, 14, 5), '#c98b52'); lights(s, 20, w - 20, 12, 19); prop(s, 'plant', 64, f + 10, 1.25); prop(s, 'plant', w - 54, f + 10, 1.05, '#5aa6e8');
  s.shape(box(w - 190, f - 86, 92, 94, 5), '#a86f42'); for (const y of [-58, -28]) s.line(`M${w - 190} ${f + y}l92 0`, .6); for (const [x, y, bw, c] of [[-182, -76, 40, RED], [-138, -72, 32, '#5aa6e8'], [-180, -48, 28, '#7cc7a4'], [-146, -46, 40, '#ffd65c'], [-182, -18, 54, '#c9b0ec']]) s.shape(box(w + x, f + y, bw, 15, 2), c, { ink: .5 }); prop(s, 'snow_globe', w - 146, f - 86, .9);
  // radio on its own little table
  s.shape(box(112, f - 58, 72, 9, 3), wood, { ink: .8 }); s.shape(box(120, f - 50, 8, 58, 2), '#8a5a3a', { ink: .6 }); s.shape(box(168, f - 50, 8, 58, 2), '#8a5a3a', { ink: .6 }); prop(s, 'radio', 148, f - 58, 1.1);
  const x0 = w * .25, x1 = w * .75;
  s.shape(`M${x0} ${f + 6}L${x0} ${f - 66}Q${x0} ${f - 94} ${x0 + 34} ${f - 94}L${x1 - 34} ${f - 94}Q${x1} ${f - 94} ${x1} ${f - 66}L${x1} ${f + 6}Z`, RED); for (const t of [.375, .5, .625]) s.line(`M${w * t} ${f - 92}L${w * t} ${f - 34}`, .5, '#8f2c2c');
  s.shape(box(x0 - 12, f - 36, x1 - x0 + 24, 40, 12), '#ef6e62'); for (const x of [x0 - 34, x1 - 14]) s.shape(box(x, f - 64, 48, 72, 13), RED); rug(s, w * .2, f + 42, w * .6, '#8fd0c0');
  const seat = [.42, .53, .31, .64].map(t => ({ x: w * t, y: f + 34, pose: 'sit' }));
  return { spots: { seat, stand: [{ x: w * .2, y: f + 44 }, { x: w * .8, y: f + 46 }, { x: w * .13, y: f + 50 }, { x: w * .9, y: f + 50 }, { x: w * .06, y: f + 46 }, { x: w * .26, y: f + 54 }], captain: { x: w * .735, y: f + 52 } }, floor: f, screens: {}, front: 'table', frontY: f + 42, hot: { radio: [108, f - 118, 82, 72], table: [w * .4, f - 4, w * .2, 62] } };
}
// The low table in front of the sofa. What lies on it is what people put there.
export function lowTable(s, w, h, n = 0) {
  const f = h - FLOOR, x = w * .4, y = f + 36, tw = w * .2; for (const k of [12, tw - 24]) s.shape(box(x + k, y, 12, 26, 2), '#8a5a3a', { ink: .7 }); s.shape(box(x, y - 10, tw, 14, 6), '#cf9259');
  const r = dice(77); for (let i = 0; i < Math.min(n, 6); i++) s.at(x + 22 + i * (tw - 44) / 5, y - 13 - (i % 2) * 4, 1, (r() - .5) * .5, 1, () => { s.shape(box(-15, -10, 30, 19, 2), [WHITE, '#fff0a8', '#bfe3ff', '#ffd3cb'][i % 4], { ink: .5 }); s.pen([[-8, -3], [8, -4]], .3, .3, '#6b6b80'); s.pen([[-8, 2], [4, 1]], .3, .3, '#6b6b80'); });
  if (!n) prop(s, 'mug', x + tw * .3, y - 9, .9);
}
// The wall calendar shows today, and nothing else about the ship is as punctual.
const MONTH = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
function wallCalendar(s, x, y, date) {
  const [, m, d] = (date || '2026-01-01').split('-').map(Number); s.shape(box(x + 3, y + 5, 58, 72, 3), '#e6dcc4', { ink: .6 }); s.shape(box(x, y, 58, 72, 3), WHITE, { ink: .8 }); s.shape(`M${x} ${y + 20}L${x} ${y + 3}Q${x} ${y} ${x + 3} ${y}L${x + 55} ${y}Q${x + 58} ${y} ${x + 58} ${y + 3}L${x + 58} ${y + 20}Z`, RED, { ink: .7 });
  write(s, MONTH[m - 1].toUpperCase(), x + 29, y + 11, 11, WHITE, .75); write(s, String(d), x + 29, y + 43, 30, '#2a2733', 1.5); for (let i = 0; i < 7; i++) s.flat(circle(x + 8 + i * 7, y + 65, 1.7), i > 4 ? RED : '#b9b2c4'); s.shape(circle(x + 29, y - 1, 3.4), '#ffd65c', { ink: .5 });
}
function galley(s, w, h, _, o = {}) {
  const f = shell(s, w, h, '#f3dcc0', '#a86f4c', 'plain'); for (let y = 0; y < 5; y++) for (let x = 0; x < w / 38; x++) s.shape(box(x * 38 - (y % 2) * 19, f - 172 + y * 20, 38, 20, 2), (x * 3 + y) % 5 ? '#fbf3e6' : '#cfe8e2', { ink: .22, inkColor: '#b8a48c' });
  porthole(s, 116, 82, 44, 61, '#bcd8ff'); s.shape(box(196, 44, 190, 12, 4), wood, { ink: .8 }); for (const [x, c] of [[214, RED], [242, '#5aa6e8'], [270, '#ffd65c'], [300, WHITE], [330, '#7cc7a4'], [360, '#c9b0ec']]) prop(s, 'mug', x, 44, .9, c);
  s.shape(box(196, 104, 190, 12, 4), wood, { ink: .8 }); for (const [x, bw, bh, c] of [[206, 26, 34, '#d8a86c'], [240, 22, 42, '#ffd3cb'], [270, 30, 28, '#bfe3ff'], [308, 24, 38, '#fff0a8'], [340, 30, 32, '#d8a86c']]) s.shape(box(x, 104 - bh, bw, bh, 4), c, { ink: .6 });
  // the fridge, and the notes on it
  s.shape(box(w - 116, f - 196, 92, 206, 10), '#bfe6dc'); s.line(`M${w - 116} ${f - 126}l92 0`, .7); s.shape(box(w - 108, f - 160, 7, 24, 3), '#8aa8a2', { ink: .5 }); s.shape(box(w - 108, f - 114, 7, 38, 3), '#8aa8a2', { ink: .5 }); s.shape(petals(w - 40, f - 184, 7, 3, 6), '#ffe14f', { ink: .4 });
  // counter, coffee and the pastry case
  s.shape(box(28, f - 76, w - 178, 88, 6), '#b9774a'); for (let x = 60; x < w - 170; x += 62) s.line(`M${x} ${f - 60}L${x} ${f + 8}`, .4, '#7a4a2a'); s.shape(box(16, f - 90, w - 154, 18, 6), '#e6c79a');
  s.shape(box(44, f - 150, 66, 62, 7), '#d8434a'); s.shape(box(54, f - 124, 46, 34, 4), '#26242e', { ink: .7 }); s.shape(box(66, f - 108, 22, 18, 3), WHITE, { ink: .5 }); for (const x of [58, 74, 90]) s.shape(circle(x, f - 137, 4.5), '#ffd65c', { ink: .4 }); s.mark(`M104 ${f - 158}c5 -8-5 -12 0 -20M92 ${f - 158}c5 -8-5 -12 0 -20`, WHITE, .5);
  s.shape(`M146 ${f - 90}L146 ${f - 132}Q146 ${f - 146} 162 ${f - 146}L262 ${f - 146}Q278 ${f - 146} 278 ${f - 132}L278 ${f - 90}Z`, '#e3f3fb', { ink: .85 }); s.line(`M146 ${f - 116}l132 0`, .5); s.at(178, f - 91, .62, 0, 1, () => TREASURES.shortcake.draw(s)); for (const [x, y, c] of [[214, -97, '#e0a050'], [238, -97, '#d98a3a'], [262, -97, '#e0a050'], [170, -122, '#ffb8c8'], [196, -122, '#a7e6b0'], [222, -122, '#ffe9b0'], [248, -122, '#c9b0ec']]) s.shape(circle(x, f + y, 9), c, { ink: .45 });
  for (const x of [120, 230, 340]) { s.line(`M${x} 0L${x} 20`, .6); s.shape(`M${x - 20} 38L${x - 10} 18L${x + 10} 18L${x + 20} 38Z`, '#ffd65c', { ink: .7 }); }
  wallCalendar(s, 318, f - 176, o.date);
  const stool = x => { s.shape(box(x - 4, f + 14, 8, 34, 2), '#8f9bb5', { ink: .6 }); s.shape(box(x - 17, f + 44, 34, 7, 3), '#8f9bb5', { ink: .6 }); s.shape(box(x - 23, f + 4, 46, 13, 6), RED, { ink: .8 }); };
  const at = [84, 178, 272, 356]; at.forEach(stool);
  return { spots: { seat: at.map(x => ({ x, y: f + 46, pose: 'sit' })), stand: [{ x: 420, y: f + 48 }, { x: 40, y: f + 52 }, { x: 314, y: f + 56 }], captain: { x: 462, y: f + 54 } }, screens: {}, floor: f, hot: { notes: [w - 116, f - 196, 92, 206], calendar: [314, f - 182, 66, 82] } };
}
// The suggestion box: a slot, two locks, and a pencil on a string. If something in it has not been read, a corner of it looks out.
function slipBox(s, x, y, n = 0) {
  if (n) s.at(x + 1, y - 27, 1, .13, 1, () => { s.shape(box(-11, -13, 22, 24, 1), '#fff0a8', { ink: .5 }); s.pen([[-6, -7], [6, -8]], .4, .3, '#8a7440'); s.pen([[-6, -2], [3, -3]], .4, .3, '#8a7440'); });
  s.shape(box(x - 21, y - 24, 42, 48, 4), '#c9824a'); s.shape(box(x - 24, y - 29, 48, 10, 3), '#a8652f', { ink: .8 }); s.flat(box(x - 13, y - 26, 26, 3.6, 1.5), '#3b2417');
  for (const [a, c] of [[-10, '#ffd65c'], [10, '#d8dde8']]) { s.line(`M${x + a - 4} ${y + 5}C${x + a - 4} ${y - 5} ${x + a + 4} ${y - 5} ${x + a + 4} ${y + 5}`, .5, '#59627a'); s.shape(box(x + a - 6, y + 4, 12, 10, 2), c, { ink: .55 }); s.flat(circle(x + a, y + 8.5, 1.5), '#33303d'); }
  s.line(`M${x + 12} ${y + 24}C${x + 13} ${y + 31} ${x + 8} ${y + 32} ${x + 9} ${y + 38}`, .35, '#6b4a35'); s.at(x + 9, y + 47, 1, .12, 1, () => { s.shape(box(-2.6, -10, 5.2, 15, 1), '#ffd65c', { ink: .45 }); s.shape('M-2.6 5L2.6 5L0 11Z', '#f6dcb4', { ink: .4 }); });
}
function library(s, w, h, _, o = {}) {
  const f = shell(s, w, h, '#c89a6a', '#7a4a34', 'panels'), mid = h * .47, r = dice(1311), cs = ['#a8283a', '#28396b', '#3c8f63', '#d9a441', '#6a4bb8', '#e6d3b0', '#8a5a3a', '#2f7f8f', '#c9572f'];
  const shelf = (x, y, bw, rows, gap) => { s.shape(box(x - 8, y - 8, bw + 16, rows * gap + 14, 4), '#8a5636'); for (let k = 0; k < rows; k++) { const Y = y + k * gap; s.flat(box(x, Y, bw, gap - 8, 2), '#5c3826'); let X = x + 2; while (X < x + bw - 12) { const q = 7 + r() * 9, l = gap * (.5 + r() * .34); if (r() > .1) s.shape(box(X, Y + gap - 8 - l, q, l, 1.5), cs[Math.floor(r() * cs.length)], { ink: .4 }); X += q + .6; } } };
  // upstairs: a round window between two tall cases
  shelf(20, 26, 96, 5, 48); shelf(w - 116, 26, 96, 5, 48); porthole(s, w / 2, 118, 70, 88, '#ff9d8a');
  s.shape(box(0, mid, w, 16, 3), '#9a6440'); for (let x = 14; x < w; x += 26) s.line(`M${x} ${mid - 46}L${x} ${mid}`, .6, '#d9a441'); s.shape(box(4, mid - 52, w - 8, 8, 4), '#d9a441', { ink: .7 });
  // downstairs: more shelves, the letter rack and the chair that is better than it looks
  shelf(20, mid + 40, 150, 4, 50); s.shape(box(196, mid + 46, 88, 100, 4), '#d8a86c'); for (let i = 0; i < 9; i++) { const X = 204 + (i % 3) * 26, Y = mid + 54 + Math.floor(i / 3) * 30; s.shape(box(X, Y, 22, 24, 2), '#8a5636', { ink: .5 }); if ([1, 3, 4, 8].includes(i)) s.shape(box(X + 3, Y + 3, 16, 14, 1), WHITE, { ink: .4 }); }
  slipBox(s, 312, mid + 88, o.slips);
  for (const x of [w - 46, w - 16]) s.pen([[x, mid - 4], [x - 26, f + 8]], .9, .9, '#6b4a35'); for (let i = 0; i < 6; i++) s.pen([[w - 50 - i * 4.4, mid + 30 + i * 42], [w - 20 - i * 4.4, mid + 30 + i * 42]], .8, .8, '#6b4a35');
  s.shape(`M196 ${f + 26}L196 ${f - 66}Q196 ${f - 104} 236 ${f - 104}Q276 ${f - 104} 276 ${f - 66}L276 ${f + 26}Z`, '#3c8f63'); s.shape(box(184, f - 34, 26, 62, 10), '#4aa374'); s.shape(box(262, f - 34, 26, 62, 10), '#4aa374'); s.shape(box(204, f - 16, 64, 30, 9), '#5cb886', { ink: .8 }); prop(s, 'lantern', 312, f + 16, .95);
  return { spots: { seat: [{ x: 236, y: f + 40, pose: 'sit', item: 'book' }], stand: [{ x: 96, y: f + 46 }, { x: 150, y: f + 54 }, { x: 330, y: f + 52 }, { x: 118, y: mid + 2 }, { x: 262, y: mid + 2 }, { x: w / 2, y: mid + 2 }], captain: { x: 50, y: f + 52 } }, screens: {}, floor: f, front: 'railing', frontY: mid + 8, mid, hot: { letters: [196, mid + 46, 88, 100], slips: [286, mid + 44, 52, 104] } };
}
export function railing(s, w, h) { const mid = h * .47; for (let x = 14; x < w; x += 26) s.line(`M${x} ${mid - 46}L${x} ${mid}`, .6, '#d9a441'); s.shape(box(4, mid - 52, w - 8, 8, 4), '#d9a441', { ink: .7 }); s.shape(box(0, mid, w, 16, 3), '#9a6440'); }
function radioRoom(s, w, h, _, o = {}) {
  const f = shell(s, w, h, '#a9485a', '#5c3a44', 'plain'); for (let y = 24; y < f - 90; y += 34) for (let x = 14 + ((y / 34) % 2 | 0) * 17; x < w; x += 34) s.shape(`M${x} ${y}l13 9l-13 9l-13 -9Z`, mix('#a9485a', '#ffffff', .14), { ink: 0 });
  s.shape(box(28, 30, 118, 42, 8), '#26242e'); s.flat(box(35, 37, 104, 28, 5), o.on ? '#ff5a4a' : '#5c3a3a'); for (const [i, g] of [...'ONAIR'].entries()) s.at(48 + i * 17 + (i > 1 ? 9 : 0), 51, 1, 0, 1, () => glyph(s, g, 13, o.on ? WHITE : '#a08080'));
  s.shape(box(w - 176, 26, 150, 96, 6), '#d8c09a'); for (let i = 0; i < 6; i++) { const x = w - 152 + (i % 3) * 51, y = 52 + Math.floor(i / 3) * 44; s.shape(circle(x, y, 16), WHITE, { ink: .6 }); const a = -2.4 + i * .8; s.pen([[x, y], [x + Math.cos(a) * 12, y + Math.sin(a) * 12]], .7, .4, RED); }
  for (const x of [18, w - 74]) { s.shape(box(x, f - 92, 56, 104, 6), '#3a2a30'); s.shape(circle(x + 28, f - 66, 13), '#8a8ea0', { ink: .6 }); s.shape(circle(x + 28, f - 28, 20), '#8a8ea0', { ink: .6 }); s.flat(circle(x + 28, f - 28, 7), '#3a2a30'); }
  return { spots: { stand: [{ x: w * .5, y: f + 26 }, { x: w * .24, y: f + 54 }, { x: w * .78, y: f + 54 }, { x: w * .64, y: f + 30 }], captain: { x: w * .86, y: f + 56 } }, screens: {}, floor: f, front: 'decks', frontY: f + 34, hot: { radio: [w * .24, f - 60, w * .52, 80] } };
}
export function decks(s, w, h) {                               // the desk stands in front of whoever is on air
  const f = h - FLOOR, x = w * .24, dw = w * .52; s.shape(box(x + 10, f + 2, dw - 20, 46, 4), '#8a4a3a'); s.shape(box(x, f - 14, dw, 18, 6), '#cf9259');
  for (const k of [.24, .76]) { s.shape(`M${x + dw * k - 34} ${f - 14}L${x + dw * k - 28} ${f - 26}L${x + dw * k + 28} ${f - 26}L${x + dw * k + 34} ${f - 14}Z`, '#26242e', { ink: .7 }); s.shape(`M${x + dw * k - 22} ${f - 22}C${x + dw * k - 22} ${f - 31} ${x + dw * k + 22} ${f - 31} ${x + dw * k + 22} ${f - 22}Z`, '#5b6077', { ink: .5 }); }
  s.shape(box(x + dw * .5 - 15, f - 30, 30, 16, 3), '#59627a', { ink: .7 }); for (const [i, c] of [RED, '#ffd65c', '#7fe08a'].entries()) s.flat(circle(x + dw * .5 - 8 + i * 8, f - 23, 2.8), c);
}
const glyph = (s, g, size, c) => write(s, g, 0, 0, size, c, .9);
function cinema(s, w, h) {
  const f = shell(s, w, h, '#3d3566', '#4a3a52', 'stars'); s.shape(box(46, 12, w - 92, 238, 10), '#1b1d33'); s.shape(box(60, 24, w - 120, 216, 3), '#2a3358', { ink: .7 });
  for (const x of [0, w - 40]) { s.shape(`M${x} 0L${x + 40} 0L${x + 40} ${f - 20}C${x + 28} ${f - 6} ${x + 12} ${f - 6} ${x} ${f - 20}Z`, '#c8434a'); for (const q of [12, 26]) s.pen([[x + q, 4], [x + q, f - 22]], .5, .4, '#7d2130'); }
  let d = `M0 0L${w} 0L${w} 6`; for (let i = 0; i < 11; i++) d += `Q${w - (i + .5) * w / 11} 24 ${w - (i + 1) * w / 11} 6`; s.shape(d + 'Z', '#d9545a');
  // Everybody sits below the picture: nothing may ever be in front of a film.
  const back = (t, y) => ({ x: w * t, y: h + y, pose: 'back', clip: true });
  return { spots: { seat: [.36, .51, .21, .66].map(t => back(t, 104)), stand: [.44, .29, .59, .12, .74, .9, .04].map(t => back(t, 130)), captain: back(.78, 124) }, screens: { main: { x: 60, y: 24, w: w - 120, h: 216 } }, floor: f, front: 'sofa', frontY: h + 126, sofa: f + 12 };
}
export function sofaBack(s, w, h) { const f = h - FLOOR; s.shape(box(54, f + 6, w - 108, 74, 18), '#5b77c9'); for (const t of [.29, .435, .585, .735]) s.line(`M${w * t} ${f + 12}L${w * t} ${f + 58}`, .5, '#33488f'); s.shape(box(38, f + 18, 34, 60, 13), '#6f8bdc'); s.shape(box(w - 72, f + 18, 34, 60, 13), '#6f8bdc'); }

function workshop(s, w, h, _, o = {}) {
  const f = shell(s, w, h, '#d9e2d0', '#a87848', 'plain'); s.shape(box(34, 40, 178, 124, 5), '#d8a86c');
  const tool = (d, c) => s.shape(d, c, { ink: .65 }); tool(box(56, 58, 10, 60, 3), RED); tool(box(80, 58, 10, 60, 3), '#ffd15c'); tool(box(104, 56, 12, 70, 4), '#9aa7bd'); tool(circle(164, 92, 22), '#8fd0ff'); tool(circle(164, 92, 9), '#d8a86c'); tool(box(60, 134, 96, 12, 3), '#5aa6e8');
  s.shape(box(242, 34, 134, 96, 3), '#3a6fc4'); s.mark('M264 100C280 60 330 60 352 92L270 100M284 100l0 12M332 97l0 14', WHITE, .7); prop(s, 'bookshelf', 440, 86, .72); prop(s, 'fairy_lights', w / 2, 6, .95);
  if (o.pulls) s.at(358, 113, 1, -.1, 1, () => { s.shape(box(-15, -17, 30, 32, 1), '#fff0a8', { ink: .6 }); for (const [y, l] of [[-5, 9], [1, 6], [7, 8]]) s.pen([[-9, y], [l, y - 1]], .45, .35, '#8a7440'); s.shape(circle(0, -16, 4), RED, { ink: .5 }); });          // a pull request waits for the captain
  s.shape(box(70, f - 70, 18, 84, 3), '#8a5a3a', { ink: .8 }); s.shape(box(w - 96, f - 70, 18, 84, 3), '#8a5a3a', { ink: .8 }); s.shape(box(44, f - 88, w - 92, 22, 5), '#cf9259');
  for (const [x, c] of [[70, RED], [96, '#5aa6e8'], [116, '#ffd15c']]) s.pen([[x, f - 90], [x + 24, f - 97]], 1, .6, c);
  s.at(w - 118, f - 88, 1, 0, 1, () => { s.shape(box(-22, -34, 44, 26, 6), '#fbf0d6'); s.shape(box(-15, -28, 30, 15, 3), '#28396b', { ink: .5 }); s.mark('M-8 -19l4 -4l4 4M4 -19l4 -4l4 4', '#ffd65c', .5); for (const x of [-13, 13]) s.shape(circle(x, -6, 7), '#3a4a7a', { ink: .6 }); s.shape(circle(0, -41, 7), RED, { ink: .5 }); });
  return { spots: { stand: [{ x: 168, y: f + 46 }, { x: 268, y: f + 50 }, { x: 366, y: f + 46 }, { x: 72, y: f + 48 }, { x: 218, y: f + 56 }], captain: { x: 452, y: f + 50 } }, screens: { board: { x: 246, y: 38, w: 126, h: 88 } }, floor: f, hot: { board: [242, 34, 134, 96] } };
}
function gallery(s, w, h, _, o) {
  const f = shell(s, w, h, '#f4efe6', '#8a5f4a', 'plain'), frames = []; s.flat(`M0 0L${w} 0L${w} 14L0 14Z`, '#c8434a');
  for (const [x, y, fw, fh] of [[26, 40, 108, 84], [150, 32, 96, 112], [262, 46, 104, 78], [30, 146, 92, 64], [262, 144, 100, 66]]) { s.shape(box(x, y, fw, fh, 3), '#d9a441', { ink: .85 }); s.shape(box(x + 8, y + 8, fw - 16, fh - 16, 2), '#fffdf5', { ink: .5 }); frames.push({ x: x + 8, y: y + 8, w: fw - 16, h: fh - 16 }); }
  frames.forEach(({ x, y, w, h }, i) => { const it = o.works?.[i]; if (it?.work) inFrame(s, it, x, y, w, h); else if (it?.wrapped) { s.shape(box(x, y, w, h, 2), '#c9a27a', { ink: .5 }); s.tube(`M${x + w * .38} ${y}l0 ${h}`, 7, RED); s.tube(`M${x} ${y + h * .4}l${w} 0`, 7, RED); } });      // not to be seen yet: brown paper and a ribbon
  s.shape(box(w / 2 - 44, f - 8, 88, 12, 4), wood, { ink: .8 }); for (const x of [-34, 26]) s.shape(box(w / 2 + x, f + 4, 9, 26, 2), '#8a5a3a', { ink: .6 });
  s.shape(box(4, f + 22, 36, 24, 3), '#3a2a2a', { ink: .8 }); ladder(s, 8, f - 26, f + 46);                    // down to the Life Boat
  return { spots: { stand: [{ x: w * .2, y: f + 14, pose: 'back' }, { x: w * .46, y: f + 10, pose: 'back' }, { x: w * .71, y: f + 14 }], captain: { x: w * .865, y: f + 34, pose: 'back' } }, screens: {}, hot: { frames: [20, 30, w - 40, f - 70] }, frames, floor: f };
}
function reactor(s, w, h) {
  const f = shell(s, w, h, '#b8c0cf', '#6d7488', 'panels'); for (const x of [36, w - 60]) { s.tube(`M${x} 0L${x} ${f}`, 20, '#8f9bb5'); for (const y of [60, 170]) s.shape(box(x - 15, y, 30, 14, 3), '#c9822f', { ink: .7 }); }
  s.shape(box(w / 2 - 84, f - 24, 168, 34, 6), '#59627a'); s.shape(`M${w / 2 - 66} ${f - 24}L${w / 2 - 66} 70C${w / 2 - 66} 18 ${w / 2 + 66} 18 ${w / 2 + 66} 70L${w / 2 + 66} ${f - 24}Z`, '#26304f');
  s.shape(`M${w / 2 - 48} ${f - 34}L${w / 2 - 48} 76C${w / 2 - 48} 38 ${w / 2 + 48} 38 ${w / 2 + 48} 76L${w / 2 + 48} ${f - 34}Z`, '#8fe0ff', { ink: .8 }); s.scribble(w / 2 - 26, 150, 56, 90, '#dff7ff', { n: 9, width: 1.4 }); s.mark(`M${w / 2 - 34} 90L${w / 2 - 22} 66`, WHITE, 1.4);
  s.shape(box(w / 2 + 84, f - 96, 54, 40, 5), '#efe6d2', { ink: .8 }); for (const [i, c] of [RED, '#ffd65c', '#7fe08a'].entries()) s.shape(circle(w / 2 + 97 + i * 14, f - 82, 4.5), c, { ink: .4 }); s.pen([[w / 2 + 96, f - 64], [w / 2 + 126, f - 68]], .5, .4);
  return { spots: { stand: [{ x: w * .2, y: f + 46 }, { x: w * .82, y: f + 48 }], captain: { x: w * .36, y: f + 54 } }, screens: {}, hot: { panel: [w / 2 + 80, f - 100, 62, 50], core: [w / 2 - 66, 40, 132, f - 64] }, core: { x: w / 2, y: 140, r: 90 }, floor: f };
}
function bridge(s, w, h) {
  const f = shell(s, w, h, '#e8d9b8', '#8b5f48', 'panels'), win = `M34 40L${w - 40} 64C${w - 14} 130 ${w - 14} 170 ${w - 22} ${f - 120}L34 ${f - 108}Z`;
  s.shape(win, SKY, { ink: 1.1 }); s.clip(win, () => { stars(s, 30, 36, w - 50, f - 140, 38, 7); planet(s, w * .74, 116, 32, '#86c7f2'); }); for (const t of [.33, .64]) s.line(`M${w * t} ${44 + t * 20}L${w * t} ${f - 112}`, .9);
  s.shape(`M30 ${f - 92}L${w - 34} ${f - 98}L${w - 48} ${f - 48}L44 ${f - 44}Z`, '#c9822f'); for (let i = 0; i < 7; i++) s.shape(circle(66 + i * (w - 150) / 7, f - 70, 6), [RED, '#ffd65c', '#7fe08a', '#8fd8ff'][i % 4], { ink: .45 }); s.shape(box(w - 116, f - 92, 48, 28, 4), '#26304f', { ink: .6 }); s.pen([[w - 108, f - 72], [w - 96, f - 84], [w - 86, f - 76], [w - 76, f - 86]], .5, .4, '#7fe08a');
  // the captain's chair, kept warm
  s.at(w * .4, f + 34, 1, 0, 1, () => { s.shape(box(-8, -30, 16, 26, 3), '#59627a', { ink: .8 }); s.shape(box(-34, -8, 68, 12, 5), '#59627a', { ink: .8 }); s.shape('M-44 -36C-52 -110-34 -136 0 -136C34 -136 52 -110 44 -36Z', '#8f2f3a'); s.shape(box(-54, -52, 108, 24, 10), '#b4434e'); s.shape(circle(0, -108, 13), '#ffd65c', { ink: .6 }); s.flat(star(0, -108, 8), '#b4434e'); });
  return { spots: { stand: [{ x: w * .16, y: f + 46 }, { x: w * .68, y: f + 48 }, { x: w * .86, y: f + 40 }], captain: { x: w * .4, y: f + 50, pose: 'sit' } }, hot: { console: [30, f - 98, w - 70, 56] }, screens: { console: { x: w - 116, y: f - 92, w: 48, h: 28 } }, floor: f };
}
// The trees keep the seasons of the captain's own calendar.
const GARDEN = {
  spring: { grass: ['#a5dc8c', '#2f7a5a'], leaves: ['#ffc3d4', '#8fd08a', '#ffd9e4'], night: ['#8a6f9c', '#3a8a62', '#9a7fae'], shade: '#d98aa6', fruit: [WHITE, '#ffe3ec', '#ff9db0'], dots: 6, stem: '#4a9a4e', bloom: 2 },
  summer: { grass: ['#8fd08a', '#2f7a5a'], leaves: ['#4aa365', '#3c8f63', '#63b56c'], night: ['#2f7a5a', '#276b50', '#3a8a62'], shade: '#256b49', fruit: ['#ff8f7a', '#ffd65c', WHITE], dots: 3, stem: '#2f7a4a', bloom: 3 },
  autumn: { grass: ['#b9c878', '#4a6a4a'], leaves: ['#e88a3a', '#d9642f', '#f0b54a'], night: ['#8a5a3f', '#7a4438', '#9a7340'], shade: '#a8451f', fruit: ['#ffd65c', '#c9432f', '#8a5a3a'], dots: 4, stem: '#8a8a3a', bloom: 9 },
  winter: { grass: ['#a9c9a0', '#35624f'], leaves: ['#5f9a78', '#4d8769', '#7aa98a'], night: ['#2f6a58', '#285a4c', '#3a7a64'], shade: '#2f6a4f', fruit: ['#d8434a'], dots: 3, stem: '#5a8a5a', bloom: 13 },
};
// The dome is not a box, so it draws its own ground line at y = h.
export const DOME = (w, h) => `M0 ${h}C10 ${-h * .27} ${w - 10} ${-h * .27} ${w} ${h}Z`;
export function garden(s, w, h, _, o = {}) {
  const night = o.night ?? false, S = GARDEN[o.season] || GARDEN.summer, snow = !!o.snow, d = DOME(w, h);
  s.shape(d, night ? '#24366e' : '#a9defa', { ink: 1.4 });
  s.clip(d, () => {
    if (night) stars(s, 40, 10, w - 80, h * .6, 70, 5); else for (const [x, y, k] of [[.24, .34, 1], [.41, .16, .8], [.68, .2, 1.1], [.84, .44, .8]]) s.at(w * x, h * y, k, 0, 1, () => s.flat('M-70 14C-84 -8-50 -22-38 -14C-30 -38 14 -36 20 -16C42 -28 74 -12 62 14Z', '#dff2fd'));
    const r = dice(31); s.flat(`M0 ${h - 34}Q${w * .25} ${h - 62} ${w * .5} ${h - 40}T${w} ${h - 36}L${w} ${h}L0 ${h}Z`, snow ? (night ? '#8fa4d6' : '#f4f8ff') : night ? S.grass[1] : S.grass[0]);
    const n = Math.round(w / 190); for (let i = 0; i < n; i++) { const x = 60 + i * (w - 120) / (n - 1), k = 52 + r() * 46, y = h - 84 - r() * 44; if (Math.abs(x - w * .5) < 150) continue; s.pen([[x, h - 20], [x + 4, y]], 3, 2.3, '#8a5a3a'); s.shape(`M${x - k} ${y}C${x - k * 1.2} ${y - k * .8} ${x - k * .5} ${y - k * 1.35} ${x} ${y - k * 1.2}C${x + k * .6} ${y - k * 1.4} ${x + k * 1.2} ${y - k * .8} ${x + k} ${y}C${x + k * .4} ${y + 12} ${x - k * .4} ${y + 12} ${x - k} ${y}Z`, (night ? S.night : S.leaves)[i % 3], { ink: .8 }); s.scribble(x - k * .4, y - k * .4, k * .8, k * .4, S.shade, { n: 6, width: .8 }); for (let j = 0; j < S.dots; j++) s.flat(circle(x - k * .5 + r() * k, y - r() * k, 5), S.fruit[j % S.fruit.length]); if (snow) s.shape(`M${x - k * .92} ${y - k * .42}C${x - k * .9} ${y - k} ${x - k * .4} ${y - k * 1.33} ${x} ${y - k * 1.2}C${x + k * .5} ${y - k * 1.38} ${x + k} ${y - k * .9} ${x + k * .92} ${y - k * .4}C${x + k * .6} ${y - k * .7} ${x + k * .4} ${y - k * .5} ${x + k * .1} ${y - k * .76}C${x - k * .2} ${y - k * .48} ${x - k * .6} ${y - k * .76} ${x - k * .92} ${y - k * .42}Z`, night ? '#c3cff0' : WHITE, { ink: .5 }); }
    // the lemon tree, which is afraid of the dark
    const lx = w * .5; s.pen([[lx, h - 16], [lx + 3, h - 92]], 2.8, 2.2, '#8a5a3a'); s.shape(`M${lx - 62} ${h - 88}C${lx - 78} ${h - 150} ${lx - 26} ${h - 184} ${lx} ${h - 174}C${lx + 34} ${h - 186} ${lx + 80} ${h - 146} ${lx + 62} ${h - 88}C${lx + 22} ${h - 74} ${lx - 24} ${h - 74} ${lx - 62} ${h - 88}Z`, '#57b06a', { ink: .95 }); for (const [x, y] of [[-34, -112], [-4, -140], [30, -118], [8, -100], [-18, -154], [44, -140]]) s.shape(`M${lx + x - 9} ${h + y}C${lx + x - 8} ${h + y - 9} ${lx + x + 6} ${h + y - 9} ${lx + x + 11} ${h + y}C${lx + x + 6} ${h + y + 9} ${lx + x - 8} ${h + y + 9} ${lx + x - 9} ${h + y}Z`, '#ffe14f', { ink: .5 }); s.line(`M${lx + 54} ${h - 104}l0 22`, .5); s.at(lx + 54, h - 46, .5, 0, 1, () => TREASURES.lantern.draw(s));
    // bench and pond
    s.shape(`M${w * .28} ${h - 16}C${w * .3} ${h - 30} ${w * .4} ${h - 30} ${w * .42} ${h - 16}C${w * .4} ${h - 6} ${w * .3} ${h - 6} ${w * .28} ${h - 16}Z`, snow ? '#cfe6f6' : '#7cc6ea', { ink: .8 }); s.mark(`M${w * .31} ${h - 19}l26 0M${w * .36} ${h - 14}l20 0`, WHITE, .5); for (const [x, y] of [[.33, -20], [.385, -14]]) s.shape(circle(w * x, h + y, 5), '#4aa365', { ink: .4 });
    s.shape(box(w * .63, h - 42, 130, 9, 3), wood, { ink: .8 }); s.shape(box(w * .63, h - 66, 130, 9, 3), wood, { ink: .8 }); for (const x of [10, 112]) s.shape(box(w * .63 + x, h - 66, 8, 60, 2), '#8a5a3a', { ink: .6 });
    for (let i = 0; i < 26; i++) { const x = r() * w, y = h - 6 - r() * 16; if (snow) continue; s.pen([[x, y], [x + 3, y - 10]], .45, .2, S.stem); if (i % S.bloom === 0) s.shape(petals(x + 4, y - 13, 5, 2, 5, .3), ['#ff9db0', '#ffd65c', WHITE][i % 3], { ink: .3 }); }
    if (snow) for (let i = 0; i < 40; i++) s.flat(circle(r() * w, r() * h * .84, 1.6 + r() * 2.2), WHITE); o.inside?.(s);
  });
  for (const t of [.12, .28, .44, .6, .76, .9]) { const c = .5 + (t - .5) * .86, e = .5 + (t - .5) * .6, top = h * .07 + Math.abs(t - .5) * h * .26; s.line(`M${w * t} ${h - 6}Q${w * c} ${h * .3} ${w * e} ${top}`, 1.5, '#fffaf0'); s.line(`M${w * t + 7} ${h - 6}Q${w * c + 7} ${h * .3} ${w * e + 5} ${top}`, .45); }
  s.mark(`M${w * .1} ${h * .62}L${w * .15} ${h * .42}M${w * .62} ${h * .34}L${w * .67} ${h * .2}`, WHITE, 1.6); s.shape(d, null, { ink: 1.4, cover: false }); s.shape(box(-14, h - 10, w + 28, 22, 8), '#c9822f');
  return { spots: { seat: [{ x: w * .63 + 36, y: h - 4, pose: 'sit' }, { x: w * .63 + 96, y: h - 4, pose: 'sit' }], stand: [-126, 128, -214, 214, -304, 300, -394, 390, -640, 700, -760, 820].map((x, i) => ({ x: w * .5 + x, y: h - 8 - (i % 3) * 3 })), captain: { x: w * .5 + 6, y: h - 16 } }, screens: {}, floor: h };
}

export const ROOMS = { cabin, lounge, galley, cinema, workshop, gallery, lifeboat, reactor, library, radio: radioRoom, bridge, nursery, garden, chapel };
export const OPEN = new Set(['garden', 'chapel']);                                  // these are no boxes and draw their own outline
export const FRONT = { sofa: sofaBack, table: lowTable, railing, decks, pews, cradles };           // furniture that stands before the people
