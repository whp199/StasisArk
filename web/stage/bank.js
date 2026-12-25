// Drawings already made. Baking with the crayon costs a few milliseconds, so every
// picture is kept at the size it is needed, and only a little is baked per frame.
// Something slightly blurry for a moment is better than a stutter.
//
// When there are too many, those go that nobody has looked at for longest. Two kinds
// never go: what is in view (a view that needs more than planned would throw out its own
// rooms in turns, and all of them would flicker), and the small pictures of the whole
// ship, because the way back there is short and none of its rooms may be missing.

import { Crayon } from '../art/crayon.js';
import { Sketch } from '../art/sketch.js';

const STEP = 1.25, SHARP = STEP ** 6, LARGEST = 20e6, SMALL = 3e6, WHILE = 90;
// The sizes things are drawn in. Beyond the last one they are only stretched: by then a line is a finger wide.
export const level = k => Math.min(SHARP, STEP ** Math.ceil(Math.log(k) / Math.log(STEP) - .2));
// Lines get relatively thicker when things are small, as a child would draw them.
const lineAt = k => Math.max(3.1, 4.6 / Math.sqrt(k) * .62 + 1.6), grainAt = k => Math.max(.72, k * 1.45);

export class Bank {
  constructor({ pixels = 48e6, budget = 7 } = {}) { this.crayon = new Crayon(); this.map = new Map(); this.pixels = 0; this.max = pixels; this.ms = budget; this.spent = 0; this.waiting = 0; this.turn = 0; this.far = 0; document.addEventListener('crayon', () => { this.map.clear(); this.pixels = 0; }); }
  // A new frame. `whole`: all of the ship is in view. `far` counts only those: however long the captain was in a cabin, what was in view just before is still there.
  frame(whole = false) { this.spent = 0; this.waiting = 0; this.turn++; this.whole = whole; if (whole) this.far++; }
  get free() { return this.spent < this.ms; }
  // `draw(sketch)` paints a w×h box of world units whose origin is its top left corner.
  // Returns { img, k, out } or null when it has to wait for a later frame. A picture that
  // would be larger than the crayon can manage is drawn smaller, and stretched.
  get(key, k, w, h, draw, o = {}) {
    const id = `${key}@${k.toFixed(3)}`, had = this.map.get(id); if (had) { this.map.delete(id); this.map.set(id, had); return this.#see(had); }
    if (!this.free && !o.now) { this.waiting++; return null; }
    const t0 = performance.now(), z = Math.min(1, this.crayon.max / (w * k), this.crayon.max / (h * k), Math.sqrt(LARGEST / (w * h)) / k), q = k * z, sk = new Sketch(w * q, h * q, o.line ?? lineAt(k)); sk.save().move(0, 0, q); const out = draw(sk); sk.restore();
    const img = this.crayon.bake(sk, { grain: (o.grain ?? grainAt(k)) * z, wobble: .8, ...o.crayon }), made = { img, k, out, w, h, size: img.width * img.height };
    this.map.set(id, made); this.pixels += made.size; this.spent += performance.now() - t0; this.#see(made); this.#tidy(); return made;
  }
  // The nearest size we have of something, while the right one is being drawn. On the way back that is often a large one: it is looked at, but it is none of the small pictures.
  any(key) { let best = null; for (const [id, v] of this.map) if (id.startsWith(key + '@') && (!best || v.k > best.k)) best = v; if (best) best.seen = this.turn; return best; }

  #see(v) { v.seen = this.turn; if (this.whole) v.far = this.far; return v; }
  #tidy() {
    for (const [id, v] of this.map) {
      if (this.pixels <= this.max) return; if (v.seen >= this.turn - 1 || (v.size < SMALL && v.far > this.far - WHILE)) continue;
      this.map.delete(id); this.pixels -= v.size;
    }
  }
}
