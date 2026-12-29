// Everything that stands still: space, the hull, the rooms and what is in them.

import { Sketch, box, circle, twinkle, dice, WHITE } from '../art/sketch.js';
import { DOME, FRONT, OPEN, ROOMS } from '../art/rooms.js';
import { DEFAULT_ROOMS, EMPTY_ROOM, frost } from '../art/cabin.js';
import { BELL, ENGINES, SIGHTS, bell, flames, hull, plan, rib, ribs } from '../art/ship.js';
import { clear, egg, forRoom, trim } from '../art/feasts.js';
import { sky } from './sky.js';
import { level } from './bank.js';
import { roomStyle } from './style.js';

export class Scenery {
  constructor(bank) { this.bank = bank; this.dress = {}; this.info = {}; this.shown = {}; this.sight = null; this.nextSight = 40; this.feast = null; this.lamps = []; this.before = {}; document.addEventListener('crayon', () => { this.near = this.whole = null; }); }
  build(seats, name) { this.plan = plan(seats); this.name = name; this.bolts = null; for (const r of this.plan.rooms) this.wear(r.id, {}); }

  // The calendar turned a page: whatever wears something else now is drawn again.
  keep(feast) { this.feast = feast; for (const r of this.plan.rooms) this.wear(r.id, { feast: forRoom(feast, r.kind) }); const f = forRoom(feast, 'hull'), key = JSON.stringify(f); if (key !== this.outer?.key) { this.outer = { key, f }; this.whole = this.whole && { ...this.whole }; this.near = null; } }
  // How a room looks now: {style, pod, on, night, count}. Its measures come from the drawing itself.
  wear(id, o) {
    const r = this.plan.by[id]; if (!r) return;
    const d = { ...this.dress[id], ...o }, key = `room:${id}:${JSON.stringify(d)}`; if (this.shown[id]?.key === key) return;
    this.dress[id] = d; this.info[id] = this.#draw(r, new Sketch(1, 1)); const was = this.shown[id]; this.shown[id] = { key, old: was && (this.bank.any(was.key) ? was.key : was.old) };          // the last look that was ever drawn stands in for the new one
  }
  #draw(r, s) {
    const d = this.dress[r.id], base = r.owner ? DEFAULT_ROOMS[r.owner] || EMPTY_ROOM : EMPTY_ROOM, style = r.kind === 'cabin' ? roomStyle(d.style, base) : null;
    const o = { ...d.feast, ...d.day, seed: r.seed, on: d.on, night: d.night, pod: r.kind === 'cabin' && (d.pod || !r.owner) }, more = {}; if (r.kind === 'garden') o.inside = s => trim(s, 'garden', r.w, r.h, o, more);
    const out = ROOMS[r.kind](s, r.w, r.h, style, o); if (r.kind === 'garden') clear(Object.assign(out, more)); else trim(s, r.kind, r.w, r.h, o, out);
    if (!OPEN.has(r.kind)) s.line(box(2, 2, r.w - 4, r.h - 4, 10), 1.3);
    return { ...out, blanket: style?.blanket, pod: r.kind === 'cabin' && !!(d.pod || !r.owner) };
  }
  spot(id) { return this.info[id]; }

  // ---- drawing ------------------------------------------------------------
  space(ctx, cam, now, dpr) {
    // The window has W × H dots, and w × h of what a page calls a pixel: on a fine screen that is fewer.
    // While somebody pulls at the window the sky they had is stretched over it, and a new one is drawn when the hand rests.
    const { W, H } = cam, size = `${W}x${H}`; if (this.pulled?.size !== size) this.pulled = { size, at: now }; if (!this.sky || (this.sky.size !== size && now - this.pulled.at > .15)) this.sky = { size, W, H, dpr };
    const q = this.sky, z = Math.max(W / q.W, H / q.H), w = q.W / q.dpr, h = q.H / q.dpr, b = this.bank, dark = b.get(`sky:${q.size}`, Math.min(1, q.dpr), w, h, s => { s.flat(`M0 0L${w} 0L${w} ${h}L0 ${h}Z`, '#1c2656'); const r = dice(11653); for (let i = 0; i < 6; i++) s.scribble(r() * w, r() * h, 260, 80, ['#26337033', '#2c3a7a44', '#33306e44'][i % 3], { n: 12, width: 6 }); }, { now: true, crayon: { scratch: .4 }, line: 3 });
    ctx.drawImage(dark.img, 0, 0, q.W * z, q.H * z);
    // Two sheets of stars that slide past at different speeds. How far they have come is a share of the sheet: counted in dots it would change with the width of the window, and after some hours the stars would jump about while somebody pulls at it.
    for (const [seed, n, size, v, px] of [[7, 26000, 6, 2.2, .02], [23, 52000, 11, 5, .05]]) {
      const l = Math.max(700, w), L = l * q.dpr * z, sheet = b.get(`stars:${seed}:${q.size}`, q.dpr, l, h, s => { const r = dice(seed * 971); for (let i = 0; i < l * h / n; i++) { const q = 2 + r() * r() * size, x = r() * l, y = r() * h, c = r() > .5 ? '#ffe58a' : WHITE; for (const o of [-l, 0, l]) if (x + o > -20 && x + o < l + 20) s.flat(twinkle(x + o, y, q), c); } }, { now: true, line: 3, grain: q.dpr });
      let x = -((now * v + cam.x * px) / 1800 % 1) * L; if (x > 0) x -= L; for (; x < W; x += L) ctx.drawImage(sheet.img, x, 0, L, q.H * z);
    }
    if (this.feast?.sky) sky(ctx, { x: 0, y: 0, w: W, h: H * .72 }, this.feast.sky, now, { colours: this.feast.colours, z: Math.min(2, dpr) }); this.#passing(ctx, cam, now);
  }
  // The chapel bell, as far as it has swung.
  bell(ctx, cam, swing) {
    const at = BELL(this.plan.by.chapel); if (!cam.sees(at.x - 40, at.y - 10, 80, 60)) return; const p = this.bank.get('bell', level(cam.k), 60, 60, s => { s.move(30, 12); bell(s); }) || this.bank.any('bell'); if (!p) return;
    const [x, y] = cam.screen(at.x, at.y); ctx.save(); ctx.translate(x, y); ctx.rotate(swing); ctx.drawImage(p.img, -30 * cam.k, -12 * cam.k, 60 * cam.k, 60 * cam.k); ctx.restore();
  }
  // Now and then something goes by.
  #passing(ctx, cam, now) {
    if (!this.sight && now > this.nextSight) { const all = Object.keys(SIGHTS), odd = Math.random() < .12; this.sight = { kind: odd ? 'whale' : all.filter(k => k !== 'whale')[Math.floor(Math.random() * (all.length - 1))], t0: now, y: .08 + Math.random() * .8, v: 13 + Math.random() * 12, z: .5 + Math.random() * .7 }; }
    const g = this.sight; if (!g) return; const x = cam.W + 200 - (now - g.t0) * g.v * (g.kind === 'comet' ? 9 : 1); if (x < -400) { this.sight = null; this.nextSight = now + 50 + Math.random() * 160; return; }
    const p = this.bank.get(`sight:${g.kind}`, g.z, 420, 260, s => { s.move(180, 130); SIGHTS[g.kind](s); }, { crayon: { halo: 3 } }); if (p) ctx.drawImage(p.img, x, cam.H * g.y + Math.sin(now * .3) * 9 - 130 * g.z);
  }
  outside(ctx, cam, now) {
    const P = this.plan, B = P.bounds, b = this.bank, far = Math.min(level(cam.k), 1500 / B.w);
    // From far away one picture of the whole hull will do; close by, only the part in view is drawn.
    const F = this.outer, whole = b.get(`hull:${this.name}:${P.segments}:${F?.key || ''}`, far, B.w, B.h, s => { s.move(-B.x, -B.y); return hull(s, P, this.name, F?.f); }, { now: !this.whole }) || this.whole; if (whole) { this.whole = whole; if (whole.out) this.lamps = whole.out; }
    let near = null; if (cam.k > far * 1.02) { if (!cam.flying) this.#near(cam); near = this.near; }
    if (whole) { const [x, y] = cam.screen(B.x, B.y); ctx.drawImage(whole.img, x, y, B.w * cam.k, B.h * cam.k); }
    if (near && cam.k > far * 1.02) { const [x, y] = cam.screen(near.x, near.y); ctx.drawImage(near.img, x, y, near.w * cam.k, near.h * cam.k); }
    const f = Math.floor(now * 8);
    for (const [i, [X, Y, z]] of ENGINES.entries()) if (cam.sees(X - 300, Y - 80, 340, 160)) { const n = (f + i * 2) % 3, p = b.get(`flame:${n}:${z}`, level(cam.k), 300, 150, s => { s.move(284, 75, z * .92); flames(s, n); }) || b.any(`flame:${n}:${z}`); if (p) { const [x, y] = cam.screen(X - 284, Y - 75); ctx.drawImage(p.img, x, y, 300 * cam.k, 150 * cam.k); } }
  }
  #near(cam) {
    const n = this.near, w = cam.W / cam.k * 1.15, h = cam.H / cam.k * 1.15, x = cam.x - w / 2, y = cam.y - h / 2;
    if (n && Math.abs(n.k - cam.k) < cam.k * .03 && n.x <= cam.x - cam.W / cam.k / 2 && n.y <= cam.y - cam.H / cam.k / 2 && n.x + n.w >= cam.x + cam.W / cam.k / 2 && n.y + n.h >= cam.y + cam.H / cam.k / 2) return;
    const F = this.outer, made = this.bank.get(`near:${x.toFixed()}:${y.toFixed()}:${F?.key || ''}`, Math.min(cam.k, 2.4), w, h, s => { s.move(-x, -y); hull(s, this.plan, this.name, F?.f); }); if (made) this.near = { ...made, x, y, k: cam.k };
  }
  room(ctx, cam, r) {
    if (!cam.sees(r.x - 20, r.y - 20, r.w + 40, r.h + 40)) return false;
    const pad = OPEN.has(r.kind) ? 20 : 0, show = this.shown[r.id], k = level(cam.k), paint = s => { s.move(pad, pad); this.#draw(r, s); };
    const draw = (k, o) => this.bank.get(show.key, k, r.w + pad * 2, r.h + pad * 2, paint, o), p = (cam.flying ? this.bank.any(show.key) : null) || draw(k) || this.bank.any(show.key) || (show.old && this.bank.any(show.old)) || draw(Math.min(k, .8), { now: true });          // rather a small one at once than a hole in the ship
    if (p) { const [x, y] = cam.screen(r.x - pad, r.y - pad); ctx.drawImage(p.img, x, y, (r.w + pad * 2) * cam.k, (r.h + pad * 2) * cam.k); } return true;
  }
  // The eggs somebody hid here.
  eggs(ctx, cam, r) {
    for (const e of this.feast?.eggs || []) { if (e.room !== r.id || !cam.sees(r.x + e.x - 40, r.y + e.y - 40, 80, 80)) continue; const key = `egg:${e.made}:${e.nook}`, p = this.bank.get(key, level(cam.k), 80, 80, s => { s.move(40 - e.x, 40 - e.y); egg(s, e); }) || this.bank.any(key); if (p) { const [x, y] = cam.screen(r.x + e.x - 40, r.y + e.y - 40); ctx.drawImage(p.img, x, y, 80 * cam.k, 80 * cam.k); } }
  }
  // Under the dome one looks up at the same sky.
  under(ctx, cam, r, now, dpr) {
    const kind = this.feast?.sky; if (!kind || !this.feast.night || !cam.sees(r.x, r.y, r.w, r.h)) return; const [x, y] = cam.screen(r.x, r.y), k = cam.k, dome = new Path2D(); dome.addPath(new Path2D(DOME(r.w, r.h)), new DOMMatrix([k, 0, 0, k, x, y])); ctx.save(); ctx.clip(dome);
    sky(ctx, { x: x + r.w * k * .12, y: y + r.h * k * .1, w: r.w * k * .76, h: r.h * k * .5, sx: .3, sy: .22 }, kind, now + 40, { colours: this.feast.colours, z: Math.min(2, k * .75) }); ctx.restore();
  }
  // Furniture that stands before the people. `n` is what lies on it or in it; until that is drawn it stands there as it was.
  front(ctx, cam, r, name, n = 0) {
    const key = `front:${name}:${r.w}:${JSON.stringify(n)}`, now = this.bank.get(key, level(cam.k), r.w, r.h, s => FRONT[name](s, r.w, r.h, n)) || this.bank.any(key), p = now || this.before[name]; if (now) this.before[name] = now; if (p) { const [x, y] = cam.screen(r.x, r.y); ctx.drawImage(p.img, x, y, r.w * cam.k, r.h * cam.k); }
  }
  frost(ctx, cam, r, at) { const p = this.bank.get('frost', level(cam.k), 140, 280, s => frost(s, 70, 262)) || this.bank.any('frost'); if (p) { const [x, y] = cam.screen(r.x + at.x - 70, r.y + at.y + 14 - 262); ctx.drawImage(p.img, x, y, 140 * cam.k, 280 * cam.k); } }
  ribs(ctx, cam) { const k = level(cam.k); for (const { x, y, h } of this.bolts ||= ribs(this.plan)) { if (!cam.sees(x - 20, y - 14, 40, h + 28)) continue; const p = this.bank.get(`rib:${h}`, k, 40, h + 28, s => { s.move(20, 14); rib(s, h); }) || this.bank.any(`rib:${h}`); if (p) { const [a, b] = cam.screen(x - 20, y - 14); ctx.drawImage(p.img, a, b, 40 * cam.k, (h + 28) * cam.k); } } }
}
