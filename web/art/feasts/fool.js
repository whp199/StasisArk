// April Fools' Day. Nothing here hurts anybody. There are paper fish on the furniture and one on the
// back of the ship, and several things are wearing glasses with a nose and hope that nobody knows them.

import { INK, WHITE, box, circle, mix, write } from '../sketch.js';
import { FLOOR, prop } from '../parts.js';
import { dot, oval, spots } from './easter.js';
import { crowns, glass } from './hearts.js';

const RED = '#e2584f', YELLOW = '#ffd65c', BLUE = '#5aa6e8', HAIR = '#43323a', PAPER = '#fffdf0';
const f = h => h - FLOOR;

// ---- the two old tricks ----------------------------------------------------------------------------
// Glasses, nose and moustache in one piece. (x, y) is the middle between the glasses, 112 by 100 at k = 1.
function disguise(s, x, y, k = 1, { eyes = null, a = 0, pen = 1 } = {}) {
  const lw = s.lineWidth; s.lineWidth = lw * pen;
  s.at(x, y, k, a, 1, () => {
    if (eyes) { s.shape(circle(-24, 0, 19) + circle(24, 0, 19), WHITE, { ink: .5 }); dot(s, circle(-24 + eyes[0], eyes[1], 7) + circle(24 + eyes[0], eyes[1], 7)); dot(s, circle(-26.500 + eyes[0], eyes[1] - 2.500, 2) + circle(21.500 + eyes[0], eyes[1] - 2.500, 2), WHITE); } else s.flat(circle(-24, 0, 19) + circle(24, 0, 19), '#ffffff66');
    s.line(circle(-24, 0, 19) + circle(24, 0, 19) + 'M-6 -3Q0 -9 6 -3', 1.900); s.shape('M-51 -21C-43 -39 -20 -42 -6 -28C-8 -23 -12 -21 -17 -23C-28 -29 -39 -27 -51 -21ZM51 -21C43 -39 20 -42 6 -28C8 -23 12 -21 17 -23C28 -29 39 -27 51 -21Z', HAIR, { ink: .6 });
    s.shape('M0 31C-9 24 -25 25 -36 35C-43 42 -51 42 -56 35C-57 51 -42 60 -27 56C-15 53 -6 48 0 42C6 48 15 53 27 56C42 60 57 51 56 35C51 42 43 42 36 35C25 25 9 24 0 31Z', HAIR, { ink: .8 }); s.mark('M-14 36Q-28 38 -38 47M14 36Q28 38 38 47M-10 43Q-20 48 -28 50M10 43Q20 48 28 50', '#8a6d77', .7);
    s.shape('M-6 -3C-8 9 -18 16 -15 27C-12 36 -5 34 0 34C5 34 12 36 15 27C18 16 8 9 6 -3Q0 -8 -6 -3Z', '#f7b094', { ink: .9 }); s.mark('M-4 9Q-10 16 -9 23', '#ffe1d2', 1.200);
  }); s.lineWidth = lw;
}
const FISH = ['#ff9080', '#7cc7f0', '#ffd65c', '#9ddf8e', '#f7a8d0', '#c9b0ec'], BODY = 'M-34 1C-26 -16 -2 -20 14 -5C20 -12 27 -16 34 -16C30 -6 30 6 35 16C27 16 20 12 14 6C-2 20 -24 18 -34 1Z';
// Cut out of paper, looking to the left. 70 long at k = 1. `tape` is where it sticks.
function fish(s, x, y, k, i = 0, a = 0, flip = 1, tape = [0, -18]) {
  s.at(x, y, k, a, flip, () => {
    const c = FISH[i % 6], d = mix(c, '#5a2a4a', .42); s.shape(BODY, c, { ink: .85 });
    if (i % 4 === 0) s.line('M-10 -9q6 4 0 9M-1 -8q6 4 0 9M-10 2q6 4 0 9M-1 3q6 4 0 9', .75, d); if (i % 4 === 1) s.line('M-10 -13Q-4 0 -10 14M-1 -11Q5 0 -1 12M8 -8Q11 0 8 9', 1.100, d); if (i % 4 === 2) dot(s, spots(2.600, [[-9, -6], [0, -4], [-6, 3], [3, 4], [-11, 9], [9, -1]]), d); if (i % 4 === 3) s.line('M-11 -5l5 6l5 -6l5 6l5 -6M-9 5l5 5l5 -5l5 4', .75, d);
    s.line('M23 -7L28 -10M23 1L30 1M23 8L28 11', .6, d); s.shape(circle(-21, -4, 4.800), WHITE, { ink: .5 }); dot(s, circle(-22, -4, 2.100)); s.line('M-31 4Q-26 9 -21 6', .7); if (tape) s.at(tape[0], tape[1], 1, -.35, 1, () => s.shape(box(-10, -6, 20, 12, 1), '#fff7d6', { ink: .45, inkColor: '#8d7d58' }));
  });
}
// A sign of paper: its middle at (x, y).
function sign(s, x, y, w, h, words, size, { a = 0, paper = PAPER, ink = INK, weight = .8 } = {}) { s.at(x, y, 1, a, 1, () => { s.shape(box(-w / 2, -h / 2, w, h, 3), paper, { ink: .75 }); words.forEach((t, i) => write(s, t, 0, (i - (words.length - 1) / 2) * size * 1.450, size, ink, weight)); }); }

// ---- things ---------------------------------------------------------------------------------------------
function cow(s, x, y, k) {
  s.at(x, y, k, 0, 1, () => {
    s.line('M25 -30Q34 -24 31 -12', .9); s.shape('M31 -14q-5 6 1 10q5 -4 -1 -10Z', '#6b4a3c', { ink: .4 }); s.shape(box(-17, -12, 8, 13, 2) + box(-6, -12, 8, 13, 2) + box(9, -12, 8, 13, 2) + box(19, -12, 7, 13, 2), WHITE, { ink: .65 }); s.shape('M-18 -35L18 -35Q28 -35 28 -24L28 -16Q28 -8 18 -8L-14 -8Q-24 -8 -24 -20Z', WHITE, { ink: .85 }); s.flat('M-4 -34L13 -34Q15 -22 5 -22Q-6 -23 -4 -34ZM18 -20Q26 -22 27 -14Q24 -9 17 -10Q12 -15 18 -20Z', '#7a5444');
    s.shape('M-36 -42C-44 -46 -46 -38 -38 -36ZM-18 -42C-10 -46 -8 -38 -16 -36Z', '#7a5444', { ink: .5 }); s.shape('M-33 -44Q-37 -49 -33 -53Q-29 -49 -30 -44ZM-21 -44Q-17 -49 -21 -53Q-25 -49 -24 -44Z', '#f2e2b8', { ink: .5 }); s.shape(oval(-27, -35, 11, 11), WHITE, { ink: .8 }); s.flat(oval(-22, -38, 5, 6), '#7a5444'); s.shape(oval(-27, -28, 10, 6.500), '#ffb9bd', { ink: .6 }); dot(s, circle(-31, -37, 1.600) + circle(-23, -37, 1.600) + circle(-30, -29, 1.200) + circle(-24, -29, 1.200));
  });
}
// It sits on the water at (0, 0) and squeaks.
function rubberDuck(s, x, y, k, wet = true) {
  s.at(x, y, k, 0, 1, () => {
    s.shape('M-34 -16C-40 -30 -26 -34 -16 -27C-9 -23 -3 -24 1 -29C-7 -43 1 -59 16 -59C31 -59 38 -45 31 -33C40 -28 40 -11 29 -4C18 2 -16 2 -26 -4C-31 -7 -33 -11 -34 -16Z', '#ffdc45', { ink: 1 }); s.flat('M-26 -7C-10 1 18 0 32 -9L29 -4C18 2 -16 2 -26 -4Z', '#f2b632'); s.shape('M-14 -17C-8 -27 10 -25 15 -19C12 -7 -6 -6 -14 -17Z', '#ffcb2e', { ink: .7 }); s.shape('M30 -48C37 -51 46 -47 47 -42C41 -37 33 -38 29 -41Z', '#ff8f3f', { ink: .75 }); dot(s, circle(20, -47, 3.600)); dot(s, circle(19, -48.500, 1.200), WHITE); s.mark('M6 -53Q10 -56 15 -56', WHITE, 1.200);
    if (wet) s.line('M-46 1Q-34 -4 -24 1M22 2Q34 -3 46 2', .7, WHITE);
  });
}

export const fool = {
  lounge(s, w, h) {
    const F = f(h), S = F - 124, X = w * .64;
    // on the string of lamps two of them would rather stand
    const on = t => { const k = t % 1; return [20 + t * (w - 40) / 4, 12 + 68 * k * (1 - k)]; }; for (const i of [2, 15]) { const t = (i + .5) / 19 * 4, [x, y] = on(t); s.shape(circle(x, y + 5, 8.500), '#ffe9c4', { ink: 0 }); s.line(`M${on(t - .05).join(' ')}Q${x} ${y + .4} ${on(t + .05).join(' ')}`, .45, '#3f5a3a'); s.shape(circle(x, y - 7, 6), ['#ffd65c', '#ff8f7a', '#8fd8ff', '#a7e6b0'][i % 4], { ink: .45 }); }
    // a shoal under them. One of them is not a fish
    for (const [j, y, i, d] of [[3, 80, 1, 1], [5, 63, 0, 1], [7, 86, 2, 1], [9, 67, 4, 1], [10, 98, 3, 1], [14, 72, 5, -1]]) { const [x, Y] = on(j / 19 * 4); s.line(`M${x} ${Y}L${x + 1} ${y - 14}`, .5); fish(s, x + (d < 0 ? 10 : 0), y, .88, i, (i % 3 - 1) * .07, d, null); }
    { const [x, Y] = on(16 / 19 * 4); s.line(`M${x} ${Y}L${x + 4} 50`, .5); rubberDuck(s, x - 4, 84, .64, false); }
    // the planet does not want to be recognised
    disguise(s, X, 90, .86);
    // a calendar with one day more
    s.at(96, 118, 1.250, -.03, 1, () => { s.shape(box(-26, -31, 58, 72, 3), '#e6dcc4', { ink: .6 }); s.shape(box(-29, -36, 58, 72, 3), WHITE, { ink: .8 }); s.shape('M-29 -16L-29 -33Q-29 -36 -26 -36L26 -36Q29 -36 29 -33L29 -16Z', RED, { ink: .7 }); write(s, 'MAR', 0, -25, 11, WHITE, .75); write(s, '32', 0, 7, 28, '#2a2733', 1.450); s.shape(circle(0, -37, 3.400), YELLOW, { ink: .5 }); for (let i = 0; i < 7; i++) s.flat(circle(-21 + i * 7, 29, 1.700), i > 4 ? RED : '#b9b2c4'); });
    // it hangs quite straight
    const x = w - 78, y = 130; s.line(`M${x - 34} ${y - 40}L${x} ${y - 62}L${x + 34} ${y - 40}`, .6); s.shape(circle(x, y - 63, 3), YELLOW, { ink: .5 }); s.shape(box(x - 56, y - 44, 112, 88, 4), '#d9a441', { ink: .9 }); const inner = box(-47, -35, 94, 70, 2);
    s.at(x, y, 1, Math.PI, 1, () => { s.shape(inner, '#a9defa', { ink: .5 }); s.clip(inner, () => { s.flat('M-47 12Q-10 2 47 10L47 36L-47 36Z', '#8fd27c'); s.flat('M-40 -19q-2 -8 6 -8q4 -8 12 -3q9 -2 8 6q3 5 -4 5Z', WHITE); s.shape(circle(32, -20, 9), YELLOW, { ink: .6 }); s.line('M32 -34L32 -32M45 -20L47 -20M19 -20L17 -20M22 -11L20 -9M42 -11L44 -9M22 -29L20 -31M42 -29L44 -31', .8, '#e0a02e'); cow(s, 2, 24, .92); s.line('M38 26L38 16M-40 28L-40 20', .7, '#3f8f4a'); s.shape(spots(3.400, [[38, 14], [-40, 18]]), '#ff9db0', { ink: .4 }); }); s.shape(inner, null, { ink: .55, cover: false }); });
    // more fish, wherever something turned its back
    fish(s, 246, F - 30, .62, 2, .1); fish(s, 470, F - 66, .74, 1, -.16); fish(s, 610, F - 60, .74, 5, .12, -1); fish(s, 64, F - 6, .62, 3, -.12, -1); fish(s, w - 144, F - 24, .8, 4, .1);
    // somebody lives in the snow globe now
    const g = [w - 146, F - 109.400]; s.shape(circle(g[0], g[1], 15.500), '#bfe6fb', { ink: 0 }); s.flat(`M${g[0] - 15} ${g[1] + 5}Q${g[0]} ${g[1] + 1} ${g[0] + 15} ${g[1] + 5}Q${g[0] + 10} ${g[1] + 15} ${g[0]} ${g[1] + 15.500}Q${g[0] - 10} ${g[1] + 15} ${g[0] - 15} ${g[1] + 5}Z`, '#ffe9b0'); s.at(g[0], g[1] - 2, .31, .08, 1, () => { s.shape(BODY, '#ff9a3c', { ink: .45 }); dot(s, circle(-19, -4, 3.400)); }); s.shape(circle(g[0] - 11, g[1] - 7, 1.500), WHITE, { ink: .25 });
    return {};
  },
  galley(s, w, h) {
    const F = f(h), P = circle(116, 82, 43);
    // an aquarium with a very good view
    s.clip(P, () => { s.flat('M70 66Q82 60 93 66T116 66T139 66T162 66L162 128L70 128Z', '#46b3e8a8'); s.line('M70 66Q82 60 93 66T116 66T139 66T162 66', .6, WHITE); for (const [x, y, d] of [[88, 122, 1], [97, 126, -1], [146, 124, 1]]) s.pen([[x, y], [x + 4 * d, y - 12], [x - 3 * d, y - 24], [x + 3 * d, y - 34]], 1.700, .5, '#4fb163'); s.shape('M70 118Q92 112 116 117T162 116L162 128L70 128Z', '#f0d28a', { ink: .5 }); s.at(108, 92, .52, .06, 1, () => { s.shape(BODY, '#ff9a3c', { ink: .9 }); dot(s, circle(-20, -4, 3.200)); s.line('M-31 4Q-26 9 -21 6M-8 -8q6 7 0 15M2 -7q6 6 0 13', .8); }); s.shape(spots(2.800, [[84, 84]]) + spots(1.900, [[80, 76], [86, 72]]), '#e6f7ff', { ink: .3 }); });
    // there is probably sugar in one of them
    for (const [x, y, t] of [[219, 90, 'Salt'], [251, 86, 'Salt'], [285, 91, 'Salt'], [320, 88, 'Salt'], [355, 90, 'Maybe']]) sign(s, x, y, t.length > 4 ? 33 : 28, 13, [t], t.length > 4 ? 6 : 6.600, { weight: .4 });
    s.at(298, 117, .9, Math.PI, 1, () => prop(s, 'mug', 0, 0, 1, '#ff9db0'));
    // sponge cake
    const x = 188, y = F - 146; s.shape(box(x - 41, y - 6, 82, 7, 3), WHITE, { ink: .65 }); s.shape(box(x - 36, y - 15, 72, 10, 3), '#5fb36a', { ink: .75 }); s.shape(box(x - 36, y - 38, 72, 24, 4), '#ffd84f', { ink: .85 }); s.flat([[-26, -22, 4, 3], [-12, -28, 3, 2.500], [0, -21, 5, 3.500], [14, -27, 3.500, 3], [26, -21, 4, 3], [-20, -32, 2.500, 2], [24, -31, 3, 2], [8, -32, 2.500, 2]].map(([a, b, c, d]) => oval(x + a, y + b, c, d)).join(''), '#d99f2b');
    s.shape(`M${x - 38} ${y - 37}Q${x - 32} ${y - 50} ${x - 20} ${y - 45}Q${x - 10} ${y - 54} ${x} ${y - 46}Q${x + 10} ${y - 54} ${x + 20} ${y - 45}Q${x + 32} ${y - 50} ${x + 38} ${y - 37}Q${x + 32} ${y - 29} ${x + 25} ${y - 35}Q${x + 16} ${y - 25} ${x + 7} ${y - 35}Q${x - 3} ${y - 27} ${x - 12} ${y - 35}Q${x - 26} ${y - 26} ${x - 38} ${y - 37}Z`, WHITE, { ink: .75 }); s.shape(circle(x, y - 53, 5.500), RED, { ink: .6 }); sign(s, 254, y - 16, 52, 31, ['Sponge', 'cake'], 7.600, { a: .05, weight: .5 });
    // a stranger in the corner
    disguise(s, 445, F - 150, .76, { eyes: [-3, 2] }); s.at(456, F - 194, 1, .05, 1, () => { s.shape('M-19 -2C-21 -42 21 -42 19 -2Z', '#4a4552', { ink: .9 }); s.shape('M-21 -11L21 -11L21 -3L-21 -3Z', RED, { ink: .5 }); s.shape('M-33 -6Q0 2 33 -6Q35 3 25 4L-25 4Q-35 3 -33 -6Z', '#4a4552', { ink: .85 }); });
    fish(s, 42, F - 40, .6, 1, -.1);
  },
  garden(s, w, h, o) {
    const m = w / 2, bench = w * .63, trees = crowns(w, h, o.season), over = trees.reduce((a, t, i) => Math.abs(t[0] - bench - 120) < Math.abs(trees[a][0] - bench - 120) ? i : a, 0);
    s.flat(oval(m + 31, h - 118, 9, 7.500), BLUE);
    // the bench has been dry for years
    s.at(bench + 64, h - 47, 1, -.03, 1, () => { s.shape(box(-46, -14, 92, 28, 2), PAPER, { ink: .85 }); write(s, 'Wet paint', 0, 0, 9.200, RED, .75); }); s.at(bench + 158, h - 7, 1.150, 0, 1, () => { s.line('M-14 -26C-12 -44 12 -44 14 -26', .55, '#6b7186'); s.shape(box(-15, -27, 30, 27, 3), '#c3cbd8', { ink: .85 }); s.shape(box(-15, -20, 30, 12, 1), RED, { ink: .5 }); s.shape(box(-17, -31, 34, 6, 2), '#9aa3b5', { ink: .75 }); s.at(0, -33, 1, -.08, 1, () => { s.shape(box(-2, -4, 24, 5, 2), '#c08a4a', { ink: .6 }); s.shape(box(-9, -5, 8, 7, 1), '#8f9bb5', { ink: .5 }); s.shape(box(-19, -5, 11, 7, 1), '#f2e2b8', { ink: .6 }); }); });
    // and the pond is a pond
    const post = w * .28 - 33; rubberDuck(s, w * .35 - 19, h - 13, 1.900); s.pen([[post, h - 4], [post, h - 62]], 2, 2, '#8a5a3a'); sign(s, post, h - 82, 88, 46, ['Careful', 'wet'], 11, { a: .04, weight: .8 });
    const [X, Y, K] = trees[over]; disguise(s, X, Y - .68 * K, K / 66, { eyes: [3, 2] });
    // fish on long strings, tied to the trees, in a good wind
    const first = trees.findIndex(t => t[0] > m); for (const [n, dx, i, k, a, b] of [[first, -143, 0, 1.550, -43, 1.05], [first - 3, 58, 1, 1.350, -22, .3], [over + 1, -94, 4, 1.300, -12, .38]]) { const [tx, ty, tk] = trees[n], x = tx + dx, y = (glass(w, h, x) + ty - 1.2 * tk) / 2 + 6, X = tx + a, Y = ty - b * tk; s.line(`M${x + 34 * k} ${y + 4}Q${(x + X) / 2 + 40} ${y + 50} ${X} ${Y}`, .4); fish(s, x, y, k, i, -.08, 1, null); }
  },
  bridge(s, w, h) {
    // the most important button on board. Its plug hangs by the wall
    const x = 94; s.line(`M${x - 30} 0L${x - 30} 46M${x + 30} 0L${x + 30} 46`, 1); s.shape(box(x - 46, 44, 92, 86, 7), YELLOW, { ink: 1 }); s.clip(box(x - 46, 44, 92, 86, 7), () => s.flat([0, 1, 2, 3, 4, 5].map(i => `M${x - 52 + i * 19} 131L${x - 42 + i * 19} 119L${x - 33 + i * 19} 119L${x - 43 + i * 19} 131Z`).join(''), '#3a3642')); s.line(`M${x - 46} 118.500L${x + 46} 118.500`, .6); write(s, 'Do not', x, 57, 9.500, INK, .75); write(s, 'press', x, 71, 9.500, INK, .75); s.shape(circle(x, 98, 17.500), '#4a4552', { ink: .8 }); s.shape(circle(x, 96, 14), '#ff4a3d', { ink: .8 }); s.mark(`M${x - 7} 91Q${x - 4} 86 ${x + 2} 86`, WHITE, 1.300);
    s.shape(box(7, 78, 21, 27, 4), WHITE, { ink: .7 }); dot(s, circle(13.500, 91, 2) + circle(21.500, 91, 2)); s.line(`M${x - 46} 112C${x - 66} 112 ${x - 74} 124 17 146`, 1.250, '#4a4552'); s.at(17, 146, 1, .12, 1, () => { s.line('M-3 12L-3 19M4 12L4 19', 1, '#8f9bb5'); s.shape('M-6 0L7 0L9 12L-8 12Z', '#4a4552', { ink: .7 }); });
    fish(s, w * .4 + 4, f(h) - 38, .74, 4, .12);
  },
  // The two letters are the right ones, only not in this order.
  radio(s, w, h, o) { const on = o.on, c = on ? WHITE : '#a08080'; s.shape(box(35, 37, 104, 28, 5), on ? '#ff5a4a' : '#5c3a3a', { ink: 0 }); for (const [i, g] of [...'NOAIR'].entries()) s.at(48 + i * 17 + (i > 1 ? 9 : 0), 51, 1, i ? 0 : -.1, 1, () => write(s, g, 0, 0, 13, c, .9)); fish(s, w - 46, f(h) - 4, .56, 2, .1); },
  library(s, w, h) { const y = h * .47 + 32; s.line(`M202 ${y - 17}L202 ${y - 8}M290 ${y - 17}L290 ${y - 8}`, .6); sign(s, 246, y, 112, 20, ['No whispering'], 7.800, { a: .015, weight: .5 }); fish(s, 74, f(h) - 28, .8, 0, -.1); },
  gallery(s, w, h) {
    s.at(196, 184, 1, -.1, 1, () => { s.shape('M-33 -12C-24 12 8 22 33 4C37 1 34 -5 29 -3C10 7 -12 1 -23 -16C-27 -22 -37 -19 -33 -12Z', '#ffdc45', { ink: .9 }); s.line('M-29 -11C-18 9 8 15 29 1', .6, '#d9a02a'); s.shape('M-34 -14C-37 -19 -31 -23 -27 -20L-25 -17L-32 -11Z', '#7a5a34', { ink: .5 }); s.at(0, 5, 1, .62, 1, () => s.shape(box(-6, -21, 12, 42, 1), '#c3cbd8', { ink: .6 })); }); sign(s, 224, 226, 50, 18, ['Lunch'], 7.800, { weight: .45 });
  },
  // Every ship needs winding up now and then.
  reactor(s) { const y = 118; s.shape(box(256, y - 6, 30, 12, 2), '#d9a441', { ink: .8 }); s.shape(`M284 ${y}C278 ${y - 34} 300 ${y - 46} 311 ${y - 34}C321 ${y - 22} 310 ${y - 8} 298 ${y}C310 ${y + 8} 321 ${y + 22} 311 ${y + 34}C300 ${y + 46} 278 ${y + 34} 284 ${y}Z`, '#f5bd3d', { ink: 1 }); for (const d of [-1, 1]) s.shape(oval(300, y + d * 22, 7, 9), '#b8c0cf', { ink: .7 }); s.mark(`M288 ${y - 22}Q288 ${y - 32} 296 ${y - 37}`, '#ffe9a8', 1); s.line(`M304 ${y + 38}L302 ${y + 55}`, .5); sign(s, 298, y + 66, 62, 19, ['Wind me'], 7.400, { a: -.06, weight: .5 }); },
  workshop(s, w, h) { disguise(s, w - 118, f(h) - 113, .54, { pen: .75 }); fish(s, 184, 143, .56, 3, -.06, 1, null); },
  hull(s, P) {
    const w = P.width, x = w + 214, y = 146;
    // for one day the star and the windows round it are behind the glasses
    s.shape(circle(w + 236, 142, 72) + circle(w + 92, 92, 32) + circle(w + 92, 186, 32) + circle(w + 376, 196, 30), '#fbf3dd', { ink: 0 }); disguise(s, x, y, 3.700, { eyes: [4, 3], pen: .62 });
    // and has anybody looked at the ship's back?
    const lw = s.lineWidth; s.lineWidth = lw * .62; fish(s, -578, 958, 3.300, 0, .05, 1, null); s.at(-468, 962, 3.300, .1, 1, () => s.shape(box(-11, -7, 22, 13, 1), '#fff3c4', { ink: .5, inkColor: '#a89868' })); s.lineWidth = lw;
  },
};
