// Things the crew made by hand. A girl draws in SVG; the ship takes that apart and
// lets only plain shapes, letters and colours through (stasisark/crayons.py). Here
// they are drawn again with the same crayon as everything else aboard.
//
// thing: { kind, ops: [{ d, f, s, w, m, o, z } | { t, x, y, h, a, s, m }], bounds: [x, y, w, h], sleeves, sleeve }
//     or { kind, picture, w, h }

import { WHITE, box, circle, mix, write } from './sketch.js';

const have = new Map(), pictures = new Map(), turns = new Map(), HEX = /^#[0-9a-f]{6}$/i;
export const known = n => have.get(Number(n));

// Everything a look or a room refers to: made things by number, gallery works as "work:5", and what lies in the Life Boat as "aboard/art/its-name?1f3c", with the beginning of what git calls it by now.
export function used(v, out = new Set()) {
  if (Array.isArray(v)) v.forEach(x => used(x, out));
  else if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) {
    if (k === 'made') { if (Number.isInteger(x)) out.add(x); else if (x && typeof x === 'object') Object.values(x).forEach(n => Number.isInteger(n) && out.add(n)); }
    else if (k === 'work') { if (Number.isInteger(x)) out.add(`work:${x}`); } else if (k === 'aboard') { if (typeof x === 'string') out.add(`aboard/${x}`); } else used(x, out);
  }
  return out;
}
// Something else hangs at that number now, or nothing: what was drawn from it is drawn again.
export const renewed = n => { pictures.delete(`work:${n}`); turns.set(`work:${n}`, Date.now()); };
export const newer = v => [...used(v)].filter(k => turns.has(k)).map(k => turns.get(k)).join() || undefined;
const load = src => new Promise(done => { const i = new Image(); i.onload = () => done(i); i.onerror = () => done(null); i.src = src; });
export async function keep(things) {
  await Promise.all(Object.entries(things).map(async ([n, t]) => { if (have.has(+n)) return; if (t.picture) t.image = await load(`/made/${t.picture}`); have.set(+n, t); }));
}
// Resolves when all of it can be drawn. A thing never changes, so each is fetched once.
export async function need(...looks) {
  const want = looks.reduce((s, v) => used(v, s), new Set()), ids = [...want].filter(n => Number.isInteger(n) && !have.has(n)), works = [...want].filter(n => typeof n === 'string' && !pictures.has(n));
  await Promise.all([ids.length && fetch(`/made?ids=${ids.join(',')}`).then(r => r.ok ? r.json() : {}).then(keep).catch(() => {}), ...works.map(async w => pictures.set(w, await load(w.startsWith('aboard/') ? `/${w.replace(/\?\w*$/, '').split('/').map(encodeURIComponent).join('/')}?${w.split('?').pop()}` : `/thumb/${w.slice(5)}?${turns.get(w) || 0}`)))]);
}

// ---- drawing ----------------------------------------------------------------
const path = op => { const p = new Path2D(op.d); if (!op.m) return p; const q = new Path2D(); q.addPath(p, new DOMMatrix(op.m)); return q; };
const clear = (c, o) => c + Math.round(o * 255).toString(16).padStart(2, '0');
// `k`: how much bigger or smaller it is being drawn, so that her own lines keep their weight.
export function paint(sk, ops, { ink = .85, k = 1, tint } = {}) {
  const hue = c => (HEX.test(c || '') ? (tint ? tint(c) : c) : null), pen = op => Math.max(.3, op.w / sk.lineWidth), usual = op => (op.z ? Math.min(ink / k, Math.max(op.z * .16, .4) / sk.lineWidth) : ink / k);       // a small shape gets a fine outline
  for (const op of ops) {
    if (op.t) { sk.save(); if (op.m) for (const c of sk.layers) c.transform(...op.m); const w = [...op.t].length * op.h * .965; write(sk, op.t, op.x + w * (.5 - op.a), op.y, op.h, hue(op.s) || '#1b1a22', .9 / k); sk.restore(); continue; }
    const p = path(op), f = hue(op.f), s = hue(op.s);
    if (f && op.o) sk.flat(p, clear(f, op.o));                                                 // see-through: colour only, over what is there
    else if (f) sk.shape(p, f, s ? { ink: pen(op), inkColor: s } : { ink: op.s === null ? 0 : usual(op) });
    if (!f || op.o) { if (s) sk.line(p, pen(op), s); }
  }
}

const ROOM = { wall: [150, 110], ceiling: [420, 90], floor: [130, 150], desk: [56, 64], motif: [30, 30], ornament: [92, 92] };
// Where (0,0) is: the middle of a thing on a wall, the foot of one that stands, the top of one that hangs.
export function drawMade(sk, t, kind = t.kind) {
  if (FEAST[kind]) return FEAST[kind](sk, t);
  const [W, H] = ROOM[kind] || ROOM.wall, low = kind === 'floor' || kind === 'desk', y0 = h => (low ? -h : kind === 'ceiling' ? 0 : -h / 2);
  if (t.picture) return framed(sk, t.image, t.w, t.h, W, H, low, y0);
  const [x, y, w, h] = t.bounds, k = Math.min(W / Math.max(w, 1), H / Math.max(h, 1), 12);
  sk.save().move(-(x + w / 2) * k, y0(h * k) - y * k, k); paint(sk, t.ops, { k }); sk.restore();
}
// Drawn on a sheet of its own size: its viewBox, or if it has none, whatever it covers.
function sheet(sk, t, x, y, w, h) { const [a, b, c, d] = t.box || t.bounds, k = Math.min(w / c, h / d); sk.save().move(x + (w - c * k) / 2 - a * k, y + (h - d * k) / 2 - b * k, k); paint(sk, t.ops, { k }); sk.restore(); }
export const eggShape = (w = 72, h = 92) => `M0 ${-h / 2}C${w * .34} ${-h / 2} ${w / 2} ${h * .0} ${w / 2} ${h * .15}C${w / 2} ${h * .38} ${w * .3} ${h / 2} 0 ${h / 2}C${-w * .3} ${h / 2} ${-w / 2} ${h * .38} ${-w / 2} ${h * .15}C${-w / 2} 0 ${-w * .34} ${-h / 2} 0 ${-h / 2}Z`;
// What a feast calls for: an egg and a card have their middle at (0,0), a pumpkin its foot.
const FEAST = {
  egg(sk, t) { const d = eggShape(); sk.shape(d, WHITE, { ink: 0 }); sk.clip(d, () => sheet(sk, t, -36, -46, 72, 92)); sk.shape(d, null, { ink: 1, cover: false }); sk.mark('M-18 -14Q-14 -28 -4 -34', WHITE, 1.1); },
  card(sk, t) { sk.shape(box(-58, -73, 116, 146, 4), WHITE, { ink: .9 }); if (t.picture) { const k = Math.min(104 / t.w, 134 / t.h); if (t.image) sk.fill.drawImage(t.image, -t.w * k / 2, -t.h * k / 2, t.w * k, t.h * k); } else sk.clip(box(-55, -70, 110, 140, 3), () => sheet(sk, t, -55, -70, 110, 140)); sk.shape(box(-58, -73, 116, 146, 4), null, { ink: .9, cover: false }); },
  pumpkin(sk, t) {
    const C = '#ee7c33', D = '#c95d1e'; sk.shape('M-6 -134C-14 -158 0 -172 18 -170L20 -160C8 -158 8 -146 10 -132Z', '#5f8a45', { ink: .9 });
    const skin = 'M-6 -137C-60 -150 -112 -120 -110 -66C-110 -14 -64 4 0 0C64 4 110 -14 110 -66C112 -120 60 -150 6 -137Q0 -132 -6 -137Z'; sk.shape(skin, C, { ink: 0 }); sk.clip(skin, () => { for (const x of [-78, -40, 40, 78]) sk.line(`M${x * .55} -146C${x * 1.25} -120 ${x * 1.25} -24 ${x * .55} 4`, .8, D); });
    sk.shape(skin, null, { ink: 1.1, cover: false });
    if (t?.ops) { const [a, b, c, d] = t.box || t.bounds, k = Math.min(164 / c, 118 / d); sk.save().move(-c * k / 2 - a * k, -126 + (118 - d * k) / 2 - b * k, k); for (const op of t.ops) if (op.d && (op.f || op.s)) sk.shape(path(op), op.f ? '#ffe27a' : null, { ink: .8 / k, inkColor: '#7a2f12', cover: !!op.f }); sk.restore(); }
  },
};
function framed(sk, img, iw, ih, W, H, low, y0) {
  const k = Math.min((W - 14) / iw, (H - 14) / ih), w = iw * k, h = ih * k, top = y0(h + 14) + 7;
  if (low) sk.pen([[-w * .3, 0], [0, top - 4], [w * .3, 0]], .8, .8, '#7a5236');                // a small easel
  sk.shape(box(-w / 2 - 7, top - 7, w + 14, h + 14, 3), '#d9a441'); sk.shape(box(-w / 2, top, w, h, 1), WHITE, { ink: .5 });
  if (img) sk.fill.drawImage(img, -w / 2, top, w, h);
}
export function drawWork(sk, n) { const img = pictures.get(`work:${n}`); if (img) framed(sk, img, img.naturalWidth, img.naturalHeight, 150, 110, false, h => -h / 2); }
// The same picture, filling a frame that hangs already. `seen`: whether there is one at all.
const pictured = ({ work, aboard }) => pictures.get(aboard ? `aboard/${aboard}` : `work:${work}`);
export const seen = it => !!pictured(it);
export function inFrame(sk, it, x, y, w, h) { const img = pictured(it), { text } = it; if (!img) return; const k = Math.max(w / img.naturalWidth, h / img.naturalHeight) * (text ? 1.6 : 1), W = img.naturalWidth * k, H = img.naturalHeight * k; sk.clip(box(x, y, w, h, 2), () => sk.fill.drawImage(img, text ? x : x + (w - W) / 2, y, W, H)); sk.shape(box(x, y, w, h, 2), null, { ink: .5, cover: false }); }

// Wallpaper: her motif over and over, a little paler than she drew it, without lines.
export function wallpaper(sk, t, w, h, wall) {
  if (!t?.ops) return; const [x, y, bw, bh] = t.bounds, k = Math.min(30 / Math.max(bw, 1), 30 / Math.max(bh, 1)), tint = c => mix(c, wall, .3);
  for (let r = 0, Y = 26; Y < h; Y += 50, r++) for (let X = r % 2 ? 30 : 58; X < w; X += 56) { sk.save().move(X - (x + bw / 2) * k, Y - (y + bh / 2) * k, k); for (const op of t.ops) { if (op.t) continue; const p = path(op), f = op.f && tint(op.f); if (f) sk.flat(p, op.o ? clear(f, op.o) : f); else if (op.s) { const c = sk.fill; c.strokeStyle = tint(op.s); c.lineWidth = Math.max(1.6, op.w); c.stroke(p); } } sk.restore(); }
}

// ---- clothes ------------------------------------------------------------------
// What is worn on the head and would sit in the way of a hat she made.
export const BIG_HATS = new Set(['beret', 'headphones', 'santa', 'nightcap', 'witch', 'captain', 'crown', 'goggles', 'flowers']);
const ARM = { long: 'sweater', short: 'tee', wide: 'robe', none: 'bare' };
// Her look with the made things put where the drawing code expects clothes.
export function dressed(L, skin) {
  const on = L.made || {}, top = known(on.top), hat = known(on.hat), W = { ...L.wear };
  if (top) Object.assign(W, { arm: ARM[top.sleeves] || 'sweater', sleeve: top.sleeves === 'none' ? skin : HEX.test(top.sleeve) ? top.sleeve : '#fbf0d6', trim: undefined, neck: on.neck ? undefined : L.wear.neck, waist: undefined });
  return { wear: W, top, hat, bottom: known(on.bottom), neck: known(on.neck), held: known(on.held), dress: !!top && top.bounds[1] + top.bounds[3] > 176, head: hat ? (L.head || []).filter(i => !BIG_HATS.has(i.item)) : L.head };
}
// Sitting down shortens whatever hangs below the waist.
export function worn(sk, t, sit = false) { if (!t?.ops) return; if (!sit) return paint(sk, t.ops); sk.save(); for (const c of sk.layers) { c.translate(0, 150); c.scale(1.04, .84); c.translate(0, -150); } paint(sk, t.ops); sk.restore(); }
