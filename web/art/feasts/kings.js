// Epiphany: three gold crowns in the window, the star the carol singers carry, and the kings' cake.
// The wise men themselves walk through the ship on their own feet (see chapel.js), so they are not in here.

import { WHITE, box, circle, star, dice, mix, write } from '../sketch.js';
import { FLOOR } from '../parts.js';

const GOLD = '#f7c544', DEEP = '#d08f2c', SHINE = '#fff3c0', RED = '#d8434a', BLUE = '#2f62c4', GREEN = '#2f9e6a', PURPLE = '#7a4fc0', PEARL = '#fdf6e6', WOOD = '#8a5a3a';

// ---- crowns -------------------------------------------------------------------------------
// No two alike: pearls, leaves, stars. (0,0) is the middle of the lower rim, a crown is a good 100 wide and 75 high.
const LEAF = 'M0 -46C11 -34 10 -24 5 -16C15 -24 25 -17 20 -7C16 -1 9 -3 5 -4L5 8L-5 8L-5 -4C-9 -3 -16 -1 -20 -7C-25 -17 -15 -24 -5 -16C-10 -24 -11 -34 0 -46Z';
const KIND = [
  { gem: '#e2384f', front: 'M-42 0L-51 -50L-32 -27L-26 -61L-12 -29L0 -68L12 -29L26 -61L32 -27L51 -50L42 0Q0 13 -42 0Z', back: 'M-44 -14L-40 -50L-22 -30L-13 -58L0 -34L13 -58L22 -30L40 -50L44 -14Z', tip: [[-51, -51], [-26, -62], [0, -69], [26, -62], [51, -51]] },
  { gem: '#3f7fe0', front: 'M-42 0L-47 -33Q-35 -16 -23 -37Q-12 -16 0 -34Q12 -16 23 -37Q35 -16 47 -33L42 0Q0 13 -42 0Z', back: 'M-44 -14L-37 -50Q-24 -26 -12 -52Q0 -28 12 -52Q24 -26 37 -50L44 -14Z', leaf: [[-46, -31, .72, -.24], [0, -32, .94, 0], [46, -31, .72, .24]], tip: [[-23, -39], [23, -39]] },
  { gem: '#2f9e6a', front: 'M-42 0L-52 -40L-39 -27L-32 -56L-20 -28L-13 -42L-7 -29L0 -66L7 -29L13 -42L20 -28L32 -56L39 -27L52 -40L42 0Q0 13 -42 0Z', back: 'M-44 -14L-42 -48L-25 -30L-16 -56L0 -34L16 -56L25 -30L42 -48L44 -14Z', star: [[-33, -60, 10], [0, -70, 12], [33, -60, 10]], tip: [[-53, -42], [53, -42]] },
];
function crown(s, x, y, k, kind, a = 0) {
  s.at(x, y, k, a, 1, () => {
    const q = KIND[kind]; s.shape(q.back, DEEP, { ink: .7 }); for (const [a, b, c, d] of q.leaf || []) s.at(a, b, c, d, 1, () => s.shape(LEAF, GOLD, { ink: .85 })); s.shape(q.front, GOLD, { ink: .95 });
    s.clip(q.front, () => { s.flat('M12 -90C22 -50 26 -10 18 20L70 20L70 -90Z', mix(GOLD, '#e08a1c', .3)); s.mark('M-36 -4L-42 -32M-17 1L-22 -44', SHINE, .9); }); s.shape(q.front, null, { ink: .95, cover: false });
    s.shape('M-42 0L-45.5 -20Q0 -7 45.5 -20L42 0Q0 13 -42 0Z', mix(GOLD, '#ffe9a0', .35), { ink: .75 }); for (const [a, b, c, d] of [[0, -.5, 7.6, 1], [-17.5, -2.5, 3.4, 0], [17.5, -2.5, 3.4, 0], [-32, -6.5, 5.4, 1], [32, -6.5, 5.4, 1]]) { s.shape(d ? `M${a - c} ${b}L${a} ${b - c}L${a + c} ${b}L${a} ${b + c}Z` : circle(a, b, c), d ? q.gem : PEARL, { ink: .5 }); if (d) s.mark(`M${a - c * .4} ${b - .6}L${a} ${b - c * .5}`, WHITE, .4); }
    for (const [a, b] of q.tip) s.shape(circle(a, b, 5.6), PEARL, { ink: .7 }); for (const [a, b, c] of q.star || []) s.shape(star(a, b, c, .48), '#ffe07a', { ink: .7 });
  });
}
// The one that the finder of the bean may wear: cut out of paper, gone over with crayons.
function paperCrown(s, x, y, k = 1, a = 0, c = '#ffd65c', c2 = RED) {
  s.at(x, y, k, a, 1, () => { s.shape('M-20 -4L-21 -23L-9 -12L0 -25L9 -12L21 -23L20 -4Z', mix(c, '#7a4a1a', .3), { ink: .6 }); s.shape('M-20 0L-24 -27L-12.5 -14L0 -32L12.5 -14L24 -27L20 0Q0 6 -20 0Z', c, { ink: .8 }); s.mark('M-19 -5Q0 1 19 -5', c2, .9); for (const [q, r] of [[-15.5, -11], [0, -15], [15.5, -11]]) s.shape(circle(q, r, 2.8), c2, { ink: .34 }); });
}
// The star of the carol singers: every ray folded down the middle, one side in the light and one in the shade.
function guide(s, x, y, R, ink = .8) {
  for (let i = 0; i < 16; i++) { const n = i >> 1, long = n % 2 ? .74 : 1, a = n / 8 * 6.283 - 1.571, side = i % 2 ? 1 : -1, b = a + side * .3927, p = (t, q) => `${(x + Math.cos(t) * q).toFixed(1)} ${(y + Math.sin(t) * q).toFixed(1)}`; s.shape(`M${x} ${y}L${p(a, R * long)}L${p(b, R * .45)}Z`, side < 0 ? '#ffd95e' : '#f0962e', { ink: ink * .55 }); }
}

// ---- the cake -----------------------------------------------------------------------------
// A ring of sweet bread with candied fruit, cut into fourteen, with the paper crown in the middle. What has been
// eaten is missing at the front, and the last pieces wait on the left, where the crown does not hide them.
function cake(s, x, y, gone, k = 1) {
  const N = 14, n = Math.max(0, Math.min(N, Math.round(gone) || 0)), g = n / N * 6.283, mid = 1.5708 - n / 13 * 1.1, a0 = mid + g / 2, a1 = a0 + 6.283 - g, H = 15, R = 41, Q = 15, squash = .5, at = (a, r, dy = 0) => `${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r * squash + dy).toFixed(1)}`;
  const arc = (from, to, r, dy) => { const m = Math.max(2, Math.ceil(Math.abs(to - from) / .16)); return Array.from({ length: m + 1 }, (_, i) => at(from + (to - from) * i / m, r, dy)).join('L'); };
  s.at(x, y, k, 0, 1, () => {
    s.shape('M-10 30L10 30L15 46L-15 46Z', '#dbe8f4', { ink: .7 }); s.shape(`M${arc(0, 6.283, 50, H + 3)}Z`, WHITE, { ink: .85 }); s.line(`M${arc(.2, 2.94, 50, H + 6)}`, .5); s.mark(`M${arc(3.5, 5.9, 45, H + 3)}`, '#a9c8e8', .6);
    if (n < N) {
      if (n) s.clip(`M${arc(0, 6.283, 48, H + 1)}Z`, () => { const r = dice(12); for (let i = 0; i < 4 + n; i++) { const a = mid + (r() - .5) * g, q = 14 + r() * 24; s.flat(circle(Math.cos(a) * q, Math.sin(a) * q * squash + H, 1.1 + r()), '#d99a4a'); } });
      const part = (from, to) => [-6.283, 0, 6.283].map(q => [Math.max(a0, from + q), Math.min(a1, to + q)]).filter(([p, q]) => q > p + .02), cut = n ? [a0, a1].filter((a, i) => (i ? 1 : -1) * Math.cos(a) > 0) : [];
      for (const [p, q] of part(Math.PI, 6.283)) s.shape(`M${arc(p, q, Q, 0)}L${arc(q, p, Q, H)}Z`, '#a8622a', { ink: .5 });
      for (const a of cut) { s.shape(`M${at(a, Q)}L${at(a, R)}L${at(a, R, H)}L${at(a, Q, H)}Z`, '#ffeab4', { ink: .7 }); s.mark(`M${at(a, Q + 2, H * .5)}L${at(a, R - 3, H * .5)}`, '#fffaf0', 1); }
      const top = `M${arc(a0, a1, R, 0)}L${arc(a1, a0, Q, 0)}Z`;
      for (const [p, q] of part(0, Math.PI)) s.shape(`M${arc(p, q, R, 0)}L${arc(q, p, R, H)}Z`, '#c9782c', { ink: .75 }); s.shape(top, '#e39a45', { ink: .75 }); s.clip(top, () => s.mark(`M${arc(3.3, 5.4, 35, -1)}`, '#ffc988', 1.4));
      for (let i = 0; i < N - n; i++) { const a = a0 + (i + .5) / N * 6.283, X = Math.cos(a) * 28, Y = Math.sin(a) * 28 * squash; if (i % 3 === 0) { s.shape(circle(X, Y - 1, 3.7), '#e2384f', { ink: .4 }); s.flat(circle(X - 1, Y - 2.2, 1), WHITE); } else if (i % 3 === 1) s.at(X, Y, 1, a, 1, () => s.shape(box(-6, -2.1, 12, 4.2, 2), '#6cc07a', { ink: .36 })); else { s.shape(circle(X, Y - .6, 4.2), '#ff9a3c', { ink: .4 }); s.flat(circle(X, Y - .6, 2.3), '#ffd98a'); } }
      const r = dice(4); for (let i = 0; i < (N - n) * 3; i++) { const a = a0 + (i + r()) / (N * 3) * 6.283, q = 19 + r() * 18; s.flat(box(Math.cos(a) * q - 1, Math.sin(a) * q * squash - 1, 2, 1.8, .4), WHITE); }
    } else { const r = dice(12); for (let i = 0; i < 16; i++) { const a = r() * 6.283, q = 8 + r() * 30; s.flat(circle(Math.cos(a) * q, Math.sin(a) * q * squash + H + 2, 1 + r()), '#d99a4a'); } }
    paperCrown(s, 0, n < N ? 3 : H + 5, .78, .06);
  });
}

// ---- things in the garden -------------------------------------------------------------------
// A paper bag with a star cut into it, some sand inside and a candle: people in the south-west put them along the path.
function bag(s, x, y, night, flames, k = 1) {
  s.at(x, y, k, 0, 1, () => { s.shape('M-15 0L-17 -38L-11 -35L-5 -39L1 -35L7 -39L12 -35L17 -38L15 0Z', night ? '#ffc871' : '#e6c08a', { ink: .75 }); s.flat('M-15 0L-16.4 -20L-9 -8L-8 0Z', night ? '#e89a48' : '#cfa268'); s.flat(star(1, -18, 9.5, .45), night ? '#fff8d8' : '#fff0c0'); }); flames.push([x, y - 18 * k, night ? 56 : 24, '255,190,90']);
}
// The camel came out of the workshop. He is on wheels, he has straw of his own, and he has seen the carrot.
function camel(s, x, y) {
  s.at(x, y, .94, 0, 1, () => {
    const c = '#dfa75f', d = '#b97f3e', leg = (a, b) => s.shape(`M${a - 6} -62L${b - 5} -12L${b + 6} -12L${a + 9} -62Z`, d, { ink: .75 }); leg(-34, -30); leg(46, 50);
    s.tube('M72 -86Q88 -78 84 -50', 5, d, { ink: .6 }); s.shape('M80 -54L89 -53L85 -36Z', '#7a4a26', { ink: .55 });
    s.shape('M-58 -84C-64 -60 -44 -48 -20 -48L46 -48C76 -46 84 -66 76 -92C72 -108 66 -110 60 -112C58 -142 34 -142 32 -112C26 -98 14 -98 8 -110C4 -142 -22 -142 -24 -112C-34 -96 -52 -76 -68 -84C-80 -92 -82 -104 -82 -118L-98 -120C-102 -98 -100 -84 -88 -72C-78 -62 -68 -60 -58 -62Z', c, { ink: 1 });
    s.at(-6, 14, 1, 0, 1, () => {
      s.shape('M-119 -128C-126 -126 -130 -120 -127 -117C-122 -116 -118 -121 -113 -126Z', '#ff9db8', { ink: .5 }); s.shape('M-76 -128C-74 -146 -84 -152 -94 -151L-112 -144C-124 -140 -126 -128 -118 -125C-108 -122 -100 -124 -94 -126Z', c, { ink: .95 }); s.shape('M-82 -148C-84 -160 -76 -162 -74 -154L-76 -144Z', c, { ink: .7 });
      s.flat(circle(-94, -141, 2.9), '#26242e'); s.flat(circle(-95, -142, 1), WHITE); s.line('M-121 -130Q-112 -128 -105 -133', .6); s.flat(circle(-117, -138, 1.4), '#7a4a26'); s.shape('M-89 -150C-92 -160 -78 -161 -78 -152Q-83 -147 -89 -150Z', '#7a4a26', { ink: .5 });
    });
    leg(-46, -48); leg(32, 34);
    s.shape('M-14 -108Q20 -88 50 -110L56 -70Q20 -58 -18 -70Z', RED, { ink: .8 }); s.mark('M-15 -77Q20 -65 54 -77', GOLD, 1.5); for (const [a, b] of [[2, -85], [20, -81], [38, -86]]) s.shape(star(a, b, 6.4), GOLD, { ink: .4 }); for (const a of [-14, 0, 14, 28, 42, 54]) s.line(`M${a} ${-66 + Math.abs(a - 20) * -.09}l0 8`, .7, GOLD);
    s.mark('M-82.5 -100L-99 -99', RED, 2); s.shape(circle(-92, -90, 4.6), GOLD, { ink: .5 });
    s.shape(box(-64, -14, 132, 9, 3), WOOD, { ink: .8 }); for (const a of [-46, 50]) { s.shape(circle(a, -2, 11), RED, { ink: .85 }); s.shape(circle(a, -2, 3.4), GOLD, { ink: .5 }); }
  });
}

export const kings = {
  lounge(s, w, h, o) {
    const f = h - FLOOR;
    // three crowns on red ribbons, tied to the garland
    [[350, 140, 0], [508, 147, 2], [668, 140, 1]].forEach(([x, y, i], n) => { s.tube(`M${x} 38L${x} 56M${x} 56L${x - 37} ${y - 24}M${x} 56L${x + 37} ${y - 24}`, 4.2, RED, { ink: .5 }); crown(s, x, y, 1, i, (n - 1) * .05); s.shape(circle(x, 56, 4.6), RED, { ink: .5 }); });
    // The star leans in the corner until the next song, or beside the tree if the Christmas cards hang there.
    const [x, y, k, foot] = o.cards?.length ? [848, 104, .8, 812] : [102, 106, 1, 90]; s.at(x, y, k, 0, 1, () => { for (const [a, b, c] of [[-22, -34, RED], [-9, -13, WHITE], [8, 12, GREEN], [21, 32, BLUE]]) s.tube(`M${a} 24q${(b - a) * .5 - 6} 24 ${(b - a) * .6} 44t${(b - a) * .4 + 2} 40`, 7.5, c, { ink: .5, cap: 'butt' }); s.tube(`M0 0L${(foot - x) / k} ${(f + 12 - y) / k}`, 6.5, '#b97b45', { ink: .75 }); guide(s, 0, 0, 57); s.shape(circle(0, 0, 17), '#2c4a9c', { ink: .8 }); s.shape(star(0, -.5, 11.5, .46), '#fff3c0', { ink: .4 }); });
    // a purple cloak over the arm of the sofa, and a crown for the radio
    s.shape(`M221 ${f - 88}Q246 ${f - 98} 272 ${f - 88}L278 ${f - 16}Q266 ${f - 8} 256 ${f - 15}Q246 ${f - 6} 236 ${f - 14}Q224 ${f - 7} 215 ${f - 16}Z`, PURPLE, { ink: .9 }); s.mark(`M234 ${f - 78}L230 ${f - 24}M258 ${f - 78}L262 ${f - 24}`, mix(PURPLE, '#2a1650', .4), .8); for (const [a, b] of [[246, -66], [228, -46], [264, -44], [247, -30]]) s.shape(star(a, f + b, 5.6), GOLD, { ink: .34 }); s.shape(`M218 ${f - 86}Q246 ${f - 100} 275 ${f - 86}L275 ${f - 78}Q246 ${f - 91} 218 ${f - 78}Z`, PEARL, { ink: .6 }); for (const a of [230, 246, 262]) s.flat(circle(a, f - 87, 1.7), '#26242e');
    paperCrown(s, 154, f - 98, .92, .1);
    // gold, incense and myrrh, packed for the walk to the chapel
    const g = f - 125; s.shape(`M572 ${g}L572 ${g - 17}L610 ${g - 17}L610 ${g}Z`, '#a8562e', { ink: .75 }); s.shape(`M570 ${g - 17}Q572 ${g - 32} 591 ${g - 32}Q610 ${g - 32} 612 ${g - 17}Z`, '#c06a38', { ink: .75 }); s.mark(`M579 ${g - 1}L579 ${g - 28}M603 ${g - 1}L603 ${g - 28}`, GOLD, 1); s.shape(box(587, g - 21, 8, 9, 2), GOLD, { ink: .5 });
    s.shape(`M638 ${g - 16}L666 ${g - 16}Q664 ${g - 5} 656 ${g - 4}L658 ${g}L646 ${g}L648 ${g - 4}Q640 ${g - 5} 638 ${g - 16}Z`, GOLD, { ink: .7 }); s.shape(`M639 ${g - 17}Q652 ${g - 30} 665 ${g - 17}Z`, GOLD, { ink: .7 }); s.flat(circle(647, g - 20, 1.4) + circle(652, g - 22, 1.4) + circle(657, g - 20, 1.4), '#7a4a1a'); s.pen([[652, g - 29], [646, g - 36], [655, g - 43], [648, g - 51]], .9, .2, '#d9e2f5');
    s.shape(`M698 ${g}C688 ${g - 6} 688 ${g - 20} 700 ${g - 23}L700 ${g - 28}L714 ${g - 28}L714 ${g - 23}C726 ${g - 20} 726 ${g - 6} 716 ${g}Z`, '#3f8f9e', { ink: .75 }); s.mark(`M694 ${g - 12}Q707 ${g - 8} 720 ${g - 12}`, GOLD, 1.1); s.shape(`M701 ${g - 28}Q707 ${g - 37} 713 ${g - 28}Z`, GOLD, { ink: .6 });
    return { lamps: [[x, y, '#ffe07a', 6 * k], [350, 139, '#ff8a9a', 1.4], [508, 77, '#ffe9a0', 1.8], [508, 146, '#8af0b8', 1.4], [668, 139, '#8ab8ff', 1.4]] };
  },
  // Year and blessing are written over the window with chalk, as people do it over their doors.
  galley(s, w, h, o) {
    const n = +o.year ? String(o.year) : '', t = n ? `${n.slice(0, 2)}+C+M+B+${n.slice(2)}` : 'C+M+B'; s.shape(box(26, 1, 180, 21, 3), '#5f4030', { ink: .9 }); s.mark('M34 6L70 5M150 18L198 17', '#7a5540', .5); write(s, t, 116, 11.8, 12.4, '#fdfaf0', .62);
    s.shape('M100 42L110 23L130 23L140 42Z', '#ffd65c', { ink: .7 });                                                                      // the lamp hangs from it now
    cake(s, 434, 80, +o.cake || 0); s.at(436, 32, 1, .02, 1, () => { s.shape(box(-52, -9, 104, 18, 2), '#fff0a8', { ink: .6 }); write(s, 'find the bean', 0, .4, 7.7, '#a8323c', .46); s.flat(box(-55, -7, 9, 5, 1) + box(46, -7, 9, 5, 1), '#dfe8f2'); });
    return { hot: { cake: [384, 46, 100, 78] } };
  },
  // Three of the trees wear their crowns today.
  garden(s, w, h, o) {
    const c = w / 2, y = h - 8, flames = [], lamps = []; [[638, 147, 0], [1024, 164, 1], [1410, 145, 2]].forEach(([x, b, i]) => { crown(s, x, b, .84, i); lamps.push([x, b - 52, '#ffe9a0', 2]); });
    for (const [dx, k] of [[-668, .9], [-570, 1], [-462, .92], [-352, 1], [-256, .94], [-170, 1], [172, .96], [256, 1], [404, .94]]) bag(s, c + dx, y, o.night, flames, k);
    if (o.snow) s.mark(`M1640 ${h - 6}Q1760 ${h - 13} 1886 ${h - 9}M1640 ${h - 2}Q1760 ${h - 8} 1900 ${h - 4}`, '#a9bfe0', .8);
    camel(s, 1613, y); const X = 1768; s.shape(`M${X - 34} ${y - 28}Q${X - 38} ${y - 46} ${X - 14} ${y - 44}Q${X} ${y - 56} ${X + 16} ${y - 44}Q${X + 38} ${y - 46} ${X + 34} ${y - 28}Z`, '#f0cf6a', { ink: .8 }); s.mark(`M${X - 26} ${y - 30}l-6 -14M${X - 10} ${y - 32}l-2 -16M${X + 6} ${y - 32}l4 -16M${X + 22} ${y - 30}l8 -13`, '#c99a34', .8); s.shape(box(X - 42, y - 32, 84, 34, 2), '#c98b52', { ink: .85 }); write(s, 'for the', X, y - 22.5, 8.4, WHITE, .56); write(s, 'camel', X, y - 9, 9.4, WHITE, .62);
    return { flames, lamps, taken: [[1450, 1850]] };
  },
  bridge(s, w, h) {
    const f = h - FLOOR, x = 122, y = 118; for (const [a, r, q] of [[.785, 27, 4.6], [2.356, 27, 4.6], [0, 38, 6], [1.571, 50, 7]]) { const p = (t, d) => `${(x + Math.cos(t) * d).toFixed(1)} ${(y + Math.sin(t) * d).toFixed(1)}`; s.flat(`M${p(a, r)}L${p(a + 1.571, q)}L${p(a + 3.142, r)}L${p(a - 1.571, q)}Z`, '#fff3c0'); } s.flat(circle(x, y, 8), WHITE);
    s.at(238, 94, 1, -.05, 1, () => { s.shape(box(-39, -24, 78, 46, 2), '#fff0a8', { ink: .7 }); write(s, 'follow', 0, -12, 10, '#2a2733', .56); write(s, 'that one', 1, 2, 8.6, '#2a2733', .5); s.line('M24 14L-24 14M-15 9L-24 14L-15 19', .7, RED); s.flat(box(-10, -28, 20, 8, 1), '#cfe0ee'); });
    paperCrown(s, w * .4 + 2, f - 96, 1.35, .05); return { lamps: [[x, y, '#fff3c0', 8]] };
  },
  // Somebody has drawn the road the wise men take through the ship.
  gallery(s, w, h) {
    s.at(192, 200, 1, -.035, 1, () => {
      s.shape(box(-62, -48, 124, 96, 2), '#fffaf0', { ink: .8 }); s.shape('M-52 20C-56 -6 -48 -10 -40 -10L30 -10C50 -8 56 4 50 16C46 28 30 32 10 32L-44 32Q-50 30 -52 20Z', '#e8eef8', { ink: .6, inkColor: '#4a6fb0' }); s.shape('M-34 -10Q-10 -34 16 -10Z', '#cdeccb', { ink: .55, inkColor: '#4a6fb0' }); s.shape('M23 -9L23 -20L31 -29L39 -20L39 -9Z', '#fff0c8', { ink: .55, inkColor: '#4a6fb0' }); s.line('M31 -30L31 -40M27.5 -36.5L34.5 -36.5', .6, '#c98a26');
      for (const [a, b] of [[40, 8], [-42, 21], [2, 6], [-22, 6]]) s.shape(box(a - 6, b - 5, 12, 10, 1), WHITE, { ink: .4, inkColor: '#4a6fb0' }); const road = 'M40 8C34 26 -10 32 -42 21C-30 26 -8 22 2 6C-4 -2 -16 0 -22 6C-26 -4 -20 -14 -8 -18C6 -20 20 -4 31 -14'; for (const L of s.layers) if (L.setLineDash) L.setLineDash([4.6, 4.2]); s.line(road, .85, RED); for (const L of s.layers) if (L.setLineDash) L.setLineDash([]);
      s.shape(star(31, -15, 7.5, .46), '#ffd65c', { ink: .45 }); [[45, 1, PURPLE], [51, 9, GREEN], [44, 15, RED]].forEach(([a, b, c]) => s.shape(circle(a, b, 3.2), c, { ink: .36 })); write(s, 'to the crib', -10, 41, 6.6, '#2a2733', .4);
      for (const a of [-54, 54]) s.shape(circle(a, -42, 3), RED, { ink: .4 });
    }); return {};
  },
  // Crowns cost a strip of paper each.
  workshop(s, w, h) {
    const f = h - FLOOR, y = f - 88; s.shape(`M96 ${y}L94 ${y - 24}L106 ${y - 13}L118 ${y - 26}L130 ${y - 13}L142 ${y - 26}L154 ${y - 13}L166 ${y - 25}L166 ${y}Z`, '#ffd65c', { ink: .8 }); s.mark(`M97 ${y - 5}L164 ${y - 5}`, RED, .8); for (const a of [106, 130, 154]) s.shape(circle(a, y - 9.5, 2), BLUE, { ink: .3 }); paperCrown(s, 204, y, 1.05, .04, '#ffd65c', GREEN); return {};
  },
  // Three crowns on their way over the dome, behind the star, towards the chapel.
  hull(s, P) {
    const G = P.by.garden, c = G.x + G.w / 2, top = q => G.y + 14 + q * q / 5200, lamps = []; [[-430, 0, -.13], [-120, 1, -.02], [190, 2, .07]].forEach(([q, i, a]) => { crown(s, c + q, top(q) - 12, 2.35, i, a); lamps.push([c + q, top(q) - 14, KIND[i].gem, 4]); });
    const x = c + 560, y = G.y - 178; s.shape(`M${x - 6} ${y - 34}Q${x - 190} ${y - 96} ${x - 330} ${y - 40}Q${x - 200} ${y - 62} ${x - 150} ${y - 34}Q${x - 220} ${y - 30} ${x - 262} ${y + 6}Q${x - 130} ${y - 16} ${x - 6} ${y + 34}Z`, '#ffe9a0', { ink: .8 }); guide(s, x, y, 112, 1.5); s.shape(circle(x, y, 30), '#fff6d0', { ink: 1 }); lamps.push([x, y, '#ffe07a', 13]);
    return { lamps };
  },
};
