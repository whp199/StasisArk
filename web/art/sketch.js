// Sketch: three stacked canvases that share one transform. Shapes put colour on
// the fill layer and an outline on the ink layer, and hide whatever ink was
// already there, so drawing order works the way it does on paper with cut-outs.

export const INK = '#1b1a22';
export const WHITE = '#fffefa';

const P2 = d => (d instanceof Path2D ? d : new Path2D(d));

export class Sketch {
  constructor(w, h, lineWidth = 5) {
    this.w = Math.max(1, Math.ceil(w)); this.h = Math.max(1, Math.ceil(h));
    const layer = () => {
      const c = document.createElement('canvas'); c.width = this.w; c.height = this.h;
      const ctx = c.getContext('2d'); ctx.lineCap = ctx.lineJoin = 'round';
      return [c, ctx];
    };
    [this.fillCanvas, this.fill] = layer();
    [this.marksCanvas, this.marks] = layer();
    [this.inkCanvas, this.ink] = layer();
    this.layers = [this.fill, this.marks, this.ink];
    this.lineWidth = lineWidth;
    this.inkColor = INK;
  }

  save() { for (const c of this.layers) c.save(); return this; }
  restore() { for (const c of this.layers) c.restore(); return this; }
  move(x, y, scale = 1, rotate = 0, flip = 1) {
    for (const c of this.layers) { c.translate(x, y); if (rotate) c.rotate(rotate); c.scale(scale * flip, scale); }
    return this;
  }
  // Run `draw` inside a saved, moved frame.
  at(x, y, scale, rotate, flip, draw) { this.save().move(x, y, scale, rotate, flip); draw(this); return this.restore(); }
  clip(d, draw) { this.save(); const p = P2(d); for (const c of this.layers) c.clip(p); draw(this); return this.restore(); }

  #hide(p, how) {
    for (const c of [this.marks, this.ink]) { c.save(); c.globalCompositeOperation = 'destination-out'; how(c, p); c.restore(); }
  }
  // Closed shape: colour plus outline.
  shape(d, color, { ink = 1, inkColor = this.inkColor, cover = true } = {}) {
    const p = P2(d);
    if (color) { this.fill.fillStyle = color; this.fill.fill(p); }
    if (cover) this.#hide(p, c => c.fill(p));
    if (ink) { this.ink.strokeStyle = inkColor; this.ink.lineWidth = this.lineWidth * ink; this.ink.stroke(p); }
    return this;
  }
  flat(d, color) { this.fill.fillStyle = color; this.fill.fill(P2(d)); return this; }
  line(d, width = 1, color = this.inkColor) {
    this.ink.strokeStyle = color; this.ink.lineWidth = this.lineWidth * width; this.ink.stroke(P2(d)); return this;
  }
  // A round-ended tube with an outline: tails, cables, headbands, stray hairs.
  tube(d, width, color, { ink = 1, inkColor = this.inkColor, cap = 'round' } = {}) {
    const p = P2(d), pen = this.lineWidth * ink;
    for (const c of this.layers) { c.save(); c.lineCap = cap; }
    this.ink.strokeStyle = inkColor; this.ink.lineWidth = width + pen; this.ink.stroke(p);
    this.fill.strokeStyle = color; this.fill.lineWidth = width; this.fill.stroke(p);
    this.#hide(p, c => { c.lineCap = cap; c.lineWidth = Math.max(.5, width - pen); c.stroke(p); });
    for (const c of this.layers) c.restore();
    return this;
  }
  // Tapered pen stroke through points.
  pen(points, from = 1, to = .2, color = this.inkColor) {
    const pts = smooth(points), n = pts.length, L = [], R = [], ctx = this.ink;
    for (let i = 0; i < n; i++) {
      const a = pts[Math.max(0, i - 1)], b = pts[Math.min(n - 1, i + 1)];
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, dx = (b[0] - a[0]) / len, dy = (b[1] - a[1]) / len;
      const w = (from + (to - from) * (i / (n - 1))) * this.lineWidth * .5;
      L.push([pts[i][0] - dy * w, pts[i][1] + dx * w]); R.push([pts[i][0] + dy * w, pts[i][1] - dx * w]);
    }
    ctx.fillStyle = color; ctx.beginPath();
    [...L, ...R.reverse()].forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.arc(pts[0][0], pts[0][1], from * this.lineWidth * .5, 0, 7); ctx.fill();
    return this;
  }
  mark(d, color, width = 1) {
    this.marks.strokeStyle = color; this.marks.lineWidth = this.lineWidth * width; this.marks.stroke(P2(d)); return this;
  }
  dab(x, y, rx, ry, color) { this.marks.fillStyle = color; this.marks.beginPath(); this.marks.ellipse(x, y, rx, ry, 0, 0, 7); this.marks.fill(); return this; }
  // Back and forth inside a slanted box.
  scribble(x, y, w, h, color, { n = 6, lean = .8, width = 1 } = {}) {
    let d = '';
    for (let i = 0; i <= n; i++) {
      const up = i % 2, X = x + w * (i / n) + (up ? h : -h) * lean * .5, Y = y + (up ? -h / 2 : h / 2) + Math.sin(i * 2.7 + x) * h * .12;
      d += `${i ? 'L' : 'M'}${X.toFixed(1)} ${Y.toFixed(1)}`;
    }
    return this.mark(d, color, width);
  }
}

export function smooth(p, step = 6) {
  if (p.length < 3) return p;
  const out = [];
  for (let i = 0; i < p.length - 1; i++) {
    const a = p[Math.max(0, i - 1)], b = p[i], c = p[i + 1], d = p[Math.min(p.length - 1, i + 2)];
    for (let k = 0; k < step; k++) {
      const t = k / step, t2 = t * t, t3 = t2 * t;
      out.push([0, 1].map(j => .5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t2 + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t3)));
    }
  }
  out.push(p[p.length - 1]);
  return out;
}

// ---- shapes used everywhere -------------------------------------------------
export const circle = (x, y, r) => `M${x - r} ${y}A${r} ${r} 0 1 0 ${x + r} ${y}A${r} ${r} 0 1 0 ${x - r} ${y}Z`;
export const box = (x, y, w, h, r = 6) => { r = Math.min(r, w / 2, h / 2); return `M${x + r} ${y}L${x + w - r} ${y}Q${x + w} ${y} ${x + w} ${y + r}L${x + w} ${y + h - r}Q${x + w} ${y + h} ${x + w - r} ${y + h}L${x + r} ${y + h}Q${x} ${y + h} ${x} ${y + h - r}L${x} ${y + r}Q${x} ${y} ${x + r} ${y}Z`; };
export const twinkle = (x, y, r) => { const k = r * .18; return `M${x} ${y - r}Q${x + k} ${y - k} ${x + r} ${y}Q${x + k} ${y + k} ${x} ${y + r}Q${x - k} ${y + k} ${x - r} ${y}Q${x - k} ${y - k} ${x} ${y - r}Z`; };
export const star = (x, y, r, inner = .45, points = 5) => { let d = ''; for (let i = 0; i < points * 2; i++) { const a = i / (points * 2) * Math.PI * 2 - Math.PI / 2, q = i % 2 ? r * inner : r; d += `${i ? 'L' : 'M'}${(x + Math.cos(a) * q).toFixed(1)} ${(y + Math.sin(a) * q).toFixed(1)}`; } return d + 'Z'; };
export const petals = (x, y, r, inner, n, spread = .16, bulge = 1.2) => { let d = ''; for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2, b = a + Math.PI / n, c = (t, q) => `${(x + Math.cos(t) * q).toFixed(1)} ${(y + Math.sin(t) * q).toFixed(1)}`; d += `${i ? 'L' : 'M'}${c(a - spread, r)}Q${c(a, r * bulge)} ${c(a + spread, r)}L${c(b, inner)}`; } return d + 'Z'; };
export const mix = (a, b, t) => { const p = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16)), A = p(a), B = p(b); return '#' + A.map((v, i) => Math.round(v + (B[i] - v) * t).toString(16).padStart(2, '0')).join(''); };
export const dice = seed => { let s = (Math.abs(Math.round(seed)) % 2147483646) + 1; return () => (s = (s * 16807) % 2147483647) / 2147483647; };

// ---- writing by hand --------------------------------------------------------
// A stroke alphabet in a unit box, for shirts, hulls and shop signs.
const GLYPH = {
  A: 'M0 1L.5 0L1 1M.2 .65L.8 .65', B: 'M0 0L0 1L.55 1C1.08 1 1.08 .5 .55 .5L0 .5M.5 .5C.95 .5 .95 0 .5 0L0 0', C: 'M.95 .15C.6 -.15 0 0 0 .5C0 1 .6 1.15 .95 .85', D: 'M0 0L0 1L.4 1C1.15 1 1.15 0 .4 0Z',
  E: 'M.92 0L0 0L0 1L.92 1M0 .5L.72 .5', F: 'M.92 0L0 0L0 1M0 .5L.72 .5', G: 'M.95 .15C.6 -.15 0 0 0 .5C0 1.05 .95 1.18 .95 .55L.55 .55', H: 'M0 0L0 1M.95 0L.95 1M0 .5L.95 .5',
  I: 'M.5 0L.5 1', J: 'M.8 0L.8 .7C.8 1.1 .1 1.1 .05 .7', K: 'M0 0L0 1M.95 0L.05 .55L1 1', L: 'M0 0L0 1L.9 1', M: 'M0 1L.05 0L.5 .68L.95 0L1 1', N: 'M0 1L0 0L.95 1L.95 0', O: 'M.5 0C-.15 0-.15 1 .5 1C1.15 1 1.15 0 .5 0Z',
  P: 'M0 1L0 0C1.1 -.05 1.1 .58 .05 .55', Q: 'M.5 0C-.15 0-.15 1 .5 1C1.15 1 1.15 0 .5 0ZM.6 .7L1 1.05', R: 'M0 1L0 0C1.1 -.05 1.1 .55 .05 .52M.5 .53L1 1', S: 'M1 .1C.6 -.1 0 0 .1 .28C.2 .52 .95 .45 .95 .76C.95 1.06 .3 1.06 0 .86',
  T: 'M0 0L1 0M.5 0L.5 1', U: 'M0 0L0 .65C0 1.12 .95 1.12 .95 .65L.95 0', V: 'M0 0L.5 1L1 0', W: 'M0 0L.25 1L.5 .35L.75 1L1 0', X: 'M0 0L1 1M1 0L0 1', Y: 'M0 0L.5 .5L1 0M.5 .5L.5 1', Z: 'M0 0L.95 0L0 1L1 1',
  0: 'M.5 0C0 0 0 1 .5 1C1 1 1 0 .5 0Z', 1: 'M.2 .2L.55 0L.55 1', 2: 'M.05 .2C.2 -.12 1 -.08 .9 .32C.8 .6 .2 .75 .05 1L1 1', 3: 'M.1 .08C.6 -.1 1.05 .1 .85 .35C.75 .48 .5 .48 .4 .48C.95 .48 1.05 .85 .75 .97C.5 1.05 .2 1 .05 .88', 4: 'M.75 1L.75 0L0 .7L1 .7', 5: 'M.9 0L.15 0L.1 .45C.5 .3 1 .45 .92 .75C.82 1.08 .25 1.05 .05 .88',
  6: 'M.85 .05C.3 0 0 .4 .05 .7C.1 1.1 .95 1.08 .92 .7C.9 .4 .25 .4 .08 .65', 7: 'M0 0L.95 0L.35 1', 8: 'M.5 .47C0 .4 .1 0 .5 0C.9 0 1 .4 .5 .47C-.1 .55 0 1 .5 1C1 1 1.1 .55 .5 .47Z', 9: 'M.92 .35C.75 .65 .1 .62 .08 .3C.05 -.1 .9 -.1 .95 .3C1 .6 .7 1 .2 .98',
  '!': 'M.5 0L.5 .66M.5 .94L.5 1', '?': 'M.1 .2C.2 -.12 1 -.05 .85 .3C.75 .48 .5 .45 .5 .7M.5 .94L.5 1', '-': 'M.15 .5L.85 .5', '.': 'M.5 .95L.5 1', '…': 'M.15 .95L.15 1M.5 .95L.5 1M.85 .95L.85 1', ',': 'M.5 .9L.38 1.2', '+': 'M.1 .5L.9 .5M.5 .1L.5 .9', "'": 'M.5 0L.45 .22', '&': 'M1 1L.25 .3C.1 0 .75 -.1 .65 .25C.55 .5 0 .5 .05 .8C.1 1.12 .75 1.05 .9 .55', '♥': 'M.5 .95C-.3 .45 .1 -.15 .5 .25C.9 -.15 1.3 .45 .5 .95Z', '★': 'M.5 0L.65 .38L1 .4L.72 .62L.82 1L.5 .78L.18 1L.28 .62L0 .4L.35 .38Z',
};
// Chinese, Hebrew, Hindi, a rocket with a girl in it: such letters join, turn round and stand closer than ours. The browser sets them, a whole row at a time.
const OTHERS = /[\p{Extended_Pictographic}\p{Regional_Indicator}]|[^\p{Script=Latin}\p{Script=Cyrillic}\p{Script=Greek}\p{N}\p{P}\p{S}\p{Z}]/u, FONT = h => `600 ${h * 1.12}px Mali, 'Noto Sans CJK JP', 'Noto Sans', sans-serif`;
const others = t => [...String(t).toUpperCase()].some(ch => !GLYPH[ch] && OTHERS.test(ch));
// How wide a row becomes, written `h` units tall.
export function breadth(sk, text, h) { if (!others(text)) return [...String(text)].length * h * .965; const c = sk.ink; c.save(); c.font = FONT(h); const w = c.measureText(text).width; c.restore(); return w; }
// Centred on (cx, cy), `h` units tall.
export function write(sk, text, cx, cy, h, color = INK, weight = 1) {
  if (others(text)) { const c = sk.ink; c.save(); c.font = FONT(h); c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = color; c.fillText(text, cx, cy); c.restore(); return; }
  const w = h * .72, step = w * 1.34, ink = sk.ink, chars = [...String(text).toUpperCase()]; let x = cx - (chars.length * step - (step - w)) / 2;
  for (const ch of chars) {
    if (GLYPH[ch]) { ink.save(); ink.translate(x, cy - h / 2); ink.scale(w, h); ink.lineWidth = sk.lineWidth * weight / h; ink.strokeStyle = color; ink.stroke(new Path2D(GLYPH[ch])); ink.restore(); }
    else if (ch.trim()) { ink.save(); ink.font = `600 ${h * 1.25}px Mali, 'Noto Sans CJK JP', 'Noto Sans', sans-serif`; ink.textAlign = 'center'; ink.textBaseline = 'middle'; ink.fillStyle = color; ink.fillText(ch, x + w / 2, cy); ink.restore(); }      // other alphabets
    x += step;
  }
}
