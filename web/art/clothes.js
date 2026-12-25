// Everything below the chin: arms, legs, and what goes over them.
//
// A garment is an entry in a table. `about` is what the wardrobe says about it,
// so the crew chooses from exactly what can be drawn here.
//
// Shoulders are at y=92, hips at 160, the hem of a skirt at 188, the floor at 248.

import { WHITE, circle, box, star, petals, mix, write } from './sketch.js';
import { SKIN, both, ribbon, whale, knot } from './head.js';

const NIGHT = '#1b1a2a', GOLD = '#ffd65c', AMBER = '#f0a030';

// ---- arms and legs ----------------------------------------------------------
const quad = (a, b, c, t) => { const u = 1 - t; return [u * u * a[0] + 2 * u * t * b[0] + t * t * c[0], u * u * a[1] + 2 * u * t * b[1] + t * t * c[1]]; };
export function limb(sk, a, b, c, w0, w1, color, ink = .95) {
  const L = [], R = [], n = 9;
  for (let i = 0; i <= n; i++) {
    const t = i / n, u = 1 - t, [x, y] = quad(a, b, c, t);
    let dx = 2 * u * (b[0] - a[0]) + 2 * t * (c[0] - b[0]), dy = 2 * u * (b[1] - a[1]) + 2 * t * (c[1] - b[1]); const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l;
    const w = (w0 + (w1 - w0) * t) / 2; L.push([x - dy * w, y + dx * w]); R.push([x + dy * w, y - dx * w]);
  }
  const p = v => `${v[0].toFixed(1)} ${v[1].toFixed(1)}`;
  sk.shape(`M${L.map(p).join('L')}L${R.reverse().map(p).join('L')}Z`, color, { ink });
}

const ARMS_OF = { sweater: { cuff: true }, tee: { short: true }, robe: { wide: true }, bare: {} };             // for tops they made themselves
export function sleeveArm(sk, W, [elbow, wrist], s, skin = SKIN) {
  const T = W.arm ? ARMS_OF[W.arm] : TOPS[W.top] || TOPS.sweater, c = W.sleeve || T.sleeveColor || W.color, shoulder = [s * 31, 103];
  sk.shape(circle(wrist[0], wrist[1], 9.5), W.hand || skin, { ink: .75 });
  if (T.short) {                                               // bare forearm, then the sleeve over it
    const mid = [(shoulder[0] + elbow[0]) / 2, (shoulder[1] + elbow[1]) / 2], end = quad(shoulder, elbow, wrist, .52);
    limb(sk, shoulder, elbow, wrist, 19, 17, skin, .85); limb(sk, shoulder, mid, end, 30, 32, c); return;
  }
  const dx = wrist[0] - elbow[0], dy = wrist[1] - elbow[1], l = Math.hypot(dx, dy) || 1, end = [wrist[0] - dx / l * 9, wrist[1] - dy / l * 9];
  limb(sk, shoulder, elbow, end, T.puffy ? 30 : 25, T.wide ? 34 : T.puffy ? 23 : 22, c);
  const across = (r, back) => [[end[0] - dy / l * r - dx / l * back, end[1] + dx / l * r - dy / l * back], [end[0] + dy / l * r - dx / l * back, end[1] - dx / l * r - dy / l * back]];
  if (T.cuff) sk.pen(across(10, 7), .4, .4);
  if (T.wide || (!W.arm && W.top === 'gown')) { const [a, b] = across(12, 0); sk.pen([a, [end[0], end[1] + 3], b], .5, .5, W.trim || '#a79fb8'); }
}

const SHOES = {
  flats: { about: 'plain shoes', draw: (sk, x, y, c) => sk.shape(`M${x - 14} ${y}C${x - 16} ${y + 18} ${x - 14} ${y + 22} ${x + 2} ${y + 22}C${x + 18} ${y + 22} ${x + 18} ${y + 14} ${x + 13} ${y}Z`, c, { ink: .9 }) },
  trainers: { about: 'trainers with thick soles', draw: (sk, x, y, c, W) => { sk.shape(`M${x - 15} ${y - 3}C${x - 18} ${y + 14} ${x - 18} ${y + 18} ${x + 1} ${y + 18}C${x + 20} ${y + 18} ${x + 20} ${y + 10} ${x + 14} ${y - 3}Z`, c, { ink: .9 }); sk.shape(box(x - 18, y + 14, 38, 9, 4), W.soles || WHITE, { ink: .8 }); sk.pen([[x - 7, y + 4], [x + 8, y + 3]], .4, .3, WHITE); sk.pen([[x - 6, y + 9], [x + 9, y + 8]], .4, .3, WHITE); } },
  boots: { about: 'heavy boots', draw: (sk, x, y, c, W) => { sk.shape(`M${x - 14} ${y - 17}L${x + 13} ${y - 17}L${x + 14} ${y + 4}C${x + 21} ${y + 8} ${x + 20} ${y + 17} ${x + 18} ${y + 18}L${x - 17} ${y + 18}C${x - 18} ${y + 6} ${x - 15} ${y - 4} ${x - 14} ${y - 17}Z`, c, { ink: .95 }); sk.shape(box(x - 19, y + 15, 40, 8, 3), W.soles || '#3a3640', { ink: .8 }); for (const k of [-10, -3, 4]) sk.pen([[x - 6, y + k], [x + 7, y + k + 1]], .35, .3, mix(c, '#ffffff', .5)); } },
  slippers: { about: 'soft slippers', draw: (sk, x, y, c) => { sk.shape(`M${x - 17} ${y + 6}C${x - 18} ${y + 20} ${x - 14} ${y + 23} ${x + 2} ${y + 23}C${x + 21} ${y + 23} ${x + 20} ${y + 10} ${x + 14} ${y + 5}Z`, c, { ink: .9 }); sk.shape(box(x - 17, y + 1, 32, 9, 4), WHITE, { ink: .7 }); } },
};
export const SHOE_STYLES = Object.fromEntries(Object.entries(SHOES).map(([k, v]) => [k, v.about]));

// Inky has no feet as such.
function drips(sk, sit, phase) {
  const y = sit ? 14 : 0, w = Math.sin(phase * .7) * 3, c = '#17161d';
  sk.shape(`M-44 ${176 + y}C-37 196-32 200-30 214C-28 224-25 216-23 206C-19 222-13 236-9 246C-5 254-2 254 0 ${246 + w}C3 234 8 224 12 208C15 218 16 230 20 ${234 - w}C24 230 24 214 28 204C33 196 40 190 44 ${176 + y}Z`, c, { ink: .8 });
  for (const [a, b, r] of [[-28, 232, 3], [21, 246 - w * 2, 3.4], [10, 238, 2.4]]) sk.shape(circle(a, b, r), c, { ink: .3 });
  sk.shape(`M-30 249C-20 243 22 243 32 249C22 254-20 254-30 249Z`, c, { ink: .4 }); sk.mark('M-18 200L-12 222', '#8a86a8', .5);
}

export function legs(sk, L, { sit, step, phase }) {
  const W = L.wear, skin = L.skin || SKIN, trousers = W.bottom === 'trousers';
  if (W.legs === 'ink') return drips(sk, sit, phase);
  const shoe = SHOES[W.shoeStyle] || SHOES.flats, sc = W.shoes || '#3b2f3f', lc = trousers ? W.bottomColor || W.color : W.legs || skin, wide = trousers ? 10 : 0;
  for (const s of [-1, 1]) {
    const x = 17 * s, swing = s < 0 ? step : -step;
    if (sit) {
      const d = Math.sin(phase) * 3 * s; limb(sk, [x * 1.3, 170], [x * 1.35, 194], [x * 1.3 + d, 216], 27 + wide, 22 + wide, lc, .85);
      if (W.socks && !trousers) limb(sk, [x * 1.33 + d * .5, 200], [x * 1.32 + d * .8, 208], [x * 1.3 + d, 217], 24, 23, W.socks, .7);
      shoe.draw(sk, x * 1.3 + d, 214, sc, W); continue;
    }
    sk.save().move(swing * 9, -Math.max(0, swing) * 10); limb(sk, [x, 178], [x, 204], [x, 230], 23 + wide, 20 + wide, lc, .85);
    if (W.socks && !trousers) limb(sk, [x, 208], [x, 218], [x, 230], 22, 21, W.socks, .7);
    if (trousers && W.pockets) { sk.shape(box(x + (s < 0 ? -18 : 2), 188, 16, 18, 3), mix(lc, '#ffffff', .1), { ink: .6 }); }
    shoe.draw(sk, x, 226, sc, W); sk.restore();
  }
}

// ---- cloth with something on it ----------------------------------------------
export const CLOTHS = ['plain', 'pixels', 'stripes', 'dots', 'stars', 'check', 'flowers'];
function cloth(sk, d, W, y0 = 84, y1 = 200) {
  const p = W.cloth; if (!p || p === 'plain') return;
  const cs = W.clothColors || [mix(W.color, '#ffffff', .55)];
  sk.clip(d, () => {
    if (p === 'pixels') { let i = 0; for (let y = y0; y < y1; y += 9) for (let x = -72; x < 72; x += 9) { i++; const k = (Math.abs(x * 31 + y * 17) * 7 + i * i * 13) % 11; if (k < cs.length * 2) sk.flat(`M${x} ${y}h${k % 3 ? 9 : 18}v9h-${k % 3 ? 9 : 18}Z`, cs[k % cs.length]); } }
    if (p === 'stripes') for (let y = y0; y < y1; y += 14) sk.flat(`M-90 ${y}h180v6h-180Z`, cs[0]);
    if (p === 'dots') for (let y = y0, r = 0; y < y1; y += 15, r++) for (let x = -80 + (r % 2) * 9; x < 80; x += 18) sk.flat(circle(x, y, 3.4), cs[(r + (x | 0)) % cs.length] || cs[0]);
    if (p === 'stars') for (let y = y0 + 6, r = 0; y < y1; y += 20, r++) for (let x = -76 + (r % 2) * 13; x < 80; x += 26) sk.flat(star(x, y, 6), cs[0]);
    if (p === 'check') for (let y = y0, r = 0; y < y1; y += 11, r++) for (let x = -88 + (r % 2) * 11; x < 90; x += 22) sk.flat(`M${x} ${y}h11v11h-11Z`, cs[0]);
    if (p === 'flowers') for (let y = y0 + 8, r = 0; y < y1; y += 22, r++) for (let x = -74 + (r % 2) * 14; x < 80; x += 28) { sk.flat(petals(x, y, 7, 3, 5, .3), cs[r % cs.length]); sk.flat(circle(x, y, 2.2), GOLD); }
  });
}

// ---- bottoms ------------------------------------------------------------------
export const BOTTOMS = { skirt: 'a knee-length skirt', long: 'a long skirt', shorts: 'shorts', trousers: 'trousers' };
export function bottoms(sk, W, sit) {
  const c = W.bottomColor || W.color;
  if (W.waist && !sit) sk.shape('M-46 150L-66 204C-58 210-44 208-36 202L36 202C44 208 58 210 66 204L46 150Z', W.waist, { ink: .85 });        // the back of a jacket tied round her
  if (W.bottom === 'trousers') { sk.shape(sit ? 'M-42 152C-56 166-58 182-50 192C-20 200 20 200 50 192C58 182 56 166 42 152Z' : 'M-41 148C-46 164-46 178-42 194L-3 194L0 180L3 194L42 194C46 178 46 164 41 148Z', c); if (!sit) sk.line('M0 160L0 180', .5); return; }
  if (W.bottom === 'shorts') { if (sit) sk.shape('M-42 152C-54 166-54 178-46 188C-20 196 20 196 46 188C54 178 54 166 42 152Z', c); else both(s => sk.shape(`M${s * 2} 152L${s * 42} 150L${s * 38} 194L${s * 5} 194Z`, c)); return; }
  if (W.bottom === 'long') {
    const d = 'M-36 146C-50 170-66 200-76 226C-40 238 40 238 76 226C66 200 50 170 36 146Z';
    sk.shape(d, c); cloth(sk, d, W, 146, 240);
    sk.clip(d, () => {
      if (W.panel) { sk.flat('M-14 146L-30 240L30 240L14 146Z', W.panel); sk.pen([[-14, 150], [-30, 236]], .5, .5); sk.pen([[14, 150], [30, 236]], .5, .5); }
      if (W.bottomTrim) sk.mark('M-80 219C-40 230 40 230 80 219', W.bottomTrim, 1.1);
      if (W.shade) both(s => sk.scribble(s * 46 - 12, 196, 24, 44, W.shade, { n: 5, width: .8 }));
      for (const x of [-34, 34]) sk.pen([[x * .7, 160], [x * 1.4, 224]], .5, .25);
    });
    return;
  }
  const d = sit ? 'M-44 154C-60 168-62 184-54 193C-20 201 20 201 54 193C62 184 60 168 44 154C20 165-20 165-44 154Z' : 'M-38 146C-46 164-56 176-60 188C-30 196 30 196 60 188C56 176 46 164 38 146Z';
  sk.shape(d, c); cloth(sk, d, W, 146, 200);
  if (sit) { if (W.bottomTrim) sk.mark('M-50 187C-20 195 20 195 50 187', W.bottomTrim, .6); for (const x of [-24, 2, 28]) sk.pen([[x * .8, 170], [x * 1.15, 193]], .5, .3); return; }
  for (const x of [-26, -4, 20]) sk.pen([[x * .8, 158], [x * 1.25, 190]], .55, .35);
  if (W.bottomTrim) sk.mark('M-56 181C-28 188 28 188 56 181', W.bottomTrim, .6);
}

// ---- tops ---------------------------------------------------------------------
const TORSO = 'M-34 92C-40 116-42 140-42 160C-20 166 20 166 42 160C42 140 40 116 34 92Z';
const LOOSE = 'M-36 92C-48 118-50 146-50 168C-28 176 28 176 50 168C50 146 48 118 36 92Z';
const BIG = 'M-36 92C-49 118-54 150-56 182C-28 190 28 190 56 182C54 150 49 118 36 92Z';
const plain = d => (sk, W) => { sk.shape(d, W.color); cloth(sk, d, W); };
const print = (sk, W, y, h, x = 0) => { if (W.print) write(sk, String(W.print).slice(0, 5), x, y, h, W.printColor || (lum(W.color) > .55 ? '#28396b' : WHITE), 1.05); };
const lum = c => { const p = i => parseInt(c.slice(i, i + 2), 16) / 255; return .3 * p(1) + .59 * p(3) + .11 * p(5); };

// loose: worn over the skirt. onePiece: is its own skirt.
export const TOPS = {
  sweater: { about: 'a big warm sweater', loose: true, cuff: true,
    body(sk, W) { sk.shape(LOOSE, W.color); cloth(sk, LOOSE, W); sk.pen([[-48, 157], [-24, 164], [0, 165], [24, 164], [48, 157]], .5, .5); for (let x = -40; x <= 40; x += 11) sk.pen([[x, 161], [x, 169]], .35, .3); if (!W.print) sk.scribble(-20, 128, 34, 24, W.shade || mix(W.color, '#8a6a3a', .25), { n: 5, width: .85 }); },
    detail(sk, W) { print(sk, W, 132, 22); sk.shape('M-30 84C-34 100-20 106 0 106C20 106 34 100 30 84Z', W.color, { ink: .9 }); } },
  hoodie: { about: 'a hoodie with a pocket', loose: true, cuff: true,
    body(sk, W) { sk.shape(LOOSE, W.color); cloth(sk, LOOSE, W); sk.shape('M-26 146L26 146L34 166L-34 166Z', mix(W.color, lum(W.color) < .3 ? '#ffffff' : NIGHT, .12), { ink: .6 }); },
    detail(sk, W) { print(sk, W, 131, 18); sk.shape('M-42 84C-48 108-22 114 0 114C22 114 48 108 42 84Z', W.color, { ink: .95 }); if (!W.neck && !W.print) both(s => sk.pen([[s * 12, 112], [s * 14, 131]], .5, .4, lum(W.color) > .6 ? '#8a8578' : WHITE)); } },
  tee: { about: 'a t-shirt a size too big', loose: true, short: true, body: plain(BIG),
    detail(sk, W) { print(sk, W, 136, 30); sk.shape('M-23 83C-20 103 20 103 23 83L15 81C11 93-11 93-15 81Z', mix(W.color, '#ffffff', .2), { ink: .7 }); } },
  polo: { about: 'a polo shirt', short: true, body: plain(TORSO),
    detail(sk, W) { const c = mix(W.color, '#ffffff', lum(W.color) < .3 ? .14 : .35); sk.line('M0 100L0 126', .5, lum(W.color) < .3 ? '#8a8698' : undefined); for (const y of [111, 121]) sk.flat(circle(0, y, 2.4), WHITE); both(s => sk.shape(`M${s * 24} 83L0 100L${s * 10} 113L${s * 33} 97Z`, c, { ink: .75 })); print(sk, W, 126, 14, 15); } },
  turtleneck: { about: 'a fine turtleneck', cuff: true, body: plain(TORSO),
    detail(sk, W) { sk.shape(box(-23, 80, 46, 21, 9), W.color, { ink: .8 }); sk.pen([[-19, 92], [0, 95], [19, 92]], .4, .3); sk.scribble(-14, 134, 30, 26, W.shade || mix(W.color, NIGHT, .16), { n: 5, width: .7 }); } },
  jacket: { about: 'a jacket with bright lapels, open over a shirt', cuff: true,
    body(sk, W) { sk.shape(TORSO, W.under || WHITE); print(sk, { ...W, color: W.under || WHITE }, 136, 15); },
    detail(sk, W) { both(s => { sk.shape(`M${s * 12} 90L${s * 36} 90C${s * 44} 118 ${s * 47} 144 ${s * 47} 166L${s * 16} 169C${s * 15} 140 ${s * 14} 116 ${s * 12} 90Z`, W.color); sk.shape(`M${s * 11} 86L${s * 28} 88L${s * 30} 112L${s * 23} 116L${s * 17} 134L${s * 11} 104Z`, (s > 0 && W.trim2) || W.trim || GOLD, { ink: .75 }); }); } },
  coat: { about: 'a winter coat with buttons', cuff: true, body: plain(TORSO), detail(sk, W) { for (const y of [122, 138, 153]) both(s => sk.shape(circle(s * 11, y, 4), W.trim || GOLD, { ink: .45 })); sk.line('M0 100L0 162', .4); sk.shape('M-32 84L0 104L-14 118L-37 98ZM32 84L0 104L14 118L37 98Z', mix(W.color, '#ffffff', .15), { ink: .8 }); } },
  pajamas: { about: 'pyjamas with stars', loose: true, cuff: true,
    body(sk, W) { sk.shape(LOOSE, W.color); if (W.cloth) cloth(sk, LOOSE, W); else for (const [x, y] of [[-26, 118], [22, 112], [-10, 140], [30, 146], [-34, 154]]) sk.flat(star(x, y, 6), W.trim || '#fff3b0'); sk.pen([[0, 104], [0, 168]], .5, .5); }, detail(sk) { sk.shape('M-28 86L0 108L28 86L22 82L-22 82Z', WHITE, { ink: .8 }); } },
  pinafore: { about: 'a pinafore over a white blouse', puffy: true, sleeveColor: WHITE, body: sk => sk.shape(TORSO, WHITE),
    detail(sk, W) { const c = W.color; both(s => sk.shape(`M${s * 18} 98L${s * 30} 98L${s * 33} 150L${s * 21} 152Z`, c, { ink: .75 })); sk.shape('M-40 142L40 142L43 162L-43 162Z', c, { ink: .8 }); both(s => sk.flat(circle(s * 27, 151, 3.6), GOLD)); sk.shape('M-36 90C-34 112-14 118 0 122C14 118 34 112 36 90L16 88L0 102L-16 88Z', WHITE, { ink: .85 }); ribbon(sk, 0, 116, .56, W.bow || c, 0); } },
  sailor: { about: 'a sailor blouse with a bow', cuff: true, body: plain(TORSO),
    detail(sk, W) { sk.shape('M-36 90C-34 116-12 122 0 124C12 122 34 116 36 90L14 88L0 104L-14 88Z', W.collar || WHITE, { ink: .85 }); sk.mark('M-28 100C-24 112-10 115 0 117C10 115 24 112 28 100', W.color, .5); ribbon(sk, 0, 116, .5, W.bow || WHITE, 0); } },
  dress: { about: 'a dress with a white collar', puffy: true, body: plain(TORSO), detail(sk, W) { if (W.collar !== 'none') sk.shape('M-26 90C-22 108 22 108 26 90L31 97C24 118-24 118-31 97Z', WHITE, { ink: .7 }); if (W.bow || W.trim) ribbon(sk, 0, 150, .62, W.bow || W.trim, 0); } },
  sundress: { about: 'a sleeveless dress', short: true, body: plain(TORSO), detail(sk, W) { sk.shape('M-20 84C-16 100 16 100 20 84L13 82C9 91-9 91-13 82Z', mix(W.color, '#ffffff', .3), { ink: .65 }); sk.shape('M-41 146L41 146L42 156L-42 156Z', W.trim || mix(W.color, NIGHT, .2), { ink: .6 }); } },
  qipao: { about: 'a qipao with a whale on it', onePiece: true, body() {}, detail(sk, W) { sk.shape('M-22 82L22 82L20 98L0 104L-20 98Z', W.color, { ink: .8 }); sk.line('M0 104C14 112 26 108 34 116', .7, W.trim); sk.line('M-20 97L0 103L20 97', .5, W.trim); } },
  gown: { about: 'a formal gown with a capelet', puffy: true, body: plain(TORSO),
    detail(sk, W) {
      sk.shape('M-34 132C-38 146-38 156-37 163C-16 168 16 168 37 163C38 156 38 146 34 132Z', W.accent || '#5a3a2c', { ink: .8 }); for (const x of [-9, 9]) for (const y of [141, 152]) sk.flat(circle(x, y, 2.4), '#e6b34a');
      sk.shape('M-28 86C-56 94-66 116-62 130C-40 130-16 124 0 112C16 124 40 130 62 130C66 116 56 94 28 86Z', W.color, { ink: .9 }); sk.mark('M-58 124C-38 124-16 119-2 108M58 124C38 124 16 119 2 108', W.trim || '#eeb36a', .55);
      sk.shape('M-13 100C-18 118-11 134 0 138C11 134 18 118 13 100Z', WHITE, { ink: .6 }); sk.pen([[-10, 114], [0, 119], [10, 114]], .4, .3); sk.pen([[-10, 125], [0, 130], [10, 125]], .4, .3);
      ribbon(sk, 0, 100, .42, W.accent || '#5a3a2c', 0); sk.shape(circle(0, 99, 6.5), AMBER, { ink: .5 });
    } },
  robe: { about: 'a formal robe with wide sleeves and tassels', wide: true, body: plain(TORSO),
    detail(sk, W) {
      sk.shape('M-22 80L22 80L25 100L0 108L-25 100Z', W.color, { ink: .8 }); sk.line('M-24 98L0 106L24 98', .45, W.trim); for (const y of [118, 130, 142]) sk.line(`M-7 ${y}L7 ${y + 8}M7 ${y}L-7 ${y + 8}`, .32, W.trim);
      sk.mark('M-41 157C-20 165 20 165 41 157', W.trim, .7); both(s => { knot(sk, s * 31, 162, 12); sk.pen([[s * 31, 174], [s * 32, 190]], .45, .35, W.trim); sk.shape(`M${s * 32 - 5} 188L${s * 32 + 5} 188L${s * 32 + 6} 206L${s * 32 - 6} 206Z`, '#e9e6f0', { ink: .4 }); });
    } },
  overalls: { about: 'dungarees over a striped shirt', cuff: true, sleeveColor: '#f6efe0',
    body(sk, W) { sk.shape(TORSO, W.under || '#f6efe0'); sk.clip(TORSO, () => { for (let y = 98; y < 160; y += 11) sk.flat(`M-50 ${y}h100v5h-100Z`, W.trim || '#e2584f'); }); },
    detail(sk, W) { sk.shape('M-24 116L24 116L30 164L-30 164Z', W.color, { ink: .85 }); both(s => { sk.shape(`M${s * 17} 90L${s * 27} 90L${s * 25} 122L${s * 16} 122Z`, W.color, { ink: .75 }); sk.flat(circle(s * 20, 121, 3.6), GOLD); }); sk.shape(box(-12, 132, 24, 17, 3), mix(W.color, '#ffffff', .12), { ink: .55 }); } },
};
export function qipao(sk, W, bottom) {
  sk.shape(`M-34 92C-38 130-46 160-48 ${bottom}L48 ${bottom}C46 160 38 130 34 92Z`, W.color); sk.line(`M-46 ${bottom - 6}L46 ${bottom - 6}`, .6, W.trim);
  whale(sk, 4, bottom - 34, 1.05, 1); sk.scribble(-30, bottom - 13, 58, 9, '#eaf4ff', { n: 9, lean: .6, width: .75 });
}

// ---- around the neck, on the back, behind her ------------------------------------
export const NECK = {
  bell: { about: 'a collar with a bell', draw(sk, c) { sk.tube('M-25 90C-14 104 14 104 25 90', 9, c, { ink: .75 }); sk.shape(circle(0, 107, 8), GOLD, { ink: .7 }); sk.pen([[-5, 108], [5, 108]], .4, .4); sk.dab(0, 111, 1.6, 1.6, NIGHT); } },
  scarf: { about: 'a long scarf', draw(sk, c) { sk.shape('M-38 86C-44 108-22 116 0 116C22 116 44 108 38 86Z', c, { ink: .95 }); sk.shape('M12 108L30 106L36 150L16 154Z', c, { ink: .85 }); sk.pen([[18, 121], [32, 118]], .45, .4); sk.pen([[20, 133], [34, 130]], .45, .4); } },
  lanyard: { about: 'a lanyard with a badge', draw(sk, c) { sk.pen([[-23, 92], [-10, 120], [0, 142]], .8, .8, c); sk.pen([[23, 92], [10, 120], [0, 142]], .8, .8, c); sk.shape(box(-10, 141, 20, 24, 3), c, { ink: .65 }); sk.flat(box(-6, 146, 12, 13, 2), WHITE); sk.pen([[-3, 156], [-3, 149], [0, 153], [3, 149], [3, 156]], .3, .3); } },
  bow: { about: 'a bow at the collar', draw(sk, c) { ribbon(sk, 0, 106, .5, c, 0); } },
  pendant: { about: 'a small pendant', draw(sk, c) { sk.pen([[-22, 92], [0, 118], [22, 92]], .4, .4, '#8a7440'); sk.shape(star(0, 124, 9), c, { ink: .55 }); } },
  headphones: { about: 'headphones round the neck', draw(sk, c) { sk.tube('M-32 88C-22 112 22 112 32 88', 9, c, { ink: .75 }); both(s => sk.shape(box(s * 31 - 9, 88, 18, 25, 8), mix(c, NIGHT, .3), { ink: .75 })); } },
};
export function waistKnot(sk, c) {                              // the sleeves of the tied jacket, in front
  sk.shape('M-46 148C-20 158 20 158 46 148L48 163C20 172-20 172-48 163Z', c, { ink: .85 });
  both(s => sk.shape(`M${s * 3} 160L${s * 24} 196L${s * 12} 204L${s * -3} 168Z`, c, { ink: .8 })); sk.shape(box(-9, 154, 18, 15, 5), mix(c, '#ffffff', .12), { ink: .8 });
}
export function braid(sk, L) {
  const c = L.hair.color, d = L.hair.shade; for (let i = 0; i < 6; i++) { const x = -64 + i * 3.2, y = 72 + i * 15; sk.shape(`M${x - 13} ${y}C${x - 10} ${y - 13} ${x + 8} ${y - 13} ${x + 13} ${y - 2}C${x + 10} ${y + 13} ${x - 7} ${y + 14} ${x - 13} ${y}Z`, i % 2 ? mix(c, d, .35) : c, { ink: .75 }); sk.pen([[x - 7, y - 3], [x + (i % 2 ? 6 : 2), y + 7]], .35, .2); }
  sk.shape(box(-54, 156, 16, 8, 3), L.hair.tie || '#3a3640', { ink: .6 }); sk.shape('M-55 163L-38 163L-36 182L-45 176L-54 183Z', c, { ink: .7 });
}
export function wings(sk, c, flap = 0) {
  both(s => sk.at(s * 26, 116, 1, s * (-.06 + flap * .16), s, () => {
    sk.shape('M0 0C22 -44 62 -64 118 -62C108 -44 118 -20 134 2C112 -4 98 6 94 24C78 12 60 18 50 34C38 22 18 22 0 26Z', c, { ink: .9 });
    for (const [x, y] of [[134, 2], [94, 24], [50, 34]]) sk.pen([[4, 4], [x * .5, y * .4 - 22], [x, y]], .5, .25);
    sk.shape('M118 -62L124 -76L110 -66Z', WHITE, { ink: .5 });
  }));
}
export function dragonTail(sk, c, sway = 0) {
  const k = sway * 8;
  sk.shape(`M-6 158C50 190 96 216 ${132 + k} 206C${166 + k} 196 ${176 + k} 160 ${154 + k} 138C${186 + k} 150 ${196 + k} 206 ${158 + k} 230C116 250 50 240-14 200Z`, c, { ink: 1 });
  const spine = [[70, 236], [98, 240], [126, 238], [150, 230], [170, 212], [180, 188], [180, 164]];
  for (const [x, y] of spine) { const a = Math.atan2(y - 176, x - 116), X = x + k * Math.min(1, x / 130); sk.shape(`M${X - Math.sin(a) * 7} ${y + Math.cos(a) * 7}L${X + Math.cos(a) * 13} ${y + Math.sin(a) * 13}L${X + Math.sin(a) * 7} ${y - Math.cos(a) * 7}Z`, c, { ink: .55 }); }
  for (const [x, y] of [[40, 200], [66, 212], [92, 220], [118, 222], [142, 214], [160, 196]]) sk.pen([[x - 7 + k * x / 160, y - 6], [x + k * x / 160, y + 2], [x + 8 + k * x / 160, y - 5]], .32, .28, mix(c, '#4a4470', .45));
}
export function catTail(sk, c, sway = 0) { const k = sway * 10; sk.tube(`M10 176C56 214 ${98 + k} 196 ${96 + k} 156C${94 + k} 132 ${104 + k} 118 ${122 + k * 1.5} 122`, 15, c, { ink: .9 }); sk.tube(`M${112 + k * 1.3} 119C${116 + k * 1.4} 119 ${119 + k * 1.5} 120 ${122 + k * 1.5} 122`, 14, WHITE, { ink: .7 }); }
export function pack(sk, c) { sk.shape('M30 98C74 92 84 112 82 168C80 178 40 178 32 172Z', c); sk.pen([[56, 128], [80, 128]], .6, .5); sk.flat(circle(70, 138, 4), GOLD); }

// ---- things to hold ----------------------------------------------------------------
export const HELD = {
  mug(sk) { sk.shape('M-13 120L13 120L11 146L-11 146Z', '#fffdf5', { ink: .8 }); sk.pen([[12, 126], [23, 132], [11, 140]], .7, .6); sk.flat('M-11 122L11 122L11 127L-11 127Z', '#a9683a'); },
  book(sk) { sk.shape('M-36 116L0 125L36 116L36 150L0 159L-36 150Z', '#e2584f', { ink: .9 }); sk.shape('M-31 112L0 121L31 112L31 121L0 130L-31 121Z', WHITE, { ink: .5 }); },
  tablet(sk) { sk.shape(box(-34, 112, 68, 46, 6), '#2b3553', { ink: .9 }); sk.flat(box(-28, 117, 56, 36, 3), '#a8dcff'); },
  gift(sk) { sk.shape(box(-26, 110, 52, 44, 4), '#86dfc8', { ink: .9 }); sk.flat('M-5 110L5 110L5 154L-5 154Z', '#e2584f'); ribbon(sk, 0, 106, .42, '#e2584f', 0); },
  cookie(sk) { sk.shape(circle(0, 132, 17), '#e0a050', { ink: .8 }); for (const [x, y] of [[-6, 126], [5, 130], [-2, 139], [8, 139]]) sk.flat(circle(x, y, 2.6), '#6a3a1c'); },
  popcorn(sk) { sk.shape('M-22 122L22 122L16 158L-16 158Z', WHITE, { ink: .85 }); for (const x of [-13, 0, 13]) sk.flat(`M${x - 3} 123L${x + 3} 123L${x * .8 + 2} 157L${x * .8 - 2} 157Z`, '#e2584f'); for (const [x, y] of [[-16, 118], [-5, 112], [7, 114], [16, 119], [0, 121]]) sk.shape(circle(x, y, 8), '#fff0b8', { ink: .5 }); },
  can(sk) { sk.shape(box(-20, 122, 38, 34, 6), '#5aa6e8', { ink: .85 }); sk.pen([[17, 146], [38, 126], [46, 122]], 1.2, 1); sk.pen([[-18, 124], [0, 104], [16, 122]], .8, .8); sk.mark('M50 126l3 12M56 124l5 11', '#8fd8ff', .6); },
  brush(sk) { sk.pen([[-26, 156], [20, 116]], 1.1, .9, '#b97b45'); sk.shape('M18 112L30 98L36 106L24 120Z', '#5aa6e8', { ink: .6 }); },
  wrench(sk) { sk.shape('M-24 150L14 118C10 106 22 98 32 102L24 111L31 119L40 112C42 122 32 132 22 128L-16 160C-22 164-29 156-24 150Z', '#9aa7bd', { ink: .8 }); },
  mic(sk) { sk.pen([[-10, 158], [6, 122]], 1.4, 1.2, '#3a3640'); sk.shape(circle(10, 112, 12), '#c9ccd8', { ink: .8 }); sk.scribble(4, 112, 12, 12, '#8a8ea0', { n: 4, width: .5 }); },
  laptop(sk) { sk.shape('M-38 146L38 146L46 158L-46 158Z', '#c9ccd8', { ink: .85 }); sk.shape(box(-34, 104, 68, 44, 5), '#5b6077', { ink: .85 }); sk.flat(star(0, 126, 8), WHITE); },
  flower(sk) { sk.pen([[0, 158], [2, 126]], .8, .7, '#3f8f5a'); sk.shape(petals(2, 116, 15, 6, 6, .3), '#ff9db0', { ink: .6 }); sk.flat(circle(2, 116, 5), GOLD); },
  // for feasts
  pail(sk) {                                             // a pumpkin with a handle, for sweets
    sk.pen([[-28, 160], [-19, 142], [0, 137], [19, 142], [28, 160]], .9, .9, '#3a3640'); for (const [x, c] of [[-15, '#8fd8ff'], [1, '#ff9db0'], [15, '#a7e6b0']]) { sk.shape(`M${x - 9} 152l-7 -5l1 11ZM${x + 9} 152l7 -5l-1 11Z`, c, { ink: .4 }); sk.shape(circle(x, 153, 8), c, { ink: .5 }); }
    sk.shape('M-32 157C-44 172-40 198-22 202L22 202C40 198 44 172 32 157Q0 166-32 157Z', '#ee7c33', { ink: .95 }); both(s => { sk.pen([[s * 16, 164], [s * 24, 182], [s * 14, 200]], .4, .3, '#b8501a'); sk.flat(`M${s * 8} 178L${s * 20} 178L${s * 14} 168Z`, NIGHT); }); sk.flat('M-19 184L-9 187L-5 184L4 188L9 184L19 184C13 198-13 198-19 184Z', NIGHT);
  },
  broom(sk) { sk.pen([[-5, -72], [1, 58]], 1.8, 1.8, '#9a6b43'); sk.shape('M-9 46L10 46C17 68 22 88 25 107L-24 107C-20 88-16 68-9 46Z', '#e2b85a', { ink: .9 }); for (const x of [-13, 1, 14]) sk.pen([[x * .4, 60], [x, 105]], .45, .35, '#8a6420'); sk.pen([[-11, 53], [12, 53]], 1.1, 1.1, '#d8434a'); },
  sparkler(sk) { sk.pen([[-6, 12], [32, -52]], .65, .5, '#8a8ea0'); for (let i = 0; i < 11; i++) { const a = i / 11 * 6.283, r = i % 2 ? 36 : 25; sk.mark(`M${(38 + Math.cos(a) * 10).toFixed(1)} ${(-60 + Math.sin(a) * 10).toFixed(1)}L${(38 + Math.cos(a) * r).toFixed(1)} ${(-60 + Math.sin(a) * r).toFixed(1)}`, i % 3 ? '#ffb52e' : '#fff3b0', .95); } sk.shape(star(38, -60, 17, .5, 7), '#fff3b0', { ink: .5, inkColor: '#d98a1c' }); },
  basket(sk) {
    sk.tube('M-30 150C-30 96 30 96 30 150', 6, '#c98b52', { ink: .6 }); for (const [x, y, c] of [[-17, 143, '#8fd0ff'], [17, 144, '#ff9db0'], [0, 139, '#ffd65c']]) { sk.shape(`M${x} ${y - 17}C${x + 9} ${y - 15} ${x + 13} ${y + 9} ${x} ${y + 11}C${x - 13} ${y + 9} ${x - 9} ${y - 15} ${x} ${y - 17}Z`, c, { ink: .6 }); sk.mark(`M${x - 8} ${y - 1}l4 -4l4 4l4 -4l4 4`, WHITE, .6); }
    sk.shape('M-37 148L37 148C36 164 30 176 24 180L-24 180C-30 176-36 164-37 148Z', '#d9a05c', { ink: .9 }); for (const y of [158, 169]) sk.mark(`M${-34 + (y - 158) * .5} ${y}l11 0m6 0l11 0m6 0l11 0m6 0l11 0`, '#9a6430', .7); both(s => sk.pen([[s * 12, 150], [s * 10, 178]], .35, .3, '#9a6430'));
  },
  lantern(sk) {                                          // on a stick, for walking through the dark with
    const X = 42, Y = -26; sk.pen([[-14, 24], [X, Y - 46]], 1.2, 1, '#9a6b43'); sk.line(`M${X} ${Y - 46}L${X + 1} ${Y - 30}`, .5); sk.shape(circle(X, Y, 29), '#ffd65c', { ink: .9 }); sk.shape(box(X - 15, Y - 33, 30, 9, 3), '#e2584f', { ink: .6 }); sk.shape(box(X - 15, Y + 24, 30, 9, 3), '#e2584f', { ink: .6 });
    both(s => sk.pen([[X + s * 10, Y - 24], [X + s * 18, Y], [X + s * 10, Y + 24]], .35, .35, '#c9822a')); both(s => sk.dab(X + s * 8, Y - 5, 2.7, 3.4, NIGHT)); sk.pen([[X - 8, Y + 6], [X, Y + 11], [X + 8, Y + 6]], .5, .4);
  },
  paperfan(sk) {
    const d = 'M0 10L-54 -34C-40 -66 40 -66 54 -34Z'; sk.save().move(4, -2, 1, .3); sk.shape(d, '#fffdf5', { ink: .9 }); sk.clip(d, () => { sk.flat(circle(12, -36, 13), '#e2584f'); sk.mark('M-64 -40C-42 -68 42 -68 64 -40', '#5aa6e8', 1.6); sk.scribble(-36, -34, 22, 10, '#ff9db0', { n: 4, width: .8 }); }); for (const x of [-36, -18, 0, 18, 36]) sk.line(`M0 10L${x} ${-58 + Math.abs(x) * .28}`, .3, '#8a8578'); sk.shape(circle(0, 8, 5), '#9a6b43', { ink: .5 }); sk.restore();
  },
  candle(sk) { sk.shape('M0 100C7 109 6 119 0 119C-6 119-7 109 0 100Z', '#ffc84a', { ink: .5, inkColor: '#b8621c' }); sk.flat(circle(0, 115, 2.4), '#fff6cf'); sk.shape(box(-6, 120, 12, 46, 3), '#fffaf0', { ink: .75 }); sk.shape('M-24 142C-14 135 14 135 24 142C14 156-14 156-24 142Z', WHITE, { ink: .7 }); sk.flat('M-6 134L6 134L6 146L-6 146Z', '#fffaf0'); both(s => sk.line(`M${s * 6} 132L${s * 6} 145`, .5)); },
  balloon(sk, c = '#e2584f') { sk.line('M0 6C22 -20 6 -58 30 -96', .5, '#5a5566'); sk.shape('M30 -101L23 -90L37 -90Z', c, { ink: .5 }); sk.shape('M30 -98C4 -112-4 -140 5 -160C15 -181 49 -181 57 -160C65 -140 56 -112 30 -98Z', c, { ink: .95 }); sk.mark('M16 -152Q20 -163 29 -166', WHITE, 1.1); },
  flag(sk, c = '#5aa6e8') { sk.pen([[-10, 26], [22, -78]], 1.1, .9, '#9a6b43'); sk.shape('M22 -78C40 -90 52 -68 78 -80L69 -38C50 -28 34 -48 12 -40Z', c, { ink: .85 }); sk.flat(star(43, -59, 12), GOLD); },
};
// Held out in one hand, beside her and in front of her hair. These are drawn round that hand, all others between her two.
export const ASIDE = ['broom', 'sparkler', 'lantern', 'paperfan', 'balloon', 'flag'];
// The same in words, for a wardrobe that is asked what somebody has in her hands.
export const CARRY = {
  mug: 'a mug', book: 'a book', tablet: 'a tablet', gift: 'a present with a bow', cookie: 'a cookie', popcorn: 'a bag of popcorn', can: 'a watering can', brush: 'a paint brush', wrench: 'a wrench', mic: 'a microphone', laptop: 'a laptop', flower: 'a flower',
  pail: 'a pumpkin pail for sweets', broom: 'a broom', sparkler: 'a sparkler', basket: 'a basket with painted eggs', lantern: 'a paper lantern on a stick', paperfan: 'a paper fan', candle: 'a candle with a paper collar', balloon: 'a balloon on a string', flag: 'a small paper flag',
};
