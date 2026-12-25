// The photo album: the box with every photograph taken aboard, and the albums made of them.

import { call } from './ship.js';
import { crayon, h, icon, listed, rich, when } from './kit.js';
import { draw, shape } from '../stage/picture.js';
import { older } from './post.js';

const cap = s => s[0].toUpperCase() + s.slice(1), pictures = n => (n === 1 ? 'one picture' : n ? `${n} pictures` : 'no pictures yet');

// ---- photographs: each is what there was to see, drawn again -------------------------------
// One after the other, and each of them once: what has been drawn is laid down again from here.
let queue = Promise.resolve(); const done = new Map(), gone = new Set(), here = p => !gone.has(p.id); document.addEventListener('crayon', () => done.clear());
// One that has been thrown away: not here any more either, whatever card lies open.
export const forget = id => { gone.add(id); for (const k of [...done.keys()]) if (k.startsWith(`${id}:`)) done.delete(k); document.querySelectorAll(`:is(.album, .shot) canvas[data-id="${id}"]`).forEach(c => c.closest('li').remove()); };
// The second half of a double click: by then something else may lie under the mouse.
const once = fn => e => { if (e.detail > 1) e.preventDefault(); else return fn?.(e); };
export const develop = (canvas, id) => {
  const key = `${id}:${canvas.width}`, lay = () => { canvas.getContext('2d').drawImage(done.get(key), 0, 0); canvas.classList.add('ready'); }; if (done.has(key)) { lay(); return queue; }
  queue = queue.then(async () => { if (done.has(key)) return lay(); if (!canvas.isConnected) return; const c = Object.assign(document.createElement('canvas'), { width: canvas.width, height: canvas.height }); await draw(c, await call('album', { id }), crayon()); done.set(key, c); while ([...done.values()].reduce((n, c) => n + c.width * c.height, 0) > 24e6 && done.size > 1) done.delete(done.keys().next().value); lay(); }).catch(e => { if (e.away && canvas.isConnected) setTimeout(() => develop(canvas, id), 2500); else canvas.classList.add('ready'); }); return queue;
};
// Drawn when it comes into view, from the top down.
const eye = card => { card.eye?.disconnect(); card.eye = new IntersectionObserver(es => es.filter(e => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top).forEach(e => { card.eye.unobserve(e.target); develop(e.target, +e.target.dataset.id); }), { root: card.body, rootMargin: '160px' }); card.leave = () => card.eye.disconnect(); };
const glass = (card, p, w, label) => { const c = h('canvas', { ...shape(w, p.room), 'data-id': p.id, role: 'img', 'aria-label': label }); card.eye.observe(c); return c; };
const lean = n => ({ style: { '--t': `${(n * 53) % 5 - 2}deg` } }), no = p => h('i.no', { title: 'Its number. The crew knows it by this, too.' }, `No. ${p.id} `);
const relist = (card, app, build) => card.hear(ev => { if (ev.type === 'lists' && !card.body.contains(document.activeElement?.closest('form'))) app.cards.refresh(build); });
const print = (app, card, p, open, sign) => h('li', lean(p.id), h('button.photo', { type: 'button', onclick: open }, glass(card, p, 440, p.caption || app.ship.place(p.room))), h('b', null, no(p), p.caption || app.ship.place(p.room)), sign || h('small', null, `${app.ship.name(p.by_whom)}, ${when(p.ts)}`));

export function album(app, o) {
  const { ship, cards } = app; let F = null, said = '', rest = [], seen = 0;          // what was looked up, what stands in the field, how far back, and which one last: all of it is still so when the card is laid again
  return cards.show('album', 'The photo album', function build(card) {
    if (!card.set) { card.set = true; relist(card, app, build); if (seen) setTimeout(() => card.body.querySelector(`.album [data-id="${seen}"]`)?.scrollIntoView({ block: 'center' }), 0); } eye(card);
    const P = ship.S.photos, A = ship.S.albums, all = F ? (F.photos = F.photos.filter(here)) : (rest = [...new Map([...P, ...rest].map(p => [p.id, p])).values()].filter(here)), one = p => print(app, card, p, () => { seen = p.id; photo(app, p, { back: true }, all); }), pages = h('ul.album', null, all.map(one)), ask = h('input', { type: 'search', value: said, oninput: () => { said = ask.value; }, maxlength: 80, 'aria-label': 'Look for photographs', placeholder: 'A number, a name, a room, a day, a word…' });
    const look = async e => { e.preventDefault(); const about = ask.value.trim(), n = /^(?:photo(?:graph)?|picture|number|no\.?)?\s*#?(\d+)$/i.exec(about); if (n) return photo(app, +n[1], { back: true }); try { F = about ? { about, photos: await call('older', { what: 'photos', before: 1e15, about }) } : null; ask.blur(); cards.refresh(build); } catch (x) { app.toast(x.message, 'warn'); } };
    return [A && (A.length || P.length) ? h('section', null, h('ul.covers', null, A.map(a => cover(app, card, a)), h('li', null, h('button.cover.new', { type: 'button', onclick: () => compose(app, {}, { back: true }) }, icon('photo', 58), h('b', null, 'Make an album'))))) : null,
      A && P.length ? h('form.row.find', { onsubmit: look }, ask, h('button', null, 'Look')) : null, F ? h('p.quiet', null, F.photos.length ? '' : 'Nothing in the box has to do with that. ', h('button.plain2', { type: 'button', onclick: () => { F = null; said = ''; cards.refresh(build); } }, 'All of them again')) : null,
      P.length ? pages : h('p.quiet', null, 'No pictures yet.'), older(app, 'photos', all, 40, next => { all.push(...next); pages.append(...next.map(one)); }, F ? { about: F.about } : {}), h('p', null, h('button.big', { type: 'button', onclick: () => app.snap() }, icon('camera', 28), 'Take one now'))];
  }, { wide: true, ...o });
}
const cover = (app, card, a) => h('li', null, h('button.cover', { type: 'button', style: { '--c': app.ship.seat(a.who)?.color || '#2b3c70' }, onclick: () => photobook(app, a.id, { back: true }) }, a.cover ? glass(card, a.cover, 300, '') : icon('photo', 58), h('b', null, a.title), h('small', null, `${a.who === 'captain' ? 'yours' : app.ship.name(a.who)} · ${pictures(a.n)}`)));

// One photograph. `row`: those it lies among, so that the captain can leaf on from here.
export async function photo(app, at, o, row) {
  const { ship, cards } = app; let p = typeof at === 'object' ? at : ship.S.photos.find(p => p.id === at); if (!p) try { p = await call('about_photo', { id: at }); row ||= await call('older', { what: 'photos', before: p.id + 20 }).catch(() => null); } catch (e) { app.toast(e.message, 'warn'); return; }
  row ||= ship.S.photos; const i = row.findIndex(x => x.id === p.id), to = n => (i < 0 ? [] : n > 0 ? row.slice(i + 1) : row.slice(0, i).reverse()).find(here), step = n => to(n) && photo(app, to(n), { back: 'returning' }, row), turn = (n, label) => h(`button.tool${n > 0 ? '.on' : ''}`, { type: 'button', title: label, 'aria-label': label, disabled: !to(n), onclick: () => step(n) }, icon('back', 26));
  return cards.show(`photo:${p.id}`, p.caption || 'A photograph', async card => {
    const c = h('canvas.print', { ...shape(p.room === 'library' ? 640 : 1200, p.room), role: 'img', 'aria-label': p.caption || 'A photograph' }), who = p.who.map(x => ship.name(x.id)), more = h('div.more'); setTimeout(() => develop(c, p.id), 0);
    const keys = e => { const n = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (n && (e.target === document.body || card.el.contains(e.target)) && !e.target.matches('input, select, textarea')) { e.preventDefault(); step(n); } }; addEventListener('keydown', keys); card.off.push(() => removeEventListener('keydown', keys));
    if (!card.set) { card.set = true; card.hear(ev => { if (ev.type === 'photo' && ev.data.action === 'gone' && ev.data.id === p.id) cards.back(); }); }
    if (ship.S.albums) call('about_photo', { id: p.id }).then(f => more.replaceChildren(...actions(app, f)), e => more.replaceChildren(h('p.quiet', null, e.message)));
    return [c, h('div.row.leaf', null, turn(-1, 'The one before'), h('p', null, no(p), ` ${who.length ? cap(listed(who)) : 'Nobody'} in ${ship.place(p.room)}, ${when(p.ts)}. ${p.by_whom === 'captain' ? 'You' : ship.name(p.by_whom)} held the camera.`), turn(1, 'The next one')), more];
  }, { wide: true, ...o });
}
function actions(app, p) {
  const { ship, cards } = app, mine = ship.S.albums.filter(a => a.glue && !p.in.some(x => x.id === a.id)), into = h('select', { 'aria-label': 'Which album' }, mine.map(a => h('option', { value: a.id }, a.title)), h('option', { value: 0 }, 'a new album…')), said = f => f.catch(e => app.toast(e.message, 'warn'));
  return [p.in.length ? h('p', null, 'In ', p.in.map((a, i) => [i ? ', ' : '', h('button.plain2', { type: 'button', onclick: () => photobook(app, a.id, { back: true }) }, `“${a.title}”`), a.words ? h('span.under', null, ` ${a.words}`) : '']), '.') : null,
    h('div.row', null, h('form.row', { onsubmit: e => { e.preventDefault(); const id = +into.value; if (!id) return compose(app, { photos: [p] }, { back: true }); said(call('make_album', { id, photos: [[p.id, null]] }).then(() => { app.toast(`Glued into “${mine.find(a => a.id === id).title}”.`, 'info', 'Look', () => photobook(app, id)); ship.fresh(0); return call('about_photo', { id: p.id }).then(f => e.target.closest('.more')?.replaceChildren(...actions(app, f).filter(Boolean))); })); } }, h('label', null, 'Glue it into ', into), h('button', { onclick: once() }, 'Glue it in')),
      h('button', { type: 'button', title: 'Everybody in the room looks at it with you', onclick: e => { const b = e.currentTarget; b.disabled = true; b.textContent = 'One moment…'; said(call('show_photo', { id: p.id }).then(() => { if (cards.open?.key === `photo:${p.id}`) cards.close(); app.toast('It lies on the table.'); })).then(() => { b.disabled = false; b.textContent = 'Show it to the room'; }); } }, 'Show it to the room'), h('button', { type: 'button', onclick: () => said(save(p)) }, 'Save it as a picture'),
      p.yours ? twice(app, 'Throw it away', 'Gone from every album, too. Press once more if you mean it.', () => said(call('throw_away', { photo: p.id }).then(() => ship.fresh(0)))) : null)].filter(Boolean);
}
// What cannot be undone asks for a second press, and one that follows at once is not a second one.
function twice(app, label, warn, fn) { let sure, at = 0; const b = h('button.plain2', { type: 'button', onclick: e => { const soon = e.timeStamp - at < 700; at = e.timeStamp; if (sure && soon) return; if (sure) { clearTimeout(sure); sure = null; b.textContent = label; fn(); } else { b.textContent = 'Really?'; app.toast(warn); sure = setTimeout(() => { sure = null; b.textContent = label; }, 6000); } } }, label); return b; }
async function save(p) {
  const c = Object.assign(document.createElement('canvas'), shape(p.room === 'library' ? 1200 : 2400, p.room)); await draw(c, await call('album', { id: p.id }), crayon());
  const blob = await new Promise(r => c.toBlob(r, 'image/png')), a = h('a', { href: URL.createObjectURL(blob), download: `${p.id} ${(p.caption || 'photograph').replace(/[^\p{L}\p{N} ,.'!-]+/gu, ' ').trim().slice(0, 60)}.png` }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}

// ---- albums -----------------------------------------------------------------------------------
const forWhom = (ship, a) => (a.readers === null ? 'for everybody' : a.readers.length ? `for ${listed([a.who, ...a.readers].filter((x, i, all) => all.indexOf(x) === i).sort((x, y) => (y === 'captain') - (x === 'captain')).map(x => (x === 'captain' ? 'you' : ship.name(x))))}` : 'only for you');

export function photobook(app, id, o) {
  const { ship, cards } = app; let pen = false, kept = null;
  return cards.show(`photobook:${id}`, 'An album', async function build(card) {
    const a = await call('open_album', { id }), mine = a.who === 'captain', row = a.pages.map(g => g.photo); card.title(a.title); eye(card);
    if (!card.set) { card.set = true; card.hear(ev => { const out = ev.data?.action === 'gone', book = ev.type === 'album' && ev.data.id === id; if (book && out) cards.back(); else if (!pen && (book || (ev.type === 'photo' && out))) cards.refresh(build); }); }
    const again = () => { ship.fresh(0); return cards.refresh(build); }, change = async args => { await kept; return call('make_album', { id, ...args }).then(again, e => app.toast(e.message, 'warn')); },
      save = async (args, told) => { try { await call('make_album', { id, ...args }); ship.fresh(0); } catch (e) { if (!told) app.toast(e.message, 'warn'); if (!e.away) return again(); await new Promise(r => setTimeout(r, 2500)); return save(args, true); } }, put = args => (kept = Promise.all([kept, save(args)])),          // words are not lost because the ship was away for a moment
      may = g => mine || g.by === 'captain', order = a.pages.map(g => g.n), move = async (i, n) => { const to = [...order], b = w => card.body.querySelector(`[aria-label="Number ${order[i]} further ${w}"]:enabled`); to.splice(i + n, 0, ...to.splice(i, 1)); await change({ order: to }); ((n < 0 && b('to the front')) || b('back') || b('to the front'))?.focus(); };
    const page = (g, i) => { const p = g.photo, words = g.words || (pen ? '' : p.caption); return h('li', lean(p.id), h('button.photo', { type: 'button', onclick: () => photo(app, p, { back: true }, row) }, glass(card, p, 660, words || ship.place(p.room))),
      pen && may(g) ? h('textarea.hand', { rows: 2, maxlength: 400, 'aria-label': `Words under number ${p.id}`, placeholder: p.caption ? `${p.caption} (that is what the camera wrote)` : 'What you write underneath…', onchange: e => put({ photos: [[p.id, e.target.value]] }) }, g.words) : h('b', null, no(p), words),
      pen ? h('div.row', null, mine ? [h('button', { type: 'button', disabled: !i, title: 'Further to the front', 'aria-label': `Number ${p.id} further to the front`, onclick: once(() => move(i, -1)) }, '←'), h('button', { type: 'button', disabled: i === order.length - 1, title: 'Further back', 'aria-label': `Number ${p.id} further back`, onclick: once(() => move(i, 1)) }, '→')] : null, may(g) ? h('button.plain2', { type: 'button', onclick: once(() => change({ take_out: [p.id] })) }, 'Take it out') : null) : h('small', null, `${g.by !== a.who ? `glued in by ${g.by === 'captain' ? 'you' : ship.name(g.by)}, ` : ''}${when(p.ts)}`)); };
    return [h('p.quiet', null, `${mine ? 'By you' : `By ${ship.name(a.who)}`}, ${forWhom(ship, a)}. ${cap(pictures(a.pages.length))}.${a.together ? ' Whoever can look can glue pictures in.' : ''}`), pen && mine ? cover2(app, a, put) : a.about ? h('blockquote', null, rich(a.about)) : null,
      a.pages.length ? h('ul.album.open', null, a.pages.map(page)) : null,
      a.glue ? h('div.row', null, h('button', { type: 'button', onclick: () => compose(app, { album: a }, { back: true }) }, icon('photo', 24), 'Glue pictures in'), a.pages.some(may) || mine ? h('button', { type: 'button', 'aria-pressed': String(pen), onclick: once(async () => { await kept; pen = !pen; if (!await cards.refresh(build)) pen = !pen; }) }, pen ? 'Done' : 'Change it') : null, pen && mine ? twice(app, 'Throw the album away', 'The photographs stay in the box. Press once more if you mean it.', () => call('throw_away', { album: id }).then(() => { ship.fresh(0); }, e => app.toast(e.message, 'warn'))) : null) : null];
  }, { wide: true, ...o });
}
// Whom it is for: everybody, some of them, or nobody but the captain.
function whom(ship, readers) {
  const some = h('div.chips', null, ship.S.seats.map(s => h('label.chip', null, h('input', { type: 'checkbox', value: s.id, checked: !!readers?.includes(s.id) }), s.name))), pick = h('select', { 'aria-label': 'Who can look at it', onchange: () => { some.hidden = pick.value !== 'some'; } }, [['all', 'everybody'], ['some', 'some of them'], ['me', 'only you']].map(([v, t]) => h('option', { value: v, selected: v === (readers === null ? 'all' : readers.length ? 'some' : 'me') }, t))); some.hidden = pick.value !== 'some';
  return { el: [h('label', null, 'Who can look at it ', pick), some], get alone() { return pick.value === 'me'; }, get readers() { return pick.value === 'all' ? ['*'] : pick.value === 'me' ? [] : [...some.querySelectorAll(':checked')].map(x => x.value); } };
}
// Whatever is changed here is kept at once.
function cover2(app, a, put) {
  const who = whom(app.ship, a.readers), about = h('textarea.hand', { rows: 3, maxlength: 1500, 'aria-label': 'Words for the first page', placeholder: 'Words for the first page…', onchange: () => put({ about: about.value }) }); about.value = a.about;
  return h('div.maker', null, h('input', { value: a.title, maxlength: 80, 'aria-label': 'Its title', onchange: e => put({ title: e.target.value }) }), about, h('div.row', { onchange: () => { if (who.readers.length || who.alone) put({ readers: who.readers }); else app.toast('Nobody is ticked, so it stays as it was.', 'warn'); } }, who.el), h('label.check', null, h('input', { type: 'checkbox', checked: a.together, onchange: e => put({ together: e.target.checked }) }), 'They can glue pictures in as well'));
}

// A new album, or more pictures for one there is: whatever the captain touches is glued in, in that order.
export function compose(app, { album: a, photos = [] } = {}, o) {
  const { ship, cards } = app; let chosen = [...photos];
  return cards.show('compose', a ? `Pictures for “${a.title}”` : 'A new album', card => {
    eye(card); card.hear(ev => { if (ev.type === 'photo' && ev.data.action === 'gone') { chosen = chosen.filter(p => p.id !== ev.data.id); show(); } }); const had = new Set(a?.pages.map(g => g.n)), P = ship.S.photos.filter(p => !had.has(p.id)), rest = photos.filter(p => !P.some(x => x.id === p.id)), title = h('input', { maxlength: 80, required: true, 'aria-label': 'Its title', placeholder: 'What stands on the cover' }), about = h('textarea.hand', { rows: 2, maxlength: 1500, 'aria-label': 'Words for the first page', placeholder: 'Words for the first page, if you like…' }), who = a ? null : whom(ship, null), all = h('input', { type: 'checkbox' });
    const go = h('button.big'), marks = new Map(), show = () => { go.replaceChildren(a ? `Glue in ${chosen.length ? pictures(chosen.length) : 'nothing yet'}` : `Make it, with ${chosen.length ? pictures(chosen.length) : 'empty pages'}`); go.disabled = !!a && !chosen.length; for (const [id, li] of marks) { const n = chosen.findIndex(p => p.id === id); li.classList.toggle('taken', n >= 0); li.dataset.at = n + 1; li.querySelector('button').ariaPressed = String(n >= 0); } };
    const one = p => { const li = print(app, card, p, () => { chosen = chosen.some(x => x.id === p.id) ? chosen.filter(x => x.id !== p.id) : [...chosen, p]; show(); }); marks.set(p.id, li); return li; }, pages = h('ul.album.pick', null, [...rest, ...P].map(one)); show();
    return h('form.maker', { onsubmit: async e => { e.preventDefault(); go.disabled = true; try { const r = await call('make_album', { id: a?.id || 0, photos: chosen.map(p => [p.id, null]), ...(a ? {} : { title: title.value, about: about.value, readers: who.readers, together: all.checked }) }); ship.fresh(0); if (cards.open !== card) return; cards.back(); if (!a) photobook(app, r.id, { back: true }); } catch (x) { app.toast(x.message, 'warn'); go.disabled = false; } } },
      a ? null : [title, about, h('div.row', null, who.el), h('label.check', null, all, 'They can glue pictures in as well')], h('p.quiet', null, 'Touch the pictures you want, in the order they are to have.'), pages, older(app, 'photos', ship.S.photos, 40, next => { pages.append(...next.filter(p => !had.has(p.id) && !marks.has(p.id)).map(one)); show(); }), h('div.foot', null, go));
  }, { wide: true, ...o });
}
