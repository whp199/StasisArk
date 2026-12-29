// The hull, and where every room sits in it. Cabins fill three decks, and what everybody
// shares lies between them and in the stern: the gallery with the Life Boat on its lower
// floor, the library, and in the keel under it the reactor. At the front of the lowest deck,
// in what was once the spare chamber, is the nursery. The Ark grows a segment when somebody
// needs a bed.

import { WHITE, box, circle, star, twinkle, dice, mix, write } from './sketch.js';
import { SEG } from './parts.js';
import { ogive } from './chapel.js';
import { trimHull } from './feasts.js';

export const DECKS = [[0, 350], [350, 400], [750, 350], [1100, 350]], DEPTH = 1450, KEEL = 400;
const GAP = 8, STERN = 408, BOW = 470, DOME = 330, TOWER = 268, NAVE = 408, AISLE = 516, CREAM = '#fff6e0', NAVY = '#2a3768', RED = '#e2584f', BRONZE = '#c9822f', SHADE = '#e9dcbc';

// seats: ordered ids. Returns rooms in world units; `x, y` is the inside corner of each.
export function plan(seats) {
  const n = Math.max(5, Math.ceil((seats.length + 2) / 3)), w = n * SEG, rooms = [];
  const beds = [...seats.slice(0, n - 1), 'captain', ...seats.slice(n - 1)];
  const put = (id, kind, x, y, rw, rh, extra) => rooms.push({ id, kind, x: x + GAP, y: y + GAP, w: rw - GAP * 2, h: rh - GAP * 2, ...extra });
  for (let i = 0; i < n * 3; i++) { const [y, h] = DECKS[[0, 2, 3][Math.floor(i / n)]], x = (i % n) * SEG; if (i === n * 3 - 1) put('nursery', 'nursery', x, y, SEG, h); else put(beds[i] ? `cabin:${beds[i]}` : `pod:${i}`, 'cabin', x, y, SEG, h, { owner: beds[i] || null, seed: i + 1 }); }
  const [y, h] = DECKS[1], work = SEG * (n - 4);
  put('lounge', 'lounge', 0, y, SEG * 2, h); put('galley', 'galley', SEG * 2, y, SEG, h); put('workshop', 'workshop', SEG * 3, y, work, h); put('cinema', 'cinema', SEG * 3 + work, y, SEG, h);
  put('radio', 'radio', -STERN, -TOWER, STERN, TOWER); put('gallery', 'gallery', -STERN, 0, STERN, 350); put('lifeboat', 'lifeboat', -STERN, 350, STERN, 400); put('library', 'library', -STERN, 750, STERN, 700); put('reactor', 'reactor', -STERN, DEPTH, STERN, KEEL);
  put('bridge', 'bridge', w, y, BOW, h);
  put('chapel', 'chapel', w - 386, -NAVE, AISLE, NAVE); rooms.push({ id: 'garden', kind: 'garden', x: 110, y: 6 - DOME, w: w - 552, h: DOME });
  return { rooms, segments: n, width: w, by: Object.fromEntries(rooms.map(r => [r.id, r])), bounds: { x: -720, y: -650, w: w + 1430, h: 2590 } };
}

const bolts = (s, x, y, x2, n) => { for (let i = 0; i < n; i++) s.flat(circle(x + (x2 - x) * i / (n - 1), y, 3.2), '#c9b88f'); };
const pane = (s, x, y, r, lit) => { s.shape(circle(x, y, r + 9), '#d9d3c4', { ink: .9 }); s.shape(circle(x, y, r), lit ? '#ffe08a' : '#26357a', { ink: .7 }); s.mark(`M${x - r * .5} ${y - r * .1}l${r * .32} ${-r * .44}`, WHITE, .8); };

export function hull(s, P, name = 'Stasis Ark', feast = null) {
  const w = P.width, L = -470, R = w + 640, K = DEPTH + 46, B = K + KEEL;
  // engines
  for (const [, y, k] of ENGINES) {
    s.shape(`M${L - 44} ${y - 48 * k}L${L + 80} ${y - 64 * k}L${L + 80} ${y + 64 * k}L${L - 44} ${y + 48 * k}C${L - 58} ${y + 20} ${L - 58} ${y - 20} ${L - 44} ${y - 48 * k}Z`, NAVY, { ink: 1.3 });
    for (const q of [10, 44]) s.line(`M${L + q} ${y - 56 * k}C${L + q - 12} ${y - 20} ${L + q - 12} ${y + 20} ${L + q} ${y + 56 * k}`, .7, '#8f9bb5');
  }
  // the radio tower with its dish
  s.pen([[-338, -290], [-338, -392]], 1.3, .8); s.shape(circle(-338, -404, 13), RED, { ink: .9 }); s.pen([[-296, -290], [-296, -350]], 1, .6); s.pen([[-150, -286], [-150, -330]], 1.6, 1.4); s.shape('M-222 -404C-222 -336-96 -314-62 -372Z', '#efe6d2', { ink: 1.1 }); s.pen([[-148, -376], [-122, -428]], .9, .6); s.shape(circle(-120, -433, 7), '#ffd65c', { ink: .7 });
  s.shape(`M-442 0L-436 -262Q-434 -300 -396 -300L-18 -300Q20 -300 24 -262L34 0Z`, CREAM, { ink: 1.4 }); s.flat('M-434 -284Q-430 -298 -398 -298L-16 -298Q14 -298 20 -284Z', RED);
  steeple(s, P.by.chapel);
  // her belly runs back to the keel, and in there is the reactor, deep down, where it may hum
  const body = `M${L + 62} -22L${w + 90} -28C${w + 430} -10 ${R} 380 ${R + 10} 700C${R - 16} 1160 ${w + 390} ${K - 10} ${w + 60} ${K}L560 ${K - 2}C330 ${K - 2} 176 ${K + 34} 128 ${K + 170}C94 ${K + 280} 96 ${B - 4} -10 ${B}L${L + 66} ${B - 2}C${L - 8} ${B - 10} ${L} 40 ${L + 62} -22Z`;
  s.shape(body, CREAM, { ink: 1.6 });
  s.clip(body, () => {
    s.flat(`M${L - 40} ${K - 150}L${w} ${K - 150}C${w + 260} ${K - 156} ${w + 420} ${K - 240} ${R + 40} ${K - 400}L${R + 40} ${B + 40}L${L - 40} ${B + 40}Z`, NAVY); s.flat(`M${L - 40} ${B - 26}L160 ${B - 26}L160 ${B + 40}L${L - 40} ${B + 40}Z`, RED);
    s.flat(`M${w - 20} 268C${w + 240} 262 ${w + 420} 300 ${R + 30} 420L${R + 30} 470C${w + 440} 344 ${w + 250} 308 ${w - 20} 312Z`, RED);
    const r = dice(77); for (let i = 0; i < 22; i++) { const x = w + 40 + r() * 520, y = 10 + r() * 1300; s.line(`M${x} ${y}l${30 + r() * 60} 0`, .3, '#d3c39a'); }
    s.scribble(w + 420, 1050, 200, 160, SHADE, { n: 9, width: 2.2 });
    bolts(s, w + 40, 2, w + 210, 6); bolts(s, w + 30, K - 164, w + 230, 7);
  });
  s.line(body, 1.6);
  // the nose
  s.shape(star(w + 236, 142, 62, .46), '#ffd65c', { ink: 1.1 }); pane(s, w + 92, 92, 22, true); pane(s, w + 92, 186, 22, false); pane(s, w + 376, 196, 20, true); pane(s, w + 548, 640, 26, true); pane(s, w + 556, 760, 20, false);
  const lines = sign(name), size = Math.min(96, 420 / lines.length / 1.35, ...lines.map(t => 470 / (t.length * .965))); lines.forEach((t, i) => write(s, t, w + 268 - i * 14, 872 + i * size * 1.42, size, NAVY, 3.1 * size / 90));
  pane(s, w + 86, 1246, 20, true); pane(s, w + 172, 1246, 20, true); pane(s, w + 258, 1228, 20, false);
  pane(s, 48, K + 74, 19, true); pane(s, 48, K + 138, 19, false);
  // two fins under her belly
  s.shape(`M${w * .27} ${K - 6}L${w * .2} ${K + 82}L${w * .42} ${K + 82}L${w * .4} ${K - 6}Z`, CREAM, { ink: 1.2 }); s.flat(`M${w * .213} ${K + 64}L${w * .417} ${K + 64}L${w * .42} ${K + 80}L${w * .202} ${K + 80}Z`, RED);
  s.shape(box(w * .62, K - 10, 280, 50, 22), '#e6dcc4', { ink: 1.1 }); for (const q of [40, 90, 140]) s.line(`M${w * .62 + q} ${K - 8}l0 46`, .5); s.shape(circle(w * .62 + 246, K + 15, 14), '#ffe08a', { ink: .8 });
  return trimHull(s, P, feast);
}
// The chapel stands on deck, across from the radio tower: a steep roof, a bell, a cross.
function steeple(s, r) {
  const { x, y, w, h } = r, c = x + w / 2, knee = y + h * .43, top = y - 58;
  s.shape(`M${x - 26} 0L${x - 26} ${knee - 6}L${x + w + 26} ${knee - 6}L${x + w + 26} 0Z`, CREAM, { ink: 1.3 }); for (const q of [-1, 1]) s.shape(`M${c + q * (w / 2 + 26)} 0L${c + q * (w / 2 + 26)} ${knee + 70}L${c + q * (w / 2 + 48)} ${knee + 96}L${c + q * (w / 2 + 52)} 0Z`, SHADE, { ink: 1 });
  s.shape(`M${x - 48} ${knee + 10}C${x + w * .1} ${y + h * .12} ${c - 74} ${y - 14} ${c} ${top}C${c + 74} ${y - 14} ${x + w * .9} ${y + h * .12} ${x + w + 48} ${knee + 10}L${x + w + 20} ${knee + 14}L${x - 20} ${knee + 14}Z`, NAVY, { ink: 1.3 });
  for (const q of [-1, 1]) s.line(`M${c + q * (w / 2 + 40)} ${knee - 4}C${c + q * w * .38} ${y + h * .1} ${c + q * 66} ${y - 12} ${c + q * 14} ${top + 12}`, .6, '#6f82c4');
  s.at(x, y, 1, 0, 1, () => s.line(ogive(w, h), 2.4));
  // the bell hangs in the open
  s.shape(box(c - 31, top - 66, 62, 74, 4), CREAM, { ink: 1.1 }); s.shape(`M${c - 19} ${top + 1}L${c - 19} ${top - 32}C${c - 19} ${top - 58} ${c + 19} ${top - 58} ${c + 19} ${top - 32}L${c + 19} ${top + 1}Z`, '#1d2a5c', { ink: .8 }); s.shape(`M${c - 42} ${top - 62}L${c} ${top - 102}L${c + 42} ${top - 62}Z`, RED, { ink: 1.1 });
  s.tube(`M${c} ${top - 100}L${c} ${top - 156}`, 11, '#ffd65c', { ink: .7 }); s.tube(`M${c - 20} ${top - 136}L${c + 20} ${top - 136}`, 11, '#ffd65c', { ink: .7 });
}
export const BELL = r => ({ x: r.x + r.w / 2, y: r.y - 58 - 44 });                     // where it hangs from
export function bell(s) { s.line('M0 -4L0 4', .8); s.shape('M-4 3C-13 5 -12 18 -16 28L16 28C12 18 13 5 4 3Z', '#ffc84a', { ink: .9 }); s.shape(circle(0, 31, 4), '#a87a2a', { ink: .6 }); s.mark('M-7 10q-2 8 -4 14', '#fff3c0', .7); }
const sign = name => { const t = String(name).replace(/([a-z])([A-Z])/g, '$1 $2').trim().split(/\s+/); return t.length > 3 ? [t.slice(0, 2).join(' '), t.slice(2, 4).join(' ')] : t; };

// Bronze clamps between the segments and bolts where decks meet, in front of the rooms: where they are, and one of them.
export function ribs(P) {
  const out = []; for (let i = 0; i <= P.segments; i++) { const x = i * SEG, c = P.by.chapel; if (i && (x < c.x || x > c.x + c.w)) out.push({ x, y: -26, h: 44 }); out.push({ x, y: DEPTH - 8, h: 52 }); for (const y of [350, 750, 1100]) out.push({ x, y, h: 0 }); } return out;
}
export function rib(s, h) { if (!h) return s.shape(circle(0, 0, 8), BRONZE, { ink: .8 }); s.shape(box(-14, 0, 28, h, 5), BRONZE, { ink: .9 }); s.flat(circle(0, 10, 3), '#7a4a16'); s.flat(circle(0, h - 10, 3), '#7a4a16'); }
export function flames(s, k = 0) {                            // origin at an engine mouth, pointing left
  const f = [1, .82, 1.12][k % 3]; s.shape(`M0 -40C-70 ${-52 * f} -150 -22 ${-230 * f} 0C-150 22-70 ${52 * f} 0 40C10 16 10 -16 0 -40Z`, '#8fe0ff', { ink: .7, inkColor: '#3f86c4' }); s.flat(`M-4 -20C-50 -24-90 -10 ${-128 * f} 0C-90 10-50 24-4 20Z`, WHITE);
}
export const ENGINES = [[-514, 210, 1], [-514, 700, 1.35], [-514, 1190, 1], [-514, 1650, 1]];

export function space(s, w, h, seed = 12) {
  s.flat(`M0 0L${w} 0L${w} ${h}L0 ${h}Z`, '#1c2656'); const r = dice(seed * 971);
  for (let i = 0; i < 5; i++) { const x = r() * w, y = r() * h; s.scribble(x, y, 240, 70, ['#26337033', '#2c3a7a44', '#33306e44'][i % 3], { n: 12, width: 5 }); }
  for (let i = 0; i < w * h / 14000; i++) s.flat(twinkle(r() * w, r() * h, 2.5 + r() * r() * 11), r() > .5 ? '#ffe58a' : WHITE);
}
// Something passing by outside: a planet, a comet, a whale nobody has explained.
export const SIGHTS = {
  ringed: s => { s.shape(circle(0, 0, 70), '#ff9d8a', { ink: 1.1 }); s.scribble(-24, 12, 70, 40, '#e0705f', { n: 6, width: 1.4 }); s.pen([[-124, 44], [0, 10], [124, -52]], 2.2, 1.4, '#ffe9b0'); },
  blue: s => { s.shape(circle(0, 0, 56), '#7cc8f2', { ink: 1.1 }); s.flat('M-38 -16C-20 -40 6 -30 2 -12C-8 4-34 6-38 -16ZM6 14C24 4 42 14 32 30C18 42 2 32 6 14Z', '#7cc7a4'); s.shape(circle(82, -34, 13), '#efe6d2', { ink: .8 }); },
  comet: s => { s.shape('M0 -16C60 -30 150 -26 240 -44C170 -8 100 24 6 18Z', '#8fe0ff', { ink: .6, inkColor: '#5f9ac4' }); s.shape(circle(0, 0, 20), WHITE, { ink: .9 }); },
  whale: s => { s.shape('M-120 6C-116 -52-40 -72 30 -54C70 -44 92 -20 124 -34C132 -54 156 -62 172 -52C162 -40 160 -30 164 -16C146 -8 132 -8 122 2C96 36 40 52-30 48C-84 46-122 34-120 6Z', '#5a78c4', { ink: 1.2 }); s.flat('M-116 12C-96 44-40 50 10 47C-30 34-80 26-116 12Z', '#dfe6fb'); s.flat(circle(-78, -4, 5), '#1b1a22'); s.mark('M-64 -6l10 2', '#ff9db0', 1.4); s.pen([[-50, -62], [-58, -92], [-80, -100]], .9, .4, '#8fd8ff'); s.pen([[-50, -62], [-42, -92], [-22, -98]], .9, .4, '#8fd8ff'); for (const [x, y] of [[-10, -28], [30, -14], [-30, 10], [60, -22]]) s.flat(twinkle(x, y, 7), '#ffe58a'); },
  buoy: s => { s.pen([[0, -46], [0, -84]], 1, .7); s.shape(circle(0, -90, 8), '#ff5a4a', { ink: .8 }); s.shape('M-34 -46L34 -46L46 30L-46 30Z', RED, { ink: 1.1 }); s.flat('M-39 -14L39 -14L42 4L-42 4Z', WHITE); s.shape(box(-54, 28, 108, 18, 8), NAVY, { ink: 1 }); },
};
