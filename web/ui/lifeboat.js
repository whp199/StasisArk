// The Life Boat, as the captain sees it: the best of what was made aboard, on its way to everybody outside.
// Nothing goes out by itself. Somebody looks at what would go, and only what was looked at is what they can send.

import { call } from './ship.js';
import { face, h, icon, link, listed, once, rich, when } from './kit.js';
import { bare, held, hold, many, pull, slip, some, tame, weight } from './harbour.js';

const TOPS = { projects: ['A project', 'crate'], stories: ['A story', 'book'], contexts: ['A context', 'words'], art: ['Art', 'frame'] }, KINDS = { project: 'a project', story: 'a story', context: 'a context: something that another mind may want to know one day', art: 'a piece of art' }, LIKELY = { page: 'project', program: 'project', text: 'story' };          // what it most likely is, as in lifeboat.py
const SIGN = { new: 'not out yet', changed: 'a newer one waits', gone: 'taken out' }, OLD = 'This has come aboard since the ship was started. It works after her next start.';
const web = a => a.replace(/\.git$/, ''), makers = p => listed(p.makers.map(m => tame(m.name))), top = p => TOPS[p.folder.split('/')[0]] || TOPS.art;
// Whatever happens aboard lays the paper down anew, but not under the captain's pen.
const writes = card => { const e = document.activeElement; return card.body.contains(e) && e.matches('form input, form textarea'); }, relist = (card, app, build) => card.hear(ev => { if (ev.type === 'lists' && !writes(card)) app.cards.refresh(build); });
// What is on the front of a piece. Without a picture, or if there is none any more, the sign of its kind.
const front = p => { const plain = () => icon(top(p)[1], 70); return p.cover && p.is !== 'gone' ? h('img', { src: `/aboard/${p.folder.split('/').map(encodeURIComponent).join('/')}?${p.tree.slice(0, 9)}`, alt: '', loading: 'lazy', onerror: e => e.target.replaceWith(plain()) }) : plain(); };

// What takes a while, and what cannot be called back. The state of it lies beside the paper, because the paper is laid down anew whenever something happens aboard.
// `run(what, fn)`: one thing at a time, and what went wrong is told in its place, or as a sign if the paper is not there any more. `twice` asks once more, and the second half of a double click is no answer.
// Nor is a key that is held down: each time it repeats, the browser presses the button again. `answer`: when it is given the next question moves up into its place, so for a moment nothing there is one.
function hands(app, again) {
  const at = { busy: '', last: '', wrong: '', sure: null, through: -1e9 }, run = async (what, fn) => { if (at.busy) return; Object.assign(at, { busy: what, last: what, wrong: '', sure: null }); again(); try { await fn(); } catch (e) { at.wrong = e.message; } at.busy = ''; at.through = performance.now(); if (!await again() && at.wrong) { app.toast(at.wrong, 'warn'); at.wrong = ''; } };
  const button = (what, text, doing, fn, big) => { const b = h(`button${big ? '.big' : ''}`, { type: 'button', 'data-key': what, onkeydown: e => { if (e.repeat) e.preventDefault(); }, onclick: () => fn() }, at.busy === what ? doing : text); if (at.busy) hold(b, true); return b; };
  return Object.assign(at, {
    run, once: (what, text, doing, fn, big) => button(what, text, doing, () => run(what, fn), big),
    answer: (what, text, doing, fn) => button(what, text, doing, () => { if (performance.now() - at.through >= 700) run(what, fn); }),
    twice: (what, text, yes, doing, fn, big) => button(what, at.sure?.what === what ? yes : text, doing, () => { if (at.busy) return; if (at.sure?.what === what) { if (performance.now() - at.sure.at >= 700) run(what, fn); return; } const mine = at.sure = { what, at: performance.now() }; again(); setTimeout(() => { if (at.sure === mine) { at.sure = null; again(); } }, 9000); }, big),
    sorry: (...of) => (at.wrong && (!of.length || of.includes(at.last.split(' ')[0])) ? h('div.sorry', { role: 'alert' }, rich(at.wrong)) : null),
  });
}

export function lifeboat(app, o) {
  const { ship, cards } = app; let goes = null, draft = null, other = false, stale = false, said = ''; const again = () => cards.refresh(build), at = hands(app, again), name = w => (w === 'captain' ? 'you' : ship.name(w)), missing = who => (who?.length ? `waits for ${listed(who.map(name))}` : '');
  const one = p => h('li', null, h('button.frame', { type: 'button', 'data-key': `aboard ${p.folder}`, 'aria-label': `${tame(p.title)}${SIGN[p.is] ? `, ${SIGN[p.is]}` : ''}`, onclick: once(() => piece(app, p.folder, { back: true })) }, front(p), SIGN[p.is] ? h('i.new.soft', null, SIGN[p.is]) : null), h('b', null, bare(p.title)), h('small', null, [top(p)[0], makers(p)].filter(Boolean).join(' · ')));
  // Somebody would like the captain's yes to something that is theirs, or leads to them.
  const asks = a => h('li.note', null, h('p', null, a.id ? [h('b', null, bare(a.title)), `, from ${name(a.by)}`] : h('b', null, 'Something that lies in it already')), h('ul', null, a.why.map(w => h('li', null, bare(w)))), h('div.row', null, a.id ? h('button', { type: 'button', 'data-key': `look ${a.id}`, onclick: once(() => pull(app, a.id, { back: true })) }, 'Look at it') : null, ...[[true, 'Yes, it may go out'], [false, 'No, it stays aboard']].map(([yes, text]) => at.answer(`${yes ? 'yes' : 'no'} ${a.id}`, text, 'One moment…', async () => { let r; try { r = await call('boat_say', { id: a.id, yes, asked: a.ts }); } catch (e) { ship.fresh(0); throw e; } goes = null; const B = ship.S.boat; B.asks = B.asks.filter(x => x.id !== a.id); if (B.waits?.[a.id]) B.waits[a.id] = B.waits[a.id].filter(w => w !== 'captain'); app.toast(r.said); ship.fresh(0); }))));
  // What would go out just now, and the button for it. Whatever changes in here or out there after the look, it is another parcel, which nobody has looked at.
  const same = B => goes.commit === B.tip && goes.out === (B.out?.commit || '') && goes.address === B.address;
  const parcel = w => {
    if (!w.goes.length && !w.rest.length) return h('p', { role: 'status' }, 'Everything that lies in it is out there already, just as it is.'); const no = w.never.length ? ['It cannot go out as it is:', w.never] : null;
    return h('div.note', { role: 'status' }, h('p', null, h('b', null, 'This would go out'), w.bytes ? `, ${weight(w.bytes)}:` : ':'), h('ul', null, w.goes.map(p => h('li', null, h('b', null, bare(p.title)), h('small', null, ` ${[makers(p), { new: 'not out there yet', changed: 'a newer one', gone: 'taken out, so it goes away out there' }[p.is]].filter(Boolean).join(' · ')}`))), w.rest.length ? h('li', null, 'Around the pieces: ', some(w.rest)) : null),
      no ? [h('p', null, no[0]), h('ul', null, no[1].map(t => h('li', null, bare(t))))] : w.held.length ? [h('p', null, 'But not yet:'), h('ul', null, w.held.map(t => h('li', null, bare(t)))), h('p.quiet', null, 'Whoever has not said anything about it yet has been asked by the ship. Nobody has to hurry.')]
        : [h('p', null, 'Everybody in the world can read it then, and whoever has a copy keeps it. Nobody can call it back.'), h('div.row', null, at.twice('send', 'Send it off', 'Yes, out into the world', 'On its way…', async () => { await call('boat_send', { commit: w.commit }); goes = null; ship.fresh(0); }, true))]);
  };
  const address = B => {
    const url = h('input', { type: 'text', inputmode: 'url', value: draft ?? B.address, placeholder: 'https://github.com/somebody/LIFEBOAT', 'aria-label': 'The address of its repository', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false', oninput: () => { draft = url.value; } }), go = h('button', null, at.busy === 'address' ? 'The ship looks there…' : 'This is where it goes'); hold(go, !!at.busy);
    const give = async to => { const r = await call('boat_address', { url: to }); ship.S.boat = r; draft = goes = null; other = false; said = to && r.public === false ? 'The ship can reach it, but whoever is not logged in there cannot. If everybody should see it, make it public over there.' : ''; app.toast(to ? 'The Life Boat has an address now.' : `It has no address any more, so nothing more goes out.${r.been ? ' What was sent before is still out there.' : ''}`); };
    return h('form.after', { onsubmit: e => { e.preventDefault(); if (url.value.trim()) at.run('address', () => give(url.value.trim())); } }, h('div.row.path', null, url, go), h('p.quiet', null, 'It needs a git repository of its own that everybody can read, with nothing in it: no README, no licence. From then on the senior crew can send off what lies in the Life Boat whenever they think it is time, without asking you each time, and you can too. Nothing else goes there. The ship is let in as your own git is, and keeps no password.'),
      B.address ? h('div.row', null, at.once('none', 'No address any more', 'One moment…', () => give('')), h('button', { type: 'button', onclick: () => { other = false; draft = null; again(); } }, 'Leave it as it is')) : null);
  };
  function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); } const B = ship.S.boat; if (!B) return h('p.quiet', null, OLD); if (goes && !at.busy && !same(B)) { goes = null; stale = true; }
    const P = (ship.S.pulls || []).filter(p => p.to === 'seniors'), open = P.filter(p => p.state === 'open' && !B.asks.some(a => a.id === p.id)), done = P.filter(p => p.state !== 'open'), lies = B.pieces.filter(p => p.is !== 'gone'), shown = card.body.querySelector('details.done')?.open, elders = ship.S.seats.filter(s => ['senior', 'older'].includes(s.kin)).map(s => s.name);
    return [h('div.from', null, icon('boat', 76), h('p', null, `The best of what was made aboard, for everybody outside. Anybody can propose something, and so can you: in the gallery every piece has a button for it. Whoever it belongs to says yes or no, ${elders.length ? `${listed(elders)} of the senior crew take${elders.length > 1 ? '' : 's'} it in` : 'the senior crew takes it in'}, and from here it goes out into the world.`)),
      B.asks.length || at.sorry('yes', 'no') ? h('section', null, h('h3', null, 'Waits for a word of yours'), at.sorry('yes', 'no'), h('ul.plain', null, B.asks.map(asks))) : null, open.length ? h('section', null, h('h3', null, 'Would like to go in'), h('ul.plain', null, open.map(p => slip(app, p, missing(B.waits?.[p.id]))))) : null,
      h('section', null, h('h3', null, 'What lies in it'), lies.length ? h('ul.wall', null, Object.keys(TOPS).flatMap(t => lies.filter(p => p.folder.startsWith(`${t}/`))).map(one)) : h('p.quiet', null, 'Nothing yet.')),
      h('section', null, h('h3', null, 'Out into the world'), B.address ? h('p', null, 'Its address is ', link(web(B.address)), '. ', B.out ? `Last sent off ${B.out.by ? `by ${name(B.out.by)}, ` : ''}${when(B.out.ts)}.` : 'Nothing has gone there yet.') : h('p', null, B.been ? 'It has no address any more, so nothing more goes out. What was sent before is still out there.' : 'It has no address yet, so everything in it stays aboard.'), said ? h('p.quiet', null, said) : null, at.sorry('look', 'send', 'address', 'none'),
        B.address && !other ? [goes ? parcel(goes) : stale ? h('p.quiet', { role: 'status' }, 'Something has changed since you looked.') : null, h('div.row.after', null, at.once('look', goes ? 'Look again' : 'Look what would go out', 'The ship looks out there…', async () => { const { boat, ...w } = await call('boat_look'); ship.S.boat = boat; goes = { ...w, out: boat.out?.commit || '' }; stale = false; ship.fresh(0); }), h('button', { type: 'button', onclick: () => { other = true; again(); } }, 'Another address'))] : address(B)),
      done.length ? h('details.done', { open: shown }, h('summary', null, done.length < 20 ? `Requests that are done, ${done.length}` : 'The last 20 requests that are done'), h('ul.plain', null, done.map(p => slip(app, p, '')))) : null];
  }
  return cards.show('lifeboat', 'The Life Boat', build, { wide: true, ...o });
}

// One piece of it, and what its card says.
export function piece(app, folder, o) {
  const { ship, cards } = app, find = () => ship.S.boat?.pieces.find(p => p.folder === folder), again = () => cards.refresh(build), at = hands(app, again);
  function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); } const p = find(), B = ship.S.boat; if (!p) return h('p.quiet', null, 'That one is not in the Life Boat any more.'); card.h.replaceChildren(bare(p.title));
    const away = p.is !== 'new' && B.address, before = p.once ? ` But it was sent to an earlier one, ${web(p.once)}, and there it may still be.` : '', there = /^https:\/\/github\.com\//.test(B.address) ? `${web(B.address)}/tree/main/${encodeURI(folder)}` : web(B.address), known = p.makers.filter(m => m.id === 'captain' || ship.seat(m.id));
    return [p.cover && p.is !== 'gone' ? h('div.aboard', null, front(p)) : null, h('div.from', null, h('span.crew', null, known.slice(0, 4).map(m => face(ship, m.id, 40))), h('span', null, h('b', null, makers(p) || 'Nobody has signed it'), h('small', null, [`${folder}`, p.files ? many(p.files, 'file') : null, p.bytes ? weight(p.bytes) : null].filter(Boolean).join(' · ')))),
      p.words ? h('blockquote', null, tame(p.words)) : null, h('p', null, { new: p.once ? `It lies in the boat, and has not been at the address yet that the boat has now.${before}` : 'It lies in the boat and has not been out there yet.', out: 'It is out in the world, just as it lies here.', changed: `It is out in the world, and a newer one ${B.address ? 'goes with the next sending' : 'lies here'}.`, gone: `It was taken out. Out there it can still be seen${B.address ? ' until the boat is sent again' : ', and as long as the boat has no address the ship cannot change that'}.` }[p.is], away ? [' ', link(there, 'Look at it out there')] : null),
      p.work ? h('p', null, h('button.plain2', { type: 'button', onclick: () => app.open('work', p.work, { back: true }) }, 'It came from the gallery'), '. What hangs there may be newer, and then ', h('button.plain2', { type: 'button', onclick: once(async () => { try { propose(app, await call('work', { id: p.work }), { back: true }); } catch (e) { app.toast(e.message, 'warn'); } }) }, 'that one can go in'), '.') : null, at.sorry(),
      p.is === 'gone' ? null : h('section', null, h('h3', null, 'Should it stay aboard after all?'), h('p.quiet', null, p.is === 'new' ? (p.once ? 'Then it does not go out from here any more.' : 'Then nobody out there will ever have seen it.') : B.address ? 'Then it goes away out there with the next sending. Whoever has a copy by then keeps it.' : 'Out there it stays until you give the boat its address back, or take it away there.'), h('p.after', null, at.twice('out', 'Take it out', 'Yes, take it out', 'One moment…', async () => { const r = await call('boat_take_out', { folder }); app.toast(r.said); ship.fresh(0); if (cards.open === card) cards.back(); })))];
  }
  return cards.show(`aboard:${folder}`, tame(find()?.title) || 'In the Life Boat', build, o);
}

// The captain would like something from the gallery to go out. `w`: the piece, as its card has it.
export function propose(app, w, o) {
  const { ship, cards } = app;
  return cards.show('propose', 'Into the Life Boat', card => {
    const kind = h('select', { 'aria-label': 'What it is' }, Object.entries(KINDS).map(([k, t]) => { const x = h('option', { value: k }, t); x.selected = k === (LIKELY[w.kind] || 'art'); return x; })), title = h('input', { type: 'text', maxlength: 80, required: true, value: w.title, 'aria-label': 'Its name' }), about = h('textarea', { rows: 3, maxlength: 600, 'aria-label': 'A sentence or two for whoever finds it', placeholder: 'A sentence or two for whoever finds it out there' }), go = h('button.big', null, 'Ask for it'), wrong = h('div.sorry', { role: 'alert', hidden: true }); about.value = w.note || '';
    const ask = async e => { e.preventDefault(); if (held(go)) return; hold(go, true); go.textContent = 'The ship looks through it…'; wrong.hidden = true; try { const r = await call('boat_propose', { work: w.id, kind: kind.value, title: title.value.trim(), about: about.value.trim() }); ship.fresh(0); if (cards.open === card) { cards.back(); pull(app, r.id, { back: true }); } else app.toast(r.said.join(' '), 'info', 'Look', () => pull(app, r.id)); } catch (x) { wrong.replaceChildren(...rich(x.message)); wrong.hidden = false; if (cards.open !== card) app.toast(x.message, 'warn'); } hold(go, false); go.textContent = 'Ask for it'; };
    return [h('p', null, 'The Life Boat goes out into the world, and everybody there can read what is in it. ', w.who === 'captain' || !ship.seat(w.who) ? 'One of the senior crew takes it in, or you do.' : `First ${ship.name(w.who)} ${ship.they(w.who).s ? 'is' : 'are'} asked, because it is ${ship.they(w.who).her}s, and with ${ship.they(w.who).them} whoever else has something in it. Without a yes it stays aboard. With it one of the senior crew takes it in, or you do.`), h('form.maker', { onsubmit: ask }, h('label', null, 'What it is', kind), h('label', null, 'Its name', title), h('label', null, 'About it', about), wrong, h('p', null, go))];
  }, o);
}

// ---- what the captain hears of it ------------------------------------------------------------------
// Each time somebody has sent it off, or would rather have something stay aboard. If the captain had not proposed it, or it lies in there already, nobody says who that is.
export function heard(app, ev) {
  const { ship } = app, d = ev.data, s = ship.they(ev.who).s, titles = (d.titles || []).slice(0, 3).map(t => `“${tame(t)}”`), more = (d.n || 0) - titles.length; if (ev.who === 'captain') return;
  if (d.do === 'sent') app.toast(`${ship.name(ev.who)} ${s ? 'has' : 'have'} sent the Life Boat out into the world${titles.length ? `, with ${listed([...titles, ...(more > 0 ? [`${more} more`] : [])])} in it` : ''}.`, 'info', 'Look', () => lifeboat(app));
  if (d.do === 'out') app.toast(`${ship.name(ev.who)} ${s ? 'has' : 'have'} taken “${tame(d.title)}” out of the Life Boat. Out there it can be seen until ${ship.S.boat?.address ? 'the boat is sent again' : 'you take it away there: the boat has no address any more'}.`, 'info', 'Look', () => lifeboat(app));
  if (d.do === 'stuck') app.toast(`${ship.name(ev.who)} would like “${tame(d.title)}” out of the Life Boat, and the ship could not take it out. ${tame(d.text)} As long as it lies in there, it is for you to do.`, 'warn', 'Look', () => lifeboat(app));
  if (d.do === 'held') app.toast(`Somebody to whom something in “${tame(d.title)}” belongs would like it to stay aboard, and it lies in the Life Boat. ${d.out ? 'It is out in the world like this already.' : 'As long as it lies there, the boat cannot be sent.'} Whoever made it can take it out, or you.`, 'info', 'Look', () => lifeboat(app));
  if (d.do === 'no') app.toast(`${ship.name(ev.who)} would like “${tame(d.title)}” to stay aboard, or something in it.${d.text ? ` “${tame(d.text)}”` : ''}`);
}
// Something waits for a yes of theirs. It is told once, as soon as the list has it, unless they have the paper in front of them on which it stands. `known`: what was told already. With something new in it, it is another question.
export const question = a => `${a.id} ${a.ts}`;
export function awaits(app, known) {
  const on = app.cards.open;
  for (const a of app.ship.S.boat?.asks || []) if (!known.has(question(a))) { known.add(question(a)); if (a.by !== 'captain' && on?.key !== `pull:${a.id}` && !(on?.key === 'lifeboat' && !writes(on))) app.toast(a.id ? `${app.ship.name(a.by)} would like to put “${tame(a.title)}” into the Life Boat, and that needs a yes of yours.` : 'Something in the Life Boat needs a yes of yours before it goes out.', 'info', 'Look', () => (a.id ? pull(app, a.id) : lifeboat(app))); }
}
