// The talk of the room: a log at the side and the bar where the captain writes.

import { call } from './ship.js';
import { FILM } from './film.js';
import { clock, emote, flow, h, icon, listed, portrait, rich, voices } from './kit.js';

const EMOTES = { heart: 'love it', laugh: 'laugh', wow: 'wow', huh: 'huh?', sparkle: 'pretty', sob: 'oh no', nod: 'yes' }, ONLY_LINK = /^(.*?)(https?:\/\/\S+)(?:\s+(.*))?$/s, KEEP = 160;

// One line after another, the way a play is printed: who, when, what.
export class Lines {
  // `host`: { openItem(id), girl(id) }. `room`: null, and the lines say where they were spoken.
  constructor(ship, host, list, room = null) { Object.assign(this, { ship, host, list, room }); this.again(); }
  again() { this.list.replaceChildren(); this.last = this.where = null; }
  // `done`: a promise that resolves when she has finished saying it. Until then there is only the sign that she is talking.
  add(ev, done) {
    const { ship } = this, d = ev.data, s = ship.seat(ev.who), c = s?.color || (ev.who === 'captain' ? '#2b3c70' : '#6b6577'), name = ship.name(ev.who); let kids;
    if (ev.type === 'ship') { this.last = null; this.list.append(h('li.aside', null, d.text)); return; }
    if (!this.room && this.where !== ev.room) { this.where = ev.room; this.last = null; this.list.append(h('li.where', null, ship.place(ev.room))); }
    if (ev.type === 'act') { this.last = null; this.list.append(h('li.aside', { style: { '--c': c } }, h('b', null, name), flow(`${name} ${d.text}`).slice(name.length))); return; }
    if (ev.type === 'share') kids = [d.comment ? rich(d.comment) : null, h('button.share', { type: 'button', onclick: () => this.host.openItem(d.id) }, d.image && !d.veiled ? h('img', { src: `/pic/${d.id}`, alt: '', loading: 'lazy' }) : icon(d.kind === 'video' ? 'film' : 'board', 30), h('span', null, h('b', null, d.title || 'something'), h('small', null, [d.by, d.source].filter(Boolean).join(' · '))))]; else kids = [d.through ? h('small', null, d.through === 'door' ? 'through the door' : 'from another room') : null, ...(s?.bodies > 1 ? voices(d.text).flatMap(t => rich(t)) : rich(d.text))];
    const part = h('div.part', null, kids); if (done) { part.classList.add('talking'); done.then(() => { part.classList.remove('talking'); this.said?.(); }); }
    const same = this.last && this.last.who === ev.who && this.last.room === ev.room && ev.ts - this.last.ts < 240;
    if (same) this.last.body.append(part); else { const body = h('div.words2', null, part); this.list.append(h('li.line', { style: { '--c': c } }, h('button.who2', { type: 'button', 'aria-label': `About ${name}`, onclick: () => this.host.girl(ev.who) }, portrait(s || { id: 'captain', look: ship.S.captain.look, made: ship.S.captain.wears || {}, mood: 'calm' }, 38)), h('div', null, h('b.name', null, name), h('time', null, clock(ev.ts)), body))); this.last = { who: ev.who, room: ev.room, body }; }
    this.last.ts = ev.ts;
  }
}

export class Talk {
  // `host`: { toast(text), openItem(id), girl(id), projector(url) }
  constructor(ship, host) {
    this.ship = ship; this.host = host; this.room = null; this.typed = 0;
    this.list = h('ol.lines', { 'aria-live': 'polite', 'aria-relevant': 'additions' }); this.follow = true; this.at = 0;
    this.list.addEventListener('scroll', () => { const l = this.list, up = l.scrollTop < this.at - 3; this.at = l.scrollTop; if (l.scrollHeight - l.scrollTop - l.clientHeight < 40) this.follow = true; else if (up) this.follow = false; }, { passive: true });       // only the captain scrolls upwards, so only the captain stops it
    new ResizeObserver(() => { if (this.follow) this.list.scrollTop = this.list.scrollHeight; }).observe(this.list);          // a lower window, or more names above, takes room away at the bottom
    this.lines = new Lines(ship, host, this.list); this.lines.said = () => this.down();
    this.head = h('h2'); this.with = h('p.with');
    this.tab = h('button.unfold.paper', { type: 'button', title: 'Unfold the talk', 'aria-label': 'Unfold the talk', onclick: () => host.fold(false) }, icon('back', 26));          // what is left of it when it is folded away
    this.log = h('aside.log.paper', { 'aria-label': 'What was said' }, h('header', null, h('div', null, this.head, this.with), h('button.fold', { type: 'button', title: 'Fold the talk away', 'aria-label': 'Fold the talk away', onclick: () => host.fold(true) }, icon('back', 26))), this.list);
    this.text = h('textarea', { rows: 1, 'aria-label': 'Say something', autocomplete: 'off', oninput: () => this.#typing(), onkeydown: e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); this.send(); } }, onpaste: e => { const f = [...e.clipboardData.files].find(f => f.type.startsWith('image/')); if (f) { e.preventDefault(); this.picture(f); } } });
    this.file = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp,image/gif', hidden: true, onchange: () => { if (this.file.files[0]) this.picture(this.file.files[0]); this.file.value = ''; } });
    this.faces = h('div.emotes.paper', { hidden: true, role: 'group', 'aria-label': 'Answer with a gesture' }, Object.entries(EMOTES).map(([k, label]) => h('button', { type: 'button', title: label, 'aria-label': label, onclick: () => { this.faces.hidden = true; this.react(k); } }, emote(k, 34))));
    this.bar = h('form.say.paper', { onsubmit: e => { e.preventDefault(); this.send(); } }, h('button.tool', { type: 'button', title: 'Show a picture', 'aria-label': 'Show a picture', onclick: () => this.file.click() }, icon('clip', 26)), h('button.tool', { type: 'button', title: 'Answer with a gesture', 'aria-label': 'Answer with a gesture', onclick: () => { this.faces.hidden = !this.faces.hidden; } }, emote('heart', 24)), this.text, h('button.send', { title: 'Say it', 'aria-label': 'Say it' }, icon('send', 30)), this.faces, this.file);
  }

  // ---- writing ---------------------------------------------------------------------
  #typing() { const t = this.text; t.style.height = 'auto'; t.style.height = `${Math.min(150, t.scrollHeight)}px`; if (t.value.trim() && Date.now() - this.typed > 2200) { this.typed = Date.now(); call('typing').catch(() => {}); } }
  async send() {
    const text = this.text.value.trim(); if (!text) return; this.text.value = ''; this.text.style.height = 'auto'; const m = text.match(ONLY_LINK), act = text.match(/^\*([^*]+)\*$/) || text.match(/^\/me\s+(.+)/s);
    const back = (e, label, fn) => { this.text.value = [text, this.text.value].filter(Boolean).join('\n'); this.#typing(); this.host.toast(e.message, 'warn', label, () => { if (this.text.value === text) { this.text.value = ''; this.#typing(); } fn(); }); };          // what did not get out lies in the field again, before anything written since
    try {
      if (act) await call('act', { text: act[1] });
      else if (m && text.length - m[2].length < 300) await this.link(m[2], [m[1].trim(), m[3]].filter(Boolean).join(' '), back);
      else await call('say', { text });
    } catch (e) { back(e); }
  }
  // On the table with it, for everybody in the room. In the cinema a film goes on the screen instead, whatever is on there; one that cannot may still lie on the table.
  link(url, words = '', sorry = (e, ...more) => this.host.toast(e.message, 'warn', ...more)) {
    const share = () => call('share', { url, comment: words }).then(() => true, e => sorry(e)); if (this.ship.S.captain.room !== 'cinema') return share();
    if (!FILM.test(url)) return share().then(lies => { if (!lies || this.hinted) return; this.hinted = true; this.host.toast('That lies on the table now, for everybody. The screen shows YouTube, the Internet Archive and video files.'); });          // once is enough
    return this.host.projector(url, words).catch(e => sorry(e, 'Show it as a link', share));
  }
  async picture(file) {
    // Drawn anew, so that where and when a photo was taken stays with the captain, and so does the name of the file.
    let data; try {
      const p = await createImageBitmap(file, { imageOrientation: 'from-image' }), k = Math.min(1, 1280 / Math.max(p.width, p.height)), c = document.createElement('canvas'), x = c.getContext('2d'); c.width = Math.max(1, Math.round(p.width * k)); c.height = Math.max(1, Math.round(p.height * k)); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(p, 0, 0, c.width, c.height);
      data = c.toDataURL('image/png'); if (file.type === 'image/jpeg' || data.length > 1.6e6) data = c.toDataURL('image/jpeg', .88);
    } catch { this.host.toast('That is not a picture this page can open.', 'warn'); return; }
    try { await call('picture', { data, comment: this.text.value.trim() }); this.text.value = ''; } catch (e) { this.host.toast(e.message, 'warn'); }
  }
  react(kind) { const l = [...this.ship.S.talk].reverse().find(e => e.room === this.ship.S.captain.room && e.who !== 'captain'); call('react', { kind, to: l?.id, at: l?.who }).catch(e => this.host.toast(e.message, 'warn')); }

  // ---- reading -----------------------------------------------------------------------
  // Null: from everywhere, while the captain looks at the whole ship.
  show(room) { this.list.ariaLive = 'off'; clearTimeout(this.hush); this.hush = setTimeout(() => { this.list.ariaLive = 'polite'; }, 1500); this.room = this.lines.room = room; this.lines.again(); for (const e of this.ship.S.talk.filter(e => e.type !== 'react' && (!room || e.room === room)).slice(-60)) this.lines.add(e); this.list.dataset.empty = room ? 'It is quiet in here just now.' : 'It is quiet all over the ship just now.'; this.about(); this.list.scrollTop = this.at = this.list.scrollHeight; this.follow = true; }
  about() {
    const { S } = this.ship, room = S.captain.room, folk = this.ship.here(this.room || room), up = folk.filter(s => ['awake', 'resting'].includes(s.state)), down = folk.length - up.length, name = this.ship.place(this.room || room); this.head.textContent = this.room ? name[0].toUpperCase() + name.slice(1) : 'All over the ship';
    this.with.textContent = this.room ? (up.length ? flow(`${listed(up.map(s => s.name))} ${up.length === 1 && up[0].bodies < 2 ? 'is' : 'are'} here.`) : down ? 'Shh. Somebody is asleep in here.' : 'Nobody is here just now.') + (room === this.room && S.doors[room] ? ' The door is shut.' : '') : 'Click on a room to go there.';
    this.text.placeholder = (this.room || room) !== 'chapel' ? flow(`Say something in ${name}…`) : up.length ? 'Quietly, in the chapel…' : 'Not written down. A name at the beginning calls her…';
  }
  line(ev, done) { if (this.room && ev.room !== this.room) return; this.lines.add(ev, done); while (this.list.children.length > KEEP) this.list.firstChild.remove(); this.at = this.list.scrollTop; this.down(); }
  down() { if (this.follow) this.list.scrollTo({ top: this.list.scrollHeight, behavior: 'smooth' }); }
}
