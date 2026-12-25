// Thanksgiving: a branch in a jug, and on it a paper leaf from everybody who is thankful for
// something. Sheaves, squash, and more pies than there are people.

import { WHITE, box, circle, star, dice, mix, write } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { bow } from './christmas.js';
import { pumpkin, shine } from './halloween.js';

const FALL = ['#e9a93c', '#d9642f', '#c23f34', '#f2c650', '#b0602e', '#9da548', '#ee8a3a', '#94424e'], WHEAT = '#eec55c', EAR = '#dc9a32', BARK = '#7b5641', RUST = '#c8552e', CREAM = '#fff4dc', GLOW = '#ffcf6a', DARK = '#3a2a2a', f = h => h - FLOOR;

// ---- what grew ------------------------------------------------------------------------------
const LEAF = [
  'M0 -36L6 -22L16 -28L14 -13L31 -14L24 -3L29 7L10 7L3 12L-3 12L-10 7L-29 7L-24 -3L-31 -14L-14 -13L-16 -28L-6 -22Z',
  'M0 -36C8 -35 11 -28 8 -23C17 -26 21 -16 14 -11C24 -11 24 1 14 2C20 6 15 14 6 11Q3 13 0 13Q-3 13 -6 11C-15 14 -20 6 -14 2C-24 1 -24 -11 -14 -11C-21 -16 -17 -26 -8 -23C-11 -28 -8 -35 0 -36Z',
  'M0 -38C13 -28 24 -12 17 2Q11 12 0 13Q-11 12 -17 2C-24 -12 -13 -28 0 -38Z',
];
const vein = i => i % 3 ? 'M0 10L0 -26M0 0L9 -8M0 0L-9 -8' : 'M0 10L0 -24M0 4L19 -7M0 4L-19 -7';
const blade = (s, c, i, k, said, bare) => { s.shape(LEAF[i % 3], c, { ink: .72 / Math.sqrt(k) }); if (!bare) s.mark(said ? 'M0 11L0 3M0 -20L0 -27' : vein(i), mix(c, '#3a1a10', .3), .5); };
// It hangs from (0,0). `said`: somebody has written on it.
export function leaf(s, x, y, k = 1, lean = 0, i = 0, said = false) {
  const c = FALL[i % FALL.length]; s.at(x, y, k, Math.PI + lean, 1, () => { s.save().move(0, -25); s.line('M0 12L0 25', .55, '#6b4226'); blade(s, c, i, k, said); if (said) s.line('M11 -14L-10 -13M12 -7L-11 -7M10 0L-3 1', .42, mix(c, '#2a1210', .82)); s.restore(); });
}
// One that grows outwards: the stem at (0,0), the tip where `turn` points (0 is up). `bare`: without veins.
export function grown(s, x, y, k, turn, i, bare = false) { s.at(x, y, k, turn, 1, () => { s.save().move(0, -14); blade(s, FALL[i % FALL.length], i, k, false, bare); s.restore(); }); }
// The veins of such a leaf as they lie in the room, for leaves that hardly touch: those of one colour are one stroke.
const veined = (x, y, k, turn, i) => { const c = Math.cos(turn) * k, q = Math.sin(turn) * k; return vein(i).replace(/(-?\d+) (-?\d+)/g, (_, u, v) => `${(x + u * c - (v - 14) * q).toFixed(1)} ${(y + u * q + (v - 14) * c).toFixed(1)}`); };
// Leaves and berries laid round something, open between two angles.
function ring(s, x, y, r, k, n, from = 0, to = 6.283) { let red = ''; for (let i = 0; i < n; i++) { const a = from + (to - from) * i / (to - from > 6.2 ? n : n - 1); grown(s, x + Math.cos(a) * (r - 6 * k), y + Math.sin(a) * (r - 6 * k), k, a + 1.571 + (i % 2 ? .42 : -.42), (i * 5) % 24); if (i % 2) for (const q of [-.1, .1]) red += circle(x + Math.cos(a + q) * r, y + Math.sin(a + q) * r, 4.6 * k); } s.shape(red, '#d8434a', { ink: .45 }); }
const EARS = 'M0 2C-7 -4 -9 -10 -5 -13C-11 -17 -11 -24 -5 -27C-9 -33 -7 -40 0 -47C7 -40 9 -33 5 -27C11 -24 11 -17 5 -13C9 -10 7 -4 0 2Z';
export function ear(s, x, y, lean, k = 1, plain = false) { s.at(x, y, k, lean, 1, () => { s.mark('M-3 -40L-8 -61M0 -44L1 -67M3 -40L10 -60', EAR, .34); s.shape(EARS, EAR, { ink: .62 }); if (!plain) s.mark('M0 -2L0 -40M-5 -13L0 -8L5 -13M-5 -27L0 -21L5 -27', '#fbe0a0', .55); }); }
// A sheaf that stands on (0,0), about 170 high.
export function sheaf(s, x, y, k = 1, c = RUST) {
  s.save().move(x, y, k); for (const [a, b] of [[-50, -.62], [50, .62], [-34, -.4], [34, .4], [-17, -.19], [17, .19], [0, .02]]) ear(s, a, -114 - (50 - Math.abs(a)) * .26, b, 1, true);
  s.shape('M-13 -66C-22 -84 -36 -100 -50 -112L-36 -116L-26 -124L-13 -124L0 -128L13 -124L26 -124L36 -116L50 -112C36 -100 22 -84 13 -66C16 -44 26 -18 38 0Q26 5 14 0Q4 5 -8 0Q-22 5 -38 0C-26 -18 -16 -44 -13 -66Z', WHEAT, { ink: .85 });
  s.line('M-9 -72Q-18 -92 -30 -106M-4 -72Q-7 -92 -11 -108M4 -72Q7 -92 11 -108M9 -72Q18 -92 30 -106M-8 -58Q-14 -28 -23 -3M0 -58L0 -4M8 -58Q14 -28 22 -4', .4, '#c98f34'); for (const [a, b, z] of [[-41, -.52, .9], [41, .52, .9], [-23, -.28, .94], [23, .28, .94], [0, 0, .98]]) ear(s, a, -92 - (41 - Math.abs(a)) * .16, b, z);
  s.shape(box(-17, -72, 34, 13, 6), c, { ink: .7 }); bow(s, 0, -64, .95, c); s.restore();
}
// Maize with all its colours, hung up by the husks.
export function cob(s, x, y, k, lean, i = 0) {
  const base = ['#f0b83c', '#c8492f', '#e8933a', '#7c3f52'][i % 4], r = dice(40 + i * 7), other = ['#fff0c0', '#8f3f4a', '#5a3f6a', '#f2c650', '#e2703a'], d = 'M0 14C15 14 18 34 15 58C13 78 6 90 0 92C-6 90 -13 78 -15 58C-18 34 -15 14 0 14Z';
  s.at(x, y, k, lean, 1, () => {
    s.shape(d, base, { ink: 0 }); s.clip(d, () => { for (let a = 0; a < 5; a++) for (let b = 0; b < 9; b++) if (r() < .42) s.flat(box(-16 + a * 6.6, 17 + b * 8.3, 6, 7.4, 2), other[Math.floor(r() * 5)]); s.line('M-9.4 10L-9.4 96M-2.8 10L-2.8 96M3.8 10L3.8 96M10.4 10L10.4 96', .22, '#6b3a1c'); let q = ''; for (let b = 1; b < 9; b++) q += `M-18 ${16.4 + b * 8.3}L18 ${16.4 + b * 8.3}`; s.line(q, .22, '#6b3a1c'); }); s.shape(d, null, { ink: .8, cover: false });
    for (const p of ['M0 2C-22 8 -26 30 -20 46C-14 36 -8 26 0 20Z', 'M0 2C22 8 26 30 20 46C14 36 8 26 0 20Z', 'M0 0C-9 8 -9 26 0 38C9 26 9 8 0 0Z']) s.shape(p, '#f3e0ac', { ink: .6 }); s.mark('M-15 18Q-18 28 -18 36M15 18Q18 28 18 36M0 8L0 28', '#d9bd7a', .5);
  });
}
// Everything round that keeps until spring.
export const SQUASH = {
  acorn: s => { s.shape('M0 -40C-24 -44 -30 -22 -24 -8C-19 2 -8 2 0 1C8 2 19 2 24 -8C30 -22 24 -44 0 -40Z', '#46704c', { ink: .85 }); s.flat('M9 -8C17 -8 21 -14 21 -22C15 -20 9 -16 9 -8Z', '#ee9a3c'); s.line('M-10 -39Q-18 -18 -9 0M1 -40L0 0M11 -39Q19 -18 9 0', .5, '#2c4a34'); s.shape('M-3 -40L-5 -49L5 -49L4 -40Z', '#c9a05c', { ink: .6 }); },
  butternut: s => { s.shape('M-4 -80C-17 -80 -18 -62 -17 -48C-16 -38 -28 -34 -28 -17C-28 -2 -14 1 0 1C14 1 28 -2 28 -17C28 -34 16 -38 15 -48C14 -62 14 -80 -4 -80Z', '#efc083', { ink: .9 }); s.mark('M-8 -68Q-10 -56 -9 -44M-19 -20Q-20 -10 -12 -6', '#fde2b8', 1.1); s.shape('M-6 -79L-8 -90L2 -90L0 -79Z', '#a8794a', { ink: .65 }); },
  turban: s => { s.shape('M-34 -18C-36 -2 -20 2 0 2C20 2 36 -2 34 -18C32 -30 -32 -30 -34 -18Z', CREAM, { ink: .85 }); s.mark('M-26 -20L-24 -2M-12 -18L-12 0M2 -18L2 1M15 -18L16 0M27 -20L25 -2', '#5f8a45', 1.1); s.shape('M-42 -26C-42 -46 -22 -52 0 -52C22 -52 42 -46 42 -26C42 -14 22 -14 0 -14C-22 -14 -42 -14 -42 -26Z', '#e2602e', { ink: .95 }); s.line('M-16 -50Q-24 -30 -16 -15M16 -50Q24 -30 16 -15', .5, '#a83c1c'); s.shape('M-4 -51L-3 -62L6 -61L5 -51Z', '#a8794a', { ink: .65 }); },
  patty: s => { s.shape('M-34 -10Q-40 -18 -31 -21Q-28 -30 -18 -28Q-10 -35 0 -30Q10 -35 18 -28Q28 -30 31 -21Q40 -18 34 -10Q22 2 0 2Q-22 2 -34 -10Z', '#fbeeb4', { ink: .85 }); s.line('M-18 -27Q-14 -18 -20 -8M0 -29L0 -8M18 -27Q14 -18 20 -8', .45, '#c9b05c'); s.shape('M-3 -30L-4 -39L5 -38L3 -30Z', '#7d9a4c', { ink: .6 }); },
  gourd: s => { s.shape('M-26 -16C-26 0 -12 2 0 2C16 2 26 -4 26 -18C26 -34 12 -36 8 -46C4 -58 14 -66 22 -62L25 -70C8 -78 -6 -66 -6 -50C-6 -36 -26 -34 -26 -16Z', '#f4c445', { ink: .9 }); s.clip('M-26 -16C-26 0 -12 2 0 2C16 2 26 -4 26 -18C26 -34 12 -36 8 -46C4 -58 14 -66 22 -62L25 -70C8 -78 -6 -66 -6 -50C-6 -36 -26 -34 -26 -16Z', () => s.flat('M-30 -16Q-22 -22 -14 -16T2 -16T18 -16T34 -16L34 8L-30 8Z', '#5f8f4c')); s.line('M22 -62L28 -72', 1.1, '#7a5a34'); },
  apple: s => { s.shape('M0 -20C-7 -25 -17 -21 -16 -10C-15 0 -7 3 0 1C7 3 15 0 16 -10C17 -21 7 -25 0 -20Z', '#d8434a', { ink: .75 }); s.mark('M-10 -12Q-10 -16 -7 -18', WHITE, .8); s.pen([[0, -20], [2, -28]], .6, .5, '#6b4226'); s.shape('M2 -25C6 -31 13 -30 14 -27C11 -22 6 -22 2 -25Z', '#7cb05c', { ink: .45 }); },
  pear: s => { s.shape('M0 -34C-7 -34 -8 -25 -10 -19C-14 -14 -15 -2 0 1C15 -2 14 -14 10 -19C8 -25 7 -34 0 -34Z', '#c9cc58', { ink: .75 }); s.flat(circle(6, -9, 4), '#e8a35a'); s.pen([[0, -34], [3, -42]], .6, .5, '#6b4226'); },
};
const put = (s, kind, x, y, k = 1, lean = 0, flip = 1) => s.at(x, y, k, lean, flip, () => { const q = k < .8 ? 1 / Math.sqrt(k) : 1; s.lineWidth *= q; SQUASH[kind](s); s.lineWidth /= q; });
const candle = (s, x, y, l = 30, c = CREAM) => { s.shape(box(x - 6, y - l, 12, l, 2), c, { ink: .6 }); s.shape(`M${x} ${y - l - 15}q6 8 0 13q-6 -5 0 -13Z`, '#ffc84a', { ink: .4 }); return [x, y - l - 8, 44, '255,190,96']; };

// ---- the branch -----------------------------------------------------------------------------------
// Boughs and the places on them where a leaf can hang, from the mouth of the jug.
const BOUGHS = [
  [2.9, 1, [0, 60], [-4, -30], [0, -96], [8, -160], [18, -212], [22, -248]], [2.3, .7, [-4, -40], [-34, -122], [-94, -170], [-170, -197], [-250, -210], [-322, -212]], [1.7, .55, [1, -100], [-24, -170], [-70, -214], [-130, -240], [-200, -248]], [1.6, .5, [-3, -26], [-40, -92], [-100, -126], [-170, -144], [-238, -142]],
  [1.8, .6, [-3, -56], [26, -112], [50, -166], [68, -218]], [1.3, .5, [-3, -14], [30, -58], [58, -82], [80, -88]], [.9, .35, [-250, -210], [-276, -232], [-306, -240]], [.9, .35, [9, -162], [-8, -198], [-30, -234]], [.8, .3, [-170, -144], [-200, -128], [-226, -110]],
];
const HANG = [[-318, -211], [-284, -210], [-248, -208], [-212, -203], [-176, -198], [-140, -187], [-104, -174], [-70, -152], [-196, -247], [-160, -244], [-126, -238], [-92, -224], [-62, -206], [-232, -141], [-196, -143], [-160, -141], [-124, -133], [-88, -119], [-54, -100], [20, -246], [12, -186], [-29, -232], [66, -214], [56, -180], [42, -146], [26, -110], [78, -87], [50, -76], [24, -48], [-300, -238]];
function branch(s, x, y, n) {
  s.save().move(x, y); for (const [a, b, ...p] of BOUGHS) { s.pen(p, a + .5, b + .4); s.pen(p, a - .25, Math.max(.15, b - .3), BARK); }
  const r = dice(611); for (let i = 0; i < 30; i++) { const at = (i * 11) % 30, [X, Y] = HANG[at], lean = (r() - .5) * .5, kind = Math.floor(r() * 24); if (i < n) leaf(s, X, Y, .86, lean, kind, true); }
  s.restore();
}
// The ones nobody has written on yet, and something to write with.
function blanks(s, x, y) { grown(s, x - 4, y - 18, .62, -.42, 3); grown(s, x + 5, y - 18, .56, .34, 1); s.at(x + 9, y - 14, 1, .5, 1, () => { s.shape(box(-3.4, -26, 6.8, 26, 1), '#5aa6e8', { ink: .5 }); s.shape('M-3.4 -26L0 -35L3.4 -26Z', '#f3dcb0', { ink: .45 }); }); s.shape(`M${x - 12} ${y - 20}L${x + 12} ${y - 20}L${x + 10} ${y}L${x - 10} ${y}Z`, WHITE, { ink: .75 }); s.mark(`M${x - 11} ${y - 12}L${x + 11} ${y - 12}`, RUST, 1.1); }
function jug(s, x, y) {
  s.save().move(x, y); s.tube('M34 -74C66 -78 66 -34 38 -32', 9, '#d9a878', { ink: .85 }); s.shape('M-26 -92L26 -92C24 -78 26 -74 36 -64C52 -46 48 -10 32 0L-32 0C-48 -10 -52 -46 -36 -64C-26 -74 -24 -78 -26 -92Z', '#e9c096', { ink: 1.05 });
  s.mark('M-43 -40Q0 -30 43 -40M-44 -28Q0 -18 44 -28', '#5a86b8', 1.5); s.shape(box(-31, -100, 62, 12, 6), '#d9a878', { ink: .85 }); s.mark('M-30 -58Q-38 -46 -37 -52', '#fff0dc', 1.4); s.restore();
}

// ---- the food --------------------------------------------------------------------------------------
const CRUST = '#e4ac5e', TOP = (() => { let d = 'M38 -21'; for (let i = 1; i <= 16; i++) { const a = i / 16 * 6.283, b = (i - .5) / 16 * 6.283; d += `Q${Math.cos(b) * 43} ${-21 + Math.sin(b) * 13.6} ${Math.cos(a) * 38} ${-21 + Math.sin(a) * 11.4}`; } return d + 'Z'; })(), IN = 'M-30 -22C-30 -31.5 30 -31.5 30 -22C30 -12.5 -30 -12.5 -30 -22Z';
const PIES = [['#dd8234', s => { s.shape('M-10 -23C-14 -30 -5 -29 -4 -35C2 -36 3 -31 7 -30C13 -28 12 -21 6 -20Q-4 -17 -10 -23Z', WHITE, { ink: .55 }); s.flat(circle(1, -27, 1.8), '#b86a2c'); }], ['#c93443', s => s.clip(IN, () => { for (const w of [2.6, 1.7]) s.mark('M-34 -18L-10 -34M-22 -12L8 -34M-4 -11L24 -32M14 -11L36 -27M34 -18L10 -34M22 -12L-8 -34M4 -11L-24 -32M-14 -11L-36 -27', w > 2 ? '#8f4a20' : CRUST, w); })],
  ['#5d4aa4', s => { for (const [x, y] of [[-17, -21], [0, -17], [17, -22], [-2, -26]]) s.shape(star(x, y, 5.4, .55), CRUST, { ink: .4 }); }], [CRUST, s => { s.shape('M-33 -21C-31 -44 31 -44 33 -21C28 -11 -28 -11 -33 -21Z', '#eebf74', { ink: .7 }); s.line('M-16 -31Q-11 -36 -5 -35L17 -35M-6 -35Q-5 -25 -11 -18M8 -35Q5 -21 9 -19Q12 -18 14 -21', .95, '#6b3216'); }]];
// A pie: its foot at (0,0), 84 wide. 0 pumpkin, 1 cherry, 2 blueberry, 3 the one from the maths evening.
export function pie(s, x, y, k, kind = 0, tin = '#8fb4cc', lean = 0) {
  const q = Math.min(1.7, 1 / Math.sqrt(k)), [fill, on] = PIES[kind]; s.at(x, y, k, lean, 1, () => { s.lineWidth *= q; s.shape('M-37 -20L-29 -3Q-27 1 -22 1L22 1Q27 1 29 -3L37 -20Z', tin, { ink: .8 }); s.mark('M-29 -11L-25 -3', mix(tin, '#ffffff', .6), .9); s.shape(TOP, CRUST, { ink: .8 }); s.shape(IN, fill, { ink: .45, inkColor: '#7a3f1c' }); on(s); s.lineWidth /= q; });
}
const steam = (s, x, y, k = 1) => s.at(x, y, k, 0, 1, () => s.mark('M-12 0c-7 -9 7 -15 0 -26M2 -4c-7 -9 7 -16 0 -28M15 0c-7 -9 7 -15 0 -26', '#fffaf0', 1.1));
// Four fingers and a thumb. It was on the wall before the frame was.
function gobbler(s, x, y) {
  s.save().move(x, y); const finger = (a, b, rot, l, c) => s.at(a, b, 1, rot, 1, () => { s.shape(`M-6 4C-8.2 ${-l * .4} -8.4 ${-l + 3} 0 ${-l}C8.4 ${-l + 3} 8.2 ${-l * .4} 6 4Z`, c, { ink: .4, inkColor: mix(c, '#3a1a10', .3) }); s.mark(`M-3 ${-l * .52}l6 -2M-2 ${-l * .3}l5 -1`, mix(c, '#fff4dc', .5), .45); });
  finger(-13, -3, -1.12, 34, '#4f9a5c'); finger(-10, -10, -.66, 39, '#f0b83c'); finger(-3, -14, -.24, 41, '#e8742e'); finger(6, -14, .17, 36, '#d23f3f'); finger(14, 2, 1.02, 25, '#8a5636'); s.shape('M-18 -8C-14 -20 10 -22 17 -10C23 2 18 20 2 21C-14 22 -23 6 -18 -8Z', '#8a5636', { ink: .4, inkColor: '#6b3f28' }); s.mark('M-8 -4q6 5 14 0M-6 5q5 4 11 0', '#b98458', .7);
  s.line('M-4 21L-5 32M-5 32l-5 4M-5 32l1 5M-5 32l6 3M7 20L8 32M8 32l-5 4M8 32l1 5M8 32l6 3', .55, '#e08a2c'); s.shape(circle(32, -10, 2.6), WHITE, { ink: .35 }); s.dab(32.4, -9.8, 1.2, 1.2, DARK); s.shape('M38 -13L48 -8L37 -5Z', '#f0a63c', { ink: .45 }); s.flat('M36 -5C41 -2 40 7 36 8C32 7 34 -1 36 -5Z', '#d8434a'); s.restore();
}
function frame(s, x, y, w, h) { s.line(`M${x + w * .3} ${y}L${x + w * .5} ${y - 11}L${x + w * .7} ${y}`, .4); s.shape(circle(x + w * .5, y - 11, 2.4), '#8a7440', { ink: .4 }); s.tube(box(x, y, w, h, 2), 8, '#dba73f', { ink: .75 }); s.mark(`M${x + 4} ${y}L${x + w * .4} ${y}M${x} ${y + 5}L${x} ${y + h * .4}`, '#f8df96', .8); }
// The horn of plenty: its foot at (0,0), 170 wide, the good things roll out to the right.
function horn(s, x, y, k) {
  s.save().move(x, y, k); const d = 'M-84 -52C-96 -66 -84 -84 -70 -76C-66 -60 -40 -62 -14 -64C6 -68 20 -76 30 -80C44 -56 44 -20 30 2C-6 6 -64 -8 -84 -52Z'; s.shape(d, '#c98f4c', { ink: .95 }); s.clip(d, () => s.mark('M-70 -74Q-60 -52 -66 -34M-46 -64Q-36 -40 -48 -16M-20 -66Q-6 -38 -18 -2M6 -74Q22 -40 10 4M-92 -58Q-50 -46 -8 -46T40 -54M-84 -42Q-40 -26 0 -24T44 -26', '#8a5a2c', .75)); s.shape('M30 -84C16 -76 14 -6 28 6C48 0 52 -72 30 -84Z', '#7a4a26', { ink: .9 });
  put(s, 'butternut', 42, -8, .62, 1.1); cob(s, 34, -48, .5, -1.3, 0); put(s, 'pear', 66, 2, 1.05, .1); pumpkin(s, 40, 3, .3); for (const [a, b] of [[66, -38], [76, -33], [71, -28], [82, -26], [77, -21], [84, -17]]) s.shape(circle(a, b, 6), '#7a5ab0', { ink: .5 }); put(s, 'apple', 86, 2, .95); s.restore();
}

// ---- the garden's own -----------------------------------------------------------------------------
const TIT = ['#e8743c', '#5a86c4', '#c9a24c', '#7a8f5a'];
// A small round bird, its feet at (0,0).
export function bird(s, x, y, k, i = 0, flip = 1) { s.at(x, y, k, 0, flip, () => { const c = TIT[i % 4]; s.line('M-3 0L-3 -6M4 0L4 -6', .45, '#7a5a34'); s.shape('M-14 -14L-29 -20L-27 -10Z', mix(c, '#2a2a3a', .45), { ink: .5 }); s.shape('M-18 -16C-18 -30 -8 -34 2 -34C16 -34 20 -26 18 -16C16 -6 8 -3 0 -3C-10 -3 -18 -8 -18 -16Z', mix(c, '#4a3a3a', .4), { ink: .7 }); s.flat('M18 -20C19 -8 10 -4 2 -4C-2 -8 2 -20 8 -23Z', c); s.shape('M-14 -20C-10 -26 0 -24 0 -16C-4 -10 -12 -10 -18 -14Z', mix(c, '#2a2a3a', .5), { ink: .45 }); s.shape('M17 -26L27 -23L17 -20Z', '#f2b03c', { ink: .4 }); s.shape(circle(10, -26, 2.4), WHITE, { ink: .3 }); s.dab(10.6, -26, 1.1, 1.1, DARK); }); }
const tuft = (s, x, y, lean, k = 1) => s.at(x, y, k, lean, 1, () => s.mark('M0 0L-9 -15M0 0L-4 -22M0 0L3 -21M0 0L8 -15', '#dca83c', .8));
// He was told to look fierce.
function scarecrow(s, x, y) {
  s.save().move(x, y); s.pen([[0, 0], [0, -80]], 2.4, 2.2, '#8a5a3a'); for (const q of [-1, 1]) tuft(s, q * 15, -44, Math.PI, .8); s.pen([[-74, -152], [74, -152]], 1.9, 1.9, '#8a5a3a'); for (const q of [-1, 1]) tuft(s, q * 64, -151, q * 1.571, 1.15);
  const shirt = 'M-20 -166L-64 -164L-68 -138L-30 -136L-30 -92L30 -92L30 -136L68 -138L64 -164L20 -166Q0 -158 -20 -166Z'; s.shape(shirt, '#d8574a', { ink: .95 }); s.clip(shirt, () => { s.mark('M-60 -170L-60 -90M-44 -170L-44 -90M-28 -170L-28 -90M-12 -170L-12 -90M4 -170L4 -90M20 -170L20 -90M36 -170L36 -90M52 -170L52 -90', '#a83440', .8); s.mark('M-70 -156L70 -156M-70 -145L70 -145M-70 -128L70 -128M-70 -112L70 -112', '#ffd9a0', .6); });
  s.shape('M-30 -124L-19 -124L-19 -106L19 -106L19 -124L30 -124L33 -84L30 -42L4 -42L0 -72L-4 -42L-30 -42L-33 -84Z', '#4a6fae', { ink: .95 }); s.line('M-25 -124L-20 -164M25 -124L20 -164', 1.3, '#3a5a94'); s.at(18, -62, 1, .14, 1, () => { s.shape(box(-9, -9, 18, 18, 1), '#f2c650', { ink: .5 }); s.line('M-12 -4l5 0M-12 5l5 0M7 -4l5 0M7 5l5 0', .35); });
  // the notice he was given
  s.line('M-14 -164L-31 -128M14 -164L31 -128', .5, '#8a6a4a'); s.at(0, -114, 1, -.05, 1, () => { s.shape(box(-37, -15, 74, 29, 3), CREAM, { ink: .8 }); write(s, 'SHOO', 0, 0, 16.5, '#7a3f2c', 1.15); });
  for (const [a, b] of [[-14, -2.7], [0, 3.14], [14, 2.75]]) tuft(s, a, -170, b, .7); s.shape('M0 -224C-24 -226 -33 -208 -31 -192C-29 -174 -16 -165 0 -165C16 -165 29 -174 31 -192C33 -208 24 -226 0 -224Z', '#efd3a0', { ink: .95 }); for (const q of [-1, 1]) { s.shape(circle(q * 12, -196, 4.4), q < 0 ? '#5a86c4' : '#3a3450', { ink: .45 }); s.line(`M${q * 12 - 1.6} -197.6l3.2 3.2M${q * 12 + 1.6} -197.6l-3.2 3.2`, .3, WHITE); s.flat(circle(q * 21, -184, 5), '#f4a08c'); } s.shape('M-4 -190L4 -190L0 -183Z', '#e8743c', { ink: .45 }); s.line('M-15 -179Q0 -168 15 -179M-9 -178l-1 5M-3 -175l0 5M4 -175l0 5M10 -178l1 5', .5);
  s.shape('M-22 -214C-20 -240 -12 -250 2 -248C16 -248 21 -238 23 -214Z', '#c9954c', { ink: .9 }); s.flat('M-22 -221Q0 -214 23 -221L23 -213Q0 -206 -23 -213Z', '#7a4a8a'); s.shape('M-50 -206C-40 -216 -22 -216 0 -214C22 -216 40 -218 51 -208C36 -200 20 -203 0 -202C-20 -203 -36 -198 -50 -206Z', '#d9a85a', { ink: .9 }); grown(s, 17, -216, .52, .5, 1);
  bird(s, 0, -247, .95, 0); bird(s, -36, -165, .8, 1, -1); bird(s, -58, -164, .72, 3); bird(s, 46, -165, .84, 2, -1); s.restore();
}
function barrow(s, x, y) {
  s.save().move(x, y); s.pen([[-28, -34], [-92, -56]], 1.7, 1.2, '#8a5a3a'); s.pen([[-30, -30], [-40, -2]], 1.4, 1.2, '#8a5a3a'); put(s, 'butternut', -34, -50, .8, -.5); put(s, 'gourd', 48, -48, .74, .3); pumpkin(s, 10, -52, .42); put(s, 'turban', -16, -48, .72, -.1); put(s, 'acorn', 32, -46, .72, .15); cob(s, 52, -62, .58, -.9, 1);
  s.shape('M-58 -60L66 -56L44 -18L-34 -18Z', '#4f8f8a', { ink: 1 }); s.mark('M-46 -47L52 -44', '#9cd0c4', 1); s.shape(circle(46, -17, 17), '#8a5636', { ink: .95 }); s.shape(circle(46, -17, 5), '#efe6d2', { ink: .5 }); s.line('M46 -33L46 -1M30 -17L62 -17M35 -28L57 -6M57 -28L35 -6', .5); s.restore();
}
// Snow geese on their way south. They have seen how the others dress out here.
function goose(s, x, y, k, i) {
  s.at(x, y, k, -.06, 1, () => {
    const up = i % 2 ? .32 : -.12, wing = (a, b, c, t) => s.at(a, b, 1, t, 1, () => { const d = 'M-16 4C-40 -30 -44 -74 -26 -108C-10 -88 2 -84 8 -66C18 -56 24 -30 22 4Z'; s.shape(d, c, { ink: .85 }); s.clip(d, () => s.flat('M-50 -112L10 -112L10 -76L-50 -66Z', '#4a4458')); s.line('M-12 -34Q-16 -54 -20 -70M4 -30Q0 -48 -4 -62', .5, '#a8a0b4'); });
    wing(10, -14, '#dcd6e4', up + .3); s.shape('M-60 -4L-94 -16L-88 -2L-96 10Z', '#4a4458', { ink: .7 }); s.shape('M-76 0C-54 -24 -10 -30 26 -20C48 -14 60 -6 62 0C44 22 -8 28 -44 14C-58 10 -68 6 -76 0Z', '#fdfbf4', { ink: .95 }); s.mark('M-40 10Q0 20 40 8', '#cfc8da', 1.4); s.tube('M50 -3C70 -6 84 -16 102 -20', 14, '#fdfbf4', { ink: .95 }); s.shape('M92 -24C94 -36 114 -38 122 -28C128 -20 118 -10 106 -11C98 -11 92 -16 92 -24Z', '#fdfbf4', { ink: .85 }); s.flat('M88 -28L98 -28L98 -12L84 -12Z', '#fdfbf4'); s.shape('M121 -30L140 -21L119 -16Z', '#f29a3c', { ink: .6 }); s.shape(circle(110, -27, 2.7), DARK, { ink: .2 }); wing(-2, -10, '#fdfbf4', up);
    s.flat(circle(112, -23, 32), 'rgba(170,215,255,.2)'); s.shape(circle(112, -23, 32), null, { ink: .75, inkColor: '#cfe6ff', cover: false }); s.mark('M91 -34Q94 -44 103 -48', WHITE, 1.4); s.tube('M84 -7Q92 2 104 8', 6, '#8fa4c4', { ink: .5 });
  });
}

// ---- the rooms ---------------------------------------------------------------------------------------
// The light of a late afternoon. `hole`: a window, where it is always night.
const pane = (x, y, r) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${r * 2} 0a${r} ${r} 0 1 0 ${-r * 2} 0Z`;
const late = (s, w, h, hole = '', a = .26) => { const g = s.fill.createLinearGradient(0, 0, 0, h); g.addColorStop(0, `rgba(255,170,60,${a * .7})`); g.addColorStop(1, `rgba(222,110,40,${a})`); s.flat(box(0, 0, w, h, 10) + hole, g); };

export const harvest = {
  lounge(s, w, h, o) {
    const F = f(h), n = Math.max(0, Math.min(30, o.thanks || 0)), sill = F - 124, flames = []; late(s, w, h, `M${w * .81} ${F - 118}C${w * .81} -58 ${w * .19} -58 ${w * .19} ${F - 118}Z`);
    // maize by the wall, a sheaf by the sofa
    s.shape(circle(112, 58, 4), '#8a7440', { ink: .5 }); for (const [a, i] of [[.34, 1], [-.34, 3], [0, 0]]) cob(s, 112, 58, 1.18, a, i); bow(s, 112, 62, 1.25, RUST);
    sheaf(s, 232, F + 8, 1.12);
    // the window sill
    put(s, 'butternut', 330, sill, .84, -.06); put(s, 'turban', 380, sill + 1, .9); put(s, 'apple', 422, sill + 1, .84); flames.push(candle(s, 470, sill, 36)); put(s, 'patty', 508, sill + 1, .88); flames.push(candle(s, 545, sill, 25)); put(s, 'pear', 574, sill, .84, .1); pumpkin(s, 632, sill, .4); put(s, 'acorn', 690, sill, .92); put(s, 'gourd', 738, sill, .84); put(s, 'apple', 772, sill + 1, .8);
    branch(s, 916, F - 44, n); jug(s, 916, F + 52); if (n < 30) blanks(s, 850, F - 86);
    return { flames, hot: { leaves: [594, 28, 424, 350] }, taken: [[862, w]] };
  },
  // The counter is the long table today.
  galley(s, w, h, o) {
    const F = f(h), T = F - 90; late(s, w, h, pane(116, 82, 44), .2); ring(s, 116, 82, 63, .62, 17, -1.02, 4.16); bow(s, ...(o.looks?.some(k => k === 'birthday' || k === 'ark') ? [155, 131] : [116, 147]), 1.15, RUST); // beside the cake, if one stands on the coffee machine
    // the cloth, with leaves sewn on
    let d = `M12 ${T - 1}L368 ${T - 2}L376 ${T + 44}`; for (let i = 0; i < 13; i++) d += `Q${376 - (i + .5) * 28.6} ${T + 60} ${376 - (i + 1) * 28.6} ${T + 45}`; s.shape(d + 'Z', CREAM, { ink: .9 }); s.mark(`M8 ${T + 39}L373 ${T + 38}`, RUST, 1.3); s.line(`M14 ${T + 15}L370 ${T + 14}`, .35, '#d9c49c'); for (let i = 0; i < 9; i++) grown(s, 34 + i * 38.6, T + 36, .46, (i % 3 - 1) * .3, i * 5);
    pie(s, 212, F - 146, .84, 1, '#c9d3dc', -.02); pie(s, 215, F - 164, .77, 2, '#e8a07a', .03); pie(s, 210, F - 180.5, .7, 0, '#8fb4cc', -.03);
    s.shape(`M22 ${T - 1}C14 ${T - 12} 16 ${T - 30} 22 ${T - 34}L21 ${T - 42}L38 ${T - 42}L37 ${T - 34}C44 ${T - 30} 44 ${T - 12} 38 ${T - 1}Z`, '#f2b84c', { ink: .8 }); put(s, 'apple', 30, T - 9, .6); put(s, 'acorn', 128, T, .68);
    s.shape(`M276 ${T - 17}C278 ${T - 34} 290 ${T - 33} 292 ${T - 40}C300 ${T - 42} 312 ${T - 34} 313 ${T - 17}Z`, '#fff0b4', { ink: .7 }); s.shape(box(291, T - 41, 9, 8, 1.5), '#ffd23c', { ink: .45 }); s.shape(`M273 ${T - 19}L316 ${T - 19}C314 ${T - 5} 306 ${T} 294 ${T}C283 ${T} 275 ${T - 5} 273 ${T - 19}Z`, '#5a86b8', { ink: .8 }); s.mark(`M277 ${T - 13}L312 ${T - 13}`, WHITE, .9);
    pie(s, 436, F - 195, .84, 3, '#e8a07a', -.02); s.at(438, 52, .76, 0, 1, () => gobbler(s, -2, 2)); frame(s, 391, 13, 94, 72); return {};
  },
  garden(s, w, h) {
    const c = w * .5, lamps = [], hooks = [[-467, 58], [-270, 44], [-74, 30], [123, 34], [320, 47], [491, 60]]; let rope = '', lights = ''; const leaves = [], veins = FALL.map(() => '');
    // paper leaves under the glass, from rib to rib
    for (let i = 0; i < hooks.length - 1; i++) { const [a, b] = hooks[i], [p, q] = hooks[i + 1], n = Math.round((p - a) / 40), at = t => [c + a + (p - a) * t, b + (q - b) * t + 88 * t * (1 - t)]; rope += `M${c + a} ${b}Q${c + (a + p) / 2} ${(b + q) / 2 + 44} ${c + p} ${q}`; for (let j = 0; j < n; j++) { const [x, y] = at((j + .5) / n), one = [x, y + 11, .94, Math.PI + ((i * 3 + j * 5) % 7 - 3) * .09, (i * 7 + j * 5) % 24]; rope += `M${x} ${y}l0 12`; leaves.push(one); veins[one[4] % FALL.length] += veined(...one); if (j % 2) { const [X, Y] = at(j / n); lights += circle(X, Y + 4, 4.6); lamps.push([X, Y + 4, GLOW, 2]); } } }
    s.line(rope, .6, '#7d5a32'); for (const l of leaves) grown(s, ...l, true); veins.forEach((d, i) => d && s.mark(d, mix(FALL[i], '#3a1a10', .3), .47)); s.shape(lights, GLOW, { ink: .4 });
    sheaf(s, c - 408, h - 10, .98); barrow(s, c - 312, h - 8); sheaf(s, c + 446, h - 10, 1.04, '#7a4a8a'); pumpkin(s, c + 512, h - 9, .44); put(s, 'gourd', c + 396, h - 9, .9, 0, -1); scarecrow(s, c + 236, h - 12); bird(s, c + 118, h - 9, .8, 2, -1);
    return { lamps, taken: [[c + 190, c + 310]] };
  },
  bridge(s, w, h) { const F = f(h); late(s, w, h, `M34 40L34 ${F - 108}L${w - 22} ${F - 120}C${w - 14} 170 ${w - 14} 130 ${w - 40} 64Z`, .16); horn(s, w * .675, F - 97, .9); for (const [x, y, i] of [[60, 34, 1], [w * .33, 46, 6], [w * .64, 60, 8], [w - 44, 72, 10]]) for (const q of [-1, 1]) grown(s, x + q * 4, y, .6, q * 1.9, i + q + 3); return {}; },
  library(s, w, h) {
    const F = f(h), mid = h * .47; late(s, w, h, pane(w / 2, 118, 70), .16); ring(s, w / 2, 118, 87, .84, 20); for (let i = 0; i < 13; i++) leaf(s, 24 + i * 28.6, mid + 15 + (i % 2) * 2, .56, ((i * 3) % 5 - 2) * .1, (i * 5 + 2) % 24);
    // a slice for whoever reads here next
    s.shape(`M252 ${F - 40}L302 ${F - 40}Q299 ${F - 31} 288 ${F - 30}L266 ${F - 30}Q255 ${F - 31} 252 ${F - 40}Z`, WHITE, { ink: .6 }); s.shape(`M262 ${F - 38}L292 ${F - 38}L292 ${F - 51}Q288 ${F - 55} 284 ${F - 53}L262 ${F - 41}Z`, '#dd8234', { ink: .75 }); s.shape(`M288 ${F - 38}L294 ${F - 38}L295 ${F - 54}Q290 ${F - 58} 286 ${F - 53}L288 ${F - 50}Z`, CRUST, { ink: .55 }); s.shape(`M270 ${F - 46}q-1 -8 6 -8q3 -5 8 1q3 3 -1 5Z`, WHITE, { ink: .5 }); return {};
  },
  // It is warm there anyway.
  reactor(s, w, h) { const F = f(h), c = w / 2; pie(s, c - 40, F - 25, .92, 1, '#c9d3dc'); pie(s, c + 40, F - 25, .92, 0, '#e8a07a'); steam(s, c - 40, F - 66, 1.05); steam(s, c + 40, F - 70, 1.05); return {}; },
  workshop(s, w, h) {
    const F = f(h); late(s, w, h, '', .14); // the baker, and what he needs
    s.shape(`M${w * .5 - 20} ${F - 87}Q${w * .5 - 25} ${F - 108} ${w * .5 - 18} ${F - 128}L${w * .5 - 14} ${F - 136}L${w * .5 + 15} ${F - 136}L${w * .5 + 19} ${F - 128}Q${w * .5 + 26} ${F - 108} ${w * .5 + 21} ${F - 87}Z`, CREAM, { ink: .8 }); s.line(`M${w * .5 - 17} ${F - 128}Q${w * .5} ${F - 123} ${w * .5 + 18} ${F - 128}`, .5); write(s, 'FLOUR', w * .5, F - 107, 7.6, RUST, .62); s.at(w * .5 + 57, F - 95, 1, -.04, 1, () => { s.tube('M-34 0L34 0', 5, '#c98b52', { ink: .55 }); s.shape(box(-23, -7, 46, 14, 5), '#e0ae74', { ink: .7 }); }); s.flat(`M${w * .5 + 16} ${F - 88}Q${w * .5 + 40} ${F - 94} ${w * .5 + 100} ${F - 88}Z`, WHITE);
    s.at(w - 118, F - 88, 1, 0, 1, () => { s.tube('M-22 -20Q-34 -14 -36 -5', 7, '#c9d3dc', { ink: .6 }); s.shape('M-15 -36L-17 -48C-28 -52 -26 -68 -13 -67C-9 -77 9 -77 13 -67C26 -68 28 -52 17 -48L15 -36Z', WHITE, { ink: .8 }); s.line('M-6 -40L-7 -50M6 -40L7 -50', .4, '#b9b2c4'); }); pie(s, w - 168, F - 88, .78, 3, '#c9d3dc'); steam(s, w - 168, F - 122, .8); return {};
  },
  // Leaves along the whole ship, a wreath for the golden star, and somebody who is going the same way.
  hull(s, P) {
    const G = P.by.garden, w = P.width, lamps = [], top = t => [G.x + G.w * (3 * t * t - 2 * t * t * t), G.y + G.h * (1 - 3.81 * t * (1 - t))], run = [];
    for (let i = 1; i < 17; i++) run.push(top(.03 + i * .0555)); const nose = [[w + 190, -14], [w + 278, 2], [w + 366, 44], [w + 444, 108], [w + 508, 186], [w + 560, 276], [w + 600, 376], [w + 628, 484]]; let lights = '';
    const tower = [[-446, -120], [-444, -200], [-438, -276], [-396, -304]], side = [[-24, -300], [22, -262], [30, -180], [40, -100]];
    for (const line of [tower, side, run, nose]) line.forEach(([x, y], i) => { const [a, b] = line[Math.max(0, i - 1)], [p, q] = line[Math.min(line.length - 1, i + 1)], n = Math.atan2(q - b, p - a); for (const z of [-1, 1]) grown(s, x + z * 23, y + 8, 2.15, n + z * .5, i * 7 + (z > 0 ? 3 : 0), z > 0); lights += circle(x, y - 2, 12); lamps.push([x, y - 2, GLOW, 3.4]); }); s.shape(lights, GLOW, { ink: .8 });
    ring(s, w + 236, 142, 95, 1.22, 18, 1.75, 7.68); bow(s, w + 236, 240, 2.5, RUST);
    for (const [i, [x, y]] of [[2010, -462], [1822, -506], [1800, -386], [1620, -524], [1590, -420]].entries()) goose(s, x, y, .96, i); return { lamps };
  },
};
