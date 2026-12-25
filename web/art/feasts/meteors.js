// Nights with shooting stars. Everything that is warm has been carried under the dome:
// blankets, cushions, cocoa and the big telescope, with red paper round the lanterns so that
// eyes stay used to the dark. One of the stars landed on board. He is doing well.

import { INK, WHITE, box, circle, mix, petals, star, twinkle, write } from '../sketch.js';
import { FLOOR } from '../parts.js';

const NIGHT = '#28396b', GOLD = '#ffd65c', PALE = '#fff3c0', BRASS = '#d9a441', DARK = '#6b4a35', FOIL = '#ced8e6', RED = ['#c9464a', '#7d2438', '#ffd9a0'], SEA = ['#4f8fb0', '#28446e', '#fff0c8'], MOSS = ['#6a9a6c', '#345a48', '#ffe9b0'], f = h => h - FLOOR;

// ---- what flies ----------------------------------------------------------------------------
// They all come from the upper right, as they do in the sky of the page. `l` is the tail.
function shooting(s, x, y, l, r, a = -.62) { const X = Math.cos(a), Y = Math.sin(a); s.pen([[x, y], [x + X * l * .5, y + Y * l * .5], [x + X * l, y + Y * l]], r / 6, .15, '#bcd0ff'); s.pen([[x, y], [x + X * l * .3, y + Y * l * .3], [x + X * l * .62, y + Y * l * .62]], r / 9, .15, '#fffdf0'); s.shape(twinkle(x, y, r * 1.25), PALE, { ink: 0 }); s.shape(twinkle(x, y, r * .7), WHITE, { ink: 0 }); return [x, y, '#fff0b8', r / 9]; }
const SIGNS = {
  cassiopeia: [[0, 4], [15, 20], [31, 5], [47, 22], [62, 0]], dipper: [[0, 0], [19, -5], [35, 4], [52, 10], [56, 30], [84, 32], [87, 10], [52, 10]], perseus: [[0, 0], [12, 16], [22, 32], [21, 52], [8, 68], [21, 52], [22, 32], [44, 38], [60, 54]],
};
// A picture of stars: lines between them, and a light at every corner.
function sign(s, kind, x, y, k, c, dot = GOLD, r = 5, ink = .5) { const p = SIGNS[kind].map(([a, b]) => [x + a * k, y + b * k]); s.line(p.map(([a, b], i) => `${i ? 'L' : 'M'}${a} ${b}`).join(''), ink, c); p.forEach(([a, b], i) => s.shape(twinkle(a, b, r * (i % 2 ? .85 : 1.15)), dot, { ink: 0 })); return p.map(([a, b]) => [a, b, PALE, r / 9]); }

// ---- what is warm ----------------------------------------------------------------------------
// Checked wool. `d` is the outline and [x, y, w, h] the box around it; a blanket on the ground leans.
function wool(s, d, [x, y, w, h], [c, a, b], { step = 26, lean = 0, ink = .8 } = {}) {
  let wide = '', thin = ''; for (let q = x - Math.abs(lean) - step; q < x + w + Math.abs(lean); q += step) { wide += `M${q} ${y}h${step * .44}l${-lean} ${h}h${-step * .44}Z`; thin += `M${q + step * .7} ${y}h${step * .1}l${-lean} ${h}h${-step * .1}Z`; }
  const row = lean ? step * .55 : step; for (let q = y - row * .3; q < y + h; q += row) { wide += `M${x} ${q}h${w}v${row * .44}h${-w}Z`; thin += `M${x} ${q + row * .7}h${w}v${row * .1}h${-w}Z`; }
  s.shape(d, c, { ink: 0 }); s.clip(d, () => { s.flat(wide, a + '66'); s.flat(thin, b + 'cc'); }); s.shape(d, null, { ink, cover: false });
}
const fringe = (s, x0, y0, x1, y1, l, c, n = Math.round(Math.hypot(x1 - x0, y1 - y0) / 6)) => { let d = ''; for (let i = 0; i <= n; i++) d += `M${x0 + (x1 - x0) * i / n} ${y0 + (y1 - y0) * i / n}l${i % 2 ? 1 : -1} ${l}`; s.line(d, .55, c); };
function cushion(s, x, y, w, h, c, turn = 0, mark = GOLD) { s.at(x, y, 1, turn, 1, () => { const a = w / 2, b = h / 2; s.shape(`M${-a} ${-b}Q0 ${-b * 1.35} ${a} ${-b}Q${a * 1.12} 0 ${a} ${b}Q0 ${b * 1.3} ${-a} ${b}Q${-a * 1.12} 0 ${-a} ${-b}Z`, c, { ink: .85 }); s.line(`M${-a + 4} ${b * .62}Q0 ${b * .95} ${a - 4} ${b * .62}`, .3, mix(c, '#20183a', .4)); if (mark) s.flat(star(0, -b * .12, b * .62), mark); }); }
// Folded and carried in a pile.
function pile(s, x, y, w, kinds, step = 17) { kinds.forEach((c, i) => { const Y = y - i * step, X = x + (i % 2 ? 3 : -2); wool(s, box(X - w / 2, Y - step, w, step, 7), [X - w / 2, Y - step, w, step], c, { step: 17 }); s.line(`M${X - w / 2 + 5} ${Y - step * .48}L${X + w / 2 - 8} ${Y - step * .48}`, .3, c[1]); }); return y - kinds.length * step; }
function thermos(s, x, y, k, c) { s.at(x, y, k, 0, 1, () => { s.line('M12 -38C27 -36 26 -14 12 -12', 1.1); s.shape(box(-12, -46, 24, 46, 5), c, { ink: .85 }); s.flat(box(5, -44, 6, 42, 3), mix(c, '#20183a', .22)); s.flat(box(-12, -33, 24, 5, 0), PALE); s.shape(box(-9, -52, 18, 7, 2), FOIL, { ink: .6 }); s.shape(box(-11, -68, 22, 17, 5), FOIL, { ink: .8 }); s.mark('M-6 -63l0 8M-7 -24l0 14', WHITE, .8); s.shape(star(0, -17, 7), GOLD, { ink: .3 }); }); }
function cocoa(s, x, y, k, c = '#5aa6e8', steam = WHITE) { s.at(x, y, k, 0, 1, () => { s.line('M13 -19C25 -20 24 -4 11 -5', 1.1); s.shape('M-14 -24L14 -24L11 -2Q0 3 -11 -2Z', c, { ink: .85 }); s.shape('M-14 -24C-14 -30 14 -30 14 -24C14 -18 -14 -18 -14 -24Z', '#6f3f28', { ink: .7 }); s.shape(box(-8, -31, 8, 7, 2.5) + box(1, -29, 8, 7, 2.5), WHITE, { ink: .4 }); if (steam) s.mark('M-5 -38c6 -8 -6 -13 0 -21M6 -37c6 -8 -6 -13 0 -21', steam, .8); }); }
function pot(s, x, y, k, c) { s.at(x, y, k, 0, 1, () => { s.shape('M22 -30C36 -36 34 -50 44 -52L47 -46C40 -42 42 -24 24 -16Z', c, { ink: .8 }); s.line('M-24 -36C-44 -40 -42 -10 -23 -12', 1.5); s.shape('M-22 -44C-32 -20 -28 0 -18 0L18 0C28 0 32 -20 22 -44Z', c); s.flat('M8 -44L22 -44C32 -20 28 0 18 0L8 0C18 -14 16 -30 8 -44Z', mix(c, '#20183a', .2)); s.shape('M-24 -44C-20 -56 20 -56 24 -44Q0 -38 -24 -44Z', mix(c, '#ffffff', .2), { ink: .8 }); s.shape(circle(0, -56, 4.5), GOLD, { ink: .6 }); s.mark('M-15 -32C-20 -22 -19 -12 -15 -7', WHITE, 1); s.shape(star(0, -20, 9), GOLD, { ink: .4 }); s.mark('M50 -58c7 -8 -5 -13 2 -22', WHITE, .9); }); }
// A storm lantern turned low, with red paper inside the glass.
function low(s, x, y, k, hang = 0) {
  s.at(x, y, k, 0, 1, () => { if (hang) s.line(`M0 -62l0 ${-hang}`, .5); s.line('M-13 -9C-30 -38 -16 -62 0 -62C16 -62 30 -38 13 -9', .6); s.shape('M-12 -8C-18 -20 -16 -34 -9 -40L9 -40C16 -34 18 -20 12 -8Z', '#ef6a52', { ink: .75 }); s.flat('M0 -34C9 -24 8 -10 0 -9C-8 -10 -9 -24 0 -34Z', '#ff9c6c'); s.flat('M0 -27C5 -20 4 -12 0 -11C-4 -12 -5 -20 0 -27Z', '#ffe9a0'); s.shape(box(-15, -9, 30, 9, 3), DARK, { ink: .75 }); s.shape('M-11 -39L11 -39L6 -48L-6 -48Z', DARK, { ink: .75 }); s.line('M-15 -24L15 -24', .4, '#8a2f2c'); });
  return [x, y - 20 * k, 46 * k, '255,130,90'];
}
function scope(s, x, y, k, flip = 1) {
  s.at(x, y, k, 0, flip, () => {
    for (const d of ['M4 -120L8 -6', 'M0 -120L-46 0', 'M8 -120L52 0']) s.tube(d, 7, '#a9693c', { ink: .7 }); s.line('M-24 -57L30 -57', .6); s.shape(box(-9, -132, 26, 18, 4), DARK, { ink: .8 });
    s.at(4, -138, 1, -.6, 1, () => { s.shape(box(-66, -8, 26, 16, 3), INK, { ink: .6 }); s.shape(box(-44, -13, 52, 26, 5), '#efc468'); s.shape(box(4, -18, 78, 36, 5), BRASS); s.flat('M-42 4h48v8h-48ZM6 7h74v10h-74Z', '#b07a2a'); s.shape(box(78, -23, 20, 46, 5), '#efc468'); s.shape('M98 -21C105 -16 105 16 98 21Z', '#bfe3ff', { ink: .7 }); s.line('M22 -18l0 36M62 -18l0 36', .45, '#8a5a22'); s.shape(box(-14, -33, 46, 10, 4), DARK, { ink: .7 }); s.line('M-4 -23l0 5M22 -23l0 5', .8); s.mark('M10 -11l46 0M-38 -7l30 0', PALE, 1); });
  });
}
const cookie = (s, x, y, r, c, turn = 0) => { s.at(x, y, 1, turn, 1, () => { s.shape(petals(0, 0, r, r * .55, 5, .14, 1.14), '#dfa25a', { ink: .6 }); s.flat(petals(0, 0, r * .7, r * .38, 5, .14, 1.14), c); }); };

// Between two trees and over the pond. The best place of the night is taken: the duck was here first. Drawn with its head on the left and then turned round, all but the letters.
function hammock(s, x, y) {
  write(s, 'Z', x - 4, y - 40, 9, WHITE, .8); write(s, 'Z', x - 19, y - 55, 13, WHITE, .9);
  s.at(x, y, 1, 0, -1, () => {
    s.line([[-97, -34, -1], [98, -30, 1]].map(([X, Y, side]) => [[86, -6], [72, 8], [56, 19]].map(([a, b]) => `M${X} ${Y}L${a * side} ${b}`).join('')).join(''), .5, '#8a5a3a');
    cushion(s, -56, -8, 52, 30, WHITE, .3, null); s.shape('M-48 -8C-58 -38 -20 -40 -22 -14L-16 8L-44 8Z', GOLD, { ink: .8 }); s.shape('M-24 -24Q-6 -28 -4 -19Q-12 -12 -23 -14Z', '#ee7c33', { ink: .6 }); s.line('M-36 -20q4 4 8 0', .6);
    s.shape('M-55 -19Q-40 -34 -20 -30C-22 -58 -72 -66 -78 -30Q-72 -26 -68 -32Q-64 -44 -58 -38Z', '#5aa6e8', { ink: .8 }); s.mark('M-47 -28q3 -12 -2 -22M-34 -33q2 -9 -4 -18', '#d3ecfa', 1); s.shape(circle(-74, -24, 6.5), WHITE, { ink: .6 });
    wool(s, 'M-36 10C-26 -18 26 -20 54 4L52 26L-36 26Z', [-38, -20, 94, 48], RED, { step: 20 }); const d = 'M-88 -9Q0 26 88 -7Q60 38 0 39Q-60 38 -88 -9Z'; s.shape(d, '#f7e7c4', { ink: .9 }); s.clip(d, () => { let k = ''; for (let i = -5; i < 6; i++) k += `M${i * 18 - 4} -10q${-i * 1.4} 34 ${-i * 3} 60h8q${i * 1.4} -30 ${i * 3} -60Z`; s.flat(k, '#ef8a6a'); }); s.shape(d, null, { ink: .9, cover: false });
  });
}
// The one that came in: five round points, a plaster, a blanket and something hot.
function fallen(s, x, y, k) {
  s.at(x, y, k, 0, 1, () => {
    s.save().move(0, 0, 1, -1.571 - .12); s.shape(petals(0, 0, 50, 27, 5, .15, 1.13), GOLD); s.flat(petals(0, 0, 38, 21, 5, .15, 1.13), '#ffe58a'); s.restore();
    s.line('M-12 -9l.1 0M10 -11l.1 0', 1.6); s.line('M-7 0Q0 7 7 -2', .7); s.mark('M-21 -2l-5 4M-17 1l-5 4M18 -5l5 3M22 -8l5 3', '#ff8f7a', .8);
    for (const a of [.55, -1.02]) s.at(-9, -36, 1, a, 1, () => { s.shape(box(-10, -3.6, 20, 7.2, 3.4), '#f6cfa8', { ink: .45 }); }); s.line('M-11 -36l.1 0M-8 -38l.1 0M-8 -34l.1 0', .4, '#b07a5a');
    wool(s, 'M-49 12C-34 4 -20 14 -6 20C8 16 24 4 47 8C58 28 58 46 50 58Q0 72 -50 58C-60 44 -60 28 -49 12Z', [-62, 0, 124, 72], RED, { step: 24 }); s.line('M-6 20Q-2 40 -8 63', .5);
    cocoa(s, 22, 42, .92, '#5aa6e8', null); s.shape(petals(5, 32, 8, 6, 5, .3, 1.1) + petals(40, 32, 8, 6, 5, .3, 1.1), GOLD, { ink: .6 });
  });
}
// A chart that turns, with a pin at the place they come from.
function chart(s, x, y, r) {
  s.shape(circle(x, y, r + 9), BRASS); s.shape(circle(x, y, r), NIGHT, { ink: .8 }); let d = ''; for (let i = 0; i < 24; i++) { const a = i / 24 * 6.283, q = i % 2 ? 4 : 7; d += `M${x + Math.cos(a) * (r + 8)} ${y + Math.sin(a) * (r + 8)}L${x + Math.cos(a) * (r + 8 - q)} ${y + Math.sin(a) * (r + 8 - q)}`; } s.line(d, .35, DARK);
  s.clip(circle(x, y, r - 1), () => { s.flat(`M${x - r} ${y + r * .3}Q${x} ${y - r * .1} ${x + r} ${y - r * .9}L${x + r} ${y - r * .3}Q${x} ${y + r * .3} ${x - r} ${y + r * .9}Z`, '#41568f'); s.line(circle(x, y, r * .62), .3, '#6f86c4'); s.line(`M${x - r} ${y}h${r * 2}M${x} ${y - r}v${r * 2}`, .22, '#6f86c4'); }); const k = r / 66;
  sign(s, 'dipper', x - 50 * k, y + 28 * k, .72 * k, WHITE, GOLD, 5.5); sign(s, 'cassiopeia', x - 40 * k, y - 44 * k, .7 * k, WHITE, GOLD, 5.5); sign(s, 'perseus', x + 12 * k, y - 28 * k, .62 * k, WHITE, GOLD, 5.5);
  s.line(`M${x + 34 * k} ${y - 30 * k}l12 -16`, .6); s.shape(circle(x + 47 * k, y - 48 * k, 6), '#e2584f', { ink: .6 });
}

export const meteors = {
  lounge(s, w, h) {
    // the lamps are off; the visitor gives light enough
    const F = f(h), x = w - 86, lamps = [], dusk = s.fill.createRadialGradient(x, F - 60, 60, x, F - 60, 520); dusk.addColorStop(0, '#46389000'); dusk.addColorStop(1, '#46389062'); s.flat(box(0, 0, w, h, 10), dusk);
    s.clip(`M${w * .19} ${F - 118}C${w * .19} -58 ${w * .81} -58 ${w * .81} ${F - 118}Z`, () => { for (const [x, y, l, r] of [[.33, 104, 210, 16], [.47, 62, 170, 14], [.503, 164, 84, 11], [.4, 176, 116, 10], [.7, 172, 120, 11]]) lamps.push(shooting(s, w * x, y, l, r)); });
    chart(s, 98, 104, 60); pot(s, 226, F - 124, .82, '#c9464a'); cocoa(s, 822, F - 124, .95, '#7cc7a4');
    wool(s, `M286 ${F - 96}Q340 ${F - 103} 398 ${F - 96}L402 ${F - 44}Q340 ${F - 37} 282 ${F - 46}Z`, [280, F - 104, 124, 70], SEA); fringe(s, 283, F - 44, 401, F - 42, 9, SEA[1]); cushion(s, 692, F - 58, 62, 46, '#c9b0ec', .1); cushion(s, 262, F + 34, 78, 34, '#7cc7a4', -.04);
    // a heap of cushions for somebody who has come a long way
    cushion(s, x, F + 38, 150, 40, '#5b77c9', .01, null); cushion(s, x + 4, F + 6, 132, 38, '#c9b0ec', -.03, null); fallen(s, x, F - 58, 1.12); lamps.push([x, F - 72, '#ffd65c', 3.4]);
    s.at(x, 112, 1, .03, 1, () => { s.shape(box(-62, -40, 124, 80, 2), '#fffaf0', { ink: .8 }); write(s, 'WISHES?', 0, -20, 12, '#c9464a', .9); write(s, 'AFTER THE', 0, 3, 9, NIGHT, .75); write(s, 'COCOA', 0, 23, 9, NIGHT, .75); s.shape('M-17 -45L17 -45l-2 4l2 4l-2 4L-17 -33l2 -4l-2 -4Z', '#f3e6bd', { ink: .35, inkColor: '#b89a62' }); });
    return { lamps, taken: [[w - 170, w]] };
  },
  galley(s, w, h, o) {
    const F = f(h), x = w - 70; s.clip(circle(116, 82, 43), () => { shooting(s, 84, 98, 90, 9); shooting(s, 122, 118, 60, 7); });
    // hoods of blue paper for the lamps, with stars cut out
    for (const X of [120, 230, 340]) { s.shape(`M${X - 25} 45L${X - 12} 15L${X + 12} 15L${X + 25} 45Q${X} 51 ${X - 25} 45Z`, '#3d4f94', { ink: .75 }); for (const [a, b, r] of [[-9, 34, 5], [6, 25, 4], [12, 39, 4.5]]) s.flat(star(X + a, b, r), GOLD); }
    if (!o.looks?.some(k => k === 'birthday' || k === 'ark')) pot(s, 78, F - 150, .86, '#5aa6e8'); thermos(s, 124, F - 90, .82, '#c9464a'); thermos(s, 295, F - 90, .82, '#7cc7a4');
    // stars from the oven, and one that is in more of a hurry than the others
    s.shape(`M158 ${F - 147}L268 ${F - 147}L262 ${F - 154}L164 ${F - 154}Z`, FOIL, { ink: .7 }); for (const [a, b, r, c] of [[176, -164, 11, '#ffd3cb'], [198, -163, 12, WHITE], [251, -165, 12, '#bfe3ff']]) cookie(s, a, F + b, r, c, a); s.shape(`M218 ${F - 172}Q240 ${F - 192} 276 ${F - 195}Q260 ${F - 172} 230 ${F - 156}Z`, '#dfa25a', { ink: .6 }); s.line(`M230 ${F - 173}Q246 ${F - 185} 264 ${F - 190}`, .8, '#ffd3cb'); s.line(`M233 ${F - 166}Q248 ${F - 175} 258 ${F - 183}`, .8, '#8fc4ff'); cookie(s, 222, F - 164, 14, GOLD, .3);
    const y = pile(s, x, 126, 92, [RED, SEA, MOSS], 19); cushion(s, x + 2, y - 16, 74, 32, '#c9b0ec', -.05); return {};
  },
  garden(s, w, h, o) {
    const m = w * .5, lamps = [], flames = [], pen = o.night ? '#e6ecff' : '#3a55a8', dot = o.night ? GOLD : '#f0a02a';
    // somebody has written on the glass where to look
    lamps.push(...sign(s, 'cassiopeia', m - 428, 82, 1.25, pen, dot, 8, .7), ...sign(s, 'perseus', m - 214, 40, 1.05, pen, dot, 8, .7), ...sign(s, 'dipper', m + 155, 54, 1.2, pen, dot, 8, .7));
    hammock(s, m - 288, h - 66); wool(s, `M${m - 96} ${h - 36}L${m + 44} ${h - 38}L${m + 60} ${h - 8}L${m - 118} ${h - 7}Z`, [m - 122, h - 40, 186, 36], RED, { step: 30, lean: 14 }); wool(s, `M${m + 98} ${h - 36}L${m + 236} ${h - 36}L${m + 250} ${h - 8}L${m + 76} ${h - 7}Z`, [m + 72, h - 40, 182, 36], SEA, { step: 30, lean: 14 });
    cushion(s, m - 76, h - 46, 62, 32, GOLD, -.08, WHITE); cushion(s, m - 28, h - 41, 56, 28, '#7cc7a4', .06); cushion(s, m + 122, h - 44, 64, 32, '#c9b0ec', .06); thermos(s, m + 166, h - 16, .82, '#c9464a'); cocoa(s, m + 188, h - 18, .84, '#5aa6e8'); cocoa(s, m + 18, h - 18, .9, '#ffb8c8');
    // the big glass looks at Perseus, because that is where they come from in August; somebody may stand at it, but nobody in front of the duck
    scope(s, m - 170, h - 8, 1, -1); flames.push(low(s, m - 166, h - 6, .8), low(s, m + 74, h - 9, .85), low(s, m + 262, h - 8, .95)); return { lamps: o.night ? lamps : [], flames, taken: [[m - 330, m - 200]] };
  },
  bridge(s, w, h) { const F = f(h); shooting(s, w * .16, 156, 120, 14); shooting(s, w * .47, 118, 100, 12); shooting(s, w * .8, 176, 90, 11); wool(s, `M${w * .4 - 45} ${F - 88}Q${w * .4} ${F - 104} ${w * .4 + 45} ${F - 88}L${w * .4 + 40} ${F - 40}Q${w * .4} ${F - 32} ${w * .4 - 40} ${F - 40}Z`, [w * .4 - 48, F - 104, 96, 74], SEA); fringe(s, w * .4 - 38, F - 38, w * .4 + 38, F - 38, 9, SEA[1]); thermos(s, w * .62, F - 94, .8, '#c9464a'); return {}; },
  library(s, w, h) { const F = f(h); s.clip(circle(w / 2, 118, 69), () => { shooting(s, w / 2 - 36, 126, 130, 13); shooting(s, w / 2 - 28, 168, 44, 9); shooting(s, w / 2 - 14, 80, 60, 10); }); wool(s, `M198 ${F - 92}Q236 ${F - 112} 274 ${F - 92}L272 ${F - 44}Q236 ${F - 36} 200 ${F - 44}Z`, [194, F - 112, 84, 78], RED); fringe(s, 201, F - 42, 271, F - 42, 8, RED[1]); return {}; },
  // The star on her nose is having the time of his life.
  hull(s, P) {
    const w = P.width, x = w + 236, y = 142; for (const [a, l, c, q] of [[-.86, 430, '#ff9d5c', -26], [-.4, 430, '#8fc4ff', 28], [-.63, 520, GOLD, 0]]) s.shape(`M${x + Math.sin(a) * 30} ${y - Math.cos(a) * 30}Q${x + Math.cos(a) * l * .5 + q} ${y + Math.sin(a) * l * .5 - 22} ${x + Math.cos(a) * l} ${y + Math.sin(a) * l}Q${x + Math.cos(a) * l * .5 + q} ${y + Math.sin(a) * l * .5 + 22} ${x - Math.sin(a) * 30} ${y + Math.cos(a) * 30}Z`, c, { ink: 1.2 });
    s.shape(star(x, y, 78, .5), GOLD, { ink: 1.4 }); s.line(`M${x - 14} ${y - 4}l.1 0M${x + 14} ${y - 4}l.1 0`, 3); s.line(`M${x - 14} ${y + 14}q14 14 28 0`, 1.2); return { lamps: [[x, y, GOLD, 7]] };
  },
};
