// The nursery, at the very front of the ship: low light, a row of cradles, a rocking chair, and
// a window that looks ahead. What lies in a cradle was made by somebody aboard and makes something
// itself (stasisark/nursery.py). In here each of them is a small light under a blanket.

import { INK, WHITE, box, circle, star, twinkle, mix, write } from './sketch.js';
import { FLOOR, RED, SKY, planet, prop, rug, shell, stars, wood } from './parts.js';

const DARK = '#6b4a35', LINEN = '#fffaf0', LIGHT = '#ffe9a0', PLAIN = '#d8d3e6', WARM = '255,214,120';
const PLACES = [[104, 44], [222, 48], [340, 44]];          // where the cradles stand, and how far from the wall

// The light itself. Awake it looks about, asleep it does not.
function small(s, x, y, up) {
  if (up) for (let i = 0; i < 9; i++) { const a = -3.5 + i * .49; s.pen([[x + Math.cos(a) * 20, y + Math.sin(a) * 20], [x + Math.cos(a) * 28, y + Math.sin(a) * 28]], .7, .4, '#f0b52e'); }
  s.shape(circle(x, y, 14.5), LIGHT, { ink: .75 }); for (const q of [-1, 1]) { s.dab(x + q * 9, y + 5, 2.9, 1.9, '#ffb59a'); if (up) s.dab(x + q * 5, y, 1.7, 2.5, INK); else s.line(`M${x + q * 5 - 3} ${y}q3 3 6 0`, .5); }
  s.line(up ? `M${x - 3} ${y + 5}q3 4 6 0` : `M${x - 1.5} ${y + 6.5}l3 0`, .45);
}
// What the drawing knows of one that lies here: its name, a colour of everybody who made it, whether it is awake, or at rest. `seats` is the crew as the page has it.
export const lying = (c, seats, up) => ({ name: c.name, colours: c.makers.map(who => seats.find(s => s.id === who)?.color || (who === 'captain' ? '#2b3c70' : '#9a93a8')), up, rests: !!c.rests });
// What stands on its plate: a longer name in two rows if it has more than one word, and in each of them no more than twelve letters. Smaller ones would only be a smudge.
export function plate(name) {
  const long = t => [...t].length, cut = t => (long(t) > 12 ? `${[...t].slice(0, 11).join('').trimEnd()}…` : t), all = name.split(' '); if (long(name) < 11 || !all[1]) return [cut(name)];
  const rows = i => [all.slice(0, i).join(' '), all.slice(i).join(' ')], wide = i => Math.max(...rows(i).map(long)); return rows(all.map((_, i) => i).slice(1).reduce((a, b) => (wide(b) < wide(a) ? b : a))).map(cut);
}
// One cradle with its foot at (x, y). `c` is who lies there, or nothing when it is free.
export function cradle(s, x, y, c) {
  s.tube(`M${x - 56} ${y - 8}Q${x} ${y + 20} ${x + 56} ${y - 8}`, 7, DARK, { ink: .8 }); for (const q of [-1, 1]) s.shape(`M${x + q * 42} ${y - 30}L${x + q * 38} ${y + 2}L${x + q * 28} ${y + 5}L${x + q * 30} ${y - 30}Z`, DARK, { ink: .7 }); y -= 10;
  s.shape(`M${x - 53} ${y - 44}L${x - 50} ${y - 94}C${x - 48} ${y - 116} ${x - 12} ${y - 116} ${x - 10} ${y - 94}L${x - 7} ${y - 44}Z`, mix(wood, '#ffffff', .18), { ink: .95 }); s.flat(star(x - 30, y - 97, 6), '#fff3c8');
  s.shape(`M${x - 48} ${y - 46}C${x - 52} ${y - 66} ${x - 12} ${y - 66} ${x - 8} ${y - 46}Z`, LINEN, { ink: .6 }); if (c && !c.rests) small(s, x - 29, y - 68, c.up);
  // its blanket has a colour of everybody who made it
  const all = c?.colours?.length ? c.colours : [PLAIN], cover = `M${x - 16} ${y - 40}C${x - 22} ${y - 58} ${x - 4} ${y - 67} ${x + 14} ${y - 66}C${x + 36} ${y - 66} ${x + 54} ${y - 58} ${x + 52} ${y - 40}Z`; s.shape(cover, all[0], { ink: .8 });
  const n = all.length, W = 72 / n; if (n > 1) s.clip(cover, () => all.forEach((q, i) => { const a = x - 22 + i * W; if (i) s.flat(`M${a} ${y - 72}L${x + 60} ${y - 72}L${x + 60} ${y - 36}L${a + 6} ${y - 36}Z`, q); })); s.mark(`M${x + 2} ${y - 58}Q${x + 22} ${y - 62} ${x + 42} ${y - 54}`, mix(all[0], '#ffffff', .5), .7); s.line(cover, .8);
  if (c?.rests) for (const [a, b, q] of [[14, -68, '#fff3c8'], [27, -65, '#ffd3e0']]) s.shape(star(x + a, y + b, 8), q, { ink: .5 });          // at rest: paper stars on a smooth blanket
  s.shape(`M${x - 56} ${y - 48}L${x + 56} ${y - 48}L${x + 47} ${y - 10}C${x + 20} ${y - 4} ${x - 20} ${y - 4} ${x - 47} ${y - 10}Z`, wood, { ink: 1 }); s.shape(box(x - 60, y - 53, 120, 9, 4), mix(wood, '#ffffff', .22), { ink: .8 });
  if (c) { const rows = plate(c.name), two = rows.length > 1, h = Math.min(two ? 8 : 10, ...rows.map(t => 74 / ([...t].length * .965))); s.shape(two ? box(x - 43, y - 41, 86, 27, 3) : box(x - 43, y - 36, 86, 19, 3), '#fff3d2', { ink: .5 }); rows.forEach((t, i) => write(s, t, x, y + (two ? i * 11.4 - 33.2 : -26), h, '#4a3426', Math.min(.6, h * .075))); } else for (let i = -2; i < 3; i++) s.line(`M${x + i * 17} ${y - 42}L${x + i * 15} ${y - 7}`, .35, DARK);
}
// How they grow is measured here in another way than in a kitchen doorway.
function giraffe(s, x, y) {
  s.shape(box(x, y - 164, 25, 164, 4), '#ffd98a', { ink: .8 }); for (const [a, b, r] of [[7, -150, 4], [18, -128, 5], [7, -96, 4.5], [18, -76, 4], [8, -44, 5], [18, -22, 4]]) s.flat(circle(x + a, y + b, r), '#e0a04a');
  for (const q of [6, 17]) { s.pen([[x + q, y - 188], [x + q + (q > 10 ? 3 : -3), y - 201]], .7, .6, '#b9762f'); s.flat(circle(x + q + (q > 10 ? 3 : -3), y - 203, 3), '#b9762f'); } s.shape(`M${x - 3} ${y - 160}C${x - 8} ${y - 194} ${x + 30} ${y - 196} ${x + 30} ${y - 178}C${x + 42} ${y - 178} ${x + 46} ${y - 164} ${x + 34} ${y - 160}Z`, '#ffd98a', { ink: .85 }); s.dab(x + 15, y - 177, 1.8, 2.4, INK); s.line(`M${x + 27} ${y - 167}q5 2 8 -1`, .4);
  for (const [t, b] of [['1K', -101], ['1M', -123], ['1B', -145]]) { s.pen([[x, y + b], [x + 34, y + b]], .55, .55, '#8a5a3a'); write(s, t, x + 44, y + b, 9, '#4a4f8a', .5); }
}
function mobile(s, x) {
  s.line(`M${x} 0L${x} 26`, .4); s.pen([[x - 62, 34], [x, 25], [x + 62, 34]], .9, .9, DARK); const hang = (a, y0, l, draw) => { s.line(`M${x + a} ${y0}L${x + a} ${l}`, .3); s.at(x + a, l, 1, 0, 1, () => draw(s)); };
  hang(-60, 34, 58, s => planet(s, 0, 9, 10, '#ff9d8a')); hang(-30, 29, 76, s => { s.shape(circle(0, 9, 9), '#fff0c0', { ink: .6 }); s.shape(circle(5, 6, 7.5), '#a9b6e3', { ink: 0 }); }); hang(2, 25, 50, s => planet(s, 0, 10, 11, '#86c7f2', null)); hang(32, 29, 72, s => s.shape(star(0, 10, 10), '#ffd65c', { ink: .55 }));
  hang(60, 34, 54, s => { s.shape('M-15 4L-23 -1L-21 21L-15 16Z', RED, { ink: .5 }); s.shape('M-17 3C-6 -2 14 0 23 10C14 21 -6 22 -17 17Z', '#fff6e0', { ink: .65 }); s.flat('M-15 13L20 13C12 20 -6 21 -15 16Z', RED); for (const q of [-7, 1, 9]) s.flat(circle(q, 7, 2), '#e8a92e'); });          // the ship herself
}
// The cradles stand before the people, who look into them over the rim.
export function cradles(s, w, h, all) { PLACES.forEach(([x, y], i) => cradle(s, x, h - FLOOR + y, all?.[i])); }
export function nursery(s, w, h, _, o = {}) {
  const f = shell(s, w, h, '#a9b6e3', '#a9775a', 'stars'), sill = f - 96, win = `M${w - 152} ${sill}L${w - 152} 66C${w - 152} 38 ${w - 134} 26 ${w - 112} 26L${w - 14} 34L${w - 14} ${sill}Z`, flames = [];
  // ahead of her: more stars than anybody has names for, and one that is a little nearer
  s.shape(win, SKY, { ink: 1.1 }); s.clip(win, () => { stars(s, w - 150, 28, 134, sill - 34, 26, 1203); for (const [a, b, l] of [[-132, 60, 20], [-100, 128, 26], [-58, 44, 18], [-44, 146, 22]]) s.mark(`M${w + a} ${b}l${l} 0`, '#8fa0e0', .5); s.shape(twinkle(w - 66, 92, 21), '#fff0b0', { ink: .5 }); }); s.shape(box(w - 164, sill - 4, 156, 12, 4), '#d9d3c4', { ink: .8 });
  giraffe(s, 14, f - 12); prop(s, 'bookshelf', 122, 88, .66); mobile(s, 248); rug(s, 70, f + 48, 304, '#c9b0ec');
  // the night light: a moon that somebody has put on the wall
  s.shape(circle(318, 118, 13), '#fff0c0', { ink: .7 }); s.line('M312 117q3 3 5 0M320 117q3 3 5 0M315 124q3 2 6 0', .4); flames.push([318, 118, 54, WARM]);
  // the rocking chair
  const x = w - 62, y = f + 26; s.tube(`M${x - 46} ${y - 2}Q${x} ${y + 17} ${x + 48} ${y - 5}`, 6, DARK, { ink: .8 }); s.shape(`M${x - 30} ${y - 118}C${x - 28} ${y - 134} ${x + 28} ${y - 134} ${x + 30} ${y - 118}L${x + 27} ${y - 32}L${x - 27} ${y - 32}Z`, wood, { ink: .9 }); for (const q of [-14, 0, 14]) s.line(`M${x + q} ${y - 116}L${x + q * .9} ${y - 40}`, .4, DARK); s.shape(box(x - 24, y - 88, 48, 48, 10), '#8fc7c0', { ink: .7 }); s.shape(box(x - 34, y - 44, 68, 14, 6), wood, { ink: .9 }); for (const q of [-28, 28]) s.pen([[x + q, y - 32], [x + q * 1.05, y + 6]], 1.1, 1, DARK);
  const glows = PLACES.flatMap(([a, b], i) => { const c = o.cradles?.[i]; return c && !c.rests ? [[a - 29, f + b - 78, c.up ? 96 : 34, WARM]] : []; });
  return { spots: { seat: [{ x, y: f + 40, pose: 'sit' }], stand: [{ x: 138, y: f + 14 }, { x: 372, y: f + 14 }, { x: 254, y: f + 12 }, { x: 52, y: f + 12, clip: true }], low: f + 54, captain: { x: 254, y: f + 16 } }, screens: {}, floor: f,
    front: 'cradles', frontY: f + 30, laid: o.cradles || [], flames, glows, hot: { cradles: [44, f - 78, 358, 126] } };
}
