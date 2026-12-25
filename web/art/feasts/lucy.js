// Saint Lucy: her name means light, so there are candles in every window, a crown of candles waits on its
// cushion, the star boys' paper cones stand ready, and the galley has saffron buns.

import { WHITE, box, circle, star, mix, twinkle } from '../sketch.js';
import { FLOOR, SKY } from '../parts.js';

const RED = '#d23f48', GOLD = '#ffcb45', WAX = '#fffdf2', PINE = '#2f8a55', DOUGH = '#f6b52e', RAISIN = '#4a2a3a', FIRE = '255,190,90';

// ---- light ----------------------------------------------------------------------------------
// A white candle, its foot at (x, y); the flame is a good third as high as the candle. `glow` is how far its light reaches.
function candle(s, x, y, w, h, flames, glow = 46, ink = .65) {
  const t = y - h, a = Math.max(8, w * 1.25), b = a * 1.75; s.shape(box(x - w / 2, t, w, h, w * .2), WAX, { ink }); s.mark(`M${x + w * .22} ${t + 3}l0 ${h * .4}`, '#eadfc6', w * .06); s.line(`M${x} ${t}l0 -${a * .4}`, ink * .7);
  s.shape(`M${x} ${t - a * .3 - b}C${x + a * .2} ${t - b * .85} ${x + a * .62} ${t - b * .5} ${x + a * .42} ${t - a * .3}Q${x} ${t + a * .06} ${x - a * .42} ${t - a * .3}C${x - a * .62} ${t - b * .5} ${x - a * .2} ${t - b * .85} ${x} ${t - a * .3 - b}Z`, '#ff9f2e', { ink: ink * .7 }); s.flat(`M${x} ${t - b * .72}Q${x + a * .36} ${t - a * .5} ${x} ${t - a * .2}Q${x - a * .36} ${t - a * .5} ${x} ${t - b * .72}Z`, '#fff3a8'); flames.push([x, t - b * .55, glow, FIRE]);
}
// The arch of candles that stands in every Swedish window: (x, y) is the middle of its foot.
function arch(s, x, y, W, H, n, flames, { bar = 9, wax = [9, 27], glow = 46, ink = .8 } = {}) {
  const m = (n - 1) / 2, half = W / 2 - bar * 1.6, top = i => y - bar * 1.3 - (H - bar) * (1 - Math.abs(i - m) / m); s.shape(`M${x - W / 2} ${y - bar}L${x + W / 2} ${y - bar}L${x + W / 2 - bar * .5} ${y}L${x - W / 2 + bar * .5} ${y}Z`, RED, { ink }); s.tube(`M${x - half} ${top(0)}L${x} ${top(m)}L${x + half} ${top(n - 1)}`, bar, RED, { ink }); s.shape(box(x - bar * .55, top(m), bar * 1.1, y - bar - top(m), 1), RED, { ink });
  s.mark(`M${x - half + bar} ${top(0) - bar * .55}L${x - bar} ${top(m) + bar * .1}`, '#ff8a80', bar / s.lineWidth * .16); for (let i = 0; i < n; i++) { const a = x + half * (i - m) / m, b = top(i) - bar * .2; candle(s, a, b, wax[0], wax[1], flames, glow, ink * .8); s.shape(`M${a - wax[0] * .85} ${b - bar * .5}L${a + wax[0] * .85} ${b - bar * .5}L${a + wax[0] * .55} ${b + bar * .4}L${a - wax[0] * .55} ${b + bar * .4}Z`, GOLD, { ink: ink * .75 }); }
}
// A round window with nothing but a quiet night in it, so that the flames stand out.
function night(s, x, y, r, spots) { s.shape(circle(x, y, r - 1.8), SKY, { ink: 0 }); for (const [a, b, q] of spots) s.flat(twinkle(x + a, y + b, q), q > 4.4 ? '#ffe58a' : WHITE); }
// Her crown: a wreath of cranberry twigs with candles in it. (0,0) is the middle of the lower edge, it is about 110 wide.
function lucia(s, x, y, k, flames, ink = .7) {
  s.at(x, y, k, 0, 1, () => {
    const mine = []; s.tube('M-50 -15Q-44 -27 0 -29Q44 -27 50 -15', 10, mix(PINE, '#14321f', .4), { ink }); for (const [a, b] of [[-25, 48], [25, 48]]) candle(s, a, -5, 9, b, mine, 0, ink * .8); for (const [a, b] of [[-46, 34], [0, 42], [46, 34]]) candle(s, a, a ? -9 : -1, 10, b, mine, 0, ink * .85);
    s.tube('M-50 -15Q-46 -4 0 0Q46 -4 50 -15', 12, PINE, { ink }); let leaf = '', light = '', berry = ''; for (let i = 0; i < 15; i++) { const t = i / 14 * 2 - 1, a = t * 52, b = -14 + 14 * (1 - t * t), up = i % 2 ? -1 : 1, q = up * 9; leaf += `M${a - 5} ${b}Q${a - 2} ${b + q * 1.1} ${a + 5} ${b + q * 1.15}Q${a + 7} ${b + q * .3} ${a - 5} ${b}Z`; if (i % 3 === 1) berry += circle(a, b + up * 2, 3.1); light += `M${a - 4} ${b}L${a + 3} ${b + q * .7}`; }
    s.shape(leaf, '#3fa869', { ink: ink * .55 }); s.mark(light, '#8fd6a4', .34); s.shape(berry, RED, { ink: ink * .5 }); for (const [a, b] of mine) flames.push([x + a * k, y + b * k, 40 * k, FIRE]);
  });
}

// ---- what the others wear ---------------------------------------------------------------------
// The tall white cone of a star boy, (0,0) is the middle of its brim.
function cone(s, x, y, k = 1, a = 0, ink = .8) {
  s.at(x, y, k, a, 1, () => { const d = 'M-16 0L0 -66L16 0Q0 7 -16 0Z'; s.shape(d, '#fffef8', { ink }); s.clip(d, () => s.flat('M4 -66L20 6L6 6Z', '#dfe3f0')); s.shape(star(-1, -13, 7.6, .47), GOLD, { ink: ink * .5 }); s.shape(star(1, -31, 5.4, .47), GOLD, { ink: ink * .45 }); s.shape(star(0, -45, 3.6, .47), GOLD, { ink: ink * .4 }); });
}
function wand(s, x, y, x2, y2, r) { s.tube(`M${x} ${y}L${x2} ${y2}`, 4.4, WHITE, { ink: .6 }); s.shape(star(x2, y2, r, .48), GOLD, { ink: .75 }); s.mark(`M${x2 - r * .3} ${y2 - r * .1}L${x2} ${y2 - r * .52}`, '#fff3c4', .7); }

// ---- buns -----------------------------------------------------------------------------------------
// Dough with saffron, rolled up at both ends, one raisin in each roll. In Sweden they are called Lucy's cats, and one of them has taken it to heart.
function bun(s, x, y, k = 1, cat = false, a = 0) {
  s.at(x, y, k, a, 1, () => {
    if (cat) s.shape('M9 -12L8 -27L18 -18ZM21 -18L31 -26L31 -10Z', DOUGH, { ink: .8 });
    for (const q of [-1, 1]) if (!cat || q < 0) s.at(15 * q, 2.5 * -q, q, 0, 1, () => { s.shape(circle(0, 0, 13.5), DOUGH, { ink: .85 }); s.line('M-13 2C-13 -13 9 -14 9 1C9 10 -5 10 -5 1C-5 -4 1 -4 1 0', .5, '#9a5a14'); s.mark('M-7 -9Q-1 -13 5 -9', '#ffe79a', .8); s.shape(circle(1.4, 1.4, 3.2), RAISIN, { ink: .3 }); });
    s.tube('M-9 14Q1 12 0 0Q-1 -12 9 -14', 8, DOUGH, { ink: .8, cap: 'butt' }); s.flat('M-14 8L-6 8L-8 17L-15 15ZM14 -8L6 -8L8 -17L15 -15Z', DOUGH); s.mark('M-4 12Q3 9 3 0', '#d98a1e', .6);
    if (cat) { s.shape(circle(19, -5, 14), DOUGH, { ink: .85 }); s.mark('M10 -13Q19 -20 28 -13', '#ffe79a', .8); s.flat(circle(13.5, -6, 2.4) + circle(24.5, -6, 2.4), RAISIN); s.line('M16 0Q18 2.6 19 0Q20 2.6 22 0M9 0L1 -1M9 3L3 5M29 0L37 -1M29 3L36 5', .42); }
  });
}

export const lucy = {
  lounge(s, w, h, o) {
    const f = h - FLOOR, c = w / 2, flames = [], own = []; arch(s, c, f - 124, 430, 76, 7, flames, { glow: 54 });
    // The crown on its cushion, high up and out of the reach of sleeves. If the Christmas cards have the wall, its board hangs beside the tree.
    const cards = o.cards?.length, [X, Y, K] = cards ? [782, 41, .62] : [0, 0, 1], thin = K ** .6; s.at(X, Y, K, 0, 1, () => {
      s.lineWidth /= thin; if (cards) for (const x of [27, 175]) { s.line(`M${x} -14L${x} 152`, 1.1, '#f0dcae'); s.line(`M${x} -14L${x} 152`, .35, '#a8804a'); } else for (const x of [52, 136]) s.shape(`M${x - 4} 156L${x + 4} 156L${x + 4} 170Q${x} 178 ${x - 4} 172Z`, '#8a5a3a', { ink: .6 });
      s.shape(box(18, 148, 166, 9, 2), '#b97b45', { ink: .85 }); s.shape('M34 147Q26 126 44 128Q101 118 158 128Q176 126 168 147Q101 153 34 147Z', '#a8323c', { ink: .85 }); s.mark('M44 132Q101 122 158 132', '#e0707a', 1); s.mark('M37 146Q101 151 165 146', GOLD, 1); for (const x of [34, 168]) { s.shape(circle(x, 143, 4), GOLD, { ink: .5 }); s.mark(`M${x - 3} 148l-1 8M${x} 148l0 9M${x + 3} 148l1 8`, GOLD, .6); } lucia(s, 101, 128, 1.02, own); s.lineWidth *= thin;
    }); for (const [x, y, r, q] of own) flames.push([X + x * K, Y + y * K, r * K, q]);
    // the star boys have left their hats lying about
    cone(s, 156, f - 98, .92, .09); wand(s, 214, f + 8, 229, f - 118, 15); s.at(778, f - 64, 1, 0, 1, () => { cone(s, -9, -1, .86, -.1); cone(s, 8, 2, .86, .1); });
    return { flames };
  },
  galley(s, w, h, o) {
    // A birthday cake on the coffee machine reaches up to the window with two of its candles. They stay free, and the arch is a smaller one.
    const f = h - FLOOR, y = f - 196, flames = [], cake = o.looks?.includes('birthday'), [X0, wide, n] = cake ? [125, 48, 3] : [116, 76, 5], sky = () => night(s, 116, 82, 44, [[-24, -18, 5], [-6, -31, 3.4], [21, -22, 4], [31, -4, 3.4], [-36, 2, 3.2]]); if (cake) s.clip('M60 30L170 30L170 140L60 140ZM78 126L95.5 126L95.5 101L78 101Z', sky); else sky(); s.clip(circle(116, 82, 45), () => arch(s, X0, 119, wide, 25, n, flames, { bar: 5.5, wax: [5.6, 15], glow: 26, ink: .6 }));
    s.shape(box(384, y - 7, 104, 8, 3), '#b97b45', { ink: .8 }); bun(s, 410, y - 21, .88); bun(s, 462, y - 21, .88); bun(s, 434, y - 46, .92, true, -.04); for (const x of [412, 438, 464]) s.mark(`M${x} ${y - (x === 438 ? 84 : 60)}c-7 -8 7 -12 0 -20s7 -11 1 -17`, '#ffcf5a', .85);
    // coffee for those who had to get up so early, from a pot of blue enamel
    const X = 129, b = f - 90; s.tube(`M${X - 10} ${b - 32}C${X - 26} ${b - 34} ${X - 26} ${b - 8} ${X - 11} ${b - 9}`, 3.6, '#33303a', { ink: .5 }); s.shape(`M${X + 9} ${b - 14}Q${X + 18} ${b - 18} ${X + 19} ${b - 33}L${X + 24} ${b - 32}Q${X + 24} ${b - 12} ${X + 11} ${b - 5}Z`, '#3f7fe0', { ink: .6 }); s.shape(`M${X - 13} ${b}L${X - 10} ${b - 36}L${X + 9} ${b - 36}L${X + 13} ${b}Z`, '#3f7fe0', { ink: .8 }); s.shape(`M${X - 11} ${b - 36}Q${X} ${b - 46} ${X + 10} ${b - 36}Z`, '#3f7fe0', { ink: .7 }); s.shape(circle(X, b - 44, 2.6), '#33303a', { ink: .4 }); s.mark(`M${X - 7} ${b - 6}L${X - 5.4} ${b - 30}`, '#a9c8f8', .8); s.flat(circle(X + 3, b - 12, 1.6) + circle(X + 5, b - 22, 1.6) + circle(X - 1, b - 27, 1.4), WHITE); s.mark(`M${X + 23} ${b - 40}c-5 -5 5 -8 0 -14`, WHITE, .7);
    return { flames };
  },
  garden(s, w, h, o) {
    const c = w / 2, y = h - 8, flames = []; for (const x of [392, 1664]) arch(s, x, y, 300, 104, 7, flames, { bar: 11, wax: [12, 32], glow: o.night ? 70 : 30, ink: .9 });
    for (const dx of [-410, -330, -250, -168, 172, 256]) { const x = c + dx;
      if (o.snow) { s.shape([-14, 0, 14].map(q => circle(x + q, y - 8, 8.4)).join(''), '#f4f8ff', { ink: .6 }); s.flat(`M${x - 7} ${y - 12}L${x + 7} ${y - 12}L${x} ${y - 24}Z`, '#ffd98a'); s.shape(circle(x - 7, y - 21, 8) + circle(x + 7, y - 21, 8), '#f4f8ff', { ink: .6 }); s.shape(circle(x, y - 34, 7.6), '#f4f8ff', { ink: .6 }); s.flat(`M${x} ${y - 28}l5 9l-10 0Z`, '#ffb84a'); flames.push([x, y - 20, o.night ? 60 : 26, FIRE]); }
      else { s.shape(`M${x - 11} ${y}Q${x - 14} ${y - 3} ${x - 14} ${y - 24}Q${x - 13} ${y - 31} ${x - 9} ${y - 33}L${x + 9} ${y - 33}Q${x + 13} ${y - 31} ${x + 14} ${y - 24}Q${x + 14} ${y - 3} ${x + 11} ${y}Z`, o.night ? '#ffe2a0' : '#dff1f8', { ink: .7 }); s.shape(box(x - 11, y - 37, 22, 5, 2), '#c9ccd8', { ink: .5 }); s.flat(box(x - 4, y - 15, 8, 14, 1), WHITE); s.flat(`M${x} ${y - 28}Q${x + 5} ${y - 20} ${x} ${y - 16}Q${x - 5} ${y - 20} ${x} ${y - 28}Z`, '#ff9f2e'); flames.push([x, y - 21, o.night ? 60 : 26, FIRE]); } }
    const X = w * .72; wand(s, X - 34, h - 52, X - 47, h - 150, 17); cone(s, X + 4, h - 142, 1.05, .13);                                              // the snowman walks with the star boys
    return { flames, taken: [[1500, 1850]] };
  },
  library(s, w, h) { const flames = []; night(s, 196, 118, 70, [[-40, -26, 6], [-22, -46, 4], [9, -53, 5], [36, -34, 4], [52, -8, 6], [-56, 2, 4]]); arch(s, 196, 174, 104, 46, 5, flames, { bar: 7.5, wax: [7.5, 22], glow: 38, ink: .75 }); cone(s, 227, h - FLOOR - 99, .74, -.3); return { flames }; },
  bridge(s, w, h) {
    const f = h - FLOOR, flames = []; for (const x of [66, 112, 250, 296, 342, 388]) { const y = f - 101 - (x - 40) * .012; candle(s, x, y, 9, 30, flames, 42); s.shape(`M${x - 10} ${y - 3}L${x + 10} ${y - 3}L${x + 6} ${y + 4}L${x - 6} ${y + 4}Z`, GOLD, { ink: .6 }); } cone(s, w * .4 + 3, f - 96, 1.1, .06); return { flames };
  },
  // Paper, glue, stars: a cone takes five minutes and lasts a morning.
  workshop(s, w, h) {
    const y = h - FLOOR - 89; cone(s, 88, y, .86, -.03); cone(s, 126, y, .86, .04); s.shape(`M160 ${y}L160 ${y - 6}L222 ${y - 6}L222 ${y}Z`, WHITE, { ink: .7 }); s.shape(star(176, y - 10, 9, .48), GOLD, { ink: .6 }); s.shape(star(196, y - 11, 9, .48), GOLD, { ink: .6 }); s.shape(star(213, y - 10, 7, .48), GOLD, { ink: .55 }); s.shape(box(238, y - 24, 16, 24, 2), '#5aa6e8', { ink: .7 }); s.shape(`M241 ${y - 24}L244 ${y - 34}L248 ${y - 34}L251 ${y - 24}Z`, '#ffd65c', { ink: .6 }); wand(s, 286, y - 3, 338, y - 26, 12); return {};
  },
  // The dome wears her crown.
  hull(s, P) {
    const G = P.by.garden, c = G.x + G.w / 2, at = q => G.y + 6 + q * q / 3336, lamps = [], ink = 1.5; for (const [q, b] of [[-400, 104], [-268, 120], [-134, 134], [0, 146], [134, 134], [268, 120], [400, 104]]) { const mine = []; candle(s, c + q, at(q) + 6, 46, b, mine, 0, ink); lamps.push([mine[0][0], mine[0][1], '#ffd98a', 12]); }
    const pts = (d, from, to, n) => Array.from({ length: n + 1 }, (_, i) => { const q = from + (to - from) * i / n; return `${(c + q).toFixed(0)} ${(at(q) + d).toFixed(0)}`; }).join('L'); s.tube(`M${pts(2, -490, 490, 24)}`, 46, PINE, { ink }); let leaf = '', berry = ''; for (let i = 0; i < 40; i++) { const q = -496 + i * 25.4, a = c + q, b = at(q) + 2, up = i % 2 ? -1 : 1; leaf += `M${a - 14} ${b}Q${a - 8} ${b + up * 34} ${a + 18} ${b + up * 36}Q${a + 26} ${b + up * 10} ${a - 14} ${b}Z`; if (i % 4 === 1) berry += circle(a + 6, b + up * 4, 11); }
    s.shape(leaf, '#3fa869', { ink: .8 }); s.shape(berry, RED, { ink: .8 }); s.shape(`M${c - 500} ${at(500) + 2}C${c - 548} ${at(500) - 40} ${c - 580} ${at(500) - 8} ${c - 548} ${at(500) + 16}C${c - 590} ${at(500) + 30} ${c - 560} ${at(500) + 66} ${c - 500} ${at(500) + 14}Z`, RED, { ink: 1.2 }); s.shape(`M${c + 500} ${at(500) + 2}C${c + 548} ${at(500) - 40} ${c + 580} ${at(500) - 8} ${c + 548} ${at(500) + 16}C${c + 590} ${at(500) + 30} ${c + 560} ${at(500) + 66} ${c + 500} ${at(500) + 14}Z`, RED, { ink: 1.2 });
    return { lamps };
  },
};
