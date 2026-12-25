// Dressing up: for Halloween, for carnival, for Pirate Day, for the nativity play, or because
// it is Tuesday. All of it was made in an evening from what a ship has lying about: a
// bedsheet, boxes, an old umbrella, a tea towel, a curtain, string, tape and safety pins.
//
// A look says costume: 'ghost', or 'as:gemma' for somebody who goes as her sister. It goes
// over what she wears and changes nothing about that. Her own hair, eyes, ears, horns, tail
// and wings stay, so that everybody can still see who it is. A hat she made herself is under
// the costume too, unless the look says over: 'hat', because she put it on afterwards.
//
// An entry has any of these. A drawing gets (sk, v), where v says how she stands:
// L look, W clothes, A arms [elbow, wrist, elbow, wrist], E face, back, sit, step, phase.
//   about    one line for the wardrobe
//   wear     other clothes, in the words of cast.js, or a function of her own ones
//   under    which clothes of her own making can be seen under it
//   head     things from the hat shelf (head.js), in place of a big hat of her own
//   keeps    that hat stays where it is, on top of everything
//   pose     where her arms hang when they have nothing to do
//   behind   cape, wings, tail, backpack      last   over everything, her head too
//   legs     on her legs                      low    in place of a skirt
//   body     over her clothes                 hand   what she carries
//   sleeves  over her arms                    face   painted on, or stuck on
//   hood     over the hair, under her pins    hat    on top of it all
//   helmet   the hood is a pot, and there is no room for a hat on that
// `hand` and `sleeves` are drawn for the front; seen from behind the ship turns them round.

import { WHITE, box, circle, mix, petals, star, twinkle } from './sketch.js';
import { FEAST_HATS, both, longHair, ribbon, specs, through } from './head.js';
import { wings as real } from './clothes.js';
import { BIG_HATS } from './made.js';
import { CAST } from './cast.js';

const BLACK = '#34313f', NIGHT = '#1b1a2a', SHEET = '#fbfaf4', FOLD = '#aeb9da', RED = '#d8434a', GOLD = '#ffd65c', FOIL = '#c6cdda', CARD = '#c99a63', GREEN = '#6aa656', STRAW = '#ecc75f', ROPE = '#c08f4c', PAPER = '#fbf7ea', BONE = '#f7f3e6', GAUZE = '#d9f0ffb8';

// ---- string, tape and safety pins -----------------------------------------------------
const hole = (x, y, rx, ry = rx) => `M${x - rx} ${y}A${rx} ${ry} 0 1 0 ${x + rx} ${y}A${rx} ${ry} 0 1 0 ${x - rx} ${y}Z`;     // wound the other way round than the cloth, so it is cut out of it
const pin = (sk, x, y, a = 0) => sk.at(x, y, 1, a, 1, () => { sk.tube('M-8 5L10 6A6 6 0 0 0 10 -6L-8 -3', 2.6, '#e8edf6', { ink: .4 }); sk.shape(box(-17, -7, 11, 14, 5), '#aab6cc', { ink: .5 }); });
const patch = (sk, x, y, w, c, a = .12) => sk.at(x, y, 1, a, 1, () => { const h = w / 2; sk.shape(box(-h, -h, w, w, 2), c, { ink: .5 }); for (const q of [-.25, .25]) sk.line(`M${q * w} ${-h - 4}l0 7M${q * w} ${h - 3}l0 7M${-h - 4} ${q * w}l7 0M${h - 3} ${q * w}l7 0`, .35); });
const tape = (sk, x, y, w, a = 0) => sk.at(x, y, 1, a, 1, () => sk.flat(box(-w / 2, -6, w, 12, 1), '#fff3c4d0'));
const rope = (sk, v, y = 154, c = ROPE) => { sk.tube(`M-43 ${y}Q0 ${y + 9} 43 ${y}`, 7, c, { ink: .55, cap: 'butt' }); if (!v.back) { sk.tube(`M-3 ${y + 6}q-7 13 -5 27M4 ${y + 6}q8 10 7 22`, 5.5, c, { ink: .5 }); sk.shape(circle(0, y + 5, 6), c, { ink: .55 }); } };
const straw = (sk, x, y, a, n = 5, l = 17) => { for (const [w, c] of [[1.5, '#7a5a1c'], [.75, STRAW]]) for (let i = 0; i < n; i++) { const b = a + (i - (n - 1) / 2) * .34, k = l * (i % 2 ? 1 : .76); sk.line(`M${x} ${y}L${x + Math.cos(b) * k} ${y + Math.sin(b) * k}`, w, c); } };
const tweed = (sk, d, ink = .95) => { sk.shape(d, '#c9a06a', { ink }); sk.clip(d, () => { for (let x = -120; x < 130; x += 22) sk.mark(`M${x} -170L${x} 210`, '#8f6a3e', .6); for (let y = -164; y < 200; y += 22) sk.mark(`M-130 ${y}L130 ${y}`, '#e6c592', .6); }); sk.shape(d, null, { ink, cover: false }); };
const bone = (sk, x0, y0, x1, y1) => { sk.mark(`M${x0} ${y0}L${x1} ${y1}`, BONE, 1.1); const a = Math.atan2(y1 - y0, x1 - x0), nx = -Math.sin(a) * 3, ny = Math.cos(a) * 3; for (const [x, y] of [[x0, y0], [x1, y1]]) both(s => sk.dab(x + s * nx, y + s * ny, 3.5, 3.5, BONE)); };
const whiskers = (sk, c = '#1b1a22') => both(s => { for (const [a, b, d] of [[50, 78, 45], [57, 79, 57], [64, 72, 69]]) sk.pen([[s * 42, a], [s * 60, (a + d) / 2 + 1], [s * b, d]], .5, .35, c); });
const snout = (sk, c) => sk.shape('M-9 45Q0 41 9 45Q7 53 0 55Q-7 53-9 45Z', c, { ink: .5 });
// Where her arm is, from the shoulder (0) to the hand (1), and which way it runs there.
const along = ({ A }, s, t) => { const [e, w] = s < 0 ? A : [A[2], A[3]], a = [s * 31, 103], u = 1 - t, at = i => u * u * a[i] + 2 * u * t * e[i] + t * t * w[i], to = i => 2 * u * (e[i] - a[i]) + 2 * t * (w[i] - e[i]); return [at(0), at(1), Math.atan2(to(1), to(0))]; };
const ring = (sk, v, s, t, w, c, k = .5) => { const [x, y, a] = along(v, s, t), nx = -Math.sin(a) * w, ny = Math.cos(a) * w; sk.line(`M${x - nx} ${y - ny}Q${x + Math.cos(a) * 4} ${y + Math.sin(a) * 4} ${x + nx} ${y + ny}`, k, c); };
// Both legs, each as if it stood straight. Inky has none to put anything on.
const legs = (sk, v, draw) => { if (v.W.legs !== 'ink') for (const s of [-1, 1]) { const w = s < 0 ? v.step : -v.step; if (v.sit) draw(22 * s, 192, 214, 13, s); else { sk.save().move(w * 9, -Math.max(0, w) * 10); draw(17 * s, 184, 226, 11, s); sk.restore(); } } };
const hoops = (c, n = 3) => (sk, v) => legs(sk, v, (x, a, b, w) => { for (let i = 0; i < n; i++) { const y = a + (b - a) * (i + .5) / n; sk.flat(box(x - w, y - 3.5, w * 2, 7, 1), c); } });

// Worn on the back. Short hair falls over it, long hair is tucked under, or nobody would see it from behind.
const onBack = draw => ({ behind(sk, v) { if (!v.back || !longHair(v.L)) draw(sk, v); }, last(sk, v) { if (v.back && longHair(v.L)) draw(sk, v); } });
// From the front one sees only the lining, on both sides of her; from behind all of it.
const caped = (...how) => onBack((sk, v) => cape(sk, v, ...how));
function cape(sk, v, c, lining, w, y) {
  const low = v.sit ? y - 12 : y, k = (v.step || 0) * 6;
  if (!v.back) { const d = `M-24 88C-66 94-${w - 10} 146-${w - k} ${low}Q${-w * .5} ${low + 13} 0 ${low + 4}Q${w * .5} ${low + 13} ${w + k} ${low}C${w - 10} 146 66 94 24 88Z`; sk.shape(d, lining, { ink: 1.05 }); both(s => { sk.pen([[s * 44, 112], [s * 62, 160], [s * 68, low]], .55, .35); }); return; }
  sk.shape(`M-32 86C-62 92-${w - 16} 140-${w - k} ${low}Q${-w * .5} ${low + 13} 0 ${low + 4}Q${w * .5} ${low + 13} ${w + k} ${low}C${w - 16} 140 62 92 32 86Z`, c, { ink: 1.05 }); for (const x of [-54, -18, 20, 56]) sk.pen([[x * .5, 116], [x * .85, 160], [x, low - 4]], .55, .3);
}
// `draw` makes the right one, from her shoulder outwards. A girl with wings of her own needs none made of paper: she wears hers over her hair for once.
function wings(draw) {
  const pair = (sk, v) => both(s => sk.at(s * 18, 116, 1, s * Math.sin(v.phase * .5) * .07, s, () => draw(sk)));
  return { behind(sk, v) { if (!v.back) { if (v.L.wings) real(sk, v.L.wings, Math.sin(v.phase * .5)); else pair(sk, v); } }, last(sk, v) { if (!v.back) return; if (v.L.wings) return real(sk, v.L.wings, Math.sin(v.phase * .5)); pair(sk, v); both(s => sk.pen([[0, 122], [s * 18, 104], [s * 30, 94]], .7, .7, '#8a8ea0')); sk.shape(box(-9, 112, 18, 20, 3), CARD, { ink: .6 }); } };
}
const gauze = (sk, ds, veins, ink) => { for (const d of ds) sk.shape(d, GAUZE, { ink: .9, inkColor: ink, cover: false }); sk.line(veins, .4, mix(ink, '#ffffff', .25)); };
const streamers = (sk, m) => [[118, 44, RED, 0], [104, 62, '#fffdf5', 8], [88, 78, GOLD, 16]].forEach(([x, y, c, q]) => sk.shape(`M${m * x} ${y - 9}C${m * (x + 26)} ${y + 20} ${m * (x - 2)} ${y + 52} ${m * (x + 24)} ${y + 92 - q}L${m * (x + 9)} ${y + 96 - q}C${m * (x - 20)} ${y + 56} ${m * (x + 6)} ${y + 28} ${m * (x - 12)} ${y + 6}Z`, c, { ink: .75 }));

// The lower half of a ghost.
function sheet(sk, v) {
  const y = v.sit ? 196 : 207, hem = [-104, -70, -34, 0, 34, 70, 104]; let d = 'M-78 92C-92 124-98 164-104 ' + y; for (let i = 1; i < 7; i++) d += `Q${(hem[i - 1] + hem[i]) / 2} ${y + (i % 2 ? 17 : -3)} ${hem[i]} ${y + (i % 2 ? 6 : 1)}`; d += 'C98 164 92 124 78 92Z';
  sk.shape(d, SHEET, { ink: 1.05 }); sk.clip(d, () => { sk.mark(`M-110 ${y - 12}Q0 ${y + 4} 110 ${y - 12}M-110 ${y - 21}Q0 ${y - 5} 110 ${y - 21}`, '#a9cdf5', .85); }); for (const x of [-62, -24, 28, 66]) sk.pen([[x * .8, 128], [x, 164], [x * 1.12, y - 2]], .55, .2, FOLD);
  if (!v.back) { patch(sk, 16, y - 38, 25, '#ffc9d2', -.14); if (!v.sit) pin(sk, -20, y - 24, -.5); }
}

// An arm held up under it: the cloth goes with the hand.
function lifted(sk, s, [ex, ey], [x, y]) {
  const to = (ax, ay, bx, by) => { const l = Math.hypot(bx - ax, by - ay) || 1; return [(bx - ax) / l, (by - ay) / l]; }, [sx, sy] = Math.abs(x) < 60 ? [s * 82, 156] : [s * 52, 122], [a, b] = to(sx, sy, ex, ey), [c, d] = to(ex, ey, x, y), w = 13;
  const cloth = `M${sx + b * 17} ${sy - a * 17}Q${ex + d * w} ${ey - c * w} ${x + d * w} ${y - c * w}Q${x + (d + c) * w} ${y + (d - c) * w} ${x + c * 15} ${y + d * 15}Q${x + (c - d) * w} ${y + (c + d) * w} ${x - d * w} ${y + c * w}Q${ex - d * w} ${ey + c * w} ${sx - b * 17} ${sy + a * 17}`;
  sk.shape(box(Math.min(s * 34, s * 58), 108, 24, 14, 5) + cloth + 'Z', SHEET, { ink: 0 }); sk.line(cloth, 1.05); sk.pen([[sx + a * 8, sy + b * 8], [ex, ey], [x - c * 4, y - d * 4]], .5, .2, FOLD);
}

export const COSTUMES = {
  ghost: { about: 'a bedsheet with two holes in it', under: ['bottom'], keeps: true, still: true,
    pose: { wave: [[-60, 126], [-54, 158], [98, 116], [126, 64]], cheer: [[-98, 116], [-126, 64], [98, 116], [126, 64]], point: [[-60, 126], [-54, 158], [92, 118], [134, 100]], chin: [[-52, 138], [18, 148], [62, 126], [32, 97]] },
    wear: W => ({ ...W, arm: 'bare', sleeve: SHEET, hand: SHEET, neck: undefined, waist: undefined }),
    body(sk, v) { if (!v.back) sheet(sk, v); },
    hood(sk, v) {
      if (v.back) sheet(sk, v);
      const d = 'M-90 112C-112 88-124 34-119 -18C-114 -92-70 -138 0 -138C70 -138 114 -92 119 -18C124 34 112 88 90 112';
      sk.shape(`${d}Q0 128-90 112Z${v.back ? '' : hole(-40, 29, 34, 30) + hole(40, 29, 34, 30)}`, SHEET, { ink: 0 }); sk.line(d, 1.05); both(s => { sk.pen([[s * 104, 40], [s * 96, 78], [s * 80, 108]], .55, .2, FOLD); sk.pen([[s * 60, -96], [s * 84, -60], [s * 92, -20]], .5, .2, FOLD); });
      if (v.back) { sk.pen([[-6, -100], [4, -30], [-4, 60]], .55, .2, FOLD); return through(sk, v.L, true); }
      sk.line(hole(-40, 29, 34, 30) + hole(40, 29, 34, 30), .75); if (v.E.talk) sk.shape('M0 70C9 70 9 86 0 86C-9 86-9 70 0 70Z', '#6d6a80', { ink: .5 }); else sk.pen([[-13, 74], [0, 80], [14, 73]], .6, .5);
      if (v.L.glasses) specs(sk, v.L); through(sk, v.L);
    },
    hat(sk, v) { both(s => { const [e, w] = s < 0 ? v.A : [v.A[2], v.A[3]]; if (w[1] < 110) lifted(sk, s, e, w); }); } },

  witch: { about: 'a black hat with a patch, a cape, striped stockings and a broom', head: [{ item: 'witch', color: '#4a3d6e', accent: '#ee7c33' }],
    wear: { top: 'dress', color: '#5a4a86', collar: 'none', trim: '#ee7c33', bottom: 'skirt', bottomColor: '#5a4a86', legs: '#ee7c33', shoes: '#2f2a3e' }, legs: hoops('#3d3458'),
    ...caped('#4a3d6e', '#7fae5a', 90, 212),
    body(sk, v) { const y = v.sit ? 192 : 187; let d = `M-59 ${y - 3}`; for (let i = 0; i < 8; i++) { const x = -59 + i * 14.75; d += `L${x + 7.4} ${y + 15 + (i % 3) * 2}L${x + 14.75} ${y + 1}`; } sk.shape(`${d}L56 ${y - 9}Q0 ${y} -56 ${y - 9}Z`, '#5a4a86', { ink: .8 }); if (!v.back) { ribbon(sk, 0, 104, .46, '#7fae5a', 0); sk.flat(star(-27, 172, 7), GOLD); sk.flat(star(25, 178, 6), GOLD); } },
    hat(sk, v) { if (!v.back) { patch(sk, 14, -146, 25, '#ff9db0', .2); sk.shape(star(-30, -104, 11), FOIL, { ink: .45 }); } },
    hand(sk, v, x, y) { if (v.sit) return; if (y > 100) { sk.pen([[x - 7, 74], [x - 9, 212]], 1.75, 1.75, '#9a6b43'); sk.shape(`M${x - 18} 194L${x} 194C${x + 6} 216 ${x + 8} 232 ${x + 9} 247L${x - 32} 247C${x - 29} 230 ${x - 25} 214 ${x - 18} 194Z`, STRAW, { ink: .85 }); for (const q of [-22, -11, 0]) sk.pen([[x - 9 + q * .3, 204], [x - 9 + q, 246]], .45, .35, '#8a6420'); sk.pen([[x - 20, 199], [x + 2, 199]], 1.1, 1.1, RED); } else { sk.pen([[x - 12, y + 56], [x + 10, y - 40]], 1.75, 1.75, '#9a6b43'); } } },

  vampire: { about: 'a black cape with a red lining, a bow tie and two paper teeth',
    wear: { top: 'jacket', color: BLACK, under: WHITE, trim: '#7d2130', bottom: 'trousers', bottomColor: BLACK, shoes: '#26242e' }, ...caped(BLACK, RED, 104, 222),
    body(sk, v) { if (v.back) return; both(s => { sk.shape(`M${s * 6} 112L${s * 74} 110C${s * 100} 100 ${s * 104} 78 ${s * 104} 52C${s * 76} 70 ${s * 40} 82 ${s * 14} 90Z`, BLACK, { ink: .9 }); sk.shape(`M${s * 10} 106L${s * 68} 104C${s * 88} 96 ${s * 94} 80 ${s * 95} 66C${s * 72} 78 ${s * 42} 90 ${s * 16} 95Z`, RED, { ink: .4 }); }); ribbon(sk, 0, 110, .46, RED, 0); sk.shape('M-27 126L-17 126L-14 142L-30 142Z', '#5aa6e8', { ink: .45 }); sk.shape(circle(-22, 149, 10), GOLD, { ink: .6 }); sk.flat(star(-22, 149, 5.5), '#c98a1c'); },
    face(sk) { both(s => sk.shape(`M${s * 3} 59L${s * 13} 57L${s * 8} 71Z`, WHITE, { ink: .5 })); } },

  pumpkin: { about: 'round and orange, stuffed with two pillows, with a felt face', pose: { rest: [[-78, 106], [-90, 148], [78, 106], [90, 148]], lap: [[-88, 118], [-46, 172], [88, 118], [46, 172]], hold: [[-88, 122], [-15, 141], [88, 122], [15, 141]] },
    wear: { top: 'turtleneck', color: GREEN, bottom: 'shorts', bottomColor: '#ee7c33', legs: GREEN, shoes: '#7a4a2c' },
    body(sk, v) {
      const b = v.sit ? 4 : 0, d = `M0 100C-22 88-54 90-70 108C-94 134-86 178-60 ${193 + b}C-42 203-20 201 0 ${196 + b}C20 201 42 203 60 ${193 + b}C86 178 94 134 70 108C54 90 22 88 0 100Z`; sk.shape(d, '#ee7c33', { ink: 1.1 });
      sk.clip(d, () => { both(s => { sk.pen([[s * 22, 94], [s * 40, 146], [s * 22, 200]], .7, .5, '#b8501a'); sk.pen([[s * 48, 94], [s * 72, 146], [s * 50, 198]], .7, .5, '#b8501a'); }); if (v.back) sk.pen([[0, 98], [2, 146], [0, 200]], .7, .6, '#b8501a'); });
      if (v.back) { for (const y of [124, 146, 168]) pin(sk, 0, y, .1); return; }
      both(s => sk.flat(`M${s * 14} 142L${s * 44} 140L${s * 27} 118Z`, NIGHT)); sk.flat('M-7 152L7 152L0 142Z', NIGHT); sk.flat('M-46 158L-28 164L-20 160L-10 167L2 162L12 167L22 160L30 164L46 158C36 188-36 188-46 158Z', NIGHT);
      let c = 'M-30 90'; for (const [x, y] of [[-44, 112], [-26, 104], [-14, 120], [0, 107], [14, 120], [26, 104], [44, 112], [30, 90]]) c += `L${x} ${y}`; sk.shape(c + 'Z', GREEN, { ink: .8 });
    },
    hat(sk) { sk.shape('M-84 -70C-86 -122-46 -140 0 -140C46 -140 86 -122 84 -70L62 -88L42 -66L20 -88L0 -62L-20 -88L-42 -66L-62 -88Z', GREEN, { ink: 1.05 }); sk.shape('M-12 -134C-10 -158-18 -174-34 -186L-14 -196C6 -180 12 -158 12 -134Z', '#8a6a3a', { ink: .95 }); sk.line('M12 -140C44 -152 52 -186 34 -192C20 -194 20 -174 36 -172C56 -170 72 -182 78 -198', .7, '#3f7d3a'); } },

  cat: { about: 'all in black, with painted whiskers, ears on a band and a stocking for a tail', head: L => (L.ears === 'cat' ? [] : [{ item: 'catears', color: BLACK }]),
    wear: { top: 'sweater', color: BLACK, shade: '#5a5668', hand: BLACK, bottom: 'trousers', bottomColor: BLACK, shoes: BLACK, neck: 'bell', neckColor: RED },
    behind(sk, v) { if (v.L.tail) return; const k = Math.sin((v.phase || 0) * .5) * 6, m = v.back ? -1 : 1; sk.tube(`M${m * 6} 172C${m * 60} 212 ${m * (108 + k)} 206 ${m * (108 + k)} 162C${m * (106 + k)} 134 ${m * (94 + k)} 118 ${m * (112 + k)} 100`, 17, BLACK, { ink: .9 }); sk.tube(`M${m * (101 + k)} 116Q${m * (103 + k)} 108 ${m * (112 + k)} 100`, 16, WHITE, { ink: .75 }); if (v.back) pin(sk, 0, 170, .2); },
    body(sk, v) { if (!v.back) sk.shape('M0 116C22 116 28 136 24 154C20 164-20 164-24 154C-28 136-22 116 0 116Z', '#f2ebe0', { ink: .6 }); }, face(sk) { snout(sk, '#2b2833'); whiskers(sk); } },

  bat: { about: 'a hood, two paper teeth, and wings made from what is left of an umbrella', head: L => (L.ears === 'cat' ? [] : [{ item: 'catears', color: '#5d4f7d' }]),
    wear: { top: 'hoodie', color: '#5d4f7d', bottom: 'trousers', bottomColor: '#5d4f7d', shoes: '#3b3358', hand: '#5d4f7d' },
    ...onBack((sk, v) => {
      const flap = Math.sin(v.phase * .5) * .06; both(s => sk.at(s * 20, 104, 1, s * -flap, s, () => {
        sk.shape('M0 0C30 -34 74 -56 122 -52C118 -30 122 -4 126 18C110 14 98 20 92 34C78 30 66 38 62 54C48 48 34 56 28 74C16 70 6 72 0 76Z', '#463a63', { ink: 1.05 }); for (const [x, y] of [[126, 18], [92, 34], [62, 54], [28, 74]]) sk.pen([[2, 2], [x * .55, y * .5 - 12], [x, y]], .6, .4, '#a79bc4'); for (const [x, y] of [[122, -52], [126, 18], [92, 34], [62, 54], [28, 74]]) sk.shape(circle(x, y, 4.5), FOIL, { ink: .45 });
      }));
      if (v.back) { sk.shape(box(-15, 100, 30, 68, 12), '#5d4f7d', { ink: .8 }); sk.tube('M0 150L0 196C0 214 26 214 26 196', 9, '#b97b45', { ink: .8 }); }
    }),
    body(sk, v) { if (!v.back) for (const y of [124, 138, 152]) sk.pen([[-15, y], [0, y + 5], [15, y]], .5, .4, '#a79bc4'); }, face(sk) { both(s => sk.shape(`M${s * 4} 60L${s * 12} 58L${s * 8} 69Z`, WHITE, { ink: .45 })); } },

  skeleton: { about: 'black pyjamas with bones painted on them', keeps: true,
    wear: { top: 'turtleneck', color: '#2e2c38', shade: '#2e2c38', hand: '#2e2c38', bottom: 'trousers', bottomColor: '#2e2c38', shoes: '#2e2c38' },
    legs: (sk, v) => legs(sk, v, (x, a, b) => { const m = (a + b) / 2 + 2; if (!v.sit) bone(sk, x, a + 6, x, m - 3); bone(sk, x, m + 6, x, b - 2); sk.mark(`M${x - 6} ${b + 12}l0 5M${x} ${b + 12}l0 6M${x + 6} ${b + 12}l0 5`, BONE, .8); }),
    body(sk, v) { for (let y = 105; y < 152; y += 9.5) sk.dab(0, y, 4.6, 3.8, BONE); [[112, 19], [124, 25], [136, 23]].forEach(([y, w]) => both(s => sk.mark(`M${s * 6} ${y}C${s * w * .6} ${y - 7} ${s * w} ${y - 4} ${s * (w + 3)} ${y + 5}`, BONE, 1.15))); sk.mark('M-24 157C-20 172-9 172-5 163Q0 159 5 163C9 172 20 172 24 157', BONE, 1.5); if (v.back) both(s => sk.mark(`M${s * 12} 106l${s * 12} 2l${s * -4} 12Z`, BONE, 1)); },
    sleeves(sk, v) { both(s => { const p = t => along(v, s, t).slice(0, 2); bone(sk, ...p(.16), ...p(.46)); bone(sk, ...p(.6), ...p(.86)); const [x, y, a] = along(v, s, 1); for (const q of [-.5, 0, .5]) sk.mark(`M${x} ${y}l${Math.cos(a + q) * 6} ${Math.sin(a + q) * 6}`, BONE, .7); }); },
    face(sk) { sk.flat('M0 41C-3 45-8 47-6 51C-4 53-1 51 0 49C1 51 4 53 6 51C8 47 3 45 0 41Z', '#2e2c38'); both(s => { sk.line(`M${s * 17} 57Q${s * 28} 56 ${s * 36} 50`, .5); for (const [x, y] of [[22, 56.5], [29, 54.5]]) sk.line(`M${s * x} ${y - 4}l${s * 1.5} 8`, .42); }); } },

  mummy: { about: 'toilet paper, once round everything, and the rest of the roll', under: ['top', 'bottom'], wear: W => ({ ...W, neck: undefined, waist: undefined }),
    behind(sk, v) { const m = v.back ? -1 : 1, y = v.sit ? 226 : 240; sk.shape(`M${m * 34} 150C${m * 70} 160 ${m * 74} 196 ${m * 98} ${y - 10}L${m * 90} ${y + 4}C${m * 62} 210 ${m * 58} 176 ${m * 30} 166Z`, PAPER, { ink: .8 }); sk.shape(box(m * 104 - 17, y - 25, 34, 28, 5), PAPER, { ink: .9 }); sk.shape(`M${m * 104 - 17} ${y - 25}C${m * 104 - 17} ${y - 35} ${m * 104 + 17} ${y - 35} ${m * 104 + 17} ${y - 25}C${m * 104 + 17} ${y - 16} ${m * 104 - 17} ${y - 16} ${m * 104 - 17} ${y - 25}Z`, PAPER, { ink: .8 }); sk.shape(`M${m * 104 - 6} ${y - 25}C${m * 104 - 6} ${y - 29} ${m * 104 + 6} ${y - 29} ${m * 104 + 6} ${y - 25}C${m * 104 + 6} ${y - 21} ${m * 104 - 6} ${y - 21} ${m * 104 - 6} ${y - 25}Z`, CARD, { ink: .5 }); },
    legs: (sk, v) => legs(sk, v, (x, a, b, w, s) => { for (let y = a - 2, i = 0; y < b + 3; y += 13, i++) { const t = (i % 2 ? 3 : -3) * s; sk.shape(`M${x - w - 2} ${y + t}L${x + w + 2} ${y - t}L${x + w + 2} ${y + 10 - t}L${x - w - 2} ${y + 10 + t}Z`, PAPER, { ink: .55 }); } }),
    body(sk, v) { const n = v.sit ? 5 : 6; [[104, 40, -4], [119, 46, 6], [134, 50, -5], [150, 52, 4], [166, 54, -4], [181, 58, 3]].slice(0, n).forEach(([y, w, t], i) => { sk.shape(`M${-w} ${y + t}Q0 ${y + 8} ${w} ${y - t}L${w} ${y + 13 - t}Q0 ${y + 21} ${-w} ${y + 13 + t}Z`, PAPER, { ink: .65 }); sk.mark(`M${(i % 2 ? -22 : 14)} ${y + 6}l2 11`, '#c9bfa6', .6); }); },
    sleeves: (sk, v) => both(s => { for (const [t, q] of [[.2, .3], [.42, -.3], [.64, .3], [.86, -.3]]) { const [x, y, a] = along(v, s, t); sk.at(x, y, 1, a + q, 1, () => sk.shape(box(-5.5, -16, 11, 32, 2), PAPER, { ink: .55 })); } }),
    hood(sk, v) {
      for (const d of ['M-101 -66Q0 -118 98 -76L106 -50Q0 -92-108 -40Z', 'M-109 -34Q-10 -72 108 -44L108 -20Q-6 -44-104 -8Z']) sk.shape(d, PAPER, { ink: .8 }); sk.mark('M-40 -90l3 20M52 -84l4 20M24 -52l1 18M-64 -44l4 19', '#c9bfa6', .6);
      if (v.back) for (const d of ['M-108 14Q0 40 106 -2L104 24Q0 64-104 40Z', 'M-98 58Q0 88 96 46L90 68Q0 108-88 80Z']) sk.shape(d, PAPER, { ink: .8 }); else { sk.shape('M-86 66C-60 84-30 85 0 85C30 85 58 82 84 60L88 78C62 104 28 108 0 108C-30 108-64 104-90 86Z', PAPER, { ink: .8 }); sk.shape('M96 -34C112 -28 120 -6 112 16L122 34L104 40C96 16 98 -8 88 -20Z', PAPER, { ink: .75 }); }
      through(sk, v.L, v.back);
    } },

  robot: { about: 'a cardboard box with buttons, a colander, and arms made of hose', helmet: true, pose: { rest: [[-86, 108], [-82, 152], [86, 108], [82, 152]], lap: [[-88, 122], [-40, 172], [88, 122], [40, 172]], hold: [[-86, 124], [-15, 141], [86, 124], [15, 141]] },
    wear: { top: 'turtleneck', color: FOIL, bottom: 'trousers', bottomColor: FOIL, shoes: CARD },
    legs: (sk, v) => legs(sk, v, (x, a, b, w) => { for (let y = a + 4; y < b - 4; y += 9) sk.line(`M${x - w - 4} ${y}Q${x} ${y + 5} ${x + w + 4} ${y}`, .5, '#7d8496'); sk.shape(box(x - 21, b - 3, 41, 25, 3), CARD, { ink: .9 }); sk.line(`M${x - 21} ${b + 4}L${x + 20} ${b + 4}`, .4); }),
    body(sk, v) {
      const b = v.sit ? 184 : 190; sk.shape(`M-58 98L58 98L64 88L-64 88Z`, mix(CARD, '#ffffff', .25), { ink: .8 }); sk.shape(box(-64, 97, 128, b - 97, 5), FOIL, { ink: 1.15 }); sk.shape(`M-64 ${b - 9}L64 ${b - 9}L64 ${b}L-64 ${b}Z`, CARD, { ink: .6 }); sk.scribble(-52, 122, 24, 30, '#e8ecf4', { n: 4, width: 1 });
      if (v.back) { tape(sk, 0, 128, 90, .05); sk.line(`M0 98L0 ${b - 10}`, .5, '#7d8496'); sk.shape(box(-22, 146, 44, 22, 4), mix(FOIL, '#4a5068', .35), { ink: .6 }); sk.line('M-12 153l24 0M-12 160l24 0', .5); return; }
      sk.shape(circle(-34, b - 44, 18), WHITE, { ink: .75 }); sk.pen([[-34, b - 44], [-25, b - 56]], .7, .4, RED); for (const a of [-2.6, -2, -1.2, -.5]) sk.line(`M${-34 + Math.cos(a) * 12} ${b - 44 + Math.sin(a) * 12}l${Math.cos(a) * 3} ${Math.sin(a) * 3}`, .35);
      [[-4, RED], [15, GOLD], [34, '#7cc7a4']].forEach(([x, c]) => sk.shape(circle(x, b - 63, 8), c, { ink: .65 })); sk.shape(box(-9, b - 49, 62, 17, 4), NIGHT, { ink: .6 }); [[-2, 6], [7, 11], [16, 4], [25, 9], [34, 7], [43, 11]].forEach(([x, h]) => sk.flat(box(x, b - 34 - h, 6, h, 1), '#7ff3a0')); sk.shape(star(44, b - 20, 9), '#5aa6e8', { ink: .5 }); tape(sk, -48, b - 18, 32, .5);
    },
    sleeves: (sk, v) => both(s => { for (const t of [.26, .4, .54, .68, .82]) ring(sk, v, s, t, 11, '#7d8496', .55); }),
    hood(sk, v) {
      const d = 'M-102 -52C-104 -126-56 -160 0 -160C56 -160 104 -126 102 -52Q0 -40-102 -52Z'; both(s => { sk.tube(`M${s * 42} -148C${s * 46} -166 ${s * 58} -176 ${s * 66} -196`, 5, FOIL, { ink: .6 }); sk.shape(circle(s * 68, -204, 11), s < 0 ? RED : GOLD, { ink: .7 }); sk.shape(`M${s * 100} -62C${s * 124} -64 ${s * 126} -36 ${s * 102} -40Z`, '#aab4c4', { ink: .7 }); });
      sk.shape(d, '#b9c3d2', { ink: 1.1 }); [[-134, [-22, 0, 22]], [-112, [-56, -32, -8, 16, 40, 62]], [-88, [-74, -48, -22, 4, 30, 56, 78]]].forEach(([y, xs]) => { for (const x of xs) sk.flat(circle(x, y, 4.4), '#4a5068'); }); sk.tube('M-106 -56Q0 -42 106 -56', 12, '#d5dce6', { ink: .9 }); sk.mark('M-82 -84C-78 -112-62 -130-44 -140', WHITE, 1.2); through(sk, v.L, v.back);
    } },

  astronaut: { about: 'a white suit, a papier mache helmet and two bottles with paper flames', still: true,
    wear: { top: 'hoodie', color: '#f1f1f4', hand: '#e88a4a', bottom: 'trousers', bottomColor: '#f1f1f4', pockets: true, shoes: '#c6cdda', shoeStyle: 'boots' },
    ...onBack((sk, v) => {
      const one = (x, y, k) => { sk.shape(`M${x - 11 * k} ${y + 62}L${x - 17 * k} ${y + 96}L${x - 7 * k} ${y + 84}L${x} ${y + 104}L${x + 7 * k} ${y + 84}L${x + 17 * k} ${y + 96}L${x + 11 * k} ${y + 62}Z`, '#ff9a3c', { ink: .75 }); sk.flat(`M${x - 6 * k} ${y + 64}L${x - 7 * k} ${y + 78}L${x} ${y + 90}L${x + 7 * k} ${y + 78}L${x + 6 * k} ${y + 64}Z`, GOLD); sk.shape(box(x - 9 * k, y + 54, 18 * k, 13, 3), RED, { ink: .7 }); sk.shape(`M${x - 18 * k} ${y}Q${x} ${y - 10} ${x + 18 * k} ${y}L${x + 18 * k} ${y + 38}C${x + 18 * k} ${y + 48} ${x + 9 * k} ${y + 48} ${x + 9 * k} ${y + 56}L${x - 9 * k} ${y + 56}C${x - 9 * k} ${y + 48} ${x - 18 * k} ${y + 48} ${x - 18 * k} ${y + 38}Z`, FOIL, { ink: .95 }); sk.scribble(x - 10 * k, y + 20, 9, 26, WHITE, { n: 3, width: .9 }); };
      both(s => (v.back ? one(s * 23, 104, 1.15) : one(s * 62, 100, 1))); if (v.back) sk.pen([[-46, 122], [0, 127], [46, 122]], 1.3, 1.3, '#4a5068');
    }),
    body(sk, v) { if (v.back) return; both(s => sk.pen([[s * 34, 94], [s * 38, 126], [s * 42, 150]], 1.3, 1.3, '#4a5068')); sk.shape(box(-29, 120, 58, 34, 5), CARD, { ink: .85 }); [[-19, RED], [-6, GOLD], [7, '#5aa6e8']].forEach(([x, c]) => sk.shape(circle(x, 130, 5), c, { ink: .5 })); sk.shape(box(15, 125, 10, 22, 2), WHITE, { ink: .5 }); sk.pen([[20, 143], [22, 132]], .5, .35, RED); sk.line('M-22 145l28 0', .6); sk.shape(box(-46, 160, 92, 9, 3), '#4a5068', { ink: .6 }); },
    hood(sk, v) {
      const d = 'M-92 98C-128 70-138 8-130 -42C-120 -116-66 -152 0 -152C66 -152 120 -116 130 -42C138 8 128 70 92 98Q0 122-92 98Z', win = 'M-86 -10C-92 32-88 64-64 84Q0 102 64 84C88 64 92 32 86 -10C80 -54 46 -72 0 -72C-46 -72-80 -54-86 -10Z'; sk.pen([[66, -134], [86, -192]], 1, .8, '#4a5068'); sk.shape(circle(88, -200, 9), RED, { ink: .7 });
      sk.shape(v.back ? d : d + win, '#f6f5f1', { ink: 0 }); sk.line(d, 1.1); both(s => { sk.shape(circle(s * 128, 14, 17), RED, { ink: .85 }); sk.shape(circle(s * 128, 14, 7), WHITE, { ink: .5 }); }); both(s => sk.shape(`M${s * 24} -149L${s * 42} -145L${s * 36} -68L${s * 20} -71Z`, RED, { ink: .6 }));
      if (v.back) { patch(sk, -34, 28, 32, '#dfe4ee', .2); sk.pen([[20, -90], [38, -50], [34, -10]], .5, .2, FOLD); } else { sk.line(win, 1); sk.mark('M-74 -26C-66 -48-50 -58-34 -62', WHITE, 1.6); sk.pen([[-104, 40], [-98, 66], [-82, 84]], .5, .2, FOLD); } through(sk, v.L, v.back);
    } },

  pirate: { about: 'an eye patch, a hat with a skull, and a coat hanger in a paper cup for a hook', pose: { rest: [[-76, 112], [-80, 148], [60, 126], [54, 158]] },
    wear: { top: 'tee', color: WHITE, cloth: 'stripes', clothColors: [RED], bottom: 'shorts', bottomColor: '#6b4a35', shoes: '#33303a', shoeStyle: 'boots' },
    body(sk, v) {
      if (v.back) { sk.shape('M-37 94C-48 118-52 146-53 176L53 176C52 146 48 118 37 94Q0 104-37 94Z', '#6a4a86', { ink: .95 }); sk.shape('M-54 158Q0 168 54 158L55 172Q0 182-55 172Z', RED, { ink: .7 }); return; }
      if (!v.sit) { sk.shape('M34 164L52 156C66 178 78 200 98 214C78 220 52 204 34 164Z', FOIL, { ink: .85 }); sk.pen([[26, 170], [54, 152]], 1.6, 1.6, '#8a5a3a'); }
      both(s => sk.shape(`M${s * 18} 92L${s * 37} 92C${s * 48} 118 ${s * 52} 146 ${s * 54} 178L${s * 29} 181C${s * 30} 150 ${s * 26} 118 ${s * 18} 92Z`, '#6a4a86', { ink: .85 })); for (const y of [124, 142]) both(s => sk.flat(circle(s * 33, y, 3.4), GOLD)); sk.shape('M-52 156Q0 168 52 156L53 170Q0 184-53 170Z', RED, { ink: .8 }); sk.shape('M-34 166L-48 196L-34 200L-26 170Z', RED, { ink: .7 });
    },
    face(sk) { sk.pen([[-82, -18], [0, -2], [82, 24]], .8, .8); sk.shape('M10 6L68 14C70 36 58 54 42 54C24 54 10 34 10 6Z', '#26242e', { ink: .8 }); sk.mark('M24 20l16 3', '#6d6880', .9); },
    hat(sk, v) {
      sk.shape('M-134 -54C-126 -108-78 -164 0 -164C78 -164 126 -108 134 -54C96 -82 50 -88 0 -88C-50 -88-96 -82-134 -54Z', '#2e2c38', { ink: 1.1 }); sk.mark('M-124 -68C-110 -112-66 -152 0 -152C66 -152 110 -112 124 -68', '#e6b34a', 1); if (v.back) return;
      both(s => { sk.mark(`M${s * 24} -140L${s * -24} -106`, BONE, 1.4); sk.dab(s * 26, -141, 4.5, 4.5, BONE); sk.dab(s * 25, -105, 4.5, 4.5, BONE); }); sk.shape('M0 -146C16 -146 20 -124 12 -117L12 -108L-12 -108L-12 -117C-20 -124-16 -146 0 -146Z', BONE, { ink: .55 }); both(s => sk.dab(s * 6, -127, 3.8, 4.4, '#2e2c38')); sk.pen([[-6, -114], [0, -112], [6, -114]], .4, .35);
    },
    sleeves(sk, v) { const [x, y, a] = along(v, -1, 1); sk.at(x, y, 1, a - 1.571, 1, () => { sk.tube('M0 12C0 30 17 26 18 42C18 58-6 60-9 45', 6, '#c6cdda', { ink: .65 }); sk.shape('M-15 -14L15 -14L11 16L-11 16Z', WHITE, { ink: .85 }); sk.mark('M-12 -3L12 -3', '#5aa6e8', 1.3); }); } },

  knight: { about: 'a saucepan for a helmet, a pan lid for a shield, and a wooden sword', helmet: true, wear: { top: 'turtleneck', color: '#a9b0bf', shade: '#7d8496', bottom: 'trousers', bottomColor: '#a9b0bf', shoes: '#7d8496', shoeStyle: 'boots' },
    legs: (sk, v) => legs(sk, v, (x, a, b, w) => { if (!v.sit) sk.shape(box(x - w - 3, 198, w * 2 + 6, 14, 5), FOIL, { ink: .7 }); }),
    body(sk, v) {
      const y = v.sit ? 188 : 200; sk.shape(`M-26 94L26 94L34 146L38 ${y}L20 ${y - 7}L0 ${y + 3}L-20 ${y - 7}L-38 ${y}L-34 146Z`, '#4f7fd0', { ink: .95 }); if (!v.back) { sk.shape(star(0, 124, 18), GOLD, { ink: .6 }); } else { sk.line('M0 96L0 150', .5); pin(sk, 0, 116, .1); } sk.shape('M-41 150Q0 160 41 150L42 160Q0 171-42 160Z', '#8a5a3a', { ink: .7 }); if (!v.back) sk.shape(box(-9, 151, 18, 15, 3), GOLD, { ink: .55 }); },
    hood(sk, v) {
      sk.shape('M4 -146C-12 -182 12 -212 60 -214C52 -206 58 -198 78 -194C62 -186 62 -178 76 -168C52 -170 34 -160 26 -144Z', RED, { ink: .9 }); const m = v.back ? -1 : 1; sk.shape(`M${m * 90} -118L${m * 142} -130C${m * 150} -130 ${m * 150} -112 ${m * 143} -111L${m * 92} -98Z`, '#4a4654', { ink: .9 }); sk.shape('M-102 -56L-96 -142Q0 -160 96 -142L102 -56Q0 -40-102 -56Z', '#aeb8c8', { ink: 1.1 }); sk.tube('M-104 -56Q0 -40 104 -56', 11, '#d5dce6', { ink: .85 }); sk.mark('M-78 -76L-74 -126', WHITE, 1.5); both(s => sk.shape(circle(m * 78 + s * 8, -112, 3.4), '#e8ecf4', { ink: .4 }));
      if (v.L.horns || v.L.ears === 'cat') through(sk, { ...v.L, hair: { ...v.L.hair, ahoge: null } }, v.back); },
    hand(sk, v, x, y) { const [X, Y] = v.A[3]; if (!v.sit) sk.at(X, Y, 1, Y > 110 ? .12 : 2.9, 1, () => { sk.shape('M-8 8L8 8L7 74L0 88L-7 74Z', '#d9a866', { ink: .85 }); sk.pen([[0, 16], [0, 70]], .4, .3, '#9a6b43'); sk.pen([[-20, 8], [20, 8]], 1.7, 1.7, '#9a6b43'); sk.pen([[0, -14], [0, 6]], 1.7, 1.7, '#9a6b43'); }); },
    sleeves(sk, v) { if (v.item || v.busy) return; const [x, y] = v.A[1]; sk.shape(circle(x - 10, y + (v.sit ? 6 : 2), 36), '#c3ccda', { ink: 1.05 }); sk.line(circle(x - 10, y + (v.sit ? 6 : 2), 27), .5, '#7d8496'); sk.shape(circle(x - 10, y + (v.sit ? 6 : 2), 9), '#3a3640', { ink: .7 }); sk.mark(`M${x - 34} ${y - 8}Q${x - 28} ${y - 22} ${x - 14} ${y - 26}`, WHITE, 1.2); } },

  fairy: { about: 'wings of wire and stockings, a petal skirt and a wand with a foil star', head: [{ item: 'flowers', color: '#ff9db0' }],
    wear: { top: 'sundress', color: '#bfe6b0', trim: '#ff9db0', bottom: 'skirt', bottomColor: '#bfe6b0', legs: '#fff3f0', shoes: '#ff9db0' },
    ...wings(sk => { gauze(sk, ['M0 0C10 -60 72 -112 116 -94C136 -68 104 -4 2 8Z', 'M0 8C44 0 100 24 100 52C94 80 34 62 0 20Z'], 'M6 -2C36 -40 70 -72 100 -78M6 -2C44 -28 80 -42 106 -52M8 14C40 18 66 30 84 46', '#6f8fc4'); sk.flat(twinkle(78, -50, 9), WHITE); sk.flat(twinkle(56, 34, 7), WHITE); }),
    body(sk, v) { const y = v.sit ? 162 : 152, l = v.sit ? 40 : 48; for (const [x, c] of [[-40, '#ff9db0'], [40, '#ff9db0'], [-20, '#ffc2cc'], [20, '#ffc2cc'], [0, '#ff9db0']]) sk.shape(`M${x * .7 - 8} ${y}C${x * 1.25 - 20} ${y + l * .5} ${x * 1.25 - 12} ${y + l} ${x * 1.25} ${y + l}C${x * 1.25 + 12} ${y + l} ${x * 1.25 + 20} ${y + l * .5} ${x * .7 + 8} ${y}Z`, c, { ink: .7 }); sk.shape(`M-42 ${y - 6}Q0 ${y + 4} 42 ${y - 6}L42 ${y + 5}Q0 ${y + 15}-42 ${y + 5}Z`, '#7fbf6a', { ink: .65 }); if (!v.back) sk.shape(petals(0, y + 3, 11, 5, 5, .3), GOLD, { ink: .5 }); },
    hand(sk, v, x, y) { const [X, Y] = y < 100 ? [x - 22, y - 40] : [x - 46, y - 24]; sk.pen([[x + 6, y + 4], [X, Y]], 1, .9, '#b97b45'); sk.shape(star(X, Y, 20), FOIL, { ink: .75 }); sk.flat(star(X, Y, 10), GOLD); } },

  bee: { about: 'a striped cushion cover, feelers and two pairs of wings', pose: { rest: [[-68, 108], [-76, 150], [68, 108], [76, 150]], hold: [[-78, 122], [-15, 141], [78, 122], [15, 141]], lap: [[-78, 120], [-40, 170], [78, 120], [40, 170]] },
    wear: { top: 'turtleneck', color: BLACK, bottom: 'shorts', bottomColor: BLACK, legs: BLACK, shoes: GOLD },
    ...wings(sk => gauze(sk, ['M0 0C8 -44 62 -84 102 -72C126 -48 90 -2 2 8Z', 'M0 8C40 2 92 12 94 36C86 60 32 50 0 20Z'], 'M8 -4C34 -34 62 -52 88 -58M8 12C40 14 60 22 78 32', '#7f93b8')),
    body(sk, v) { const b = v.sit ? 192 : 194, d = `M0 95C-40 92-66 116-66 146C-66 180-34 ${b} 0 ${b}C34 ${b} 66 180 66 146C66 116 40 92 0 95Z`; if (!v.sit && v.back) sk.shape('M-10 190L10 190L0 216Z', CARD, { ink: .8 }); sk.shape(d, '#ffcf3f', { ink: 1.1 }); sk.clip(d, () => { for (const y of [114, 146, 178]) sk.flat(`M-80 ${y - 6}Q0 ${y + 8} 80 ${y - 6}L80 ${y + 9}Q0 ${y + 23} -80 ${y + 9}Z`, BLACK); }); sk.shape(d, null, { ink: 1.1, cover: false }); sk.scribble(-34, 134, 22, 9, '#fff0b0', { n: 4, width: .9 }); },
    hat(sk) { sk.tube('M-101 -22C-106 -152 106 -152 101 -22', 8, BLACK, { ink: .7, cap: 'butt' }); both(s => { sk.tube(`M${s * 30} -116C${s * 26} -146 ${s * 50} -152 ${s * 54} -178`, 5, BLACK, { ink: .5 }); sk.shape(petals(s * 56, -188, 13, 9, 9), '#ffcf3f', { ink: .7 }); }); } },

  rabbit: { about: 'long white ears on a band, a cotton wool tail and a felt carrot', head: [{ item: 'bunnyears' }],
    wear: { top: 'pajamas', color: '#f6f1ee', cloth: 'plain', bottom: 'trousers', bottomColor: '#f6f1ee', shoes: '#f6f1ee', shoeStyle: 'slippers' },
    behind(sk, v) { if (v.back) { sk.shape(petals(0, 172, 21, 16, 10), WHITE, { ink: .8 }); sk.scribble(-9, 174, 18, 12, '#d9d0d6', { n: 4, width: .7 }); } },
    body(sk, v) { if (!v.back) { sk.shape('M0 114C24 114 34 134 32 152C30 166-30 166-32 152C-34 134-24 114 0 114Z', '#ffc9cc', { ink: .6 }); ribbon(sk, 0, 106, .5, '#5aa6e8', 0); } },
    face(sk) { snout(sk, '#ff8f9c'); whiskers(sk, '#6a6070'); },
    pose: { rest: [[-70, 114], [-72, 152], [60, 126], [54, 158]] },
    hand(sk, v, x, y) { if (v.sit) return; sk.at(x - 2, y + (y > 100 ? 25 : -25), 1.15, y > 100 ? .12 : 3, 1, () => { for (const a of [-.5, 0, .5]) sk.at(0, -16, 1, a, 1, () => sk.shape('M0 0C-7 -9-6 -21 0 -28C6 -21 7 -9 0 0Z', GREEN, { ink: .55 })); sk.shape('M-12 -14C-4 -20 4 -20 12 -14C12 6 8 28 0 42C-8 28-12 6-12 -14Z', '#ee7c33', { ink: .85 }); sk.pen([[-9, 14], [0, 16]], .4, .3, '#a8481a'); sk.pen([[8, 24], [0, 25]], .4, .3, '#a8481a'); }); } },

  dinosaur: { about: 'all green, with felt teeth, a stuffed tail and spikes down the back',
    wear: { top: 'sweater', color: GREEN, shade: '#4a8640', bottom: 'trousers', bottomColor: GREEN, shoes: GREEN },
    ...onBack((sk, v) => {
      const m = v.back ? -1 : 1, spike = (x, y, a, r = 13) => sk.at(x, y, 1, a, 1, () => sk.shape(`M${-r} 4L0 ${-r * 1.5}L${r} 4Z`, '#ee8a3c', { ink: .7 }));
      if (!v.L.tail) { for (const [x, y, a] of [[60, 176, .7], [88, 194, .8], [116, 211, .9]]) spike(m * x, y, m * a); sk.shape(`M${m * -4} 152C${m * 46} 168 ${m * 84} 210 ${m * 142} 226C${m * 132} 246 ${m * 74} 252 ${m * 34} 230C${m * 14} 218 ${m * 2} 200 ${m * -4} 190Z`, GREEN, { ink: 1.05 }); sk.scribble(m * 60 - 14, 226, 34, 14, '#4a8640', { n: 5, width: .9 }); }
      if (v.back && longHair(v.L)) sk.shape('M-19 34L19 34L24 188Q0 198-24 188Z', GREEN, { ink: .95 }); if (v.back) for (const y of longHair(v.L) ? [58, 82, 106, 130, 154] : [106, 130, 154]) sk.shape(`M-3 ${y + 13}L-11 ${y - 4}L0 ${y - 15}L11 ${y - 4}L3 ${y + 13}Z`, '#ee8a3c', { ink: .7 });
    }),
    legs: (sk, v) => legs(sk, v, (x, a, b) => { if (!v.back) for (const q of [-9, 1, 11]) sk.shape(`M${x + q - 5} ${b + 19}L${x + q + 5} ${b + 19}L${x + q} ${b + 9}Z`, WHITE, { ink: .5 }); }),
    body(sk, v) { if (v.back) return; const d = 'M-22 108Q0 116 22 108C30 128 32 150 30 169Q0 177-30 169C-32 150-30 128-22 108Z'; sk.shape(d, '#f2e2a4', { ink: .65 }); for (const y of [126, 141, 156]) sk.pen([[-27, y], [0, y + 6], [27, y]], .5, .4, '#a8904a'); },
    hood(sk, v) {
      const sp = (x, y, a, r) => sk.at(x, y, 1, a, 1, () => sk.shape(`M${-r} 6L0 ${-r * 1.6}L${r} 6Z`, '#ee8a3c', { ink: .8 }));
      if (v.back) { sk.shape('M-108 18C-124 -90-72 -152 0 -152C72 -152 124 -90 108 18C70 46-70 46-108 18Z', GREEN, { ink: 1.1 }); for (const y of [-122, -84, -46, -8]) sk.shape(`M-4 ${y + 17}L-14 ${y - 4}L0 ${y - 20}L14 ${y - 4}L4 ${y + 17}Z`, '#ee8a3c', { ink: .75 }); return through(sk, v.L, true); }
      sp(-30, -146, -.3, 13); sp(30, -146, .3, 13); sp(0, -152, 0, 16); sk.shape('M-112 2C-126 -96-72 -154 0 -154C72 -154 126 -96 112 2C104 -30 84 -50 56 -56Q0 -70-56 -56C-84 -50-104 -30-112 2Z', GREEN, { ink: 1.1 });
      for (const x of [-62, -40, -20, 0, 20, 40, 62]) { const y = -62 + x * x * .0021; sk.shape(`M${x - 9} ${y - 2}L${x + 9} ${y - 2}L${x} ${y + 17}Z`, WHITE, { ink: .6 }); } const e = v.L.horns || v.L.ears === 'cat' || v.L.hair.style === 'buns' ? 23 : 50; both(s => { sk.shape(circle(s * e, -118, 20), WHITE, { ink: .9 }); sk.shape(circle(s * (e - 3), -114, 9), NIGHT, { ink: .3 }); sk.flat(circle(s * (e - 3) + 3, -118, 3), WHITE); sk.dab(s * 13, -84, 4, 3, '#2f5a2a'); }); through(sk, { ...v.L, hair: { ...v.L.hair, ahoge: null } });
    } },

  detective: { about: 'a checked cape and cap, a magnifying glass and a moustache on two bits of tape',
    wear: { top: 'coat', color: '#c9a06a', trim: '#6b4a35', bottom: 'trousers', bottomColor: '#6b5a4a', shoes: '#4a3426' },
    body(sk, v) { const d = v.back ? 'M-32 88C-62 94-76 128-78 162Q0 178 78 162C76 128 62 94 32 88Z' : 'M-30 88C-60 94-74 128-74 160C-48 158-22 142 0 112C22 142 48 158 74 160C74 128 60 94 30 88L0 106Z'; if (v.back) return; tweed(sk, d); sk.shape('M-28 84L0 108L-13 120L-40 98ZM28 84L0 108L13 120L40 98Z', '#dcb98a', { ink: .8 }); sk.shape(circle(0, 116, 5), '#6b4a35', { ink: .5 }); },
    behind(sk, v) { if (v.back) tweed(sk, 'M-32 86C-64 92-80 128-82 164Q0 182 82 164C80 128 64 92 32 86Z'); }, face(sk) { sk.shape('M0 48C-9 41-24 44-34 56C-24 60-8 59 0 54C8 59 24 60 34 56C24 44 9 41 0 48Z', '#5a3a2c', { ink: .6 }); both(s => sk.flat(box(s * 34 - 7, 48, 14, 7, 1), '#fff3c4d0')); },
    hat(sk, v) { tweed(sk, 'M-100 -62C-104 -122-56 -150 0 -150C56 -150 104 -122 100 -62Q0 -46-100 -62Z', 1.1); both(s => tweed(sk, `M${s * 8} -146C${s * 46} -148 ${s * 88} -122 ${s * 94} -80C${s * 66} -84 ${s * 34} -106 ${s * 8} -146Z`, .85)); tweed(sk, v.back ? 'M-66 -60C-40 -36 40 -36 66 -60Q0 -44-66 -60Z' : 'M-76 -56Q0 -42 76 -56C66 -30 36 -25 0 -25C-36 -25-66 -30-76 -56Z', 1.05); ribbon(sk, 0, -152, .5, '#8a5a3a', 0); },
    hand(sk, v, x, y) { if (v.sit) return; const [X, Y] = y < 100 ? [x - 14, y - 30] : [x - 42, y - 10]; sk.pen([[x + 4, y + 2], [X + 14, Y + 3]], 2.2, 2, '#6b4a35'); sk.shape(circle(X, Y, 21), '#cfeaffb0', { ink: 0, cover: false }); sk.line(circle(X, Y, 21), 1.3, '#a8812e'); sk.mark(`M${X - 11} ${Y - 3}q3 -9 11 -10`, WHITE, 1.1); } },

  clown: { about: 'a red nose, wool for hair, a ruff made of coffee filters and shoes that are far too big',
    wear: { top: 'sweater', color: '#ffd65c', print: ' ', bottom: 'trousers', bottomColor: '#5aa6e8', shoes: RED },
    legs: (sk, v) => legs(sk, v, (x, a, b, w, s) => { const y = b + 1; sk.shape(`M${x - 12} ${y - 4}L${x + 12} ${y - 4}C${x + s * 40} ${y} ${x + s * 40} ${y + 21} ${x + s * 18} ${y + 22}L${x - s * 13} ${y + 22}C${x - s * 16} ${y + 12} ${x - 12} ${y + 4} ${x - 12} ${y - 4}Z`, RED, { ink: .95 }); sk.mark(`M${x + s * 6} ${y + 4}q${s * 12} -3 ${s * 18} 5`, WHITE, 1); }),
    body(sk, v) {
      for (const [x, y, c] of [[-32, 126, '#5aa6e8'], [30, 130, '#7cc7a4'], [-24, 152, '#ff9db0'], [27, 154, '#5aa6e8']]) sk.flat(circle(x, y, 7.5), c); if (!v.back) for (const y of [134, 156]) sk.shape(petals(0, y, 10, 7, 8), RED, { ink: .6 });
    },
    sleeves(sk) {
      const n = 11, at = (i, q) => { const a = i / n * 6.283 + 1.571; return `${(Math.cos(a) * 58 * q).toFixed(1)} ${(98 + Math.sin(a) * 24 * q).toFixed(1)}`; }; let d = `M${at(0, .82)}`; for (let i = 0; i < n; i++) d += `Q${at(i + .5, 1.3)} ${at(i + 1, .82)}`; sk.shape(d + 'Z', WHITE, { ink: .8 }); for (let i = 0; i < n; i++) sk.line(`M${at(i, .4)}L${at(i, .8)}`, .35, '#a9a4b4');
    },
    face(sk) { sk.shape(circle(0, 46, 11.5), RED, { ink: .7 }); sk.flat(circle(-4, 42, 3), '#ffb9b9'); both(s => sk.shape(circle(s * 62, 54, 7), '#ff9db0', { ink: .35, inkColor: '#e2687c' })); },
    hat(sk, v) { both(s => { for (const [x, y, r] of [[104, -34, 25], [116, 0, 26], [106, 32, 22]]) sk.shape(petals(s * x, y, r, r * .74, 9, .22), '#ff7a3c', { ink: .7 }); }); sk.at(26, -106, 1, .18, 1, () => { sk.shape('M-34 0C-36 -44 36 -44 34 0Z', '#4aa365', { ink: .95 }); sk.shape('M-52 -2C-34 -14 34 -14 52 -2C34 12-34 12-52 -2Z', '#4aa365', { ink: .95 }); if (!v.back) { sk.pen([[14, -12], [20, -44]], .8, .7, '#2f7d45'); sk.shape(petals(21, -50, 15, 6, 6, .3), WHITE, { ink: .6 }); sk.flat(circle(21, -50, 5), GOLD); } }); } },

  mermaid: { about: 'a tail sewn from a curtain, over the ordinary clothes', under: ['top', 'bottom', 'neck'], wear: W => ({ ...W, waist: undefined, neck: undefined }),
    low() {},                                              // her skirt stays in the cupboard for once
    body(sk, v) {
      const y = v.sit ? 212 : 222, top = v.sit ? 150 : 146, q = v.step * 5, d = v.sit ? `M-50 150C-66 168-62 196-38 ${y}L38 ${y}C62 196 66 168 50 150Z` : `M-50 146C-62 170-50 204-32 ${y}L32 ${y}C50 204 62 170 50 146Z`;
      both(s => { sk.shape(`M${s * 16 + q} ${y - 10}C${s * 40 + q} ${y - 16} ${s * 74 + q} ${y - 14} ${s * 98 + q} ${y + 12}C${s * 80 + q} ${y + 10} ${s * 72 + q} ${y + 14} ${s * 66 + q} ${y + 24}C${s * 50 + q} ${y + 14} ${s * 34 + q} ${y + 12} ${s * 20 + q} ${y + 8}Z`, '#8fe3d2', { ink: .95 }); sk.pen([[s * 26 + q, y - 4], [s * 54 + q, y - 2], [s * 78 + q, y + 6]], .5, .3, '#2f8f88'); }); sk.shape(d, '#3fb8a8', { ink: 1.05 });
      sk.clip(d, () => { for (let Y = 168, r = 0; Y < y; Y += 12, r++) { let p = ''; for (let x = -63 + (r % 2) * 9; x < 60; x += 18) p += `M${x} ${Y}a9 9 0 0 0 18 0`; sk.mark(p, r % 2 ? '#2a8d86' : '#a5efe0', .75); } });
      sk.shape(`M-52 ${top - 5}Q0 ${top + 7} 52 ${top - 5}L54 ${top + 10}Q0 ${top + 23}-54 ${top + 10}Z`, '#8fe3d2', { ink: .8 }); if (v.back) { pin(sk, -16, top + 8, .1); return pin(sk, 20, top + 8, -.1); } pin(sk, 12, top + 11, -.06);
      sk.line('M-32 88Q0 128 32 88', .5, '#b98a3a'); for (const [x, Y, c] of [[-18, 105, WHITE], [0, 112, '#ffb9a0'], [18, 105, WHITE]]) sk.shape(`M${x} ${Y + 11}C${x - 12} ${Y + 6} ${x - 11} ${Y - 7} ${x} ${Y - 7}C${x + 11} ${Y - 7} ${x + 12} ${Y + 6} ${x} ${Y + 11}Z`, c, { ink: .55 });
    },
    hood(sk, v) { if (!v.back) sk.at(54, -88, 1, .3, 1, () => { sk.shape(star(0, 0, 25, .5), '#ff9a6a', { ink: .8 }); for (let i = 0; i < 5; i++) { const a = i / 5 * 6.283 - 1.571; sk.dab(Math.cos(a) * 11, Math.sin(a) * 11, 2, 2, '#fff0d8'); } }); } },

  angel: { about: 'a white nightshirt, cardboard wings and a halo of tinsel on a wire', wear: { top: 'dress', color: WHITE, collar: 'none', bottom: 'long', bottomColor: WHITE, shade: '#d5dcee', shoes: '#f2ead8' },
    ...wings(sk => { sk.shape('M0 -2C22 -58 74 -92 122 -80C132 -68 128 -54 120 -44C126 -36 120 -22 108 -14C112 -4 104 10 90 14C92 26 78 36 62 32C48 40 14 34 0 18Z', WHITE, { ink: 1 }); for (const p of [[[20, -8], [70, -48], [112, -46]], [[22, 0], [68, -26], [102, -16]], [[22, 10], [56, -4], [84, 12]]]) sk.pen(p, .55, .3, '#9fb0d8'); }),
    body(sk, v) { rope(sk, v, 150, '#f0c04a'); if (!v.back) both(s => sk.pen([[s * 14, 92], [s * 9, 104], [0, 110]], .6, .5, '#e6b34a')); },
    hat(sk, v) { sk.line(v.back ? 'M0 -60C8 -110 10 -140 8 -162' : 'M10 -112C14 -130 12 -146 8 -160', .7, '#8a8ea0'); sk.tube('M-54 -172C-54 -190 54 -190 54 -172C54 -154-54 -154-54 -172Z', 9, GOLD, { ink: .7 }); for (let i = 0; i < 10; i++) { const a = i / 10 * 6.283; sk.mark(`M${Math.cos(a) * 54 - 4} ${-172 + Math.sin(a) * 14 - 4}l8 8m0 -8l-8 8`, '#fff6cf', .55); } } },

  shepherd: { about: 'a sheepskin, a tea towel round the head, a crook and a toy lamb', pose: { rest: [[-70, 112], [-94, 146], [64, 124], [56, 152]] },
    wear: { top: 'turtleneck', color: '#b98d5e', shade: '#94693c', bottom: 'long', bottomColor: '#b98d5e', shoes: '#7a5236' },
    body(sk, v) { const d = v.back ? 'M-36 92C-46 116-50 142-50 164C-26 174 26 174 50 164C50 142 46 116 36 92Z' : 'M-36 92C-46 116-50 142-50 164L-14 170C-8 140-10 116-16 92ZM36 92C46 116 50 142 50 164L14 170C8 140 10 116 16 92Z'; sk.shape(d, '#fbf3e2', { ink: .95 }); for (const [x, y] of v.back ? [[-24, 112], [6, 106], [28, 122], [-30, 138], [-4, 134], [24, 148], [-14, 158]] : [[-28, 110], [-32, 132], [-26, 152], [28, 110], [32, 132], [26, 152]]) sk.pen([[x - 6, y], [x, y - 6], [x + 6, y], [x + 1, y + 4]], .5, .35, '#b9a98a'); rope(sk, v, 152); },
    hood(sk, v) {
      if (v.back) { const d = 'M-108 100C-122 0-104 -128 0 -128C104 -128 122 0 108 100Q0 124-108 100Z'; sk.shape(d, WHITE, { ink: 1.05 }); sk.clip(d, () => { for (const x of [-78, -66, 66, 78]) sk.mark(`M${x} -130L${x * 1.2} 130`, '#5a86d0', 1.1); sk.mark('M-120 84Q0 108 120 84', '#5a86d0', 1.1); }); }
      else { const d = 'M-78 76C-100 82-118 78-122 66C-126 -30-104 -130 0 -130C104 -130 126 -30 122 66C118 78 100 82 78 76C96 20 84 -58 0 -62C-84 -58-96 20-78 76Z'; sk.shape(d, WHITE, { ink: 1.05 }); sk.clip(d, () => { sk.mark('M-112 90C-118 -20-96 -112 0 -116C96 -112 118 -20 112 90', '#5a86d0', 1.1); sk.mark('M-101 90C-108 -10-88 -98 0 -102C88 -98 108 -10 101 90', '#5a86d0', .7); }); }
      sk.tube(v.back ? 'M-110 -40Q0 -16 110 -40' : 'M-110 -40C-70 -78 70 -78 110 -40', 11, '#8a5a3a', { ink: .75, cap: 'butt' }); through(sk, v.L, v.back);
    },
    last(sk, v) { if (v.item || v.busy || v.sit) return; const m = v.back ? -1 : 1, [x, y] = v.A[1], X = m * (x - 4); sk.tube(`M${X} 246L${X} ${Math.min(-6, y - 90)}c0 -34 ${m * -40} -34 ${m * -40} -2c0 14 ${m * 14} 18 ${m * 18} 8`, 9, '#a8733f', { ink: .9 }); sk.shape(circle(m * x, y, 9.5), v.W.hand || v.skin, { ink: .75 }); },
    hand(sk, v) { const [x, y] = v.A[3]; if (v.sit || y < 100) return; for (const q of [-8, 16]) sk.pen([[x + q, y + 12], [x + q, y + 34]], 1.7, 1.5, '#3a3640'); sk.shape(petals(x + 5, y + 4, 28, 22, 10, .2), '#fffaf0', { ink: .85 }); sk.shape(`M${x + 24} ${y - 22}C${x + 44} ${y - 26} ${x + 54} ${y - 10} ${x + 48} ${y + 2}C${x + 40} ${y + 10} ${x + 26} ${y + 6} ${x + 22} ${y - 6}Z`, '#6a5f70', { ink: .75 }); sk.shape(`M${x + 26} ${y - 18}C${x + 14} ${y - 22} ${x + 10} ${y - 12} ${x + 24} ${y - 8}Z`, '#6a5f70', { ink: .55 }); sk.dab(x + 38, y - 11, 3, 3.4, WHITE); sk.flat(petals(x + 28, y - 25, 8, 6, 6), '#fffaf0'); } },

  star: { about: 'the one over Bethlehem, cut out of a very large box and painted gold', wear: { top: 'dress', color: '#ffe38a', collar: 'none', bottom: 'skirt', bottomColor: '#ffe38a', bottomTrim: '#e6a93a', legs: '#fffdf5', shoes: '#e6b34a' },
    behind(sk, v) { if (v.back) return; streamers(sk, 1); sk.shape(star(0, -20, 166, .66), GOLD, { ink: 1.15 }); sk.line(star(0, -20, 148, .66), .5, '#d9992c'); },
    last(sk, v) { if (!v.back) return; streamers(sk, -1); sk.shape(star(0, -20, 166, .66), CARD, { ink: 1.15 }); sk.shape(box(-34, -40, 68, 46, 3), mix(CARD, '#ffffff', .22), { ink: .6 }); tape(sk, -34, -18, 30, 1.4); tape(sk, 34, -18, 30, 1.7); both(s => sk.pen([[s * 20, 20], [s * 34, 60], [s * 30, 96]], .9, .9, '#fffdf5')); sk.scribble(-78, -50, 28, 18, '#a87a45', { n: 4, width: .9 }); },
    body(sk, v) { if (!v.back) { sk.shape(star(0, 132, 15), WHITE, { ink: .6 }); for (const [x, y] of [[-30, 172], [2, 178], [32, 172]]) sk.flat(star(x, y, 6), WHITE); } } },

  princess: { about: 'a curtain with the rings still on, and a paper crown', head: [{ item: 'papercrown' }],
    wear: { top: 'dress', color: '#ff9fb6', collar: 'none', bottom: 'long', bottomColor: '#ff9fb6', bottomTrim: WHITE, panel: '#ffe3ea', shoes: '#e6b34a' }, ...caped('#7c6bc9', '#a99be0', 100, 228),
    body(sk, v) { if (v.back) return; both(s => { sk.shape(`M${s * 10} 92L${s * 40} 90L${s * 46} 104L${s * 22} 112Z`, '#7c6bc9', { ink: .75 }); for (const x of [22, 36]) sk.line(circle(s * x, 101, 5), .55, '#b98a3a'); }); sk.line('M-24 98Q0 128 24 98', .4, '#b98a3a'); [[-17, 106], [-9, 111], [0, 113], [9, 111], [17, 106]].forEach(([x, y], i) => sk.shape(box(x - 4.5, y - 3.5, 9, 7, 3), i % 2 ? '#ffe9b0' : '#f3c878', { ink: .4 })); sk.shape('M-42 146Q0 156 42 146L42 158Q0 168-42 158Z', WHITE, { ink: .65 }); sk.shape('M0 164L-10 152L0 144L10 152Z', '#5ad0e6', { ink: .55 }); } },

  scarecrow: { about: 'straw in every sleeve and a broomstick through both of them', pose: { rest: [[-68, 104], [-112, 110], [68, 104], [112, 110]] },
    wear: { top: 'sweater', color: '#c9503a', cloth: 'check', clothColors: ['#e58a5a'], print: ' ', bottom: 'trousers', bottomColor: '#5f78a8', shoes: '#7a5236', shoeStyle: 'boots' },
    legs: (sk, v) => { legs(sk, v, (x, a, b, w, s) => { straw(sk, x, b - 8, s < 0 ? 2.3 : .84, 4, 19); if (s > 0) patch(sk, x, a + 12, 18, '#ffd65c', .1); }); },
    body(sk, v) { rope(sk, v, 158); if (!v.back) { patch(sk, -24, 134, 22, '#7cc7a4', -.15); straw(sk, 0, 108, 1.571, 7, 17); } else patch(sk, 16, 132, 24, '#ffd65c', .15); },
    hand(sk, v) { if (!v.arms && !v.sit) sk.pen([[-141, 113], [0, 103], [141, 113]], 1.9, 1.9, '#9a6b43'); }, sleeves: (sk, v) => both(s => { const [x, y, a] = along(v, s, .97); straw(sk, x, y, a, 5, 20); }),
    face(sk) { sk.shape('M-9 40L10 43L-3 54Z', '#ee8a3c', { ink: .55 }); both(s => { sk.line(`M${s * 17} 57Q${s * 28} 56 ${s * 35} 49`, .5); for (const [x, y] of [[22, 56], [29, 53.5]]) sk.line(`M${s * x} ${y - 4}l${s * 1.5} 8`, .42); }); },
    hat(sk, v) {
      straw(sk, -96, -52, 2.5, 4, 22); straw(sk, 98, -56, .7, 4, 22); sk.shape('M-58 -84C-58 -134-40 -166 4 -164C46 -164 58 -130 60 -86Z', '#d9a94a', { ink: 1.05 }); sk.shape('M-60 -102Q0 -88 60 -104L62 -86Q0 -70-62 -84Z', '#8a3f34', { ink: .75 }); sk.shape('M-136 -62C-104 -84-70 -88 0 -84C70 -88 108 -86 136 -66L118 -62L122 -52L96 -58L84 -50C40 -58-40 -58-86 -50L-98 -56L-122 -50L-116 -60Z', '#ecc75f', { ink: 1.05 }); for (const p of [[[-100, -68], [-60, -72]], [[44, -74], [96, -70]], [[-34, -140], [10, -148]], [[-10, -120], [36, -126]]]) sk.pen(p, .45, .3, '#a87a28');
      if (!v.back) { patch(sk, 26, -124, 24, '#7fa6e0', .2); sk.save().move(-84, -92); sk.shape('M-22 0C-26 -22-4 -34 12 -26C24 -40 40 -34 40 -22L52 -17L39 -13C36 4 16 12 0 8L-14 16L-34 14L-24 4Z', '#3a3648', { ink: .8 }); sk.dab(30, -22, 3, 3, WHITE); sk.flat('M40 -21L52 -17L39 -13Z', '#ffb52e'); sk.pen([[-6, -8], [8, -4], [16, -12]], .5, .4, '#8a86a8'); sk.restore(); }
    } },
};

// ---- putting it on ------------------------------------------------------------------------
const PLAIN = {}, SMALL = i => !BIG_HATS.has(i.item) && !FEAST_HATS.includes(i.item);
// Her sister's hair as a wig, with a lock of her own that got out.
const WIG = { hood(sk, v) { if (!v.back) { const c = v.L.earColor; sk.shape('M-64 -20C-80 -4-74 18-88 34C-66 30-50 8-52 -14Z', c, { ink: .7 }); sk.shape('M-50 -16C-58 -2-54 10-62 22C-46 16-38 0-42 -14Z', c, { ink: .6 }); } } };

// A look with the costume on, and what there is to draw besides.
export function disguise(L) {
  const name = L.costume, S = name?.startsWith('as:') && CAST[name.slice(3)]?.[0], C = S ? WIG : COSTUMES[name]; if (!C) return [L, PLAIN];
  const made = { ...L.made }, wear = S ? S.wear : typeof C.wear === 'function' ? C.wear(L.wear, L) : C.wear || L.wear, W = { ...wear, pack: S ? wear.pack : undefined, held: L.wear.held };
  if (L.wear.legs === 'ink') W.legs = 'ink'; else if (W.legs === 'ink') Object.assign(W, { legs: '#26242e', shoes: '#26242e' });          // nobody else has ink for feet
  for (const k of ['top', 'bottom', 'neck']) if (!C.under?.includes(k)) delete made[k];
  const hat = S || C.head || C.hood || C.hat, own = made.hat && (!hat || C.keeps || L.over === 'hat'), more = typeof C.head === 'function' ? C.head(L) : C.head || []; if (!own) delete made.hat;
  if (S) return [{ ...L, made, wear: W, hair: S.hair, earColor: L.hair.color, head: S.head, glasses: S.glasses || (L.glasses === 'shades' ? null : L.glasses) }, WIG];
  return [{ ...L, made, wear: W, head: [...(hat && !C.keeps ? L.head.filter(SMALL) : L.head), ...(own ? [] : more)], glasses: C.face && L.glasses === 'shades' ? null : L.glasses }, own && !C.keeps ? { ...C, hat: undefined, hood: C.helmet ? undefined : C.hood } : C];
}
