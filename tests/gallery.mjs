// The captain's gallery and the idea jar, without a browser: what hangs together, what rests in the storeroom, and what the page does while the ship behind it is still yesterday's.
// test_gallery_page.py runs this. usage: node gallery.mjs NAME
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { El, answers, kept } from './window.mjs';

Object.assign(globalThis, { ResizeObserver: class { observe() {} } });
const { frames, gallery, storeroom, unseen, work } = await import('../web/ui/shows.js'), { ideas, project } = await import('../web/ui/post.js'), { Cards } = await import('../web/ui/cards.js'), { almanac, birthdays } = await import('../web/ui/feasts.js'), { logbook } = await import('../web/ui/logbook.js'), { h } = await import('../web/ui/kit.js');

const soon = (ms = 3) => new Promise(r => setTimeout(r, ms)), piece = (id, who, title, more = {}) => ({ id, ts: 1000 + id, who, title, project: null, kind: 'page', thumb: 'x', wrapped: false, signed: 0, stored: null, path: `/${id}/`, ...more });
const WALK = { id: 1, title: 'The Lantern Walk', about: 'A lantern from each of us.', owner: 'qwen', with: ['qwen', 'gemma'], status: 'open', updated: 1 };
const HERS = [piece(9, 'gemma', 'Ants'), piece(8, 'gemma', 'My lantern', { project: 1 }), piece(7, 'qwen', 'The Lantern Walk', { project: 1 }), piece(6, 'claude', 'Alone in it', { project: 2 }), piece(5, 'qwen', 'The bridge', { project: 1, ts: 5000 })];
// The page's own cards in a ship that only answers what `reply` says. `did`: what was asked of the ship. `signs`: what the captain was told.
function aboard({ works = HERS, more = {}, reply = () => ({}) } = {}) {
  const did = [], signs = [], ears = new Set(), S = { captain: { name: 'Captain', look: {}, room: 'gallery' }, gallery: 'http://127.0.0.1:1', seats: ['gemma', 'qwen', 'claude'].map(id => ({ id, name: id[0].toUpperCase() + id.slice(1), look: {} })), works, projects: [WALK, { ...WALK, id: 2, title: 'Two', with: ['claude'] }], ...more };
  answers(async (verb, a) => { did.push([verb, a]); return reply(verb, a); });
  const ship = { S, seat: id => S.seats.find(s => s.id === id), name: id => ship.seat(id)?.name || 'Captain', whose: id => `${ship.name(id)}'s`, they: () => ({ s: 's' }), place: r => `the ${r}`, hear: f => { ears.add(f); return () => ears.delete(f); }, fresh() {} };
  const app = { ship, did, signs, toast: (text, level) => signs.push([text, level]), hear: ev => [...ears].forEach(f => f(ev)), open: (kind, id) => did.push(['open', kind, id]) }; app.cards = new Cards(new El('div'), ship, () => {}); return app;
}
const body = app => app.cards.open.body, names = app => body(app).querySelectorAll('li').map(l => l.querySelector('b')?.textContent).filter(Boolean), button = (app, words) => body(app).querySelectorAll('button').find(b => words.test(b.textContent) || words.test(b.attrs['aria-label'] || ''));

const tests = {
  // Every line of a letter is a paragraph, and between two of them there was a whole empty line: a poem fell into single verses.
  async 'what was written line under line stays together in a letter'() {
    const { rich } = await import('../web/ui/kit.js'), css = readFileSync(new URL('../web/ark.css', import.meta.url), 'utf8'), of = t => rich(t).map(e => [e.tag, e.className, ...(e.tag === 'ul' ? [e.children.length] : [])].filter(Boolean).join(' '));
    assert.deepEqual(of('Dear Captain,\n\nthe pond is still,\nthe carp are up,\n \nand somebody\nhas left a cup.\n\n\nYours,\nQwen'), ['p', 'p gap', 'p', 'p gap', 'p', 'p gap', 'p']); assert.deepEqual(of('We need:\n- tea\n- a ladder\n\n- luck\nand time'), ['p', 'ul 2', 'ul gap 1', 'p']);
    assert.deepEqual(of('# The hold\nthree boxes\n\n## The lamp\n```\nring()\n\nwait()\n```\nand\n\n```\nstop()\n```'), ['h4', 'p', 'h4 gap', 'pre', 'p', 'pre gap']); assert.deepEqual(rich('First:\n3. oil\n4) wick\n- a match')[1].children.map(e => e.getAttribute('data-n')), ['3.', '4)', null], 'what has a number keeps it');
    const [, size, high] = css.match(/\.letter p, \.letter li \{ font: 500 ([\d.]+)px\/([\d.]+) /).map(Number), rule = +css.match(/div\.letter \{ background: repeating-linear-gradient\([^)]*?27px, #\w+ 27px (\d+)px\)/)[1], gap = +css.match(/\.letter \* \+ \.gap \{ margin-top: (\d+)px \}/)[1];
    assert.ok(Math.abs(size * high - rule) < .01, 'one line of writing is one line of the paper'); assert.equal(gap, rule, 'and so is an empty one'); for (const what of [/div\.letter h4 \{ line-height: (\d+)px \}/, /\.letter pre \{ margin: 0; padding: 0 9px; line-height: (\d+)px \}/]) assert.equal(+css.match(what)[1], rule, 'and headings and code are no higher');
  },
  'what came out of one project hangs in one frame'() {
    const { ship } = aboard(), all = frames(ship, HERS); assert.deepEqual(all.map(f => f.w ? f.w.id : f.p.title), ['The Lantern Walk', 9, 6], 'what was hung last comes first, and one alone is a frame like any other');
    assert.equal(all[0].n, 3); assert.deepEqual(all[0].mine.map(w => w.id), [7, 5, 8], 'in front the one that is called like it, and then the newest');
    ship.S.projects[0].hung = 12; assert.equal(frames(ship, HERS)[0].n, 12, 'also those that have not been leafed to yet'); assert.deepEqual(frames(ship, HERS.slice(0, 2)).map(f => f.n || f.w.id), [9, 12], 'one of them is enough to know');
    assert.deepEqual(frames(ship, [piece(3, 'gemma', 'a wrapped present', { project: 1, wrapped: true }), HERS[1], HERS[2]]).map(f => f.w ? f.w.id : f.mine.length), [2, 3], 'a present does not tell what it belongs to');
    ship.S.projects = []; assert.equal(frames(ship, HERS).length, 5, 'a project that is not on the board any more holds nothing together');
  },
  async 'and that frame opens the project, with what they have made of it'() {
    for (const stored of [undefined, true]) {          // a ship from before knows nothing of works in a project: the page looks for itself
      const app = aboard({ reply: () => ({ ...WALK, log: [], ...(stored && { works: [...HERS.filter(w => w.project === 1), piece(2, 'claude', 'The first try', { project: 1, stored: 77 })] }) }) }); await gallery(app); assert.deepEqual(names(app), ['The Lantern Walk', 'Ants', 'Alone in it']);
      await button(app, /^The Lantern Walk, 3 pieces$/).fire('click'); await soon(); assert.deepEqual(app.did, [['project', { id: 1 }]]); assert.deepEqual(names(app), ['The Lantern Walk', 'The bridge', 'My lantern', ...(stored ? ['The first try'] : [])]); assert.equal(/In the storeroom, 1/.test(body(app).textContent), !!stored);
      await button(app, /^The bridge$/).fire('click'); assert.deepEqual(app.did.at(-1), ['open', 'work', 5]);
    }
    const app = aboard({ works: [], reply: () => ({ ...WALK, log: [] }) }); await project(app, 1); assert.doesNotMatch(body(app).textContent, /made of it|storeroom/, 'nothing yet');
  },
  // A long guestbook squeezed a text to one line, and no page was ever higher than 620 dots.
  async 'the piece gets the room, and what is said about it lies beside it'() {
    const app = aboard({ reply: (v, { id }) => ({ ...HERS[0], id, kind: { 1: 'text', 2: 'page', 3: 'sound', 4: 'wrapped' }[id], wrapped: id === 4, text: 'Once.', guests: [{ who: 'qwen', loved: 'The stairs.', ts: 2000 }] }) }), one = q => body(app).querySelector(q);
    for (const [id, large, what] of [[1, true, 'pre.work'], [2, true, 'iframe.work'], [3, false, 'iframe.work'], [4, false, 'p.wrapping']]) { await work(app, id); assert.ok(one(what), what); assert.equal(app.cards.open.el.className.split(' ').includes('exhibit'), large, what); assert.match(one('.beside').textContent, /Gemma.*Guestbook.*Qwen.*The stairs/); }
    await work(app, 1); one('pre.work').scrollTop = 300; one('.beside').scrollTop = 90; await one('form').fire('submit'); await soon(); assert.deepEqual(app.did.map(d => d[0]).slice(-2), ['sign', 'work']); assert.deepEqual([one('pre.work').scrollTop, one('.beside').scrollTop], [300, 90], 'whoever signs keeps their place');
    const css = readFileSync(new URL('../web/ark.css', import.meta.url), 'utf8'); assert.match(css, /\.card \.body \{[^}]*grid-auto-rows: max-content/); assert.match(css, /\.exhibit \.work \{ height: 100%; max-height: none \}/);
  },
  async 'a program runs right where it hangs, and is put away again'() {
    globalThis.getComputedStyle = () => ({}); El.prototype.getBoundingClientRect = () => ({ width: 0 }); const row = t => [[t, '', '', 0]], seen = { id: 5, n: 1, wide: 100, tall: 2, rows: { 0: row('who? '), 1: [] }, past: [], at: [5, 0, true], over: null, size: null, off: false, whole: true };
    const app = aboard({ reply: (v, { id }) => (v === 'work' ? { ...HERS[0], id, kind: 'text', text: 'Once.', runs: ['a.py', 'b.py'], guests: [] } : v === 'run_it' ? structuredClone(seen) : v === 'playing' ? { n: 1 } : null) }); await work(app, 1);
    await button(app, /^Run a.py$/).fire('click'); await soon(); await soon(); const [, ask] = app.did.find(d => d[0] === 'run_it'); assert.equal(ask.work, 1); assert.equal(ask.name, 'a.py'); assert.ok(ask.wide >= 80 && ask.tall >= 24); assert.match(body(app).textContent, /who\? .*It is running/); assert.equal(body(app).querySelector('pre.work'), null);
    const tty = body(app).querySelector('pre.tty'); for (const key of ['a', 'Enter', 'Tab', 'Shift']) await tty.fire('keydown', { key }); await soon(); assert.deepEqual(app.did.filter(d => d[1].do).flatMap(d => d[1].do), [['keys', 'a'], ['keys', 'enter']]);
    app.hear({ type: 'play', data: { id: 5, n: 2, rows: { 1: [['Aye', '#7fc97f', '', 1]] }, past: [row('gone')], at: [0, 1, true], over: 2 } }); app.hear({ type: 'play', data: { id: 4, n: 3, rows: { 1: row('of another') } } }); assert.match(tty.textContent, /gone.*Aye/); assert.match(body(app).textContent, /ended with an error \(2\)/); assert.doesNotMatch(tty.textContent, /another/);
    await button(app, /^Put it away$/).fire('click'); await soon(); assert.deepEqual(app.did.find(d => d[0] === 'enough')[1], { id: 5 }); assert.equal(body(app).querySelector('pre.work').textContent, 'Once.');
  },
  async 'a copy to keep, and where it lies'() {
    const app = aboard({ reply: (v, { id }) => (v === 'work' ? { ...HERS[0], id, kind: 'page', path: '/9/', guests: [] } : { at: '~/Documents/x, by Gemma', open: 'Open me.html', again: false }) }); await work(app, 9);
    await button(app, /^Keep a copy$/).fire('click'); await soon(); assert.deepEqual(app.did.find(d => d[0] === 'keep')[1], { id: 9 }); assert.match(body(app).textContent, /yours now, in ~\/Documents\/x, by Gemma\. To see it, open “Open me.html”/); assert.ok(!button(app, /^Keep a copy$/));
    app.hear({ type: 'work', data: { id: 9, again: true } }); await soon(); await soon(); assert.ok(button(app, /^Keep a copy$/), 'a newer one hangs there now');
  },
  async 'the gallery lies there whole, and what is older finds its place in the frame'() {
    const many = Array.from({ length: 60 }, (_, i) => piece(100 + i, 'qwen', `No. ${100 + i}`, i === 5 ? { project: 1 } : {})).reverse(), app = aboard({ works: many, reply: () => [piece(9, 'gemma', 'Ants'), piece(8, 'gemma', 'My lantern', { project: 1 })] });
    await gallery(app); assert.deepEqual(app.did, [['older', { what: 'works', before: 100 }]], 'nobody has to leaf'); assert.equal(names(app).length, 61, 'sixty, one of them two pieces now, and one more'); assert.ok(names(app).includes('The Lantern Walk')); assert.ok(!names(app).includes('My lantern'));
    app.hear({ type: 'lists', data: {} }); await soon(); assert.equal(names(app).length, 61, 'also when something is hung meanwhile'); assert.deepEqual(app.did.length, 2);
  },
  // It showed a copy at first: what had been tidied away stayed on the wall, and whatever was pushed over the border was gone.
  async 'and the wall is as it is now, however much hangs there'() {
    let hangs = Array.from({ length: 75 }, (_, i) => piece(i + 1, 'qwen', `No. ${i + 1}`)).reverse(); const page = before => hangs.filter(w => w.id < before).slice(0, 60), app = aboard({ works: page(999), reply: (v, a) => page(a.before) }), wall = () => names(app).map(n => +n.slice(4)).sort((a, b) => a - b), news = async () => { app.ship.S.works = page(999); app.hear({ type: 'lists', data: {} }); await soon(); };
    await gallery(app); assert.equal(wall().length, 75);
    hangs = hangs.filter(w => w.id > 10); await news(); assert.deepEqual(wall(), hangs.map(w => w.id).reverse(), 'ten of them rest in the storeroom now');
    hangs = [...[79, 78, 77, 76].map(n => piece(n, 'gemma', `No. ${n}`)), ...hangs]; await news(); assert.deepEqual(wall(), hangs.map(w => w.id).reverse(), 'and four are new');
  },
  // The captain walked to the gallery and then from girl to girl, only to see what had been added.
  async 'what is new says so until the captain has opened it, and a newer one is new again'() {
    kept.delete('gallery'); const now = Date.now() / 1000, W = HERS.map((w, i) => ({ ...w, ts: now - [60, 120, 180, 9e4, 9e5][i] })), app = aboard({ works: W, reply: (v, a) => ({ ...W.find(w => w.id === a.id), guests: [], text: '' }) }), signs = () => body(app).querySelectorAll('.new').map(e => e.textContent), changed = []; app.changed = w => changed.push(w);
    assert.deepEqual(unseen(W).map(w => w.id), [9, 8, 7], 'on the first day: what was hung since yesterday'); await gallery(app); assert.deepEqual(names(app), ['Ants', 'The Lantern Walk', 'Alone in it']); assert.deepEqual(signs(), ['new', '2 new']); await button(app, /^New, 3$/).fire('click'); assert.deepEqual(names(app), ['Ants', 'My lantern', 'The Lantern Walk'], 'one by one, the newest first');
    await work(app, 9, { back: true }); assert.deepEqual(changed, ['gallery']); app.cards.back(); await soon(); assert.deepEqual(names(app), ['My lantern', 'The Lantern Walk'], 'and back to the same place'); W[0].ts = now + 5; assert.deepEqual(unseen(W).map(w => w.id), [9, 8, 7], 'a newer one hangs there');
    assert.deepEqual(unseen([{ ...W[1], wrapped: true }]), [], 'a present gives nothing away'); await gallery(app); await button(app, /^I have seen the new ones$/).fire('click'); await soon(); assert.deepEqual([unseen(W), signs(), button(app, /^New,/), button(app, /^I have seen/)], [[], [], undefined, undefined]);
    kept.set('gallery', 'not a list'); assert.equal(unseen(W).length, 3, 'whatever was in that place before'); kept.delete('gallery');
  },
  async 'whose they are, and what they are called'() {
    const app = aboard(), find = () => body(app).querySelector('input'); await gallery(app); await button(app, /^Qwen, 2$/).fire('click'); assert.deepEqual(names(app), ['The bridge', 'The Lantern Walk'], 'all of hers, also those that hang together with others'); assert.equal(button(app, /^Qwen, 2$/).attrs['aria-pressed'], 'true'); assert.equal(button(app, /^Everything, 5$/).attrs['aria-pressed'], 'false');
    await button(app, /^Everything, 5$/).fire('click'); find().value = ' LANTERN'; await find().fire('input'); assert.deepEqual(names(app), ['The Lantern Walk', 'My lantern'].sort((a, b) => HERS.find(w => w.title === b).ts - HERS.find(w => w.title === a).ts)); find().value = 'submarine'; await find().fire('input'); assert.deepEqual(names(app), []); assert.match(body(app).textContent, /Nothing here is called that/);
    await button(app, /^The project board, 2$/).fire('click'); await soon(); assert.equal(app.cards.open.key, 'projects'); app.cards.back(); await soon(); assert.equal(app.cards.open.key, 'gallery');
  },
  // Ctrl+F knows only the day that lies there.
  async 'looking for something in the logbook'() {
    El.prototype.scrollIntoView ??= () => {}; Object.assign(globalThis, { IntersectionObserver: globalThis.IntersectionObserver || class { observe() {} unobserve() {} disconnect() {} } }); const say = (id, who, text, day, ts = 1e6 + id) => ({ id, type: 'say', who, room: 'lounge', ts, data: { text }, day }), days = ['2026-12-27', '2026-12-26', '2026-12-20'], had = [say(9, 'gemma', 'A lighthouse for <snails>.', days[0]), say(5, 'qwen', `${'So it was. '.repeat(40)}And a Lighthouse at the end.`, days[2])]; let more = false, broken = false;
    const app = aboard({ more: { rooms: { lounge: { name: 'the lounge' }, chapel: { name: 'the chapel' } } }, reply: (v, a) => { if (v === 'search_log') { if (broken) throw new Error('x'); return { events: a.before ? [say(2, 'claude', 'An older lighthouse', days[2])] : had, more: more && !a.before }; } return a.date ? { date: a.date, name: `Day ${a.date}`, feasts: [], line: '', events: [say(4, 'qwen', 'Before it.'), had[1], say(6, 'gemma', 'After it.')] } : days.map(day => ({ day })); } });
    app.ship.S.seats.forEach(s => { s.bodies = 1; }); const asks = () => app.did.filter(d => d[0] === 'search_log').map(d => d[1]), input = () => body(app).querySelector('input'), hits = () => body(app).querySelectorAll('.piece').map(p => p.textContent);
    await logbook(app); assert.equal(app.cards.open.h.textContent, 'Day 2026-12-27'); assert.ok(!body(app).querySelectorAll('option').some(o => /chapel/.test(o.textContent)));
    for (const v of ['l', 'li', 'lighthouse']) { input().value = v; await input().fire('input'); } assert.equal(asks().length, 0, 'not at every letter'); await soon(300); assert.deepEqual(asks(), [{ words: 'lighthouse', by: '', room: '', kind: '', days: 0, before: 0 }]);
    assert.equal(hits().length, 2); assert.equal(hits()[0], 'A lighthouse for <snails>.'); assert.ok(hits()[1].startsWith('…') && hits()[1].length < 200, 'the piece around the word'); assert.deepEqual(body(app).querySelectorAll('mark').map(m => m.textContent), ['lighthouse', 'Lighthouse']); assert.deepEqual(body(app).querySelectorAll('h3').map(e => e.textContent.replace(',', '')), ['Sunday 27 December 2026', 'Sunday 20 December 2026']);
    more = true; await button(app, /^Gemma$/).fire('click'); await soon(20); assert.equal(asks().at(-1).by, 'gemma'); assert.equal(button(app, /^Gemma$/).attrs['aria-pressed'], 'true'); await button(app, /^Older ones$/).fire('click'); await soon(); assert.equal(asks().at(-1).before, 5); assert.equal(hits().length, 3);
    await body(app).querySelectorAll('.project')[1].fire('click'); await soon(20); assert.equal(app.cards.open.h.textContent, 'Day 2026-12-20'); const spot = body(app).querySelectorAll('.spot'); assert.equal(spot.length, 1); assert.match(spot[0].textContent, /Lighthouse at the end/); assert.doesNotMatch(spot[0].textContent, /Before|After/);
    await button(app, /Back to what was found/).fire('click'); await soon(); assert.equal(hits().length, 3, 'everything is still there'); assert.equal(input().value, 'lighthouse'); broken = true; await button(app, /^Everybody$/).fire('click'); await soon(20); assert.equal(hits().length, 0); assert.match(body(app).textContent, /The ship does not answer/);
    input().value = ''; await input().fire('input'); await soon(); assert.match(app.cards.open.h.textContent, /^Day /, 'nothing to look for: the day lies there again');
  },
  // The storeroom folded up again whenever anything happened aboard, and a page that came just while the wall was laid anew went onto one that lay there no longer.
  async 'no page is lost that the captain has leafed to'() {
    const had = Array.from({ length: 150 }, (_, i) => piece(i + 1, 'qwen', `No. ${i + 1}`)).reverse(), page = before => had.filter(w => w.id < before).slice(0, 60), slow = [];
    for (const [open, stored] of [[storeroom, 5]]) {
      had.forEach(w => { w.stored = stored; }); const app = aboard({ works: page(999), reply: async (v, a) => { const ms = slow.shift(); if (ms) await soon(ms); return page(a.before); } }), n = () => names(app).length, more = () => button(app, /^Older ones$/), news = () => app.hear({ type: 'lists', data: {} });
      await open(app); assert.equal(n(), 60); await more().fire('click'); assert.equal(n(), 120); news(); await soon(); assert.equal(n(), 120, 'still as far'); slow.push(12); const press = more().fire('click'); news(); await soon(); assert.equal(n(), 120); await press; await soon(); assert.equal(n(), 150, 'laid anew while they leafed on'); assert.equal(more(), undefined);
      await open(app); slow.push(12, 24); const second = more().fire('click'); news(); await second; await soon(40); assert.equal(n(), 120, 'and while it was being laid'); assert.ok(more());
    }
  },
  // Two answers under way at once overtook each other: an older wall came over a newer one, and what the late one had taken hold of (a note, a heading, the pencils of a slip) was on no paper any more.
  async 'one look at a time, and in the end it is what hangs there now'() {
    let hangs = [HERS[0]]; const slow = [], reply = async () => { const now = hangs, ms = slow.shift(); if (ms) await soon(ms); return now; }, app = aboard({ reply }), look = () => app.hear({ type: 'lists', data: {} }); await storeroom(app);
    slow.push(9); look(); hangs = HERS.slice(0, 2); look(); look(); hangs = HERS; look(); await soon(); assert.deepEqual(names(app), ['Ants']); await soon(25); assert.equal(names(app).length, 5); assert.equal(app.did.length, 3, 'one look was enough for all who asked meanwhile');
    answers(async () => { await soon(5); throw Object.assign(new Error('asleep'), { away: true }); }); hangs = []; look(); look(); await soon(25); assert.equal(names(app).length, 5, 'a ship that does not answer takes nothing off the paper'); answers(reply); hangs = HERS.slice(0, 1); look(); await soon(); assert.deepEqual(names(app), ['Ants']);
  },
  async 'and whatever a card takes hold of lies on its paper'() {
    const app = aboard(), pencil = h('button', null, 'pencil'); let n = 0, busy = 0; const build = async card => { assert.equal(++busy, 1); const day = ++n; await soon(day === 2 ? 9 : 1); busy--; if (day === 5) throw new Error('No such day.'); card.title(`Day ${day}`); return [h('p', null, `Day ${day}`), pencil]; }, turn = () => app.cards.refresh(build);
    const card = await app.cards.show('x', 'X', build); assert.deepEqual(await Promise.all([turn(), turn(), turn()]), [true, true, true]); assert.equal(card.h.textContent + body(app).textContent, 'Day 3Day 3pencil'); assert.equal(await turn(), true); await turn(); assert.equal(body(app).textContent, 'No such day.'); assert.equal(await turn(), true); assert.equal(body(app).textContent, 'Day 6pencil');
    const last = [turn(), turn()]; app.cards.close(); assert.deepEqual(await Promise.all(last), [undefined, undefined]); assert.equal(n, 7, 'nobody looks for a card that has been put away'); assert.equal(await turn(), undefined);
  },
  // It asked for a look under a name that no card had, so whatever they wrote on it showed only when it was opened again.
  async 'the wall calendar shows what somebody has just written on it'() {
    const days = [{ id: 'a', date: '2026-12-26', name: 'St Stephen', line: '' }], app = aboard({ more: { feasts: { date: '2026-12-25', own: [], skipped: [] } }, reply: (v, { year }) => days.filter(d => d.date.startsWith(year)) }); await almanac(app); assert.match(body(app).textContent, /St Stephen/);
    days.push({ id: 'b', date: '2026-12-27', name: 'Whale day', line: '' }); app.hear({ type: 'feasts', data: {} }); await soon(); assert.match(body(app).textContent, /St Stephen.*Whale day/);
  },
  async 'and leaves alone the day that the captain is writing'() {
    const days = [], sent = [], F = { date: '2026-12-25', own: [], skipped: [] }, app = aboard({ more: { feasts: F }, reply: (v, a) => { if (a.year) return days.filter(d => d.date.startsWith(a.year)); sent.push(a); return {}; } }), line = () => body(app).querySelectorAll('input, select'), write = (...v) => line().forEach((e, i) => { e.value = v[i]; }), says = () => line().map(e => e.value);
    await almanac(app); assert.deepEqual(says(), ['', '', '']); write('Grandmother comes', '9', '2'); days.push({ id: 'b', date: '2026-12-27', name: 'Whale day', line: '' }); app.hear({ type: 'feasts', data: {} }); await soon(); assert.match(body(app).textContent, /Whale day/); assert.deepEqual(says(), ['Grandmother comes', '9', '2'], 'somebody hung a star on the tree meanwhile');
    body(app).querySelector('form').fire('submit'); await soon(); assert.deepEqual(sent, [{ add: 'Grandmother comes', date: '02-09' }]); assert.deepEqual(says(), ['', '', ''], 'written down, and there is room for the next one');
    await birthdays(app); await button(app, /^Give her one$/).fire('click'); await soon(); write('4', '5'); app.hear({ type: 'feasts', data: {} }); await soon(); assert.deepEqual(says(), ['4', '5']); body(app).querySelector('form').fire('submit'); await soon(); assert.deepEqual(sent.at(-1), { whom: 'gemma', date: '05-04' }); assert.deepEqual(says(), []);
  },
  async 'the logbook ends where its days end'() {
    Object.assign(globalThis, { IntersectionObserver: class { observe() {} disconnect() {} } }); const days = ['2026-12-25', '2026-12-24', '2026-12-23'], app = aboard({ reply: (v, { date }) => (date ? { name: `Day ${date}`, date, feasts: [], events: [], line: '' } : days.map(day => ({ day }))) });
    await logbook(app); const back = button(app, /^The day before$/), on = button(app, /^The day after$/); await Promise.all(Array.from({ length: 9 }, () => back.fire('click'))); await soon(); assert.equal(app.cards.open.h.textContent, 'Day 2026-12-23', 'pressed more often than there are days'); await Promise.all([on, on, on, on].map(b => b.fire('click'))); await soon(); assert.equal(app.cards.open.h.textContent, 'Day 2026-12-25');
  },
  async 'a note is never taken out of the hand of the captain'() {
    let log = [], wait = 0; const app = aboard({ reply: async (v, a) => { if (a.do === 'note') { log = [{ who: 'captain', ts: 1, text: a.text }, ...log]; return {}; } const now = [...log]; if (wait) await soon(wait); return { ...WALK, log: now, works: HERS.filter(w => w.project === 1) }; } }), pen = () => body(app).querySelector('input'), notes = () => body(app).querySelector('ol.log2').children.length, on = (type, data = { id: 1 }) => app.hear({ type, data });
    await project(app, 1); wait = 9; on('project'); const mine = pen(); mine.focus(); mine.value = 'Dear all'; log = [{ who: 'qwen', ts: 1, text: 'A new shape' }]; await soon(20); assert.equal(pen(), mine, 'begun while the card was looking again'); assert.equal(notes(), 0); wait = 0;
    on('project'); on('work'); on('lists'); await soon(); assert.equal(pen(), mine); assert.equal(mine.value, 'Dear all'); mine.up.fire('submit'); await soon(); assert.equal(notes(), 2, 'pinned, and now the card shows what is new as well'); assert.equal(pen().value, '');
    pen().focus(); on('project'); log = [{ who: 'gemma', ts: 2, text: 'Mine too' }, ...log]; await soon(); assert.equal(notes(), 2); pen().blur(); on('lists'); await soon(); assert.equal(notes(), 3, 'they only looked at it');
    wait = 9; on('project'); wait = 0; on('project'); await soon(25); pen().value = 'I love the third'; on('project'); await soon(); assert.equal(pen().value, 'I love the third', 'also after two looks at once, of which the first one took longer');
  },
  async 'what the project has made is all there, also behind a ship from before'() {
    const app = aboard({ works: [piece(200, 'qwen', 'New'), piece(199, 'gemma', 'Newer moon', { project: 1 })], reply: () => ({ ...WALK, log: [] }) }), mine = [piece(3, 'qwen', 'Moon', { project: 1 }), piece(199, 'gemma', 'Older moon', { project: 1 })];
    await project(app, 1, { back: true, mine }); assert.deepEqual(names(app), ['Newer moon', 'Moon']); app.ship.S.works = [piece(201, 'claude', 'Third moon', { project: 1 }), ...app.ship.S.works];
    app.hear({ type: 'work', data: { id: 201 } }); await soon(); app.hear({ type: 'lists', data: {} }); await soon(); assert.deepEqual(names(app), ['Third moon', 'Newer moon', 'Moon'], 'and what is hung meanwhile');
  },
  async 'a list that the captain has opened stays open'() {
    const app = aboard({ reply: () => ({ ...WALK, log: [], works: [HERS[2], piece(2, 'claude', 'The first try', { project: 1, stored: 77 })] }) }), list = () => body(app).querySelector('details.stored'); await project(app, 1); assert.ok(!('open' in list().attrs)); list().open = true;
    app.hear({ type: 'tidy', data: {} }); app.hear({ type: 'lists', data: {} }); await soon(); assert.equal(app.did.length, 2); assert.ok('open' in list().attrs);
  },
  async 'nothing is offered that the ship behind the page cannot do yet'() {
    const app = aboard(); await gallery(app); assert.equal(body(app).querySelectorAll('.frame').length, 3, 'three frames'); assert.doesNotMatch(body(app).textContent, /storeroom|tidy|broom/);
  },
  async 'the captain asks them to tidy up, and looks into the storeroom'() {
    const T = { n: 1, broom: { who: 'qwen', ts: 5 }, asked: null }; let app = aboard({ more: { storeroom: T }, reply: v => (v === 'tidy' ? ['gemma', 'qwen'] : [piece(2, 'gemma', 'Old boats', { stored: 8 })]) }); await gallery(app); assert.match(body(app).textContent, /The storeroom, 1.*The golden broom is with Qwen, who tidied last/);
    await button(app, /^Ask them to tidy up$/).fire('click'); await soon(); assert.deepEqual(app.did, [['tidy', {}]]); assert.match(app.signs[0][0], /^Gemma and Qwen will read it/);
    await button(app, /^The storeroom, 1$/).fire('click'); await soon(); assert.equal(app.did.at(-1)[1].what, 'storeroom'); assert.deepEqual(names(app), ['Old boats']);
    app = aboard({ works: [], more: { storeroom: { ...T, broom: null } } }); await gallery(app); assert.match(body(app).textContent, /everything rests in the storeroom/); assert.doesNotMatch(body(app).textContent, /broom/);
    app = aboard({ reply: () => [] }); await storeroom(app); assert.match(body(app).textContent, /Empty shelves/);
  },
  async 'who has taken an idea out of the jar, and what they say about it'() {
    const idea = (id, taken, more = {}) => ({ id, ts: 1, text: `Idea ${id}`, to_whom: null, taken, ...more }), I = [idea(3, null, { to_whom: 'gemma' }), idea(2, 'qwen,gemma', { said: { gemma: 'Mine is better.' } }), idea(1, 'claude')], text = app => body(app).textContent; let app = aboard({ more: { ideas: I, storeroom: { n: 0 } } }); await ideas(app);
    assert.match(text(app), /more than one of them can take the same.*Idea 3for Gemma, .*Taken, 2.*Idea 2Qwen and Gemma took this one.Gemma: “Mine is better.”Idea 1Claude took this one./); assert.ok(!('open' in body(app).querySelector('details').attrs)); body(app).querySelector('details').open = true; app.hear({ type: 'lists', data: {} }); await soon(); assert.ok('open' in body(app).querySelector('details').attrs);
    app = aboard({ more: { ideas: I.slice(2) } }); await ideas(app); assert.doesNotMatch(text(app), /more than one/, 'the ship from before gives each idea to one of them'); assert.ok('open' in body(app).querySelector('details').attrs, 'nothing else is in the jar');
  },
  async 'and a piece says where it belongs'() {
    const app = aboard({ reply: (v, { id }) => ({ ...HERS.find(w => w.id === id), guests: [], stored: id === 8 ? 5 : null }) }); await work(app, 8); assert.match(body(app).textContent, /from “The Lantern Walk”.*It rests in the storeroom/); await work(app, 9); assert.doesNotMatch(body(app).textContent, /from “|storeroom/);
  },
  async 'a Captain’s star marks a piece and a project, and filters the wall'() {
    kept.delete('gallery'); const now = Date.now() / 1000;
    const W = HERS.map((w, i) => ({ ...w, ts: now - [60, 120, 180, 9e4, 9e5][i], starred: i === 0 ? 500 : null }));
    let workStar = 500, projStar = null;
    const app = aboard({
      works: W,
      more: { boat: { pieces: [], stars: { works: [], projects: [] } } },
      reply: (v, a) => {
        if (v === 'star') {
          if (a.work) { workStar = workStar ? null : 600; return { work: a.work, starred: workStar, title: 'Ants' }; }
          projStar = projStar ? null : 700; return { project: a.project, starred: projStar, title: WALK.title };
        }
        if (v === 'work') return { ...W.find(w => w.id === a.id), starred: a.id === 9 ? workStar : null, guests: [], text: 'Once.' };
        if (v === 'project') return { ...WALK, starred: projStar, log: [], works: W.filter(w => w.project === 1) };
        return {};
      },
    });
    // Gallery wall: starred piece has both `.star` and `.new` badges, and `Starred, 1` filter chip works
    await gallery(app);
    assert.equal(body(app).querySelectorAll('.frame .star').length, 1);
    assert.equal(body(app).querySelectorAll('.frame .new').length, 2);
    assert.ok(button(app, /Starred, 1$/));
    await button(app, /Starred, 1$/).fire('click'); assert.deepEqual(names(app), ['Ants']); assert.equal(button(app, /Starred, 1$/).attrs['aria-pressed'], 'true');

    // Piece card: Captain's star toggles in place without reloading iframe.work, alongside `Into the Life Boat`
    await work(app, 9);
    const starB = () => body(app).querySelector('button.star'), frameEl = body(app).querySelector('iframe.work'), workCallsBefore = app.did.filter(d => d[0] === 'work').length;
    assert.ok(frameEl);
    assert.equal(starB().textContent, 'Starred for the Life Boat'); assert.equal(starB().attrs['aria-pressed'], 'true');
    assert.ok(button(app, /^Into the Life Boat$/), 'direct Life Boat link stays');
    await starB().fire('click'); await soon();
    assert.deepEqual(app.did.find(d => d[0] === 'star'), ['star', { work: 9 }]);
    assert.equal(starB().textContent, 'Captain’s star'); assert.equal(starB().attrs['aria-pressed'], 'false'); assert.ok(!starB().disabled); assert.equal(app.signs.length, 0, 'unstarring is quiet');
    assert.equal(body(app).querySelector('iframe.work'), frameEl, 'interactive iframe is not reloaded');
    assert.equal(app.did.filter(d => d[0] === 'work').length, workCallsBefore, 'no redundant work rebuild');
    await starB().fire('click'); await soon();
    assert.equal(starB().textContent, 'Starred for the Life Boat'); assert.equal(starB().attrs['aria-pressed'], 'true'); assert.ok(!starB().disabled); assert.match(app.signs[0][0], /Starred “Ants” for the Life Boat/);
    app.hear({ type: 'boat', data: { do: 'unstar', work: 9 } }); await soon();
    assert.equal(starB().textContent, 'Captain’s star'); assert.equal(body(app).querySelector('iframe.work'), frameEl, 'SSE star update also keeps iframe intact');
    app.hear({ type: 'boat', data: { do: 'star', work: 9 } }); await soon();
    assert.equal(starB().textContent, 'Starred for the Life Boat');

    // Piece already in the Life Boat: omits star button when unstarred, allows unstarring when previously starred
    app.ship.S.boat.pieces = [{ folder: 'projects/ants', work: 9, is: 'out' }];
    workStar = null; await work(app, 9); assert.equal(starB(), null, 'no star button for unstarred piece already in Life Boat');
    workStar = 600; await work(app, 9); assert.ok(starB());
    await starB().fire('click'); await soon(); assert.ok(starB().up.hidden, 'unstarring an aboard piece hides the star row');
    app.ship.S.boat.pieces = []; W[0].starred = workStar = 600;

    // Project card: Captain's star toggles in place even while typing in "Leave them a note…"
    await project(app, 1);
    const pen = body(app).querySelector('input'), projCallsBefore = app.did.filter(d => d[0] === 'project').length;
    pen.value = 'Draft note in progress';
    assert.equal(starB().textContent, 'Captain’s star'); assert.equal(starB().attrs['aria-pressed'], 'false');
    await starB().fire('click'); await soon();
    assert.deepEqual(app.did.filter(d => d[0] === 'star').at(-1), ['star', { project: 1 }]);
    assert.equal(starB().textContent, 'Starred for the Life Boat'); assert.equal(starB().attrs['aria-pressed'], 'true'); assert.ok(!starB().disabled);
    assert.equal(pen.value, 'Draft note in progress', 'draft note stays untouched');
    assert.equal(app.did.filter(d => d[0] === 'project').length, projCallsBefore, 'no rebuild while typing');
    assert.equal(app.ship.S.projects[0].starred, 700);
    await gallery(app);
    assert.equal(body(app).querySelectorAll('.frame .star').length, 2, 'piece frame and starred project stack both carry stars');
    assert.ok(button(app, /Starred, 4$/), 'starred piece plus 3 pieces in starred project');
    // Without any starred items, the Starred filter chip is hidden
    W.forEach(w => { w.starred = null; }); app.ship.S.projects.forEach(p => { p.starred = null; });
    await gallery(app); assert.equal(button(app, /Starred,/), undefined);
    kept.delete('gallery');
  },
};
const name = process.argv[2]; if (name === '--list') console.log(Object.keys(tests).join('\n')); else await tests[name]();
