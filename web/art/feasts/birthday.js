// A birthday: a banner with the name, bunting, balloons tied to whatever stands still, and a
// cake. It comes on top of anything else the ship is wearing, so it keeps to the air.

import { WHITE, box, circle, star, dice, mix, write } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { bow, present } from './christmas.js';

const RED = '#e2584f', GOLD = '#ffd65c', SKY = '#5aa6e8', ROSE = '#ff9db0', MINT = '#7cc7a4', LILAC = '#b69ae6', PARTY = [RED, GOLD, SKY, ROSE, MINT, LILAC], INKS = ['#cf3b42', '#2f6fb8', '#2f8a5f', '#8650ba', '#c9661f'], CREAM = '#fff6e0', THREAD = '#8b7a96', f = h => h - FLOOR;
const name = o => o.name || 'Happy birthday!', on = (o, ...k) => k.some(x => (o.looks || []).includes(x));
// A birthday comes on any day, so something else may hang here already. Each place knows the looks that leave
// it empty; every other look counts as being in the way there.
export const free = (o, ...looks) => (o.looks || []).every(k => k === 'birthday' || k === 'ark' || looks.includes(k));
export const DOME = ['christmas', 'hearts', 'easter', 'midsummer', 'fireworks', 'carnival', 'meteors', 'pirate', 'halloween', 'harvest'], RIBS = ['christmas', 'nicholas', 'lucy'];

// ---- what hangs and floats ---------------------------------------------------------------
// A balloon with its middle at (x, y), 46 wide. `to`: what it is tied to.
export function balloon(s, x, y, k, c, to = null, lean = 0, thread = THREAD) {
  if (to) s.line(`M${x} ${y + 29 * k}Q${x + (to[0] - x) * .1} ${y + (to[1] - y) * .62} ${to[0]} ${to[1]}`, .42, thread);
  s.at(x, y, k, lean, 1, () => { s.shape('M-5 31L0 24L5 31Z', c, { ink: .6 }); s.shape('M0 27C-15 21 -24 5 -23 -8C-22 -24 -11 -32 0 -32C11 -32 22 -24 23 -8C24 5 15 21 0 27Z', c, { ink: .9 }); s.mark('M-14 -9Q-14 -19 -6 -24', mix(c, '#ffffff', .75), 1.5); });
}
// Many on one knot at (x, y): [x, y, colour] each, from the knot. The ones in front come last.
export function bunch(s, x, y, k, list, thread, knot = GOLD) { for (const [a, b, c] of list) balloon(s, x + a * k, y + b * k, k, PARTY[c], [x, y], a / 260, thread); bow(s, x, y, .72 * k, knot); }
// Paper triangles on a string that sags from point to point.
export function bunting(s, points, { sag = 14, w = 22, h = 25, gap = 5, first = 0, thread = THREAD } = {}) {
  let n = first; for (let i = 0; i < points.length - 1; i++) {
    const [x0, y0] = points[i], [x1, y1] = points[i + 1], m = Math.max(1, Math.round(Math.hypot(x1 - x0, y1 - y0) / (w + gap))); s.line(`M${x0} ${y0}Q${(x0 + x1) / 2} ${(y0 + y1) / 2 + sag * 2} ${x1} ${y1}`, .5, thread);
    for (let j = 0; j < m; j++) { const t = (j + .5) / m, k = n++; s.at(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + sag * 4 * t * (1 - t), 1, Math.atan2(y1 - y0 + sag * 4 * (1 - 2 * t), x1 - x0), 1, () => { s.shape(`M${-w / 2} -1L${w / 2} -1L0 ${h}Z`, PARTY[k % 6], { ink: .65 }); if (k % 2) s.flat(circle(0, h * .32, w * .14), WHITE); }); }
  }
}
// Where the name hangs in the lounge. It has to be read over the heads of a full room, so it is either the big banner in the window,
// beside the planet when that has dressed up and beside the leaves with everybody's thanks on them, or a narrow one under the ceiling,
// which leaves room for whatever hangs there: the words for the new year on the wall, the garland, the rocket, the parrot.
export const nameplate = o => free(o, 'christmas', 'hearts') ? { x0: 290, x1: 734, y: 46, big: true } : free(o, 'carnival') ? { x0: 268, x1: 570, y: 46, big: true } : free(o, 'harvest') ? { x0: 262, x1: 546, y: 46, big: true }
  : on(o, 'pirate') ? { x0: 594, x1: 838, y: 2, tall: 38, ends: 2, sides: [1] } : on(o, 'stars') ? { x0: 238, x1: 632, y: 5, sides: [-1] } : on(o, 'newyear', 'midsummer') ? { x0: 322, x1: 698, y: 3, ends: 2 } : { x0: 244, x1: 780, ...(on(o, 'lunar') ? { y: 3, tall: 15 } : { y: 5 }) };
// How a text fits a board best: in as few lines as it can be read in.
function set(text, w, h, top) {
  const words = String(text).toUpperCase().split(/\s+/).filter(Boolean), all = words.join(' ').length; let best = { score: 0 };
  for (let limit = Math.max(...words.map(t => t.length)); limit <= all; limit++) { const rows = ['']; for (const t of words) { const last = rows[rows.length - 1]; if (last && last.length + 1 + t.length > limit) rows.push(t); else rows[rows.length - 1] = last ? `${last} ${t}` : t; } const size = Math.min(top, w / (Math.max(...rows.map(r => r.length)) * .965), h / (rows.length * 1.5 - .5)), score = size * .84 ** (rows.length - 1); if (score > best.score + .01) best = { score, size, rows }; }
  return best;
}
// The banner: cloth between two points, every word in a colour of its own. Gives back its lower edge.
export function banner(s, x0, x1, y, text, { h = 60, top = 24, sag = 9, pad = 30, weight = 1, air = 1 } = {}) {
  const { rows, size } = set(text, x1 - x0 - pad * 2, h, top), edge = (size * .53 + 5) * air, H = (rows.length * 1.5 - .5) * size + edge * 2, m = (x0 + x1) / 2, W = x1 - x0, at = x => { const t = (x - x0) / W; return [y + sag * 4 * t * (1 - t), Math.atan(sag * 4 * (1 - 2 * t) / W)]; }, t = Math.min(34, H * .5);
  for (const q of [-1, 1]) { const x = q < 0 ? x0 : x1; s.shape(`M${x - q * 14} ${y + 9}L${x + q * t} ${y + 5}L${x + q * t * .55} ${y + 5 + H / 2}L${x + q * t} ${y + 5 + H}L${x - q * 14} ${y + H + 9}Z`, '#e9b9a8', { ink: .8 }); s.shape(`M${x} ${y + H}L${x - q * 14} ${y + H + 9}L${x - q * 14} ${y + H}Z`, '#b9685c', { ink: .6 }); }
  s.shape(`M${x0} ${y}Q${m} ${y + sag * 2} ${x1} ${y}L${x1} ${y + H}Q${m} ${y + H + sag * 2} ${x0} ${y + H}Z`, CREAM, { ink: 1 }); for (const q of [4.5 * air, H - 4.5 * air]) s.mark(`M${x0 + 6} ${y + q}Q${m} ${y + q + sag * 2} ${x1 - 6} ${y + q}`, ROSE, 1.1);
  let n = 0; rows.forEach((row, i) => { let x = m - row.length * size * .965 / 2; for (const word of row.split(' ')) { const w = word.length * size * .965, X = x + w / 2, [Y, a] = at(X); s.at(X, Y + edge + size * .5 + i * size * 1.5, 1, a, 1, () => write(s, word, 0, 0, size, INKS[n++ % INKS.length], Math.min(1.7, size / 13 + .15) * weight)); x += w + size * .965; } });
  return y + H + sag;
}
export function hat(s, x, y, k = 1, lean = 0, c = SKY, spots = GOLD) {
  s.at(x, y, k, lean, 1, () => { const d = 'M-19 0L-2 -46Q0 -49 2 -46L19 0Q0 7 -19 0Z'; s.shape(d, c, { ink: .85 }); s.clip(d, () => { for (const [a, b] of [[-8, -5], [6, -9], [-3, -19], [7, -24], [-2, -34], [14, -1]]) s.flat(circle(a, b, 3.1), spots); }); s.shape('M0 -56L3 -50L10 -52L6 -46L10 -40L3 -42L0 -36L-3 -42L-10 -40L-6 -46L-10 -52L-3 -50Z', spots, { ink: .55 }); });
}
const THREE = [[-30, -104, 3], [24, -117, 5], [-3, -150, 1]];
const confetti = (s, x0, x1, y0, y1, n, seed) => { const r = dice(seed); for (let i = 0; i < n; i++) s.at(x0 + r() * (x1 - x0), y0 + r() * (y1 - y0), 1, r() * 3, 1, () => s.shape(i % 3 ? box(-4.4, -2.6, 8.8, 5.2, 1) : circle(0, 0, 3.4), PARTY[i % 6], { ink: .3 })); };

// ---- the cake ----------------------------------------------------------------------------------
// It stands on (0,0), 116 wide and 112 high with its candles. Gives back what shines: the flames, or, once somebody has
// blown them out, the wish that goes up with the smoke of one candle. wish = [which candle, x, y of the star].
const SMOKE = '#aaa3bb', WISH = { case: [0, -33, -128], jars: [2, 3, -142], fridge: [4, 36, -114], machine: [3, 13, -133] };
function cake(s, x, y, k = 1, wish = null) {
  const out = []; s.at(x, y, k, 0, 1, () => {
    s.shape('M-58 -5L58 -5Q52 3 30 3L-30 3Q-52 3 -58 -5Z', WHITE, { ink: .8 }); s.shape(box(-48, -42, 96, 38, 6), '#f7d9a0', { ink: .9 }); s.mark('M-46 -21Q0 -18 46 -21', '#d8434a', 1.5);
    s.shape('M-50 -34C-52 -49 52 -49 50 -34L49 -28C46 -20 40 -22 38 -29C34 -33 30 -24 26 -23C20 -23 20 -31 14 -31C8 -31 10 -18 3 -18C-4 -18 -2 -31 -9 -31C-15 -31 -14 -24 -20 -24C-26 -24 -26 -32 -31 -32C-37 -31 -36 -21 -43 -22C-48 -23 -48 -29 -50 -34Z', ROSE, { ink: .8 });
    s.shape(box(-32, -74, 64, 34, 6), '#f7d9a0', { ink: .9 }); s.shape('M-34 -66C-36 -79 36 -79 34 -66L33 -60C30 -53 25 -56 23 -61C18 -64 17 -52 11 -52C5 -53 7 -62 0 -62C-7 -62 -5 -55 -11 -55C-17 -55 -17 -63 -22 -62C-27 -60 -27 -53 -31 -56C-34 -58 -33 -62 -34 -66Z', WHITE, { ink: .8 });
    for (const [a, c] of [[-41, 0], [-20.5, 2], [0, 1], [20.5, 4], [41, 5]]) s.shape(circle(a, -7, 5.4), [RED, GOLD, SKY, ROSE, MINT, LILAC][c], { ink: .5 }); for (const [a, b, c] of [[-26, -68, 0], [-14, -71, 2], [-3, -67, 4], [9, -71, 1], [20, -67, 5]]) s.flat(circle(a, b, 2), PARTY[c]);
    for (const [i, a] of [-22, -11, 0, 11, 22].entries()) { const b = -74 - (i % 2) * 2; s.shape(box(a - 3, b - 18, 6, 19, 1), [SKY, GOLD, RED, MINT, LILAC][i], { ink: .5 }); s.mark(`M${a - 3} ${b - 6}l6 -4M${a - 3} ${b - 13}l6 -4`, WHITE, .5);
      if (wish) {
        const d = i % 2 ? 1 : -1, [n, X, Y] = wish, to = Math.sign(X - a); s.line(`M${a} ${b - 18}q${-d} -3 ${d} -5`, .45);
        s.mark(`M${a + d} ${b - 25}${i === n ? `C${a - 5 * to} ${b - 37} ${X - 5 * to} ${Y + 9} ${X} ${Y}` : `c${4 * d} -4 ${-4 * d} -7 0 -10c${3 * d} -3 ${-2 * d} -5 ${d} -8`}`, SMOKE, .75); if (i === n) s.shape(star(X, Y, 8 / k, .5), GOLD, { ink: .5 }); continue;
      }
      s.shape(`M${a} ${b - 33}q5.5 8 0 13q-5.5 -5 0 -13Z`, '#ffb52e', { ink: .45 }); s.dab(a, b - 23.5, 1.6, 2.4, '#fff3c0'); out.push([x + a * k, y + (b - 25) * k, 26 * k, '255,190,96']); }
  }); return wish ? { lamps: [[x + wish[1] * k, y + wish[2] * k, '#ffd65c', .9]] } : { flames: out };
}
// Where a cake can stand: in the middle on the pastry case, else on the fridge, else on the coffee machine.
export const tops = o => [free(o, 'newyear', 'kings', 'nicholas', 'lucy', 'stars', 'fireworks', 'midsummer') && 'case', free(o, 'christmas', 'easter', 'hearts', 'shamrock') && 'fridge', 'machine'].filter(Boolean);
export const place = (o, top, F) => ({ case: on(o, 'fireworks', 'midsummer') ? [249, F - 146, .6] : [212, F - 146, .98], fridge: [434, F - 196, on(o, 'easter', 'hearts') ? .62 : .78], machine: [77, F - 150, .64] })[top];
// Where presents wait: on the floor between the stools, and on the fridge while nothing else is there. x, y of the lower left corner, w, h.
const FLOORED = [[202, 353, 42, 32], [292, 353, 42, 36], [109, 353, 42, 30], [208, 321, 30, 24], [297, 317, 32, 26], [114, 323, 32, 24], [212, 297, 24, 20], [302, 291, 24, 22], [118, 299, 24, 20]], ICED = [[390, 126, 32, 28], [426, 126, 26, 28], [455, 126, 24, 28], [404, 98, 26, 24], [433, 98, 30, 24], [420, 74, 26, 20]];

const DUCK = 'M-50 -30C-62 -36 -64 -48 -60 -54C-50 -46 -38 -44 -22 -44C-10 -44 0 -46 2 -56C-8 -70 0 -92 22 -92C42 -92 50 -76 45 -63L62 -58C64 -52 56 -48 42 -50C38 -42 44 -36 42 -22C40 -4 24 0 0 0C-28 0 -44 -10 -50 -30Z';
// Something that cannot be wrapped, wrapped.
function secret(s, x, y) {
  s.save().move(x, y); s.shape(DUCK, RED, { ink: 1 }); s.clip(DUCK, () => { for (const [a, b] of [[-46, -40], [-30, -30], [-12, -36], [4, -26], [-20, -12], [22, -10], [34, -30], [12, -62], [30, -78], [14, -84], [50, -57], [0, -8], [-40, -18], [32, -58]]) s.shape(star(a, b, 6, .5), GOLD, { ink: .2, inkColor: '#a8302f' }); }); s.line('M2 -56Q12 -46 32 -50M-40 -40Q-24 -24 -4 -28M-22 -44Q-14 -36 -16 -28M42 -22Q30 -28 24 -22M45 -63Q36 -64 32 -58', .4, '#8f2430'); for (const [a, b, q] of [[-28, -20, .3], [40, -44, 1.2]]) s.at(a, b, 1, q, 1, () => s.shape(box(-8, -4, 16, 8, 1), 'rgba(255,250,225,.75)', { ink: .3, inkColor: '#b9a88a' }));
  bow(s, 21, -48, .95, GOLD); s.line('M-56 -50Q-70 -60 -74 -72', .4); s.at(-78, -86, 1, -.12, 1, () => { s.shape(box(-25, -16, 50, 31, 3), CREAM, { ink: .7 }); write(s, 'NOT A', 0, -7.5, 8.6, '#3a3450', .7); write(s, 'DUCK', 0, 6.5, 8.6, '#3a3450', .7); }); s.restore();
}
// Last year's was one too. It holds the balloons on the pond.
function duck(s, x, y, k) { s.at(x, y, k, 0, 1, () => { s.shape(DUCK, GOLD, { ink: 1 }); s.shape('M-26 -34C-14 -40 8 -38 14 -28C12 -14 -10 -10 -24 -18C-30 -24 -30 -30 -26 -34Z', '#f2b93c', { ink: .7 }); s.shape('M43 -68L66 -62Q66 -52 42 -53Z', '#ee8a3a', { ink: .7 }); s.shape(circle(26, -72, 4.6), WHITE, { ink: .4 }); s.dab(27, -72, 2.2, 2.6, '#2a2636'); }); }
// A party game. The tail belongs at the other end.
function game(s, x, y, k = 1) {
  s.at(x, y, k, -.03, 1, () => {
    s.shape(box(-62, -43, 124, 84, 3), '#d8effb', { ink: .8 }); s.mark('M-56 30q8 -7 16 0t16 0t16 0t16 0t16 0t16 0t16 0', '#8fc4e6', .8); s.shape('M-48 12C-50 -22 -14 -32 12 -24C30 -18 38 -4 46 -2C48 4 44 12 36 14C14 28 -44 30 -48 12Z', '#4f7ac0', { ink: .85 }); s.flat('M-46 13C-30 26 8 26 30 16C8 20 -20 18 -46 13Z', '#dfeaf8'); s.shape(circle(-33, 2, 3), WHITE, { ink: .35 }); s.dab(-33.4, 2.2, 1.3, 1.5, '#2a2636'); s.line('M-46 14Q-38 16 -34 12', .45); s.pen([[-16, -30], [-20, -40]], .7, .4, '#5aa6e8');
    const fluke = (a, b, q) => s.at(a, b, 1, q, 1, () => { s.shape('M-3 8C-4 0 -10 -4 -18 -14C-8 -16 -2 -12 0 -6C2 -12 8 -16 18 -14C10 -4 4 0 3 8Z', '#4f7ac0', { ink: .75 }); s.shape(circle(0, 2, 2.8), RED, { ink: .35 }); }); fluke(-26, -26, -.5); fluke(14, 2, 2.6); for (const q of [-1, 1]) s.shape(circle(q * 56, -37, 2.6), GOLD, { ink: .35 }); s.save(); fluke(82, 12, .5); s.restore();
  });
}

export const birthday = {
  lounge(s, w, h, o) {
    const F = f(h), cards = on(o, 'christmas') && o.cards?.length, wall = free(o, 'christmas', 'hearts') && !cards && !on(o, 'ark'), { x0, x1, y, big, ends = 3, sides = [-1, 1], tall = 32 } = nameplate(o);
    if (big) {
      if (wall && !on(o, 'hearts')) bunting(s, [[4, 46], [148, 36], [288, 46]], { first: 1 }); if (x1 > 700) bunting(s, [[736, 46], [806, 38]], { sag: 8, first: 4 }); for (const [x, q] of [[x0, -14], [x1, 14]]) s.line(`M${x} 48L${x + q} 6`, .5, THREAD); banner(s, x0, x1, y, name(o));
      bunch(s, 246, F - 60, .92, cards ? [[12, -196, 1], [38, -152, 0], [4, -134, 2]] : [[-38, -168, 0], [4, -200, 1], [24, -148, 2], [-14, -124, 5]]); if (!on(o, 'harvest')) bunch(s, 778, F - 60, .86, [[-34, -168, 4], [0, -212, 3], [10, -158, 1]]);
    } else {
      banner(s, x0, x1, y, name(o), { h: tall, top: 20, sag: 4, pad: 14, air: .5 }); for (const [a, b, c] of [[26, 35, 5], [48, 19, 0], [18, 16, 1]].slice(3 - ends)) for (const q of sides) balloon(s, (q < 0 ? x0 : x1) + q * a, y + b, .54, PARTY[q < 0 ? c : [2, 2, 4, 0, 0, 3][c]], [(q < 0 ? x0 : x1) - q * 2, y + 29], q * a / 200);
    }
    if (free(o, 'christmas', 'hearts', 'harvest', 'halloween', 'easter', 'midsummer', 'fireworks', 'carnival', 'lunar', 'moon', 'meteors', 'pirate', 'stars')) hat(s, 152, F - 101, .78, .16); if (wall) game(s, ...(on(o, 'hearts') ? [53, 168, .62] : [82, 124])); confetti(s, 24, 800, F + 10, h - 8, 30, 77);
    if (free(o) && !on(o, 'ark')) { bunting(s, [[806, 38], [1020, 44]], { first: 1 }); bunch(s, w - 54, F - 28, .9, [[-34, -196, 5], [22, -212, 0], [-4, -166, 2]]); } return {};
  },
  galley(s, w, h, o) {
    const F = f(h), [top, next] = tops(o), high = next === 'fridge' && !on(o, 'ark'), [x, y, k] = place(o, top, F), wraps = o.wraps || [], spots = (high ? [...ICED, ...FLOORED] : FLOORED).slice(0, wraps.length);
    if (free(o, 'christmas', 'newyear', 'nicholas', 'lucy', 'martin', 'hearts', 'easter', 'midsummer', 'meteors', 'pirate', 'halloween', 'harvest') && !on(o, 'ark')) for (const p of o.magi ? [[[4, 9], [105, 5], [206, 7]], [[322, 6], [500, 9]]] : [[[4, 9], [120, 5], [230, 5], [340, 5], [500, 9]]]) bunting(s, p, { sag: 8, w: 17, h: 18, gap: 5 });
    if (top !== 'machine' && !on(o, 'newyear', 'stars') && !(on(o, 'ark') && next === 'machine')) for (const [a, b, c] of [[24, 92, 2], [43, 64, 3]]) balloon(s, a, b, .72, PARTY[c], [48, F - 146], (a - 40) / 120);
    const light = cake(s, x, y, k, o.blown && WISH[top === 'case' && k < .9 ? 'jars' : top]), order = spots.map((p, i) => [p, wraps[i]]).sort((a, b) => b[0][1] - a[0][1]); for (const [[X, Y, W, H], i] of order) present(s, X, Y, W, H, i);
    const hot = { cake: [x - 60 * k, y - 112 * k, 120 * k, 118 * k] }; if (spots.length) { const q = high ? spots.slice(0, 6) : spots, a = Math.min(...q.map(p => p[0])), b = Math.min(...q.map(p => p[1] - p[3])) - 10; hot.presents = [a - 4, b, Math.max(...q.map(p => p[0] + p[2])) - a + 8, Math.max(...q.map(p => p[1])) - b + 4]; } return { ...light, hot };
  },
  // On another feast the balloons go where it has left some air: to the duck, to the bench, or to a tree.
  garden(s, w, h, o) {
    const c = w * .5, light = o.night ? '#b9b2dc' : THREAD, only = (...k) => on(o, ...k) && free(o, 'christmas', ...k), low = on(o, 'midsummer') ? 56 : on(o, 'newyear', 'carnival', 'easter', 'meteors', 'pirate') ? 36 : 0, tie = (x, y, list) => bunch(s, c + x, h - y, 1.05, list.map(([a, b, i]) => [a, b + low, i]), light, RED);
    if (free(o, ...RIBS) && !on(o, 'ark')) bunting(s, [[c - 467, 58], [c - 270, 43], [c - 74, 29], [c + 123, 33], [c + 320, 46], [c + 491, 60]], { sag: 13, w: 26, h: 29, gap: 7, thread: light });
    if (free(o, 'christmas', 'newyear', 'hearts', 'blossom', 'shamrock') && !on(o, 'ark')) {
      const x = c - (on(o, 'hearts') ? 244 : on(o, 'newyear', 'blossom', 'shamrock') ? 346 : 366), alone = on(o, 'blossom', 'shamrock');
      if (!alone) for (const [a, b, i] of on(o, 'newyear') ? [[-18, 156, 2], [44, 164, 0], [12, 192, 1]] : on(o, 'hearts') ? [[-64, 230, 2], [48, 232, 4], [-8, 250, 1]] : [[-62, 186, 2], [42, 208, 0], [-8, 240, 1], [-12, 168, 4]]) balloon(s, x + 14 + a, h - b, 1.12, PARTY[i], [x + 14, h - 60], a / 290, light);
      duck(s, x, h - 12, .82); s.mark(`M${x - 64} ${h - 13}q12 -6 24 0t24 0t24 0t24 0`, WHITE, .8); if (alone) hat(s, x + 17, h - 84, .72, -.06, RED, GOLD); bow(s, x + 20, h - 54, .8, RED);
    }
    if (only('kings', 'lucy')) tie(-191, 96, THREE); if (only('nicholas')) tie(-318, 54, [[-26, -146, 2], [30, -156, 0], [0, -188, 1]]); if (only('halloween', 'harvest')) { tie(-576, 74, [[-32, -100, 3], [28, -88, 5], [0, -134, 1]]); tie(579, 74, [[-30, -90, 2], [30, -102, 4], [-2, -134, 0]]); }
    if (free(o, 'christmas', 'newyear', 'kings', 'lucy', 'carnival', 'easter', 'midsummer', 'meteors', 'pirate')) tie(270, 66, THREE); if (free(o, 'christmas', 'easter', 'fireworks', 'meteors', 'pirate', 'stars')) tie(388, 66, on(o, 'fireworks') ? [[-26, -66, 0], [26, -62, 2]] : [[-24, -128, 0], [18, -98, 2]]);
    if (free(o, ...RIBS, 'newyear', 'martin', 'hearts', 'lunar', 'moon', 'meteors', 'halloween')) hat(s, c + 2, h - 172, 1.35, .1, RED, GOLD); else if (only('easter', 'stars', 'harvest')) hat(s, c + 2, h - 166, .92, .1, RED, GOLD); else if (only('fool')) hat(s, c - 295, h - 122, 1.15, -.05, SKY, WHITE); return {};
  },
  bridge(s, w, h, o) {
    const F = f(h), x = w * .4; if (free(o, ...RIBS, 'hearts', 'carnival', 'midsummer', 'fireworks', 'pirate', 'halloween', 'harvest')) bunch(s, x - 30, F - 90, .96, [[-78, -118, 1], [-42, -160, 0], [-24, -106, 2]]);
    if (free(o, 'hearts', 'lunar', 'moon', 'fireworks', 'meteors', 'halloween', 'harvest')) hat(s, x + 4, F - 97, .7, .12, MINT, WHITE); return {};
  },
  reactor(s, w, h, o) {
    const c = w / 2, most = ['newyear', 'kings', 'nicholas', 'lucy', 'martin', 'hearts', 'easter', 'fireworks', 'meteors', 'stars', 'halloween', 'harvest']; if (free(o, ...most, 'christmas', 'midsummer')) { bunting(s, [[46, 74], [c - 62, 78]], { sag: 9 }); bunting(s, [[c + 62, 78], [w - 50, 74]], { sag: 9, first: 3 }); }
    if (free(o, ...most, 'lunar', 'moon', 'pirate')) hat(s, c + 35, 46, .68, .42, RED, GOLD); return {};
  },
  // One got away.
  library(s, w, h) { const y = h * .47 + 42; s.line(`M173 ${y + 26}C186 ${y + 52} 160 ${y + 74} 174 ${y + 100}S168 ${y + 132} 176 ${y + 146}`, .42, THREAD); balloon(s, 173, y, .86, RED); balloon(s, 64, 34, .86, GOLD, [70, 128]); return {}; },
  workshop(s, w, h, o) {
    if (!free(o, 'christmas', 'newyear', 'meteors')) return {}; const F = f(h); secret(s, 282, F - 88); s.shape(box(140, F - 101, 58, 13, 6), MINT, { ink: .7 }); s.shape(circle(140 + 6, F - 94.5, 6.5), CREAM, { ink: .6 }); s.mark(`M158 ${F - 100}l4 11M172 ${F - 100}l4 11M186 ${F - 100}l4 11`, WHITE, .8); return {};
  },
  // The name goes along outside, where everybody out here can read it: over the dome, or under the keel when something sits up there.
  hull(s, P, o) {
    const L = '#a9b4dc'; if (free(o, ...RIBS, 'newyear', 'kings', 'martin', 'stars', 'meteors', 'fireworks', 'midsummer', 'harvest')) bunch(s, -300, -302, 2.2, [[-70, -92, 4], [-106, -54, 2], [-28, -116, 0], [22, -100, 1], [-58, -56, 3], [-8, -70, 5]], L); if (on(o, 'ark')) return {};
    if (!free(o, ...DOME)) { const x0 = 930, x1 = 1640, y = 1402; for (const x of [x0, x1]) s.line(`M${x} ${y + 8}L${x + (x < 1200 ? 34 : -34)} 1356`, .9, L); banner(s, x0, x1, y, name(o), { h: 108, top: 58, sag: 16, pad: 40, weight: 1.35 }); return {}; }
    const x0 = on(o, 'harvest') ? 380 : 700, x1 = x0 + 1090, y = -584, low = banner(s, x0, x1, y, name(o), { h: 112, top: 62, sag: 20, pad: 60, weight: 1.35 }); for (const [x, q] of [[x0, -1], [x1, 1]]) { s.line(`M${x} ${low - 24}Q${x + q * 20} -400 ${x - q * 60} -262`, .8, L); for (const [a, b, c] of [[96, 60, 2], [132, -4, 0], [70, -14, 1]]) balloon(s, x + q * a, y + b + 24, 1.9, PARTY[(c + (q > 0 ? 3 : 0)) % 6], [x + q * 4, y + 30], q * .3, L); } return {};
  },
};
