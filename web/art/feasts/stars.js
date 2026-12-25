// The first flight into space, and the Moon landing: the planets in paper and in the right
// order, a rocket of cardboard big enough to sit in, and a lander on the grass. The Admiral
// is the only one aboard who has always worn a helmet, so he flies.

import { INK, WHITE, box, circle, mix, petals, star, write } from '../sketch.js';
import { FLOOR, wood } from '../parts.js';
import { duck } from './midsummer.js';

const CARD = '#d6a86c', EDGE = '#a87843', PALE = '#ecc994', RED = '#e2584f', GOLD = '#ffd65c', FOIL = '#ced8e6', NIGHT = '#28396b', SHADE = '#20183a', f = h => h - FLOOR;

// ---- planets of paper -------------------------------------------------------------------
const WORLD = {
  mercury: ['#bdb4ac', (s, r) => s.flat(circle(-r * .3, -r * .2, r * .26) + circle(r * .36, r * .3, r * .2), '#958b84')],
  venus: ['#f5d08a', (s, r) => s.mark(`M${-r} ${-r * .3}q${r * .9} ${r * .5} ${r * 2} 0M${-r} ${r * .35}q${r} ${r * .4} ${r * 2} ${-r * .1}`, '#dd9f54', .7)],
  earth: ['#5aa6e8', (s, r) => { s.flat(`M${-r * .95} ${-r * .3}C${-r * .6} ${-r * .95} ${-r * .1} ${-r * .8} ${-r * .1} ${-r * .45}C${-r * .1} ${-r * .1} ${-r * .5} ${r * .05} ${-r * .42} ${r * .5}C${-r * .7} ${r * .3} ${-r} ${r * .1} ${-r * .95} ${-r * .3}ZM${r * .2} ${-r * .1}C${r * .5} ${-r * .6} ${r} ${-r * .4} ${r} 0C${r * .9} ${r * .5} ${r * .55} ${r * .9} ${r * .4} ${r * .55}C${r * .35} ${r * .2} ${r * .05} ${r * .2} ${r * .2} ${-r * .1}Z`, '#6cc28d'); s.mark(`M${-r * .5} ${-r * .62}q${r * .5} ${-r * .2} ${r * .9} ${r * .06}M${-r * .2} ${r * .72}q${r * .4} ${r * .1} ${r * .7} ${-r * .1}`, WHITE, .75); }],
  mars: ['#dc6843', (s, r) => { s.flat(`M${-r * .5} ${-r}Q0 ${-r * .5} ${r * .5} ${-r}Z`, WHITE); s.flat(`M${-r} ${r * .1}Q${-r * .2} ${-r * .3} ${r * .2} ${r * .2}T${r} ${r * .3}Q${r * .2} ${r * .8} ${-r * .3} ${r * .45}T${-r} ${r * .1}Z`, '#b84c30'); }],
  jupiter: ['#f3d0a2', (s, r) => { s.flat(`M${-r} ${-r * .62}h${r * 2}v${r * .26}h${-r * 2}ZM${-r} ${r * .5}h${r * 2}v${r * .2}h${-r * 2}Z`, '#d79a68'); s.flat(`M${-r} ${-r * .12}Q0 ${-r * .02} ${r} ${-r * .12}v${r * .3}Q0 ${r * .3} ${-r} ${r * .18}Z`, '#c57f50'); s.shape(`M${r * .12} ${r * .3}c0 ${-r * .2} ${r * .52} ${-r * .2} ${r * .52} 0c0 ${r * .2} ${-r * .52} ${r * .2} ${-r * .52} 0Z`, '#dc5a48', { ink: .3 }); }],
  saturn: ['#f6d88e', (s, r) => s.flat(`M${-r} ${-r * .5}h${r * 2}v${r * .22}h${-r * 2}ZM${-r} ${r * .42}h${r * 2}v${r * .2}h${-r * 2}Z`, '#e0b061')],
  uranus: ['#a9e6e4', (s, r) => s.mark(`M${-r * .5} ${-r * .8}q${r * .6} ${r * .8} ${r * .2} ${r * 1.7}`, '#dff8f6', 1)],
  neptune: ['#4f7fe0', (s, r) => { s.mark(`M${-r * .7} ${-r * .3}q${r * .6} ${-r * .3} ${r * 1.1} 0M${-r * .3} ${r * .5}q${r * .5} ${r * .2} ${r * .9} ${-r * .1}`, '#a8c4ff', .8); s.flat(circle(r * .2, r * .12, r * .2), '#2f55b0'); }],
  moon: ['#eae5d8', (s, r) => { for (const [a, b, q] of [[-.36, -.34, .24], [.38, -.1, .17], [-.12, .42, .28], [.42, .5, .12], [-.66, .16, .11]]) s.shape(circle(a * r, b * r, q * r), '#cbc4b4', { ink: .32, inkColor: '#8f887a' }); }],
};
const ringed = (r, up) => `M${-r * 1.95} 0C${-r * 1.9} ${up * r * .72} ${r * 1.9} ${up * r * .72} ${r * 1.95} 0`;
// Hanging on a thread that begins at height `from`. Without one it is on a stick, or on its own.
export function world(s, kind, x, y, r, from = null, ink = .8) {
  const [c, paint] = WORLD[kind], d = circle(0, 0, r); if (from !== null) s.line(`M${x} ${from}L${x} ${y - r}`, .35, '#8a7f98');
  s.at(x, y, 1, kind === 'saturn' ? -.28 : -.1, 1, () => {
    if (kind === 'saturn') s.tube(ringed(r, -1), r * .24, '#d9a05c', { ink: .55 }); s.shape(d, c, { ink: 0 }); s.clip(d, () => { paint(s, r); s.flat(`M${r * .5} ${-r}A${r * 1.2} ${r * 1.2} 0 0 1 ${-r * .7} ${r * .86}L${r} ${r}L${r} ${-r}Z`, SHADE + '24'); }); s.shape(d, null, { ink, cover: false });
    if (kind === 'saturn') { s.save(); const p = ringed(r, 1); s.tube(p, r * .24, '#eebf72', { ink: .55 }); s.restore(); } s.mark(`M${-r * .66} ${-r * .3}Q${-r * .5} ${-r * .66} ${-r * .16} ${-r * .74}`, WHITE, Math.min(1, r / 22));
  });
}

// ---- things of cardboard ---------------------------------------------------------------------
const tape = (s, x, y, a, l = 30) => s.at(x, y, 1, a, 1, () => s.shape(`M${-l / 2} -5L${l / 2} -5l-2 3l2 3l-2 4L${-l / 2} 5l2 -4l-2 -3Z`, '#f3e6bd', { ink: .35, inkColor: '#b89a62' }));
// A small rocket that points up, its middle at (0,0), about 70 high.
function dart(s, x, y, k = 1, turn = 0, body = WHITE) {
  s.at(x, y, k, turn, 1, () => { s.shape('M-7 30Q-9 44 0 58Q9 44 7 30Z', '#ffb03a', { ink: .6 }); s.shape('M-13 6L-27 30L-12 25ZM13 6L27 30L12 25Z', RED, { ink: .8 }); s.shape('M-14 28C-18 0 -14 -24 0 -40C14 -24 18 0 14 28Z', body, { ink: .85 }); s.shape('M-13 -18C-10 -28 -5 -35 0 -40C5 -35 10 -28 13 -18Q0 -13 -13 -18Z', RED, { ink: .6 }); s.shape(circle(0, 0, 7), '#8fd8ff', { ink: .6 }); s.line('M-14.5 19Q0 23 14.5 19', .4); });
}
// The Admiral in his bowl. He is a goldfish.
function admiral(s, x, y, r) {
  s.shape(`M${x - r * .7} ${y + r * .72}L${x + r * .7} ${y + r * .72}L${x + r * .86} ${y + r * 1.12}L${x - r * .86} ${y + r * 1.12}Z`, FOIL, { ink: .6 }); s.shape(circle(x, y, r), '#d8effb', { ink: .8 }); s.clip(circle(x, y, r - 1), () => s.flat(`M${x - r} ${y - r * .4}q${r * .5} ${-r * .16} ${r} 0t${r} 0v${r * 2}h${-r * 2}Z`, '#8fd0f2'));
  s.at(x, y + r * .12, r / 22, -.06, 1, () => { s.shape('M-9 0C-15 -10 -19 -9 -18 -1C-19 7 -15 9 -9 2Z', '#f59a3c', { ink: .5 }); s.shape('M-10 1C-6 -11 9 -12 14 0C9 11 -6 11 -10 1Z', '#ee7c33', { ink: .6 }); s.shape(circle(7, -2.6, 3.3), WHITE, { ink: .3 }); s.flat(circle(7.8, -2.4, 1.7), INK); s.line('M9 4q2 1.6 4 -.4', .35); });
  s.mark(`M${x - r * .66} ${y - r * .3}Q${x - r * .5} ${y - r * .66} ${x - r * .1} ${y - r * .76}`, WHITE, .9);
}
// The rocket somebody can sit in: boxes, tape, two paper plates and all the red paint there was.
function ship(s, x, y, k) {
  s.at(x, y, k, 0, 1, () => {
    for (const q of [-1, 1]) s.shape(`M${q * 44} -104C${q * 74} -92 ${q * 92} -46 ${q * 88} 6L${q * 60} -6L${q * 42} -8Z`, q < 0 ? RED : mix(RED, SHADE, .16)); s.shape('M-26 -16L26 -16L34 10L-34 10Z', FOIL, { ink: .8 }); s.line('M-18 -8l5 15M-3 -10l-2 18M12 -9l6 16', .35, '#7d8aa3');
    s.shape('M-49 -12L-51 -212Q0 -222 51 -212L49 -12Q0 -2 -49 -12Z', CARD); s.flat('M28 -216L51 -212L49 -12L28 -7Z', '#c3925a'); s.line('M-46 -204l0 186M-41 -204l0 187', .22, EDGE); s.line('M-50 -118Q0 -110 50 -118', .5, EDGE);
    s.shape('M-57 -206C-48 -262 -20 -304 0 -326C20 -304 48 -262 57 -206Q0 -190 -57 -206Z', RED); s.flat('M20 -300C40 -270 52 -240 57 -206L30 -201C32 -240 30 -270 20 -300Z', mix(RED, SHADE, .16)); s.mark('M-38 -226C-32 -252 -22 -272 -12 -286', '#ffb3a6', 1.1); write(s, 'ARK 2', 0, -221, 13, WHITE, 1.05);
    // his window is a paper plate
    s.shape(petals(0, -157, 43, 40, 20, .1, 1.04), WHITE, { ink: .8 }); s.shape(circle(0, -157, 34), NIGHT, { ink: .7 }); admiral(s, 0, -161, 25);
    // a door cut with the bread knife, and a cushion for whoever comes along
    s.shape('M-29 -12L-29 -78Q-29 -104 -1 -104Q27 -104 27 -78L27 -9Q0 -6 -29 -12Z', '#5a3d2c', { ink: .8 }); s.shape(box(-25, -28, 48, 18, 8), '#5aa6e8', { ink: .6 }); s.shape(circle(-1, -62, 13), '#f4efe2', { ink: .6 }); s.line('M-1 -75l0 26M-14 -62l26 0', .4, '#a79f8c'); for (const [i, c] of [GOLD, '#7fe08a', '#ff8f7a'].entries()) s.shape(circle(-13 + i * 12, -88, 3.6), c, { ink: .35 });
    s.shape('M27 -78C29 -90 27 -98 23 -100L50 -92Q56 -88 56 -78L58 -2L27 -9Z', PALE, { ink: .8 }); s.line('M33 -86L34 -10M40 -88L42 -8M47 -88L50 -6', .22, EDGE); tape(s, 26, -52, .1, 22); tape(s, -48, -196, -.5); tape(s, 46, -128, .7, 26); s.shape(star(0, -330, 14, .47), GOLD, { ink: .8 });
  }); return [[-13, GOLD], [-1, '#7fe08a'], [11, '#ff8f7a']].map(([a, c]) => [x + a * k, y - 88 * k, c, .6]);
}
// A helmet for the way outside. This morning it was the salad bowl.
function helmet(s, x, y, k = 1) { s.at(x, y, k, 0, 1, () => { s.line('M15 -40C22 -52 26 -50 27 -60', .7); s.shape(circle(27, -62, 4), RED, { ink: .5 }); s.shape('M-29 -4C-36 -58 36 -58 29 -4Q0 3 -29 -4Z', '#f4f1ea'); s.shape('M-20 -12C-25 -42 21 -44 19 -14Q0 -7 -20 -12Z', NIGHT, { ink: .75 }); s.mark('M-13 -20Q-13 -30 -4 -33', '#8fb8f0', 1.1); s.shape('M-33 -6Q0 4 33 -6L32 3Q0 12 -32 3Z', FOIL, { ink: .7 }); s.shape(star(24, -24, 5.5), RED, { ink: .3 }); }); }
// Felt, a thimble of courage and a glass from the egg cups.
function mouse(s, x, y, k) { s.at(x, y, k, 0, 1, () => { s.pen([[-8, -4], [-20, -2], [-22, -12]], .5, .3, '#c98a92'); s.shape(box(-15, -22, 10, 16, 3), FOIL, { ink: .5 }); s.shape('M-9 0C-12 -20 12 -20 9 0Z', WHITE, { ink: .7 }); s.shape('M8 -14L21 -18L20 -12L9 -8Z', WHITE, { ink: .5 }); s.shape(circle(-7, -33, 5) + circle(8, -34, 5), '#b9b2c4', { ink: .5 }); s.shape(circle(0, -26, 9), '#cdc7d6', { ink: .6 }); s.shape(circle(3, -27, 1.3) + circle(8, -25, 1.5), INK, { ink: .1 }); s.line(circle(1, -27, 15), .65); s.mark('M-8 -33Q-5 -38 1 -39', WHITE, .9); s.shape(box(-6, -4, 6, 5, 1) + box(2, -4, 6, 5, 1), FOIL, { ink: .4 }); }); }
// The lander: gold paper from the chocolate, a shoe box, and four plates to stand on.
function eagle(s, x, y, k) {
  s.at(x, y, k, 0, 1, () => {
    for (const q of [-1, 1]) { s.tube(`M${q * 30} -56L${q * 66} -8M${q * 34} -26L${q * 54} -26`, 4, FOIL, { ink: .55 }); s.shape(`M${q * 68 - 15} -5Q${q * 68} -12 ${q * 68 + 15} -5Q${q * 68} 5 ${q * 68 - 15} -5Z`, FOIL, { ink: .7 }); }
    s.shape('M-46 -34L-38 -64L38 -64L46 -34L32 -18L-32 -18Z', '#f2bd45'); s.flat('M-46 -34L-38 -64L-14 -64L-20 -34L-32 -18ZM8 -64L38 -64L20 -42Z', '#ffd877'); s.flat('M46 -34L32 -18L4 -18L20 -40Z', '#d99a2c'); s.line('M-20 -34L-14 -64M-20 -34L-30 -20M-46 -34L-20 -34L20 -41L46 -34M20 -41L8 -64M20 -41L8 -18', .28, '#a87420');
    s.shape('M-30 -64L-40 -86L-29 -112L-8 -124L18 -124L35 -108L40 -86L28 -64Z', '#efe8d8'); s.flat('M18 -124L35 -108L40 -86L28 -64L14 -64L22 -92Z', '#d8cfba'); s.shape('M-30 -104L-12 -109L-16 -90Z', NIGHT, { ink: .6 }); s.shape('M30 -102L13 -109L17 -90Z', NIGHT, { ink: .6 }); s.shape(box(-10, -87, 21, 22, 5), '#cfc5ad', { ink: .6 }); s.shape(circle(6, -76, 1.8), INK, { ink: .1 });
    s.line('M20 -124L24 -138', .6); s.shape('M14 -146Q24 -128 36 -142Z', FOIL, { ink: .6 }); s.line('M-14 -124l0 -20', .5); s.shape(circle(-14, -146, 3), RED, { ink: .4 }); for (const q of [-1, 1]) s.line(`M${q * 40} -92l${q * 9} 0M${q * 46} -99l0 14`, .7);
    s.tube('M-7 -62L-7 -4M9 -62L9 -4', 2.6, '#c98b52', { ink: .45 }); s.line('M-7 -52l16 0M-7 -41l16 0M-7 -30l16 0M-7 -19l16 0', .6, '#7a4a2a');
  });
}
// Dust from a boot, heel at the back, pointing up. `side` is left or right.
function boot(s, x, y, a, side, k) { s.at(x, y, k, a, side, () => { s.shape('M-8 2C-10 -8 -10 -20 -3 -22C6 -24 10 -14 8 -4C7 0 7 2 6 4Q-2 6 -8 2Z', '#f1f3f8', { ink: .4, inkColor: '#7d88a3' }); s.shape('M-7 8Q0 11 6 9L6 17Q0 22 -7 17Z', '#f1f3f8', { ink: .4, inkColor: '#7d88a3' }); s.line('M-6 -16l12 -1M-7 -11l14 0M-7 -6l14 0M-6 -1l12 0M-5 13l10 0', .4, '#8f9bb5'); }); }
function sun(s, x, y, r) { s.line(`M${x} 0L${x} ${y - r}`, .35, '#8a7f98'); s.shape(star(x, y, r * 1.5, .7, 13), '#ff9d3c', { ink: .8 }); s.shape(circle(x, y, r), GOLD, { ink: .8 }); s.line(`M${x - r * .34} ${y - r * .16}l.1 0M${x + r * .34} ${y - r * .16}l.1 0`, 1.5); s.line(`M${x - r * .36} ${y + r * .24}q${r * .36} ${r * .36} ${r * .72} 0`, .7); }
// The flag of everybody, with a rod along the top: there is no wind where it goes.
function earthFlag(s, x, y, tall, wide = 78) { const h = wide * .62, t = y - tall; s.tube(`M${x} ${y}L${x} ${t - 4}`, 4, FOIL, { ink: .55 }); s.shape(`M${x} ${t}L${x + wide} ${t}Q${x + wide + 3} ${t + h * .3} ${x + wide - 2} ${t + h * .6}T${x + wide} ${t + h}Q${x + wide * .7} ${t + h - 6} ${x + wide * .5} ${t + h}T${x} ${t + h - 2}Z`, '#3a62c4', { ink: .85 }); s.tube(`M${x} ${t}L${x + wide + 3} ${t}`, 3, FOIL, { ink: .5 }); world(s, 'earth', x + wide * .5, t + h * .52, h * .31, null, .5); s.line(`M${x + wide * .16} ${t + 5}l2 ${h * .7}M${x + wide * .85} ${t + 5}l-3 ${h * .6}`, .28, '#25428c'); }

export const stars = {
  lounge(s, w, h) {
    const F = f(h), lamps = [];
    // the sun belongs in the corner, as in every good drawing
    let ray = ''; for (let i = 0; i < 7; i++) { const a = .02 + i * .255, P = (t, r) => `${Math.cos(t) * r} ${Math.sin(t) * r}`; ray += `M${P(a - .1, 86)}L${P(a, i % 2 ? 126 : 142)}L${P(a + .1, 86)}Z`; } s.shape(ray, '#ff9d3c', { ink: .8 }); s.shape(circle(0, 0, 98), GOLD); s.flat(circle(0, 0, 74), '#ffe58a'); s.line('M30 34l.1 0M56 20l.1 0', 2.3); s.line('M34 58C48 66 66 56 70 40', .9); s.mark('M22 50l-7 5M27 54l-7 5M74 22l7 -4M76 28l8 -3', '#ff8f7a', 1);
    for (const [k, x, y, r] of [['mercury', .183, 66, 12], ['venus', .232, 112, 18], ['earth', .302, 72, 24], ['mars', .366, 126, 17], ['jupiter', .45, 86, 40], ['saturn', .551, 76, 23], ['uranus', .748, 70, 20], ['neptune', .803, 118, 21]]) world(s, k, w * x, y, r, 14); world(s, 'moon', w * .302 + 42, 58, 8, 14, .5);
    s.line(`M${w * .668} 14L${w * .668} 34`, .35, '#8a7f98'); dart(s, w * .668, 48, .86, 1.2);
    helmet(s, w * .238, F - 66, .92); lamps.push(...ship(s, w - 91, F + 48, .96)); return { lamps, taken: [[w - 185, w]] };
  },
  galley(s, w, h) {
    const F = f(h), x = w - 70; s.line('M32 0L32 54', .35, '#8a7f98'); dart(s, 32, 92, .95, .08); for (const [k, X] of [['saturn', 120], ['jupiter', 230], ['moon', 340]]) world(s, k, X, 30, 21, 0);            // the lamps have dressed up as well
    for (const [k, a, y, r] of [['venus', 207, 134, 11], ['mars', 234, 137, 9], ['earth', 264, 135, 13], ['uranus', 293, 138, 9]]) world(s, k, a, y, r, 116, .65);
    for (const [a, y, l] of [[219, 88, 'SUN'], [251, 86, 'TEA'], [285, 91, 'AIR'], [320, 87, 'JAM'], [355, 90, 'PIE']]) { s.shape(box(a - 10, y - 6, 20, 12, 1), WHITE, { ink: .35 }); write(s, l, a, y, 6, NIGHT, .5); }
    // everybody knows what the Moon is made of, and who got there first
    s.shape(box(x - 46, 122, 96, 7, 3), wood, { ink: .7 }); s.shape(`M${x - 42} 123C${x - 42} 68 ${x + 46} 68 ${x + 46} 123Z`, GOLD); for (const [a, b, r] of [[-24, 106, 8], [4, 113, 6], [26, 103, 9], [-3, 95, 5], [40, 118, 3.5]]) s.shape(circle(x + a, b, r), '#e6ac38', { ink: .45, inkColor: '#a87420' });
    earthFlag(s, x + 23, 86, 68, 40); mouse(s, x - 6, 84, 1.3); return { lamps: [120, 230, 340].map(X => [X, 32, '#ffd65c', 2.4]) };
  },
  garden(s, w, h, o) {
    const m = w * .5, lamps = []; sun(s, m - 402, 92, 27); if (o.night) lamps.push([m - 402, 92, '#ffd65c', 4]);
    for (const [k, x, y, r] of [['mercury', -352, 64, 11], ['venus', -284, 104, 18], ['earth', -214, 74, 25], ['mars', -150, 108, 16], ['jupiter', -22, 70, 37], ['saturn', 84, 84, 23], ['uranus', 170, 60, 19], ['neptune', 232, 100, 20]]) world(s, k, m + x, y, r, 0); world(s, 'moon', m - 172, 60, 8, 0, .5); dart(s, m + 318, 86, 1.1, 1.15); s.line(`M${m + 318} 0L${m + 318} 72`, .35, '#8a7f98');
    // the pond has a new name for the day, and something has landed in it
    s.shape(box(m - 229, h - 66, 6, 56, 1), '#8a5a3a', { ink: .6 }); s.shape(box(m - 275, h - 100, 98, 37, 3), PALE, { ink: .8 }); write(s, 'SEA OF', m - 226, h - 90, 7.5, NIGHT, .6); write(s, 'TRANQUILITY', m - 226, h - 74, 7.5, NIGHT, .6);
    // somebody was there before them and has a flag up already; it is the side where nobody stands in front of her
    earthFlag(s, m - 488, h - 12, 130, 64); duck(s, m - 477, h - 13, .72, () => { s.line(circle(17, -36, 25), 1); s.mark('M-1 -44Q3 -54 12 -56', WHITE, 1.3); });
    eagle(s, m - 338, h - 13, 1.12); s.mark(`M${m - 426} ${h - 10}q14 5 28 0M${m - 352} ${h - 9}q14 5 28 0M${m - 276} ${h - 10}q14 5 28 0`, WHITE, .7); return { lamps, taken: [[m - 410, m - 290]] };
  },
  // The captain's chair is ready for the way outside.
  bridge(s, w, h) { const F = f(h); earthFlag(s, w * .1, F - 92, 146, 92); helmet(s, w * .4, F - 88, 1.45); return {}; },
  // Somebody has been for a walk where it weighs less.
  reactor(s, w, h) {
    const F = f(h), put = (x, y, a, side, k = 1) => boot(s, x, y, a, side, k); for (let i = 0; i < 2; i++) put(24 + i * 42, F + (i % 2 ? 24 : 42), 1.571, i % 2 ? 1 : -1, .92);
    for (let i = 0; i < 7; i++) put(i % 2 ? 100 : 76, F - 8 - i * 42, 0, i % 2 ? 1 : -1); for (let i = 0; i < 5; i++) put(122 + i * 42, i % 2 ? 24 : 13, 1.571, i % 2 ? 1 : -1, .92); return {};
  },
  workshop(s, w, h) {
    const F = f(h), y = F - 88; s.shape(`M168 ${y - 2}L168 ${y - 58}L252 ${y - 58}L252 ${y - 2}Z`, CARD); s.shape(`M168 ${y - 58}L150 ${y - 74}L228 ${y - 74}L252 ${y - 58}Z`, PALE, { ink: .8 }); s.shape(circle(210, y - 28, 19), '#5a3d2c', { ink: .7 }); tape(s, 168, y - 44, 1.45, 24);
    s.shape(circle(274, y - 13, 12), '#f3e6bd', { ink: .8 }); s.shape(circle(274, y - 13, 5), '#d9e2d0', { ink: .6 }); s.shape(box(300, y - 26, 26, 25, 3), FOIL, { ink: .75 }); s.shape(box(297, y - 30, 32, 7, 2), '#eef2f8', { ink: .6 }); s.flat(`M301 ${y - 16}h24v10h-24Z`, RED); s.pen([[306, y - 30], [322, y - 58]], 1.2, .9, '#c98b52');
    s.line(circle(w - 118, y - 24, 31), .8); s.mark(`M${w - 141} ${y - 32}Q${w - 136} ${y - 48} ${w - 122} ${y - 51}`, WHITE, 1.2); s.shape(`M${w - 144} ${y - 5}Q${w - 118} ${y + 3} ${w - 92} ${y - 5}l2 6Q${w - 118} ${y + 9} ${w - 146} ${y + 1}Z`, FOIL, { ink: .6 }); return {};
  },
  // The first of them all was a ball that went beep.
  radio(s) { s.line('M112 72L112 90', .35, '#e0c8d0'); s.line('M102 112Q96 134 80 152M109 116Q108 140 100 160M116 116Q122 138 122 158M123 111Q136 128 146 146', .6, '#dfe6f2'); s.shape(circle(112, 104, 16), FOIL, { ink: .9 }); s.mark('M102 99Q105 92 112 91', WHITE, 1.1); s.line('M97 107Q112 115 127 107', .3, '#7d8aa3'); write(s, 'BEEP', 48, 85, 13, WHITE, .75); return {}; },
  // From the Earth to the Moon over the roof of the garden, drawn with a dotted line as in the books.
  hull(s, P) {
    const G = P.by.garden, C = P.by.chapel, a = [G.x + 42, -228], b = [C.x - 146, -236], q = [(a[0] + b[0]) / 2, -560], at = t => [0, 1].map(i => a[i] * (1 - t) ** 2 + 2 * q[i] * t * (1 - t) + b[i] * t * t); let dash = ''; for (let i = 3; i < 47; i++) { if (i > 22 && i < 30) continue; const [x, y] = at(i / 50), [X, Y] = at((i + .5) / 50); dash += `M${x} ${y}L${X} ${Y}`; }
    s.line(dash, 2.2, '#fff3c0'); world(s, 'earth', ...a, 84, null, 1.3); world(s, 'moon', ...b, 70, null, 1.3); const [x, y] = at(.52); s.lineWidth /= 2.4; dart(s, x, y, 3.3, 1.571); s.lineWidth *= 2.4; return { lamps: [[x - 150, y, '#ffb03a', 6]] };
  },
};
