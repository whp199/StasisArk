// The view through the ship's side: it draws the Ark and everybody in it, follows the
// captain, and turns clicks into places, people and things.

import { Bank, level } from './bank.js';
import { Bubbles } from './bubbles.js';
import { Camera } from './camera.js';
import { glow, lamps, waver } from './glow.js';
import { People } from './people.js';
import { Scenery } from './scenery.js';
import { need, newer } from '../art/made.js';
import { EMOTES } from '../art/icons.js';
import { ogive } from '../art/chapel.js';
import { lying } from '../art/nursery.js';
import { DOME } from '../art/rooms.js';
import { board, curtain, half, rail } from '../art/curtain.js';

const HOT = { radio: 'The radio', table: 'What lies on the table', notes: 'The notes on the fridge', letters: 'The letter rack', slips: 'The suggestion box', board: 'The project board', boat: 'What is in the Life Boat', panel: 'The reactor panel', core: 'The reactor', console: 'The console', candles: 'The little candles', rosary: 'Our Lady, and the rosary', book: 'The Bible on its stand', calendar: 'The wall calendar', tree: 'The Christmas tree', presents: 'The presents', cards: 'The Christmas cards', box: 'The valentine box', envelopes: 'The red envelopes', basket: 'The egg basket', pumpkins: 'The pumpkins', cradles: 'The cradles', words: 'Words for the new year', leaves: 'What everybody is thankful for', lanterns: 'The paper lanterns', cake: 'The cake' };
// What looks over the side of the Life Boat, as mirror.py has it for the photographs: three of the things in it, and those that have a picture first.
const cargo = b => (b?.pieces || []).filter(p => p.is !== 'gone').sort((x, y) => !!y.cover - !!x.cover).slice(0, 3).map(p => (p.cover ? { aboard: `${p.folder}?${p.tree.slice(0, 9)}` } : {}));
// Three of those in the nursery, as mirror.py has them: the ones that somebody was with last, in the order in which they came.
const three = (all, up, seats) => [...(all || [])].sort((x, y) => (y.id === up) - (x.id === up) || !!x.rests - !!y.rests || y.updated - x.updated).slice(0, 3).sort((x, y) => x.id - y.id).map(c => lying(c, seats, c.id === up));
const fine = () => Math.min(2, devicePixelRatio || 1);          // dots of the screen for each pixel of the page
const whose = n => `${n}'${/s$/.test(n) ? '' : 's'}`;
const button = (cls, label, b, on) => { const e = document.createElement('button'); e.type = 'button'; e.className = cls; e.setAttribute('aria-label', label); e.dataset.name = label; Object.assign(e.style, { left: `${b[0]}px`, top: `${b[1]}px`, width: `${b[2]}px`, height: `${b[3]}px` }); e.onclick = on; return e; };

export class Stage {
  // `on`: { room(id), girl(id), thing(room, what), overview() }
  constructor(root, on) {
    this.root = root; this.on = on; this.canvas = root.querySelector('canvas'); this.ctx = this.canvas.getContext('2d', { alpha: false }); this.hot = root.querySelector('.hot'); this.film = root.querySelector('.film');
    this.cam = new Camera(); this.bank = new Bank(); this.scenery = new Scenery(this.bank); this.people = new People(this.bank, this.scenery); this.bubbles = new Bubbles(root.querySelector('.words'), this.people, this.cam);
    this.edge = { t: 10, r: 10, b: 96, l: 76 }; this.focus = null; this.dim = 0; this.last = 0; this.things = {}; this.who = new Map(); this.cloth = new Map(); this.film.at = null;
    this.#hands(); new ResizeObserver(() => this.#resize()).observe(root);
    // The graphics card was away for a moment (the computer slept, or its driver began again), and whatever had been drawn went with it.
    this.canvas.addEventListener('contextrestored', () => document.dispatchEvent(new Event('crayon')));
  }

  async open(S) {
    this.S = S; this.#resize(); this.scenery.build(S.seats.map(s => s.id), S.ship); this.cam.bounds = this.scenery.plan.bounds; this.#least(); this.cam.jump(this.#whole());
    for (const s of S.seats) { this.dress(`cabin:${s.id}`); await this.people.sync(s); } await this.feast(S.feasts?.dress); this.dress('garden'); this.dress('chapel'); this.dress('gallery'); this.dress('library'); this.dress('workshop'); this.dress('lifeboat'); this.dress('nursery'); this.dress('cabin:captain'); setInterval(() => { this.dress('garden'); this.dress('chapel'); }, 60000); await this.captain(); this.people.awake = true;
    this.#buttons(); requestAnimationFrame(this.#frame);
  }

  // Until everything in view has been drawn once, or for so many milliseconds.
  async drawn(most) { const t = performance.now(); do await new Promise(r => setTimeout(r, 40)); while ((!this.last || this.bank.waiting) && performance.now() - t < most); }

  // ---- what changed ---------------------------------------------------------------
  // The calendar turned a page, somebody hung something on the tree, or it got dark. `ahead` is another day that the captain wants to see.
  async feast(d) { if (!d) return; await need(d); this.scenery.keep(d); this.people.pinned = new Set(d.fish || []); await Promise.all([this.dress('garden'), this.dress('chapel')]); this.#buttons(); }
  get #night() { const h = new Date().getHours(); return (this.ahead || this.S.feasts?.dress)?.night ?? (h >= 21 || h < 6); }
  async girl(s) { this.dress(s.cabin || `cabin:${s.id}`); await this.people.sync(s); if (s.state === 'asleep' && s.room === this.S.captain.room) await this.captain(); this.#who(); }          // she went to bed: the captain steps aside
  async captain() { const c = this.S.captain; await this.people.sync({ id: 'captain', look: c.look, made: c.wears || {}, room: c.room, state: 'awake', mood: c.mood || 'calm', doing: { kind: 'idle' }, boarded: true }); this.#who(); }
  async dress(id) {
    const S = this.S, who = id.startsWith('cabin:') ? id.slice(6) : null, s = who && S.seats.find(x => x.id === who);
    if (s) { await need(s.style); this.scenery.wear(id, { style: s.style, newer: newer(s.style), pod: !s.boarded, on: s.state === 'awake' || s.state === 'resting' }); } else if (who === 'captain') { await need(S.captain.style); this.scenery.wear(id, { style: S.captain.style, newer: newer(S.captain.style), on: true }); } else if (id === 'gallery') { const works = (S.works || []).slice(0, 5).map(w => (w.wrapped ? { wrapped: true } : w.thumb ? { work: w.id, at: w.ts, text: ['text', 'program'].includes(w.kind) } : {})); await need(works); this.scenery.wear(id, { day: { works } }); this.#buttons(); } else if (id === 'library') this.scenery.wear(id, { day: { slips: S.slips ? 1 : 0 } }); else if (id === 'lifeboat') { const boat = cargo(S.boat); await need(boat); this.scenery.wear(id, { day: { boat } }); } else if (id === 'nursery') this.scenery.wear(id, { day: { cradles: three(S.nursery?.cradles, this.up ?? S.nursery?.awake, S.seats) } }); else if (id === 'workshop') this.scenery.wear(id, { day: { pulls: S.pulls?.some(p => p.to === 'captain' && p.state === 'open') ? 1 : 0 } }); else if (id === 'garden') this.scenery.wear(id, { night: this.#night }); else if (id === 'chapel') { const { season, colour, wreath, crib, kings, paschal, bare, veiled, burning = [] } = S.chapel || {}, since = Date.now() / 1000 - 86400; this.scenery.wear(id, { night: this.#night, day: { season, colour, wreath, crib, kings, paschal, bare, veiled, candles: burning.filter(c => c.ts > since).length } }); }
  }

  // One in the nursery is awake, often only for the blink of an eye. Its light stays on until somebody can have seen it.
  rouse(id) { clearTimeout(this.lids); this.up = id; this.dress('nursery'); }
  settle() { clearTimeout(this.lids); this.lids = setTimeout(() => { this.up = null; this.dress('nursery'); }, 2600); }

  // A cabin whose door is shut, with the captain outside.
  shut(id) { return this.S.captain.room !== id && this.S.doors?.[id] || null; }
  doors() { this.#buttons(); }

  // ---- looking around -----------------------------------------------------------------
  #whole() { const b = this.scenery.plan.bounds; return this.cam.fit({ x: b.x - 10, y: b.y - 10, w: b.w + 20, h: b.h + 20 }, this.#pads(.4)); }
  #pads(k = 1) { const d = this.dpr, e = this.edge; return { t: e.t * d * k, r: e.r * d, b: e.b * d * (k < 1 ? .8 : 1), l: e.l * d * k }; }
  // The bell swings for so many seconds.
  ring(seconds = 8) { this.rung = performance.now() / 1000; this.peal = seconds; }
  overview() { this.focus = null; this.#fly(this.#whole()); this.on.overview?.(); this.#buttons(); }
  visit(id) {
    const r = this.scenery.plan.by[id]; if (!r) return; this.focus = id; let b = { x: r.x - 14, y: r.y - 14, w: r.w + 28, h: r.h + 28 };
    if (r.kind === 'garden') { const f = this.people.figure('captain'), x = f?.room === 'garden' ? f.spot.x : r.w / 2; b = { x: r.x + x - 430, y: r.y - 10, w: 860, h: r.h + 26 }; } else if (r.kind === 'library') b = { x: r.x - 14, y: r.y + r.h * .42, w: r.w + 28, h: r.h * .58 + 20 };
    this.#fly(this.cam.fit(b, this.#pads())); this.#buttons();
  }
  again() { if (this.focus) this.visit(this.focus); else this.#fly(this.#whole(), 450); }
  #fly(to, ms = 950) { if (matchMedia('(prefers-reduced-motion: reduce)').matches) this.cam.jump(to); else this.cam.fly(to, performance.now(), ms); }
  #resize() {
    const d = fine(), { clientWidth: w, clientHeight: h } = this.root, W = Math.round(w * d), H = Math.round(h * d); if (!W || !H || (d === this.dpr && W === this.canvas.width && H === this.canvas.height)) return;
    // A room with girls in it needs up to 30 times the dots of the window, for each of them is many pictures, shown in turns. In a large window it is less: from a certain size on things are only stretched.
    this.dpr = d; this.canvas.width = W; this.canvas.height = H; this.cam.size(W, H); this.cam.max = 4 * d; this.bank.max = Math.max(48e6, Math.min(30 * W * H, 80e6 + 4 * W * H)); if (!this.scenery.plan) return;
    this.#least(); if (this.focus) this.cam.jump((this.visit(this.focus), this.cam.flight?.to || this.cam)); else this.cam.jump(this.#whole());
    if (this.last) this.#paint(performance.now());                                    // a canvas that changes its size is empty: without this the window would flash black
  }
  // How far away one can go: until the whole ship is seven tenths of what fits.
  #least() { this.cam.min = .01; this.cam.min = this.#whole().k * .7; }
  // One finger or mouse button drags the ship, the wheel zooms, Escape shows all of it.
  #hands() {
    let from = null, moved = false; const r = this.root, d = () => this.dpr, at = e => { const b = r.getBoundingClientRect(); return [(e.clientX - b.left) * d(), (e.clientY - b.top) * d()]; };
    r.addEventListener('pointerdown', e => { if (e.button || e.target.closest('.film')) return; from = { x: e.clientX, y: e.clientY }; moved = false; });
    addEventListener('pointermove', e => { if (!from) return; const dx = e.clientX - from.x, dy = e.clientY - from.y; if (!moved && Math.hypot(dx, dy) < 6) return; moved = true; r.classList.add('drag'); this.cam.pan(dx * d(), dy * d()); from = { x: e.clientX, y: e.clientY }; this.#loose(); });
    addEventListener('pointerup', () => { from = null; r.classList.remove('drag'); }); addEventListener('pointercancel', () => { from = null; r.classList.remove('drag'); });
    r.addEventListener('click', e => { if (moved || (e.detail > 1 && !e.target.closest('.film'))) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);          // the second of two quick clicks was meant for the paper that lay here a moment ago
    r.addEventListener('wheel', e => { if (e.target.closest('.film')) return; e.preventDefault(); this.cam.zoomAt(...at(e), Math.exp(-e.deltaY * (e.deltaMode ? .05 : .0016))); this.#loose(); }, { passive: false });
  }
  #loose() { if (this.focus && !this.#inside(this.focus)) { this.focus = null; this.on.overview?.(); this.#buttons(); } }
  #inside(id) { const r = this.scenery.plan.by[id]; return this.cam.k > this.#whole().k * 1.5 && Math.abs(this.cam.x - r.x - r.w / 2) < r.w * .9 && Math.abs(this.cam.y - r.y - r.h / 2) < r.h * .9; }

  // ---- what can be clicked ------------------------------------------------------------
  // Real buttons in the ship's own coordinates, so keyboards and screen readers get around too.
  #buttons() {
    const S = this.S, P = this.scenery.plan; if (!P) return; const seats = Object.fromEntries(S.seats.map(s => [s.id, s])), list = [];
    for (const r of P.rooms) {
      if (r.id.startsWith('pod:')) continue; const label = r.id === 'cabin:captain' ? 'Your own cabin' : r.owner ? `${whose(seats[r.owner].name)} cabin${this.shut(r.id) ? `, with the door shut${this.shut(r.id).sign ? `. On it hangs: “${this.shut(r.id).sign}”` : ''}` : ''}` : this.S.rooms[r.id]?.name.replace(/^the /, 'The ') || r.id;
      list.push(Object.assign(button('room', label, [r.x, r.y, r.w, r.h], () => this.on.room(r.id)), { ariaCurrent: this.focus === r.id ? 'location' : null }));
      if (this.focus !== r.id) continue; const info = this.scenery.spot(r.id), at = b => [r.x + b[0], r.y + b[1], b[2], b[3]];
      for (const [what, b] of Object.entries(info.hot || {})) if (what !== 'frames') list.push(button('thing', HOT[what] || what, at(b), () => this.on.thing(r.id, what)));
      (info.frames || []).forEach((f, i) => { const w = this.S.works[i]; if (w) list.push(button('thing', `"${w.title}", by ${seats[w.who]?.name || w.who}`, at([f.x - 8, f.y - 8, f.w + 16, f.h + 16]), () => this.on.thing(r.id, { work: w.id }))); });
      for (const e of (this.ahead || S.feasts?.dress)?.eggs || []) if (e.room === r.id) list.push(button('thing', 'Something painted', at([e.x - 22, e.y - 24, 44, 48]), () => this.on.thing(r.id, { egg: e })));
      const s = info.screens?.desk; if (s && r.owner !== 'captain') list.push(button('thing', `${whose(seats[r.owner].name)} screen`, at([s.x - 8, s.y - 8, s.w + 16, s.h + 16]), () => this.on.thing(r.id, 'screen'))); else if (s) list.push(button('thing', 'Your own things', at([s.x - 8, s.y - 8, s.w + 16, s.h + 16]), () => this.on.thing(r.id, 'chest')));
      if (r.kind === 'cinema') list.push(button('thing', 'The projector', at([60, 24, r.w - 120, 216]), () => this.on.thing(r.id, 'projector')));
    }
    const had = document.activeElement?.dataset?.name; this.who.clear(); this.hot.replaceChildren(...list); this.#who(); if (had) [...this.hot.children].find(e => e.dataset.name === had)?.focus({ preventScroll: true });
  }
  #who() {
    if (!this.scenery.plan) return; const all = this.people.all, away = f => this.shut(f.goal || f.room); for (const [k, e] of this.who) if (!all.has(k) || away(all.get(k))) { e.remove(); this.who.delete(k); }
    for (const [k, f] of all) { if (this.who.has(k) || away(f)) continue; const s = this.S.seats.find(x => x.id === f.id), e = button('who', s ? s.name : this.S.captain.name, [0, 0, 0, 0], () => this.on.girl(f.id)); if (f.body) e.tabIndex = -1; this.hot.append(e); this.who.set(k, e); }
  }
  #follow() {
    const { cam, dpr } = this, [x, y] = cam.screen(0, 0), k = cam.k / dpr; this.hot.style.transform = `translate(${x / dpr}px,${y / dpr}px) scale(${k})`; this.hot.style.setProperty('--k', k);
    for (const [key, e] of this.who) { const f = this.people.all.get(key), b = f && this.people.box(f); if (!b) continue; const at = `${b.x | 0},${b.y | 0},${b.w | 0},${b.h | 0}`; if (e.at === at) continue; e.at = at; Object.assign(e.style, { left: `${b.x}px`, top: `${b.y}px`, width: `${b.w}px`, height: `${b.h}px` }); }
    const r = this.scenery.plan.by.cinema, room = this.scenery.spot('cinema'), m = room.screens.main, [a, b] = cam.screen(r.x + m.x, r.y + m.y), box = { x: a / dpr, y: b / dpr, w: m.w * k, h: m.h * k, rest: cam.screen(0, r.y + room.sofa)[1] / dpr }; this.screen = box;
    if (!this.film.hidden && !cam.flying) { const s = `${box.x | 0},${box.y | 0},${box.w | 0},${box.h | 0}`; if (s !== this.film.at) { this.film.at = s; Object.assign(this.film.style, { left: `${box.x}px`, top: `${box.y}px`, width: `${box.w}px`, height: `${box.h}px` }); } } this.film.classList.toggle('flying', cam.flying);
  }

  // ---- drawing ---------------------------------------------------------------------------
  #frame = ms => {
    requestAnimationFrame(this.#frame); if (fine() !== this.dpr) this.#resize();                 // on another monitor
    const now = ms / 1000, flying = this.cam.step(ms), walking = this.people.step(now); this.bubbles.step(now);
    if (flying || walking || this.stirs || this.bank.waiting || ms - this.last >= 38) this.#paint(ms); else this.#words();
  };
  #paint(ms) { this.last = ms; this.stirs = false; this.bank.frame(this.cam.k < this.#whole().k * 1.1); this.#draw(ms / 1000); this.#follow(); this.#words(); }
  #words() { if (this.bubbles.busy) this.bubbles.place(this.dpr, this.film.hidden || this.focus !== 'cinema' ? null : this.screen, this.edge); }          // in every frame, also in those in which nothing is painted: they glide
  #draw(now) {
    const { ctx, cam, scenery: Sc, people, bank } = this, S = this.S; ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; Sc.space(ctx, cam, now, this.dpr); Sc.outside(ctx, cam, now); const close = +(cam.k >= .3 * this.dpr);
    this.near = Math.abs(close - (this.near ??= close)) < .02 ? close : this.near + (close - this.near) * .25;          // what is on their screens can be seen or not, and only comes and goes softly: with the size alone it stood half faded in a window where the whole ship rests in between
    if (Sc.lamps.length) { const [a, b] = cam.screen(0, 0); lamps(ctx, Sc.lamps, a, b, cam.k, now); }          // before the rooms: where a room hides a bulb it hides its light as well
    for (const r of Sc.plan.rooms) {
      const cloth = r.owner ? this.#closed(r.id, now) : 0; if (cloth === 1) { this.#curtain(r, 1); continue; }
      if (!Sc.room(ctx, cam, r)) continue; const info = Sc.spot(r.id), folk = people.here(r.id), [x, y] = cam.screen(r.x, r.y), w = r.w * cam.k, h = r.h * cam.k, owner = r.owner && S.seats.find(s => s.id === r.owner);
      if (info.screens?.desk) this.#monitor(r, info.screens.desk, owner, now); if (info.core) this.#core(r, info.core, now); if (info.flames) info.flames.forEach(([a, b, q, rgb], i) => glow(ctx, x + a * cam.k, y + b * cam.k, q * cam.k, rgb, .62 * waver(now, i))); if (info.lamps) lamps(ctx, info.lamps, x, y, cam.k, now); if (r.kind === 'garden') Sc.under(ctx, cam, r, now, this.dpr); Sc.eggs(ctx, cam, r);
      ctx.save(); ctx.beginPath(); ctx.rect(x, r.kind === 'garden' ? 0 : y, w, r.kind === 'garden' ? y + h + 6 : h); ctx.clip(); const line = info.frontY ?? 1e9;
      for (const f of folk) if (f.y <= line) people.draw(ctx, cam, f); if (info.front) Sc.front(ctx, cam, r, info.front, info.laid || (info.front === 'table' ? Math.min(6, S.table.length) : 0)); if (info.glows) info.glows.forEach(([a, b, q, rgb], i) => glow(ctx, x + a * cam.k, y + b * cam.k, q * cam.k, rgb, .55 * waver(now, i + 3))); for (const f of folk) if (f.y > line) people.draw(ctx, cam, f);
      if (owner && owner.boarded && !['awake', 'resting'].includes(owner.state)) { ctx.fillStyle = 'rgba(22,27,66,.46)'; ctx.fillRect(x, y, w, h); }
      ctx.restore(); if (cloth) this.#curtain(r, cloth);
    }
    Sc.ribs(ctx, cam); const q = now - (this.rung ?? -1e9); Sc.bell(ctx, cam, q < (this.peal || 0) + 8 ? .5 * Math.sin(q * 4.4) * Math.min(1, q * 2) * Math.exp(-Math.max(0, q - this.peal) * .6) : 0);
    // the room we are in stands out a little from the rest of the ship
    this.dim += ((this.focus ? 1 : 0) - this.dim) * .12; if (this.dim > .01) { const r = Sc.plan.by[this.focus || this.lit]; if (r) { this.lit = r.id; const [x, y] = cam.screen(r.x - 4, r.y - 4), w = (r.w + 8) * cam.k, h = (r.h + 8) * cam.k; ctx.fillStyle = `rgba(16,20,52,${.5 * this.dim})`; const p = new Path2D(); p.rect(0, 0, cam.W, cam.H); const shape = { chapel: ogive, garden: DOME }[r.kind]; if (shape) p.addPath(new Path2D(shape(r.w, r.h)), new DOMMatrix([cam.k, 0, 0, cam.k, x + 4 * cam.k, y + 4 * cam.k])); else p.rect(x, y, w, h); ctx.fill(p, 'evenodd'); } }
    if (S.radio?.now && now > (this.note || 0)) { this.note = now + 1.1 + Math.random(); this.notes = [...(this.notes || []).slice(-5), { t: now, room: Math.random() < .5 ? 'radio' : 'lounge', x: Math.random() }]; }
    for (const n of this.notes || []) { const t = (now - n.t) / 3.4, r = Sc.plan.by[n.room], at = r && Sc.spot(n.room).hot.radio; if (t > 1 || !at) continue; const p = bank.get('emote:music', level(cam.k) * .62, 96, 96, s => { s.move(48, 48); EMOTES.music(s); }) || bank.any('emote:music'); if (!p) continue; const [x, y] = cam.screen(r.x + at[0] + at[2] * (.2 + n.x * .6) + Math.sin(t * 9) * 5, r.y + at[1] - t * 58), z = 30 * cam.k; ctx.globalAlpha = Math.min(1, (1 - t) * 2.4) * .9; ctx.drawImage(p.img, x - z / 2, y - z / 2, z, z); ctx.globalAlpha = 1; }
    people.emotes(ctx, cam, f => !this.shut(f.room));
  }
  // How far the curtain is drawn: 0 open, 1 closed. It takes half a second. If the window slept meanwhile it is closed at once: what she shut an hour ago is not to be seen for another half a second.
  #closed(id, now) {
    const d = this.shut(id), to = d ? 1 : 0; let c = this.cloth.get(id); if (!c) this.cloth.set(id, c = { t: to, now }); if (d) c.d = d;
    if (c.t !== to) { const still = now - c.now > 1 || matchMedia('(prefers-reduced-motion: reduce)').matches; this.stirs ||= !still; c.t = still ? to : Math.max(0, Math.min(1, c.t + (to || -1) * Math.min(.1, now - c.now) / .55)); if (c.t > .9999) c.t = 1; if (c.t === 1 && !still) c.shut = now; } c.now = now; return c.t * c.t * (3 - 2 * c.t);
  }
  // While it closes the light behind it grows warm, and when it is closed the sign drops onto its nail.
  #curtain(r, t) {
    const { ctx, cam, bank } = this; if (!cam.sees(r.x - 20, r.y - 20, r.w + 40, r.h + 40)) return; const c = this.cloth.get(r.id), s = this.S.seats.find(q => q.id === r.owner), up = s && ['awake', 'resting'].includes(s.state), o = { color: s?.color || '#4a62a8', light: !!up, sign: c.d?.sign || '' }, k = level(cam.k), [x, y] = cam.screen(r.x, r.y), w = r.w * cam.k, h = r.h * cam.k;
    const any = key => bank.any(`cloth:${key}:${o.color}:${o.light}`) || bank.any(`cloth:${key}:${o.color}:${!o.light}`), get = (key, W, draw) => (bank.get(`cloth:${key}:${o.color}:${o.light}`, k, W, r.h, draw) || any(key))?.img;          // when her lamp goes out the bright one hangs there until the dark one is painted
    if (t === 1 && !any(`board:${o.sign}`)) c.shut = undefined;          // a sign that is not painted yet hangs there at once later, and does not fall after all
    const whole = t === 1 && get(`all:${o.sign}`, r.w, q => curtain(q, r.w, r.h, o)), hung = Math.min(1, (c.now - (c.shut ?? -1e9)) / .34); this.stirs ||= hung < 1;          // a curtain that moves is painted in every frame
    if (whole && hung === 1) ctx.drawImage(whole, x, y, w, h); else {
      const W = r.w / 2 + 8, left = get('left', W, q => half(q, r.w, r.h, -1, o)), right = get('right', W, q => { q.move(-(r.w - W), 0); half(q, r.w, r.h, 1, o); }), a = W * cam.k * (.1 + .9 * t), back = (t > .5 || c.d) && get('rail', r.w, q => rail(q, r.w, r.h, o));
      if (back && t > .5) { ctx.globalAlpha = t * 2 - 1; ctx.drawImage(back, x, y, w, h); ctx.globalAlpha = 1; } if (left) ctx.drawImage(left, x, y, a, h); if (right) ctx.drawImage(right, x + w - a, y, a, h);
      const sign = (t === 1 || c.d) && get(`board:${o.sign}`, r.w, q => board(q, r.w, r.h, o)); if (sign && t === 1) { const q = 1 - (1 - hung) ** 3; ctx.globalAlpha = Math.min(1, hung * 3); ctx.drawImage(sign, x, y - h * .16 * (1 - q) + h * .02 * Math.sin(Math.PI * hung), w, h); ctx.globalAlpha = 1; }
    }
    if (s && !up) { ctx.fillStyle = 'rgba(22,27,66,.4)'; ctx.fillRect(x, y, w, h); }
  }
  // What is on her screen, as much of it as one sees from across the room.
  #monitor(r, m, s, now) {
    const { ctx, cam } = this, near = this.near; if (near < .02) return; const [x, y] = cam.screen(r.x + m.x, r.y + m.y), w = m.w * cam.k, h = m.h * cam.k, up = s && ['awake', 'resting'].includes(s.state), kind = up ? s.screen?.kind : null, seed = (s?.screen?.title || '').length; if (!kind) return;
    ctx.globalAlpha = near; const dark = kind === 'term' || kind === 'file'; ctx.fillStyle = { term: '#16301f', file: '#232a4d', page: '#fffdf5', image: '#fff6e0' }[kind] || '#dff1fb'; ctx.fillRect(x, y, w, h); const c = dark ? ['#8ff0a4', '#ffe58a', '#8fd8ff'] : ['#6b7bb0', '#e2584f', '#4aa365'];
    for (let i = 0; i < 6; i++) { ctx.fillStyle = c[(i + seed) % 3]; const l = ((i * 37 + seed * 13) % 60 + 25) / 100, on = i < 5 || !dark || Math.floor(now * 2) % 2; if (on) ctx.fillRect(x + w * (.08 + (dark && i % 3 === 1 ? .08 : 0)), y + h * (.12 + i * .135), w * l * (i === 5 && dark ? .12 : .86), Math.max(1, h * .055)); }
    ctx.globalAlpha = 1;
  }
  #core(r, c, now) { const { ctx, cam, S } = this, busy = S.reactor.holder || S.seats.some(s => s.thinking && s.mind.harness === 'loop' && s.mind.endpoint !== 'openrouter'), [x, y] = cam.screen(r.x + c.x, r.y + c.y), a = c.r * cam.k * 1.35, g = ctx.createRadialGradient(x, y, a * .1, x, y, a), o = (S.reactor.open || busy ? .36 : .1) + (busy ? .22 : .06) * (1 + Math.sin(now * (busy ? 4 : 1.1))); g.addColorStop(0, `rgba(160,235,255,${o})`); g.addColorStop(1, 'rgba(160,235,255,0)'); ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = g; ctx.fillRect(x - a, y - a, a * 2, a * 2); ctx.restore(); }
}
