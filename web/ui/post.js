// Everything on paper: letters, the idea jar, the suggestion box, the project board, the fridge, the table and what people found.

import { call } from './ship.js';
import { clock, face, h, icon, link, listed, madeThing, once, rich, when } from './kit.js';
import { FILM } from './film.js';
import { theirs, yours } from './harbour.js';
import { Pad } from './pad.js';
import { run, runnable } from './play.js';

const cap = s => s[0].toUpperCase() + s.slice(1);

const said = (app, p) => p.catch(e => app.toast(e.message, 'warn')), nameless = 'somebody who did not sign';
const crew = (ship, first, chosen, all) => h('select', { name: 'to' }, first ? h('option', { value: '' }, first) : null, ship.S.seats.map(s => { const o = h('option', { value: s.id }, s.name); if (s.id === chosen) o.selected = true; return o; }), all ? h('option', { value: '*', selected: chosen === '*' }, 'everybody') : null);
// The captain's letter to everybody is one in each mailbox, and is told as one: `round` finds the others, `those` names whoever got it.
export const round = (ls, l) => (l.sender === 'captain' ? ls.filter(x => x.sender === 'captain' && x.subject === l.subject && Math.abs(x.ts - l.ts) < 60) : [l]);
export const those = (ship, ls) => (ls.length > 1 && ship.S.seats.every(s => ls.some(l => l.recipient === s.id)) ? 'everybody' : listed(ls.map(l => ship.name(l.recipient))));
const relist = (card, app, build) => card.hear(ev => { if (ev.type === 'lists' && !card.body.contains(document.activeElement?.closest('form'))) app.cards.refresh(build); });

// A card shows the newest of its kind. This button brings the next ones, as often as there are any. `put` lays them down.
export function older(app, what, had, n, put, more) {
  if (had.length < n) return null; const seen = new Set(had.map(x => x.id)); let at = Math.min(...seen);
  const b = h('button', { type: 'button', onclick: async () => { b.disabled = true; try { const next = await call('older', { what, before: at, ...more }); put(next.filter(x => !seen.has(x.id))); at = Math.min(at, ...next.map(x => x.id)); b.hidden = next.length < n; } catch (e) { app.toast(e.message, 'warn'); } finally { b.disabled = false; } } }, 'Older ones'); return h('p', null, b);
}

// ---- what hangs in the gallery, wherever it is shown ---------------------------------------
export const shown = w => (w.thumb ? h('img', { src: `/thumb/${w.id}?${Math.round(w.ts)}`, alt: '', loading: 'lazy' }) : icon(w.wrapped ? 'letter' : 'frame', 70));
export const starBadge = on => (on ? h('i.star', { title: 'Captain’s star for the Life Boat', 'aria-label': 'Starred for the Life Boat' }, '★') : null);
export const paintStar = (btn, on, kind = 'piece') => { btn.setAttribute('aria-pressed', String(!!on)); btn.setAttribute('title', on ? 'Remove your Captain’s star' : `Nominate this ${kind} for the Life Boat`); btn.replaceChildren(icon(on ? 'star' : 'starOff', 24), on ? 'Starred for the Life Boat' : 'Captain’s star'); };
export const framed = (app, w, sign, starred) => h('li', null, h('button.frame', { type: 'button', 'data-key': `work ${w.id}`, 'aria-label': w.title, onclick: once(() => app.open('work', w.id, { back: true })) }, shown(w), starBadge(!w.wrapped && (starred ?? w.starred)), sign), h('b', null, w.title), h('small', null, `${app.ship.name(w.who)}, ${when(w.ts)}${w.signed ? ` · ${w.signed} in the guestbook` : ''}`));
// Of a project that one in front which is called like it, and then the newest.
export const foremost = (p, all) => { const main = w => !w.wrapped && w.title.trim().toLowerCase() === p.title.trim().toLowerCase(); return [...all].sort((a, b) => main(b) - main(a) || b.ts - a.ts); };

// ---- letters ------------------------------------------------------------------------
export function letters(app, o) {
  const { ship, cards } = app;
  return cards.show('letters', 'Letters', async function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); } const now = Date.now() / 1000, L = ship.S.letters, fresh = l => !l.read && !(l.opens > now); let all = L; const mailed = ls => ls.filter(l => l.sender === 'captain' && round(all, l)[0] === l), sent = mailed(L);
    const mine = L.filter(l => l.recipient === 'captain').sort((a, b) => fresh(b) - fresh(a));          // one that was written in March for today lies on top as well
    const row = l => { const shut = l.recipient === 'captain' && l.opens > now, who = l.recipient === 'captain' ? l.sender : l.recipient; return h('li', null, h(`button.envelope${l.recipient === 'captain' && !l.read && !shut ? '.new' : ''}`, { type: 'button', disabled: shut, onclick: () => read(app, l.id, { back: true }) }, face(ship, round(all, l).length > 1 ? 'ark' : who), h('span', null, h('b', null, l.subject), h('small', null, `${l.recipient === 'captain' ? `from ${who ? ship.name(who) : nameless}` : `to ${those(ship, round(all, l))}`}, ${when(l.ts)}${shut ? `. Stays shut until ${when(l.opens)}` : ''}${l.inside ? '. With something in it' : ''}`)), icon(shut ? 'moon' : l.card ? 'valentine' : l.inside ? 'clip' : 'letter', 28))); };
    const ours = h('ul.plain', null, mine.map(row)), theirs = h('ul.plain', null, sent.map(row));
    return [h('p.row', null, h('button.big', { type: 'button', onclick: () => write(app, {}, { back: true }) }, icon('pen', 26), 'Write a letter'), h('button', { type: 'button', onclick: () => app.open('cards', null, { back: true }) }, icon('valentine', 26), 'Make a card'), ship.S.slips !== undefined ? h('button', { type: 'button', onclick: () => slips(app, { back: true }) }, icon('slips', 26), `The suggestion box${ship.S.slips ? `, ${ship.S.slips} new` : ''}`) : null), mine.length ? ours : h('p.quiet', null, 'Your letter rack is empty.'), sent.length ? h('details', null, h('summary', null, 'Letters you wrote'), theirs) : null, older(app, 'letters', L.filter(l => l.read || l.sender === 'captain'), 40, next => { const more = next.filter(l => !L.some(x => x.id === l.id)); all = [...all, ...more]; ours.append(...more.filter(l => l.recipient === 'captain').map(row)); theirs.append(...mailed(more).map(row)); })];
  }, o);
}
export function read(app, id, o) {
  const { ship, cards } = app;
  return cards.show(`letter:${id}`, 'A letter', async card => { const l = await call('open_letter', { id }); ship.fresh(0); card.title(l.subject); const who = l.sender === 'captain' ? l.recipient : l.sender, all = round(ship.S.letters, l), guess = who ? null : crew(ship);
    return [l.card ? h('div.front', null, madeThing(l.card, 224, 'The front of the card', 276)) : null, h('div.letter', null, h('small', null, `${when(l.ts)} · ${l.sender === 'captain' ? `to ${those(ship, all.length ? all : [l])}` : `from ${who ? ship.name(who) : nameless}`}`), rich(l.body)), l.inside ? enclosure(app, l, who) : null,
      guess ? h('form.row', { onsubmit: async e => { e.preventDefault(); try { const r = await call('feast', { do: 'guess', number: id, to: guess.value }), n = ship.name(guess.value); app.toast(r.right ? `It was ${n}!` : `${n} says no, and it does not look like a fib.`); if (r.right) { ship.fresh(0); card.again(); } } catch (x) { app.toast(x.message, 'warn'); } } }, h('label', null, 'Who was it?'), guess, h('button', null, 'Guess')) : null,
      ship.seat(who) ? h('p', null, h('button', { type: 'button', onclick: () => write(app, { to: all.length > 1 ? '*' : who, subject: /^re: /i.test(l.subject) ? l.subject : `Re: ${l.subject}` }, { back: true }) }, icon('pen', 22), l.sender === 'captain' ? 'Write another' : 'Write back')) : null]; }, o);
}
// What lay in the letter. It can be looked through here, as text, and saved.
const size = n => (n < 1000 ? `${n} bytes` : n < 1e6 ? `${Math.round(n / 1000)} KB` : `${(n / 1e6).toFixed(1)} MB`);
function enclosure(app, l, who) {
  const it = l.inside, src = `/enclosed/${l.id}`, text = h('pre.work', { hidden: true, tabindex: 0 }), pic = !it.folder && /\.(png|jpe?g|webp|gif)$/i.test(it.name), sound = !it.folder && /\.(mp3|ogg|wav|flac|opus)$/i.test(it.name);
  const look = async (name, b) => { if (!text.hidden && text.dataset.name === name) { text.hidden = true; return; } try { text.textContent = (await call('enclosed', { id: l.id, name })).text || '(empty)'; text.dataset.name = name; text.hidden = false; b.closest('li')?.append(text); } catch (e) { app.toast(e.message, 'warn'); } };
  return h('section.enclosed', null, h('h3', null, it.folder ? `In it: ${it.name}` : 'In it'), pic ? h('img.print2', { src, alt: it.name }) : sound ? h('audio', { src, controls: true }) : null,
    h('p.row', null, h('a.button', { href: src, download: '' }, icon('gift', 26), it.folder ? 'Save it as a zip' : `Save ${it.name}`), h('small', null, ` ${it.folder ? `${it.files} file${it.files === 1 ? '' : 's'}, ` : ''}${size(it.bytes)}`)),
    runnable(it.runs, name => run(app, { letter: l.id, name }, name)), pic || sound ? null : it.folder ? h('details', { open: it.list.length < 14 }, h('summary', null, 'Look inside'), h('ul.plain.files', null, it.list.map(f => h('li', null, h('button.plain2', { type: 'button', onclick: e => look(f.name, e.currentTarget) }, f.name), h('small', null, ` ${size(f.bytes)}`)))), it.files > it.list.length ? h('p.quiet', null, `And ${it.files - it.list.length} more.`) : null) : h('ul.plain.files', null, h('li', null, h('button.plain2', { type: 'button', onclick: e => look(it.name, e.currentTarget) }, 'Read it here'))),
    h('p.quiet', null, it.program && l.sender !== 'captain' ? `${app.ship.name(who)} made this in a box of ${app.ship.seat(who)?.bodies > 1 ? 'their' : 'her'} own. ${it.runs?.length ? 'The button runs it in a sealed computer of its own. ' : ''}On your computer, outside of the ship, a program may do whatever you may, so look through it before you run it there. ` : '', 'It lies in ', h('code', null, it.at)));
}
const carry = f => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok({ name: f.webkitRelativePath || f.name, data: r.result.slice(r.result.indexOf(',') + 1) }); r.onerror = () => no(new Error(`${f.name} could not be read. If it is a folder, put it in with “A whole folder”.`)); r.readAsDataURL(f); });
export function write(app, { to, subject = '', files = [] } = {}, o) {
  const { ship, cards } = app, slot = `letter:${to || ''}`;                    // what is written and not posted lies here until it is
  return cards.show('write', 'A letter', () => {
    const old = JSON.parse(localStorage.getItem(slot) || '{}'), keep = e => { const f = e.currentTarget.elements; if (f.body.value.trim()) localStorage.setItem(slot, JSON.stringify({ to: f.to.value, subject: f.subject.value, body: f.body.value })); else localStorage.removeItem(slot); };
    const body = h('textarea.hand', { name: 'body', rows: 9, required: true, 'aria-label': 'Your letter', placeholder: 'Dear…' }), later = h('input', { type: 'datetime-local', name: 'opens' }), more = h('input', { type: 'file', multiple: true, hidden: true }), whole = h('input', { type: 'file', webkitdirectory: '', hidden: true }), names = h('small', { role: 'status' }), pick = (text, input) => h('button', { type: 'button', onclick: () => input.click() }, text); let inside = [...files]; const sent = new Set();          // who has hers already, if the line drops on the way round
    const listed2 = () => { names.textContent = whole.files.length && inside.length ? `${inside.length} file${inside.length === 1 ? '' : 's'}, ${size(inside.reduce((n, f) => n + f.size, 0))}` : inside.length > 1 || (inside.length && !more.files.length) ? inside.map(f => `${f.name}, ${size(f.size)}`).join(' · ') : inside.length ? size(inside[0].size) : ''; }; more.addEventListener('change', () => { inside = [...more.files]; whole.value = ''; listed2(); }); whole.addEventListener('change', () => { inside = [...whole.files].filter(f => !/\/(node_modules|__pycache__|\.[^/]*)(\/|$)/.test(f.webkitRelativePath)); more.value = ''; listed2(); if (!inside.length && whole.files.length) names.textContent = 'There is nothing in that folder that could go in a letter.'; }); listed2();
    body.value = old.body || '';
    return h('form.letter', { oninput: keep, onsubmit: async e => { e.preventDefault(); const f = new FormData(e.target), left = f.get('to') === '*' ? ship.S.seats.map(s => s.id).filter(id => !sent.has(id)) : [f.get('to')], go = e.submitter; go.disabled = true; try { if (inside.reduce((n, f) => n + f.size, 0) > 8 << 20) throw new Error('8 megabytes is the most that fits into a letter.'); const files = inside.length ? await Promise.all(inside.map(carry)) : null; const drop = async id => { await call('letter', { to: id, subject: f.get('subject'), body: f.get('body'), opens: f.get('opens') || null, files }); sent.add(id); }; if (files) for (const id of left) await drop(id); else await Promise.all(left.map(drop)); localStorage.removeItem(slot); app.toast(left.length > 1 ? `There is one in each of ${left.length} mailboxes.` : `Your letter is in ${ship.whose(left[0])} mailbox.`); cards.back(); } catch (x) { app.toast(x.message, 'warn'); go.disabled = false; } } },
      h('label', null, 'To ', crew(ship, null, to || old.to, true)), h('label', null, 'About ', h('input', { name: 'subject', value: old.subject ?? subject, maxlength: 120, placeholder: 'something' })), body, h('details', { open: !!inside.length }, h('summary', null, 'Put something in…'), h('p', null, pick('Files', more), ' ', pick('A whole folder', whole), more, whole), h('p', null, names)), h('details', null, h('summary', null, 'Not to be opened before…'), later), h('button.big', null, icon('send', 26), 'Post it'));
  }, o);
}

// Something drawn by the captain, for one of them.
export function sketch(app, to, o) {
  const { ship, cards } = app;
  return cards.show('sketch', `A drawing for ${ship.name(to)}`, () => {
    const pad = new Pad('wall'), name = h('input', { maxlength: 60, placeholder: 'what it is called', 'aria-label': 'What it is called' }), note = h('input', { maxlength: 300, placeholder: 'what you say with it, if anything', 'aria-label': 'What you say with it' });
    return h('form.maker', { onsubmit: async e => { e.preventDefault(); if (pad.empty) { app.toast('The sheet is still empty.', 'warn'); return; } try { await call('draw', { drawing: pad.svg, name: name.value, to, note: note.value }); app.toast(`${ship.name(to)} has it. You keep one too, with your own things.`); ship.fresh(0); cards.back(); } catch (x) { app.toast(x.message, 'warn'); } } }, pad.el, name, note, h('button.big', null, icon('crayons', 28), 'Give it away'));
  }, o);
}

// ---- ideas ----------------------------------------------------------------------------
export function ideas(app, { to = '' } = {}, o) {
  const { ship, cards } = app;
  return cards.show('ideas', 'The idea jar', function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); } const I = ship.S.ideas, left = I.filter(i => !i.taken), gone = I.filter(i => i.taken), took = i => { const who = i.taken.split(','), n = w => ship.name(w); return [`${listed(who.map(n))} took this one.`, ...who.filter(w => i.said?.[w]).map(w => `${n(w)}: “${i.said[w]}”`)]; };
    const pile = L => h('ul.slips', null, L.map(i => h('li', null, h('p', null, i.text), (i.taken ? took(i) : [i.to_whom ? `for ${ship.name(i.to_whom)}, ${when(i.ts)}` : when(i.ts)]).map(t => h('small', null, t)), h('button.x', { type: 'button', title: 'Take it out', 'aria-label': 'Take it out', onclick: () => said(app, call('idea_away', { id: i.id }).then(() => ship.fresh(0))) }, icon('close', 14))))), words = h('textarea.hand', { name: 'text', rows: 3, required: true, maxlength: 2000, 'aria-label': 'Your idea', placeholder: 'What if somebody built…' });
    return [h('p.quiet', null, ship.S.storeroom ? 'Whoever likes an idea takes it, and more than one of them can take the same. Nobody has to.' : 'Whoever likes an idea takes it. Nobody has to.'), h('form', { onsubmit: async e => { e.preventDefault(); const f = new FormData(e.target); try { await call('suggest', { text: f.get('text'), to: f.get('to') || null }); words.value = ''; words.blur(); app.toast(f.get('to') ? `It lies on ${ship.whose(f.get('to'))} desk.` : 'It is in the jar.'); } catch (x) { app.toast(x.message, 'warn'); } } }, words, h('div.row', null, h('label', null, 'For ', crew(ship, 'anybody', to)), h('button', null, 'Drop it in'))),
      left.length ? pile(left) : null, gone.length ? h('details', { open: card.body.querySelector('details')?.open ?? !left.length }, h('summary', null, `Taken, ${gone.length}`), pile(gone)) : null];
  }, o);
}

// ---- the suggestion box --------------------------------------------------------------------
// From the crew, for the captain and for whoever builds the ship. Whose a slip without a name is, nobody here knows either.
const HAND = { captain: 'You', arkitect: 'The Ark-itect' }, KIND = { wish: 'a wish', trouble: 'trouble' };
const date = t => { const d = new Date(t * 1000).toDateString(), ago = n => new Date(Date.now() - n * 864e5).toDateString(); return d === ago(0) ? 'today' : d === ago(1) ? 'yesterday' : when(t); };
// Where the captain writes, for each slip. The same one lies in every new list, so half an answer is never lost, not even with the card closed.
const pens = new Map(), pen = (id, make) => { if (!pens.has(id)) pens.set(id, make()); return pens.get(id); };
export function slips(app, o) {
  const { ship, cards } = app, send = async (d, verb, args) => { if (d.sent) return; d.sent = true; try { await call(verb, args); d.querySelector('form').reset(); if (d.contains(document.activeElement)) d.firstChild.focus({ preventScroll: true }); d.open = false; ship.fresh(0); } catch (e) { app.toast(e.message, 'warn'); } d.sent = false; };
  return cards.show('slips', 'The suggestion box', async function build(card) {
    if (ship.S.slips === undefined) return h('p.quiet', null, 'It opens with the next start of the ship: ./ark down, and then ./ark.');
    const writing = () => document.activeElement?.tagName === 'TEXTAREA' && card.body.contains(document.activeElement), first = !card.set, all = await call('box'), done = all.filter(s => s.done), open = all.filter(s => !s.done); card.set ||= new Set(); for (const s of all) if (s.new) card.set.add(s.id);
    if (first) card.hear(ev => { if (ev.type === 'lists' && !writing()) cards.refresh(build); }); else if (writing()) return null; if (ship.S.slips || all.some(s => s.new)) ship.fresh(0);
    const pencil = s => { const d = pen(`${s.id} ${s.ts}`, () => { const words = h('textarea.hand', { rows: 2, maxlength: 2000, 'aria-label': `What you write on slip ${s.id}` }), write = done => { if (done === null && !words.value.trim()) words.focus(); else send(d, 'on_slip', { id: s.id, text: words.value, done }); }, d = h('details', null, h('summary', null, 'Write on it'), h('form', { onsubmit: e => { e.preventDefault(); write(null); } }, words, h('div.row', null, h('button', null, 'Write it'), h('button', { type: 'button', onclick: () => write(true) }, 'It is done'), h('button', { type: 'button', onclick: () => write(false) }, 'It is open again')))); return d; }), [, yes, no] = d.querySelectorAll('button');
      yes.hidden = !!s.done; no.hidden = !s.done; d.querySelector('textarea').placeholder = !s.who ? 'It is pinned on the box, for everybody to read…' : s.who === 'captain' ? 'One thing more…' : `${cap(ship.they(s.who).she)} will hear it…`; return d; };
    const slip = s => h(`li${card.set.has(s.id) ? '.new' : ''}`, null, h('small', null, s.who ? face(ship, s.who, 30) : icon('slips', 30), h('span', null, `${s.who ? ship.name(s.who) : 'No name on it'}, ${s.who ? when(s.ts) : date(s.ts)} · ${KIND[s.kind]} · ${s.id}${card.set.has(s.id) ? ' · new' : ''}`)), h('div.text', null, rich(s.text)),
      s.words.map(w => h('div.onslip.text', null, h('small', null, `${HAND[w.by_whom]}, ${when(w.ts)}${w.done === null ? '' : w.done ? ', and it is done' : ', and it is open again'}`), rich(w.text))), pencil(s),
      s.who === 'captain' ? h('button.x', { type: 'button', title: 'Take it out', 'aria-label': 'Take it out', onclick: () => said(app, call('slip_back', { id: s.id }).then(() => ship.fresh(0))) }, icon('close', 14)) : null);
    const own = pen('own', () => { const mine = h('textarea.hand', { name: 'text', rows: 3, required: true, maxlength: 2000, 'aria-label': 'Your slip', placeholder: 'What the ship should have, or what squeaks…' }), kind = h('select', { name: 'kind', 'aria-label': 'What it is' }, Object.entries(KIND).map(([k, t]) => h('option', { value: k }, t))), d = h('details', null, h('summary', null, 'A slip of your own, for the Ark-itect'), h('form', { onsubmit: e => { e.preventDefault(); send(d, 'slip', { text: mine.value, kind: kind.value }); } }, mine, h('div.row', null, h('label', null, 'It is ', kind), h('button', null, 'Drop it in')))); return d; });
    return [h('p.quiet', null, 'What the crew would like the ship to have, and what squeaks. There are two keys: yours, and one for the Ark-itect, who is whoever builds on this ship: ', h('code', null, './ark box'), ' on this computer. What you write on a slip, whoever signed it hears.'),
      open.length ? h('ul.slips', null, open.map(slip)) : h('p.quiet', null, done.length ? 'Nothing waits in here just now.' : 'Nothing in it yet. Nobody has to.'), done.length ? h('details.done', { open: card.body.querySelector('.done')?.open }, h('summary', null, `Done, ${done.length}`), h('ul.slips', null, done.map(slip))) : null, own];
  }, o);
}

// ---- projects ---------------------------------------------------------------------------
export function projects(app, o) {
  const { ship, cards } = app;
  return cards.show('projects', 'The project board', function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); } const P = ship.S.projects, open = card.body.querySelector('details.done')?.open, pieces = p => { const n = p.hung ?? ship.S.works.filter(w => w.project === p.id && !w.wrapped).length; return n ? ` · ${n} in the gallery` : ''; };
    return [yours(app, open), h('section', null, ship.S.given ? h('h3', null, 'Theirs') : null, P.length ? h('ul.plain', null, P.map(p => h('li', null, h('button.project', { type: 'button', onclick: () => project(app, p.id, { back: true }) }, h('span.crew', null, [...new Set([p.owner, ...p.with])].slice(0, 4).map(w => face(ship, w, 32))), h('span', null, h('b', null, p.title, p.starred ? h('span.star-mark', { title: 'Captain’s star for the Life Boat' }, ' ★') : null), h('small', null, `${{ paused: 'paused', finished: 'finished' }[p.status] || 'going on'}, ${when(p.updated)}${pieces(p)}`)))))) : h('p.quiet', null, ship.S.given ? 'None yet. They decide for themselves when something is worth a project.' : 'The board is empty. They decide for themselves when something is worth a project.'), h('p.after', null, h('button', { type: 'button', onclick: () => ideas(app, {}, { back: true }) }, icon('idea', 24), 'You have an idea?')))];
  }, o);
}
export function project(app, id, o) {
  const { ship, cards } = app, writing = card => card.body.contains(card.pen) && (!!card.pen.value || card.pen === document.activeElement);          // nobody takes a note out of the captain's hand, not even one that was begun a moment ago
  return cards.show(`project:${id}`, 'A project', async function build(card) {
    const p = await call('project', { id }); if (writing(card)) { card.stale = true; return null; } card.title(p.title); if (!card.set) { card.set = true; card.hear(ev => { if (ev.type === 'boat' && ev.data.project === id && ['star', 'unstar'].includes(ev.data.do)) { const btn = card.body.querySelector('button.star'); if (btn) paintStar(btn, ev.data.do === 'star', 'project'); return; } const mine = ev.type === 'project' && ev.data.id === id; if (mine && !writing(card)) cards.refresh(build); else if (mine || ['work', 'tidy'].includes(ev.type)) card.stale = true; const P = card.body.querySelector('.theirs'); if (ev.type === 'lists' && P && !P.contains(document.activeElement)) P.replaceWith(theirs(app, id)); if (ev.type === 'lists' && card.stale && !writing(card)) { card.stale = false; cards.refresh(build); } }); } const known = [...(o?.mine || []), ...ship.S.works.filter(w => w.project === id && !w.wrapped)], made = foremost(p, p.works || [...new Map(known.map(w => [w.id, w])).values()]), up = made.filter(w => !w.stored), rest = made.filter(w => w.stored), pieces = of => h('ul.wall.small', null, of.map(w => framed(app, w))), line = card.pen = h('input', { type: 'text', maxlength: 300, 'aria-label': 'A note for them', placeholder: 'Leave them a note…' });
    const allAboard = !!(ship.S.boat && made.length && made.every(w => ship.S.boat.pieces.some(x => x.work === w.id && x.is !== 'gone')));
    const starBtn = ship.S.boat && (!allAboard || p.starred) ? h('button.act.star', { type: 'button', onclick: once(async () => { if (starBtn.disabled) return; starBtn.disabled = true; try { const r = await call('star', { project: id }); p.starred = r.starred; const listedP = ship.S.projects?.find(x => x.id === id); if (listedP) listedP.starred = r.starred; paintStar(starBtn, !!r.starred, 'project'); if (allAboard && !r.starred) starRow.hidden = true; ship.fresh(0); if (r.starred) app.toast(`Starred “${p.title}” for the Life Boat. The crew and senior crew will see it.`); } catch (x) { app.toast(x.message, 'warn'); } finally { starBtn.disabled = false; } }) }) : null;
    if (starBtn) paintStar(starBtn, !!p.starred, 'project');
    const starRow = starBtn ? h('div.acts', null, starBtn) : null;
    return [h('p', null, p.about), h('p.quiet', null, `${listed([...new Set([p.owner, ...p.with])].map(w => ship.name(w)))}. ${{ paused: 'Paused for now.', finished: 'Finished.' }[p.status] || 'Going on.'}`), starRow, up.length ? h('section', null, h('h3', null, 'What they have made of it'), pieces(up)) : null, rest.length ? h('details.stored', { open: card.body.querySelector('details.stored')?.open ?? !up.length }, h('summary', null, `In the storeroom, ${rest.length}`), pieces(rest)) : null, theirs(app, id), h('form.row', { onsubmit: async e => { e.preventDefault(); if (!line.value.trim()) return; try { await call('project', { id, do: 'note', text: line.value }); line.value = ''; line.blur(); cards.refresh(build); } catch (x) { app.toast(x.message, 'warn'); } } }, line, h('button', null, 'Pin it')), h('ol.log2', null, p.log.map(l => h('li', null, face(ship, l.who, 30), h('div', null, h('small', null, `${ship.name(l.who)}, ${when(l.ts)}`), rich(l.text)))))];
  }, o);
}

// ---- the fridge ----------------------------------------------------------------------------
export function fridge(app, o) {
  const { ship, cards } = app;
  return cards.show('fridge', 'On the fridge', function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); } const line = h('input', { type: 'text', maxlength: 280, 'aria-label': 'A note', placeholder: 'Whoever finished the milk…' });
    return [h('form.row', { onsubmit: async e => { e.preventDefault(); if (!line.value.trim()) return; await said(app, call('note', { text: line.value })); line.value = ''; line.blur(); } }, line, h('button', null, 'Stick it on')), ship.S.notes.length ? h('ul.notes', null, ship.S.notes.map((n, i) => h('li', { style: { '--t': `${(n.id * 37) % 7 - 3}deg`, '--c': ['#fff0a8', '#ffd3cb', '#cfe8fb', '#d5efcf'][n.id % 4] } }, h('p', null, n.text), h('small', null, ship.name(n.who)), h('button.x', { type: 'button', title: 'Take it down', 'aria-label': 'Take it down', onclick: () => said(app, call('note', { off: n.id })) }, icon('close', 14))))) : h('p.quiet', null, 'Nothing but a magnet shaped like a whale.')];
  }, o);
}

// ---- things found ----------------------------------------------------------------------------
const thing = (app, i, small, more) => h(more ? 'li.pair' : 'li', null, h('button.found', { type: 'button', onclick: () => item(app, i.id, { back: true }) }, i.image && !i.veiled ? h('img', { src: `/pic/${i.id}`, alt: '', loading: 'lazy' }) : icon(i.video || i.kind === 'video' ? 'film' : 'board', 40), h('span', null, h('b', null, i.title || i.text?.slice(0, 80) || 'untitled'), h('small', null, small))), more);
export function table(app, o) {
  const { ship, cards } = app;
  return cards.show('table', 'On the low table', function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); } const url = h('input', { type: 'url', required: true, 'aria-label': 'A link', placeholder: 'https://…' }), words = h('input', { type: 'text', maxlength: 500, 'aria-label': 'What you say about it', placeholder: 'look at this' });
    return [h('form', { onsubmit: async e => { e.preventDefault(); const b = e.target.querySelector('button'); b.disabled = true; try { await call('share', { url: url.value, comment: words.value }); url.value = words.value = ''; url.blur(); } catch (x) { app.toast(x.message, 'warn'); } b.disabled = false; } }, h('div.row', null, url), h('div.row', null, words, h('button', null, 'Put it there'))), ship.S.table.length ? h('ul.plain', null, ship.S.table.map(t => thing(app, t, `${ship.name(t.who)}, ${when(t.ts)}${t.comment ? `: ${t.comment}` : ''}`))) : h('p.quiet', null, 'Nothing lies here. Links and pictures that somebody wants to show end up on this table.'), h('p', null, h('button', { type: 'button', onclick: () => feeds(app, {}, { back: true }) }, icon('telescope', 26), 'See what is out there'))];
  }, o);
}
export function item(app, id, o) {
  const { cards, ship } = app;
  return cards.show(`item:${id}`, 'Something found', async card => {
    const i = await call('item', { id }); card.title(i.title || 'Something found'); const pic = i.image ? h('img.picture', { src: `/pic/${id}`, alt: '', loading: 'lazy' }) : null, on = ship.S.table.some(t => t.id === id), words = h('input', { type: 'text', maxlength: 500, 'aria-label': 'What you say about it', placeholder: 'Say something with it…' });
    return [h('p.quiet', null, [i.by, i.source, i.score, i.when ? when(i.when) : null].filter(Boolean).join(' · ')), pic && i.veiled ? h('button.veil', { type: 'button', onclick: e => e.target.closest('button').replaceWith(pic) }, 'There is a picture that nobody has checked. Show it') : pic, h('div.text', null, rich(i.text)), i.less ? h('p.quiet', null, i.less) : null, i.url ? h('p', null, link(i.url, 'Open it where it lives')) : null,
      h('form.row', { onsubmit: async e => { e.preventDefault(); try { await call('share', { number: id, comment: words.value }); app.toast(`You put it on the table in ${ship.place(ship.S.captain.room)}.`); cards.close(); } catch (x) { app.toast(x.message, 'warn'); } } }, words, h('button', null, on ? 'Show it again' : 'Show everybody')), i.video || i.source === 'youtube' ? h('p', null, h('button.big', { type: 'button', onclick: () => watch(app, i.url) }, icon('film', 28), 'Watch it in the cinema')) : null,
      i.replies.length ? h('section', null, h('h3', null, 'People answered'), h('ul.replies', null, i.replies.map(([who, text]) => h('li', null, h('b', null, who || 'somebody'), rich(text))))) : null];
  }, { wide: true, ...o });
}
// The card lies there until the film is on: if it cannot be shown, whatever was written there is not lost.
const watch = (app, url) => { const card = app.cards.open; if (card.asked) return; card.asked = true; app.projector(url).then(() => { if (app.cards.open === card) app.cards.close(); }, e => { card.asked = false; app.toast(e.message, 'warn'); }); };
export function feeds(app, { source = '', query = '', films = false } = {}, o) {
  const { cards } = app;
  return cards.show('feeds', films ? 'What shall we watch?' : 'What is out there', async () => {
    const all = (await call('feed')).filter(s => (films ? ['youtube', 'archive'].includes(s.id) : true)), list = h('ul.plain'), q = h('input', { type: 'search', value: query, 'aria-label': 'Looking for', placeholder: films ? 'deep sea, trains, old cartoons, or a link' : 'anything' }), chips = h('div.chips', { role: 'group', 'aria-label': 'Where to look' }); let at = all.find(s => s.id === source) || all.find(s => s.ok) || all[0];
    const load = async () => { if (!at) return; const mine = at; q.placeholder = films ? 'deep sea, trains, old cartoons, or a link' : at.query || 'anything'; chips.replaceChildren(...all.map(s => h('button', { type: 'button', 'aria-pressed': String(s === at), disabled: !s.ok, title: s.why || s.about || '', onclick: () => { at = s; load(); } }, s.name))); if (!q.value.trim() && !at.browse) { list.replaceChildren(h('li.quiet', null, `What are you in the mood for? ${cap(at.query)}.`)); return; } list.replaceChildren(h('li.quiet', null, 'Looking…')); try { const got = await call('feed', { source: at.id, query: q.value || at.start || '' }); if (mine !== at) return; list.replaceChildren(...(got.length ? got.map(i => thing(app, i, [i.by, i.score, i.when ? when(i.when) : null].filter(Boolean).join(' · '), films && h('button', { type: 'button', 'aria-label': `Watch “${i.title}”`, onclick: () => watch(app, i.url) }, 'Watch'))) : [h('li.quiet', null, 'Nothing there.')])); } catch (e) { if (mine === at) list.replaceChildren(h('li.sorry', null, e.message)); } };
    load(); return [chips, h('form.row', { onsubmit: e => { e.preventDefault(); const url = q.value.trim(); if (films && FILM.test(url)) watch(app, url); else load(); } }, q, h('button', null, 'Look')), list];
  }, { wide: true, ...o });
}
export { clock };
