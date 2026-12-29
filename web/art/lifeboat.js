// The lower floor of the gallery: a hall with a hatch onto space, and before it the Life Boat in its
// davits. What stands in the boat is what the crew would like the world to have (stasisark/lifeboat.py).

import { WHITE, box, circle, dice, mix, write } from './sketch.js';
import { FLOOR, RED, SKY, planet, prop, shell, stars } from './parts.js';
import { inFrame } from './made.js';

const CREAM = '#fffaf0', NAVY = '#2a3768', ROPE = '#7a5a3a', HALF = 120, RIM = 118;          // half as long as the boat is, and how high its rim hangs
// The way up to the pictures. In the gallery only its upper end looks out of the floor.
export function ladder(s, x, y0, y1) { for (const q of [0, 26]) s.pen([[x + q, y0], [x + q, y1]], .9, .9, '#6b4a35'); for (let y = y1 - 16; y > y0 + 8; y -= 26) s.pen([[x, y], [x + 26, y]], .8, .8, '#6b4a35'); }
// The side of the boat that one sees. A look that puts something into the boat draws it once more, in front of it.
export function side(s, x, y = RIM) {
  s.shape(`M${x - HALF - 14} ${y - 6}C${x - HALF * .4} ${y + 10} ${x + HALF * .4} ${y + 10} ${x + HALF + 14} ${y - 6}C${x + HALF - 2} ${y + 56} ${x + HALF * .62} ${y + 82} ${x} ${y + 82}C${x - HALF * .62} ${y + 82} ${x - HALF + 2} ${y + 56} ${x - HALF - 14} ${y - 6}Z`, CREAM, { ink: 1.1 });
  s.flat(`M${x - HALF - 10} ${y + 2}C${x - HALF * .4} ${y + 18} ${x + HALF * .4} ${y + 18} ${x + HALF + 10} ${y + 2}L${x + HALF + 4} ${y + 17}C${x + HALF * .4} ${y + 32} ${x - HALF * .4} ${y + 32} ${x - HALF - 4} ${y + 17}Z`, RED);
  s.mark(`M${x - HALF + 18} ${y + 46}Q${x - HALF * .6} ${y + 68} ${x - 40} ${y + 74}`, '#e6dcc4', 1.1); write(s, 'Life Boat', x, y + 49, 18.5, NAVY, 1.1);
}
function ring(s, x, y) {
  s.shape(circle(x, y, 18), CREAM, { ink: .8 }); const p = (a, r) => `${(x + Math.cos(a) * r).toFixed(1)} ${(y + Math.sin(a) * r).toFixed(1)}`;
  for (let i = 0; i < 4; i++) { const a = i * 1.5708 + .4; s.flat(`M${p(a, 18)}A18 18 0 0 1 ${p(a + .75, 18)}L${p(a + .75, 8)}A8 8 0 0 0 ${p(a, 8)}Z`, RED); } s.shape(circle(x, y, 8), '#c5d3d6', { ink: .7 }); s.line(circle(x, y, 18), .8);
}
// One thing that is to go ashore. What has no picture is a sheet with writing on it.
function piece(s, it, x, y, w, h, a) {
  s.at(x, y, 1, a, 1, () => {
    if (it.aboard && it.cover) { s.shape(box(-w / 2, -h, w, h + 14, 2), '#d9a441', { ink: .7 }); s.shape(box(-w / 2 + 5, -h + 5, w - 10, h - 8, 1), WHITE, { ink: .4 }); inFrame(s, it, -w / 2 + 5, -h + 5, w - 10, h - 8); return; }
    s.shape(box(-w / 2 + 4, -h, w - 8, h + 14, 2), '#fff3d2', { ink: .7 }); for (let k = 0; k < 4; k++) s.pen([[-w / 2 + 11, -h + 12 + k * 9], [w / 2 - (k % 2 ? 20 : 12), -h + 11 + k * 9]], .5, .4, '#9a8a6a');
  });
}
export function lifeboat(s, w, h, _, o = {}) {
  const f = shell(s, w, h, '#d3e0e2', '#8a5f4a', 'panels'), x = w / 2, sill = f - 74, arch = `M58 ${sill}L58 108C58 14 ${w - 58} 14 ${w - 58} 108L${w - 58} ${sill}Z`;
  ladder(s, 8, 0, f + 10);
  // the hatch: when it opens there is nothing before her but stars
  s.shape(arch, SKY, { ink: 1.1 }); s.clip(arch, () => { stars(s, 60, 26, w - 120, sill - 36, 30, 411); planet(s, w - 104, 74, 15, '#ffb8c8'); }); s.shape(box(46, sill - 4, w - 92, 14, 4), '#d9d3c4', { ink: .8 });
  for (let i = 0; i < 7; i++) { const a = Math.PI * (1 - i / 6), X = x + Math.cos(a) * (w / 2 - 49), Y = 102 - Math.sin(a) * 82; s.flat(circle(X, Y, 3), mix('#d3e0e2', '#3a4a5a', .45)); }
  // two davits hold her, and what she carries looks over her side
  for (const q of [-1, 1]) { const X = x + q * 148; s.tube(`M${X} ${f + 8}L${X} 92C${X} 42 ${x + q * 96} 38 ${x + q * 92} 64`, 9, RED, { ink: .9 }); s.shape(box(X - 13, f - 2, 26, 14, 3), '#59627a', { ink: .8 }); s.line(`M${x + q * 92} 66L${x + q * 92} ${RIM + 4}`, .55, ROPE); s.shape(circle(x + q * 92, 68, 5), '#59627a', { ink: .5 }); }
  s.at(x - 72, RIM + 10, 1, -.14, 1, () => { s.tube('M0 0L0 -46', 5, '#c98b52', { ink: .6 }); s.shape('M-5 -42Q-13 -78 0 -84Q13 -78 5 -42Z', '#d9a066', { ink: .7 }); });          // an oar, for good luck
  const at = [[-38, 54, 50, -.06], [18, 60, 56, .02], [69, 50, 46, .07]]; (o.boat || []).slice(0, 3).forEach((it, i) => { const [dx, pw, ph, a] = at[i]; piece(s, it, x + dx, RIM + 6, pw, ph, a); });
  prop(s, 'lantern', x + 104, RIM + 8, .52); side(s, x); ring(s, w - 23, f - 170);
  s.shape(box(w - 36, f - 142, 24, 34, 2), '#fff3d2', { ink: .5 }); const r = dice(77); for (let i = 0; i < 4; i++) s.pen([[w - 31, f - 134 + i * 7], [w - 18 - r() * 5, f - 134 + i * 7]], .35, .3, '#8a7440');
  return { spots: { stand: [{ x: w * .5, y: f + 40, pose: 'back' }, { x: w * .27, y: f + 36, pose: 'back' }, { x: w * .66, y: f + 44 }, { x: w * .14, y: f + 48 }], captain: { x: w * .85, y: f + 50, pose: 'back' } }, screens: {}, hot: { boat: [x - HALF - 14, 62, HALF * 2 + 28, RIM + 24] }, floor: f };
}
