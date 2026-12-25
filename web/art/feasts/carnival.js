// Carnival: masks on the walls, streamers, pancakes, a chest full of things to dress up in, and
// confetti that nobody sweeps before Wednesday.

import { INK, WHITE, box, circle, dice, mix, smooth, star } from '../sketch.js';
import { FLOOR } from '../parts.js';
import { along, crowns, dot, glass, skyline, strung } from './hearts.js';

const PLUM = '#7d4fc6', GREEN = '#2fa56c', GOLD = '#ffc93f', CORAL = '#f2604f', SKY = '#45a8e6', PINK = '#f284b2', CREAM = '#fff4dc', NIGHT = '#2b2140', WOOD = '#8a5a3a', CAKE = '#eab868', TOAST = '#c9853c';
const ALL = [PLUM, GOLD, GREEN, CORAL, SKY, PINK], f = h => h - FLOOR;

// ---- paper in the air and on the floor --------------------------------------------------------------
// Round ones and little strips, one path for each colour. `fields`: [x0, x1, y0, y1, how many].
function confetti(s, fields, seed = 5, k = 1) {
  const r = dice(seed), d = ALL.map(() => ''); let i = 0; for (const [a, b, c, e, n] of fields) for (let j = 0; j < n; j++, i++) { const x = a + r() * (b - a), y = c + r() * (e - c), t = r() * 3.1, q = 3.1 * k, u = Math.cos(t) * q, v = Math.sin(t) * q * .7; d[i % 6] += r() < .5 ? circle(x, y, 2.2 * k) : `M${x - u - v} ${y - v + u * .5}L${x + u - v} ${y + v + u * .5}L${x + u + v} ${y + v - u * .5}L${x - u + v} ${y - v - u * .5}Z`; } d.forEach((q, i) => q && dot(s, q, ALL[i]));
}
// A streamer that somebody has blown out and that hangs there now: a paper ribbon, and one sees its front and its back in turns.
function curl(s, x, y, len, c, amp = 10, width = 1.9) {
  const n = Math.max(3, Math.round(len / 15)); let all = `M${x} ${y}`, front = '', px = x, py = y; for (let i = 0; i < n; i++) { const q = (i % 2 ? -1 : 1) * amp * 2 * (1 - i / n * .4), b = `q${q} ${len / n * .3} 0 ${len / n}`; all += b; if (i % 2) front += `M${px} ${py}${b}`; py += len / n; } s.line(all, width, mix(c, '#2a1a3a', .3)); s.line(front, width, c);
}
const diamond = (x, y, a, b) => `M${x} ${y}L${x + a} ${y + b}L${x} ${y + b * 2}L${x - a} ${y + b}Z`;
const bunting = (s, points, opts = {}) => strung(s, points, { sag: 22, gap: 34, color: '#a8794a', ...opts }, (x, y, lean, i) => { s.shape(diamond(x, y, opts.a || 10, opts.b || 15), ALL[i % 4 === 3 ? 3 : i % 4], { ink: .6 }); });

// ---- masks and hats --------------------------------------------------------------------------------------
function feather(s, x, y, k, a, c) { s.at(x, y, k, a, 1, () => { s.shape('M0 6C-10 -12 -13 -40 -5 -60C-2 -67 5 -67 8 -60C15 -40 10 -12 0 6Z', c, { ink: .65 }); s.pen([[0, 2], [-1, -26], [2, -54]], .7, .3, mix(c, '#1a1430', .45)); s.line('M-1 -18l-6 -7M-1 -30l-7 -7M0 -42l-6 -6M0 -24l6 -7M0 -36l7 -7', .3, mix(c, '#1a1430', .3)); }); }
const HALF = 'M-52 -12C-46 -28 -20 -25 0 -12C20 -25 46 -28 52 -12C57 6 44 26 25 24C12 23 7 11 0 8C-7 11 -12 23 -25 24C-44 26 -57 6 -52 -12Z', EYES = 'M-38 -1C-32 -11 -18 -9 -12 3C-20 10 -33 9 -38 -1ZM38 -1C32 -11 18 -9 12 3C20 10 33 9 38 -1Z';
// Half a face to put on, two colours, gold along the edge, feathers above. `glow` is what one sees behind the eyes.
function mask(s, x, y, k = 1, { c = PLUM, d = GREEN, plumes = [PLUM, GOLD, GREEN], n = 7, a = 0, glow = NIGHT, cat } = {}) {
  s.at(x, y, k, a, 1, () => {
    for (let i = 0; i < n; i++) { const q = i - (n - 1) / 2; feather(s, q * 6, -14, .74 + .26 * Math.cos(q * .5), q * .3, plumes[Math.round(Math.abs(q)) % plumes.length]); }
    if (cat) for (const q of [-1, 1]) { s.shape(`M${q * 51} -10L${q * 50} -58L${q * 15} -20Z`, q < 0 ? c : d, { ink: .8 }); s.shape(`M${q * 44} -22L${q * 44} -43L${q * 27} -24Z`, '#ffc2cf', { ink: .4 }); }
    dot(s, HALF, GOLD); s.at(0, .6, .86, 0, 1, () => s.clip(HALF, () => { dot(s, box(-70, -40, 70.5, 80, 0), c); dot(s, box(0, -40, 70, 80, 0), d); for (const q of [-1, 1]) dot(s, circle(q * 44, -14, 2.4) + circle(q * 50, -4, 2) + circle(q * 47, 7, 2.2), GOLD); })); s.line(HALF, 1);
    dot(s, EYES, glow); s.line(EYES, .8); if (cat) { dot(s, 'M-6 -1L6 -1L0 5Z', '#4a2036'); s.line('M-34 14L-66 8M-32 18L-64 23M34 14L66 8M32 18L64 23', .45); } else { s.shape(diamond(0, -21, 7, 9), CORAL, { ink: .6 }); dot(s, circle(-1.6, -14, 1.7), WHITE); }
  });
}
// Three points and three bells. (x, y) is the middle of its brim.
function jester(s, x, y, k = 1, a = 0, [c, d, e] = [PLUM, GOLD, GREEN]) {
  s.at(x, y, k, a, 1, () => {
    s.shape('M-16 2C-20 -30 -14 -50 7 -68C5 -46 13 -28 16 2Z', d, { ink: .85 }); s.shape('M-34 2C-37 -18 -50 -30 -73 -20C-68 -44 -38 -56 -14 -34C-6 -24 -5 -10 -5 2Z', c, { ink: .85 }); s.shape('M34 2C37 -18 50 -30 73 -20C68 -44 38 -56 14 -34C6 -24 5 -10 5 2Z', e, { ink: .85 }); for (const [p, q] of [[-29, -30], [-20, -16], [-42, -36]]) { dot(s, circle(p, q, 3.6), GOLD); dot(s, circle(-p, q, 3.6), GOLD); }
    s.shape('M-39 -5Q0 8 39 -5L37 9Q0 21 -37 9Z', CORAL, { ink: .8 }); s.line('M-34 4L-26 9L-18 6L-9 12L0 8L9 12L18 6L26 9L34 4', .5, GOLD); for (const [p, q] of [[-74, -14], [8, -70], [74, -14]]) { s.shape(circle(p, q, 7), GOLD, { ink: .7 }); s.line(`M${p - 3.6} ${q + 2}L${p + 3.6} ${q + 2}`, .5); }
  });
}
// The two faces of the theatre. One of them has already heard that Lent is coming.
function face(s, x, y, r, sad, c, a = 0) { s.at(x, y, r / 20, a, 1, () => { s.shape('M-18 -18Q0 -13 18 -18C22 6 12 22 0 24C-12 22 -22 6 -18 -18Z', c, { ink: .8 }); dot(s, sad ? 'M-12 -3Q-9 -8 -3 -7Q-6 -2 -12 -3ZM12 -3Q9 -8 3 -7Q6 -2 12 -3ZM-8 14Q0 3 8 14Q0 9 -8 14Z' : 'M-13 -2Q-8 -10 -3 -2Q-8 -5 -13 -2ZM13 -2Q8 -10 3 -2Q8 -5 13 -2ZM-10 5Q0 8 10 5Q6 18 0 18Q-6 18 -10 5Z'); }); }

// ---- things to eat, things to wear -----------------------------------------------------------------------
function pancakes(s, x, y, n = 7) {
  s.shape(`M${x - 62} ${y - 9}L${x + 62} ${y - 9}C${x + 48} ${y + 2} ${x - 48} ${y + 2} ${x - 62} ${y - 9}Z`, WHITE, { ink: .7 }); const lean = i => Math.sin(i * 1.9) * 4 + i * .6, Y = i => y - 13 - i * 7.2; for (let i = 0; i < n; i++) { const c = x + lean(i), w = 47 - (i % 3) * 2.5; s.shape(box(c - w, Y(i) - 5, w * 2, 9, 5), i % 2 ? '#e2a556' : CAKE, { ink: .6 }); s.line(`M${c - w + 7} ${Y(i) + 1.6}L${c + w - 9} ${Y(i) + 1.6}`, .4, TOAST); }
  const c = x + lean(n - 1), t = Y(n - 1) - 4; s.shape(`M${c - 38} ${t}C${c - 30} ${t - 6} ${c + 28} ${t - 7} ${c + 38} ${t}C${c + 42} ${t + 8} ${c + 35} ${t + 24} ${c + 31} ${t + 23}C${c + 27} ${t + 22} ${c + 30} ${t + 9} ${c + 24} ${t + 7}C${c + 14} ${t + 6} ${c + 12} ${t + 14} ${c + 4} ${t + 13}C${c - 4} ${t + 12} ${c - 4} ${t + 5} ${c - 14} ${t + 6}C${c - 20} ${t + 8} ${c - 17} ${t + 30} ${c - 23} ${t + 30}C${c - 29} ${t + 29} ${c - 25} ${t + 9} ${c - 31} ${t + 6}Z`, '#a8551e', { ink: .5 }); s.shape(box(c - 9, t - 11, 18, 11, 3), '#fff2a8', { ink: .5 });
}
// They fly well. Landing is another matter.
function lost(s, x, y, k = 1) { s.at(x, y, k, 0, 1, () => { s.shape('M-30 6C-32 -6 -20 -13 0 -13C20 -13 32 -6 30 6C29 18 22 24 17 15C13 26 5 27 2 17C-3 24 -10 23 -11 15C-16 25 -28 20 -30 6Z', CAKE, { ink: .75 }); s.scribble(-18, -8, 34, 10, TOAST, { n: 4, width: .8 }); }); }
function ringCake(s, x, y) {
  s.shape(`M${x - 46} ${y - 8}L${x + 46} ${y - 8}C${x + 36} ${y + 3} ${x - 36} ${y + 3} ${x - 46} ${y - 8}Z`, WHITE, { ink: .6 }); const cake = `M${x - 39} ${y - 22}C${x - 39} ${y - 42} ${x + 39} ${y - 42} ${x + 39} ${y - 22}C${x + 39} ${y - 1} ${x - 39} ${y - 1} ${x - 39} ${y - 22}Z`; s.shape(cake, '#d9924a', { ink: .8 });
  s.clip(cake, () => [PLUM, GOLD, GREEN, PLUM, GOLD, GREEN].forEach((c, i) => { const a = x - 36 + i * 13; dot(s, `M${a} ${y - 44}L${a + 12} ${y - 44}L${a + 11} ${y - 15 + (i % 2) * 3}Q${a + 6} ${y - 9 + (i % 2) * 3} ${a + 1} ${y - 16}Z`, c); })); s.line(cake, .8); s.shape(`M${x - 13} ${y - 28}C${x - 13} ${y - 34} ${x + 13} ${y - 34} ${x + 13} ${y - 28}C${x + 13} ${y - 23} ${x - 13} ${y - 23} ${x - 13} ${y - 28}Z`, '#8a5226', { ink: .6 });
}
function balloon(s, x, y, r, c, tx, ty) { s.pen([[x, y + r], [(x + tx) / 2 + 5, (y + ty) / 2 + 12], [tx, ty]], .4, .4, '#8a7a6a'); s.shape(`M${x} ${y + r * 1.15}C${x - r * .5} ${y + r * .95} ${x - r} ${y + r * .4} ${x - r} ${y - r * .15}C${x - r} ${y - r * 1.25} ${x + r} ${y - r * 1.25} ${x + r} ${y - r * .15}C${x + r} ${y + r * .4} ${x + r * .5} ${y + r * .95} ${x} ${y + r * 1.15}Z`, c, { ink: .8 }); s.shape(`M${x - 4} ${y + r * 1.32}L${x + 4} ${y + r * 1.32}L${x} ${y + r * 1.1}Z`, c, { ink: .5 }); s.mark(`M${x - r * .55} ${y - r * .1}q0 ${-r * .5} ${r * .4} ${-r * .6}`, WHITE, 1); }
// The dressing-up chest. Whatever does not fit any more hangs out.
function chest(s, x, y) {
  s.shape(`M${x - 62} ${y - 56}L${x - 66} ${y - 98}Q${x} ${y - 126} ${x + 58} ${y - 98}L${x + 56} ${y - 56}Z`, '#9c5a34', { ink: .9 }); s.shape(`M${x - 54} ${y - 56}L${x - 57} ${y - 92}Q${x} ${y - 114} ${x + 49} ${y - 92}L${x + 48} ${y - 56}Z`, '#5d3a86', { ink: .5 });
  feather(s, x - 44, y - 60, .86, -.42, SKY); feather(s, x - 32, y - 60, .98, -.12, CORAL); s.pen([[x + 36, y - 52], [x + 46, y - 96]], 1.2, 1.2, WOOD); mask(s, x + 48, y - 106, .5, { c: GREEN, d: GOLD, n: 0, a: .14 });
  s.shape(`M${x - 18} ${y - 56}L${x - 23} ${y - 88}L${x - 10} ${y - 74}L${x} ${y - 95}L${x + 10} ${y - 74}L${x + 23} ${y - 88}L${x + 18} ${y - 56}Z`, GOLD, { ink: .8 }); for (const [a, b, c] of [[-23, -89, CORAL], [0, -96, SKY], [23, -89, CORAL], [0, -68, CORAL]]) s.shape(circle(x + a, y + b, 3.8), c, { ink: .45 });
  s.shape(box(x - 62, y - 60, 120, 60, 5), '#b86f40', { ink: .95 }); s.line(`M${x - 60} ${y - 28}L${x + 56} ${y - 28}`, .5, '#7a4524'); for (const q of [-60, 46]) s.shape(box(x + q, y - 58, 10, 56, 1), '#8f5230', { ink: .5 }); s.shape(box(x - 12, y - 50, 21, 19, 3), GOLD, { ink: .6 }); dot(s, circle(x - 1.5, y - 43, 3) + box(x - 2.8, y - 42, 2.6, 7, 1));
  const tufts = smooth([[x - 54, y - 60], [x - 43, y - 70], [x - 31, y - 61], [x - 28, y - 42], [x - 35, y - 24], [x - 29, y - 8]], 3), fluff = q => tufts.map(([a, b], i) => circle(a + (i % 2 ? 2.4 : -2.4), b, q)).join(''); dot(s, fluff(8.4)); dot(s, fluff(6.4), PINK); s.line(tufts.map(([a, b], i) => i % 2 ? `M${a} ${b}l4 3` : `M${a} ${b}l-4 3`).join(''), .3, '#c25585'); const S = box(x + 17, y - 63, 18, 50, 2); s.shape(S, CREAM, { ink: .7 }); s.clip(S, () => { for (let i = 0; i < 4; i++) dot(s, box(x + 15, y - 60 + i * 13, 22, 6, 0), GREEN); }); s.line(S, .7); s.line([19, 23.5, 28, 32.5].map(q => `M${x + q} ${y - 13}l0 6`).join(''), .5);
}

export const carnival = {
  lounge(s, w, h) {
    const F = f(h); bunting(s, [[w * .2, 6], [w * .37, 2], [w * .56, 2]], { sag: 26 }); bunting(s, [[w * .72, 2], [w * .82, 6]], { sag: 18 }); for (const [x, l, c, a] of [[24, 74, CORAL, 8], [186, 118, SKY, 10], [212, 74, GOLD, 8], [806, 78, PINK, 8], [836, 122, GREEN, 10], [1002, 70, PLUM, 8]]) curl(s, x, 0, l, c, a);
    mask(s, 104, 100, 1.12); mask(s, 922, 92, .98, { c: CORAL, d: SKY, plumes: [GOLD, CORAL, SKY], n: 3, cat: true });
    // the planet came too
    mask(s, w * .64, 98, .74, { c: GREEN, d: PLUM, n: 0 }); s.line(`M${w * .64 - 13} 121Q${w * .64} 132 ${w * .64 + 13} 121`, .8); jester(s, w * .64, 66, .8, .1);
    // nobody sweeps
    s.line(`M296 ${F - 94}q16 -15 32 0t32 0t30 1t28 -1`, 1.9, GOLD); s.line(`M640 ${F - 92}q14 16 -2 27t3 25`, 1.9, PINK); confetti(s, [[24, 1000, F + 10, F + 57, 100], [262, 758, F - 34, F - 12, 26], [186, 836, F - 129, F - 122, 22], [262, 760, F - 98, F - 92, 12]]);
    balloon(s, 905, 172, 23, GOLD, 932, F - 40); balloon(s, 992, 176, 22, GREEN, 962, F - 40); balloon(s, 950, 160, 26, PLUM, 948, F - 40); chest(s, 948, F + 47); return { taken: [[800, 1016]] };
  },
  galley(s, w, h) {
    const F = f(h); for (const [x, l, c] of [[104, 60, CORAL], [326, 58, SKY], [356, 40, GOLD], [488, 96, PINK]]) curl(s, x, 0, l, c, 8); lost(s, 232, 27, .98); s.at(432, 10, 1.05, 0, 1, () => { s.shape('M-34 -12L34 -12C36 -2 26 6 18 3C14 14 7 16 4 6C-2 12 -8 22 -13 8C-20 10 -34 2 -34 -12Z', CAKE, { ink: .75 }); s.scribble(-20, -8, 38, 8, TOAST, { n: 4, width: .8 }); });
    pancakes(s, 212, F - 145, 6); ringCake(s, 434, F - 196); s.shape(`M284 ${F - 98}L311 ${F - 98}L307 ${F - 90}L288 ${F - 90}Z`, '#4a4e5e', { ink: .6 }); s.pen([[286, F - 96], [268, F - 101]], 1.2, 1, INK);
    s.shape(box(32, F - 71, 322, 48, 2), CREAM, { ink: .7 }); for (let i = 0; i < 10; i++) s.shape(diamond(48 + i * 32.2, F - 69, 15, 22), [PLUM, GOLD, GREEN][i % 3], { ink: .5 }); confetti(s, [[24, 480, F + 14, F + 56, 44], [26, 362, F - 88, F - 78, 18]], 8, .9); return {};
  },
  garden(s, w, h, o) {
    const C = crowns(w, h, o.season), at = x => [x, glass(w, h, x) + 8]; bunting(s, [at(430), at(620), at(810), at(1000), at(1190), at(1380), at(1580)], { sag: 40, gap: 36, a: 12, b: 17 });
    C.forEach(([x, y, k], i) => { for (const [a, l] of i % 2 ? [[-.55, 58], [.5, 44]] : [[-.62, 48], [.12, 62], [.66, 40]]) if (glass(w, h, x + a * k * 1.1) < y - 60) curl(s, x + a * k, y - 2, l, ALL[(i * 2 + (a > 0) * 3 + (a > .6)) % 6], 7); if (i % 2 === 0 && k > 60 && glass(w, h, x) < y - k * 1.5) mask(s, x, y - k * .46, k / 66, i % 4 ? { c: SKY, d: CORAL, plumes: [CORAL, GOLD, SKY], n: 5 } : { n: 5 }); });
    jester(s, w / 2, 158, .98, -.06, [CORAL, SKY, PINK]); confetti(s, [[180, 1860, h - 26, h - 3, 120], [600, 840, h - 32, h - 24, 14]], 21, 1.1); return {};
  },
  library(s, w, h) { const mid = h * .47; strung(s, [[10, mid + 17], [w / 2, mid + 17], [w - 10, mid + 17]], { sag: 7, gap: 47, color: '#5a2a2a' }, (x, y, a, i) => mask(s, x, y + 14, .36, { n: 0, c: ALL[i % 6], d: ALL[(i + 2) % 6], cat: i % 3 === 1 })); for (const [x, l, c] of [[18, 90, CORAL], [w - 18, 104, SKY]]) curl(s, x, 0, l, c, 7); return {}; },
  // The captain's chair is kept warm by somebody else today.
  bridge(s, w, h) { const F = f(h); jester(s, w * .4, F - 100, .92); for (const [x, l, c] of [[22, 88, CORAL], [w * .33, 52, GOLD], [w * .64, 60, PINK], [w - 14, 100, GREEN]]) curl(s, x, 0, l, c, 8); confetti(s, [[40, w - 50, F - 98, F - 90, 22], [16, w - 16, F + 12, F + 56, 34]], 12); return {}; },
  // Every mask starts out white.
  workshop(s, w, h) {
    const F = f(h) - 88; mask(s, 206, F - 26, .72, { n: 0, c: '#f6f1ea', d: '#f6f1ea' }); mask(s, 300, F - 27, .78, { n: 5, c: PLUM, d: '#f6f1ea', plumes: [GOLD, PLUM, PINK] }); for (const [x, c] of [[246, PLUM], [262, GOLD]]) { s.shape(box(x - 7, F - 13, 14, 13, 3), WHITE, { ink: .5 }); s.shape(box(x - 6, F - 15, 12, 5, 2), c, { ink: .4 }); }
    for (const [x, l, c] of [[14, 60, SKY], [226, 88, GOLD], [390, 66, CORAL]]) curl(s, x, 0, l, c, 7); confetti(s, [[60, 440, F + 1, F + 8, 26], [20, 484, F + 104, F + 144, 36]], 15); return {};
  },
  gallery(s, w, h) { for (const [x, l, c] of [[14, 70, PLUM], [w - 14, 84, GOLD]]) curl(s, x, 12, l, c, 7); confetti(s, [[16, w - 16, h - 46, h - 6, 40]], 31); return {}; },
  // She looks at everybody now.
  reactor(s, w, h) { const F = f(h); for (const [x, l, c] of [[72, 96, CORAL], [w - 92, 84, GOLD]]) curl(s, x, 0, l, c); mask(s, w / 2, 110, 1.34, { n: 0, glow: '#e9fbff' }); s.line(`M${w / 2 - 22} 162Q${w / 2} 180 ${w / 2 + 22} 162`, 1.1, '#2b6f96'); jester(s, w / 2, 49, .56, -.05, [CORAL, GOLD, SKY]); confetti(s, [[14, w - 14, F + 12, F + 56, 40]], 18); return {}; },
  radio(s, w, h) { const F = f(h); bunting(s, [[200, 1], [w - 8, 1]], { sag: 3, gap: 24, a: 7, b: 9 }); for (const [x, l, c] of [[14, 90, GOLD], [178, 96, SKY]]) curl(s, x, 0, l, c, 7); confetti(s, [[14, w - 14, F + 12, F + 56, 34]], 27); return {}; },
  cinema(s, w) { face(s, 21, 58, 15, false, GOLD, -.12); face(s, w - 21, 58, 15, true, SKY, .12); return {}; },
  // The ship goes as a ship in a mask. Two of her windows happen to be in the right place.
  hull(s, P) {
    const S = skyline(P), w = P.width, X = w + 236, lamps = [], side = q => `M${X} 224C${X + q * 26} 222 ${X + q * 46} 246 ${X + q * 90} 254C${X + q * 168} 268 ${X + q * 236} 214 ${X + q * 224} 156C${X + q * 208} 104 ${X + q * 100} 108 ${X} 172Z`, eyes = circle(w + 92, 186, 42) + circle(w + 376, 196, 42);
    along(S.dome, 74, (x, y, a, i) => { s.at(x, y, 1, a, 1, () => s.shape(diamond(0, -88, 25, 38), ALL[i % 4], { ink: 1 })); if (i % 3 === 1) lamps.push([x + Math.sin(a) * 50, y - Math.cos(a) * 50, ['#a070ff', '#ffd060', '#50e0a0', '#ff8a70'][i % 4], 3.4]); }, .085, .9);
    [[-6, 2.7, .12, PLUM], [14, 3.2, .3, GOLD], [30, 3.4, .5, GREEN], [44, 3.2, .72, CORAL], [54, 2.7, .95, SKY]].forEach(([x, k, a, c]) => feather(s, X + x, 112, k, a, c)); s.clip(`M${w} 60L${w + 520} 60L${w + 520} 300L${w} 300Z` + eyes, () => { s.shape(side(-1), PLUM, { ink: 1.2 }); s.shape(side(1), GREEN, { ink: 1.2 }); for (const q of [-1, 1]) for (const [a, b] of [[62, 176], [205, 150], [205, 206], [98, 212]]) s.shape(diamond(X + q * a, b - 18, 11, 18), GOLD, { ink: .5 }); }); s.line(eyes, 2.6); s.line(eyes, 1.3, GOLD); s.shape(star(X, 142, 62, .46), GOLD, { ink: 1.1 });
    jester(s, -206, -306, 4.1, 0, [PLUM, GOLD, GREEN]); for (const [x, y] of [[-206 - 74 * 4.1, -306 - 14 * 4.1], [-206 + 8 * 4.1, -306 - 70 * 4.1], [-206 + 74 * 4.1, -306 - 14 * 4.1]]) lamps.push([x, y, '#ffe08a', 3.4]); return { lamps };
  },
};
