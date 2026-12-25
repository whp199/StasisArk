// The captain's drawing pad: a box of crayons and a sheet of paper. What is drawn on it goes
// aboard the same way as what the girls make, as plain shapes and lines in SVG, and is drawn
// again with the ship's own crayon. While drawing, the paper already shows it like that.

import { crayon, h, icon, sheetOf } from './kit.js';
import { box, Sketch, WHITE } from '../art/sketch.js';
import { drawMade, eggShape, paint } from '../art/made.js';

const BOX = { black: '#1b1a22', white: '#fffefa', red: '#d8434a', orange: '#f08a3c', yellow: '#ffd65c', green: '#4aa365', mint: '#8fd3b4', sky: '#8fd0ff', blue: '#3f6fc4', violet: '#9a76d6', pink: '#ff9db0', brown: '#9a6a43' };
const SHEET = { ornament: [100, 100], card: [110, 140], egg: [100, 130], pumpkin: [200, 150], wall: [150, 110] };           // the sizes the ship knows (stasisark/made.py)
const VIEW = { ornament: [-5, -9, 110, 114], card: [-5, -5, 120, 150], egg: [-7, -5, 114, 140], pumpkin: [-46, -64, 292, 238], wall: [-5, -5, 160, 120] };
const PAPER = { card: '#ffe9a8', egg: '#ffd6e2', wall: '#fffdf5' }, LINE = { ornament: 5, card: 3.6, egg: 4.2, pumpkin: 6, wall: 4.2 }, FULL = 116, EGG = [100 / 72, 130 / 92];
const n1 = v => Math.round(v * 10) / 10, HOLE = '#ffe27a';

// Points that do not matter for the shape are left out (Ramer, Douglas and Peucker).
function thin(p, e) {
  if (p.length < 3) return p; const [ax, ay] = p[0], [bx, by] = p.at(-1), len = Math.hypot(bx - ax, by - ay); let far = 0, at = 0;
  for (let i = 1; i < p.length - 1; i++) { const d = len < .01 ? Math.hypot(p[i][0] - ax, p[i][1] - ay) : Math.abs((bx - ax) * (ay - p[i][1]) - (ax - p[i][0]) * (by - ay)) / len; if (d > far) { far = d; at = i; } }
  return far > e ? [...thin(p.slice(0, at + 1), e).slice(0, -1), ...thin(p.slice(at), e)] : [p[0], p.at(-1)];
}
// A soft line through the points; closed if it is the edge of a shape.
function soft(p, closed) {
  const q = p.map(([x, y]) => [n1(x), n1(y)]), mid = (a, b) => `${n1((a[0] + b[0]) / 2)} ${n1((a[1] + b[1]) / 2)}`; if (q.length < 3) return `M${q[0].join(' ')}L${q.at(-1).join(' ')}`;
  if (closed) return `M${mid(q.at(-1), q[0])}${q.map((a, i) => `Q${a.join(' ')} ${mid(a, q[(i + 1) % q.length])}`).join('')}Z`;
  return `M${q[0].join(' ')}${q.slice(1, -1).map((a, i) => `Q${a.join(' ')} ${i === q.length - 3 ? q.at(-1).join(' ') : mid(a, q[i + 2])}`).join('')}`;
}
const dot = (x, y, r) => `M${n1(x - r)} ${n1(y)}a${r} ${r} 0 1 0 ${n1(2 * r)} 0a${r} ${r} 0 1 0 ${n1(-2 * r)} 0Z`;

export class Pad {
  constructor(kind, onchange = () => {}) {
    const [x, y, w, hh] = VIEW[kind], W = Math.min(376, 390 * w / hh); Object.assign(this, { kind, onchange, ops: [], color: kind === 'pumpkin' ? HOLE : BOX.black, size: 6, fill: kind === 'pumpkin', paper: PAPER[kind] || null });
    this.c = sheetOf(W, W * hh / w, 'Drawing paper'); this.c.className = 'pad'; this.k = this.c.width / w; this.o = [-x * this.k, -y * this.k];
    const swatch = (c, label) => h('button.crayon', { type: 'button', title: label, 'aria-label': label, style: { '--c': c }, onclick: () => { this.color = c; this.#tools(); } }), many = h('input', { type: 'color', value: '#c98b52', title: 'Another colour', 'aria-label': 'Another colour', oninput: e => { this.color = e.target.value; this.#tools(); } });
    this.box = kind === 'pumpkin' ? null : h('div.crayons', { role: 'group', 'aria-label': 'Crayons' }, Object.entries(BOX).map(([l, c]) => swatch(c, l)), many);
    this.way = kind === 'pumpkin' ? null : h('div.chips', null, [['Thin', false, 2.5], ['Middling', false, 6], ['Fat', false, 13], ['Filled', true, 6]].map(([l, f, s]) => h('button', { type: 'button', 'data-way': `${f}${s}`, onclick: () => { this.fill = f; this.size = s; this.#tools(); } }, l)));
    this.undo = h('button', { type: 'button', onclick: () => { this.ops.pop(); this.#show(); } }, icon('back', 20), 'Undo'); this.told = h('p.quiet', { 'aria-live': 'polite' });
    const sheet = this.paper && h('label.swatch', null, h('input', { type: 'color', value: this.paper, oninput: e => { this.paper = e.target.value; this.#show(); } }), { egg: 'the egg', card: 'the paper', wall: 'the paper' }[kind]);
    this.el = h('div.padbox', null, this.c, this.box, h('div.row', null, this.way, this.undo, sheet), this.told); this.#hand(); this.#tools(); this.#show();
  }
  get empty() { return !this.ops.length; }
  get svg() {
    const [w, hh] = SHEET[this.kind], one = o => `<path d="${o.d}" ${o.f ? `fill="${o.f}"${o.s === null ? ' stroke="none"' : ''}` : `fill="none" stroke="${o.s}" stroke-width="${o.w}"`}/>`;
    return `<svg viewBox="0 0 ${w} ${hh}">${this.paper ? `<rect x="-2" y="-2" width="${w + 4}" height="${hh + 4}" fill="${this.paper}" stroke="none"/>` : ''}${this.ops.map(one).join('')}</svg>`;
  }

  // ---- the hand ----------------------------------------------------------------------
  #hand() {
    const { c } = this, at = e => { const r = c.getBoundingClientRect(); return [((e.clientX - r.left) * c.width / r.width - this.o[0]) / this.k, ((e.clientY - r.top) * c.height / r.height - this.o[1]) / this.k]; }; let p = null;
    c.addEventListener('pointerdown', e => { if (e.button) return; e.preventDefault(); if (this.ops.length >= FULL) { this.#show('The sheet is full. Undo something, or call it done.'); return; } c.setPointerCapture(e.pointerId); p = [at(e)]; });
    c.addEventListener('pointermove', e => {
      if (!p) return; const x = c.getContext('2d'); x.save(); x.setTransform(this.k, 0, 0, this.k, ...this.o); x.lineCap = x.lineJoin = 'round'; x.strokeStyle = this.fill ? '#1b1a22' : this.color; x.lineWidth = this.fill ? 1.4 : this.size;
      for (const q of (e.getCoalescedEvents?.() || []).concat(e)) { const b = at(q), a = p.at(-1); if (Math.hypot(b[0] - a[0], b[1] - a[1]) < .7) continue; x.beginPath(); x.moveTo(...a); x.lineTo(...b); x.stroke(); p.push(b); } x.restore();
    });
    const done = () => { if (!p) return; const q = p; p = null; this.#add(q); }; c.addEventListener('pointerup', done); c.addEventListener('pointercancel', done);
  }
  #add(p) {
    const xs = p.map(q => q[0]), ys = p.map(q => q[1]), small = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) < (this.fill ? 4 : 1.5), hole = this.kind === 'pumpkin';
    if (small) this.ops.push({ d: dot(...p[0], hole ? 8 : Math.max(1.4, this.size * .62)), f: this.color, ...(!hole && { s: null }) });
    else { let e = this.fill ? .55 : .45, d; do { d = soft(thin(p, e), this.fill); e *= 1.6; } while (d.length > 5200); this.ops.push(this.fill ? { d, f: this.color } : { d, s: this.color, w: this.size }); }
    this.#show();
  }

  // ---- the paper ------------------------------------------------------------------------
  #tools() { this.box?.querySelectorAll('.crayon').forEach(b => b.setAttribute('aria-pressed', String(b.style.getPropertyValue('--c') === this.color))); this.way?.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.way === `${this.fill}${this.size}`))); }
  #show(word) {
    const { c, k, o, kind } = this, s = new Sketch(c.width, c.height, LINE[kind]), [w, hh] = SHEET[kind], put = () => paint(s, this.ops); s.move(...o, k);
    if (kind === 'egg') { const all = f => s.at(50, 65, 1, 0, 1, () => { for (const l of s.layers) l.scale(...EGG); f(eggShape()); }); all(d => s.shape(d, this.paper, { ink: 0 })); s.save(); for (const l of s.layers) { l.translate(50, 65); l.scale(...EGG); l.clip(new Path2D(eggShape())); l.scale(1 / EGG[0], 1 / EGG[1]); l.translate(-50, -65); } put(); s.restore(); all(d => s.shape(d, null, { ink: .8, cover: false })); }
    else if (kind === 'pumpkin') { const z = 1 / .7867; s.at(100, 126 * z, z, 0, 1, () => drawMade(s, { kind })); for (const op of this.ops) s.shape(op.d, HOLE, { ink: .8, inkColor: '#7a2f12' }); }
    else if (kind === 'ornament') { s.line('M50 -9L50 3', .5, '#8a7440'); for (let i = 0; i < 24; i++) { const a = i / 24 * 6.283; s.flat(dot(50 + Math.cos(a) * 48, 51 + Math.sin(a) * 48, .8), '#d9cfba'); } put(); }
    else { s.shape(box(-2, -2, w + 4, hh + 4, 4), this.paper || WHITE, { ink: .8 }); s.clip(box(-1, -1, w + 2, hh + 2, 3), put); s.shape(box(-2, -2, w + 4, hh + 4, 4), null, { ink: .8, cover: false }); }
    const x = c.getContext('2d'); x.clearRect(0, 0, c.width, c.height); x.drawImage(crayon().bake(s, { grain: 1.1, seed: 5, wobble: .5 }), 0, 0); this.undo.disabled = !this.ops.length;
    this.told.textContent = word || (this.ops.length ? '' : { pumpkin: 'Draw round a hole and it is cut out. A click makes a small round one.', ornament: 'The string goes at the top. Two or three big shapes can be seen from the sofa.', egg: 'Paint it. It cannot break.', card: 'This is the front. The words come inside.', wall: 'Anything you like.' }[kind]); this.onchange(this);
  }
}
