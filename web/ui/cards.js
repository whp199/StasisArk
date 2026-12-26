// One sheet of paper at a time. A card opened from another card can go back to it.

import { h, icon } from './kit.js';

export class Cards {
  constructor(root, ship, onchange) { Object.assign(this, { root, ship, onchange, stack: [], open: null }); }
  // `build(card)` returns what is on the paper; it may be a promise. `card.hear(fn)` listens to the ship while the card is open.
  async show(key, title, build, { wide = false, back = false } = {}) {
    const before = this.open; if (back === true && before) this.stack.push(before.again); else if (!back) this.stack = []; this.#drop(); const from = document.activeElement, here = back !== 'returning' || !from || from === document.body || this.root.contains(from);          // a card that changes by itself takes nothing out of the captain's hands
    const card = { key, build, off: [], hear: fn => card.off.push(this.ship.hear(fn)), again: () => this.show(key, title, build, { wide, back: 'returning' }), from: before?.from || from, title: t => { card.h.textContent = t; }, close: () => this.close(), at: this }; this.open = card;
    card.h = h('h2', { tabindex: -1 }, title); card.body = h('div.body'); card.el = h(`section.card.paper${wide ? '.wide' : ''}`, { role: 'dialog', 'aria-label': title }, h('header', null, this.stack.length ? h('button.tool', { type: 'button', title: 'Back', 'aria-label': 'Back', onclick: () => this.back() }, icon('back', 24)) : null, card.h, h('button.tool.close', { type: 'button', title: 'Put it away', 'aria-label': 'Put it away', onclick: () => this.close() }, icon('close', 22))), card.body);
    this.root.replaceChildren(card.el); this.onchange(card, wide); if (here) card.h.focus({ preventScroll: true });
    const slow = setTimeout(() => { if (this.open === card && !card.body.childElementCount) card.body.replaceChildren(h('p.quiet', { role: 'status' }, 'One moment…')); }, 450);
    await this.#look(card, () => false); clearTimeout(slow); return card;
  }
  // Look again, because something has changed. True when it lies there.
  async refresh(build) {
    const c = this.open, look = () => { c.next = null; return this.#look(c, e => e.away); };
    if (c?.build === build) return c.looking || c.next ? c.next ??= c.looking.then(look) : look();
  }
  // One look at a time. The next one begins when this one lies on the paper, and whoever asks meanwhile gets that next one: so nothing old ever comes over something new, and a build may reach for what lies there (a note somebody has begun, the heading) without asking whose turn it is. `card.looks` counts them.
  // A build that returns nothing leaves the paper as it is, and so does a ship that does not answer. An answer that comes when another card lies here is not for that one. What had the focus keeps it, if `build` laid it down again, or something with the same `data-key`: a list may have grown above it.
  async #look(card, silent) {
    if (this.open !== card) return; let done, kids; card.looking = new Promise(r => { done = r; }); card.looks = (card.looks || 0) + 1;
    try {
      const reach = () => [card.body, ...card.body.querySelectorAll('pre.work, .beside')], at = reach().map(e => e.scrollTop), all = () => [...card.body.querySelectorAll('button, input, select, textarea, summary')], on = document.activeElement, i = all().indexOf(on);
      try { kids = await card.build(card); } catch (e) { if (silent(e)) return; kids = h('p.sorry', null, e.message); }
      if (this.open !== card || !kids) return; card.body.replaceChildren(...[kids].flat(4).filter(Boolean)); reach().forEach((e, n) => { e.scrollTop = at[n] || 0; });
      if (i >= 0) [on, on.dataset.key && card.body.querySelector(`[data-key="${CSS.escape(on.dataset.key)}"]`), all()[i], card.h].find(e => e?.checkVisibility())?.focus({ preventScroll: true }); return true;
    } finally { card.looking = null; done(); }
  }
  back() { const f = this.stack.pop(); if (f) f(); else this.close(); }
  #drop() { if (!this.open) return; this.open.off.forEach(f => f()); this.open.leave?.(); this.open = null; }
  close() { const f = this.open?.from; this.#drop(); this.stack = []; this.root.replaceChildren(); this.onchange(null, false); if (f?.isConnected) f.focus({ preventScroll: true }); }
}
