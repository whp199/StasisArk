// What the page knows of the ship: a copy of its state, kept fresh by the stream of
// events, and the verbs the captain has.

const token = document.querySelector('meta[name=ark]').content;
const LISTS = ['doors', 'table', 'notes', 'works', 'storeroom', 'projects', 'ideas', 'slips', 'letters', 'photos', 'albums', 'spent', 'feasts', 'given', 'pulls', 'boat', 'nursery'], STALE = new Set(['work', 'tidy', 'guest', 'note', 'letter', 'suggest', 'slip', 'project', 'photo', 'album', 'gift', 'share', 'given', 'pull', 'boat', 'cradle']);

export async function call(verb, args = {}) {
  let r; try { r = await fetch(`/api/${verb}`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Ark': token }, body: JSON.stringify(args) }); } catch { throw Object.assign(new Error('The ship does not answer.'), { away: true }); }
  const a = await r.json().catch(() => ({ error: 'The ship answered with something this page cannot read.' })); if (r.status === 404 && a.error) throw new Error('This has come aboard since the ship was started. It works after her next start.'); if (!r.ok || a.error) throw new Error(a.error || 'That did not work.'); return a.result;
}

export class Ship {
  constructor() { this.ears = new Set(); this.S = null; this.linked = null; }
  // fn(event, seat). Returns a function that stops listening.
  hear(fn) { this.ears.add(fn); return () => this.ears.delete(fn); }
  seat(id) { return this.S.seats.find(s => s.id === id); }
  name(id) { return id === 'captain' ? this.S.captain.name : this.seat(id)?.name || ({ ark: 'The ship', seniors: 'the senior crew' }[id] || id || 'Somebody'); }
  place(room) { return this.S.rooms[room]?.name || (room === 'cabin:captain' ? 'your cabin' : room?.startsWith('cabin:') ? `${this.whose(room.slice(6))} cabin` : 'the ship'); }
  // "Claude's", "the Glimmer Twins'": for the middle of a sentence.
  whose(id) { const n = this.name(id).replace(/^The /, 'the '); return `${n}’${/s$/.test(n) ? '' : 's'}`; }
  here(room) { return this.S.seats.filter(s => s.room === room && s.boarded); }
  // "her", "she" and "her", or for two of them "their", "they" and "them".
  they(id) { return this.seat(id)?.bodies > 1 ? { her: 'their', she: 'they', them: 'them', s: '' } : { her: 'her', she: 'she', them: 'her', s: 's' }; }
  // A shut door with the captain outside. What goes on in there is not known here, so the page forgets what it knew.
  behind(room) { return !!this.S.doors?.[room] && this.S.captain.room !== room; }
  #veil() { for (const s of this.S.seats) if (this.behind(s.room)) Object.assign(s, { mood: 'calm', why: '', doing: { kind: 'behind', label: '' }, thinking: false, busy: false }, s.shows ? null : { screen: { kind: 'blank' } }); }

  async board() {
    this.S = await (await fetch('/api/state')).json(); let last = this.S.last; const es = this.stream = new EventSource(`/api/stream?t=${token}&after=${last}`);
    es.onmessage = e => { const ev = JSON.parse(e.data); if (ev.id) { if (ev.id <= last) return; last = ev.id; } this.#take(ev); };
    es.onopen = () => this.#link(true); es.onerror = () => { this.#link(false); if (es.readyState === EventSource.CLOSED) this.#wait(); }; return this.S;
  }
  #link(on) { if (this.linked === on) return; if (on && this.linked === false) this.fresh(0); this.linked = on; this.#tell({ type: 'link', data: { on } }); }
  // The ship was started again, so this page's token is an old one: come aboard afresh as soon as somebody opens the door.
  async #wait() { for (;;) { await new Promise(r => setTimeout(r, 1500)); try { if ((await fetch('/', { cache: 'no-store' })).ok) return location.reload(); } catch { /* not yet */ } } }

  #take(ev) {
    const S = this.S, d = ev.data, s = this.seat(ev.who); ev.seat = s;
    switch (ev.type) {
      case 'move': if (s) s.room = d.to; break;
      case 'state': if (s) Object.assign(s, { state: d.state, until: d.until ?? null, why: d.why || '' }); break;
      case 'mood': if (s) s.mood = d.mood; break;
      case 'doing': if (s) s.doing = { kind: d.kind, label: d.label }; break;
      case 'screen': if (s) s.screen = d; break;
      case 'shows': if (s) { ev.was = s.shows; s.shows = d.on; s.hands = d.hands; if (!d.on) s.screen = { kind: s.screen?.kind }; } break;
      case 'seat': if (s) Object.assign(s, d.view); break;
      case 'door': { const at = `cabin:${ev.who}`, had = S.doors[at]; if (d.shut) S.doors[at] = { sign: d.sign || '', since: had?.since ?? ev.ts, let: !!d.let }; else delete S.doors[at]; break; }
      case 'thinking': if (s) { s.thinking = d.on; s.busy = d.on; } break;
      case 'look': if (s) s.look = d.look; break;
      case 'style': if (s) s.style = d.style; else if (ev.who === 'captain') S.captain.style = d.style; break;
      case 'self': if (s) for (const k of ['title', 'color', 'cps']) if (d[k] !== undefined) s[k] = d[k]; break;
      case 'mind': if (s) s.mind = { harness: d.harness, model: d.model, endpoint: d.endpoint }; break;
      case 'ship': if (d.boarded && this.seat(d.about)) this.seat(d.about).boarded = true; if (d.quiet !== undefined) S.quiet = d.quiet; break;
      case 'say': case 'act': case 'share': S.talk.push(ev); if (S.talk.length > 400) S.talk.splice(0, 100); if (s && d.mood) s.mood = d.mood; break;
      case 'captain': if (d.action === 'move') S.captain.room = d.to; else if (d.action === 'board') S.captain.room = ev.room; else if (d.action === 'look') { S.captain.look = d.look; if (d.wears) S.captain.wears = d.wears; } else if (d.action === 'rename') S.captain.name = d.name; break;
      case 'radio': S.radio.now = d.on ? { ...(d.station === S.radio.now?.station ? S.radio.now : {}), ...d } : null; break;
      case 'cinema': if (S.cinema) Object.assign(S.cinema, { t: d.t, playing: d.playing, ready: d.ready, has: d.has, perceived: d.perceived ?? S.cinema.perceived, embed: d.embed ?? S.cinema.embed, why: d.why }); break;
      case 'watch': if (d.action === 'end') S.cinema = null; else if (['invite', 'plan', 'drop'].includes(d.action)) this.fresh(0); break;
      case 'photo': if (d.action === 'gone') { S.photos = S.photos.filter(p => p.id !== d.id); S.talk = S.talk.filter(e => e.type !== 'share' || !d.table?.includes(e.data.id)); } break;
      case 'album': if (d.action === 'gone' && S.albums) S.albums = S.albums.filter(a => a.id !== d.id); break;
      case 'candle': if (S.chapel) S.chapel.burning.unshift({ id: d.id, ts: ev.ts, who: ev.who, text: d.text || null }); break;
      case 'chapel': S.chapel = d; break;
      case 'feasts': S.feasts = d; break;
      case 'cradle': if (S.nursery && ['wakes', 'sleeps'].includes(d.do)) S.nursery.awake = d.do === 'wakes' ? d.id : null; break;
      case 'settings': { const { captain, ...rest } = d; Object.assign(S.settings, rest); if (d.ship) S.ship = d.ship; break; }
    }
    if (['door', 'move', 'captain'].includes(ev.type)) this.#veil(); if (STALE.has(ev.type) && (ev.id || ev.type !== 'cradle')) this.fresh(); this.#tell(ev, s);
  }
  #tell(ev, s) { for (const fn of [...this.ears]) try { fn(ev, s); } catch (e) { console.error(ev.type, e); } }
  // Lists are short and the ship is next door: ask again when one of them changed.
  fresh(ms = 250) { clearTimeout(this.soon); this.soon = setTimeout(async () => { try { const n = await (await fetch('/api/state')).json(); for (const k of LISTS) this.S[k] = n[k]; this.S.captain.chest = n.captain.chest; this.S.cinema = n.cinema; this.S.reactor = n.reactor; this.#tell({ type: 'lists', data: {} }); } catch { /* the next event asks again */ } }, ms); }
}
