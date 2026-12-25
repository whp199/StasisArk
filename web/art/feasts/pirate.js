// Talk Like a Pirate Day. The black flag smiles, the treasure is chocolate, the plank has the
// rules of a swimming pool, and whatever aboard has something like a face wears an eye patch.

import { INK, WHITE, box, circle, mix, star, write } from '../sketch.js';
import { FLOOR, wood } from '../parts.js';

const BLACK = '#373444', BONE = '#fffaf0', RED = '#d8434a', GOLD = '#ffcf45', BRASS = '#d9a441', DARK = '#6b4a35', OLD = '#f3deac', PLANK = '#d39a5c', FOIL = '#b7c3d6', NIGHT = '#28396b', f = h => h - FLOOR;

// ---- the flag -------------------------------------------------------------------------------
// The friendliest skull there is, about 56 wide, with bones behind it, or what the cook had at hand.
function skull(s, x, y, k, cross = 'bones') {
  s.at(x, y, k, 0, 1, () => {
    if (cross === 'bones') for (const q of [-.52, .52]) s.at(0, 8, 1, q, 1, () => s.shape('M-40 -4L40 -4C37 -15 52 -17 52 -6C61 -5 61 5 52 6C52 17 37 15 40 4L-40 4C-37 15 -52 17 -52 6C-61 5 -61 -5 -52 -6C-52 -17 -37 -15 -40 -4Z', BONE, { ink: .75 }));
    if (cross === 'spoons') { s.at(0, 10, 1, .56, 1, () => s.shape('M-44 -3L34 -3C40 -13 62 -11 62 0C62 11 40 13 34 3L-44 3Q-50 0 -44 -3Z', BONE, { ink: .75 })); s.at(0, 10, 1, 3.1416 - .56, 1, () => { s.shape('M-44 -3L30 -3Q32 -13 42 -13L63 -13L63 13L42 13Q32 13 30 3L-44 3Q-50 0 -44 -3Z', BONE, { ink: .75 }); s.line('M46 -4.5L64 -4.5M46 4.5L64 4.5', 4 / s.lineWidth, BLACK); }); }
    if (cross === 'pencils') for (const [q, c] of [[-.52, '#5aa6e8'], [.52, GOLD]]) s.at(0, 8, 1, q, 1, () => { s.shape('M-52 -5L38 -5L54 0L38 5L-52 5Z', c, { ink: .75 }); s.shape('M38 -5L54 0L38 5Z', '#f6dcb0', { ink: .5 }); s.shape('M48 -2L54 0L48 2Z', INK, { ink: .2 }); s.shape(box(-60, -5, 12, 10, 3), '#ff9db0', { ink: .6 }); });
    const L = n => n / s.lineWidth, face = 'M-25 4C-35 -36 35 -36 25 4C24 13 16 12 15 21Q0 28 -15 21C-16 12 -24 13 -25 4Z'; s.shape(face, BONE, { ink: .95 });
    if (cross === 'small') { s.line('M-10 -6L-10 1M10 -6L10 1', L(13)); s.line('M-9 14Q0 20 9 14', L(5)); return; }
    s.flat(circle(-18, 9, 4.6) + circle(18, 9, 4.6), '#ffb7ac'); s.line('M-10 -5L-10 1M10 -5L10 1', L(13)); s.line('M-12 -5l.1 0M8 -5l.1 0', L(7), WHITE); s.line('M-7.5 3l.1 0M12.5 3l.1 0', L(3), WHITE); s.line('M-1.5 9.5L0 7L1.5 9.5Z', L(2.4)); s.line('M-12 14Q0 25 12 14M-4 18.5l0 4M4 18.5l0 4', L(3));
    s.shape('M24 -12L42 -20L38 -9L46 0L30 -2Z', mix(RED, '#20183a', .18), { ink: .7 }); s.shape('M-28 -6C-32 -42 32 -42 28 -6Q0 -21 -28 -6Z', RED, { ink: .85 }); s.flat(circle(-15, -20, 2.4) + circle(-3, -25, 2.4) + circle(10, -21, 2.4) + circle(20, -15, 2.2) + circle(-21, -12, 2.2), WHITE);
  });
}
// Pinned to a wall by its two upper corners. It has been a blanket before, and it was mended.
function pinned(s, x, y, w, h, cross) {
  s.shape(`M${x} ${y}Q${x + w * .5} ${y + h * .1} ${x + w} ${y}L${x + w * .985} ${y + h * .5}L${x + w * 1.01} ${y + h * .97}Q${x + w * .75} ${y + h * 1.05} ${x + w * .5} ${y + h * .99}T${x - 1} ${y + h}L${x + w * .012} ${y + h * .5}Z`, BLACK); s.mark(`M${x + w * .1} ${y + h * .14}Q${x + w * .14} ${y + h * .5} ${x + w * .08} ${y + h * .88}M${x + w * .9} ${y + h * .14}Q${x + w * .87} ${y + h * .5} ${x + w * .92} ${y + h * .86}`, '#55516a', 1);
  s.at(x + w * .87, y + h * .82, h / 100, .16, 1, () => { s.shape(box(-11, -10, 22, 20, 1), '#5aa6e8', { ink: .5 }); s.line('M-14 -6l5 0M-14 3l5 0M9 -4l5 0M9 5l5 0M-6 -13l0 5M4 -13l0 5M-4 8l0 5M6 8l0 5', .35, '#f3deac'); }); skull(s, x + w * .5, y + h * .54, h / 88, cross); for (const q of [.02, .98]) s.shape(circle(x + w * q, y + 3, 4), GOLD, { ink: .5 });
}
// Flying from a pole at (x, y), to the right, or to the left with flip -1.
function flying(s, x, y, w, h, { flip = 1, ink = 1 } = {}) { s.at(x, y, 1, 0, flip, () => { s.shape(`M0 0C${w * .24} ${-h * .16} ${w * .44} ${h * .16} ${w * .7} ${h * .01}Q${w * .86} ${-h * .08} ${w} ${h * .04}L${w * .94} ${h * .24}L${w * 1.01} ${h * .46}L${w * .94} ${h * .68}L${w * .99} ${h * 1.02}Q${w * .84} ${h * .92} ${w * .7} ${h * 1.01}C${w * .44} ${h * 1.16} ${w * .24} ${h * .86} 0 ${h}Z`, BLACK, { ink }); s.mark(`M${w * .2} ${h * .06}Q${w * .15} ${h * .5} ${w * .2} ${h * .86}M${w * .8} ${h * .06}Q${w * .85} ${h * .5} ${w * .8} ${h * .9}`, '#55516a', ink); s.save(); s.lineWidth *= ink; skull(s, w * .49, h * .53, h / 84); s.lineWidth /= ink; s.restore(); }); }

// ---- the treasure ------------------------------------------------------------------------------
const coin = (s, x, y, r) => { s.shape(circle(x, y, r), GOLD, { ink: .5 }); s.flat(star(x, y, r * .6), '#fff0a8'); };
// One that somebody could not wait for.
const begun = (s, x, y, r) => { s.shape(`M${x - r} ${y}A${r} ${r} 0 0 1 ${x - r * .3} ${y - r * .95}q${r * .1} ${r * .4} ${r * .42} ${r * .22}q${r * .06} ${r * .4} ${r * .44} ${r * .2}q${r * .1} ${r * .3} ${r * .4} ${r * .2}A${r} ${r} 0 0 1 ${x - r} ${y}Z`, '#7d4c30', { ink: .6 }); s.shape(`M${x - r * 1.08} ${y + r * .1}L${x - r * .5} ${y + r * .34}L${x - r * .1} ${y + r * .1}L${x + r * .4} ${y + r * .4}L${x + r * 1.1} ${y + r * .16}Q${x + r * .9} ${y + r * 1.02} ${x} ${y + r * 1.04}Q${x - r * .9} ${y + r * 1.02} ${x - r * 1.08} ${y + r * .1}Z`, GOLD, { ink: .6 }); };
// Its foot in the middle at (x, y), 116 wide and 104 high with the lid up.
function chest(s, x, y, k) {
  s.at(x, y, k, 0, 1, () => {
    s.shape('M-54 -44L-62 -84C-58 -110 58 -110 62 -84L54 -44Z', '#a9693c'); s.shape('M-46 -44L-52 -80C-48 -97 48 -97 52 -80L46 -44Z', '#4a2f26', { ink: .7 }); s.flat('M-58 -92L-46 -98L-40 -44L-51 -44ZM58 -92L46 -98L40 -44L51 -44Z', BRASS);
    s.shape('M-50 -40Q-40 -60 -16 -66Q12 -76 32 -60Q46 -54 50 -40Z', '#f0b93a', { ink: .8 }); for (const [a, b, r] of [[-36, -52, 9], [-20, -62, 9], [20, -66, 9], [36, -54, 9], [-6, -56, 9.5], [10, -52, 9], [-26, -46, 8], [26, -46, 8]]) coin(s, a, b, r);
    s.shape('M-2 -76L6 -84L16 -84L24 -76L11 -62Z', '#e86a9a', { ink: .6 }); s.line('M-2 -76L24 -76M6 -84L11 -62L16 -84', .3, '#a83a68');
    s.shape(box(-57, -44, 114, 44, 4), wood); s.line('M-56 -30l112 0M-56 -15l112 0', .4, '#7a4a2a'); for (const X of [-46, 34]) s.shape(box(X, -45, 12, 46, 1), BRASS, { ink: .6 }); s.shape(box(-11, -49, 22, 22, 4), BRASS, { ink: .75 }); s.shape(circle(0, -40, 3) + 'M-2 -39L2 -39L3 -32L-3 -32Z', INK, { ink: .2 }); let d = ''; for (let i = 0; i < 10; i++) d += circle(31 - Math.cos(i / 9 * 3.14) * 20, -46 + Math.sin(i / 9 * 3.14) * 22, 3.4); s.shape(d, WHITE, { ink: .4 });
  });
}
// ---- odds and ends ---------------------------------------------------------------------------------
// A long board from its foot to its head.
function plank(s, x0, y0, x1, y1, t = 24) { const l = Math.hypot(x1 - x0, y1 - y0); s.at(x0, y0, 1, Math.atan2(y1 - y0, x1 - x0), 1, () => { s.shape(`M0 ${-t / 2}L${l} ${-t / 2 + 1}L${l - 3} 0L${l + 1} ${t / 2}L2 ${t / 2}L-2 2Z`, PLANK, { ink: .95 }); s.line(`M${l * .06} ${-t * .16}Q${l * .3} ${t * .02} ${l * .5} ${-t * .14}T${l * .93} ${-t * .1}M${l * .1} ${t * .24}Q${l * .4} ${t * .1} ${l * .9} ${t * .24}`, .32, '#8a5a33'); s.shape(circle(l * .05, 0, 2.2) + circle(l * .95, 0, 2.2), '#8a8ea0', { ink: .3 }); }); }
function notice(s, x, y, w, lines, turn = 0, size = 9) { const h = lines.length * size * 1.75 + 9; s.at(x, y, 1, turn, 1, () => { s.shape(box(-w / 2, -h / 2, w, h, 3), WHITE, { ink: .8 }); lines.forEach((l, i) => write(s, l, 0, (i - (lines.length - 1) / 2) * size * 1.75, size, i ? NIGHT : RED, size / 11)); s.shape(circle(-w / 2 + 6, -h / 2 + 6, 1.6) + circle(w / 2 - 6, -h / 2 + 6, 1.6), '#8a8ea0', { ink: .3 }); }); }
function hat(s, x, y, k, turn = 0, c = BLACK) { s.at(x, y, k, turn, 1, () => { s.shape('M-26 -8C-26 -46 26 -46 26 -8Z', c, { ink: .9 }); s.shape('M-54 6C-52 -14 -34 -18 -26 -26Q0 -10 26 -26C34 -18 52 -14 54 6Q26 -10 0 -10Q-26 -10 -54 6Z', c, { ink: .9 }); s.line('M-49 -2C-44 -12 -32 -14 -26 -21Q0 -5 26 -21C32 -14 44 -12 49 -2', .7, GOLD); skull(s, 0, -23, .42, 'small'); }); }
// The strap runs from (x0, y0) to (x1, y1) behind the patch.
function patch(s, x, y, r, x0, y0, x1, y1, ink = 1) { s.line(`M${x0} ${y0}L${x} ${y - r * .5}L${x1} ${y1}`, 1.1 * ink); s.shape(`M${x - r} ${y - r * .72}Q${x} ${y - r * 1.12} ${x + r} ${y - r * .72}Q${x + r * 1.08} ${y + r * .66} ${x} ${y + r * 1.1}Q${x - r * 1.08} ${y + r * .66} ${x - r} ${y - r * .72}Z`, BLACK, { ink: .8 * ink }); s.mark(`M${x - r * .5} ${y - r * .36}q${r * .3} ${-r * .2} ${r * .6} ${-r * .16}`, '#6d6884', .9 * ink); }
// Folded from red paper and proud of it. It sits in a ring; its feet are at (x, y).
function parrot(s, x, y, k) {
  s.at(x, y, k, 0, 1, () => {
    s.tube(circle(0, -36, 56), 5, BRASS, { ink: .7 }); s.shape('M-4 0L-26 44L-14 50L4 8Z', '#3f7fd0', { ink: .75 }); s.shape('M2 2L-8 54L6 52L12 0Z', GOLD, { ink: .75 }); s.shape('M-18 -28L-8 -56L14 -60L24 -34L16 2L-4 8Z', RED, { ink: .9 }); s.flat('M14 -60L24 -34L16 2L6 5L12 -30Z', '#f0665f');
    const L = n => n / s.lineWidth; s.shape('M-6 -82L-22 -95L-4 -94L-7 -110L8 -97L15 -106L16 -86Z', GOLD, { ink: .7 }); s.shape('M-16 -56L-9 -80L13 -90L33 -73L28 -48L4 -40Z', '#e8574f', { ink: .9 }); s.shape('M6 -79L25 -76L28 -56L8 -53Z', WHITE, { ink: 0 }); s.shape('M27 -82L52 -70L42 -43L34 -57L26 -60Z', '#f5a83a', { ink: .85 }); s.line('M33 -66L49 -69', .5); s.line('M17 -66l.1 0', L(9.5)); s.line('M15.5 -68l.1 0', L(3.6), WHITE);
    s.shape('M-16 -36L8 -44L12 -22L-10 -14Z', GOLD, { ink: .75 }); s.shape('M-20 -20L12 -24L8 -4L-18 6Z', '#5cb886', { ink: .75 }); s.shape('M-22 -4L8 -8L-4 16L-26 28Z', '#3f7fd0', { ink: .75 }); s.line('M-14 2L-22 24M-2 -4L-14 20', .28, '#28396b'); s.line('M0 6l-3 10M8 4l1 11M15 14l-22 5', .8);
  });
}
// What the bird says. The tail comes out on the left and ends at (tx, ty).
function bubble(s, x, y, w, lines, tx, ty, size = 9) { const h = lines.length * size * 1.6 + 13; s.shape(box(x - w / 2, y - h / 2, w, h, 13) + `M${x - w / 2 + 6} ${y - 6}L${tx} ${ty}L${x - w / 2 + 6} ${y + 10}Z`, WHITE, { ink: .85 }); s.shape(box(x - w / 2 + 2, y - h / 2 + 2, w - 4, h - 4, 11), WHITE, { ink: 0 }); lines.forEach((l, i) => write(s, l, x, y + (i - (lines.length - 1) / 2) * size * 1.6, size, INK, size / 11)); }
// An old map of a place that looks familiar. The X is where the fridge is.
function chart(s, x, y, k, turn = 0) {
  s.at(x, y, k, turn, 1, () => {
    s.shape('M-70 -48L-44 -53L-20 -47L12 -52L42 -47L71 -51L67 -22L72 4L66 28L70 50L34 46L6 52L-24 47L-68 51L-72 22L-66 -6Z', OLD); s.flat('M-70 -48L-44 -53L-20 -47L12 -52L42 -47L71 -51L69 -40L-68 -38ZM-69 40L70 38L70 50L34 46L6 52L-24 47L-68 51Z', '#e3c283');
    s.shape('M-50 -4L-50 -22L-36 -22L-36 -4M-32 -4Q-8 -34 18 -4M22 -4L22 -16L29 -24L36 -16L36 -4', null, { ink: .55, inkColor: '#8a5a33', cover: false }); s.shape('M-52 -4L38 -4C58 0 60 24 36 28L-46 28Z', '#fbeecb', { ink: .75, inkColor: '#8a5a33' }); s.line('M-50 6l84 0M-50 17l84 0M-30 -4l0 32M-8 -4l0 32M14 -4l0 32', .25, '#b98d55');
    s.line('M-44 12l5 0M-34 12l5 0M-24 11l5 0M-15 10l4 2M-7 13l4 0', .75, '#c9464a'); s.line('M0 6l11 11M11 6l-11 11', 1.35, RED); s.line('M50 30l0 14M43 37l14 0', .5, '#8a5a33'); s.flat(star(50, 37, 6, .3, 4), RED); s.line('M-60 36q4 -5 8 0t8 0M-36 38q4 -5 8 0t8 0M-62 -34q4 -5 8 0t8 0M46 -38q4 -5 8 0t8 0', .4, '#7fa7a8'); for (const q of [-62, 62]) s.shape(circle(q, -44, 3.4), RED, { ink: .45 });
  });
}
function wheel(s, x, y, r) { for (let i = 0; i < 4; i++) { const a = i / 4 * Math.PI + .39, c = Math.cos(a) * r * 1.42, d = Math.sin(a) * r * 1.42; s.tube(`M${x - c} ${y - d}L${x + c} ${y + d}`, r * .15, '#a9693c', { ink: .8 }); } s.tube(circle(x, y, r), r * .24, wood, { ink: .95 }); s.line(circle(x, y, r * .985), .3, '#7a4a2a'); s.shape(circle(x, y, r * .3), '#a9693c', { ink: .85 }); s.shape(circle(x, y, r * .15), BRASS, { ink: .6 }); }
function barrel(s, x, y, k) { s.at(x, y, k, 0, 1, () => { s.shape('M-21 0C-28 -18 -28 -36 -21 -54L21 -54C28 -36 28 -18 21 0Z', wood); s.line('M-8 -54C-12 -36 -12 -18 -8 0M8 -54C12 -36 12 -18 8 0', .35, '#7a4a2a'); for (const [Y, q] of [[-46, 24], [-13, 25]]) s.shape(`M${-q} ${Y}L${q} ${Y}L${q} ${Y + 6}L${-q} ${Y + 6}Z`, FOIL, { ink: .6 }); s.shape('M-21 -54C-20 -61 20 -61 21 -54C20 -47 -20 -47 -21 -54Z', '#8a5a33', { ink: .8 }); }); }
const biscuit = (s, x, y, r) => { s.shape(circle(x, y, r), '#e8c288', { ink: .65 }); let d = ''; for (const [a, b] of [[-.45, -.3], [0, -.42], [.45, -.3], [-.45, .25], [0, .1], [.45, .25], [0, .55]]) d += `M${x + a * r} ${y + b * r}l.1 0`; s.line(d, .55, '#9a6a34'); };
// A paper gull on a thread. There are two of them and one biscuit.
function gull(s, x, y, k, flip = 1, fed) {
  s.line(`M${x} 0L${x} ${y - 6 * k}`, .3, '#8a7f98'); s.at(x, y, k, -.1, flip, () => {
    s.shape('M2 -6C-10 -30 -34 -42 -60 -36C-46 -28 -34 -10 -18 4Z', '#e9ebf4', { ink: .8 }); s.flat('M-60 -36C-50 -39 -42 -38 -35 -35L-46 -26Z', '#6d6f80'); s.shape('M-46 2L-22 -6L-20 8L-42 12Z', WHITE, { ink: .8 }); s.shape('M-28 0C-14 -12 8 -14 18 -16C32 -20 42 -10 38 -1C30 13 -4 18 -28 6Z', WHITE, { ink: .85 });
    s.shape('M-14 0C-8 -30 18 -50 48 -48C34 -36 26 -14 12 4Q-2 9 -14 0Z', WHITE, { ink: .85 }); s.flat('M48 -48C38 -50 30 -48 23 -45L36 -34Z', '#6d6f80'); s.line('M-4 0Q8 -26 34 -40', .3, '#b9bccb'); s.shape('M38 -9L56 -3L37 2Z', '#f5a83a', { ink: .65 }); s.line('M30 -8l.1 0', 1.1); if (fed) biscuit(s, 58, -1, 11);
  });
}
// The duck of the pond has gone to sea. The boat was a newspaper.
function boat(s, x, y, k) {
  s.at(x, y, k, 0, 1, () => {
    s.tube('M24 -34L24 -164', 5, '#a9693c', { ink: .6 }); s.shape('M29 -160C52 -166 76 -150 100 -158Q108 -118 96 -82Q64 -94 29 -82Z', BLACK, { ink: .9 }); skull(s, 65, -120, .64); s.shape('M22 -164L-2 -157L22 -150Z', RED, { ink: .6 });
    s.shape('M-46 -30C-58 -54 -48 -58 -42 -52C-38 -60 -34 -64 -28 -64C-38 -86 4 -90 0 -66C4 -50 2 -40 -6 -26Z', GOLD, { ink: .85 }); s.shape('M-4 -76Q12 -78 10 -71Q4 -66 -4 -69Z', '#ee7c33', { ink: .6 }); hat(s, -17, -82, .5, -.06); patch(s, -10, -74, 5, -27, -74, 0, -78, .6);
    s.shape('M-84 -44L-30 -30L30 -30L84 -44L52 2L-52 2Z', WHITE); s.shape('M-30 -30L0 -50L30 -30L0 -8Z', '#ece6d8', { ink: .7 }); s.line('M-84 -44L-52 2M84 -44L52 2M-30 -30L-46 1M30 -30L46 1', .35, '#8a8698'); s.line('M-62 -26l16 4M-60 -19l12 3M-56 -12l10 2M44 -22l16 -4M46 -15l12 -3M46 -8l10 -2', .4, '#a7a2b4');
  });
}

export const pirate = {
  lounge(s, w, h) {
    const F = f(h), lamps = []; plank(s, 214, F + 12, 194, 26, 25); pinned(s, 16, 34, 162, 106); notice(s, 224, 78, 84, ['NO', 'RUNNING'], -.06, 9.5);
    // even the planet has joined
    const X = w * .64, Y = 96; s.line(`M${X + 14} ${Y - 2}l.1 0`, 2.2); s.line(`M${X - 10} ${Y + 17}q12 10 26 -2`, .9); s.shape(`M${X + 36} ${Y - 17}L${X + 62} ${Y - 26}L${X + 54} ${Y - 14}L${X + 66} ${Y - 2}L${X + 42} ${Y - 7}Z`, mix(RED, '#20183a', .18), { ink: .75 }); s.shape(`M${X - 40} ${Y - 9}C${X - 38} ${Y - 56} ${X + 38} ${Y - 56} ${X + 40} ${Y - 9}Q${X} ${Y - 30} ${X - 40} ${Y - 9}Z`, RED, { ink: .85 }); s.flat([[-24, -23], [-8, -31], [10, -30], [26, -21], [-32, -13], [1, -40]].map(([a, b]) => circle(X + a, Y + b, 3)).join(''), WHITE); patch(s, X - 14, Y + 1, 10, X - 39, Y - 4, X + 34, Y - 16);
    s.line('M396 0L396 28', .8, '#c9a06a'); parrot(s, 396, 124, 1.04); bubble(s, 524, 50, 92, ['PIECES', 'OF CAKE!'], 457, 60); chart(s, w - 88, 92, 1.12, .03);
    chest(s, w - 86, F + 48, 1.22); begun(s, w - 174, F + 42, 13); coin(s, w - 198, F + 38, 9); coin(s, w - 15, F + 50, 8); lamps.push([w - 86, F - 28, '#ffd65c', 1.6]); return { lamps, taken: [[w - 176, w]] };
  },
  galley(s, w, h, o) {
    const F = f(h), x = w - 70; plank(s, w - 8, F + 44, w - 17, 22, 17); pinned(s, 236, 48, 110, 64, 'spoons'); chest(s, x - 2, 126, .84);
    // the coffee machine makes a good pirate, unless there is a cake on its head
    if (!o.looks?.some(k => k === 'birthday' || k === 'ark')) hat(s, 77, F - 146, .68, -.05); patch(s, 60, F - 137, 8, 45, F - 143, 109, F - 146, .8);
    // ship's biscuits, and what you need to eat one
    barrel(s, 34, F + 46, .98); biscuit(s, 34, F + 17, 10); s.shape(`M160 ${F - 147}L244 ${F - 147}L238 ${F - 153}L166 ${F - 153}Z`, WHITE, { ink: .7 }); for (const [a, b] of [[180, -163], [202, -163], [224, -163], [191, -181], [213, -181]]) biscuit(s, a, F + b, 11);
    s.at(262, F - 151, 1, -1.12, 1, () => { s.tube('M-4 0L40 0', 5, '#c98b52', { ink: .6 }); s.shape('M34 -13L46 -13L48 -9L48 13L34 13Z', FOIL, { ink: .75 }); }); return {};
  },
  garden(s, w, h) {
    const m = w * .5, X = m - 100; flying(s, X, 40, 118, 74, { flip: -1 }); s.tube(`M${X} ${h - 14}L${X} 36`, 6, '#a9693c', { ink: .7 }); s.shape(circle(X, 33, 6), GOLD, { ink: .6 }); boat(s, m - 342, h - 12, 1.12); s.mark(`M${m - 444} ${h - 10}q14 5 28 0M${m - 268} ${h - 10}q14 5 28 0`, WHITE, .7);
    // a plank for the brave
    s.line(`M${m - 146} ${h - 10}l22 -26M${m - 124} ${h - 10}l-22 -26`, 1.5, '#7a4a2a'); plank(s, m - 118, h - 40, m - 236, h - 43, 12); s.shape(box(m - 169, h - 72, 5, 32, 1), '#8a5a3a', { ink: .5 }); notice(s, m - 166, h - 86, 78, ['20 CM', 'VERY DEEP'], .03, 7);
    hat(s, m, h - 164, 1.25, .04); gull(s, m + 193, 86, .58); gull(s, m + 271, 74, .7, -1, true); gull(s, m + 456, 100, .7, -1);
    // the X, and what was under it
    s.line([...Array(6)].map((_, i) => `M${m - 90 + i * 18} ${h - 17 + Math.sin(i * 1.3) * 4}l9 ${Math.cos(i * 1.3) * 2}`).join(''), 1, '#c9464a'); s.line(`M${m + 20} ${h - 27}l31 18M${m + 50} ${h - 28}l-28 19`, 2.4, RED);
    s.shape(`M${m + 62} ${h - 5}C${m + 70} ${h - 20} ${m + 84} ${h - 26} ${m + 100} ${h - 22}L${m + 184} ${h - 20}C${m + 204} ${h - 34} ${m + 236} ${h - 30} ${m + 250} ${h - 5}Z`, '#8a5a3a', { ink: .8 }); chest(s, m + 126, h - 10, .95);
    s.tube(`M${m + 218} ${h - 30}L${m + 232} ${h - 100}`, 5, '#c98b52', { ink: .7 }); s.tube(`M${m + 222} ${h - 103}L${m + 242} ${h - 99}`, 5, '#c98b52', { ink: .7 }); s.shape(`M${m + 211} ${h - 41}L${m + 227} ${h - 38}L${m + 224} ${h - 23}Q${m + 215} ${h - 13} ${m + 209} ${h - 25}Z`, FOIL, { ink: .75 }); return { taken: [[m - 430, m - 290], [m + 90, m + 170]] };
  },
  bridge(s, w, h) {
    const F = f(h), x = 284; hat(s, w * .4, F - 96, .95, -.04); s.shape(`M${x - 13} ${F - 40}L${x + 13} ${F - 40}L${x + 22} ${F + 36}L${x - 22} ${F + 36}Z`, '#a9693c', { ink: .9 }); wheel(s, x, F - 58, 38);
    s.shape(`M${w - 74} ${F - 98}L${w - 52} ${F - 98}L${w - 59} ${F - 122}L${w - 67} ${F - 122}Z`, DARK, { ink: .75 }); s.at(w - 63, F - 126, 1, -.42, 1, () => { s.shape(box(-60, -7, 34, 14, 3), '#efc468', { ink: .8 }); s.shape(box(-30, -10, 36, 20, 3), BRASS, { ink: .85 }); s.shape(box(2, -13, 44, 26, 4), '#a9693c', { ink: .9 }); s.shape(box(42, -16, 11, 32, 4), '#efc468', { ink: .85 }); s.mark('M8 -6l28 0M-24 -4l22 0', '#ffe9b0', .9); }); return {};
  },
  library(s, w, h) { const F = f(h), mid = h * .47; pinned(s, 30, mid + 22, 132, 88, 'pencils'); hat(s, 236, F - 99, .72, .05); return {}; },
  // A patch for everybody, washed and hung up to dry. The robot has his already.
  workshop(s, w, h) {
    const y = f(h) - 88, x = w - 118; s.line('M218 146Q300 166 382 146', .5, '#8a5a33'); for (const [i, c] of [BLACK, RED, '#3f7fd0', '#3c8f63', '#7a5cc0'].entries()) { const X = 236 + i * 32, Y = 163 + [0, 4, 6, 4, 0][i]; s.line(`M${X - 9} ${Y - 9}L${X - 5} ${Y - 14}M${X + 9} ${Y - 9}L${X + 5} ${Y - 14}`, .6); s.shape(`M${X - 11} ${Y - 9}Q${X} ${Y - 13} ${X + 11} ${Y - 9}Q${X + 12} ${Y + 8} ${X} ${Y + 13}Q${X - 12} ${Y + 8} ${X - 11} ${Y - 9}Z`, c, { ink: .7 }); if (i) s.flat(i % 2 ? star(X, Y, 6) : circle(X, Y, 4), i % 2 ? GOLD : WHITE); }
    hat(s, x, y - 33, .6, .05); patch(s, x - 7, y - 21, 7, x - 21, y - 27, x + 21, y - 27, .7); hat(s, 190, y - 3, .72, 0, '#f4efe2'); s.shape(box(236, y - 27, 27, 26, 3), FOIL, { ink: .75 }); s.shape(`M238 ${y - 27}q12 -7 23 0l0 9q-3 7 -6 0q-5 5 -8 -1q-5 5 -9 0Z`, BLACK, { ink: .6 }); s.pen([[249, y - 28], [237, y - 55]], 1.2, .9, '#c98b52'); s.shape(circle(218, 146, 3.2) + circle(382, 146, 3.2), GOLD, { ink: .45 }); return {};
  },
  radio(s, w, h) { const F = f(h); hat(s, 46, F - 92, .66, -.05); patch(s, 46, F - 66, 14, 18, F - 78, 74, F - 80, .8); return {}; },
  // As the old maps say, where nobody had been yet. It hangs high up, so that nobody stands in front of the dragon.
  reactor(s) { s.at(89, 79, 1, -.04, 1, () => { s.shape('M-37 -44L-12 -47L10 -43L37 -46L35 -12L38 14L36 45L8 42L-14 46L-38 43L-35 10L-38 -16Z', OLD, { ink: .85 }); write(s, 'HERE BE', 0, -30, 9, NIGHT, .55); write(s, 'DRAGONS', 0, -13, 9, RED, .6); s.tube('M-30 34C-30 14 -16 14 -16 34M-9 34C-9 10 6 10 6 34M12 34C9 20 10 10 20 6', 6, '#5cb886', { ink: .6, cap: 'butt' }); s.shape('M14 6C14 -6 32 -6 33 4Q33 11 24 11Q15 12 14 6Z', '#5cb886', { ink: .6 }); s.line('M21 2l.1 0', 1); s.line('M25 8q4 1 6 -2M17 -3l-3 -5M22 -4l0 -5', .45); s.line('M-32 36q4 -4 8 0t8 0t8 0t8 0t8 0t8 0t8 0', .5, '#5a9fc0'); }); return {}; },
  // The flag flies from the mast of the radio tower, and the nose has one eye less.
  hull(s, P) {
    const w = P.width; flying(s, -338, -622, 312, 196, { flip: -1, ink: 1.5 }); s.tube('M-338 -404L-338 -626', 10, '#c98b52', { ink: 1 }); s.shape(circle(-338, -630, 13), GOLD, { ink: 1 }); patch(s, w + 376, 200, 54, w + 214, 14, w + 566, 330, 2.6); return {};
  },
};
