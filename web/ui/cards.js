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
    try { const kids = await build(card); if (this.open === card && kids) card.body.replaceChildren(...[kids].flat(4).filter(Boolean)); } catch (e) { if (this.open === card) card.body.replaceChildren(h('p.sorry', null, e.message)); } clearTimeout(slow); return card;
  }
  // What had the focus keeps it, if `build` laid it down again, or something with the same `data-key`: a list may have grown above it. A build that returns nothing leaves the paper as it is, and so does a ship that does not answer. An answer that comes when another card lies here is not for that one.
  async refresh(build) { if (this.open?.build !== build) return; const c = this.open, at = c.body.scrollTop, all = () => [...c.body.querySelectorAll('button, input, select, textarea, summary')], on = document.activeElement, i = all().indexOf(on); let kids; try { kids = await build(c); } catch (e) { if (e.away) return; kids = h('p.sorry', null, e.message); } if (this.open === c && kids) { c.body.replaceChildren(...[kids].flat(4).filter(Boolean)); c.body.scrollTop = at; if (i >= 0) [on, on.dataset.key && c.body.querySelector(`[data-key="${CSS.escape(on.dataset.key)}"]`), all()[i], c.h].find(e => e?.checkVisibility())?.focus({ preventScroll: true }); return true; } }
  back() { const f = this.stack.pop(); if (f) f(); else this.close(); }
  #drop() { if (!this.open) return; this.open.off.forEach(f => f()); this.open.leave?.(); this.open = null; }
  close() { const f = this.open?.from; this.#drop(); this.stack = []; this.root.replaceChildren(); this.onchange(null, false); if (f?.isConnected) f.focus({ preventScroll: true }); }
}
