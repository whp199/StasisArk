// New Year: the year in gold round a clock that says five to twelve, and beside the window
// everybody's word for the year that begins. Hangs over the Christmas things and leaves them be.

import { WHITE, box, circle, star, twinkle, petals, dice, mix, write } from '../sketch.js';
import { FLOOR } from '../parts.js';

const INK_ = '#1b1a22', GOLD = '#ffcb45', RED = '#d8434a', PINK = '#ff9db8', PARTY = ['#e2584f', '#ffd65c', '#5aa6e8', '#7cc7a4', '#c9b0ec', '#ff9db8'], PAPER = ['#fff0a8', '#ffd3cb', '#bfe3ff', '#cdeccb', '#e4d5fb', '#ffe0b8'];

// ---- figures ----------------------------------------------------------------------------
// Round ones without corners, in a unit box, so that they can be balloons as well as bulbs on a sign.
const DIGIT = {
  0: 'M.5 0C-.12 0 -.12 1 .5 1C1.12 1 1.12 0 .5 0Z', 1: 'M.14 .26L.6 0L.6 1', 2: 'M.04 .27C.04 -.09 .96 -.09 .94 .28C.93 .54 .28 .68 .05 1L.98 1', 3: 'M.06 .1C.36 -.06 .94 -.04 .9 .26C.87 .46 .6 .47 .42 .47C.66 .47 .99 .5 .96 .75C.92 1.06 .34 1.06 .04 .9',
  4: 'M.74 1L.74 0L.02 .68L1 .68', 5: 'M.9 0L.2 0L.12 .44C.42 .32 .98 .36 .95 .7C.9 1.08 .3 1.06 .04 .9', 6: 'M.84 .03C.3 .06 .02 .4 .02 .7C.04 1.1 .96 1.1 .96 .7C.96 .34 .2 .34 .04 .66', 7: 'M.04 0L.96 0C.72 .3 .46 .62 .4 1',
  8: 'M.5 .46C.02 .42 .06 0 .5 0C.94 0 .98 .42 .5 .46C-.1 .5 -.1 1 .5 1C1.1 1 1.1 .5 .5 .46Z', 9: 'M.96 .34C.8 .66 .04 .66 .04 .3C.04 -.1 .96 -.1 .98 .3C.98 .6 .7 .96 .16 .98', '*': 'M.5 .04L.62 .36L.96 .38L.7 .6L.79 .94L.5 .75L.21 .94L.3 .6L.04 .38L.38 .36Z',
};
const fit = (d, x, y, w, h) => { let i = 0; return d.replace(/-?\d*\.?\d+/g, v => `${(i++ % 2 ? y + v * h : x + v * w).toFixed(1)} `); };
const figures = o => (/^\d{4}$/.test(o.year) ? [...String(o.year)] : [...'****']);                    // no year told: stars
// A figure of golden foil, its middle at (x, y). `fat` is how much air there is in it.
function balloon(s, n, x, y, w, h, fat, c = GOLD) {
  const at = q => fit(DIGIT[n], x - w / 2 + q * fat, y - h / 2 + q * fat, w, h), k = fat / s.lineWidth;
  s.tube(at(0), fat, c, { ink: 1.05 }); s.mark(at(.24), mix(c, '#b4631a', .34), k * .17); s.mark(at(-.2), '#fff4c4', k * .15);
}

// ---- paper --------------------------------------------------------------------------------
// A streamer somebody has thrown: tight at the top, wider where it swings free.
function streamer(s, x, y, len, c, { amp = 10, turn = 21, lean = 0, start = 0 } = {}) {
  const n = Math.max(10, Math.round(len / 3)); let d = ''; for (let i = 0; i <= n; i++) { const t = i / n, a = start + t * len / turn * 6.283, q = amp * (.4 + .6 * t); d += `${i ? 'L' : 'M'}${(x + lean * t + Math.sin(a) * q).toFixed(1)} ${(y + len * t + Math.cos(a) * q * .42).toFixed(1)}`; }
  s.tube(d, 5.4, c, { ink: .42 });
}
function confetti(s, x0, x1, y0, y1, n, seed) { const r = dice(seed); for (let i = 0; i < n; i++) { const x = x0 + r() * (x1 - x0), y = y0 + r() * (y1 - y0), q = 2 + r() * 1.8; s.flat(i % 3 ? circle(x, y, q) : `M${x} ${y}l${q * 2.2} ${q * .8}l${-q * .7} ${q * 1.7}l${-q * 2.2} ${-q * .8}Z`, PARTY[i % 6]); } }
// The hat for the evening. (0,0) is the middle of its brim.
export function partyHat(s, x, y, k = 1, a = 0, c = '#5aa6e8', c2 = '#ffd65c') {
  s.at(x, y, k, a, 1, () => { const d = 'M-15 0L0 -40L15 0Q0 6 -15 0Z'; s.shape(d, c, { ink: 0 }); s.clip(d, () => { for (const q of [-4, -17, -30]) s.flat(`M-20 ${q + 5}L20 ${q - 5}L20 ${q - 11}L-20 ${q - 1}Z`, c2); }); s.shape(d, null, { ink: .75, cover: false }); s.shape(petals(0, -41, 7.5, 4, 8, .2), RED, { ink: .5 }); });
}
const known = t => /^[A-Z0-9!?.,+'&♥★ -]*$/.test(t.toUpperCase()), font = h => `600 ${h * 1.42}px Mali, 'Noto Sans CJK JP', 'Noto Sans', sans-serif`;
const wide = (s, t, h) => { if (known(t)) return Math.max(0, t.length * .965 - .245) * h; s.ink.save(); s.ink.font = font(h); const q = s.ink.measureText(t).width; s.ink.restore(); return q; };
// Our own alphabet where it has the letters, and otherwise the word in one piece, as it was written.
function say(s, t, x, y, h, c) { if (known(t)) return write(s, t, x, y, h, c, Math.max(1.5, h * .19) / s.lineWidth); const i = s.ink; i.save(); i.font = font(h); i.textAlign = 'center'; i.textBaseline = 'middle'; i.fillStyle = c; i.fillText(t, x, y + h * .06); i.restore(); }
// Long ones take two lines: broken between two words if there is a gap, or else in the middle.
function lines(t) { if (t.length <= 13) return [t]; const m = t.length / 2, gap = [...t].map((ch, i) => (ch === ' ' ? i : -1)).filter(i => i > 0).sort((a, b) => Math.abs(a - m) - Math.abs(b - m))[0]; return gap && Math.max(gap, t.length - gap) < 17 ? [t.slice(0, gap), t.slice(gap + 1)] : [t.slice(0, Math.ceil(m)) + '-', t.slice(Math.ceil(m))]; }

// The words are folded over strings on the wall beside the great window, and the letters are as
// large as all of them together allow. The strings end where the window begins; only a full set
// of long wishes needs more room and runs on across its edge. Where Christmas cards hang, the words
// hang under them, and what is left over goes on one string above.
function wall(s, w, f, words, year, cards) {
  const A = f - 118, left = 8, top = 47, low = f - 132, edge = (y, q) => { const t = (1 - Math.sqrt(Math.max(0, 1 - 4 * (A - y) / (3 * A + 174)))) / 2, x = w * (.19 + .62 * t * t * (3 - 2 * t)) - 4; return x + q * Math.max(0, w * .312 - x); };
  const notes = [{ t: words.length ? ['our words'] : ['your word', `for ${year}?`], head: true }, ...words.map((t, i) => ({ t: lines(t), c: PAPER[i % 6] })), ...Array.from({ length: Math.max(0, 8 - words.length) }, (_, i) => ({ t: [''], c: PAPER[(i + words.length) % 6] }))]; for (const n of notes) n.u = Math.max(...n.t.map(t => wide(s, t, 10) / 10));
  const lay = (h, q, under) => {
    const rest = [...notes], rows = [], end = y => Math.min(edge(y, q), under && y > 157 ? 232 : w), hang = (y, most) => {
      const row = []; let x = left, H = h + 6.5; for (let i = 0; i < rest.length;) { const n = rest[i], W = Math.max(n.head ? 0 : 32, n.u * h) + 9, tall = Math.max(H, n.t.length * h * 1.34 + 4.5); if (tall <= most && (x + W <= end(y + tall) || !row.length)) { H = tall; row.push({ ...n, x, W }); x += W + 3; rest.splice(i, 1); } else i++; }
      if (row.length) rows.push({ y, H, row, to: end(y + 3), spare: Math.max(0, end(y + H) - x + 3) }); return y + H + 2.6;
    };
    let y = under ? 122 : top; if (under) { while (rest.length && y + h + 6.5 <= low + 2) y = hang(y, low + 2 - y); if (rest.length) hang(43, 17); return { rows, h, q, fits: !rest.length }; }
    while (rest.length) y = hang(y, 999); return { rows, h, q, fits: y - 2.6 <= low };
  };
  let best; for (const [q, least, under] of [...(cards ? [[0, 8.6, true], [.5, 8.2, true], [1, 6.2, true]] : []), [0, 8.2], [.5, 8.2], [1, 4.5]]) { for (let h = 11.5; h >= least && !best?.fits; h -= .1) best = lay(h, q, under); if (best.fits) { best.under = under; break; } }
  const { rows, h, q, under } = best, r = dice(97), last = rows[rows.length - 1], end = last.row[last.row.length - 1];
  for (const { y, H, row, to, spare } of rows) {
    s.line(`M2 ${y + 3}Q${to / 2} ${y + 8} ${to + 4} ${y + 1}`, .34, '#8a5a3a'); const more = Math.min(12, spare / row.length);
    row.forEach((n, j) => s.at(n.x + more * (j + .5) + n.W / 2, y + H / 2, 1, (r() - .5) * .05, 1, () => { s.shape(box(-n.W / 2, -H / 2, n.W, H, 2), n.head ? WHITE : n.c, { ink: .48 }); n.t.forEach((t, i) => say(s, t, 0, (i - (n.t.length - 1) / 2) * h * 1.32 + .4, h, n.head ? RED : '#2a2733')); }));
  }
  if (!words.length) s.at(Math.min(end.x + end.W + 24, edge(last.y + 20, 0) - 8), last.y + 12, 1, .35, 1, () => { s.line('M0 -12Q-6 -4 0 0', .3, '#8a5a3a'); s.shape('M-3.4 4L3.4 4L3.4 32L0 41L-3.4 32Z', '#ffd65c', { ink: .5 }); s.shape(box(-3.4, 0, 6.8, 6, 1), PINK, { ink: .4 }); s.flat('M-1.4 37L1.4 37L0 41Z', '#26242e'); });       // a pencil on a string
  return { hot: under ? [2, 118, edge(140, q) - 2, low - 114] : [2, top - 6, edge(top + 20, q) - 2, last.y + last.H - top + 12], far: q > 0 };
}

// Five to twelve, whenever one looks: it is the minute everybody waits for. On New Year's Day both hands have reached the star.
function clock(s, x, y, r, struck) {
  for (const q of [-1, 1]) s.line(`M${x + q * 9} ${y - r - 14}L${x + q * 5} ${y - r + 2}`, .55, '#ffe9b0'); s.shape(circle(x, y, r), RED, { ink: 1.05 }); s.shape(circle(x, y, r * .81), WHITE, { ink: .6 });
  for (let i = 1; i < 12; i++) { const a = i / 12 * 6.283 - 1.571, q = i % 3 ? .7 : .62; s.line(`M${x + Math.cos(a) * r * q} ${y + Math.sin(a) * r * q}L${x + Math.cos(a) * r * .74} ${y + Math.sin(a) * r * .74}`, i % 3 ? .4 : .8); } const twelve = (up, k) => s.shape(star(x, y - r * up, r * k, .48), GOLD, { ink: .4 }); if (!struck) twelve(.6, .19);
  s.pen([[x, y], [x - (struck ? 0 : r * .02), y - r * .36]], 1.5, 1.1); s.pen([[x, y], struck ? [x, y - r * .5] : [x - r * .32, y - r * .56]], 1.1, .7); s.shape(circle(x, y, r * .075), RED, { ink: .5 }); if (struck) twelve(.55, .25);
}

// ---- things to eat ----------------------------------------------------------------------
const ring = (x, y, R, r) => `${circle(x, y, R)}M${x - r} ${y}A${r} ${r} 0 1 1 ${x + r} ${y}A${r} ${r} 0 1 1 ${x - r} ${y}Z`;
const sprinkles = (s, at, seed) => { const r = dice(seed), by = PARTY.map(() => ''); at.forEach(([x, y], i) => { const a = r() * 3.14; by[i % 6] += `M${(x - Math.cos(a) * 2.3).toFixed(1)} ${(y - Math.sin(a) * 2.3).toFixed(1)}l${(Math.cos(a) * 4.6).toFixed(1)} ${(Math.sin(a) * 4.6).toFixed(1)}`; }); by.forEach((d, i) => d && s.line(d, .5, ['#e2584f', '#fff7d6', '#3f86d8', '#4aa365', '#8261cf', '#ffd65c'][i])); };
// One that lies on a plate, seen a little from above.
function doughnut(s, x, y, k, icing, seed) {
  s.at(x, y, k, 0, 1, () => {
    s.shape('M-20 -8C-22 4 -10 9 0 9C10 9 22 4 20 -8C18 -17 -18 -17 -20 -8Z', '#d9964a', { ink: .75 }); s.shape('M-18 -8C-18 -17 18 -17 18 -8C18 -2 14 3 11 0C8 -3 6 4 2 3C-2 2 -3 -1 -7 2C-11 5 -18 0 -18 -8Z', icing, { ink: .5 }); s.shape('M-6 -9C-5 -12 5 -12 6 -9C5 -6 -5 -6 -6 -9Z', '#a8682a', { ink: .45 });
    const r = dice(seed); sprinkles(s, Array.from({ length: 10 }, (_, i) => { const a = i / 10 * 6.283 + r() * .3; return [Math.cos(a) * 12, -8 + Math.sin(a) * 5.4]; }), seed);
  });
}
// What the cake of a birthday, or of the ark's own, hides on the coffee machine: its size there, and its edge as seen from its foot.
const CAKE = {
  birthday: [.64, [[-52, -20], [52, -20], [52, -47], [36, -47], [36, -78], [27, -79], [27, -101], [22, -109], [-22, -109], [-27, -101], [-27, -79], [-36, -78], [-36, -47], [-52, -47]]],
  ark: [.54, [[-70, -30], [82, -30], [73, -44], [62, -51], [62, -73], [58, -80], [54, -72], [50, -76], [46, -84], [42, -76], [42, -56], [37, -64], [29, -72], [16, -76], [16, -96], [11, -106], [6, -96], [6, -76], [-4, -73], [-14, -64], [-19, -54], [-19, -78], [-23, -85], [-46, -90], [-56, -89], [-57, -74], [-66, -68]]],
};
function glass(s, x, y, c, lean) { s.pen([[x + 1, y - 6], [x + lean, y - 38]], 1, 1, RED); s.shape(`M${x - 8} ${y - 25}L${x + 8} ${y - 25}L${x + 6} ${y}L${x - 6} ${y}Z`, '#e9f6fb', { ink: 0 }); s.flat(`M${x - 7.4} ${y - 19}L${x + 7.4} ${y - 19}L${x + 6} ${y - 1}L${x - 6} ${y - 1}Z`, c); s.shape(`M${x - 8} ${y - 25}L${x + 8} ${y - 25}L${x + 6} ${y}L${x - 6} ${y}Z`, null, { ink: .55, cover: false }); for (const [a, b] of [[-3, -7], [2, -13], [-2, -16]]) s.flat(circle(x + a, y + b, 1.5), WHITE); }
const lemon = (s, x, y, r) => { s.shape(circle(x, y, r), '#ffd93b', { ink: .4 }); s.flat(circle(x, y, r * .74), '#fff3a8'); let d = ''; for (let i = 0; i < 3; i++) { const a = i / 3 * 3.14 + .3; d += `M${x - Math.cos(a) * r * .7} ${y - Math.sin(a) * r * .7}L${x + Math.cos(a) * r * .7} ${y + Math.sin(a) * r * .7}`; } s.mark(d, '#ffd93b', .4); };

export const newyear = {
  lounge(s, w, h, o) {
    const f = h - FLOOR, c = w / 2, y = 91, n = figures(o), r = dice(5), words = (o.words || []).map(t => String(t).trim()).filter(Boolean).slice(0, 16);
    for (const [x, len, k, lean] of [[326, 74, 2, -8], [708, 104, 0, 6], [736, 58, 1, 4], [764, 88, 3, 0], [794, 132, 5, -4]]) streamer(s, x, 30, len, PARTY[k], { lean, start: r() * 6 });
    const said = wall(s, w, f, words, o.year || 'the new year', o.cards?.length);
    // The last figure of the old year has got out and drifts away among the stars.
    if (n[3] !== '*' && !said.far) s.at(292, 132, 1, -.5, 1, () => { s.pen([[2, 20], [-6, 30], [6, 38], [-2, 50]], .4, .3, '#ffe9b0'); balloon(s, String(o.year - 1).slice(-1), 0, 0, 17, 27, 9.5, '#e3b04e'); });
    // The new one, round the clock: "20 (clock) 27".
    [-150, -86, 86, 150].forEach((dx, i) => { const x = c + dx + (i < 2 ? -4 : 4), b = y + (i % 2 ? 3 : -2); s.pen((i < 2 ? o.magi : o.looks?.includes('ark')) ? [[x, b + 44], [x + 4, b + 49], [x - 2, b + 55]] : [[x, b + 44], [x + 5, b + 62], [x - 4, b + 82], [x + 2, f - 126]], .42, .36, '#ffe9b0'); balloon(s, n[i], x, b, 37, 68, 19); }); clock(s, c, y, 45, /-01-01$/.test(o.date));
    partyHat(s, 166, f - 98, .74, .14); for (const [x, y, len, k, a] of [[250, f - 60, 60, 1, 1.2], [776, f - 62, 66, 5, 2.6]]) streamer(s, x, y, len, PARTY[k], { start: a }); confetti(s, 208, 806, f + 8, h - 8, 34, 11);
    return { hot: { words: said.hot } };
  },
  // The porthole has been iced, and somebody has tried a bite. Lemonade with bubbles for everybody, and twelve grapes, one for every stroke of the clock.
  galley(s, w, h, o) {
    const f = h - FLOOR, X = 116, Y = 82, wave = (R, a, n, back) => { let d = ''; for (let i = 0; i <= n * 6; i++) { const t = i / (n * 6) * 6.283 * (back ? -1 : 1), q = R + Math.sin(t * n) * a + Math.sin(t * 3 + 1) * a * .5; d += `${i ? 'L' : 'M'}${(X + Math.cos(t) * q).toFixed(1)} ${(Y + Math.sin(t) * q).toFixed(1)}`; } return d + 'Z'; };
    const day = ['birthday', 'ark'].find(k => o.looks?.includes(k)), dough = () => {
      s.shape(ring(X, Y, 64, 42), '#dc9a50', { ink: .95 }); s.shape(wave(57.5, 2.2, 13) + wave(46.5, 1.3, 11, true), PINK, { ink: .6 }); s.mark(`M${X - 51} ${Y - 14}Q${X - 44} ${Y - 38} ${X - 24} ${Y - 48}`, '#ffe3ea', 1); const r = dice(21), at = Array.from({ length: 34 }, (_, i) => { const a = i / 34 * 6.283 + r() * .12, q = 49 + r() * 6.5; return [X + Math.cos(a) * q, Y + Math.sin(a) * q]; }); sprinkles(s, at, 8);
    };
    if (day) { const [k, edge] = CAKE[day]; s.clip(`M-9 -9L600 -9L600 400L-9 400ZM${edge.map(([a, b]) => `${77 + a * k} ${f - 150 + b * k}`).join('L')}Z`, dough); } else dough();
    // The bite goes down to the metal, and the crumbs tell where it was.
    const bite = [[-.66, 63], [-.42, 58], [-.17, 63]].map(([a, q]) => circle(X + Math.cos(a) * q, Y + Math.sin(a) * q, 11.5)); s.clip(circle(X, Y, 64.6), () => { for (const d of bite) s.shape(d, '#f3dcc0', { ink: 1.5 }); }); for (const d of bite) s.shape(d, '#f3dcc0', { ink: 0 }); s.clip(bite.join(''), () => { s.shape(circle(X, Y, 57), '#d9d3c4', { ink: .8 }); s.flat(circle(X + 47, Y - 20, 2.4), '#a79f8c'); }); for (const [a, b, q] of [[66, 12, 2], [72, 20, 1.6], [64, 26, 2.2], [70, 33, 1.5]]) s.flat(circle(X + a, Y + b, q), '#c98438');
    s.line('M120 0L120 20', .6); s.shape('M100 38L110 18L130 18L140 38Z', '#ffd65c', { ink: .7 });                                     // the lamp hangs before it
    for (const [x, len, k, lean] of [[16, 88, 0, 4], [190, 34, 4, 0], [394, 40, 2, 3], [494, 118, 3, -5]]) streamer(s, x, 0, len, PARTY[k], { lean, start: x });
    // The doughnuts stand on the coffee machine. When a birthday cake needs that place, they are piled up where the grapes were.
    if (day) { s.shape(`M113 ${f - 92}C113 ${f - 95} 149 ${f - 95} 149 ${f - 92}C147 ${f - 89} 115 ${f - 89} 113 ${f - 92}Z`, WHITE, { ink: .5 }); doughnut(s, 131, f - 98, .76, '#8a4a2a', 3); doughnut(s, 132, f - 109, .76, PINK, 4); doughnut(s, 130, f - 120, .76, '#a7e0c0', 6); }
    else {
      s.shape('M42 173C42 168 112 168 112 173C108 179 46 179 42 173Z', WHITE, { ink: .6 }); doughnut(s, 61, 169, .86, '#8a4a2a', 3); doughnut(s, 94, 169, .86, PINK, 4); doughnut(s, 77, 153, .9, '#a7e0c0', 6);
      s.shape(`M113 ${f - 104}L143 ${f - 104}Q141 ${f - 91} 128 ${f - 90}Q115 ${f - 91} 113 ${f - 104}Z`, WHITE, { ink: .6 }); for (const [x, y] of [[118, -107], [125, -108], [132, -107], [139, -107], [121, -113], [128, -114], [135, -113], [124, -119], [131, -120], [138, -118], [117, -112], [128, -108]]) s.shape(circle(x, f + y, 3.9), '#a9d36a', { ink: .34 });
    }
    // on the fridge, where Chonk cannot get at it
    const x = 414, y = f - 196; s.shape(box(x - 24, y - 7, 48, 8, 2), '#b97b45', { ink: .6 }); const jar = `M${x - 20} ${y - 8}L${x - 23} ${y - 54}Q${x - 23} ${y - 62} ${x - 15} ${y - 62}L${x + 15} ${y - 62}Q${x + 23} ${y - 62} ${x + 23} ${y - 54}L${x + 20} ${y - 8}Z`; s.shape(jar, '#eaf6fb', { ink: 0 }); s.clip(jar, () => { s.flat(`M${x - 30} ${y - 48}Q${x - 14} ${y - 52} ${x} ${y - 48}T${x + 30} ${y - 48}L${x + 30} ${y}L${x - 30} ${y}Z`, '#ff9fb4'); });
    lemon(s, x - 9, y - 37, 7.5); lemon(s, x + 9, y - 21, 7.5); s.shape(`M${x - 13} ${y - 17}C${x - 15} ${y - 25} ${x - 4} ${y - 26} ${x - 4} ${y - 18}C${x - 5} ${y - 13} ${x - 11} ${y - 11} ${x - 13} ${y - 17}Z`, '#e2384f', { ink: .4 }); for (const [a, b, q] of [[8, -40, 2.6], [1, -28, 2], [-15, -27, 1.6], [15, -34, 1.7], [2, -14, 1.9]]) s.shape(circle(x + a, y + b, q), WHITE, { ink: .2, inkColor: '#d86a80' });
    s.shape(jar, null, { ink: .8, cover: false }); s.mark(`M${x - 17} ${y - 20}L${x - 18} ${y - 46}`, WHITE, .8); s.shape(box(x - 19, y - 69, 38, 8, 3), '#b97b45', { ink: .6 }); s.shape(circle(x, y - 71, 4), RED, { ink: .5 }); s.shape(box(x - 3.5, y - 13, 7, 6, 2), '#c9ccd8', { ink: .5 }); glass(s, x + 38, y, '#ffb3c2', 7); glass(s, x + 56, y, '#ffe07a', -5);
    for (const [a, b, q] of [[22, -82, 4], [34, -70, 2.6], [44, -92, 5], [30, -104, 3], [56, -76, 3.2], [60, -110, 4.4], [16, -100, 2.6]]) s.shape(circle(x + a, y + b, q), '#fff2f5', { ink: .34, inkColor: '#d86a80' }); return {};
  },
  garden(s, w, h, o) {
    const c = w / 2, r = dice(41), lamps = [];
    // pennants from one side of the dome to the other
    const at = [[.13, 118], [.31, 58], [.5, 40], [.69, 58], [.87, 118]].map(([a, b]) => [w * a, b]); let k = 0; for (let i = 0; i < 4; i++) { const [x0, y0] = at[i], [x1, y1] = at[i + 1], sag = 30; s.line(`M${x0} ${y0}Q${(x0 + x1) / 2} ${(y0 + y1) / 2 + sag * 2} ${x1} ${y1}`, .5, o.night ? '#e9dcbc' : INK_); for (let j = 0; j < 8; j++) { const t = (j + .5) / 8, x = x0 + (x1 - x0) * t, y = y0 + (y1 - y0) * t + sag * 4 * t * (1 - t); s.at(x, y, 1, ((y1 - y0) + sag * 4 * (1 - 2 * t)) / (x1 - x0), 1, () => s.shape('M-13 0L13 0L0 27Z', PARTY[k++ % 6], { ink: .6 })); } }
    // what was thrown stayed in the trees
    for (const [i, x, y, len] of [[0, 230, 128, 78], [1, 470, 140, 86], [2, 648, 120, 92], [4, 816, 132, 78], [5, 846, 116, 98], [3, 1226, 134, 84], [0, 1400, 124, 96], [2, 1428, 138, 70], [1, 1612, 122, 90], [5, 1806, 132, 82]]) streamer(s, x, y, len, PARTY[i], { amp: 12, turn: 26, start: r() * 6, lean: (r() - .5) * 16 });
    // sparklers in the ground
    for (const [dx, y] of [[-560, 76], [-462, 96], [-350, 82], [-258, 100], [-170, 84], [172, 92], [262, 76], [512, 88], [860, 92]]) { const x = c + dx, b = h - y; s.line(`M${x} ${h - 12}L${x + 2} ${b}`, .55, '#8a8ea0'); let d = '', e = ''; for (let i = 0; i < 13; i++) { const a = i / 13 * 6.283 + r() * .3, q = 13 + r() * 11; d += `M${(x + 2 + Math.cos(a) * 5).toFixed(1)} ${(b + Math.sin(a) * 5).toFixed(1)}L${(x + 2 + Math.cos(a) * q).toFixed(1)} ${(b + Math.sin(a) * q).toFixed(1)}`; if (i % 3 === 0) e += twinkle(x + 2 + Math.cos(a) * (q + 5), b + Math.sin(a) * (q + 5), 4.5); } s.line(d, .5, o.night ? '#ffd65c' : '#f0a030'); s.flat(e, o.night ? '#fff3c4' : '#ffb52e'); s.flat(circle(x + 2, b, 4.5), '#fffbe0'); lamps.push([x + 2, b, '#ffd98a', 3]); }
    // the snowman is ready too
    const x = w * .72, y = h - 14; partyHat(s, x + 4, y - 130, 1.05, .2, RED, WHITE); s.shape(`M${x - 5} ${y - 100}L${x - 38} ${y - 109}L${x - 40} ${y - 100}L${x - 6} ${y - 95}Z`, '#5aa6e8', { ink: .5 }); s.mark(`M${x - 14} ${y - 102}l-1 6M${x - 23} ${y - 104}l-1 6M${x - 32} ${y - 107}l-1 6`, '#ffd65c', .9); s.shape(circle(x - 43, y - 102, 7), '#5aa6e8', { ink: .5 }); s.shape(circle(x - 43, y - 102, 2.6), '#ffd65c', { ink: .35 });
    // rockets, and good advice
    const X = w * .792; for (const [a, b, q] of [[-22, -.16, PARTY[0]], [-1, .03, PARTY[2]], [19, .17, PARTY[4]]]) s.at(X + a, y - 34, 1.15, b, 1, () => { s.line('M0 0L0 -22', .7, '#8a5a3a'); s.shape(box(-6.5, -60, 13, 38, 2), q, { ink: .6 }); s.shape('M-10 -59L10 -59L0 -77Z', '#ffd65c', { ink: .6 }); s.flat(star(0, -41, 5.4), WHITE); }); s.shape(box(X - 40, y - 42, 80, 46, 3), '#c98b52', { ink: .8 }); s.line(`M${X - 40} ${y - 20}l80 0`, .4, '#7a5236');
    s.at(X + 93, y, 1, .03, 1, () => { s.shape(box(-4, -52, 8, 56, 1), '#8a5a3a', { ink: .6 }); s.shape(box(-48, -87, 96, 48, 3), WHITE, { ink: .8 }); say(s, 'not under', 0, -73, 10.4, RED); say(s, 'the glass', 0, -54, 10.4, RED); });
    return { lamps, taken: [[1640, 1800]] };
  },
  // It is a ship after all: she counts down.
  bridge(s, w, h) {
    const f = h - FLOOR, x0 = 38, x1 = w - 44, y0 = 74, y1 = 98, at = t => [x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + 26 * t * (1 - t)]; s.line(`M${x0 - 8} ${y0}Q${(x0 + x1) / 2} ${(y0 + y1) / 2 + 13} ${x1 + 6} ${y1}`, .5, '#ffe9b0'); const r = dice(19);
    for (let i = 0; i <= 10; i++) { const [x, y] = at((i + .5) / 11); s.at(x, y, 1, (r() - .5) * .14, 1, () => { if (i === 10) { s.shape(star(0, 17, 21, .5), GOLD, { ink: .75 }); return; } s.shape(box(-14, -1, 28, 34, 2), PAPER[i % 6], { ink: .65 }); say(s, String(10 - i), 0, 16, 17, i > 6 ? RED : '#2a2733'); }); }
    partyHat(s, w * .4 + 4, f - 97, 1.05, .1, '#8261cf', '#ffd65c'); for (const [x, len, k] of [[w * .4 - 40, 64, 1], [w * .4 + 42, 52, 3]]) streamer(s, x, f - 60, len, PARTY[k], { start: x, amp: 7, turn: 16 }); return {};
  },
  // A new book lies on the reading chair, and nobody has written in it yet.
  library(s, w, h, o) {
    const f = h - FLOOR; s.at(236, f - 17, 1, -.06, 1, () => {
      s.shape('M-37 0L-39 -46L39 -46L37 0Z', '#b4363a', { ink: .8 }); s.shape('M0 -4C-10 -10 -24 -9 -34 -5L-35 -47C-24 -51 -10 -52 0 -45C10 -52 24 -51 35 -47L34 -5C24 -9 10 -10 0 -4Z', WHITE, { ink: .7 }); s.line('M0 -45L0 -4', .5); say(s, o.year ? String(o.year) : 'new', -17.5, -32, 8.5, '#b4363a'); s.mark('M8 -36l20 -2M8 -28l20 -2M8 -20l20 -2M-28 -20l20 2', '#d9e2ee', .4);
      s.shape('M4 -1L10 -1L9 13L6 10L3 13Z', '#ffd65c', { ink: .45 }); s.pen([[26, -4], [40, -34]], .9, .3, '#5aa6e8');
    });
    for (const [x, len, k] of [[14, 70, 0], [182, 44, 1], [302, 58, 2]]) if (k !== 1 || !o.looks?.includes('birthday')) streamer(s, x, h * .47 + 16, len, PARTY[k], { start: x, amp: 7, turn: 17 }); return {};      // a balloon floats in the middle one's place on a birthday
  },
  radio(s, w, h) { const f = h - FLOOR; partyHat(s, 38, f - 92, .62, -.12, '#7cc7a4', RED); partyHat(s, w - 34, f - 92, .62, .14, '#ffd65c', '#5aa6e8'); for (const [x, len, k] of [[12, 58, 5], [160, 62, 1], [w - 13, 60, 4]]) streamer(s, x, 8, len, PARTY[k], { start: x, amp: 7, turn: 17 }); return {}; },
  // On top of the dome, in bulbs, so that it can be read from the next planet.
  hull(s, P, o) {
    const G = P.by.garden, c = G.x + G.w / 2, top = G.y - 266, H = 176, W = 124, n = figures(o), lamps = [], steel = (d, q) => s.tube(d, q, '#8f9bb5', { ink: .75, cap: 'butt' });
    const bulbs = (d, gap) => { const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'), out = []; p.setAttribute('d', d); const l = p.getTotalLength(), m = Math.round(l / gap); for (let i = 0; i < m; i++) { const { x, y } = p.getPointAtLength(l * (i + .5) / m); if (out.every(([a, b]) => Math.hypot(a - x, b - y) > gap * .8)) out.push([x, y]); } return out; };
    for (const x of [-372, -186, 0, 186]) steel(`M${c + x} ${G.y + 14}L${c + x + 186} ${top + H + 22}M${c + x + 186} ${G.y + 14}L${c + x} ${top + H + 22}`, 6); for (const x of [-372, -186, 0, 186, 372]) steel(`M${c + x} ${top + 46}L${c + x} ${G.y + 44}`, 14); steel(`M${c - 404} ${top + H + 34}L${c + 404} ${top + H + 34}`, 14);
    n.forEach((q, i) => { const x = c + (i - 1.5) * 194 - W / 2, d = fit(DIGIT[q], x, top, W, H); s.tube(d, 54, '#fff0c4', { ink: 1.1 }); s.tube(d, 40, '#c8343c', { ink: .6 }); for (const [a, b] of bulbs(d, 37)) { s.shape(circle(a, b, 11), '#ffe27a', { ink: .55 }); lamps.push([a, b, '#ffd65c', 2.7]); } });
    return { lamps };
  },
};
