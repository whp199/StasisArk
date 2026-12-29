// Opens the page: the ship, whoever is aboard, and the few things the captain carries.

import { Ship, call } from './ship.js';
import { Cards } from './cards.js';
import { Film } from './film.js';
import { Sound } from './sound.js';
import { Talk } from './talk.js';
import { h, icon, lend, once, voices } from './kit.js';
import { door, girl, mine, shoulder } from './people.js';
import { feeds, fridge, ideas, item, letters, project, projects, read, sketch, slips, table, write } from './post.js';
import { berth, offer, pull, tell, waiting } from './harbour.js';
import { heard, lifeboat, piece, propose } from './lifeboat.js';
import { heard as rocked, nursery, small, tale } from './nursery.js';
import { run } from './play.js';
import { bill, cinema, gallery, projector, radio, unseen, work } from './shows.js';
import { album, forget, photo, photobook } from './album.js';
import { away, bridge, hello, reactorCard } from './bridge.js';
import { logbook } from './logbook.js';
import { Vigil, book, candles, rosary } from './chapel.js';
import * as feasts from './feasts.js';
import { Stage } from '../stage/stage.js';
import { DONE } from '../stage/bubbles.js';
import { renewed } from '../art/made.js';

const $ = q => document.querySelector(q), ship = new Ship(), app = { ship };
const OPEN = { girl, shoulder, door, letter: read, write, ideas, album, photo, photobook, gallery, work, item, table, feeds, radio, cinema, bridge, logbook, letters, slips, projects, project, offer, berth, pull, lifeboat, piece, propose, nursery, small, fridge, mine, candles, rosary, book, sketch, today: feasts.today, almanac: feasts.almanac, tree: feasts.tree, presents: feasts.presents, cards: feasts.greetings, fish: feasts.fish, birthdays: feasts.birthdays };
const NARROW = 900, wide = () => innerWidth >= NARROW, side = () => document.body.classList.toggle('folded', !wide() || !!localStorage.getItem('folded'));          // a narrow window has no room for the talk

// ---- small signs that come and go --------------------------------------------------
const signs = $('#signs'), answered = who => { for (const e of [...signs.children]) if (who ? e.dataset.knock === who : e.dataset.knock) e.remove(); };
app.toast = (text, level = 'info', label, fn, stay) => { const e = h(`div.sign.paper.${level}`, { onclick: x => { if (!x.target.closest('button')) e.remove(); } }, h('span', null, text), label ? h('button', { type: 'button', onclick: once(() => { e.remove(); fn(); }) }, label) : null); signs.append(e); while (signs.children.length > 4) ([...signs.children].find(x => !x.dataset.knock) || signs.firstChild).remove(); setTimeout(() => { e.classList.add('gone'); setTimeout(() => e.remove(), 300); }, stay || Math.max(4200, text.length * 75) + (label ? 4000 : 0)); return e; };

// ---- what the captain does ------------------------------------------------------------
app.go = async room => { if (ship.S.captain.room === room) { arrive(room); return; } if (ship.behind(room) && !ship.S.doors[room].let) { door(app, room.slice(6)); return; } try { await call('go', { room }); } catch (e) { app.toast(e.message, 'warn'); } };
app.open = (kind, arg, o) => (arg === null || arg === undefined ? OPEN[kind](app, o) : OPEN[kind](app, arg, o));
app.projector = (url, words) => projector(app, url, words);
app.snap = async () => { try { await call('photo'); } catch (e) { app.toast(e.message, 'warn'); } };
app.changed = what => { if (what === 'film') sound.duck(film.playing); else { sound.sync(); pocket(); } };
// For half a minute the ship wears what it will wear on another day.
app.show = async (dress, label) => { app.back?.(); stage.ahead = dress; await stage.feast(dress); const sign = app.toast(label, 'info', 'Back to today', () => app.back?.(), 30000), t = setTimeout(() => app.back?.(), 30000); app.back = () => { app.back = null; clearTimeout(t); sign.remove(); stage.ahead = null; stage.feast(ship.S.feasts.dress); }; };
app.fold = on => { document.body.classList.toggle('folded', on); if (wide()) localStorage.setItem('folded', on ? '1' : ''); edges(); stage.again(); if (!on) talk.down(); (on ? talk.tab : talk.log.querySelector('.fold')).focus({ preventScroll: true }); };

const things = { radio: () => radio(app), table: () => table(app), notes: () => fridge(app), letters: () => letters(app), slips: () => slips(app), board: () => projects(app), boat: () => lifeboat(app), cradles: () => nursery(app), panel: () => reactorCard(app), core: () => reactorCard(app), console: () => bridge(app), projector: () => cinema(app), chest: () => mine(app), candles: () => candles(app), rosary: () => rosary(app), book: () => book(app),
  calendar: () => feasts.almanac(app), tree: () => feasts.tree(app), presents: () => feasts.presents(app), box: () => feasts.valentines(app), cards: () => feasts.greetings(app), envelopes: () => feasts.envelopes(app), basket: () => feasts.basket(app), pumpkins: () => feasts.pumpkins(app), words: () => feasts.wall(app, 'word'), leaves: () => feasts.wall(app, 'thanks'), lanterns: () => feasts.wall(app, 'lantern'), cake: () => feasts.cake(app) };
const stage = app.stage = new Stage($('#stage'), {
  room: id => { if (stage.focus === id && ship.S.captain.room === id) { if (cards.open) cards.close(); } else app.go(id); }, girl: id => girl(app, id), overview: () => talk.show(null),
  thing: (room, what) => (what.work ? work(app, what.work) : what.egg ? feasts.found(app, what.egg) : what === 'screen' ? shoulder(app, room.slice(6)) : things[what]?.()),
});
const sound = app.sound = new Sound(ship), film = app.film = new Film(app, stage.film);
const cards = app.cards = new Cards($('#cards'), ship, (card, big) => { document.body.classList.toggle('reading', !!card); document.body.classList.toggle('far', big); edges(); if (!big && stage.focus && wide()) stage.again(); });
const talk = app.talk = new Talk(ship, { toast: app.toast, fold: app.fold, girl: id => girl(app, id), openItem: id => item(app, id), projector: app.projector });
$('#side').append(talk.log); $('#side').after(talk.tab); $('#bar').append(talk.bar);

// How much of the glass is covered by paper, so that the ship moves out of the way.
function edges() { const vigil = document.body.classList.contains('vigil'), open = !vigil && !document.body.classList.contains('folded'); if (vigil) { stage.edge = { t: 14, r: 18, b: 278, l: 18 }; return; } stage.edge = { t: 14, r: open && wide() ? 356 : 18, b: 92, l: cards.open && !document.body.classList.contains('far') && wide() ? 510 : 78 }; }
app.edges = edges; app.vigil = new Vigil(app);
function arrive(room) { if (room !== 'chapel') app.vigil.end(); stage.visit(room); talk.show(room); film.sync(); stage.on.arrived?.(room); }

// ---- what the captain carries --------------------------------------------------------------
const SIGN = { birthday: 'cake', ark: 'cake', newyear: 'words', kings: 'cake', christmas: 'tree', nicholas: 'gift', lucy: 'candle', hearts: 'valentine', easter: 'egg', halloween: 'pumpkin', harvest: 'leaf', lunar: 'lantern', moon: 'lantern', martin: 'lantern', fool: 'fish', meteors: 'wish', stars: 'wish', carnival: 'dress', pirate: 'dress' };
$('#mark').addEventListener('click', () => { cards.close(); stage.overview(); });
function pocket() {
  const S = ship.S, now = Date.now() / 1000, mail = S.letters.filter(l => l.recipient === 'captain' && !l.read && (!l.opens || l.opens <= now)).length + (S.slips || 0), F = S.feasts, waits = F.presents.filter(p => p.mine && !p.done).length, P = waiting(ship), flagged = Object.keys(S.boat?.flagged || {}).length;
  const b = (label, ic, fn, more = {}) => h(`button.carry${more.mark ? '.mark' : ''}`, { type: 'button', title: label, 'aria-label': label + (more.mark ? ` (${more.mark} new)` : ''), 'aria-pressed': more.on === undefined ? null : String(more.on), onclick: fn }, icon(ic, 42, 1.6), more.mark ? h('i', null, more.mark) : null);
  $('#mark').replaceChildren(icon('planet', 64, 1.8)); const p = $('#pocket'), old = [...p.children], at = old.indexOf(document.activeElement), from = old.indexOf(cards.open?.from); p.replaceChildren(b('The whole ship', 'ship', () => { cards.close(); stage.overview(); }), b(F.today[0]?.name || 'What day it is', F.dress.looks.map(l => SIGN[l]).find(Boolean) || 'calendar', () => feasts.today(app), { mark: waits }), b('Letters', 'letter', () => letters(app), { mark: mail }), b('The gallery', 'frame', () => gallery(app), { mark: unseen(S.works).length }), b('The idea jar', 'idea', () => ideas(app)), b('Take a photograph', 'camera', app.snap), b('The photo album', 'photo', () => album(app)), b('The logbook', 'book', () => logbook(app)), b('The radio', 'radio', () => radio(app), { on: !!S.radio.now }), S.cinema ? b(`The film: ${S.cinema.title}`, 'film', () => cinema(app)) : h('i', { hidden: true }), P.length ? b(P.length > 1 ? 'Pull requests that wait for you' : 'A pull request waits for you', 'branch', () => projects(app), { mark: P.filter(p => p.fresh).length }) : h('i', { hidden: true }), flagged ? b('Something for the Life Boat needs your eye', 'boat', () => lifeboat(app), { mark: flagged }) : h('i', { hidden: true }),
    b(S.quiet ? 'Wake the ship up' : 'Ask for quiet', S.quiet ? 'sun' : 'moon', () => call(S.sailed ? 'hush' : 'sail', S.sailed ? { quiet: !S.quiet } : {}).catch(e => app.toast(e.message, 'warn')), { on: S.quiet }), b(sound.voices ? 'Voices off' : 'Voices on', sound.voices ? 'sound' : 'mute', () => { sound.mute(); pocket(); }), b('The bridge', 'wheel', () => bridge(app)));
  p.children[at]?.focus({ preventScroll: true }); if (from >= 0) cards.open.from = p.children[from];          // all of them are new: the one that was in the hand, and the one an open card goes back to
}

// ---- what happens aboard ------------------------------------------------------------------------
const seen = room => !document.hidden && (!stage.focus || stage.focus === room), about = who => [`door:${who}`, `screen:${who}`].includes(cards.open?.key);          // that card tells it by itself
let news = [];          // pull requests that somebody has moved: they are told as soon as the list says for whom they are
function happen(ev, s) {
  const d = ev.data, S = ship.S, fresh = !ev.ts || Date.now() / 1000 - ev.ts < 20, who = ev.who;
  switch (ev.type) {
    case 'say': { let done = null; if (fresh && seen(ev.room)) { stage.people.look(who); const did = d.text.match(DONE); if (did) stage.people.act(who, did[1]); done = stage.bubbles.say(who, d.text, { cps: s ? s.cps : 70, bodies: s?.bodies || 1 }); } if (s && d.mood) stage.people.mood(who, d.mood); talk.list.ariaLive = d.through && about(who) ? 'off' : 'polite'; talk.line(ev, done);          // the card reads it already
      if (d.through && fresh && stage.focus && ev.room === S.captain.room && !about(who) && document.body.classList.contains('folded')) { const t = s?.bodies > 1 ? voices(d.text).join(' ') : d.text; app.toast(`${ship.name(who)}, ${d.through === 'door' ? 'through the door' : `from ${ship.place(s.room)}`}: “${t.length > 260 ? `${t.slice(0, 250)}…` : t}”`); } break; }
    case 'act': stage.people.act(who, d.text); if (fresh && seen(ev.room)) stage.bubbles.say(who, d.text, { cps: 400, soft: true }); talk.line(ev); break;
    case 'react': stage.people.emote(who, d.kind); break;
    case 'share': talk.line(ev); break;
    case 'mutter': if (fresh && stage.focus === ev.room && !document.hidden) stage.bubbles.say(who, d.text.slice(0, 220), { cps: 90, soft: true }); break;
    case 'thinking': { const quiet = ['typing', 'browsing'].includes(s?.doing?.kind); stage.bubbles.think(who, d.on && !quiet && seen(s?.room)); if (s) stage.girl(s); break; }
    case 'doing': if (['typing', 'browsing'].includes(d.kind)) stage.bubbles.think(who, false); if (s) stage.girl(s); break;
    case 'move': case 'state': case 'mood': case 'look': case 'self': case 'style': if (s) stage.girl(s); else if (ev.type === 'style') stage.dress('cabin:captain'); if (ev.type === 'move' || ev.type === 'state') talk.about(); if (ev.type === 'move' && d.to === 'cabin:captain') answered(who); break;
    case 'captain': stage.captain(); if (d.action === 'move' || (d.action === 'board' && stage.focus && stage.focus !== ev.room)) { stage.bubbles.hush(); arrive(ev.room); } if (d.action === 'rename') talk.about(); break;
    case 'door': stage.doors(); if (who === 'captain' && !d.shut) answered(); for (const p of ship.here(`cabin:${who}`)) stage.bubbles.think(p.id, false); talk.about(); if (s && (d.let || d.waits) && ship.S.captain.room !== `cabin:${who}` && cards.open?.key !== `door:${who}`) app.toast(d.let ? `${s.name}: you may come in.` : `${s.name} ${ship.they(who).s ? 'opens' : 'open'} the door.`, 'info', 'Go in', () => app.go(`cabin:${who}`)); break;
    case 'shows': if (d.on && !ev.was && !about(who)) app.toast(`${s.name} ${ship.they(who).s ? 'turns her' : 'turn their'} screen to you.`, 'info', 'Look', () => shoulder(app, who)); break;
    case 'seat': stage.girl(s); talk.about(); break;
    case 'knock': app.toast(`${s.name} ${ship.they(who).s ? 'knocks' : 'knock'} at your door${d.said ? `: “${d.said}”` : '.'}`, 'info', `Let ${ship.they(who).them} in`, () => call('door', { who }).catch(e => app.toast(e.message, 'warn')), 600000).dataset.knock = who; break;
    case 'ship': if (d.boarded) { stage.girl(ship.seat(d.about)); talk.about(); } if (d.quiet !== undefined) pocket(); if (about(d.about)) break; app.toast(d.text, d.level === 'warn' ? 'warn' : 'info'); if (ev.room) talk.line(ev); break;
    case 'photo': if (d.action === 'gone') { forget(d.id); if (d.table?.length) talk.show(talk.room); break; } if (ev.room === S.captain.room) { document.body.classList.remove('flash'); void document.body.offsetWidth; document.body.classList.add('flash'); } app.toast(who === 'captain' ? 'Click. It is in the album.' : `${ship.name(who)} took a picture${d.caption ? `: “${d.caption}”` : '.'}`, 'info', 'Look', () => photo(app, d.id)); break;
    case 'album': if (who !== 'captain' && ['made', 'glued'].includes(d.action)) app.toast(d.action === 'made' ? `${ship.name(who)} made a photo album: “${d.title}”.` : `${ship.name(who)} glued ${d.more === 1 ? 'a picture' : `${d.more} pictures`} into “${d.title}”.`, 'info', 'Look', () => photobook(app, d.id)); break;
    case 'work': if (d.again || d.action === 'down') { renewed(d.id); for (const x of [...S.seats.map(s => `cabin:${s.id}`), 'cabin:captain']) stage.dress(x); } if (d.action === 'down') break;
      app.toast(d.again ? `${ship.name(who)} hung a newer “${d.title}” in the gallery.` : d.action === 'opened' ? `“${d.title}” by ${ship.name(who)} is unwrapped.` : `${ship.name(who)} hung “${d.title}” in the gallery.`, 'info', 'Look', () => work(app, d.id)); break;
    case 'tidy': if (d.broom) app.toast(`${ship.name(who)} ${ship.they(who).s ? 'has' : 'have'} tidied up in the gallery and ${ship.they(who).s ? 'gets' : 'get'} the golden broom.`, 'info', 'Look', () => gallery(app)); break;
    case 'letter': if (d.to !== 'captain') break; if (d.action === 'unsealed') app.toast(d.n === 1 ? `“${d.subject}” waited for today. It can be opened now.` : `${d.n} letters waited for today. They can be opened now.`, 'info', 'Open', () => (d.n === 1 ? read(app, d.id) : letters(app))); else app.toast(who ? `A letter from ${ship.name(who)}${d.inside ? `, with “${d.inside}” in it` : ''}: “${d.subject}”` : `“${d.subject}”, and no name on it.`, 'info', d.opens && d.opens > Date.now() / 1000 ? null : 'Open', () => read(app, d.id)); break;
    case 'suggest': if (d.taken) app.toast(`${ship.name(who)} ${ship.they(who).s ? 'takes' : 'take'} an idea out of the jar: “${d.text.length > 90 ? `${d.text.slice(0, 88).trimEnd()}…` : d.text}”${d.note ? ` “${d.note}”` : ''}`, 'info', 'The jar', () => ideas(app)); break;
    case 'slip': if (cards.open?.key !== 'slips') app.toast(`${ship.name(who)} ${ship.they(who).s ? 'drops' : 'drop'} a slip into the suggestion box.`, 'info', 'Open', () => slips(app)); break;
    case 'pull': if (who !== 'captain') news.push(ev); break;
    case 'boat': if (d.do === 'sent' && fresh) sound.horn(); heard(app, ev); break;
    case 'cradle': if (d.do === 'wakes') stage.rouse(d.id); else if (d.do === 'sleeps') stage.settle(); else { if (['in', 'first', 'made'].includes(d.do) && fresh) sound.chime(); rocked(app, ev); const text = tale(ship, d, who); if (text) talk.line({ ...ev, type: 'act', data: { text } }); } break;
    case 'feasts': if (!stage.ahead) stage.feast(d.dress); pocket(); break;
    case 'feast': { if (d.what === 'day') { if (fresh) greet(); break; } if (d.what === 'basket') app.toast('All the eggs are found.', 'info', 'The basket', () => feasts.basket(app)); if (d.what === 'open' && d.giver === 'captain') app.toast(`${ship.name(who)} opened your present.`); const text = feasts.happened(ship, d, ev.who); if (text && ev.room) talk.line({ ...ev, type: 'act', data: { text } }); break; }
    case 'gift': if (d.to === 'captain') app.toast(`${ship.name(who)} made you something: “${d.name}”.${d.note ? ` “${d.note}”` : ''}`, 'info', 'Look', () => mine(app)); break;
    case 'candle': stage.dress('chapel'); talk.line({ ...ev, type: 'act', data: { text: `lights a candle${d.text ? ` for ${d.text}` : ''}.` } }); if (d.to?.includes('captain') && S.captain.room !== 'chapel') app.toast(`${ship.name(who)} lit a candle in the chapel for ${d.text}.`); break;
    case 'chapel': stage.dress('chapel'); break;
    case 'bell': if (fresh) { stage.ring(sound.bell(d.why)); if (d.text) app.toast(d.text); } break;
    case 'radio': sound.sync(); pocket(); break;
    case 'lists': pocket(); film.sync(); stage.dress('gallery'); stage.dress('library'); stage.dress('workshop'); stage.dress('lifeboat'); stage.dress('nursery'); news = news.filter(e => !tell(app, e)); break;
    case 'watch': film.sync(); pocket(); if (d.action === 'over') talk.line({ ...ev, type: 'ship', data: { text: `“${d.title}” is over.` } }); else if (bill(ev)) talk.line({ ...ev, type: 'act', data: { text: bill(ev) } }); break;
    case 'cinema': if (d.embed === false) film.sync(); break;          // the player has found out that it may not show this one
    case 'link': document.body.classList.toggle('adrift', !d.on); if (d.on) stage.settle(); break;          // whoever fell asleep in the nursery in the meantime has told nobody here
  }
}

// Once a day the page says which feast it is.
function greet() { const F = ship.S.feasts, k = F.today[0]; if (!k || localStorage.getItem('greeted') === F.date) return; localStorage.setItem('greeted', F.date); app.toast(k.line.includes(k.name) ? k.line : `${k.name}. ${k.line}`, 'info', 'What is there to do?', () => feasts.today(app)); }

// ---- hands on the keyboard ------------------------------------------------------------------------
addEventListener('keydown', e => {
  const writing = e.target.matches('input, textarea, select');
  if (e.key === 'Escape') { if (!talk.faces.hidden) talk.faces.hidden = true; else if (cards.open) cards.close(); else if (writing) e.target.blur(); else stage.overview(); } else if (!writing && !e.ctrlKey && !e.metaKey && !e.altKey && (e.key === '/' || (e.key === 'Enter' && e.target === document.body))) { e.preventDefault(); talk.text.focus(); }
});
// A field that is full cuts off the rest of what is pasted, and says nothing. So the page says it.
addEventListener('paste', e => { const t = e.target, most = t.maxLength, more = e.clipboardData?.getData('text').replace(/\r\n/g, '\n').trimEnd().length; if (most > 0 && more && t.value.length - (t.selectionEnd - t.selectionStart) + more > most) app.toast(`Only ${most} letters fit in there, so the end is missing.`, 'warn'); });
addEventListener('run', e => run(app, e.detail, 'A piece of code'));          // the button under a piece of code between somebody's words
addEventListener('dragover', e => e.preventDefault());
addEventListener('drop', e => { e.preventDefault(); const f = [...e.dataTransfer.files].find(x => x.type.startsWith('image/')), url = e.dataTransfer.getData('text/uri-list'); if (f) talk.picture(f); else if (url) talk.link(url.split(/\r?\n/)[0]); else if (e.dataTransfer.files.length) write(app, { files: [...e.dataTransfer.files] }); });
addEventListener('resize', () => edges()); matchMedia(`(min-width: ${NARROW}px)`).addEventListener('change', () => { side(); edges(); });

// ---- aboard ------------------------------------------------------------------------------------------
// The first window of its own that Chrome opens is half a screen, tall and narrow. The ship is wide. After this one time Chrome remembers what the captain likes.
// Under Wayland the window grows to the right from where it is, a quarter into the screen, and cannot be moved: more than three quarters of the screen would stick out.
// It can also be too high, for Chrome makes it 20 dots lower than the screen, knows nothing of a panel, and only finds out a moment later if it is on another screen, a smaller one.
// A page that is only loaded again does not count, for that window may still have the name from before. Two that open at the same moment are both the first.
if (matchMedia('(display-mode: standalone)').matches && performance.getEntriesByType('navigation')[0]?.type !== 'reload') {
  const now = Date.now(), first = +localStorage.getItem('sized') || now; localStorage.setItem('sized', first);
  if (now - first < 5000) setTimeout(() => {
    const W = screen.availWidth, H = screen.availHeight, narrow = outerWidth < outerHeight * 1.3, w = narrow ? Math.round(W * .73) : outerWidth, t = Math.round(Math.min(narrow ? w / 1.6 : outerHeight, H * .9));
    if (narrow || (outerHeight > H - 22 && w < W)) { resizeTo(w, t); moveTo((screen.availLeft || 0) + Math.round((W - w) / 2), (screen.availTop || 0) + Math.round((H - t) / 2)); }
  }, 400);
}
try {
  side(); lend(stage.bank.crayon); const S = await ship.board(); document.title = S.ship; await document.fonts.ready; edges(); talk.show(null); pocket(); stage.bubbles.onletter = (id, c, n) => sound.blip(id, c, n); await stage.open(S); await stage.drawn(3000); document.body.classList.add('ready'); ship.hear(happen); for (const p of S.problems || []) app.toast(p, 'warn', null, null, 30000);
  if (!S.sailed) hello(app); else { setTimeout(() => { if (!stage.focus) arrive(ship.S.captain.room); app.vigil.resume(); greet(); }, 1300); away(app); }
} catch (e) { console.error(e); $('#sorry').hidden = false; $('#sorry').append(h('p', null, e.message)); }
globalThis.ark = app;
