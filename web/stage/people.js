// Everybody aboard, moving. A figure is one body: the Glimmer Twins have two of them.
// What somebody is up to comes from the ship; how that looks is decided here.

import { drawAsleep, drawGirl, reach } from '../art/girl.js';
import { need, known } from '../art/made.js';
import { EMOTES } from '../art/icons.js';
import { FEET, G, Places, gesture, itemIn, looksOf, posture, roomy } from './places.js';
import { level } from './bank.js';

const SPEED = 185, tags = new Map(), tag = look => { const s = JSON.stringify(look); if (!tags.has(s)) tags.set(s, tags.size + 1); return tags.get(s); };
const rnd = (a, b) => a + Math.random() * (b - a), STERN = new Set(['radio', 'gallery', 'lifeboat', 'library', 'reactor']);

// The paper she is drawn on, in her own units: wide enough for hair, wings, tails, costumes and whatever she made herself.
function paper(L) {
  let half = reach(L), top = 238, low = 268;
  for (const n of Object.values(L.made || {})) { const b = known(n)?.bounds; if (b) { half = Math.max(half, -b[0] + 14, b[0] + b[2] + 14); top = Math.max(top, -b[1] + 14); low = Math.max(low, b[1] + b[3] + 14); } }
  return { half: Math.min(half, 260), top: Math.min(top, 350), low: Math.min(low, 300) };
}

class Figure {
  constructor(p, body) { Object.assign(this, { id: p.id, body, key: `${p.id}:${body}`, path: [], emotes: [], room: null, x: 0, y: 0, spot: null, blink: rnd(1, 5), talks: 0, arms: null, armsTill: 0, item: null, itemTill: 0, gaze: 0, gazeTill: 0, seed: Math.random() * 6, img: null, zzz: 0 }); }
}

export class People {
  constructor(bank, scenery) { this.bank = bank; this.scenery = scenery; this.places = new Places(); this.all = new Map(); this.now = 0; this.pinned = new Set(); }
  of(id) { return [...this.all.values()].filter(f => f.id === id); }
  figure(id, body = 0) { return this.all.get(`${id}:${body}`) || this.all.get(`${id}:0`); }

  // She changed: moved, dressed, fell asleep, sat down to type.
  async sync(p) {
    await need(p.look, { made: p.made }); const looks = looksOf(p);
    looks.forEach((look, i) => {
      const key = `${p.id}:${i}`, f = this.all.get(key) || new Figure(p, i); this.all.set(key, f);
      f.p = p; f.look = look; f.tag = tag(look); f.paper = paper(look); f.size = G * (look.size || 1);
      const r = this.scenery.plan.by[p.room], info = r && this.scenery.spot(r.id); if (!info) return;
      const spot = this.places.take(r, info.spots, key, p, i); if (!spot) return;
      if (!f.room || !this.awake) { Object.assign(f, { room: r.id, x: spot.x, y: spot.y, path: [] }); } else if (f.goal !== r.id || !f.spot || f.spot.x !== spot.x || f.spot.y !== spot.y) this.#walk(f, r, spot);
      f.spot = spot; f.goal = r.id; f.pod = [info.spots.pod, info.spots.pod2].includes(spot);
    });
    for (const f of this.of(p.id)) if (f.body >= looks.length) this.all.delete(f.key);
  }
  gone(id) { for (const f of this.of(id)) { this.places.leave(f.key); this.all.delete(f.key); } }

  // Out through the nearest wall, in through another. Tower and garden are reached by a lift.
  #walk(f, r, spot) {
    const from = this.scenery.plan.by[f.room], asleep = f.spot?.pose === 'asleep', floor = this.scenery.spot(f.room)?.floor; if (asleep && floor) { f.x += 92; f.y = floor + 48; }       // up, and beside the bed
    const beside = spot.pose === 'asleep' ? (this.scenery.spot(r.id)?.floor || spot.y) + 48 : spot.y;                 // she gets into bed from the floor
    f.path = []; if (from && f.room !== r.id) {
      const lift = q => ['garden', 'radio', 'chapel'].includes(q.kind), side = (q, other) => STERN.has(q.kind) ? 1 : q.kind === 'bridge' ? -1 : Math.sign(other.x + other.w / 2 - q.x - q.w / 2) || 1;
      const edge = (q, other, y) => lift(q) ? { x: null, y: y + 330, sink: true } : { x: side(q, other) > 0 ? q.w + 70 : -70, y };
      const out = edge(from, r, f.y), into = edge(r, from, beside);
      f.path.push({ ...out, x: out.x ?? f.x }, { room: r.id, x: into.x ?? spot.x, y: into.y, jump: true });
    }
    f.path.push({ x: spot.x, y: beside }); if (spot.pose === 'asleep') f.path.push({ x: spot.x, y: spot.y, jump: true });
  }

  // ---- small things that happen ------------------------------------------------
  talk(id, body, seconds) { const f = this.figure(id, body); if (f) f.talks = (2 * Math.floor((9 * (this.now + seconds) - 1) / 2) + 1) / 9; }          // the mouth opens four and a half times a second (see below), and not once more for the blink of an eye at the end
  act(id, text) {
    const a = gesture(text), it = itemIn(text); for (const f of this.of(id).slice(0, 1)) { if (a) { f.arms = a; f.armsTill = this.now + 3.2; } if (it) { f.item = it; f.itemTill = this.now + 26; } }
  }
  emote(id, kind) { const f = this.figure(id); if (f && EMOTES[kind]) f.emotes.push({ kind, t: this.now }); }
  mood(id, m) { for (const f of this.of(id)) f.p.mood = m; }
  // Heads turn to whoever speaks.
  look(id, seconds = 3.5) { const s = this.figure(id); if (!s) return; for (const f of this.all.values()) if (f.id !== id && f.room === s.room) { f.gaze = Math.abs(s.x - f.x) < 20 ? 0 : s.x > f.x ? 7 : -7; f.gazeTill = this.now + seconds; } }

  step(now) {
    const dt = Math.min(.1, now - this.now); this.now = now; let busy = false;
    for (const f of this.all.values()) {
      let left = SPEED * dt * (f.path.length > 1 ? 1.35 : 1);
      while (f.path.length && left > 0) {
        const t = f.path[0], dx = t.x - f.x, dy = t.y - f.y, d = Math.hypot(dx, dy); busy = true;
        if (t.jump) { if (t.room) f.room = t.room; f.x = t.x; f.y = t.y; f.path.shift(); continue; }
        if (d <= left) { f.x = t.x; f.y = t.y; f.path.shift(); left -= d; } else { f.x += dx / d * left; f.y += dy / d * left; f.dir = Math.sign(dx); left = 0; }
      }
      if (now > f.blink + .14) f.blink = now + rnd(2.2, 6.5); f.emotes = f.emotes.filter(e => now - e.t < 2.6);
      if (f.spot?.pose === 'asleep' && !f.path.length && now > f.zzz) { if (f.zzz) f.emotes.push({ kind: 'zzz', t: now }); f.zzz = now + rnd(5, 13); }
    }
    return busy;
  }
  here(room) { return [...this.all.values()].filter(f => f.room === room).sort((a, b) => a.y - b.y); }

  // ---- drawing -------------------------------------------------------------------
  #pose(f) {
    const now = this.now, walking = f.path.length > 0, sad = { mood: f.p.mood, gaze: now < f.gazeTill ? f.gaze : 0 };
    if (walking) return { pose: 'walk', phase: (Math.floor(now * 7.5 + f.seed) % 4) * Math.PI / 2, gaze: (f.dir || 0) * 7, mood: f.p.mood };
    if (f.pod) return f.p.state === 'awake' ? { ...sad, blink: now > f.blink } : { mood: 'sleep' };
    const o = posture(f.p, f.spot || {}, { arms: now < f.armsTill ? f.arms : undefined, item: now < f.itemTill ? f.item : undefined, look: now < f.gazeTill ? f.gaze : undefined });
    if (o.view === 'back' && now < f.talks) o.view = 'front';                              // she turns round to talk
    if (o.asleep) return { asleep: true, phase: (Math.floor(now * 1.1 + f.seed) % 4) * Math.PI / 2 };
    const wiggles = ['wave', 'cheer'].includes(o.arms) || (o.arms === 'desk' && f.p.doing?.kind === 'typing' && f.p.busy);
    return { ...sad, ...o, ...(this.pinned?.has(f.id) && { fish: true }), phase: wiggles ? (Math.floor(now * 7) % 4) * Math.PI / 4 : 0, talk: now < f.talks && Math.floor(now * 9) % 2 === 0, blink: now > f.blink && o.view !== 'back' };
  }
  #g(f) { return f.size * roomy(this.scenery.plan.by[f.room]?.kind); }
  draw(ctx, cam, f) {
    const r = this.scenery.plan.by[f.room]; if (!r) return; const o = this.#pose(f), size = this.#g(f) * (f.pod ? .82 : 1), k = level(cam.k), g = size * k, [sx, sy] = cam.screen(r.x + f.x, r.y + f.y);
    if (o.asleep) {
      const c = this.scenery.spot(f.room)?.blanket, p = this.bank.get(`asleep:${f.tag}:${c}:${o.phase}`, k, 350, 290, s => { s.move(150, 150); drawAsleep(s, f.look, { blanket: c, phase: o.phase }); }) || (f.img?.half ? null : f.img); if (p) { f.img = p; ctx.drawImage(p.img, sx - 150 * cam.k, sy - 150 * cam.k, 350 * cam.k, 290 * cam.k); }
    } else {
      const { top, low } = f.paper, half = o.item ? Math.max(f.paper.half, reach(f.look, o.item)) : f.paper.half, w = half * 2, h = top + low, boil = Math.floor(this.now * 2.4 + f.seed) % 2, name = `girl:${f.tag}:${Object.values(o).join()}`, opts = s => ({ line: 5 + 2.8 * (1 - Math.min(1, g)), grain: Math.max(.7, g * 1.55), crayon: { halo: Math.max(1.5, 6 * g), seed: 3 + s } });
      const paint = s => { s.move(half, top); drawGirl(s, f.look, o); }, one = this.bank.get(name, g, w, h, paint, opts(0)), p = (boil && one && this.bank.free && !cam.flying ? this.bank.get(name + ':2', g, w, h, paint, opts(1)) : null) || one || (f.img?.half ? f.img : null);
      if (p) {
        p.half ||= half; p.top ||= top; p.low ||= low; f.img = p; const s = size * cam.k, breath = f.path.length ? 1 : 1 + Math.sin(this.now * 1.7 + f.seed) * .006, up = f.pod ? 6 * cam.k : 0;
        ctx.drawImage(p.img, sx - p.half * s, sy - up - (p.top + FEET) * s * breath, p.half * 2 * s, (p.top + p.low) * s * breath);
      }
      if (f.pod && f.p.state !== 'awake') this.scenery.frost(ctx, cam, r, f);
    }
  }
  emotes(ctx, cam, seen = () => true) {
    for (const f of this.all.values()) if (seen(f)) for (const e of f.emotes) {
      const h = this.head(f.id, f.body, cam); if (!h) continue; const t = (this.now - e.t) / 2.6, p = this.bank.get(`emote:${e.kind}`, level(cam.k) * .62, 96, 96, s => { s.move(48, 48); EMOTES[e.kind](s); }, { crayon: { halo: 2.5 } }) || this.bank.any(`emote:${e.kind}`); if (!p) continue;
      const pop = Math.min(1, t * 9), z = 96 * .62 * cam.k * (.6 + .4 * pop); ctx.globalAlpha = t > .72 ? (1 - t) / .28 : 1; ctx.drawImage(p.img, h.x - z / 2 + Math.sin(t * 7 + f.seed) * 5, h.y - z * .9 - t * 34 * cam.k, z, z); ctx.globalAlpha = 1;
    }
  }
  // Where the top of a head is on the glass. Null when it cannot be seen.
  head(id, body, cam) {
    const f = this.figure(id, body), r = f && this.scenery.plan.by[f.room]; if (!r || !cam.sees(r.x, r.y, r.w, r.h)) return null;
    const low = f.spot?.pose === 'asleep' && !f.path.length, [x, y] = cam.screen(r.x + f.x + (low ? 14 : 0), r.y + f.y - (low ? 58 : (FEET + 128) * this.#g(f) * (f.pod ? .82 : 1))); return { x, y, room: f.room, asleep: low };
  }
  // Her outline in the ship's coordinates, for the button that lies over her.
  box(f) { const r = this.scenery.plan.by[f.room]; if (!r) return null; if (f.spot?.pose === 'asleep' && !f.path.length) return { x: r.x + f.x - 54, y: r.y + f.y - 54, w: 164, h: 118 }; const g = this.#g(f), w = 190 * g, h = (FEET + 124) * g; return { x: r.x + f.x - w / 2, y: r.y + f.y - h, w, h }; }
}
