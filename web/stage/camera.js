// Where we are looking from: a point in the ship's world and a zoom.

const ease = t => (t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

export class Camera {
  constructor() { this.x = 0; this.y = 0; this.k = .4; this.W = 1; this.H = 1; this.bounds = { x: 0, y: 0, w: 1, h: 1 }; this.flight = null; this.min = .1; this.max = 4; }
  size(W, H) { this.W = W; this.H = H; }
  // The view that shows a box inside the window, minus what panels cover.
  fit(b, pad = {}) {
    const { t = 0, r = 0, b: B = 0, l = 0 } = pad, k = clamp(Math.min((this.W - l - r) / b.w, (this.H - t - B) / b.h), this.min, this.max);
    return { k, x: b.x + b.w / 2 - (l - r) / 2 / k, y: b.y + b.h / 2 - (t - B) / 2 / k };
  }
  jump(v) { Object.assign(this, v); this.flight = null; }
  fly(to, now, ms = 950) { this.flight = { from: { x: this.x, y: this.y, k: this.k }, to, t0: now, ms }; }
  get flying() { return !!this.flight; }
  step(now) {
    const f = this.flight; if (!f) return false;
    const t = clamp((now - f.t0) / f.ms, 0, 1), e = ease(t), { from: a, to: b } = f; this.k = a.k * (b.k / a.k) ** e;
    // Move so that what we approach stays put on the glass instead of swinging past.
    const w = Math.abs(a.k / b.k - 1) < .02 ? 1 - e : (1 / this.k - 1 / b.k) / (1 / a.k - 1 / b.k);
    this.x = b.x + (a.x - b.x) * w; this.y = b.y + (a.y - b.y) * w; if (t >= 1) { this.jump(b); } return true;
  }
  zoomAt(px, py, factor) { const [wx, wy] = this.world(px, py); this.flight = null; this.k = clamp(this.k * factor, this.min, this.max); this.x = wx - (px - this.W / 2) / this.k; this.y = wy - (py - this.H / 2) / this.k; this.#keep(); }
  pan(dx, dy) { this.flight = null; this.x -= dx / this.k; this.y -= dy / this.k; this.#keep(); }
  #keep() { const b = this.bounds; this.x = clamp(this.x, b.x, b.x + b.w); this.y = clamp(this.y, b.y, b.y + b.h); }
  screen(x, y) { return [(x - this.x) * this.k + this.W / 2, (y - this.y) * this.k + this.H / 2]; }
  world(px, py) { return [(px - this.W / 2) / this.k + this.x, (py - this.H / 2) / this.k + this.y]; }
  sees(x, y, w, h, pad = 0) { const [a, b] = this.screen(x, y); return a < this.W + pad && b < this.H + pad && a + w * this.k > -pad && b + h * this.k > -pad; }
}
