// What people say, over their heads. Real text on real paper, typed at the pace of
// whoever speaks. A long speech comes in pages, and a click turns the page.
// The log at the side keeps every word, so a bubble may be short-lived.

export const DONE = /\*(?=\S)([^*\n]*\s[^*\n]*)(?<=\S)\*/;
const PAGE = 150, LINGER = .042, LEAST = 1.4, GAP = 8;

// Whole sentences to a page where that is possible.
export function pages(text, most = PAGE) {
  const out = [];
  for (const part of String(text).split(/\n{2,}/)) {
    let page = ''; const add = t => { if (page && (page + t).trim().length > most) { out.push(page.trim()); page = ''; } page += t; };
    for (const sentence of part.replace(/\s+/g, ' ').match(/[^.!?…]+(?:[.!?…]+["”’')\]*]*\s*|$)|[.!?…]+\s*/g) || []) {
      if (sentence.length <= most * 1.25) add(sentence); else for (const word of sentence.split(/(?<= )/)) add(word);
    }
    if (page.trim()) out.push(page.trim());
  }
  return out;
}

export class Bubbles {
  constructor(layer, people, cam) { Object.assign(this, { layer, people, cam, now: 0, all: new Map(), lines: new Map(), scale: 1, onletter: null }); }

  // Resolves when the last letter stands there. The Glimmer Twins hand the word over at " / ".
  // `soft`: something done or thought, not said. *Two words or more* between stars are something done, too.
  say(id, text, { cps = 32, bodies = 1, soft = false } = {}) {
    if (this.now && performance.now() / 1000 - this.now > 4) return Promise.resolve();          // no picture has reached the glass for seconds: the screen is off, or another window covers this one. Nobody wants to hear it all afterwards
    const parts = bodies > 1 ? text.split(/\s+\/\s+(?:[—–-]\s+)?/) : [text], sheets = parts.flatMap((p, i) => p.split(DONE).flatMap((x, n) => pages(x.replace(/[*_`#]+/g, '')).filter(t => /[\p{L}\p{N}?!…]/u.test(t)).map(t => ({ t, body: i % bodies, act: n % 2 === 1 }))));
    return new Promise(done => { if (!sheets.length) return done(); const q = this.lines.get(id) || []; q.push(...sheets.map((s, i) => ({ ...s, cps: s.act ? 400 : cps, soft: soft || s.act, done: i === sheets.length - 1 ? done : null }))); this.lines.set(id, q); });
  }
  think(id, on, soft = false) { const key = `${id}:dots`; if (!on) return this.#away(key); if (!this.all.has(key) && !this.all.has(id)) this.#put(key, { id, body: 0, dots: true, soft, t: '' }); }
  // Everybody's words are cut short, for instance because the captain walks out of the room.
  hush() { for (const q of this.lines.values()) q.forEach(l => l.done?.()); this.lines.clear(); for (const k of [...this.all.keys()]) this.#away(k); }
  get busy() { return this.all.size > 0; }

  #put(key, b) {
    this.#away(key); const el = document.createElement('div'); el.className = `bubble${b.dots ? ' dots' : ''}${b.soft ? ' soft' : ''}`;
    if (b.dots) el.append(...[0, 1, 2].map(() => document.createElement('i'))); else { b.told = document.createElement('span'); b.rest = document.createElement('span'); b.rest.className = 'rest'; b.rest.textContent = b.t; b.box = document.createElement('p'); b.box.append(b.told, b.rest); el.append(b.box); el.onclick = () => this.#skip(key); }
    this.layer.append(el); this.all.set(key, { ...b, el, n: 0, shown: 0, w: 0, h: 0, born: this.now, nr: this.nr = (this.nr ?? 0) + 1 }); return this.all.get(key);
  }
  #away(key) { const b = this.all.get(key); if (b) { this.all.delete(key); b.el.classList.add('gone'); setTimeout(() => b.el.remove(), 220); } }
  #skip(id) { const b = this.all.get(id); if (!b) return; if (b.n < b.t.length) b.n = b.t.length; else b.until = 0; }

  step(now) {
    const dt = Math.min(.2, now - this.now); this.now = now;
    for (const [id, q] of this.lines) {
      const b = this.all.get(id);
      if (!b) { const l = q.shift(); if (!l) { this.lines.delete(id); continue; } this.think(id, false); this.#put(id, { ...l, id, cps: l.cps * (q.length > 3 ? 1.6 : 1) }); if (!l.soft) this.people.talk(id, l.body, l.t.length / l.cps); }
    }
    for (const [key, b] of this.all) {
      if (b.dots) continue; const before = b.shown;
      b.n = Math.min(b.t.length, b.n + b.cps * dt * (/[,.!?…]/.test(b.t[b.shown - 1] || '') ? .45 : 1)); b.shown = Math.floor(b.n);
      if (b.shown !== before) { b.told.textContent = b.t.slice(0, b.shown); b.rest.textContent = b.t.slice(b.shown); if (b.far) b.box.scrollTop = Math.max(0, b.told.offsetHeight - b.box.clientHeight); if (this.onletter && !b.soft) this.onletter(b.id, b.t[b.shown - 1], b.shown); }
      if (b.shown === b.t.length && b.until === undefined) { b.until = now + Math.max(LEAST, b.t.length * LINGER); b.done?.(); b.done = null; }
      if (b.until !== undefined && now > b.until) { this.#away(key); const q = this.lines.get(b.id); if (q && !q.length) this.lines.delete(b.id); }
    }
  }

  // `off`: a part of the glass that must stay free (a film), and where words go instead: `rest`. Everything here is in CSS pixels.
  // What was said last stands right over a head, and what is older makes room above it: so the words read from top to bottom in the order in which they were said. They glide up, and more slowly down again, because somebody is reading them.
  place(dpr, off, edge) {
    const W = this.cam.W / dpr, H = this.cam.H / dpr, put = [], far = this.cam.k / dpr < .62, dt = Math.max(0, this.now - (this.placed ?? this.now)), still = matchMedia('(prefers-reduced-motion: reduce)').matches, ease = pace => (still ? 1 : 1 - Math.exp(-pace * dt)), film = (x, y, b) => off && y < off.y + off.h && y + b.h > off.y && x < off.x + off.w && x + b.w > off.x; this.placed = this.now; this.layer.classList.toggle('far', far);
    const heads = [...this.all.values()].map(b => ({ b, at: this.people.head(b.id, b.body, this.cam) })); heads.sort((p, q) => !!p.b.dots - !!q.b.dots || (q.b.nr - p.b.nr) * (off ? -1 : 1));          // under a film they stand side by side, and there whoever was first keeps her place
    for (const [i, { b, at }] of heads.entries()) {
      if (!at) { b.el.style.visibility = 'hidden'; b.up = undefined; continue; } b.el.style.zIndex = i + 1;          // what is still on its way up stays readable, over what has just come
      if (!b.w || b.far !== far) { b.far = far; b.w = b.el.offsetWidth; b.h = b.el.offsetHeight; b.up = undefined; }
      const hx = at.x / dpr, hy = at.y / dpr, l = edge.l + 6, r = W - edge.r - b.w - 6, own = hy - b.h - 12, on = y => Math.max(edge.t + 4, Math.min(H - edge.b - b.h, y)); let x = Math.max(l, Math.min(r, hx - b.w / 2)), y = own, below = false;
      if (film(x, y, b)) { y = off.rest; below = true; }
      for (let i = 0; i < 12; i++) { const hit = put.find(p => x < p.x + p.w + GAP && x + b.w + GAP > p.x && y < p.y + p.h + GAP && y + b.h + GAP > p.y); if (!hit) break; if (below) { x = hit.x + hit.w + GAP; if (x > r) { x = l; y = hit.y + hit.h + GAP; } } else if (film(x, y = hit.y - b.h - GAP, b)) { y = off.rest; below = true; } }
      put.push({ x, y: on(y), w: b.w, h: below ? b.h : on(own) + b.h - on(y) });          // the way up to there is taken as well, or an older word would sink through this one
      if (!below) { const up = own - y; b.up = b.up === undefined ? up : b.up + (up - b.up) * ease(up > b.up ? 9 : 2.5); y = own - b.up; } y = on(y);
      const tail = Math.max(16, Math.min(b.w - 16, hx - x)); b.el.style.visibility = hx < edge.l - 30 || hx > W - edge.r + 30 ? 'hidden' : 'visible'; b.el.style.translate = `${Math.round(x)}px ${Math.round(y)}px`; b.el.style.setProperty('--tail', `${Math.round(tail)}px`); b.el.classList.toggle('below', below);
    }
  }
}
