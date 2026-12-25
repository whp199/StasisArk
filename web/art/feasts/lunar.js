// Lunar New Year: red lanterns, the year's animal cut out of paper, envelopes with good wishes
// in them, dumplings, mandarins. Two weeks later lanterns rise in the garden, with a wish on each.

import { INK, WHITE, box, circle, mix, petals, smooth, write } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { along, crowns, dot, glass, skyline, strung } from './hearts.js';

const RED = '#dc3440', DEEP = '#a81f30', DARK = '#6e1422', GOLD = '#ffcf52', AMBER = '#d9942a', PAPER = '#fff1d6', LEAF = '#3f9a5a', ORANGE = '#f79a35';
const f = h => h - FLOOR;

// ---- shapes that taper ------------------------------------------------------------------------
// The outline of something long and bendy: tails, necks, a whole dragon. `w(t)` is half as wide, from its beginning (0) to its end (1).
export function ribbon(points, w) {
  const p = smooth(points, 8), n = p.length - 1, L = [], R = []; for (let i = 0; i <= n; i++) { const a = p[Math.max(0, i - 1)], b = p[Math.min(n, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, q = typeof w === 'function' ? w(i / n) : w, x = (b[1] - a[1]) / l * q, y = -(b[0] - a[0]) / l * q; L.push(`${(p[i][0] + x).toFixed(1)} ${(p[i][1] + y).toFixed(1)}`); R.push(`${(p[i][0] - x).toFixed(1)} ${(p[i][1] - y).toFixed(1)}`); }
  return `M${L.join('L')}L${R.reverse().join('L')}Z`;
}
const moon = (x, y, r, a = 0, k = .45) => { const c = Math.cos(a), d = Math.sin(a), at = (u, v) => `${(x + u * c - v * d).toFixed(1)} ${(y + u * d + v * c).toFixed(1)}`; return `M${at(-r, 0)}Q${at(0, -r * 1.5)} ${at(r, 0)}Q${at(0, -r * 1.5 * k)} ${at(-r, 0)}Z`; };

// ---- the twelve animals ---------------------------------------------------------------------------
// Cut out of red paper, about 92 by 92 around (0,0), all of them looking to the right. `cut` lays down red paper, `hole` is where the scissors went through it.
const BEASTS = {
  rat(cut, hole, eye, plum) {
    cut(ribbon([[-30, 31], [-46, 28], [-47, 8], [-36, -4], [-34, -20], [-44, -28]], t => 3.6 - 2.2 * t)); cut(circle(22, -17, 11)); cut('M-32 34C-46 20 -40 -8 -16 -15C0 -20 14 -17 23 -9C34 -5 43 5 48 13C47 21 36 25 27 25C24 33 14 37 4 37L-18 37C-25 37 -29 37 -32 34Z'); cut(circle(5, -17, 14)); hole(circle(5, -17, 7.5)); eye(29, 4, 3.4); cut(circle(47, 13, 4)); for (const [x, y] of [[-16, 37], [14, 36]]) cut(`M${x - 11} ${y + 3}C${x - 11} ${y - 6} ${x + 10} ${y - 6} ${x + 12} ${y + 3}Z`); hole(moon(-24, 14, 9, -1.1)); hole(moon(-12, 6, 7, -.6)); plum(-4, 20, 8.4);
    return 'M41 18L50 28M39 19L42 31M42 7L54 1';
  },
  ox(cut, hole, eye, plum) {
    cut(ribbon([[-34, -4], [-45, 4], [-44, 20]], 2.4)); cut('M-50 18C-44 14 -38 20 -40 30C-46 32 -52 26 -50 18Z'); cut('M-26 12L-30 40L-19 40L-14 18Z'); cut('M10 14L8 40L19 40L22 14Z'); cut('M-38 0C-36 -16 -20 -20 -8 -16C0 -28 18 -30 26 -18L30 8C26 18 16 22 8 21L6 40L-5 40L-7 23L-20 22L-24 40L-36 40L-35 18C-39 12 -40 6 -38 0Z');
    cut('M14 -26C0 -28 -2 -44 10 -50C8 -40 16 -35 25 -31Z'); cut('M36 -29C48 -32 51 -43 43 -50C44 -41 38 -37 29 -33Z'); cut('M10 -22C2 -26 -4 -20 -4 -15C4 -11 10 -13 14 -17Z'); cut('M12 -24C16 -34 38 -34 41 -23C44 -14 50 -4 48 4C44 13 26 13 21 5C16 -4 9 -14 12 -24Z'); hole('M25 0C28 -7 45 -7 46 1C44 9 28 9 25 0Z'); eye(28, -16, 3.2); hole(moon(-22, 2, 8, -.5)); hole(moon(-26, 12, 6, -.8)); plum(-3, 2, 9.5);
    return 'M32 0l.4 .4M40 0l.4 .4';
  },
  tiger(cut, hole, eye, plum) {
    cut(ribbon([[-28, 10], [-44, 8], [-48, -10], [-38, -20], [-38, -32], [-46, -36]], t => 5 - 1.4 * t)); cut('M-22 12L-28 40L-15 40L-10 18Z'); cut('M12 12L10 40L23 40L24 12Z'); cut('M-32 6C-30 -12 -8 -16 8 -8L22 8L22 22L4 40L-8 40L-7 25L-18 24L-22 40L-35 40L-33 22C-35 16 -34 12 -32 6Z'); for (const x of [2, 38]) { cut(circle(x, -36, 9)); hole(circle(x, -36, 4)); } cut('M-5 -18C-6 -34 8 -42 20 -42C32 -42 46 -34 45 -18C44 0 32 8 20 8C8 8 -4 0 -5 -18Z');
    hole('M8 -4C8 -12 32 -12 32 -4C32 6 8 6 8 -4Z'); cut('M15 -10L25 -10L20 -4Z'); eye(9, -19, 3.4); eye(31, -19, 3.4); for (const [y, r] of [[-37, 6], [-32, 5], [-27, 7]]) hole(box(20 - r, y, r * 2, 2.4, 1)); hole(box(18.8, -36, 2.4, 10, 1)); for (const q of [-1, 1]) for (const y of [-12, -5]) hole(`M${20 + q * 25} ${y - 2}L${20 + q * 16} ${y}L${20 + q * 24} ${y + 3}Z`);
    for (const [x, y, a] of [[-25, 2, -1.2], [-15, -3, -1.4], [-5, -5, -1.5], [-22, 15, -1.2]]) hole(moon(x, y + 4, 7, a, .5)); for (const [x, y] of [[-46, 0], [-41, -17]]) hole(circle(x, y, 2)); return 'M20 -4L20 0M20 0Q16 3 13 1M20 0Q24 3 27 1';
  },
  rabbit(cut, hole, eye, plum) {
    cut(circle(-36, 25, 9)); cut('M20 -20C14 -34 18 -52 27 -50C35 -48 33 -32 29 -19Z'); hole('M23 -26C20 -36 23 -45 26 -44C30 -42 29 -33 27 -25Z'); cut('M-34 28C-40 6 -22 -10 -4 -7C6 -5 14 2 18 12L22 40L-22 40C-31 40 -33 35 -34 28Z'); cut('M9 -18C-6 -32 -12 -48 -4 -50C5 -52 16 -37 18 -23Z'); hole('M7 -25C-2 -34 -6 -44 -3 -45C2 -46 9 -36 12 -27Z');
    cut('M2 -8C1 -20 12 -26 23 -24C36 -21 43 -11 41 -3C39 6 28 9 17 8C7 7 2 0 2 -8Z'); eye(27, -10, 3.4); cut('M6 24C14 22 24 30 24 40L4 40C0 34 1 26 6 24Z'); hole(moon(-16, 22, 13, -.4)); hole(moon(-14, 27, 8, -.4)); plum(-4, 6, 8.4); hole(circle(14, -1, 3)); return 'M39 -6L34 -4M35 -1L50 2M35 1L48 8';
  },
  dragon(cut, hole, eye, plum) {
    const way = [[-48, 30], [-34, 42], [-12, 40], [4, 28], [0, 12], [-18, 5], [-35, -6], [-36, -22], [-22, -28], [-4, -20]], w = t => 1.5 + 9 * Math.min(1, t * 1.9), p = smooth(way, 8), n = p.length - 1;
    let d = ''; for (let i = 13; i < n - 8; i += 5) { const a = p[i], b = p[i + 5], m = p[i + 3], l = Math.hypot(b[0] - a[0], b[1] - a[1]), x = (b[1] - a[1]) / l, y = -(b[0] - a[0]) / l, q = w((i + 2) / n) + 7; d += `M${a[0]} ${a[1]}L${m[0] + x * q} ${m[1] + y * q}L${b[0]} ${b[1]}Z`; } cut(d); for (const [x, y, a] of [[-24, 45, .3], [2, 37, -.4], [-41, -6, 1.2]]) cut(leg(x, y, a)); cut(ribbon(way, w)); cut('M-46 34C-56 34 -58 26 -52 20C-50 24 -48 24 -47 20C-42 24 -42 32 -46 34Z');
    for (let i = 14; i < n - 8; i += 6) hole(moon(p[i][0], p[i][1] + 1, 4.6, Math.atan2(p[i + 1][1] - p[i][1], p[i + 1][0] - p[i][0]) + 1.57, .3));
    cut(ribbon([[20, -37], [20, -47], [12, -55]], t => 3 - 1.4 * t)); cut('M8 -38C-2 -40 -8 -46 -16 -48C-14 -40 -18 -36 -26 -37C-20 -31 -18 -27 -23 -20C-15 -22 -10 -16 -9 -7C-2 -12 4 -10 10 -10Z'); cut(ribbon([[11, -36], [6, -48], [-4, -53]], t => 3.2 - 1.6 * t)); cut(ribbon([[7, -46], [9, -52], [6, -57]], t => 2.4 - t));
    cut('M22 -6C28 4 24 14 14 18C16 10 10 6 8 -6Z'); cut('M-1 -20C-4 -33 5 -41 16 -40C23 -40 26 -35 31 -33C36 -34 39 -42 46 -40C53 -37 52 -26 45 -23L25 -20L23 -16L41 -13C46 -11 43 -3 35 -3C22 -1 4 -3 -1 -20Z'); hole('M28 -21L32 -21.6L30.6 -16.6ZM37 -22L41 -22.6L39.6 -17.6Z'); hole(circle(46, -34, 1.7)); hole(moon(8, -13, 6, 2.5)); eye(16, -28, 3.8); cut('M8 -35C14 -40 22 -38 25 -32C19 -34 14 -34 8 -35Z');
    cut('M24 25C18 14 27 11 25 2C31 5 34 9 34 13C38 10 41 6 40 1C49 9 51 24 43 30C36 35 28 33 24 25Z'); hole(circle(35, 22, 7.6)); hole(circle(35, 22, 3)); return 'M47 -26C56 -22 50 -12 57 -4M39 -24C41 -20 44 -18 48 -10';
  },
  snake(cut, hole, eye, plum) {
    cut(ribbon([[24, 34], [42, 36], [50, 26], [46, 17]], t => 6 - 4.6 * t)); cut(ribbon([[2, 4], [-16, -2], [-20, -14], [-8, -23], [6, -31], [18, -36]], t => 9.5 - t)); for (const [x, y] of [[-18, -9], [-12, -19], [0, -27]]) hole(moon(x, y, 5, -.7, .3));
    for (const [y, r, q] of [[31, 38, 10], [17, 31, 9.5], [4, 23, 9]]) { cut(box(-r - 2, y - q, r * 2, q * 2, q)); for (let i = 0; i < 5; i++) hole(`M${-r + r * .37 * i + r * .12} ${y}l${r * .13} -5l${r * .13} 5l${-r * .13} 5Z`); }
    cut('M4 -36C6 -48 24 -51 34 -44C42 -39 43 -31 36 -28C26 -23 8 -22 4 -36Z'); eye(24, -39, 3.6); hole(moon(13, -35, 4, 1.2)); return 'M39 -33L48 -31L54 -35M48 -31L53 -26';
  },
  horse(cut, hole, eye, plum) {
    cut('M-30 -6C-46 -16 -54 2 -47 16C-50 20 -50 26 -46 32C-38 26 -30 14 -28 4Z'); cut('M8 12L20 24L14 38L22 41L31 21L20 8Z'); cut('M-24 10L-20 26L-28 38L-20 41L-11 26L-12 12Z'); cut('M-32 -2C-30 -13 -12 -12 2 -12C8 -24 14 -36 26 -42L31 -51L35 -41C42 -36 49 -25 48 -19C45 -12 37 -13 32 -19L30 -19C31 -8 28 2 21 8C16 14 13 15 11 18L4 40L-5 40L-3 18C-11 16 -17 17 -22 16L-34 28L-31 40L-40 40L-44 26L-33 12C-35 8 -34 2 -32 -2Z');
    cut('M29 -47C18 -49 10 -42 9 -36C2 -36 -2 -30 -1 -25C-7 -24 -9 -18 -7 -13C0 -14 5 -12 9 -8C9 -20 16 -32 30 -40Z'); eye(34, -31, 3); hole(circle(44, -19, 1.6)); hole(moon(-24, 1, 7, -.9)); hole(moon(-17, 5, 6, -.8)); plum(4, 0, 8.4); hole(moon(-41, 10, 9, -1.5)); hole(moon(8, -28, 5, -.9)); hole(moon(2, -18, 5, -.9)); return 'M22 -10C25 -14 26 -18 26 -22';
  },
  goat(cut, hole, eye, plum) {
    cut('M-36 -4C-47 -12 -49 -3 -44 1C-40 5 -36 4 -32 4Z'); cut('M-24 14L-22 40L-13 40L-12 18Z'); cut('M8 14L6 40L15 40L18 14Z'); cut('M-36 2C-37 -12 -18 -14 0 -11L14 -26L32 -12C30 6 24 15 16 19L15 20L24 40L15 40L4 23L-16 23L-26 40L-35 40L-32 19C-35 13 -36 8 -36 2Z'); cut('M31 -8C31 2 34 10 38 15C42 8 43 0 42 -7Z');
    cut(ribbon([[25, -31], [22, -45], [10, -52], [-2, -47]], t => 4.6 - 3.6 * t)); cut(ribbon([[18, -30], [12, -44], [-4, -45], [-11, -33], [-4, -24]], t => 6 - 4.6 * t)); for (const [x, y, a] of [[14, -40, -1], [6, -45, -.2], [-4, -43, .5], [-9, -36, 1.2]]) hole(moon(x, y, 3.6, a + 1.57, .3)); cut('M15 -21C7 -24 1 -20 -1 -14C6 -10 13 -12 18 -16Z');
    cut('M13 -25C15 -35 27 -38 33 -31C39 -25 48 -17 47 -10C44 -3 33 -3 27 -7C19 -11 12 -15 13 -25Z'); eye(28, -23, 3.2); hole(circle(43, -12, 1.6)); for (const [x, y, r] of [[-26, 2, 7], [-13, -1, 7], [0, 0, 7], [-20, 13, 7], [-6, 12, 7], [8, 9, 6]]) hole(moon(x, y, r, 3.14, .5)); return 'M38 -5.5Q42 -6 45 -8';
  },
  monkey(cut, hole, eye, plum) {
    cut(ribbon([[-14, 34], [-34, 36], [-46, 20], [-40, 2], [-28, 2], [-28, 14]], t => 4 - 1.4 * t)); cut('M-16 40C-28 24 -20 2 0 0C20 0 28 18 22 40Z'); hole('M-6 34C-12 22 -8 10 2 10C13 10 16 22 11 34Z'); for (const x of [-20, 26]) { cut(circle(x, -22, 9.5)); hole(circle(x, -22, 4.5)); } cut('M-18 -24C-18 -42 -6 -48 0 -47L4 -54L7 -47C16 -47 24 -40 24 -24C24 -8 14 1 3 1C-8 1 -18 -8 -18 -24Z');
    hole('M3 -3C-10 -4 -14 -12 -10 -20C-16 -30 -6 -39 3 -31C12 -39 22 -30 16 -20C20 -12 16 -4 3 -3Z'); eye(-3, -23, 2.8, INK); eye(9, -23, 2.8, INK); cut(ribbon([[14, 12], [28, 14], [36, 2]], 4.4)); cut('M37 4C26 0 26 -14 37 -16C48 -14 48 0 37 4Z'); cut('M37 -14C40 -22 48 -22 50 -18C46 -13 41 -13 37 -14Z'); hole(moon(33, -5, 5, -1.4)); for (const x of [-12, 16]) cut(`M${x - 11} 41C${x - 11} 31 ${x + 9} 31 ${x + 10} 41Z`); return 'M-2 -11Q3 -6 9 -11M1 -16l.4 .4M5 -16l.4 .4';
  },
  rooster(cut, hole, eye, plum) {
    for (const [q, ...way] of [[6, [-2, 0], [-4, -30], [-15, -47], [-32, -52]], [6.6, [-6, 2], [-15, -28], [-30, -40], [-47, -34]], [6.6, [-10, 4], [-24, -16], [-40, -22], [-54, -12]], [6, [-12, 8], [-28, -4], [-43, -4], [-53, 8]], [5, [-12, 12], [-28, 8], [-40, 11], [-47, 21]]]) cut(ribbon(way, t => q * Math.sin(Math.PI * Math.min(1, .2 + t * .8)))); cut('M-6 24L-10 38L-18 41L4 41L-2 37L2 24ZM8 22L10 38L4 41L24 41L16 37L16 20Z'); cut('M22 -38C18 -46 24 -50 28 -45C30 -52 38 -51 37 -44C43 -47 46 -40 41 -35L26 -30Z'); cut('M34 -19C40 -16 40 -8 35 -7C30 -8 30 -15 34 -19Z');
    cut('M-22 6C-22 26 -4 32 10 27C24 21 30 6 28 -8C28 -14 38 -18 40 -26L50 -23L40 -31C38 -41 24 -42 19 -33C14 -24 16 -12 4 -6C-6 -2 -16 -4 -22 6Z'); eye(31, -31, 3.2); hole(moon(-2, 10, 12, .3)); hole(moon(0, 15, 8, .3)); hole(moon(2, 20, 5, .3)); for (const [x, y, a] of [[19, -18, 2.6], [22, -9, 2.6], [18, 0, 2.6]]) hole(moon(x, y, 5, a, .4)); for (const [x, y, a] of [[-28, 5, -.2], [-30, -8, -.2], [-27, -21, -.5], [-19, -36, -.7], [-8, -40, -1]]) hole(moon(x, y, 6, a, .4)); return '';
  },
  dog(cut, hole, eye, plum) {
    cut(ribbon([[-20, 32], [-40, 30], [-46, 12], [-36, 0], [-28, 8]], t => 5.6 - 1.8 * t)); cut('M-24 40C-34 22 -22 2 -4 -4L18 -6C22 8 22 22 22 40Z'); cut('M6 14C10 24 9 32 10 40L25 40C26 28 24 14 20 4Z'); cut('M-6 -20C-6 -38 10 -44 22 -39C29 -36 32 -31 36 -27L46 -24C51 -21 50 -12 45 -9C38 -5 32 -6 27 -5C16 1 -4 0 -6 -20Z'); cut('M4 -40C-10 -44 -20 -28 -16 -10C-13 -4 -5 -6 -2 -13C2 -20 8 -26 8 -34Z'); hole('M-3 -3C6 3 16 2 22 -4L23 3C16 8 4 9 -5 3Z'); cut(circle(13, 9, 5.5)); hole(circle(13, 9, 2));
    eye(23, -26, 3.4); cut(circle(46, -22, 4.4)); cut('M33 -7C36 0 43 0 43 -8Z'); hole(moon(-8, 24, 12, -.5)); hole(moon(-7, 29, 7, -.5)); hole(moon(-11, -22, 7, -1.2)); return 'M46 -17C44 -11 38 -10 32 -12';
  },
  pig(cut, hole, eye, plum) {
    cut(ribbon([[-34, 0], [-46, -4], [-46, -14], [-38, -12], [-42, -2], [-50, 2]], 2)); cut('M-22 24L-20 40L-9 40L-8 26Z'); cut('M14 24L12 40L23 40L24 22Z'); cut('M12 -24C10 -36 18 -42 24 -40C28 -34 28 -26 24 -20Z'); cut('M-38 8C-40 -16 -16 -28 6 -26C22 -26 32 -18 36 -9L45 -9C50 -6 50 8 45 11L36 12C32 22 24 28 13 30L11 40L0 40L-2 32L-16 32L-20 40L-31 40L-31 26C-36 20 -38 14 -38 8Z'); cut('M2 -22C-6 -34 0 -44 7 -43C14 -38 17 -28 15 -20Z');
    hole('M43 -5C47 -5 47 7 43 7C40 7 40 -5 43 -5Z'); eye(25, -9, 3.4); plum(-14, 4, 13.7); hole(moon(-26, 17, 7, -1)); hole(moon(6, 16, 7, 2.6)); hole(circle(20, 3, 3)); hole(moon(6, -32, 5, -1.3)); return 'M34 14Q29 17 25 14';
  },
};
const leg = (x, y, a) => { const c = Math.cos(a), d = Math.sin(a), at = (u, v) => `${(x + u * c - v * d).toFixed(1)} ${(y + u * d + v * c).toFixed(1)}`; return `M${at(-4, -6)}L${at(-3, 4)}L${at(-8, 9)}L${at(-2, 8)}L${at(0, 12)}L${at(2, 8)}L${at(8, 9)}L${at(3, 4)}L${at(4, -6)}Z`; };
export function beast(s, name, back = PAPER, red = RED) {
  const cut = d => s.shape(d, red, { ink: .5, inkColor: DARK }), hole = d => dot(s, d, back), eye = (x, y, r, c) => { if (c) return dot(s, circle(x, y, r), c); dot(s, circle(x, y, r * 1.35), back); dot(s, circle(x + r * .3, y, r * .72), DARK); }, plum = (x, y, r) => { hole([0, 1, 2, 3, 4].map(i => circle(x + Math.sin(i * 1.2566) * r * .58, y - Math.cos(i * 1.2566) * r * .58, r * .42)).join('')); dot(s, circle(x, y, r * .24), DARK); }, more = BEASTS[name](cut, hole, eye, plum); if (more) s.line(more, .5, DARK);
}

// ---- written with a brush --------------------------------------------------------------------------
// Stroke by stroke on a sheet of 100 by 100: [thick at the start, at the end, ...points]. Only characters that are certain.
const HAN = {
  福: [[9, 6, [18, 5], [28, 15]], [7, 8, [6, 29], [35, 25]], [8, 2, [35, 25], [24, 43], [3, 62]], [8, 7, [22, 47], [22, 97]], [5, 8, [27, 50], [39, 62]], [7, 8, [47, 11], [95, 8]], [7, 7, [55, 22], [57, 41]], [6, 7, [55, 22], [88, 20]], [7, 7, [88, 20], [86, 41]], [6, 6, [57, 40], [86, 39]], [8, 8, [49, 52], [51, 96]], [6, 7, [49, 52], [94, 50]], [8, 8, [94, 50], [93, 96]], [6, 6, [51, 72], [93, 71]], [7, 7, [72, 51], [72, 92]], [6, 7, [51, 93], [93, 92]]],
  春: [[7, 8, [24, 12], [78, 9]], [7, 7, [27, 27], [75, 25]], [7, 9, [7, 44], [95, 40]], [9, 2, [50, 1], [45, 27], [32, 50], [4, 70]], [4, 11, [55, 42], [70, 54], [97, 67]], [8, 8, [31, 58], [31, 98]], [6, 7, [31, 59], [70, 57]], [8, 8, [70, 57], [70, 98]], [6, 6, [32, 77], [69, 76]], [6, 7, [32, 95], [69, 95]]],
  回: [[9, 9, [11, 8], [12, 97]], [7, 8, [11, 9], [89, 7]], [9, 9, [89, 7], [88, 97]], [7, 8, [12, 93], [88, 92]], [8, 8, [34, 33], [35, 69]], [6, 7, [34, 34], [66, 33]], [8, 8, [66, 33], [65, 69]], [6, 6, [35, 66], [65, 65]]],
  大: [[8, 9, [7, 37], [94, 32]], [11, 2, [50, 3], [48, 36], [35, 68], [5, 95]], [5, 13, [50, 38], [66, 68], [97, 93]]],
  地: [[7, 7, [3, 35], [38, 31]], [9, 8, [20, 10], [21, 76]], [9, 3, [2, 82], [41, 67]], [6, 7, [42, 45], [88, 30]], [8, 6, [88, 30], [87, 52], [84, 62], [75, 58]], [8, 7, [66, 6], [66, 72]], [8, 9, [52, 22], [51, 68], [56, 88], [76, 92], [95, 87]], [8, 2, [95, 87], [97, 68]]],
  满: [[8, 5, [9, 9], [20, 20]], [8, 5, [3, 35], [14, 46]], [9, 3, [4, 93], [23, 62]], [6, 7, [31, 18], [98, 15]], [7, 7, [50, 5], [51, 28]], [7, 7, [78, 4], [77, 28]], [6, 7, [30, 39], [98, 36]], [8, 8, [37, 51], [37, 98]], [6, 6, [37, 52], [93, 50]], [8, 7, [93, 50], [93, 92], [83, 90]], [6, 2, [54, 38], [52, 62], [43, 82]], [3, 6, [53, 60], [61, 75]], [6, 2, [75, 38], [73, 62], [64, 82]], [3, 6, [74, 60], [83, 75]]],
  人: [[11, 2, [50, 4], [46, 38], [32, 70], [3, 95]], [5, 13, [48, 36], [63, 68], [97, 94]]],
  间: [[9, 6, [13, 3], [24, 14]], [9, 8, [11, 22], [12, 98]], [6, 7, [35, 12], [90, 9]], [9, 7, [90, 9], [90, 92], [78, 86]], [8, 8, [34, 34], [34, 81]], [6, 6, [34, 35], [68, 34]], [8, 8, [68, 34], [68, 81]], [6, 6, [35, 57], [67, 56]], [6, 6, [35, 78], [67, 77]]],
};
export function brush(s, ch, x, y, size, color = GOLD, turn = 0) { s.at(x, y, size / 100, turn, 1, () => { for (const [a, b, ...way] of HAN[ch]) { s.pen(way.map(([p, q]) => [p - 50, q - 50]), a * 1.25 / s.lineWidth, b * 1.25 / s.lineWidth, color); const [p, q] = way.at(-1); dot(s, circle(p - 50, q - 50, b * .6), color); } }); }


// ---- lanterns ------------------------------------------------------------------------------------------
const GLOW = '255,150,70';
// A round paper lantern with gold caps. (x, y) is its middle, `up` how long the cord above it is. Gives back its light.
export function lantern(s, x, y, r, { up = 12, c = RED, fringe = c, glow = GLOW } = {}) {
  const X = q => x + q * r, Y = q => y + q * r, dark = mix(c, '#4a0c1a', .4); if (up) s.line(`M${x} ${Y(-.9) - up}L${x} ${Y(-.9)}`, .5, '#8a5a2a');
  s.shape(`M${X(-.1)} ${Y(1.3)}L${X(.1)} ${Y(1.3)}L${X(.24)} ${Y(1.95)}L${X(-.24)} ${Y(1.95)}Z`, fringe, { ink: .5 }); s.line(`M${x} ${Y(.9)}L${x} ${Y(1.85)}`, .35, dark); s.shape(circle(x, Y(1.22), r * .14), GOLD, { ink: .4 });
  const body = `M${X(-.58)} ${Y(-.8)}C${X(-1.32)} ${Y(-.62)} ${X(-1.32)} ${Y(.62)} ${X(-.58)} ${Y(.8)}L${X(.58)} ${Y(.8)}C${X(1.32)} ${Y(.62)} ${X(1.32)} ${Y(-.62)} ${X(.58)} ${Y(-.8)}Z`; s.shape(body, c, { ink: .8 }); s.flat(`M${X(-.3)} ${Y(-.7)}C${X(-.7)} ${Y(-.4)} ${X(-.7)} ${Y(.4)} ${X(-.3)} ${Y(.7)}L${X(.3)} ${Y(.7)}C${X(.7)} ${Y(.4)} ${X(.7)} ${Y(-.4)} ${X(.3)} ${Y(-.7)}Z`, mix(c, '#ffd98a', .3));
  s.line([-.68, -.26, .26, .68].map(q => `M${X(q * .7)} ${Y(-.78)}C${X(q * 1.4)} ${Y(-.4)} ${X(q * 1.4)} ${Y(.4)} ${X(q * .7)} ${Y(.78)}`).join(''), .32, dark); for (const q of [-.98, .76]) s.shape(box(X(-.62), Y(q), r * 1.24, r * .24, 2), GOLD, { ink: .5 }); return [x, y, r * 2.1, glow];
}
// A wish on its way up: open below, where the flame is. Somebody wrote on it.
export function wish(s, x, y, k, i, c = '#ffb45c') {
  s.at(x, y, k, ((i * 7) % 5 - 2) * .04, 1, () => {
    s.shape('M-19 -17C-21 -31 21 -31 19 -17L14 21C8 25 -8 25 -14 21Z', c, { ink: .75 }); s.flat('M-17 -2L17 -2L13 20C8 23 -8 23 -13 20Z', '#ffe6a6'); if (k < .7) return;
    s.line('M-7 -26L-5 22M7 -26L5 22', .28, mix(c, '#8a3a1a', .55)); s.pen([[-10, -14], [0, -15], [9, -13]], .45, .3, '#a3322e'); s.pen([[-9, -7], [i % 2 ? 6 : 1, -7]], .45, .3, '#a3322e'); s.shape('M0 15C4 19 4 24 0 24C-4 24 -4 19 0 15Z', '#fff6d0', { ink: .3, inkColor: '#e8862c' });
  }); return [x, y + 9 * k, 46 * k, '255,170,80'];
}
// Paper, a brush and ink, for whoever still has a wish.
export function blank(s, X, Y) { s.shape(`M${X - 22} ${Y}L${X - 26} ${Y - 30}C${X - 24} ${Y - 40} ${X + 14} ${Y - 40} ${X + 16} ${Y - 30}L${X + 12} ${Y}Z`, '#ffe2b0', { ink: .7 }); s.line(`M${X - 13} ${Y - 35}l2 33M${X + 5} ${Y - 36}l-1 34`, .28, '#c98b3a'); s.pen([[X + 40, Y - 12], [X + 51, Y - 46]], 1.1, .9, '#b97b45'); s.pen([[X + 51, Y - 46], [X + 54, Y - 57]], 1.7, .3); s.shape(`M${X + 28} ${Y - 19}L${X + 52} ${Y - 19}L${X + 49} ${Y}L${X + 31} ${Y}Z`, '#3f6fc4', { ink: .65 }); s.line(`M${X + 31} ${Y - 11}l18 0`, .4, WHITE); }
// The first ones float where one can see them best, later ones fill up the rest of the sky, and none goes through the glass. `skies`: [x0, x1, y0, y1, how many, size].
export function wishes(s, w, h, n, skies, c) {
  const all = []; let i = 0; for (const [x0, x1, y0, y1, m, q] of skies) for (let j = 0; j < m && i < n; j++, i++) { const x = x0 + (x1 - x0) * ((j * .618 + .35) % 1), k = q * (1 - (j % 3) * .11); all.push([x, Math.max(y0 + (y1 - y0) * ((j * .414 + .3) % 1), glass(w, h, x) + 34 * k), k, i]); }
  return all.reverse().map(([x, y, k, i]) => wish(s, x, y, k, i, Array.isArray(c) ? c[i % c.length] : c));
}

// ---- what hangs and stands about ---------------------------------------------------------------------------
export const bumps = (x, y, rx, ry, n, out = 1.2) => { let d = ''; for (let i = 0; i < n; i++) { const a = i / n * 6.2832, b = (i + 1) / n * 6.2832, m = (a + b) / 2; d += `${i ? 'L' : 'M'}${x + Math.cos(a) * rx} ${y + Math.sin(a) * ry}Q${x + Math.cos(m) * rx * out} ${y + Math.sin(m) * ry * out} ${x + Math.cos(b) * rx} ${y + Math.sin(b) * ry}`; } return d + 'Z'; };
// The year's animal in a round frame, all of it one piece of red paper on a cream one.
export function medallion(s, x, y, r, name) {
  s.at(x, y, r / 70, 0, 1, () => { s.shape(bumps(0, 0, 66, 66, 22, 1.13), RED, { ink: 1 }); for (let i = 0; i < 22; i++) { const a = (i + .5) / 22 * 6.2832; dot(s, circle(Math.cos(a) * 62.5, Math.sin(a) * 62.5, 2.7), PAPER); } s.shape(circle(0, 0, 57), PAPER, { ink: .7, inkColor: DARK }); if (BEASTS[name]) { const k = { dragon: .84, snake: .86, rooster: .87 }[name] || .94; s.at(0, name === 'dragon' ? 3 : 1, k, 0, 1, () => beast(s, name)); } else brush(s, '福', 0, 0, 70, RED); });
}
function diamond(s, x, y, r, ch, turn) { s.shape(`M${x} ${y - r}L${x + r} ${y}L${x} ${y + r}L${x - r} ${y}Z`, RED, { ink: .85 }); s.line(`M${x} ${y - r * .86}L${x + r * .86} ${y}L${x} ${y + r * .86}L${x - r * .86} ${y}Z`, .45, GOLD); brush(s, ch, x, y, r * .98, GOLD, turn); }
function couplet(s, x, y, text) { s.shape(box(x - 18, y, 36, 132, 2), RED, { ink: .75 }); s.line(box(x - 14.5, y + 3.5, 29, 125, 1), .3, GOLD); [...text].forEach((ch, i) => brush(s, ch, x, y + 21 + i * 30, 24)); }
// Red paper over a door, cut through and fringed below.
function pennant(s, x, y, w, h, i = 0) { const n = 5; let d = `M${x} ${y}L${x + w} ${y}L${x + w} ${y + h}`; for (let k = 0; k < n; k++) d += `L${x + w - (k + .5) * w / n} ${y + h - 9}L${x + w - (k + 1) * w / n} ${y + h}`; s.shape(d + 'Z', i % 2 ? '#e8474a' : RED, { ink: .6 }); const c = x + w / 2, e = y + h * .42; dot(s, i % 2 ? circle(c, e, w * .2) + circle(c - w * .33, e, 2) + circle(c + w * .33, e, 2) : `M${c} ${e - w * .3}L${c + w * .3} ${e}L${c} ${e + w * .3}L${c - w * .3} ${e}Z`, GOLD); dot(s, circle(c, e, w * .09), DEEP); }
export function envelope(s, x, y, a = 0, k = 1, i = 0) { s.at(x, y, k, a, 1, () => { s.shape(box(-12, -18, 24, 36, 2), i % 3 === 1 ? DEEP : RED, { ink: .6 }); s.line('M-11 -12Q0 -2 11 -12', .35, GOLD); s.shape(circle(0, -4, 4.6), GOLD, { ink: .35 }); s.line('M-5 8L5 8M-3 12L3 12', .5, GOLD); }); }
export function mandarin(s, x, y, r, leaf) { s.shape(`M${x - r} ${y}C${x - r} ${y - r * 1.08} ${x + r} ${y - r * 1.08} ${x + r} ${y}C${x + r} ${y + r * .98} ${x - r} ${y + r * .98} ${x - r} ${y}Z`, ORANGE, { ink: .6 }); s.mark(`M${x - r * .55} ${y - r * .1}q${r * .1} ${-r * .36} ${r * .42} ${-r * .42}`, '#ffe0a8', .7); if (leaf) s.shape(`M${x} ${y - r * .7}C${x + r * .2} ${y - r * 1.5} ${x + r} ${y - r * 1.6} ${x + r * 1.3} ${y - r * 1.2}C${x + r * .9} ${y - r * .7} ${x + r * .4} ${y - r * .6} ${x} ${y - r * .7}Z`, LEAF, { ink: .5 }); }
const pile = (s, x, y, r) => { for (const [a, b, l] of [[-2, 0], [0, 0], [2, 0], [-1, 1.65], [1, 1.65, 1], [0, 3.3, 1]]) mandarin(s, x + a * r * .98, y - r * .9 - b * r, r, l); };
// A little tree full of kumquats, with good wishes tied to it.
function kumquats(s, x, y) {
  const c = y - 152; s.pen([[x, y - 58], [x + 3, y - 98]], 2.6, 2, '#8a5a3a'); s.shape(bumps(x, c, 55, 64, 13, 1.24), '#3a8a52', { ink: 1 }); for (const [a, b, q] of [[-34, -26, 34], [2, -52, 30], [-10, 8, 38], [14, -14, 32]]) s.scribble(x + a, c + b, q, 15, '#2a6e40', { n: 5, width: .8 });
  for (const [a, b] of [[-40, -20], [-22, -44], [2, -56], [26, -42], [44, -16], [-6, -30], [12, -22], [-26, -2], [30, 4], [-46, 14], [4, 6], [48, 22], [-14, 22], [20, 34], [-32, 38], [0, 50]]) s.shape(circle(x + a, c + b, 6.6), ORANGE, { ink: .5 });
  for (const [a, b, e, i] of [[-34, 26, .12, 0], [34, 22, -.14, 1], [-4, -8, .06, 2], [-24, -28, -.1, 3], [28, -22, .1, 0]]) { s.line(`M${x + a} ${c + b - 22}l0 10`, .4, GOLD); envelope(s, x + a, c + b, e, .74, i); }
  s.shape(`M${x - 36} ${y - 56}L${x + 36} ${y - 56}L${x + 27} ${y}L${x - 27} ${y}Z`, '#f7f3ea', { ink: .9 }); s.mark(`M${x - 28} ${y - 15}q7 -9 14 0t14 0t14 0t14 0M${x - 26} ${y - 6}l52 0`, '#3f6fc4', .8); s.shape(circle(x, y - 33, 9), '#3f6fc4', { ink: .3 }); dot(s, circle(x, y - 33, 3.6), '#f7f3ea'); s.shape(box(x - 42, y - 66, 84, 13, 4), RED, { ink: .8 }); s.line(`M${x - 35} ${y - 59.5}L${x + 35} ${y - 59.5}`, .4, GOLD);
}
// The cat is not one of the twelve: nobody woke it for the great race, and it has not forgotten. In Vietnam the rabbit's year belongs to the cat, so then it is content.
function cat(s, x, y, glad) {
  s.at(x, y, 1.2, 0, 1, () => { const C = '#f0a24e', D = '#c06a22'; s.shape(ribbon([[14, -5], [29, -5], [35, -16], [29, -26]], t => 4.6 - t), C, { ink: .6 }); s.shape('M-15 0C-21 -14 -12 -30 0 -30C12 -30 21 -14 15 0Z', C, { ink: .7 }); s.shape('M-19 -37L-18 -57L-7 -49Q0 -51 7 -49L18 -57L19 -37C19 -22 -19 -22 -19 -37Z', C, { ink: .75 }); s.line('M-3.4 -48l0 5M3.4 -48l0 5M0 -49l0 7', .5, D);
    if (glad) s.line('M-11 -37Q-8 -42 -5 -37M5 -37Q8 -42 11 -37M-4 -31Q-2 -28 0 -31Q2 -28 4 -31', .55); else { s.line('M-13 -42L-4 -38M13 -42L4 -38M-3.4 -28Q0 -31.5 3.4 -28', .6); dot(s, circle(-8, -36, 1.9) + circle(8, -36, 1.9)); } dot(s, 'M-2 -34L2 -34L0 -32Z', D); s.line('M-15 -33l-8 -2M-15 -30l-8 1M15 -33l8 -2M15 -30l8 1', .3);
    s.shape('M-38 -25L37 -26L38 8L-37 9Z', '#e2c08e', { ink: .7 }); for (const q of [-13, 13]) s.shape(box(q - 5, -30, 10, 8, 4), C, { ink: .5 }); (glad ? ['MY', 'YEAR'] : ['I WAS', 'ASLEEP']).forEach((a, i) => write(s, a, 0, -15 + i * 13.5, 8, INK, .68)); });
}
// Half moons of dough with pleats. They do not all have to look alike.
function dumpling(s, x, y, i = 0, a = 0) { s.at(x, y, 1, a, 1, () => { if (i === 4) { s.shape(petals(0, 0, 14, 7.5, 5, .1, 1.1), '#fff4dc', { ink: .6 }); s.line('M0 -4l0 .5M-4 1l0 .5M4 1l0 .5', .4, '#b89a6a'); return; } s.shape('M-16 7C-18 -6 -7 -13 0 -13C7 -13 18 -6 16 7C9 10 -9 10 -16 7Z', '#fff4dc', { ink: .6 }); s.line('M-10 -7Q-9 -3 -6 -1M-4 -11Q-3 -6 -2 -4M4 -11Q3 -6 2 -4M10 -7Q9 -3 6 -1', .35, '#b89a6a'); }); }
function steamer(s, x, y) { for (const [a, b, i, e] of [[-15, -45, 0, -.05], [15, -45, 2, .05], [-31, -38, 1, -.06], [31, -38, 3, .06], [0, -40, 4, .1]]) dumpling(s, x + a, y + b, i, e); s.shape(box(x - 50, y - 27, 100, 27, 5), '#dba866', { ink: .75 }); s.line(`M${x - 48} ${y - 10}l96 0`, .4, '#96632e'); for (const q of [-30, -10, 10, 30]) s.line(`M${x + q} ${y - 24}l0 13`, .3, '#96632e'); s.shape(box(x - 54, y - 34, 108, 10, 4), '#ecc88a', { ink: .7 }); for (const q of [-20, 2, 24]) s.mark(`M${x + q} ${y - 58}c5 -7 -5 -11 0 -18`, WHITE, .9); }
// There should be some left over every year: the word for that sounds like the word for fish.
export function carp(s, x, y, k = 1) { s.at(x, y, k, 0, 1, () => { s.line('M0 -44L0 -22M0 20L0 32', .5, AMBER); s.shape('M22 0L44 -18C40 -6 40 6 44 18Z', ORANGE, { ink: .6 }); s.shape('M-8 -16C0 -28 14 -26 18 -14Z', ORANGE, { ink: .6 }); s.shape('M-36 2C-26 -20 6 -22 26 0C6 22 -26 22 -36 2Z', RED, { ink: .8 }); for (const [a, b] of [[-6, -7], [-6, 7], [4, 0], [12, -7], [12, 7], [-14, 0]]) s.line(moon(a, b, 5, 1.57, .5), .4, GOLD); s.shape(circle(-24, -3, 3.6), WHITE, { ink: .35 }); dot(s, circle(-24.6, -3, 1.7)); s.shape('M-5 33L5 33L8 50L-8 50Z', GOLD, { ink: .5 }); s.shape(circle(0, 31, 4), RED, { ink: .4 }); }); }

// The dragon that is carried through the streets, only that here it hangs from the glass. It has its eye on a pearl. `x` is the end of its tail.
function danceDragon(s, x, y) {
  const way = [[0, 118], [34, 88], [84, 70], [134, 88], [178, 112], [226, 104], [268, 72], [312, 58], [350, 72]].map(([a, b]) => [x + a, y + b]), w = t => 2 + 16 * Math.min(1, t * 2.6), p = smooth(way, 8), n = p.length - 1, off = (i, q) => { const a = p[Math.max(0, i - 1)], b = p[Math.min(n, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]); return [p[i][0] + (b[1] - a[1]) / l * q, p[i][1] - (b[0] - a[0]) / l * q]; };
  for (const i of [12, 26, 42, 56]) { const [a, b] = p[i]; s.line(`M${a} ${b}L${a + 4} ${b - 90}`, .35, '#b9a98a'); } let fin = '', fringe = ''; for (let i = 3; i < n - 3; i += 3) { const a = off(i, w(i / n)), m = off(i + 1, w(i / n) + 13), b = off(i + 3, w((i + 3) / n)); fin += `M${a}L${m}L${b}Z`; const c = off(i, -w(i / n)), d = off(i + 1, -w(i / n) - 10), e = off(i + 3, -w((i + 3) / n)); fringe += `M${c}Q${d} ${e}Z`; }
  s.shape(fin, LEAF, { ink: .5 }); s.shape(fringe, GOLD, { ink: .5 }); s.shape(ribbon(way, w), RED, { ink: .9 }); s.shape(`M${x + 8} ${y + 112}C${x - 14} ${y + 108} ${x - 30} ${y + 92} ${x - 26} ${y + 80}C${x - 18} ${y + 88} ${x - 12} ${y + 86} ${x - 14} ${y + 76}C${x - 4} ${y + 84} ${x + 8} ${y + 96} ${x + 8} ${y + 112}Z`, LEAF, { ink: .7 });
  for (let i = 8; i < n - 4; i += 3) { const a = Math.atan2(p[i + 1][1] - p[i - 1][1], p[i + 1][0] - p[i - 1][0]), r = w(i / n) * .42; for (const q of [-.42, .42]) { const [X, Y] = off(i + (q > 0 ? 1 : 0), w(i / n) * q); s.line(moon(X, Y, r, a - 1.57, .5), .35, GOLD); } }
  s.at(x + 362, y + 74, 1.15, .06, 1, () => {
    s.shape('M4 -34C-10 -46 -16 -40 -28 -46C-24 -34 -34 -30 -42 -30C-34 -22 -30 -18 -38 -8C-28 -10 -24 -2 -28 10C-16 4 -10 6 -6 14C2 6 8 4 14 6Z', ORANGE, { ink: .7 }); s.shape('M22 10C28 22 22 32 10 36C14 26 6 22 4 8Z', WHITE, { ink: .5 }); for (const way of [[[14, -30], [16, -44], [8, -54]], [[4, -30], [-2, -44], [-12, -50]]]) s.shape(ribbon(way, t => 4 - 2 * t), GOLD, { ink: .6 });
    s.shape('M24 -8L48 -14L42 4L20 4Z', '#8a1c2c', { ink: 0 }); s.shape('M22 4C30 -4 36 -2 42 0C40 6 30 8 22 4Z', '#ff8fa0', { ink: .4 }); s.shape('M-8 -14C-12 -30 2 -40 16 -38C24 -38 28 -32 34 -30C40 -31 44 -39 52 -36C60 -32 58 -20 50 -17L27 -13L22 -5L46 -2C52 1 48 12 38 12C20 15 0 12 -8 -14Z', RED, { ink: .9 }); s.shape('M30 -14L36 -15L33.6 -7ZM42 -16L48 -17L45.6 -9Z', WHITE, { ink: .35 }); s.shape('M-2 -28C6 -40 22 -38 28 -26C20 -30 10 -30 -2 -28Z', LEAF, { ink: .5 });
    s.shape(circle(14, -21, 7.4), WHITE, { ink: .6 }); dot(s, circle(16, -20.6, 3.8)); s.shape(circle(51, -28, 2.6), DEEP, { ink: 0 }); s.pen([[52, -20], [64, -14], [60, -2], [70, 6]], .7, .4, GOLD); s.shape(moon(4, 0, 9, 2.6), GOLD, { ink: .35 });
  }); s.line(`M${x + 482} ${y - 4}L${x + 482} ${y + 30}`, .35, '#b9a98a'); s.at(x + 482, y + 50, 1, .1, 1, () => { s.shape('M-15 7C-29 -11 -11 -17 -15 -33C-3 -29 1 -21 1 -15C9 -21 11 -27 9 -33C25 -21 27 3 13 13C3 19 -9 17 -15 7Z', ORANGE, { ink: .7 }); s.shape(circle(0, 0, 11), '#fff0c0', { ink: .6 }); });
}
function lionHead(s, x, y) {
  s.at(x, y, 1, 0, 1, () => {
    s.shape(bumps(0, -46, 50, 46, 14, 1.2), GOLD, { ink: .8 }); s.shape('M-44 -40C-46 -84 46 -84 44 -40C44 -10 34 0 0 0C-34 0 -44 -10 -44 -40Z', RED, { ink: .9 }); for (const q of [-1, 1]) { s.shape(`M${q * 22} -78C${q * 26} -98 ${q * 48} -94 ${q * 44} -74Z`, RED, { ink: .7 }); s.shape(`M${q * 6} -58C${q * 10} -72 ${q * 32} -72 ${q * 38} -58C${q * 28} -62 ${q * 16} -62 ${q * 6} -58Z`, WHITE, { ink: .5 }); }
    for (const q of [-1, 1]) { s.shape(circle(q * 20, -46, 11), WHITE, { ink: .7 }); if (q < 0) dot(s, circle(q * 20 + 1, -45, 5.4)); s.shape(circle(q * 34, -26, 6), GOLD, { ink: .4 }); } s.shape(circle(0, -72, 7), '#dff2ff', { ink: .5 }); s.shape(circle(0, -36, 10), LEAF, { ink: .6 }); s.shape('M-32 -22C-16 -28 16 -28 32 -22C30 -2 -30 -2 -32 -22Z', '#7a1626', { ink: .7 }); s.shape('M-26 -23L-10 -26L-12 -18L-24 -17ZM10 -26L26 -23L24 -17L12 -18Z', WHITE, { ink: .35 }); s.shape('M-14 -10C-8 -16 8 -16 14 -10C8 -5 -8 -5 -14 -10Z', '#ff8fa0', { ink: .4 }); for (let i = -4; i < 5; i++) s.pen([[i * 8, -4], [i * 9, 9]], 1.1, .3, WHITE);
  });
}

export const lunar = {
  lounge(s, w, h, o) {
    const F = f(h), flames = []; diamond(s, 86, 98, 54, '福', Math.PI); couplet(s, 172, 58, '福满人间'); couplet(s, 852, 58, '春回大地');
    medallion(s, w / 2, 90, 74, o.animal); pile(s, 214, F - 124, 9);
    for (const [x, y, r] of [[w * .355, 37, 18], [w * .645, 37, 18], [w * .262, 76, 31], [w * .738, 76, 31]]) flames.push(lantern(s, x, y, r, { up: y - r * .9 }));
    // a tray of envelopes next to the little tree
    kumquats(s, 964, F + 42); const X = 859, Y = F - 86; for (const [i, a] of [-.46, .46, -.24, .24, 0].entries()) envelope(s, X + a * 74, Y - 25 + Math.abs(a) * 16, a * .8, 1.12, i % 2 ? 0 : 1); s.shape(`M${X - 37} ${Y}L${X - 45} ${Y - 14}L${X + 45} ${Y - 14}L${X + 37} ${Y}Z`, '#5a2030', { ink: .8 }); s.line(`M${X - 37} ${Y - 8}L${X + 37} ${Y - 8}`, .5, GOLD);
    cat(s, 868, F + 40, o.animal === 'rabbit');
    return { flames, hot: { envelopes: [812, F - 178, 206, 222] }, taken: [[800, 1016]] };
  },
  galley(s, w, h) {
    const F = f(h), flames = [120, 230, 340].map(x => lantern(s, x, 31, 17, { up: 16 })); steamer(s, 212, F - 146); carp(s, 456, 52, .84); pile(s, 419, F - 196, 9);
    s.shape(`M284 ${F - 98}L306 ${F - 98}L302 ${F - 89}L288 ${F - 89}Z`, WHITE, { ink: .55 }); s.flat(`M287 ${F - 97}L303 ${F - 97}L301 ${F - 94}L289 ${F - 94}Z`, '#6b3a22'); for (let i = 0; i < 6; i++) pennant(s, 38 + i * 53, F - 70, 42, 50, i); return { flames };
  },
  garden(s, w, h, o) {
    const flames = [], C = crowns(w, h, o.season); C.forEach(([x, y, k], i) => { for (const [a, b, r] of i % 2 ? [[-.45, 10, 17], [.5, 2, 14]] : [[0, 16, 19]]) if (glass(w, h, x + a * k) < y + b - r * 3) flames.push(lantern(s, x + a * k, y + b, r, { up: 14 })); });
    danceDragon(s, w * .247, 7); const l = w / 2; for (const [a, b] of [[-42, 118], [-10, 160], [36, 136], [14, 108]]) s.shape(`M${l + a} ${h - b}c-9 -8 -13 2 -2 3c-10 6 -4 11 2 0c6 11 12 6 2 0c11 -1 7 -11 -2 -3Z`, RED, { ink: .4 });
    if (o.lantern === undefined) return { flames };
    const X = w * .63 + 30, Y = h - 42; blank(s, X, Y);
    const sky = [1050, 24, 440, 110]; flames.push(...wishes(s, w, h, Math.min(o.lantern, 44), [[1118, 1480, 44, 98, 9, 1], [180, 560, 96, 150, 7, .85], [1500, 1860, 90, 150, 8, .85], [1046, 1110, 24, 60, 3, .5], [420, 560, 60, 110, 5, .5], [1060, 1500, 34, 120, 12, .46]]));
    return { flames, hot: { lanterns: o.lantern ? sky : [X - 34, Y - 60, 100, 66] } };
  },
  // Riddles hang between the lanterns. Whoever knows an answer keeps it to herself.
  library(s, w, h, o) {
    const mid = h * .47, flames = []; for (let i = 0; i < 9; i++) { const x = 24 + i * (w - 48) / 8; if (i % 2) { s.line(`M${x} ${mid + 16}l0 5`, .35, '#5a2a2a'); s.at(x, mid + 30, .92, (i % 4 - 2) * .06, 1, () => { s.shape(box(-8, -13, 16, 27, 1.5), i % 4 === 1 ? '#ffe08a' : PAPER, { ink: .5 }); write(s, '?', 0, 0, 13, DEEP, .9); }); } else flames.push(lantern(s, x, mid + 31, 10, { up: 6 })); }
    medallion(s, w / 2, 118, 42, o.animal); return { flames };
  },
  bridge(s, w, h, o) {
    const F = f(h), flames = []; strung(s, [[30, 32], [w * .36, 45], [w * .7, 52]], { sag: 9, gap: 62, color: AMBER }, (x, y, a, i) => flames.push(lantern(s, x, y + 21, 13, { up: 6 }))); diamond(s, w * .4, F - 74, 26, '福', 0); medallion(s, w * .83, 104, 38, o.animal); return { flames };
  },
  // The lion for the dance is being painted. One of its eyes is still missing.
  workshop(s, w, h) { const F = f(h); lionHead(s, 304, F - 88); for (const [x, c] of [[186, RED], [206, GOLD], [226, LEAF]]) { s.shape(box(x - 9, F - 88 - 15, 18, 15, 3), WHITE, { ink: .55 }); s.shape(box(x - 7, F - 88 - 17, 14, 5, 2), c, { ink: .4 }); } s.pen([[208, F - 104], [222, F - 136]], .9, .8, '#b97b45'); return {}; },
  reactor(s, w, h) { diamond(s, w / 2, 112, 48, '福', Math.PI); return { flames: [[36, 0], [w - 60, 0]].map(([x]) => lantern(s, x, 112, 19, { up: 20 })) }; },
  radio(s) { return { flames: [lantern(s, 181, 52, 21, { up: 32 })] }; },
  // Lanterns on a rope over the whole ship, and she wears the year's animal over her star.
  hull(s, P, o) {
    const S = skyline(P), G = P.by.garden, lamps = [], up = (x, y, a, q) => [x + Math.sin(a) * q, y - Math.cos(a) * q]; let rope = ''; const at = [];
    along(S.dome, 122, (x, y, a, i) => { const [X, Y] = up(x, y, a, 112); at.push([X, Y, x, y]); }, .07, .915); at.forEach(([X, Y, x, y], i) => { if (!(i % 4)) { s.pen([[x, y], [X, Y - 10]], 2.2, 1.6, '#8a5a3a'); s.shape(circle(X, Y - 14, 8), GOLD, { ink: .8 }); } if (i) { const [A, B] = at[i - 1]; rope += `${rope ? '' : `M${A} ${B}`}Q${(A + X) / 2} ${(B + Y) / 2 + 16} ${X} ${Y}`; } }); s.line(rope, 1, '#8a3a2a');
    at.forEach(([X, Y], i) => { if (i % 4) { const [x, y] = lantern(s, X, Y + 42, 33, { up: 10 }); lamps.push([x, y, '#ff9a4a', 5.4]); } }); for (const x of [-470, 58]) { s.pen([[x < 0 ? -434 : 20, -288], [x, -294]], 2, 1.6, '#8a5a3a'); lamps.push([...lantern(s, x, -238, 34, { up: 18 }).slice(0, 2), '#ff9a4a', 5.4]); }
    along(S.nose, 210, (x, y, a) => { s.pen([[x - 6, y], [x + 38, y - 14]], 2, 1.6, '#8a5a3a'); lamps.push([...lantern(s, x + 38, y + 34, 28, { up: 18 }).slice(0, 2), '#ff9a4a', 5]); }, .3, .92); medallion(s, P.width + 236, 146, 106, o.animal); return { lamps };
  },
};
