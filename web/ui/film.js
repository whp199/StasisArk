// The film on the cinema's screen. It plays in the captain's window, and its clock goes
// to the ship, so that the girls are where the captain is.

import { call } from './ship.js';
import { h, link, minutes } from './kit.js';

export class Film {
  constructor(app, frame) {
    this.app = app; this.box = frame; this.id = null; this.t = 0; this.playing = this.over = false; this.told = 0; this.volume = .8; this.booth = `http://localhost:${location.port}`;
    addEventListener('message', e => { if (e.origin === this.booth && e.data?.projector && e.source === this.frame?.contentWindow) this.#note(e.data); });
    setInterval(() => this.#tick(), 1000);
  }
  // Put on what the ship says is on, if the captain sits in the cinema.
  sync() {
    const c = this.app.ship.S.cinema, here = this.app.ship.S.captain.room === 'cinema'; if (!c) return this.#off(); if (!here) { if (this.id) this.pause(); this.box.hidden = this.box.dataset.kind !== 'video' || !this.id; if (!this.id) return; this.box.hidden = true; return; }
    this.box.hidden = false; if (this.id === c.id) { if (c.embed === false && this.frame) this.#outside(c); return; }
    this.#off(); this.box.hidden = false; this.id = c.id; this.t = c.t || c.at || 0; this.title = c.title;
    if (c.youtube && c.embed !== false) { this.box.dataset.kind = 'youtube'; this.frame = h('iframe', { src: `${this.booth}/projector`, allow: 'autoplay; encrypted-media; fullscreen; picture-in-picture', allowfullscreen: true, title: c.title }); this.cue = { id: c.youtube, t: this.t, wait: c.by !== 'captain' }; this.box.replaceChildren(this.frame); this.frame.onload = () => this.#send({ cmd: 'open', ...this.cue }); }
    else if (c.video && !c.youtube) { this.box.dataset.kind = 'video'; const v = this.video = h('video', { controls: true, playsinline: true, src: c.video, title: c.title }); v.volume = this.volume; v.currentTime = this.t; for (const e of ['play', 'pause', 'seeked', 'timeupdate']) v.addEventListener(e, () => { this.t = v.currentTime; this.#state(!v.paused && !v.ended, v.ended); }); v.onerror = () => this.app.toast('This film does not want to play here.', 'warn'); this.box.replaceChildren(v); if (c.by === 'captain') v.play().catch(() => {}); }        // what somebody else has put on begins when the captain says so
    else this.#outside(c);
  }
  // Some films only play at YouTube itself. Then the captain has them open there and tells the ship when they began.
  #outside(c) {
    this.frame = null; this.box.dataset.kind = 'outside'; const go = h('button', { type: 'button', onclick: () => { this.from = Date.now() / 1000 - this.t; this.#state(!this.playing); go.textContent = this.playing ? 'I paused it' : 'It is running again'; } }, 'It has begun'), at = this.clockface = h('b', null, minutes(this.t));
    this.box.replaceChildren(h('div.outside', null, h('p', null, c.why || 'It does not play inside the ship.'), h('p', null, link(c.url, 'Open it in your own browser')), h('p', null, 'Tell the girls when it starts, and they follow along. ', at), go));
  }
  #off() { if (!this.id && !this.frame && !this.video) { this.box.hidden = true; return; } this.id = this.frame = this.video = this.clockface = null; this.playing = this.over = false; this.box.replaceChildren(); this.box.hidden = true; delete this.box.dataset.kind; }
  #send(m) { this.frame?.contentWindow?.postMessage(m, this.booth); }
  #note(m) { if (m.ev === 'clock') { this.t = m.t; this.#state(m.playing, m.over); } else if (m.ev === 'stuck') call('stuck', { code: m.code }).catch(() => {}); else if (m.ev === 'press') this.app.toast('Press play on the film.'); }
  pause() { if (this.frame) this.#send({ cmd: 'pause' }); this.video?.pause(); }
  #state(on, over = false) { const change = on !== this.playing || over !== this.over; this.playing = on; this.over = over; if (change) this.#tell(); this.app.changed?.('film'); }
  #tell() { this.told = Date.now(); if (this.id) call('tick', { t: this.t, playing: this.playing, over: this.over }).catch(() => {}); }
  #tick() { if (!this.id) return; if (this.clockface && this.playing) { this.t = Date.now() / 1000 - this.from; this.clockface.textContent = minutes(this.t); } if (Date.now() - this.told > (this.playing ? 1800 : 5000)) this.#tell(); }
}
