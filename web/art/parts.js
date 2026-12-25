// What rooms are made of: walls and floors, windows onto space, furniture.

import { WHITE, box, circle, star, twinkle, mix, dice, petals } from './sketch.js';
import { TREASURES } from './treasures.js';
import { drawMade, drawWork, known, wallpaper } from './made.js';

export const SEG = 520, FLOOR = 62;                      // segment width, floor depth
export const wood = '#b97b45', RED = '#e2584f';

export function shell(s, w, h, wall, floor, pattern, motif) {
  const f = h - FLOOR;
  s.flat(box(0, 0, w, h, 10), wall); s.flat(`M0 ${h * .62}L${w} ${h * .62}L${w} ${h}L0 ${h}Z`, mix(wall, '#5a4668', .1));
  const r = dice(w * 7 + h * 3 + wall.charCodeAt(2) * 91), light = mix(wall, '#ffffff', .3);
  if (motif && known(motif.made)) wallpaper(s, known(motif.made), w, f - 14, wall); else if (pattern === 'stripes') for (let x = 20; x < w; x += 46) s.flat(`M${x} 0L${x + 20} 0L${x + 20} ${f}L${x} ${f}Z`, light);
  if (pattern === 'dots') for (let y = 26; y < f - 20; y += 44) for (let x = (y / 44 | 0) % 2 ? 22 : 44; x < w; x += 44) s.flat(circle(x, y, 4), mix(wall, '#ffffff', .5));
  if (pattern === 'stars') for (let i = 0; i < w / 24; i++) s.flat(twinkle(20 + r() * (w - 40), 16 + r() * (f - 60), 5 + r() * 6), mix(wall, '#fff3b0', .7));
  if (pattern === 'check') for (let y = 0; y < f; y += 40) for (let x = (y / 40) % 2 ? 0 : 40; x < w; x += 80) s.flat(`M${x} ${y}h40v40h-40Z`, light);
  if (pattern === 'waves') for (let y = 30; y < f; y += 40) { let d = `M0 ${y}`; for (let x = 0; x < w; x += 40) d += `q10 -12 20 0t20 0`; s.mark(d, light, .7); }
  if (pattern === 'panels') for (let x = 0; x < w; x += 104) s.line(`M${x} 0L${x} ${f}`, .3, mix(wall, '#20151a', .35));
  s.flat(`M0 ${f}L${w} ${f}L${w} ${h}L0 ${h}Z`, floor); s.line(`M0 ${f}L${w} ${f}`, .7);
  const plank = mix(floor, '#20151a', .45);
  for (let i = 1; i < 3; i++) s.line(`M0 ${f + i * 21}L${w} ${f + i * 21}`, .28, plank);
  for (let i = 0; i < w / 56; i++) { const x = r() * w, k = Math.floor(r() * 3); s.line(`M${x} ${f + k * 21}l0 20`, .28, plank); }
  return f;
}
export const SKY = '#1d2a5c';
export function stars(s, x, y, w, h, n, seed, inside = () => true) { const r = dice(seed); for (let i = 0; i < n; i++) { const X = x + r() * w, Y = y + r() * h; if (inside(X, Y)) s.flat(twinkle(X, Y, 3 + r() * 6), r() > .45 ? '#ffe58a' : WHITE); } }
export function planet(s, x, y, r, c, ring = '#ffe9b0') { s.shape(circle(x, y, r), c, { ink: .7 }); s.scribble(x - r * .4, y + r * .1, r * .8, r * .5, mix(c, '#7a2a3a', .3), { n: 5, width: .7 }); if (ring) s.pen([[x - r * 1.7, y + r * .6], [x, y + r * .12], [x + r * 1.7, y - r * .75]], .9, .6, ring); }
export function porthole(s, x, y, r, seed, p) {
  s.shape(circle(x, y, r + 13), '#d9d3c4'); s.shape(circle(x, y, r), SKY, { ink: .8 });
  s.clip(circle(x, y, r - 1), () => { stars(s, x - r, y - r, r * 2, r * 2, 11, seed); if (p) planet(s, x + r * .3, y + r * .28, r * .34, p); });
  for (let i = 0; i < 8; i++) { const a = i / 8 * 6.283 + .2; s.flat(circle(x + Math.cos(a) * (r + 7), y + Math.sin(a) * (r + 7), 2.4), '#a79f8c'); }
  s.mark(`M${x - r * .6} ${y - r * .3}L${x - r * .25} ${y - r * .68}`, WHITE, .9);
}
export function rug(s, x, y, w, c) { s.shape(`M${x} ${y}C${x + 10} ${y - 16} ${x + w - 10} ${y - 16} ${x + w} ${y}C${x + w - 10} ${y + 16} ${x + 10} ${y + 16} ${x} ${y}Z`, c, { ink: .7 }); s.mark(`M${x + 24} ${y}C${x + 40} ${y - 8} ${x + w - 40} ${y - 8} ${x + w - 24} ${y}C${x + w - 40} ${y + 8} ${x + 40} ${y + 8} ${x + 24} ${y}`, mix(c, '#ffffff', .6), .55); }
export function bed(s, x, y, w, c, pillow = WHITE) {
  s.shape(box(x, y - 104, 18, 104, 6), wood); s.shape(box(x + w - 14, y - 66, 14, 66, 6), wood); s.shape(box(x + 8, y - 56, w - 14, 34, 8), '#fffaf0'); s.shape(box(x + 22, y - 78, 64, 30, 13), pillow);
  s.shape(`M${x + 70} ${y - 62}C${x + 110} ${y - 76} ${x + w - 50} ${y - 74} ${x + w - 10} ${y - 60}L${x + w - 10} ${y - 22}L${x + 66} ${y - 22}Z`, c); s.shape(`M${x + 68} ${y - 62}C${x + 80} ${y - 72} ${x + 96} ${y - 72} ${x + 104} ${y - 68}L${x + 100} ${y - 24}L${x + 64} ${y - 24}Z`, mix(c, '#ffffff', .55), { ink: .7 }); s.scribble(x + w * .62, y - 40, 50, 18, mix(c, '#1b1a3a', .3), { n: 7, width: .9 });
}
export function desk(s, x, y, w, c = '#c98b52') { const d = mix(c, '#3a2016', .35); s.shape(box(x + 10, y - 72, 14, 72, 3), d, { ink: .8 }); s.shape(box(x + w - 24, y - 72, 14, 72, 3), d, { ink: .8 }); s.shape(box(x + w - 78, y - 72, 56, 50, 4), mix(c, '#3a2016', .18), { ink: .8 }); s.line(`M${x + w - 56} ${y - 48}l12 0`, .8); s.shape(box(x, y - 86, w, 16, 5), c); }
export function monitor(s, x, y, w, h, c = '#efe6d2') { s.shape(box(x + w / 2 - 22, y - 14, 44, 14, 3), mix(c, '#3a2a20', .25), { ink: .8 }); s.shape(box(x, y - h - 10, w, h, 12), c); s.shape(box(x + 9, y - h - 1, w - 18, h - 22, 6), '#26304f', { ink: .7 }); s.flat(circle(x + w - 15, y - 17, 3), '#7fe08a'); return { x: x + 9, y: y - h - 1, w: w - 18, h: h - 22 }; }
export function lights(s, x0, x1, y, n) { let d = `M${x0} ${y}`; const step = (x1 - x0) / 4; for (let i = 0; i < 4; i++) d += `Q${x0 + step * (i + .5)} ${y + 34} ${x0 + step * (i + 1)} ${y}`; s.line(d, .45, '#3f5a3a'); for (let i = 0; i < n; i++) { const t = (i + .5) / n * 4, k = t % 1; s.shape(circle(x0 + t * step, y + 68 * k * (1 - k) + 5, 6), ['#ffd65c', '#ff8f7a', '#8fd8ff', '#a7e6b0'][i % 4], { ink: .45 }); } }
// `name` is a treasure, or {made: 12} from somebody's chest, or {work: 5} from the gallery.
export function prop(s, name, x, y, k = 1, c, o) {
  if (name?.made) { const t = known(name.made), [z, up] = { egg: [.62, -28], pumpkin: [.58, 0], card: [.72, 0] }[t?.kind] || [1, 0]; if (t) s.at(x, y + up * k, k * z, 0, 1, () => { s.lineWidth /= z; drawMade(s, t); s.lineWidth *= z; }); } else if (name?.work) s.at(x, y, k, 0, 1, () => drawWork(s, name.work));
  else if (TREASURES[name]) s.at(x, y, k, 0, 1, () => TREASURES[name].draw(s, c, o));
}
