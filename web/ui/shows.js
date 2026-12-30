// The gallery, the radio and what is on in the cinema.

import { call } from './ship.js';
import { emote, h, icon, listed, once, portrait, rich, when } from './kit.js';
import { feeds, foremost, framed, older, paintStar, project, projects, shown, starBadge } from './post.js';
import { SEALED, player, runnable } from './play.js';

const relist = (card, app, build) => card.hear(ev => { if (ev.type === 'lists' && !card.body.contains(document.activeElement?.closest('form'))) app.cards.refresh(build); });
const KIND = { page: 'something to open', picture: 'a picture', sound: 'something to hear', film: 'a film', text: 'something to read', program: 'a program', wrapped: 'still wrapped' };

// What came out of one project hangs together, in one frame. What was hung last comes first, and a newer one in the place of an old one counts as well.
export function frames(ship, W) {
  const loose = w => !w.project || w.wrapped, of = new Map(); for (const w of W) if (!loose(w)) of.set(w.project, [...(of.get(w.project) || []), w]);          // a present does not tell what it belongs to
  const all = W.filter(loose).map(w => ({ at: w.ts, w }));
  for (const [id, mine] of of) { const p = ship.S.projects.find(p => p.id === id), n = Math.max(p?.hung ?? 0, mine.length); if (p && n > 1) all.push({ at: Math.max(...mine.map(w => w.ts)), p, n, mine: foremost(p, mine) }); else all.push(...mine.map(w => ({ at: w.ts, w }))); }
  return all.sort((a, b) => b.at - a.at);
}
// A wall that goes on, sixty pieces at a time. Laid down anew it reaches as far back as the captain had leafed, but as it hangs now. If it is laid anew just while they leaf on, that page is not lost.
async function long(app, card, build, what, first, lay, none) {
  const look = card.looks, W = [...await first], page = async () => { const next = await call('older', { what, before: Math.min(...W.map(w => w.id)) }); W.push(...next); return next.length === 60; };
  let on = W.length >= 60; for (let i = 0; on && i < (card.leafed || 0); i++) on = await page(); if (!W.length) return none; const wall = h('ul.wall', null, lay(W));
  return [wall, on ? older(app, what, W, 60, next => { card.leafed = (card.leafed || 0) + 1; if (card.looks !== look) return app.cards.refresh(build); W.push(...next); wall.replaceChildren(...lay(W)); }) : null];
}
// What the captain has not seen yet: hung after `since`, and not opened since it was hung. This browser remembers it. On the very first day the last day counts.
const memo = () => { let m; try { m = JSON.parse(localStorage.getItem('gallery')); } catch { /* not a word of it can be read, so it begins anew */ } if (!m?.since) { m = { since: Date.now() / 1000 - 86400, seen: {} }; localStorage.setItem('gallery', JSON.stringify(m)); } return m; };
export const unseen = W => { const m = memo(); return W.filter(w => !w.wrapped && w.ts > m.since && !(m.seen[w.id] >= w.ts)); };
function saw(app, w) { const m = memo(); if (!unseen([w]).length) return; m.seen[w.id] = w.ts; localStorage.setItem('gallery', JSON.stringify(m)); app.changed?.('gallery'); }
// Every wall there is, on one sheet: what hangs together, what is new, or what one of them has made. It is laid down whole, so that nobody has to walk there and leaf.
export function gallery(app, o) {
  const { ship, cards } = app; let pick = 'all', find = '', place = 0;          // whoever comes back from a piece stands where they stood
  return cards.show('gallery', 'The gallery', async function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); card.el.classList.toggle('hall', true); card.leave = () => { place = card.body.scrollTop; }; } const at = card.looks === 1 && place;
    const W = [...ship.S.works], T = ship.S.storeroom, P = ship.S.projects.length; for (let n = W.length; n >= 60;) { const next = await call('older', { what: 'works', before: Math.min(...W.map(w => w.id)) }); W.push(...next); n = next.length; }
    const news = new Set(unseen(W).map(w => w.id)), starredP = new Set(ship.S.projects.filter(p => p.starred).map(p => p.id)), stars = new Set(W.filter(w => !w.wrapped && (w.starred || (w.project != null && starredP.has(w.project)))).map(w => w.id)), makers = mine => { const who = [...new Set(mine.map(w => w.who))]; return who.length > 3 ? `${who.length} of them` : listed(who.map(x => ship.name(x))); }, sign = n => (n ? h('i.new', null, n === true ? 'new' : `${n} new`) : null);
    const one = w => framed(app, w, sign(news.has(w.id)), stars.has(w.id)), set = f => h('li.set', null, h('button.frame', { type: 'button', 'data-key': `project ${f.p.id}`, 'aria-label': `${f.p.title}, ${f.n} pieces`, onclick: once(() => project(app, f.p.id, { back: true, mine: f.mine })) }, shown(f.mine[0]), starBadge(f.p.starred || f.mine.some(w => w.starred && !w.wrapped)), sign(f.mine.filter(w => news.has(w.id)).length)), h('b', null, f.p.title), h('small', null, `${f.n} pieces${f.mine.length < f.n ? '' : ` by ${makers(f.mine)}`}, ${when(f.at)}`));
    const wall = h('ul.wall'), none = h('p.quiet', { role: 'status' }), who = ship.S.seats.filter(s => W.some(w => w.who === s.id)), chips = h('div.chips.makers', { role: 'group', 'aria-label': 'Whose' });
    const lay = () => {
      if (pick === 'new' && !news.size) pick = 'all'; if (pick === 'starred' && !stars.size) pick = 'all'; const words = find.trim().toLowerCase(), some = [...W].sort((a, b) => b.ts - a.ts).filter(w => (pick === 'all' || (pick === 'new' ? news.has(w.id) : pick === 'starred' ? stars.has(w.id) : w.who === pick)) && (!words || w.title.toLowerCase().includes(words)));
      wall.replaceChildren(...(pick === 'all' && !words ? frames(ship, W).map(f => (f.w ? one(f.w) : set(f))) : some.map(one))); wall.hidden = !some.length; none.hidden = !!some.length; none.textContent = W.length ? 'Nothing here is called that.' : T?.n ? 'Empty walls: everything rests in the storeroom.' : 'White walls and empty frames. When one of them finishes something, it hangs here.';
      chips.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.getAttribute('data-pick') === pick)));
    }, chip = (key, ...what) => h('button', { type: 'button', 'data-pick': key, 'data-key': `pick ${key}`, onclick: () => { pick = key; lay(); } }, what);
    chips.append(chip('all', `Everything, ${W.length}`), ...(news.size ? [chip('new', `New, ${news.size}`)] : []), ...(stars.size ? [chip('starred', icon('star', 18), `Starred, ${stars.size}`)] : []), ...who.map(s => chip(s.id, portrait(s, 26), `${s.name}, ${W.filter(w => w.who === s.id).length}`))); lay(); if (at) setTimeout(() => { card.body.scrollTop = at; });
    return [W.length ? h('form.row.find', { role: 'search', onsubmit: e => e.preventDefault() }, h('input', { type: 'search', value: find, 'aria-label': 'Look for a title', placeholder: 'Look for a title', autocomplete: 'off', oninput: e => { find = e.target.value; lay(); } })) : null, W.length ? chips : null,
      h('div.acts', null, news.size ? h('button.act', { type: 'button', onclick: () => { localStorage.setItem('gallery', JSON.stringify({ since: Math.max(Date.now() / 1000, ...W.map(w => w.ts)), seen: {} })); app.changed?.('gallery'); cards.refresh(build); } }, emote('sparkle', 26), 'I have seen the new ones') : null, P ? h('button.act', { type: 'button', onclick: () => projects(app, { back: true }) }, icon('board', 26), `The project board, ${P}`) : null, ship.S.boat ? h('button.act', { type: 'button', onclick: () => app.open('lifeboat', null, { back: true }) }, icon('boat', 26), `The Life Boat${(n => (n ? `, ${n}` : ''))(ship.S.boat.pieces.filter(p => p.is !== 'gone').length)}`) : null,
        T ? [h('button.act', { type: 'button', onclick: () => storeroom(app, { back: true }) }, icon('crate', 26), `The storeroom${T.n ? `, ${T.n}` : ''}`), h('button.act', { type: 'button', onclick: once(() => call('tidy').then(who => app.toast(`${who.length > 3 ? `${who.length} of them` : listed(who.map(x => ship.name(x)))} will read it: whoever is up with the next turn, and the others when they wake.`), e => app.toast(e.message, 'warn'))) }, icon('broom', 26), 'Ask them to tidy up'),
          T.broom ? h('small.broom', null, `The golden broom is with ${ship.name(T.broom.who)}, who tidied last, ${when(T.broom.ts)}.`) : null] : null), wall, none];
  }, { wide: true, ...o });
}
// What is off the wall and not gone. Whose it is puts it here and hangs it again; the captain only looks.
export function storeroom(app, o) {
  return app.cards.show('storeroom', 'The storeroom', async function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); }
    return [h('p.quiet', null, 'What has made room on the wall. It keeps its number and its guestbook, everybody can still visit it, and whoever made it can hang it again.'), await long(app, card, build, 'storeroom', call('older', { what: 'storeroom', before: 2 ** 40 }), W => W.map(w => framed(app, w)), h('p.quiet', null, 'Empty shelves, so far.'))];
  }, { wide: true, ...o });
}
export function work(app, id, o) {
  const { ship, cards } = app, from = w => { const p = w.project && !w.wrapped && ship.S.projects.find(p => p.id === w.project); return p ? h('small', null, ' · from ', h('button.plain2', { type: 'button', onclick: () => project(app, p.id, { back: true }) }, `“${p.title}”`)) : null; }; let on = null, copy = null;          // the program that runs here just now, and where the captain's own copy lies
  return cards.show(`work:${id}`, 'In the gallery', async function build(card) {
    const w = await call('work', { id }); saw(app, w); const said = n => card.body.querySelector(`form [name=${n}]`)?.value || ''; card.title(w.title);
    if (!card.set) { card.set = true; card.hear(ev => {                                 // while the captain stands before it
      if (ev.type === 'boat' && ev.data.work === id && ['star', 'unstar'].includes(ev.data.do)) { const btn = card.body.querySelector('button.star'); if (btn) paintStar(btn, ev.data.do === 'star', 'piece'); return; }
      if (ev.type !== 'work' || ev.data.id !== id) return;
      if (ev.data.again) copy = null;
      if (ev.data.action === 'down') card.body.querySelector('form')?.replaceWith(h('p.quiet', { role: 'status' }, `${ship.name(w.who)} ${ship.they(w.who).s ? 'has' : 'have'} just taken it down. You can look at it until you put it away.`));
      else if (ev.data.again || ev.data.action === 'opened') cards.refresh(build);
    }); } const src = w.path && `${ship.S.gallery}${w.path}`, solid = ['page', 'picture', 'sound', 'film'].includes(w.kind), at = !w.wrapped && ship.S.boat ? ship.S.boat.pieces.find(p => p.work === w.id && p.is !== 'gone') : null;
    const starBtn = !w.wrapped && ship.S.boat && (!at || w.starred) ? h('button.act.star', { type: 'button', onclick: once(async () => { if (starBtn.disabled) return; starBtn.disabled = true; try { const r = await call('star', { work: id }); w.starred = r.starred; const listedW = ship.S.works?.find(x => x.id === id); if (listedW) listedW.starred = r.starred; paintStar(starBtn, !!r.starred, 'piece'); if (at && !r.starred) starRow.hidden = true; ship.fresh(0); if (r.starred) app.toast(`Starred “${w.title}” for the Life Boat. ${ship.name(w.who)} and the senior crew will see it.`); } catch (x) { app.toast(x.message, 'warn'); } finally { starBtn.disabled = false; } }) }) : null;
    if (starBtn) paintStar(starBtn, !!w.starred, 'piece');
    const starRow = starBtn ? h('div.acts', null, starBtn) : null;
    const loved = h('textarea.hand', { name: 'loved', rows: 2, required: true, maxlength: 600, 'aria-label': 'What you loved', placeholder: 'What I loved…' }), change = h('input', { name: 'change', maxlength: 600, 'aria-label': 'One thing you would change', placeholder: 'One thing I would change (only if you like)' }); loved.value = said('loved'); change.value = said('change');          // what the captain had begun stays when a newer one is hung
    const large = !w.wrapped && w.kind !== 'sound'; card.el.classList.toggle('exhibit', large);          // the piece gets the room there is, and what is said about it lies beside it, or below if the window is narrow
    const go = name => { on?.stop(); on = player(app, card, { work: id, name }, () => { on = null; cards.refresh(build); }); const mine = on; cards.refresh(build).then(() => mine.start()); };
    return [on ? on.el : w.wrapped ? h('p.wrapping', null, icon('letter', 90), h('span', null, `Still wrapped. It opens ${w.opens === 'together' ? 'when everybody in the project has hung theirs' : when(w.opens)}.`)) : solid ? h('iframe.work', { src, title: w.title, sandbox: 'allow-scripts allow-pointer-lock', allow: 'autoplay; fullscreen', referrerpolicy: 'no-referrer' }) : h('pre.work', { tabindex: 0, 'aria-label': w.title }, w.text || ''),
      h('div.beside', null, h('p', null, h('b', null, ship.name(w.who)), h('small', null, ` · ${KIND[w.kind] || w.kind}, ${when(w.ts)} `), solid && !w.wrapped ? h('button.plain2', { type: 'button', onclick: () => card.el.querySelector('iframe').requestFullscreen?.() }, 'Fill the screen') : null, w.wrapped || copy ? null : [solid ? ' · ' : null, h('button.plain2', { type: 'button', title: 'Into a folder of your own, where it opens without the ship', onclick: once(async () => { try { copy = await call('keep', { id }); await cards.refresh(build); } catch (x) { app.toast(x.message, 'warn'); } }) }, 'Keep a copy')], w.wrapped || !ship.S.boat ? null : [' · ', h('button.plain2', { type: 'button', title: at ? 'What has been taken in, and whether it is out in the world' : 'One of the best things aboard? Then the world outside should have it', onclick: () => (at ? app.open('piece', at.folder, { back: true }) : app.open('propose', w, { back: true })) }, `${at ? 'In' : 'Into'} the Life Boat`)], from(w), w.stored ? h('small', null, ' · It rests in the storeroom.') : null), starRow, copy ? h('p.quiet.kept', { role: 'status' }, copy.again ? 'You have this one already, in ' : 'A copy is yours now, in ', h('b', null, copy.at), `. To see it, open “${copy.open}” there.`) : null, on ? h('p.quiet', null, SEALED) : runnable(w.runs, go), w.note ? h('blockquote', null, rich(w.note)) : null,
      h('section', null, h('h3', null, 'Guestbook'), w.guests.length ? h('ul.replies', null, w.guests.map(g => h('li', null, portrait(ship.seat(g.who) || { id: 'captain', look: ship.S.captain.look, mood: 'calm' }, 34), h('div', null, h('b', null, ship.name(g.who)), g.ts < w.ts ? h('small', null, ' of the one that hung here before') : null, g.crossed ? h('p.crossed', null, h('s', null, g.crossed)) : null, rich(g.loved), g.change ? h('p.change', null, `One thing: ${g.change}`) : null)))) : h('p.quiet', null, 'Nobody has written in it yet.'),
        w.wrapped ? null : h('form', { onsubmit: async e => { e.preventDefault(); try { await call('sign', { id, loved: loved.value, change: change.value || null }); loved.value = change.value = ''; await cards.refresh(build); app.toast(`${ship.name(w.who)} will find it there.`); } catch (x) { app.toast(x.message, 'warn'); } } }, loved, h('div.row', null, change, h('button', null, 'Sign')))))];
  }, { wide: true, ...o });
}

// ---- the radio --------------------------------------------------------------------------------
// A style is a word, or a tune with a name, a maker and a group. What fits today has a heading of its own, before all the others.
const styleId = st => st.id || st, under = styles => [...styles.reduce((m, st) => { const k = st.today ? 'For today' : st.group; return m.set(k, [...(m.get(k) || []), st]); }, new Map())];
export function radio(app, o) {
  const { ship, cards, sound } = app, stations = async () => { try { ship.S.radio.stations = (await (await fetch('/api/state')).json()).radio.stations; } catch { /* the list from before will do */ } };
  return cards.show('radio', 'The radio', async function build(card) {
    if (!card.set) { card.set = true; card.hear(async ev => { if (ev.type !== 'radio') return; if (ev.data.wrote) await stations(); if (cards.open === card) cards.refresh(build); }); await stations(); } const R = ship.S.radio, now = R.now, dial = async a => { try { const r = await call('tune', a); ship.S.radio = r; if (cards.open === card) cards.refresh(build); app.changed('radio'); } catch (e) { app.toast(e.message, 'warn'); } };
    const chips = (id, styles) => styles.map(st => h('button', { type: 'button', title: st.by || null, 'aria-pressed': String(now?.station === id && [now.style, String(now.style).split(' ')[0]].includes(styleId(st))), onclick: () => dial({ station: id, style: styleId(st) }) }, st.name || st));
    const facts = now ? [now.by || now.title, now.key, now.bpm && `${Math.round(now.bpm)} bpm`, now.section].filter(Boolean).join(' · ') : '';
    return [h('div.radio', null, icon('radio', 84), h('div', null, h('p.now', null, now ? `${now.name || R.stations[now.station]?.name}: ${now.by ? now.title : now.style}` : 'The radio is off.'), facts ? h('p.quiet', null, facts) : null, now?.about ? h('p.quiet', null, now.about) : null, h('div.row', null, now ? h('button', { type: 'button', onclick: () => dial({ next: true }) }, icon('next', 22), 'Something else') : null, now ? h('button', { type: 'button', onclick: () => dial({ station: null }) }, 'Off') : null, h('label.volume', null, icon('sound', 22), h('input', { type: 'range', min: 0, max: 1, step: .02, value: sound.volume, 'aria-label': 'How loud', oninput: e => sound.loud(+e.target.value) }))))),
      Object.entries(R.stations).map(([id, s]) => h('section', null, h('h3', null, s.name), !s.ok ? h('p.quiet', null, s.why) : s.styles[0]?.group ? h('dl.days.plain', null, under(s.styles).flatMap(([group, list]) => [h('dt', null, group), h('dd.chips', null, chips(id, list))])) : h('div.chips', null, chips(id, s.styles))))];
  }, o);
}

// ---- the cinema ---------------------------------------------------------------------------------
// What the talk says about it. The end of a film is only told as the captain's: a ship from before puts it down to whoever chose the next one.
const BILL = { invite: 'puts * on the projector.', plan: 'puts * on the programme.', drop: 'takes * off the programme.', end: 'puts * away.', aside: 'lays * aside. It goes on after the next one.' };
export const bill = ({ who, data: d }) => (who && (d.action !== 'end' || who === 'captain') && BILL[d.later ? 'aside' : d.action] || '').replace('*', () => `“${d.title}”`);
// One that waits on the programme goes on now, and it runs, whoever chose it. That is said to the film first, for the news may be here before the answer.
async function now(film, n, url) { film.wish(url); let c; try { c = await call('watch', { action: 'next', n, url }); } finally { if (c?.url !== url) film.wish(null); } return c; }
// The captain's film goes on the screen at once, or after the one that is running. If it is on already, it runs. What goes wrong is for whoever asked.
export async function projector(app, url, words = '') {
  const { ship, film } = app; app.toast('The projector is warming up…');
  const c = ship.S.cinema = await call('watch', { action: 'invite', url }); if (c && !c.planned) film.wish(c.url); else film.sync();
  if (c?.planned) {
    const mine = c.later.findLast(x => x.title === c.planned)?.url, place = () => (ship.S.cinema?.later || []).findIndex(x => x.url === mine), before = place();
    app.toast(before > 0 ? `“${c.planned}” is on the programme. ${before === 1 ? 'One film comes' : `${before} films come`} before it.` : `“${c.planned}” comes after this one.`, 'info', 'Put it on now',
      () => { const n = place(); if (n < 0) app.toast('It is not on the programme any more.', 'warn'); else now(film, n, mine).catch(e => app.toast(e.message, 'warn')); });
  }
  if (words) await call('say', { text: words });
}
export function cinema(app, o) {
  const { ship, cards } = app, c = ship.S.cinema; if (!c) return feeds(app, { films: true }, o);
  return cards.show('cinema', c.title, function build(card) {
    if (!card.set) { card.set = true; card.hear(ev => { if (ev.type !== 'lists' && ev.type !== 'watch') return; if (ship.S.cinema) cards.refresh(build); else setTimeout(() => { if (cards.open === card && !ship.S.cinema) cards.close(); }, 3000); }); }          // when one ends, the next may take a moment to be found
    const f = ship.S.cinema; if (!f) return null; card.title(f.title);
    // One press, one film: the list moves up under the mouse, and a second press would be for the next one.
    const ask = what => once(() => { if (card.asked) return; card.asked = true; what().then(c => { ship.S.cinema = c; if (c) cards.refresh(build); else if (cards.open === card) cards.close(); app.changed('film'); }, e => app.toast(e.message, 'warn')).finally(() => setTimeout(() => { card.asked = false; }, 500)); });
    return [h('p.quiet', null, [f.by_line, f.by === 'captain' ? 'your choice' : `${ship.name(f.by)} chose it`].filter(Boolean).join(' · ')), h('p', null, (f.perceived || '').replace(/^You get/, 'The girls get')), h('div.acts', null, h('button.act', { type: 'button', onclick: () => { cards.close(); app.go('cinema'); } }, icon('film', 26), 'Sit down'), h('button.act', { type: 'button', onclick: () => call('watch', { action: 'come' }).then(() => app.toast('Whoever is free and likes to is on the way.'), e => app.toast(e.message, 'warn')) }, icon('bell', 26), 'Call everybody'), h('button.act', { type: 'button', onclick: ask(() => call('watch', { action: 'end' })) }, icon('close', 22), f.later?.length ? 'The next one' : 'Lights on')),
      f.later?.length ? h('section', null, h('h3', null, 'After it'), h('ol.bill', null, f.later.map((x, n) => h('li', null, h('span', null, x.title, h('small', null, x.by === 'captain' ? ' your choice' : ` ${ship.name(x.by)}`)), h('button', { type: 'button', onclick: ask(() => now(app.film, n, x.url)) }, 'Now'), h('button.plain2', { type: 'button', 'aria-label': `Take “${x.title}” off the programme`, onclick: ask(() => call('watch', { action: 'drop', n, url: x.url })) }, icon('close', 18)))))) : null,
      h('p', null, h('button', { type: 'button', onclick: once(() => feeds(app, { films: true }, { back: true })) }, 'Choose another film'))];
  }, o);
}
