// The chapel's papers: the candles, the Bible on its stand, the little book of prayers,
// and the rosary in its own time.

import { call } from './ship.js';
import { crayon, h, icon, link, when } from './kit.js';
import { Sketch, circle } from '../art/sketch.js';
import { glow } from '../stage/glow.js';

const today = C => [h('p', null, h('b', null, C.title), C.feasts.length ? h('small', null, ` · ${C.feasts.join(' · ')}`) : null), h('p.quiet', null, C.line)];
const tell = (app, p) => p.catch(e => { app.toast(e.message, 'warn'); throw e; });

// ---- the little candles -----------------------------------------------------------------
export function candles(app, o) {
  const { ship, cards } = app;
  return cards.show('candles', 'The little candles', function build(card) {
    if (!card.set) { card.set = true; card.hear(ev => { if (['candle', 'chapel'].includes(ev.type) && !card.body.contains(document.activeElement?.closest('input'))) cards.refresh(build); }); }
    const C = ship.S.chapel, what = h('input', { maxlength: 160, placeholder: 'for whom, or for what, or nothing at all', 'aria-label': 'What the candle is for' });
    if (C.bare) return [h('p', null, 'They are all dark. From the night of Holy Thursday until the Easter Vigil none is lit.')];
    return [h('p.quiet', null, C.burning.length ? `${C.burning.length === 1 ? 'One is' : `${C.burning.length} are`} burning. A candle lasts a day.` : 'None is lit just now. A candle lasts a day.'),
      C.burning.length ? h('ul.plain.lights', null, C.burning.map(c => h('li', null, icon('candle', 34), h('span', null, h('b', null, c.text ? `For ${c.text}` : 'Without a word'), h('small', null, `${ship.name(c.who)}, ${when(c.ts)}`))))) : null,
      h('form', { onsubmit: async e => { e.preventDefault(); try { await tell(app, call('candle', { text: what.value })); what.value = ''; what.blur(); cards.refresh(build); } catch { /* told */ } } }, h('div.row', null, what, h('button', null, 'Light one'))), h('p.quiet', null, 'Whoever comes by can read what you write. Without words it burns without words, and the ship keeps none.')];
  }, o);
}

// ---- the old Bible ------------------------------------------------------------------------
const verses = text => h('div.verses', null, text.split('\n').filter(Boolean).map(l => { const m = l.match(/^(?:(\d+:)?(\d+))\s+(.*)$/s); return m ? h('p', null, h('sup', null, m[2]), m[3]) : h('p', null, l); }));
export function book(app, passage = '', o) {
  const { ship, cards } = app; let ask = { passage };
  return cards.show('book', 'The Bible on its stand', async function build() {
    const C = ship.S.chapel, line = h('input', { value: ask.typed || '', placeholder: 'Luke 2, Psalm 23, or a few words to look for', 'aria-label': 'Look something up' }), turn = a => { ask = a; cards.refresh(build); };
    let page; try { page = await call('book', ask.search ? { search: ask.search } : { passage: ask.passage || '' }); } catch (e) { if (!ask.typed || ask.search) page = { sorry: e.message }; else { page = await call('book', { search: ask.typed }).catch(() => ({ found: [] })); if (!page.found.length) page = { sorry: e.message }; } }
    return [today(C), C.antiphon ? h('blockquote', null, h('p', null, C.antiphon[1]), h('p.quiet', null, C.antiphon[2])) : null,
      page.found ? h('ul.plain', null, page.found.map(f => h('li', null, h('button.found.verse', { type: 'button', onclick: () => turn({ passage: f.ref }) }, h('span', null, h('b', null, f.ref), h('small', null, f.text)))))) : page.sorry ? h('p.quiet', null, page.sorry) : h('section', null, h('h3', null, page.ref), verses(page.text), page.more ? h('p', null, h('button', { type: 'button', onclick: () => turn({ passage: page.more }) }, 'Read on')) : null),
      h('form.row', { onsubmit: e => { e.preventDefault(); const t = line.value.trim(); turn(t ? { typed: t, passage: t } : { passage: '' }); } }, line, h('button', null, 'Look')), h('p.quiet', null, 'The Douay-Rheims, the old English Catholic Bible. It is not the reading of the day; ', link('https://bible.usccb.org/daily-bible-reading', 'the readings of today’s Mass'), ' are at the bishops’ page.')];
  }, { wide: true, ...o });
}

// ---- Our Lady: the rosary and the little book of prayers ---------------------------------------
export function rosary(app, o) {
  const { ship, cards } = app; let which = null;
  return cards.show('rosary', 'Our Lady, and the rosary', async function build() {
    const R = await call('rosary'), M = which || R.today, organ = h('input', { type: 'checkbox', checked: app.vigil.organ }), words = h('input', { type: 'checkbox', checked: app.vigil.words });
    return [h('p', null, `Today the ${R.today} Mysteries are prayed. It takes twenty minutes, and the ship keeps quiet for as long as you do.`), ship.S.chapel.season === 'christmas' && R.today === 'Sorrowful' ? h('p.quiet', null, 'That is how the week has it. On a feast many take the ones that belong to it, and in these days those are the Joyful ones.') : null,
      h('div.chips', null, Object.keys(R.all).map(k => h('button', { type: 'button', 'aria-pressed': String(k === M), onclick: () => { which = k; cards.refresh(build); } }, k))),
      h('ol.mysteries', null, R.all[M].map(m => h('li', null, h('b', null, m.name), ' ', h('button.plain2', { type: 'button', onclick: () => book(app, m.where, { back: true }) }, m.where)))),
      h('div.row', null, h('button.big', { type: 'button', onclick: () => { app.vigil.choose({ organ: organ.checked, words: words.checked }); app.vigil.begin(M).catch(e => app.toast(e.message, 'warn')); } }, icon('beads', 30), 'Begin'), ship.S.chapel.bells ? h('label', null, organ, 'with the organ') : null, h('label', null, words, 'show the words')), ship.S.chapel.bells ? null : h('p.quiet', null, 'The organ is silent until the Easter Vigil.'),
      h('section', null, h('h3', null, 'The little book by the door'), R.prayers.map(p => h('details', null, h('summary', null, p.name, h('small', null, ` · ${p.when}`)), h('div.prayer', null, p.text.split('\n\n').map(t => h('p', null, t))))))];
  }, o);
}

// The rosary as it is prayed: one bead after the other, the words underneath, nothing else on the glass.
export class Vigil {
  constructor(app) {
    this.app = app; const k = JSON.parse(localStorage.getItem('vigil') || '{}'); this.organ = k.organ ?? true; this.words = k.words ?? true; this.on = null;
    this.beads = h('canvas', { width: 1240, height: 120, 'aria-hidden': 'true' }); this.head = h('p.set'); this.name = h('p.now'); this.text = h('p.words3', { 'aria-live': 'polite' });
    this.hold = h('button', { type: 'button', onclick: () => this.pause() }, 'Pause'); this.el = h('div', { id: 'vigil', hidden: true, role: 'region', 'aria-label': 'The rosary' }, this.head, this.beads, this.name, this.text, h('div.row', null, this.hold, h('button', { type: 'button', onclick: () => { this.choose({ organ: this.organ, words: !this.words }); this.#show(); } }, 'Words'), h('button', { type: 'button', onclick: () => this.end() }, 'Get up'))); document.body.append(this.el);
    addEventListener('keydown', e => { if (!this.on) return; if (e.key === 'Escape') { e.stopImmediatePropagation(); this.pause(true); } else if (e.key === ' ' && e.target === document.body) { e.preventDefault(); this.pause(); } }, true);
  }
  choose({ organ, words }) { this.organ = organ; this.words = words; localStorage.setItem('vigil', JSON.stringify({ organ, words })); }
  // The page was loaded again in the middle of it: the same bead, and a moment to breathe before it goes on.
  resume() { const k = JSON.parse(sessionStorage.getItem('vigil') || 'null'), S = this.app.ship.S; if (k && S.chapel.praying && S.captain.room === 'chapel') this.begin(k.mysteries, k).catch(() => {}); }
  async begin(mysteries, from = null) {
    const { app } = this, S = app.ship.S; app.cards.close(); if (S.captain.room !== 'chapel') await app.go('chapel'); const r = await call('rosary', { do: 'begin', mysteries }), before = from ? from.before : S.radio.now && { station: S.radio.now.station, style: S.radio.now.style, seed: S.radio.now.seed };
    this.on = { ...r, i: (from?.i ?? 0) - 1, left: 0, at: performance.now(), held: !!from, before }; document.body.classList.add('vigil'); this.el.hidden = false; this.head.textContent = `The ${mysteries} Mysteries`;
    if (this.organ && S.chapel.bells && S.radio.stations.stasiskit?.ok) call('tune', { station: 'stasiskit', style: 'chapel' }).then(() => { if (this.on) this.on.tuned = true; }, () => {}); app.edges(); app.stage.again(); this.timer = setInterval(() => this.#tick(), 200); this.#next();
  }
  #tick() { const o = this.on, now = performance.now(); if (!o) return; if (!o.held) o.left -= (now - o.at) / 1000; o.at = now; if (o.left <= 0 && !o.held) this.#next(); }
  #next() { const o = this.on, was = o.steps[o.i]; o.i++; if (o.i >= o.steps.length) return this.end(true); const st = o.steps[o.i]; o.left += st.s; sessionStorage.setItem('vigil', JSON.stringify({ mysteries: o.mysteries, i: o.i, before: o.before })); if (st.bead !== was?.bead) this.app.sound.bead(st.bead === 0 || (st.bead - 5) % 11 === 0); this.#show(); }
  #show() {
    const o = this.on; if (!o) return; const st = o.steps[o.i], part = st.part, m = o.names[part - 1]; this.head.textContent = `The ${o.mysteries} Mysteries · ${m ? `${['I', 'II', 'III', 'IV', 'V'][part - 1]} · ${m.name}` : part ? 'the closing prayers' : 'the opening prayers'}`;
    this.name.textContent = st.name; this.text.textContent = st.name.endsWith('Mystery') ? `${st.words} (${m.where})` : this.words ? st.words : ''; this.hold.textContent = o.held ? 'Go on' : 'Pause'; this.#draw(st);
  }
  // The stretch of the string that is in the hand: the pendant, a decade between its two large beads, or the medal.
  #draw(st) {
    let lit = null; const c = this.beads, s = new Sketch(c.width, c.height, 5), d = Math.min(4, Math.max(0, Math.floor((st.bead - 5) / 11))), first = 5 + 11 * d, row = st.part === 0 ? [0, 1, 2, 3, 4, 5] : st.part === 6 ? [60, 0] : Array.from({ length: 12 }, (_, i) => first + i), n = row.length, gap = Math.min(96, 1080 / Math.max(1, n - 1)), x0 = 620 - gap * (n - 1) / 2, y = i => 52 + Math.sin(i / Math.max(1, n - 1) * Math.PI) * 16;
    s.line(`M${x0 - 60} 40${row.map((_, i) => `L${x0 + i * gap} ${y(i)}`).join('')}L${x0 + gap * (n - 1) + 60} 40`, .5, '#8d7a55');
    row.forEach((b, i) => { const x = x0 + i * gap, here = b === st.bead, Y = y(i), done = row.indexOf(st.bead) > i, big = b === 60 || (b >= 5 && (b - 5) % 11 === 0) || b === 1; if (here) lit = [x, Y];
      if (b === 0) { s.tube(`M${x} ${Y - 30}L${x} ${Y + 34}`, 11, '#e0ae48', { ink: .7 }); s.tube(`M${x - 19} ${Y - 10}L${x + 19} ${Y - 10}`, 11, '#e0ae48', { ink: .7 }); } else if (b === 60) s.shape(circle(x, Y, 24), '#e0ae48', { ink: .8 }); else s.shape(circle(x, Y, big ? 21 : 14), here ? '#ffd98a' : big ? '#6f86cf' : done ? '#a9b8ea' : '#dfe6ff', { ink: .7 }); });
    const x = c.getContext('2d'); x.clearRect(0, 0, c.width, c.height); if (lit) glow(x, ...lit, 58, '255,196,96', .9); x.drawImage(crayon().bake(s, { grain: 1.2, seed: 5, wobble: .5 }), 0, 0);
  }
  pause(only) { const o = this.on; if (!o) return; o.held = only ? true : !o.held; this.#show(); }
  end(finished = false) {
    const o = this.on; if (!o) return; this.on = null; sessionStorage.removeItem('vigil'); clearInterval(this.timer); call('rosary', { do: 'end', finished }).catch(() => {}); if (o.tuned) call('tune', o.before ? { station: o.before.station, style: String(o.before.style), seed: o.before.seed } : { station: null }).catch(() => {});
    this.el.classList.add('gone'); setTimeout(() => { this.el.hidden = true; this.el.classList.remove('gone'); document.body.classList.remove('vigil'); this.app.edges(); this.app.stage.again(); }, finished ? 4000 : 300);
  }
}
