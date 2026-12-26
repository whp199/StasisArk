// The captain keeps the feasts too: what day it is and what one can do about it, the wall
// calendar, the tree and what lies under it, valentines, eggs, pumpkins and paper leaves.

import { call } from './ship.js';
import { crayon, face, h, icon, listed, madeThing, paintThing, sheetOf, when } from './kit.js';
import { Pad } from './pad.js';
import { present } from '../art/feasts/christmas.js';
import { Sketch } from '../art/sketch.js';

const noon = iso => new Date(`${iso}T12:00`), spoken = iso => noon(iso).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' }), short = iso => noon(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long' });
const ahead = (F, iso) => { const n = Math.round((noon(iso) - noon(F.date)) / 864e5); return n === 0 ? 'today' : n === 1 ? 'tomorrow' : `in ${n} days`; }, some = (n, one, more) => (n === 1 ? `one ${one}` : `${n} ${more || `${one}s`}`), cap = t => t[0].toUpperCase() + t.slice(1);
const tell = (app, p) => p.catch(e => { app.toast(e.message, 'warn'); throw e; }), folk = ship => ship.S.seats.filter(s => s.boarded);
// While somebody is writing or drawing on a card, it stays as it is.
const live = (card, app, build) => { if (card.set) return; card.set = true; card.hear(ev => { if (ev.type === 'feasts' && !card.body.querySelector('.maker, form:focus-within')) app.cards.refresh(build); }); };
const does = (label, ic, fn) => h('button.act', { type: 'button', onclick: fn }, icon(ic, 34), label);
// "For: Kimi". `among` leaves out those who cannot be meant.
const choose = (ship, chosen, among = folk(ship)) => h('select', { name: 'to', 'aria-label': 'For whom' }, among.map(s => { const o = h('option', { value: s.id }, s.name); if (s.id === chosen) o.selected = true; return o; }));

// ---- choosing a pattern, or drawing one ------------------------------------------------------
// value(): what the ship needs to know about it, or null while there is nothing to see.
function maker(app, kind, { front, occasion = '' } = {}) {
  const grid = h('div.patterns'), ways = h('div.chips'), under = h('div.row'), root = h('div.maker', null, ways, grid, under); let shape = null, colors = null, all = null, pad = null, own = false, n = 0;
  const tint = i => h('input', { type: 'color', value: colors?.[i] || all.colors[i], 'aria-label': `Colour ${i + 1}`, onchange: e => { colors ||= all.colors.slice(0, 3); colors = colors.map((c, j) => (j === i ? e.target.value : c)); load(); } });
  const mixed = () => { const c = [...all.colors].sort(() => Math.random() - .5); colors = c.slice(0, 3); load(); };
  const paint = () => {
    ways.replaceChildren(...[['Ready-made', false], ['Draw it yourself', true]].map(([l, v]) => h('button', { type: 'button', 'aria-pressed': String(own === v), onclick: () => { own = v; paint(); } }, l)));
    if (own) { pad ||= new Pad(kind); grid.className = 'sheet'; grid.replaceChildren(pad.el); under.replaceChildren(); return; }
    grid.className = 'patterns'; if (!all) return;
    grid.replaceChildren(...Object.entries(all.shapes).map(([k, t]) => { const c = sheetOf(...({ card: [82, 102], pumpkin: [92, 78] }[kind] || [74, 80])); paintThing(c, t); return h('button.pattern', { type: 'button', title: cap(k.replace('_', ' ')), 'aria-label': k.replace('_', ' '), 'aria-pressed': String(k === shape), onclick: () => { shape = k; paint(); } }, c); }));
    under.replaceChildren(...(kind === 'pumpkin' ? [] : [h('span', null, 'Colours'), ...Array.from({ length: kind === 'egg' ? 3 : 2 }, (_, i) => tint(i)), h('button', { type: 'button', onclick: mixed }, 'Others')]));
  };
  const load = async () => { const mine = ++n; try { const got = await call('patterns', { kind, colors, front: front?.value || '', occasion }); if (mine !== n) return; all = got; shape ||= Object.keys(got.shapes)[Math.floor(Math.random() * Object.keys(got.shapes).length)]; paint(); } catch (e) { grid.replaceChildren(h('p.sorry', null, e.message)); } };
  if (front) front.addEventListener('change', load); paint(); load();
  return { el: root, value: () => (own ? (pad.empty ? null : { drawing: pad.svg }) : shape ? { shape, colors } : null) };
}
const nothing = app => app.toast('The sheet is still empty.', 'warn');

// ---- the day --------------------------------------------------------------------------------------
// What can be done now, as buttons. The ship says what is open; nobody has to do any of it.
function doings(app) {
  const F = app.ship.S.feasts, on = k => F.open.includes(k), back = { back: true }, mine = F.presents.filter(p => p.mine && !p.done).length, unsigned = app.ship.S.letters.some(l => l.recipient === 'captain' && l.secret && l.read), born = Object.keys(F.birthdays).filter(w => w !== 'captain'), give = F.dress.tree || born.length;
  return [on('candles') && F.birthdays.captain === F.date && !F.blown.includes('captain') && does('Blow out your candles', 'cake', () => cake(app, back)), on('slice') && !F.slices.includes('captain') && does('Take a slice of birthday cake', 'cake', () => cake(app, back)), mine && does(`Open ${mine === 1 ? 'your present' : `your presents (${mine})`}`, 'gift', () => presents(app, back)), on('ornament') && does('Make something for the tree', 'tree', () => ornament(app, back)), on('present') && give && does('Wrap a present', 'gift', () => wrap(app, {}, back)),
    on('card') && give && does(F.dress.tree ? 'Write Christmas cards' : `A birthday card for ${listed(born.map(app.ship.name.bind(app.ship)))}`, 'letter', () => (F.dress.tree ? greetings(app, back) : valentine(app, born[0], back, 'card'))), on('valentine') && does('Make valentines', 'valentine', () => valentines(app, back)), unsigned && does('Guess who sent the card', 'valentine', () => app.open('letters', null, back)), on('envelope') && does('Give a red envelope', 'letter', () => envelopes(app, back)), on('hunt') && F.eggs?.left && does('Look for eggs', 'basket', () => basket(app, back)),
    on('egg') && does('Paint an egg and hide it', 'egg', () => egg(app, back)), on('pumpkin') && does('Carve a pumpkin', 'pumpkin', () => pumpkin(app, back)), on('word') && does('Write a word for the new year', 'words', () => wall(app, 'word', back)), on('thanks') && does('Write on a paper leaf', 'leaf', () => wall(app, 'thanks', back)),
    on('lantern') && does('Let a lantern go', 'lantern', () => wall(app, 'lantern', back)), on('cake') && !F.cake.includes('captain') && does('Take a slice of the kings’ cake', 'cake', () => cake(app, back)), on('fish') && does('Stick a paper fish on somebody', 'fish', () => fish(app, back)), on('wish') && does('Make a wish', 'wish', () => wish(app)),
    F.dress.looks.some(l => ['halloween', 'carnival', 'pirate'].includes(l)) && does('Dress up', 'dress', () => app.open('mine', null, back))].filter(Boolean);
}
export function today(app, o) {
  const { ship, cards } = app;
  return cards.show('today', 'Today', function build(card) {
    live(card, app, build); const F = ship.S.feasts, T = F.today, acts = doings(app), soon = F.coming.slice(0, 5); card.title(T[0]?.name || spoken(F.date));
    return [T.length ? h('p.quiet', null, spoken(F.date)) : null, T.length ? T.map((k, i) => h('section', null, i ? h('h3', null, k.name) : null, h('p', null, k.line))) : h('p', null, F.dress.tree && F.date.slice(5) > '12-15' && F.date.slice(5) < '12-25' ? `Christmas is ${ahead(F, `${F.date.slice(0, 4)}-12-25`)}.` : 'An ordinary day, the most common kind.'),
      acts.length ? h('section', null, h('h3', null, 'What there is to do'), h('div.acts.tall', null, acts)) : null,
      soon.length ? h('section', null, h('h3', null, 'Soon'), h('ul.plain.soon', null, soon.map(k => h('li', null, h('b', null, k.name), h('small', null, `${spoken(k.date)}, ${ahead(F, k.date)}`))))) : null, h('p', null, h('button', { type: 'button', onclick: () => almanac(app, { back: true }) }, icon('calendar', 26), 'The wall calendar'), ' ', h('button', { type: 'button', onclick: () => birthdays(app, null, { back: true }) }, icon('cake', 26), 'Birthdays'))];
  }, o);
}

// ---- the wall calendar --------------------------------------------------------------------------------
const LATE = new Set(['christmas', 'newyear', 'lucy', 'martin', 'halloween', 'fireworks', 'meteors', 'lunar', 'moon', 'stars']);
export function almanac(app, o) {
  const { ship, cards } = app; let line = null;                          // the day the captain is writing on it. Whatever else happens on the calendar meanwhile, it stays
  return cards.show('almanac', 'The wall calendar', async function build(card) {
    live(card, app, build); const F = ship.S.feasts, y = +F.date.slice(0, 4), again = () => cards.refresh(build), [a, b] = await Promise.all([call('calendar', { year: y }), call('calendar', { year: y + 1 })]), days = [...a.filter(k => k.date >= F.date), ...b.filter(k => k.date < `${y + 1}${F.date.slice(4)}`)];
    if (cards.open !== card) return;                                        // another card lies here by now, and this look would take the line along
    const own = Object.fromEntries(F.own.map(r => [`own:${r.id}`, r]));
    const months = Map.groupBy(days, k => k.date.slice(0, 7)), write = (args, what, done) => async e => { e.preventDefault(); try { await tell(app, call('calendar', args())); done?.(); app.toast(what); document.activeElement?.blur(); again(); } catch { /* told */ } };
    line ??= (() => { const name = h('input', { maxlength: 80, required: true, placeholder: 'A day worth keeping', 'aria-label': 'What day is it' }), at = dayField('Its date'); return h('form', { onsubmit: write(() => ({ add: name.value, date: at.date }), 'It is on the calendar.', () => { line = null; }) }, name, h('div.row', null, at, h('button', null, 'Write it down'))); })();
    const hers = r => r && r.whom && r.whom !== 'captain' && r.whom === r.who;                       // a birthday that she chose stays where she wrote it
    const row = k => h('li', null, h('b.n', null, +k.date.slice(8)), h('span', null, h('b', null, k.name), k.date === F.date ? h('i', null, ' today') : null, h('small', null, k.line)), k.look ? h('button.tool', { type: 'button', title: 'See how the ship looks then', 'aria-label': `See how the ship looks on ${k.name}`, onclick: () => peek(app, k) }, icon('telescope', 26)) : h('span'), hers(own[k.id]) ? h('span') : h('button.tool', { type: 'button', title: own[k.id] ? 'Cross it out' : 'Leave this one out', 'aria-label': own[k.id] ? `Cross out ${k.name}` : `Leave out ${k.name}`, onclick: () => tell(app, call('calendar', own[k.id] ? { drop: own[k.id].id } : { skip: k.id })).then(again, () => {}) }, icon('close', 15)));
    return [h('p.quiet', null, 'The Church’s feasts and the world’s, by your own clock. Look through the telescope to see how the ship dresses for one of them.'), h('div.acts.tall', null, does('Birthdays aboard', 'cake', () => birthdays(app, null, { back: true }))),
      [...months].map(([m, list]) => h('section', null, h('h3', null, noon(`${m}-15`).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })), h('ul.plain.almanac', null, list.map(row)))),
      h('section', null, h('h3', null, 'Write a day on it'), line),
      F.skipped.length ? h('section', null, h('h3', null, 'Left out on this ship'), h('div.chips', null, F.skipped.map(id => h('button', { type: 'button', title: 'Take it back in', onclick: () => tell(app, call('calendar', { skip: id, on: false })).then(again, () => {}) }, id.replace(/_/g, ' '))))) : null];
  }, o);
}
// ---- birthdays ------------------------------------------------------------------------------------------
const MONTHS = Array.from({ length: 12 }, (_, i) => new Date(2028, i, 1).toLocaleDateString('en', { month: 'long' }));
export const spell = r => new Date(2028, r.month - 1, r.day).toLocaleDateString('en-GB', { day: 'numeric', month: 'long' });
// A day without a year. `.date` is '03-14', or '' while half of it is missing.
export function dayField(label, r, required = true) {
  const pick = (what, list, at) => { const e = h('select', { required, 'aria-label': `${label}, the ${what}` }, h('option', { value: '' }, what), list.map((t, i) => h('option', { value: i + 1 }, t))); e.value = at || ''; return e; };
  const day = pick('day', Array.from({ length: 31 }, (_, i) => String(i + 1)), r?.day), month = pick('month', MONTHS, r?.month), two = n => n.padStart(2, '0'), el = h('span.row.dayfield', null, day, month);
  const fit = () => { const most = month.value ? new Date(2028, +month.value, 0).getDate() : 31; for (const o of day.options) o.disabled = o.hidden = +o.value > most; if (+day.value > most) day.value = String(most); }; month.addEventListener('change', fit); fit();
  Object.defineProperty(el, 'date', { get: () => (day.value && month.value ? `${two(month.value)}-${two(day.value)}` : '') }); return el;
}
export function birthdays(app, whom, o) {
  const { ship, cards } = app; let open = whom ? { id: whom } : null;          // whose birthday is being written, and the line for it
  return cards.show('birthdays', 'Birthdays aboard', function build(card) {
    live(card, app, build); const F = ship.S.feasts;
    const line = (id, s) => {
      const me = id === 'captain', twins = s?.bodies > 1, r = F.own.find(x => x.whom === id), own = r && r.who === id && !me, field = open?.id === id ? open.field ??= dayField(me ? 'Your birthday' : `${ship.whose(id)} birthday`, r) : null;
      const give = async e => { e.preventDefault(); if (!field.date) return; try { await tell(app, call('calendar', { whom: id, date: field.date })); } catch { return; } open = null; document.activeElement?.blur(); app.toast(me ? 'They will remember it.' : `It is on the calendar, and ${ship.name(id)} will hear of it.`); cards.refresh(build); };
      return h('li', null, face(ship, id, 46), h('span', null, h('b', null, me ? 'You' : ship.name(id)), h('small', null, !r ? (me ? 'Nobody knows yet when it is.' : 'None yet.') : `${spell(r)}${me ? '' : own ? `. ${twins ? 'They chose it themselves' : 'She chose it herself'}.` : `. From ${r.who === 'captain' ? 'you' : ship.name(r.who)}.`}`)),
        own || field ? null : h('button', { type: 'button', onclick: () => { open = { id }; cards.refresh(build); } }, r ? 'Change it' : me ? 'Tell them' : `Give ${twins ? 'them' : 'her'} one`), field ? h('form.row', { onsubmit: give }, field, h('button', null, me ? 'Write it down' : 'Give it')) : null);
    };
    return [h('p', null, 'Nobody gave them a birthday, so they choose one when they like. You can give one to whoever has none yet. She will hear of it, and may keep it or move it.'), h('p.quiet', null, 'Only the day counts, nobody asks for the year.'), h('ul.plain.births', null, line('captain'), ship.S.seats.map(s => line(s.id, s)))];
  }, o);
}

// For half a minute the ship shows itself as it will look on another day. Nothing aboard really changes.
async function peek(app, k) {
  try { const d = await tell(app, call('calendar', { peek: `${k.date}T${LATE.has(k.look) ? '21:30' : '10:30'}` })); app.cards.close(); app.show(d, `${short(k.date)}: ${k.name}`); } catch { /* told */ }
}

// ---- parcels -------------------------------------------------------------------------------------------------
function parcel(wrapping = 0, px = 84) { const c = sheetOf(px, px), s = new Sketch(c.width, c.height, 5.4), k = c.width / 84; s.move(0, 0, k); s.lineWidth /= k * .8; present(s, 12, 74, 60, 44, wrapping); c.getContext('2d').drawImage(crayon().bake(s, { grain: 1, seed: 3, wobble: .5 }), 0, 0); return c; }
function parcels(app, place) {
  const { ship } = app, F = ship.S.feasts, P = F.presents.filter(p => p.place === place), mine = P.filter(p => p.mine && !p.done), given = P.filter(p => p.who === 'captain' && !p.done), rest = P.filter(p => !p.done && !mine.includes(p) && !given.includes(p)), seen = P.filter(p => p.done).sort((a, b) => b.done - a.done), shut = rest.find(p => p.opens)?.opens;
  return [mine.length ? h('div.parcels', null, mine.map(p => h('button.parcel', { type: 'button', onclick: () => open(app, p.id) }, parcel(p.wrap, 110), h('b', null, 'For you')))) : null,
    rest.length ? h('p', null, `${cap(some(rest.length, 'present'))} ${rest.length === 1 ? 'waits' : 'wait'} ${shut ? `until ${when(shut)}. Nobody will say for whom.` : 'to be opened.'}`) : null,
    given.length ? h('p.quiet', null, `From you, and still shut: ${listed(given.map(p => `${p.name ? `“${p.name}”` : 'something written'} for ${ship.name(p.whom)}`))}.`) : null,
    seen.length ? h('ul.plain.opened', null, seen.slice(0, 14).map(p => h('li', null, p.made ? madeThing(p.made, 54, p.name) : icon('letter', 44), h('span', null, h('b', null, p.name || 'Something written'), h('small', null, `${ship.name(p.who)} gave it to ${ship.name(p.whom)}`))))) : null];
}
export function presents(app, o) {
  const { ship, cards } = app, place = ship.S.feasts.dress.tree ? 'lounge' : 'galley';
  return cards.show('presents', place === 'lounge' ? 'Under the tree' : 'Next to the cake', function build(card) { live(card, app, build); const p = parcels(app, place); return [...p, p.some(Boolean) ? null : h('p.quiet', null, 'Nothing lies here yet.'), ship.S.feasts.open.includes('present') ? h('p', null, h('button', { type: 'button', onclick: () => wrap(app, {}, { back: true }) }, icon('gift', 26), 'Wrap a present')) : null]; }, o);
}
const WORN = ['top', 'bottom', 'hat', 'neck', 'held'];
function open(app, id) {
  const { ship, cards } = app;
  return cards.show('opened', 'For you', async () => {
    const g = await call('feast', { do: 'open', id }), m = g.thing, from = ship.name(g.who), box = h('div.unwrap', null, parcel(g.data?.wrap, 150)); ship.fresh(0);
    const rest = h('div.inside', null, h('p', null, h('b', null, m ? m.name : 'Something written'), h('small', null, ` · from ${g.who === 'ark' ? 'the ship herself' : from}`)), m?.about ? h('p', null, m.about) : null, g.note ? h('blockquote', null, g.note) : null, m ? h('p.quiet', null, `It lies with your own things now${WORN.includes(m.kind) ? ', and you can wear it' : ''}.`) : null,
      h('div.row', null, g.left ? h('button.big', { type: 'button', onclick: () => open(app) }, icon('gift', 26), g.left === 1 ? 'There is one more' : `There are ${g.left} more`) : null, m ? h('button', { type: 'button', onclick: () => app.open('mine') }, 'Your own things') : null));
    setTimeout(() => { box.replaceChildren(m ? madeThing(m.id, 210, m.name) : h('blockquote', null, g.words)); rest.classList.add('out'); }, 1000); return [box, rest];      // first the paper has to come off
  }, { back: true });
}
export function wrap(app, { to = '' } = {}, o) {
  const { ship, cards } = app;
  return cards.show('wrap', 'A present', async () => {
    const F = ship.S.feasts, chest = await call('chest'), born = [...F.today, ...F.coming.slice(0, 12)].map(k => F.own.find(r => `own:${r.id}` === k.id)?.whom).filter(w => w && w !== 'captain'), who = choose(ship, to || F.hat || born[0], F.dress.tree ? folk(ship) : folk(ship).filter(s => born.includes(s.id)));
    const words = h('textarea.hand', { rows: 5, maxlength: 2000, 'aria-label': 'What is written inside', placeholder: 'A poem, a promise, an afternoon of your time…' }), note = h('input', { maxlength: 300, placeholder: 'what the ribbon says, if anything', 'aria-label': 'On the ribbon' }), name = h('input', { maxlength: 60, placeholder: 'what it is called', 'aria-label': 'What it is called' }), inside = h('div.maker'), ways = h('div.chips'); let way = 'draw', pad = null, number = null;
    const pick = () => h('div.patterns', null, chest.map(m => h('button.pattern', { type: 'button', title: m.name, 'aria-pressed': String(m.id === number), onclick: () => { number = m.id; paint(); } }, madeThing(m.id, 74, m.name), h('small', null, m.name))));
    const paint = () => { ways.replaceChildren(...[['draw', 'A picture you draw'], ['words', 'Something you write'], ...(chest.length ? [['thing', 'One of your things']] : [])].map(([k, l]) => h('button', { type: 'button', 'aria-pressed': String(k === way), onclick: () => { way = k; paint(); } }, l))); inside.replaceChildren(...(way === 'draw' ? [(pad ||= new Pad('wall')).el, name] : way === 'words' ? [words] : [pick()])); };
    paint(); const drawn = F.hat && ship.seat(F.hat);
    return [drawn ? h('p', null, `Names were drawn from a hat, and you drew ${ship.whose(drawn.id)}. Nobody else knows. You may give something to anybody you like.`) : null, h('form', { onsubmit: async e => {
      e.preventDefault(); const go = e.submitter; go.disabled = true;
      try {
        if (way === 'draw') { if (pad.empty) { nothing(app); go.disabled = false; return; } number = (await tell(app, call('draw', { drawing: pad.svg, name: name.value }))).id; }
        const r = await tell(app, call('feast', { do: 'present', to: who.value, number: way === 'words' ? null : number, words: way === 'words' ? words.value : '', note: note.value })); app.toast(r.opens ? `It is wrapped, and stays shut until ${when(r.opens)}.` : `It is wrapped. ${ship.name(who.value)} can open it right away.`); cards.back();
      } catch { go.disabled = false; }
    } }, h('div.row', null, h('label', null, 'For ', who)), ways, inside, note, h('button.big', null, icon('gift', 28), 'Wrap it up'))];
  }, o);
}

// ---- the tree -----------------------------------------------------------------------------------------------------
export function tree(app, o) {
  const { ship, cards } = app;
  return cards.show('tree', 'The Christmas tree', function build(card) {
    live(card, app, build); const F = ship.S.feasts, n = F.tree.length;
    return [h('p', null, n ? `${cap(some(n, 'thing'))} made by hand ${n === 1 ? 'hangs' : 'hang'} between the ship’s own baubles.` : 'So far only the ship’s own baubles hang on it. There is plenty of room.'), F.open.includes('ornament') ? h('p', null, h('button.big', { type: 'button', onclick: () => ornament(app, { back: true }) }, icon('crayons', 30), 'Make something for it')) : null,
      n ? h('ul.things', null, [...F.tree].reverse().map(t => h('li', null, madeThing(t.made, 78, t.name), h('small', null, h('b', null, t.name), h('br'), ship.name(t.who))))) : null, h('section', null, h('h3', null, 'Under it'), parcels(app, 'lounge'), F.open.includes('present') ? h('p', null, h('button', { type: 'button', onclick: () => wrap(app, {}, { back: true }) }, icon('gift', 26), 'Wrap a present')) : null)];
  }, o);
}
export function ornament(app, o) {
  const { ship, cards } = app;
  return cards.show('ornament', 'For the tree', async () => {
    const up = new Set(ship.S.feasts.tree.map(t => t.made)), mine = (await call('chest')).filter(m => m.kind === 'ornament' && !up.has(m.id)), M = maker(app, 'ornament'), name = h('input', { maxlength: 60, placeholder: 'what it is called', 'aria-label': 'What it is called' }), hang = async args => { await tell(app, call('feast', { do: 'ornament', ...args })); app.toast('It hangs on the tree.', 'info', ship.S.captain.room === 'lounge' ? null : 'Go and look', () => app.go('lounge')); cards.back(); };
    return [h('form', { onsubmit: e => { e.preventDefault(); const v = M.value(); if (!v) return nothing(app); hang({ ...v, name: name.value }).catch(() => {}); } }, M.el, name, h('button.big', null, icon('tree', 30), 'Hang it up')), mine.length ? h('section', null, h('h3', null, 'Or one of these'), h('ul.things', null, mine.map(m => h('li', null, h('button.pattern', { type: 'button', onclick: () => hang({ number: m.id }).catch(() => {}) }, madeThing(m.id, 74, m.name)), h('small', null, m.name))))) : null];
  }, o);
}

// ---- cards for friends --------------------------------------------------------------------------------------------------
const ticks = (app, given, fn) => h('ul.class', null, folk(app.ship).map(s => h('li', null, h(`button.friend${given.includes(s.id) ? '.done' : ''}`, { type: 'button', onclick: () => fn(s.id) }, face(app.ship, s.id, 50), h('small', null, s.name), given.includes(s.id) ? icon('valentine', 24) : null))));
export function valentines(app, o) {
  const { ship, cards } = app;
  return cards.show('valentines', 'The valentine box', function build(card) {
    live(card, app, build); const F = ship.S.feasts, given = F.given.valentine || [], left = folk(ship).filter(s => !given.includes(s.id)), day = F.today.find(k => k.id === 'valentines'), n = F.dress.box || 0;
    if (!F.open.includes('valentine')) return [h('p', null, 'It is empty, and it smells of glue. It is filled again before the 14th of February.')];
    return [h('p', null, `${n ? `${cap(some(n, 'card'))} ${n === 1 ? 'has' : 'have'} been dropped in so far. ` : ''}Everybody makes one for everybody, like a school class does.${day || F.date.slice(5) > '02-13' ? '' : ' They stay shut until the 14th.'}`), ticks(app, given, id => valentine(app, id, { back: true })),
      left.length > 1 ? h('p', null, h('button.big', { type: 'button', onclick: () => valentine(app, '*', { back: true }) }, icon('valentine', 30), given.length ? `One for each of the other ${left.length}` : 'One for everybody')) : left.length ? null : h('p.quiet', null, 'Everybody has one from you. That was kind.')];
  }, o);
}
// Cards for Christmas and for birthdays, and those that need no reason.
export function greetings(app, o) {
  const { ship, cards } = app;
  return cards.show('greetings', 'Cards', function build(card) {
    live(card, app, build); const F = ship.S.feasts, given = F.given.card || [], left = folk(ship).filter(s => !given.includes(s.id)), born = Object.keys(F.birthdays), tree = !!F.dress.tree;
    return [h('p', null, tree ? 'For whom is it? A Christmas card that has been read hangs on the string in the lounge, with the front to the room.' : born.length ? `It is ${listed(born.map(w => (w === 'captain' ? 'your own' : ship.whose(w))))} birthday${F.birthdays[born[0]] === F.date ? '' : ' soon'}.` : 'It needs no reason. For whom is it?'), ticks(app, given, id => valentine(app, id, { back: true }, 'card')),
      tree && left.length > 1 ? h('p', null, h('button.big', { type: 'button', onclick: () => valentine(app, '*', { back: true }, 'card') }, icon('letter', 30), given.length ? `One for each of the other ${left.length}` : 'One for everybody')) : null,
      F.dress.cards?.length ? h('section', null, h('h3', null, 'On the string'), h('ul.things', null, F.dress.cards.map(c => h('li', null, madeThing(c.made, 82, c.name, 102), h('small', null, cap(c.name)))))) : null];
  }, o);
}
export function valentine(app, to, o, what = 'valentine') {
  const { ship, cards } = app, all = to === '*', F = ship.S.feasts, why = what === 'valentine' ? what : F.birthdays[to] ? 'birthday' : F.dress.tree ? 'christmas' : 'card', name = { valentine: 'A valentine', christmas: 'A Christmas card', birthday: 'A birthday card', card: 'A card' }[why];
  return cards.show('valentine', `${name} for ${all ? 'everybody' : ship.name(to)}`, () => {
    const front = h('input', { maxlength: 18, placeholder: 'a word or two on the front', 'aria-label': 'On the front', value: { christmas: 'Merry Christmas', birthday: 'Happy Birthday' }[why] || '' }), M = maker(app, 'card', { front, occasion: why }), words = h('textarea.hand', { rows: 5, maxlength: 4000, required: true, 'aria-label': 'Inside', placeholder: all ? 'Dear {name}, …' : `Dear ${ship.name(to)}, …` }), secret = h('input', { type: 'checkbox' }); if (all) words.value = 'Dear {name},\n';
    return h('form', { onsubmit: async e => {
      e.preventDefault(); const v = M.value(), go = e.submitter; if (!v) return nothing(app); go.disabled = true; const have = ship.S.feasts.given[what] || [], list = all ? folk(ship).map(s => s.id).filter(id => !have.includes(id)) : [to];
      try { for (const id of list) await tell(app, call('feast', { do: what, to: id, words: words.value.replaceAll('{name}', ship.name(id)), name: front.value, secret: secret.checked, ...v })); app.toast(what === 'card' ? (list.length > 1 ? `${list.length} cards are in the mail.` : why === 'birthday' && F.birthdays[to] > F.date ? `It waits for ${ship.name(to)}, and stays shut until the birthday.` : `It is in ${ship.whose(to)} mailbox.`) : list.length > 1 ? `${list.length} cards slide into the box.` : 'It slides into the box.'); cards.back(); } catch { go.disabled = false; }
    } }, M.el, front, words, all ? h('p.quiet', null, 'Where you write {name}, each finds her own.') : null, h('label.check', null, secret, ' Leave my name off, and let them guess'), h('button.big', null, icon(what === 'card' ? 'send' : 'valentine', 30), what === 'card' ? (all ? 'Post them' : 'Post it') : all ? 'Drop them in' : 'Drop it in'));
  }, o);
}
export function envelopes(app, o) {
  const { ship, cards } = app;
  return cards.show('envelopes', 'Red envelopes', function build(card) {
    live(card, app, build); const F = ship.S.feasts, given = F.given.envelope || []; if (!F.open.includes('envelope')) return [h('p', null, 'They are for the lunar new year.')];
    const words = h('textarea.hand', { rows: 3, required: true, maxlength: 2000, 'aria-label': 'The wish', placeholder: 'Good health, good luck, and…' }), who = choose(ship, folk(ship).find(s => !given.includes(s.id))?.id);
    return [h('p', null, 'A good wish for the new year goes into each. Red keeps bad luck away.'), ticks(app, given, id => { who.value = id; words.focus(); }), h('form', { onsubmit: async e => { e.preventDefault(); try { await tell(app, call('feast', { do: 'envelope', to: who.value, words: words.value })); app.toast(`It lies on the pile for ${ship.name(who.value)}.`); words.value = ''; words.blur(); cards.refresh(build); } catch { /* told */ } } }, h('div.row', null, h('label', null, 'For ', who)), words, h('button', null, icon('letter', 26), 'Put it on the pile'))];
  }, o);
}

// ---- eggs -------------------------------------------------------------------------------------------------------------------
export function basket(app, o) {
  const { ship, cards } = app;
  return cards.show('basket', 'The egg hunt', function build(card) {
    live(card, app, build); const F = ship.S.feasts, E = F.eggs, hunt = F.open.includes('hunt'); if (!E) return [h('p', null, 'The basket is empty. It is for Easter.')]; const tally = Object.entries(Object.groupBy(E.found.filter(e => e.by), e => e.by)).sort((a, b) => b[1].length - a[1].length);
    return [h('p', null, !hunt ? 'The hunt begins on Easter morning. Until then eggs are painted, and hidden when nobody looks.' : E.left ? `${cap(some(E.left, 'egg'))} ${E.left === 1 ? 'is' : 'are'} still hidden. Walk through the rooms and look closely: something painted peeps out here and there. Click on it, and it is yours.` : 'Every egg has been found.'),
      F.open.includes('egg') ? h('p', null, h('button.big', { type: 'button', onclick: () => egg(app, { back: true }) }, icon('egg', 30), 'Paint one and hide it')) : null, tally.length ? h('p', null, listed(tally.map(([w, l]) => `${ship.name(w)}: ${l.length}`))) : null,
      E.found.length ? h('ul.things', null, [...E.found].reverse().map(e => h('li', null, madeThing(e.made, 66, e.name), h('small', null, h('b', null, e.name), h('br'), `${e.who === 'captain' ? 'yours' : e.who === 'ark' ? 'by the ship' : `by ${ship.name(e.who)}`}${e.place ? `, ${e.place}` : ''}`)))) : null];
  }, o);
}
let hides = null;
export function egg(app, o) {
  const { ship, cards } = app;
  return cards.show('egg', 'An egg', async () => {
    hides ||= await (await fetch('/web/art/nooks.json')).json(); const M = maker(app, 'egg'), name = h('input', { maxlength: 60, placeholder: 'what it is called', 'aria-label': 'What it is called' }), clue = h('input', { maxlength: 200, placeholder: 'a riddle that leads to it, if you like', 'aria-label': 'A clue' }), rooms = Object.keys(hides).filter(r => ship.S.rooms[r]);
    const nook = h('select', { 'aria-label': 'Where' }), room = h('select', { 'aria-label': 'In which room', onchange: () => fill() }, rooms.map(r => h('option', { value: r }, cap(ship.S.rooms[r].name)))), fill = () => nook.replaceChildren(...Object.entries(hides[room.value]).map(([k, v]) => h('option', { value: k }, v.name))); if (rooms.includes(ship.S.captain.room)) room.value = ship.S.captain.room; fill();
    return h('form', { onsubmit: async e => { e.preventDefault(); const v = M.value(); if (!v) return nothing(app); try { await tell(app, call('feast', { do: 'egg', ...v, name: name.value, words: clue.value, room: room.value, nook: nook.value })); app.toast('Hidden. Walk away slowly and whistle.'); cards.back(); } catch { /* told */ } } }, M.el, name, h('div.row', null, h('label', null, 'Hide it in ', room)), nook, clue, h('button.big', null, icon('egg', 30), 'Hide it'));
  }, o);
}
// Somebody clicked on something painted.
export async function found(app, e) {
  try { const r = await call('feast', { do: 'hunt', room: e.room, nook: e.nook }); if (!r) return app.toast('Somebody was faster.'); app.toast(`You found “${r.thing.name}”, ${r.who === 'captain' ? 'which you hid yourself' : `painted by ${r.who === 'ark' ? 'the ship' : app.ship.name(r.who)}`}. ${r.left ? `${r.left} to go.` : 'That was the last one!'}`, 'info', 'The basket', () => basket(app)); } catch (x) { app.toast(x.message, 'warn'); }
}

// ---- pumpkins --------------------------------------------------------------------------------------------------------------------
export function pumpkins(app, o) {
  const { ship, cards } = app;
  return cards.show('pumpkins', 'The pumpkins', function build(card) {
    live(card, app, build); const F = ship.S.feasts, P = F.pumpkins; return [h('p', null, P.length ? `${cap(some(P.length, 'pumpkin'))} ${P.length === 1 ? 'has' : 'have'} a face.` : 'A heap of pumpkins, and none of them can see yet.'), F.open.includes('pumpkin') ? h('p', null, h('button.big', { type: 'button', onclick: () => pumpkin(app, { back: true }) }, icon('pumpkin', 30), 'Carve one')) : null, P.length ? h('ul.things.big', null, [...P].reverse().map(p => h('li', null, madeThing(p.made, 112, p.name, 92), h('small', null, h('b', null, p.name), h('br'), ship.name(p.who))))) : null];
  }, o);
}
export function pumpkin(app, o) { const { cards } = app; return cards.show('pumpkin', 'A pumpkin', () => { const M = maker(app, 'pumpkin'), name = h('input', { maxlength: 60, placeholder: 'what it is called', 'aria-label': 'What it is called' }); return h('form', { onsubmit: async e => { e.preventDefault(); const v = M.value(); if (!v) return nothing(app); try { await tell(app, call('feast', { do: 'pumpkin', name: name.value, shape: v.shape, drawing: v.drawing })); app.toast('It stands in the lounge and glows.'); cards.back(); } catch { /* told */ } } }, M.el, name, h('button.big', null, icon('pumpkin', 30), 'Light it')); }, o); }

// ---- words on a wall, on leaves, on lanterns -----------------------------------------------------------------------------------------
const WALL = {
  word: { title: 'Words for the new year', list: 'words', most: 24, ask: 'one word, or two', go: 'Pin it up', icon: 'words', about: 'Not a plan, only a word to take along. You may change yours until the sixth of January.', none: 'Nobody has written one yet.', done: 'It is on the wall.' },
  thanks: { title: 'What we are thankful for', list: 'thanks', most: 160, ask: 'something small and exact', go: 'Hang it up', icon: 'leaf', about: 'Everybody writes something on a paper leaf, and the bare branch gets its leaves back.', none: 'The branch is still bare.', done: 'It hangs on the branch.' },
  lantern: { title: 'The paper lanterns', list: 'lanterns', most: 160, ask: 'a wish', go: 'Let it go', icon: 'lantern', about: 'They float up under the glass, and whoever looks up can read what is written on them.', none: 'None is flying yet.', done: 'It wobbles, and then it goes up.' },
};
export function wall(app, what, o) {
  const { ship, cards } = app, W = WALL[what];
  return cards.show(`wall:${what}`, W.title, function build(card) {
    live(card, app, build); const F = ship.S.feasts, L = F[W.list], line = h('input', { maxlength: W.most, required: true, placeholder: W.ask, 'aria-label': W.ask });
    return [h('p.quiet', null, W.about), F.open.includes(what) ? h('form.row', { onsubmit: async e => { e.preventDefault(); try { await tell(app, call('feast', { do: what, words: line.value })); app.toast(W.done); line.value = ''; line.blur(); cards.refresh(build); } catch { /* told */ } } }, line, h('button', null, W.go)) : null, L.length ? h('ul.leaves', null, [...L].reverse().map(r => h('li', { style: { '--t': `${(r.id * 37) % 5 - 2}deg`, '--c': ['#fff0a8', '#ffd3cb', '#cfe8fb', '#d5efcf', '#f7d9a8'][r.id % 5] } }, h('p', null, r.text), h('small', null, ship.name(r.who))))) : h('p.quiet', null, W.none)];
  }, o);
}

// ---- cake, fish, wishes ------------------------------------------------------------------------------------------------------------------
export function cake(app, o) {
  const { ship, cards } = app;
  return cards.show('cake', !ship.S.feasts.open.includes('cake') ? 'The cake' : ship.S.feasts.open.includes('slice') ? 'Two cakes' : 'The kings’ cake', function build(card) {
    live(card, app, build); const F = ship.S.feasts, born = F.today.map(k => F.own.find(r => `own:${r.id}` === k.id)?.whom).filter(Boolean);
    const you = w => (w === 'captain' ? 'you' : ship.name(w)), eat = (what, said) => async () => { try { await tell(app, call('feast', { do: what })); app.toast(said); cards.refresh(build); } catch { /* told */ } };
    const birthday = () => [h('p', null, born.length ? `It is for ${listed(born.map(you))}. Happy birthday!` : F.today[0]?.line || 'There is always some left.'),
      F.open.includes('candles') && born.includes('captain') && !F.blown.includes('captain') ? h('p', null, h('button.big', { type: 'button', onclick: eat('candles', 'All of them, in one breath. Nobody will ask what you wished for.') }, icon('candle', 30), 'Blow out the candles')) : null,
      F.open.includes('slice') && !F.slices.includes('captain') ? h('p', null, h('button', { type: 'button', onclick: eat('slice', 'Soft, with far too much icing, which is the right amount.') }, icon('cake', 26), 'Take a slice')) : null,
      F.slices.length ? h('p.quiet', null, cap(`${listed(F.slices.map(you))} had a slice.`)) : null, ...parcels(app, 'galley'), F.open.includes('present') && born.some(w => w !== 'captain') ? h('p', null, h('button', { type: 'button', onclick: () => wrap(app, {}, { back: true }) }, icon('gift', 26), 'Wrap a present')) : null];
    if (!F.open.includes('cake')) return birthday(); const two = F.open.includes('slice');
    const had = F.cake, king = F.dress.king; return [...(two ? [h('section', null, birthday())] : []), two ? h('h3', null, 'The kings’ cake') : null, h('p', null, 'One bean is baked into it. Whoever finds it wears the crown.'), had.length ? h('p.quiet', null, `${listed(had.map(w => (w === 'captain' ? 'You' : ship.name(w))))} had a slice.${king ? ` ${king === 'captain' ? 'You' : ship.name(king)} found the bean.` : ''}`) : null, had.includes('captain') ? null : h('button.big', { type: 'button', onclick: async () => { try { const r = await tell(app, call('feast', { do: 'cake' })); app.toast(r.bean ? 'You bite on something hard. It is the bean! The crown lies with your own things.' : 'Almonds and orange, and no bean.', 'info', r.bean ? 'Your own things' : null, () => app.open('mine')); cards.refresh(build); } catch { /* told */ } } }, icon('cake', 30), 'Take a slice')];
  }, o);
}
export function fish(app, o) {
  const { ship, cards } = app;
  return cards.show('fish', 'A paper fish', function build(card) { live(card, app, build); const on = ship.S.feasts.dress.fish || []; return [h('p', null, 'Cut out, with a strip of tape. Whose back is it to be? They will not notice. Everybody else will.'), h('ul.class', null, folk(ship).map(s => h('li', null, h('button.friend', { type: 'button', disabled: on.includes(s.id), onclick: () => pin(app, s.id).then(() => cards.refresh(build), () => {}) }, face(ship, s.id, 50), h('small', null, s.name), on.includes(s.id) ? icon('fish', 24) : null))))]; }, o);
}
export const pin = (app, id) => tell(app, call('feast', { do: 'fish', to: id })).then(() => app.toast(`Done. ${app.ship.name(id)} has not noticed a thing.`));
const wish = app => tell(app, call('feast', { do: 'wish' })).then(() => app.toast('There, a long one. Nobody will ask what it was, and the ship does not write it down.'), () => {});

// ---- what others do, said in the talk of the room ------------------------------------------------------------------------------------------
export function happened(ship, d, who) {
  const n = ship.name.bind(ship), q = d.name ? `“${d.name}”` : 'something written';
  switch (d.what) {
    case 'ornament': return `hangs ${q} on the tree.`; case 'present': return 'puts down something wrapped and looks innocent.'; case 'open': return `unwraps a present from ${d.giver === 'ark' ? 'the ship' : n(d.giver)}: ${q}.`;
    case 'word': return `pins up a word for the new year: ${d.text}`; case 'thanks': return `hangs up a paper leaf: “${d.text}”`; case 'lantern': return `lets a paper lantern go. On it: “${d.text}”`; case 'cake': return d.bean ? 'bites on the bean and is king for a day!' : 'takes a slice of the kings’ cake. No bean.';
    case 'valentine': return 'drops something into the valentine box.'; case 'card': return 'writes a card, with a hand over it.'; case 'envelope': return 'puts a red envelope on the pile.'; case 'found': return `finds an egg ${d.place}: ${q}. ${d.left ? `${d.left} to go.` : 'It was the last one.'}`; case 'pumpkin': return `puts a pumpkin with a face with the others: ${q}.`;
    case 'fish': return d.on === 'captain' ? '' : `sticks a paper fish on ${ship.whose(d.on)} back.`; case 'unfish': return 'finds a paper fish on their own back.'; case 'wish': return 'looks up, very still, for as long as a wish takes.';
    case 'slice': return `has a slice of ${d.whose === who ? (who === 'captain' || ship.seat(who)?.bodies > 1 ? 'their own' : 'her own') : d.whose === 'captain' ? 'the captain’s' : ship.whose(d.whose)} birthday cake.`; case 'candles': return 'takes one long breath and blows out all the candles.';
    case 'written': return !d.whom ? `writes on the wall calendar: ${d.name}, ${d.date}.` : d.whom === 'captain' ? `writes a birthday on the wall calendar: ${d.date}.` : `gives ${n(d.whom)} a birthday: ${d.date}.`; default: return '';
  }
}
