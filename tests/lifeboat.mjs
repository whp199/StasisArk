// The Life Boat on the captain's page, without a browser: what lies in it, captain scrutiny flags, what would go out, and that nothing goes by a slip of the hand.
// test_lifeboat_page.py runs this. usage: node lifeboat.mjs NAME
import assert from 'node:assert/strict';
import { El, answers, clock } from './window.mjs';

const { heard, lifeboat, piece, propose } = await import('../web/ui/lifeboat.js'), { pull, slip, tell, yours } = await import('../web/ui/harbour.js'), { work } = await import('../web/ui/shows.js'), { logbook } = await import('../web/ui/logbook.js'), { Cards } = await import('../web/ui/cards.js'), { bridge } = await import('../web/ui/bridge.js'), { need, seen, used } = await import('../web/art/made.js');

const soon = (ms = 3) => new Promise(r => setTimeout(r, ms)), URL_ = 'https://github.com/somebody/LIFEBOAT', TREE = 'a1b2c3d4e5f6'.repeat(3);
const lies = (folder, title, who, more = {}) => ({ folder, title, words: '', makers: who.map(id => ({ id, name: id[0].toUpperCase() + id.slice(1) })), open: 'index.html', work: null, cover: '', files: 3, bytes: 2048, tree: TREE, is: 'out', ...more });
const GLOBE = lies('projects/snow-globe', 'Snow globe', ['gemma'], { cover: 'cover.jpg', work: 5 }), CARP = lies('stories/the-carp', 'The carp', ['qwen'], { is: 'new' }), POND = lies('art/pond', 'Pond', ['gemma', 'qwen'], { is: 'changed' }), GONE = lies('art/old', 'Old', ['gemma'], { is: 'gone' });
const wish = (id, who, state = 'open', more = {}) => ({ id, who, state, to: 'seniors', on: 'LIFEBOAT', title: `Piece ${id}`, given: 1, project: null, plus: 3, minus: 0, words: 0, updated: 1, ts: 1, ...more });
// The page's own cards in a ship that only answers what `reply` says. `did`: what was asked of the ship. `signs`: what the captain was told.
function aboard({ boat = {}, reply = () => ({}), ...more } = {}) {
  const did = [], signs = [], ears = new Set(), S = { captain: { name: 'Captain', look: {}, room: 'lounge' }, seats: [['claude', 'senior'], ['neon', 'senior'], ['astra', 'senior'], ['gemma', 'junior'], ['qwen', 'junior'], ['glimmer', 'junior']].map(([id, kin]) => ({ id, kin, name: id[0].toUpperCase() + id.slice(1), look: {}, ...(id === 'glimmer' && { bodies: 2 }) })), works: [], projects: [], given: [], pulls: [], boat: boat && { address: URL_, there: true, at: '~/x', tip: 'abc', out: { commit: 'c', ts: 2, by: 'claude' }, been: true, pieces: [GLOBE, CARP, POND, GONE], flagged: {}, blocked: {}, asked: [], ...boat }, ...more };
  answers(async (verb, a) => { did.push([verb, a]); return reply(verb, a); });
  const ship = { S, seat: id => S.seats.find(s => s.id === id), name: id => ship.seat(id)?.name || { seniors: 'the senior crew', captain: 'Captain' }[id] || 'Somebody', whose: id => `${ship.name(id)}'s`, they: id => (ship.seat(id)?.bodies ? { s: '', them: 'them', her: 'their' } : { s: 's', them: 'her', her: 'her' }), place: r => ({ lifeboat: 'the Life Boat', workshop: 'the workshop' }[r] || `the ${r}`), hear: f => { ears.add(f); return () => ears.delete(f); }, fresh() {} };
  const app = { ship, did, signs, toast: (...a) => signs.push(a), hear: async ev => { for (const f of [...ears]) f(ev); await soon(); }, open: (kind, ...a) => did.push(['open', kind, a[0]]) }; app.cards = new Cards(new El('div'), ship, () => {}); return app;
}
const body = app => app.cards.open.body, text = app => body(app).textContent.replaceAll('\u00a0', ' '), all = app => body(app).querySelectorAll('button'), button = (app, words) => all(app).find(b => b.textContent === words), held = b => b.attrs['aria-disabled'] === 'true', press = async (app, words) => { assert.ok(button(app, words), `${words}: ${all(app).map(b => b.textContent).join(' | ')}`); await button(app, words).fire('click'); await soon(); };
const type = (app, q, value) => { const e = body(app).querySelector(q); e.value = value; return e.fire('input'); };

const tests = {
  async 'what lies in it, and what of it is out there'() {
    const app = aboard(); await lifeboat(app); const cards = body(app).querySelectorAll('li').filter(l => l.querySelector('button.frame'));
    assert.deepEqual(cards.map(l => [l.querySelector('b').textContent, l.querySelector('small').textContent, l.querySelector('i')?.textContent]), [['Snow globe', 'A project · Gemma', undefined], ['The carp', 'A story · Qwen', 'not out yet'], ['Pond', 'Art · Gemma and Qwen', 'a newer one waits']], 'and what was taken out does not lie there any more');
    assert.equal(cards[0].querySelector('img').attrs.src, `/aboard/projects/snow-globe?${TREE.slice(0, 9)}`); assert.match(text(app), /Claude, Neon and Astra of the senior crew take it in \(never their own alone\).*Last sent off by Claude, /); assert.ok(!button(app, 'Send it off'), 'first somebody looks');
    await cards[1].querySelector('button').fire('click'); assert.equal(app.cards.open.key, 'aboard:stories/the-carp');
  },
  async 'a ship that knows nothing of it yet'() { const app = aboard({ boat: null }); delete app.ship.S.boat; await lifeboat(app); assert.match(text(app), /after her next start/); await piece(app, 'art/pond'); assert.deepEqual(app.signs, []); },
  async 'an empty one without an address'() {
    const app = aboard({ boat: { address: '', out: null, been: false, pieces: [] } }); await lifeboat(app); assert.match(text(app), /What lies in it.*Nothing yet.*no address yet, so everything in it stays aboard.*without asking you each time/); assert.ok(!button(app, 'Look what would go out') && !button(app, 'No address any more'));
  },
  async 'open requests show flagged and blocked status'() {
    const app = aboard({ boat: { flagged: { 7: ['art/a/.env: a hidden file.'] }, blocked: { 8: ['art/b/x is a link.'] } }, pulls: [wish(8, 'neon'), wish(7, 'qwen'), wish(6, 'gemma'), wish(3, 'gemma', 'taken')] }); await lifeboat(app);
    assert.match(text(app), /Would like to go in.*Piece 8Neon · cannot go out as it is · .*Piece 7Qwen · needs your eye · .*Piece 6Gemma · \d.*Requests that are done, 1Piece 3Gemma · \d.*taken in/s);
  },
  async 'a key that is held down is no second press'() {
    const app = aboard({ reply: () => ({ ...LOOK, boat: app.ship.S.boat }) }), holds = async words => { let stopped = 0; for (const repeat of [false, true]) await button(app, words).fire('keydown', { key: 'Enter', repeat, preventDefault() { stopped++; assert.ok(repeat); } }); return stopped; }; await lifeboat(app); await press(app, 'Look what would go out');
    assert.equal(await holds('Send it off'), 1); await piece(app, 'projects/snow-globe'); assert.equal(await holds('Take it out'), 1);
  },
  async 'it goes only after a look, and after a second press that is no slip'() {
    let w = { ...LOOK, goes: [CARP, GONE], rest: ['README.md'], bytes: 3072 }; const app = aboard({ reply: v => (v === 'boat_look' ? { ...w, boat: app.ship.S.boat } : { n: 2, address: URL_ }) }), sent = () => app.did.filter(d => d[0] === 'boat_send'); await lifeboat(app);
    await press(app, 'Look what would go out'); assert.match(text(app), /This would go out, \d KB:The carp Qwen · not out there yetOld Gemma · taken out, so it goes away out there.*README\.md.*Nobody can call it back/);
    await press(app, 'Send it off'); assert.equal(sent().length, 0); await press(app, 'Yes, out into the world'); assert.equal(sent().length, 0, 'the second half of a double click is no answer'); clock.now += 800; await press(app, 'Yes, out into the world'); assert.deepEqual(sent(), [['boat_send', { commit: 'abc' }]], 'and what goes is what was looked at');
    w = { ...w, flags: ['stories/the-carp/.env: a hidden file.'] }; await press(app, 'Look what would go out'); assert.match(text(app), /Before this goes out, take a look at:stories\/the-carp\/\.env: a hidden file\./); assert.ok(button(app, 'Send it off'), 'captain can still send after reading the warning');
    w = { ...w, flags: [], never: ['x is a link.'] }; await press(app, 'Look again'); assert.match(text(app), /cannot go out as it is:x is a link\./); assert.ok(!button(app, 'Send it off')); w = { ...w, goes: [], rest: [], never: [] }; await press(app, 'Look again'); assert.match(text(app), /out there already, just as it is/); assert.ok(!button(app, 'Send it off'));
  },
  async 'what was looked at is gone as soon as it is something else'() {
    const change = { 'a senior has sent it': B => { B.out = { commit: 'd', ts: 3, by: 'neon' }; }, 'something was taken in or out': B => { B.tip = 'abd'; }, 'another address': B => { B.address = `${URL_}2`; } };
    for (const [what, happens] of Object.entries(change)) { const app = aboard({ reply: () => ({ ...LOOK, boat: app.ship.S.boat }) }); await lifeboat(app); await press(app, 'Look what would go out'); await app.hear({ type: 'lists', data: {} }); assert.ok(button(app, 'Send it off') && !/changed since/.test(text(app)), what); happens(app.ship.S.boat); await app.hear({ type: 'lists', data: {} }); assert.ok(!button(app, 'Send it off') && button(app, 'Look what would go out'), what); assert.match(text(app), /Something has changed since you looked\./); await press(app, 'Look what would go out'); }
  },
  async 'made anew out there, and empty again'() {
    const app = aboard({ reply: () => ({ ...LOOK, base: '', boat: app.ship.S.boat }) }); await lifeboat(app); await press(app, 'Look what would go out'); await app.hear({ type: 'lists', data: {} });
    assert.ok(button(app, 'Send it off'), 'the ship still believes that the last one is out there, and that is nothing new since the look'); app.ship.S.boat.out = { commit: 'd', ts: 3, by: 'neon' }; await app.hear({ type: 'lists', data: {} }); assert.ok(!button(app, 'Send it off'));
  },
  async 'nothing is laid down anew under the pen'() {
    const app = aboard({ boat: { address: '', out: null, been: false, pieces: [] } }), url = () => body(app).querySelector('input'); await lifeboat(app); const first = url(); first.focus(); await type(app, 'input', 'https://git'); app.ship.S.pulls = [wish(7, 'qwen')]; await app.hear({ type: 'lists', data: {} });
    assert.equal(url(), first); assert.doesNotMatch(text(app), /Piece 7/); body(app).querySelector('form').querySelector('button').focus(); await app.hear({ type: 'lists', data: {} });
    assert.match(text(app), /Would like to go in.*Piece 7/, 'on a button nobody writes'); assert.equal(url().value, 'https://git'); document.activeElement = null;
  },
  async 'what is out there, and the boat has no address any more'() {
    const app = aboard({ boat: { address: '' } }), says = async folder => { await piece(app, folder); return text(app); }; assert.match(await says('art/old'), /It was taken out\. Out there it can still be seen, and as long as the boat has no address the ship cannot change that\./); assert.match(await says('art/pond'), /a newer one lies here\..*Out there it stays until you give the boat its address back, or take it away there\./);
    heard(app, { type: 'boat', who: 'gemma', data: { do: 'out', title: 'Pond' } }); assert.match(app.signs[0][0], /Out there it can be seen until you take it away there/); assert.doesNotMatch(await says('stories/the-carp'), /no address/);
  },
  async 'a question that nobody answers is gone after a while'() {
    const real = globalThis.setTimeout, later = []; const app = aboard({ reply: () => ({ ...LOOK, boat: app.ship.S.boat }) }); await lifeboat(app); await press(app, 'Look what would go out');
    globalThis.setTimeout = (f, ms, ...a) => (ms > 5000 ? later.push(f) : real(f, ms, ...a)); await button(app, 'Send it off').fire('click'); globalThis.setTimeout = real; await soon(); assert.ok(button(app, 'Yes, out into the world')); later.forEach(f => f()); await soon(); assert.ok(button(app, 'Send it off') && !button(app, 'Yes, out into the world'));
  },
  async 'what went wrong stands there, and nothing typed is lost'() {
    let fails = true; const app = aboard({ boat: { address: '', out: null }, reply: (v, a) => { if (fails) throw new Error('no line'); return { ...app.ship.S.boat, address: a.url, public: false }; } }), form = () => body(app).querySelector('form'); await lifeboat(app);
    await type(app, 'input', ` ${URL_} `); await form().fire('submit'); await soon(); assert.match(text(app), /The ship does not answer/); assert.equal(body(app).querySelector('input').value, ` ${URL_} `); fails = false; await form().fire('submit'); await soon();
    assert.deepEqual(app.did.map(d => d[1].url), [URL_, URL_]); assert.match(text(app), /Its address is .*whoever is not logged in there cannot/); assert.ok(!form()); await press(app, 'Another address'); await press(app, 'No address any more'); assert.equal(app.did.at(-1)[1].url, '');
    assert.match(app.signs.at(-1)[0], /nothing more goes out\. What was sent before is still out there\./); assert.match(text(app), /no address any more, so nothing more goes out\. What was sent before is still out there/); assert.doesNotMatch(text(app), /everything in it stays aboard/);
  },
  async 'one piece, and the way back aboard'() {
    const app = aboard({ reply: v => (v === 'work' ? { id: 5, who: 'gemma', kind: 'page', title: 'Snow globe', note: '' } : { said: 'It is out.' }) }), there = () => body(app).querySelectorAll('a').map(a => a.attrs.href); await lifeboat(app); await piece(app, 'projects/snow-globe', { back: true });
    assert.deepEqual(there(), [`${URL_}/tree/main/projects/snow-globe`]); assert.match(text(app), /projects\/snow-globe · 3 files · \d KB.*just as it lies here/); await press(app, 'Take it out'); await press(app, 'Yes, take it out'); assert.equal(app.did.length, 0); clock.now += 800; await press(app, 'Yes, take it out'); assert.deepEqual(app.did[0], ['boat_take_out', { folder: 'projects/snow-globe' }]); assert.equal(app.cards.open.key, 'lifeboat');
    await piece(app, 'stories/the-carp'); assert.deepEqual(there(), [], 'what was never out there has no address there'); assert.match(text(app), /ever have seen it/); await piece(app, 'art/old'); assert.ok(!button(app, 'Take it out')); app.ship.S.boat.address = 'https://git.example.org/x/boat.git'; await piece(app, 'art/pond'); assert.deepEqual(there(), ['https://git.example.org/x/boat'], 'elsewhere nobody knows how a folder is called');
    await piece(app, 'projects/snow-globe'); await press(app, 'that one can go in'); assert.equal(app.cards.open.key, 'propose'); app.ship.S.boat.pieces = []; await piece(app, 'art/pond'); assert.match(text(app), /not in the Life Boat any more/);
    app.ship.S.boat.pieces = [{ ...CARP, once: 'https://example.org/first.git' }]; await piece(app, 'stories/the-carp'); assert.match(text(app), /not been at the address yet that the boat has now\. But it was sent to an earlier one, https:\/\/example\.org\/first, and there it may still be\./); assert.doesNotMatch(text(app), /ever have seen it/);
  },
  async 'the captain asks for something from the gallery'() {
    let fails = true; const w = { id: 5, who: 'glimmer', kind: 'text', title: 'Two of us', note: 'For everybody.' }, app = aboard({ boat: { pieces: [] }, reply: (v, a) => { if (v !== 'boat_propose') return { ...OPEN, id: a.id }; if (fails) throw new Error('no line'); return { id: 9, said: ['Now one of the senior crew can take it in.'] }; } }); await propose(app, w); const form = body(app).querySelector('form'), kind = form.querySelector('select'); assert.equal((kind.value = kind.options.find(o => o.selected).value), 'story', 'what it most likely is');
    assert.equal(body(app).querySelectorAll('select').length, 1, 'no license dropdown'); await form.fire('submit'); await soon(); assert.match(text(app), /The ship does not answer/); assert.ok(!held(button(app, 'Ask for it'))); fails = false; await form.fire('submit'); await soon();
    assert.deepEqual(app.did[1], ['boat_propose', { work: 5, kind: 'story', title: 'Two of us', about: 'For everybody.' }]); assert.equal(app.cards.open.key, 'pull:9', 'and then it lies there like any other');
  },
  async 'what stands on its card already stands in the form'() {
    const w = { id: 5, who: 'gemma', kind: 'text', title: 'A', note: 'A note.', files: ['a.md'] }, it = { ...GLOBE, title: 'Better', words: 'It snows.' }, app = aboard({ boat: { pieces: [it] }, reply: () => ({ id: 9, said: [] }) }), all = q => body(app).querySelectorAll(q), form = () => [all('input')[0].value, all('textarea')[0].value, all('select').map(s => (s.options.find(o => o.selected) || s.options[0]).textContent)];
    await propose(app, w); assert.deepEqual(form(), ['Better', 'It snows.', []], 'and where it lies there it stays'); app.ship.S.boat.asked = [{ ...it, title: 'Best', words: '' }]; await propose(app, w); assert.deepEqual(form(), ['Best', '', []]);
    Object.assign(app.ship.S.boat, { pieces: [{ ...it, is: 'gone' }], asked: [{ ...it, folder: 'art/a' }] }); await propose(app, w); assert.deepEqual(form(), ['Better', 'It snows.', ['a piece of art']]); app.ship.S.boat.asked = [{ ...it, work: 6 }]; await propose(app, w); assert.deepEqual(form(), ['A', 'A note.', ['a story']], 'the other one is about something else');
  },
  async 'the bridge knows the way to it'() {
    const settings = Object.fromEntries('captain pace when_window_closes reactor gpu_compute colab_compute colab_gpu headroom_window'.split(' ').map(k => [k, ''])), more = { settings, feasts: { own: [] }, reactor: { why: 'Cold.', open: false }, sailed: true }, says = async boat => { const app = aboard({ boat, ...more, reply: v => (v === 'minds' ? { seats: Object.fromEntries('claude neon astra gemma qwen glimmer'.split(' ').map(id => [id, {}])), endpoints: {}, reached: [] } : { why: 'Cold.', open: false }) }); await bridge(app); return app; };
    let app = await says({}); assert.match(text(app), /What lies in it goes out to https:\/\/github\.com\/somebody\/LIFEBOAT, whenever one of the senior crew sends it or you do\./); await press(app, 'Look at it'); assert.deepEqual(app.did.at(-1), ['open', 'lifeboat', { back: true }]);
    app = await says({ address: '' }); assert.match(text(app), /What was sent before is still out there/); app = await says({ address: '', been: false }); assert.match(text(app), /It has no address out in the world, so everything in it stays aboard/); app = await says(null); assert.doesNotMatch(text(app), /What lies in it|no address out/);
  },
  async 'in the gallery a piece says whether it lies in the boat'() {
    const w = { id: 5, who: 'gemma', kind: 'text', title: 'Snow globe', ts: 1, text: 'x', guests: [], stored: null, path: '/5/' }; let app = aboard({ reply: () => w }); await work(app, 5); await press(app, 'In the Life Boat'); assert.deepEqual(app.did.at(-1), ['open', 'piece', 'projects/snow-globe']);
    app = aboard({ boat: { pieces: [] }, reply: () => w }); await work(app, 5); await press(app, 'Into the Life Boat'); assert.equal(app.did.at(-1)[1], 'propose'); assert.equal(app.did.at(-1)[2].id, 5); app = aboard({ reply: () => w }); delete app.ship.S.boat; await work(app, 5); assert.ok(!all(app).some(b => /Life Boat/.test(b.textContent)));
    app = aboard({ boat: { pieces: [] }, reply: () => ({ ...w, wrapped: true }) }); await work(app, 5); assert.ok(!all(app).some(b => /Life Boat/.test(b.textContent)), 'nobody proposes a present');
  },
  // ---- a request for it, on the card that every pull request has ----
  async 'a flagged request warns the captain and lets them take it in directly'() {
    const y = yard({ boat: { ...BOAT, flags: ['stories/a/.env: a hidden file.'], decides: 'Something in it needs the captain\'s eye.' } }), app = aboard({ reply: y.reply }); await pull(app, 1); const hands = () => body(app).querySelector('div.strip').querySelectorAll('button').map(b => b.textContent);
    assert.match(text(app), /Take a good look before this goes into the Life Boat:stories\/a\/\.env: a hidden file\./); assert.match(text(app), /Something in it needs your eye before it goes in, so only you can take it in\./); assert.deepEqual(hands(), ['Take it in', 'Not this time'], 'and there are no branches in a boat'); assert.ok(!held(button(app, 'Take it in')), 'captain can take in a flagged request directly');
    clock.now += 5000; await press(app, 'Take it in'); assert.equal(y.did.at(-1)[1].do, 'take'); assert.match(text(app), /It is in the Life Boat now, as abc1234\. It goes out into the world the next time that the boat is sent/);
  },
  async 'whether it is checked, blocked, and who decides'() {
    const y = yard({ boat: { ...BOAT, checked: false, ready: false } }), app = aboard({ reply: y.reply }); await pull(app, 1); assert.match(text(app), /The ship has not looked through it yet/);
    y.p.boat = { ...BOAT, decides: 'The captain has undone it before. So this time the captain decides.' }; await app.hear({ type: 'boat', data: { do: 'checked', id: 1 } }); assert.match(text(app), /You have said no to it before, or taken it out again, so this time it is for you to say\./); assert.ok(!held(button(app, 'Take it in')));
    y.p.boat = { ...BOAT, never: ['x is a link, and out there it would lead nowhere.'], ready: false }; await app.hear({ type: 'boat', data: { do: 'checked', id: 1 } }); assert.match(text(app), /It cannot go out as it is:x is a link/); assert.ok(held(button(app, 'Take it in')));
  },
  async 'a declined request names who declined it and can be reopened'() {
    const y = yard({ state: 'declined', by: 'claude' }), app = aboard({ reply: y.reply }); await pull(app, 1); assert.match(text(app), /Claude said: not this time/); assert.ok(button(app, 'Open it again'));
  },
  async 'what the captain has proposed they can take back'() {
    const y = yard({ who: 'captain', branch: 'captain/projects/snow-globe', boat: BOAT, diff: 'diff --git a/projects/snow-globe/card.json b/projects/snow-globe/card.json\nnew file mode 100644\nindex 0..1\n--- /dev/null\n+++ b/projects/snow-globe/card.json\n@@ -0,0 +1,3 @@\n+{\n+ "gallery": 5\n+}\n' }), app = aboard({ reply: y.reply }); await pull(app, 1);
    assert.deepEqual(body(app).querySelector('div.strip').querySelectorAll('button').map(b => b.textContent), ['Take it in', 'Take it back']); await press(app, 'Look at it in the gallery'); assert.deepEqual(app.did.at(-1), ['open', 'work', 5]); y.p.fits = false; y.p.collides = ['README.md']; await pull(app, 1); assert.match(text(app), /Propose it once more, and it fits again/); assert.ok(!button(app, 'Tell her'), 'nobody writes to themselves');
    y.p.fits = true; await pull(app, 1); clock.now += 5000; await press(app, 'Take it back'); assert.equal(y.did.at(-1)[1].do, 'withdraw'); assert.match(text(app), /You have taken it back/);
  },
  // ---- what the captain hears ----
  async 'each thing is told once, and nobody hears of themselves'() {
    const app = aboard({ boat: { flagged: { 7: ['x: key'] } }, pulls: [wish(7, 'qwen'), wish(6, 'gemma'), wish(5, 'captain')] }), ev = (type, who, data) => ({ type, who, ts: Date.now() / 1000, data }), signs = () => app.signs.splice(0).map(s => s[0]);
    for (const [who, d] of [['qwen', { id: 7, do: 'opened' }], ['gemma', { id: 6, do: 'opened' }], ['neon', { id: 6, do: 'taken' }], ['gemma', { id: 6, do: 'said' }], ['neon', { id: 5, do: 'declined' }]]) tell(app, ev('pull', who, { ...d, to: 'seniors' }));
    assert.deepEqual(signs(), ['Qwen would like to put “Piece 7” into the Life Boat, and it needs your eye.', 'Gemma would like to put “Piece 6” into the Life Boat.', 'Neon has taken “Piece 6” into the Life Boat.', 'Neon says about “Piece 5”: not this time.']);
    for (const [who, d] of [['claude', { do: 'sent', n: 5, titles: ['A', 'B', 'C', 'D', 'E'] }], ['captain', { do: 'sent', n: 1, titles: ['A'] }], ['glimmer', { do: 'out', title: 'Pond' }], ['gemma', { do: 'checked', id: 1 }], ['gemma', { do: 'stuck', title: 'Globe', text: 'You are changing it just now.' }]]) heard(app, ev('boat', who, d));
    assert.deepEqual(signs(), ['Claude has sent the Life Boat out into the world, with “A”, “B”, “C” and 2 more in it.', 'Glimmer have taken “Pond” out of the Life Boat. Out there it can be seen until the boat is sent again.', 'Gemma would like “Globe” out of the Life Boat, and the ship could not take it out. You are changing it just now. As long as it lies in there, it is for you to do.']);
  },
  async 'requests for the boat stand in the boat, and not on the board'() { const app = aboard({ pulls: [wish(6, 'gemma'), wish(3, 'gemma', 'taken')] }), at = new El('div'); at.append(...yours(app).flat(4).filter(Boolean)); assert.doesNotMatch(at.textContent, /Piece/); assert.match(slip(app, wish(6, 'gemma')).textContent.replaceAll('\u00a0', ' '), /Piece 6Gemma · LIFEBOAT/); },
  async 'the logbook has it in the Life Boat'() {
    Object.assign(globalThis, { IntersectionObserver: class { observe() {} unobserve() {} disconnect() {} } });
    const e = (id, type, who, data) => ({ id, type, who, ts: 1000 + id, room: null, data }), day = { date: '2026-12-28', name: 'Monday', feasts: [], line: '', events: [e(1, 'pull', 'gemma', { do: 'opened', to: 'seniors', on: 'LIFEBOAT', title: 'Globe', id: 1 }), e(2, 'pull', 'neon', { do: 'taken', to: 'seniors', on: 'LIFEBOAT', title: 'Globe', id: 1, how: 'forward' }), e(3, 'boat', 'claude', { do: 'sent', n: 1, titles: ['Globe'] }), e(4, 'boat', 'gemma', { do: 'out', title: 'Globe' }), e(5, 'pull', 'captain', { do: 'undone', to: 'seniors', on: 'LIFEBOAT', title: 'Globe', id: 1 }), e(6, 'boat', 'captain', { do: 'star', work: 5, title: 'Globe' })] };
    const app = aboard({ reply: (v, a) => (a.date ? day : [{ day: day.date }]) }); app.ship.S.seats.forEach(s => { s.bodies ??= 1; }); await logbook(app); assert.match(text(app), /The Life Boat, .*asks the senior crew to take something into the Life Boat: “Globe”.*takes “Globe” into the Life Boat\..*sends the Life Boat out into the world, with “Globe”\..*Gemma takes “Globe” out of the Life Boat again\..*Captain takes “Globe” out of the Life Boat again\..*Captain gives “Globe” a Captain’s star for the Life Boat\./s); assert.doesNotMatch(text(app), /workshop|LIFEBOAT/);
  },
  async 'Captain’s stars sit beside open requests with one-click actions'() {
    const sw1 = { id: 11, title: 'Starlight', who: 'gemma', kind: 'page', note: 'Shines.', thumb: 'works/11-small.jpg', ts: 100, stored: null, project: null, starred: 200, pull: null };
    const sw2 = { id: 12, title: 'Kite', who: 'qwen', kind: 'text', note: '', thumb: null, ts: 90, stored: 95, project: null, starred: 180, pull: 7 };
    const sp1 = { id: 2, slug: 'lanterns', title: 'Lantern walk', about: '', owner: 'qwen', with: ['qwen', 'gemma'], status: 'open', starred: 150, works: [{ id: 14, title: 'First lantern', who: 'qwen', kind: 'page', note: '', thumb: null, ts: 80, stored: null, pull: null }] };
    const sp2 = { id: 3, slug: 'sketches', title: 'Sketchbook', about: '', owner: 'gemma', with: ['gemma'], status: 'open', starred: 120, works: [] };
    const app = aboard({ boat: { stars: { works: [sw1, sw2], projects: [sp1, sp2] } }, reply: (v, a) => ({ ...OPEN, id: a.id }) });
    await lifeboat(app);
    const sec = body(app).querySelector('section.stars'); assert.ok(sec);
    assert.match(sec.textContent, /Captain’s stars.*Starlight.*Gemma.*Into the Life Boat.*Kite.*Qwen · in the storeroom · proposed.*Proposed.*Lantern walk.*Project · Qwen and Gemma · 1 in the gallery.*Into the Life Boat.*Sketchbook.*Project · Gemma · not in the gallery yet.*Open project/s);
    const keyBtn = k => sec.querySelectorAll('button').find(b => b.attrs['data-key'] === k);
    await keyBtn('star work 11').fire('click'); assert.deepEqual(app.did.at(-1), ['open', 'work', 11]);
    await keyBtn('star project 3').fire('click'); assert.deepEqual(app.did.at(-1), ['open', 'project', 3]);
    await sec.querySelectorAll('li')[0].querySelectorAll('button')[1].fire('click'); await soon(); assert.equal(app.cards.open.key, 'propose');
    await lifeboat(app); await body(app).querySelector('section.stars').querySelectorAll('li')[1].querySelectorAll('button')[1].fire('click'); await soon(); assert.equal(app.cards.open.key, 'pull:7');
    await lifeboat(app); await body(app).querySelector('section.stars').querySelectorAll('li')[3].querySelectorAll('button')[1].fire('click'); assert.deepEqual(app.did.at(-1), ['open', 'project', 3]);
  },
  async 'its pictures come from the boat itself, and a newer one is another picture'() {
    const asked = []; globalThis.Image = class { set src(u) { asked.push(u); this.naturalWidth = this.naturalHeight = 9; setTimeout(() => this.onload?.()); } decode() { return Promise.resolve(); } }; const it = { aboard: `art/größe & maß?${TREE.slice(0, 9)}` }; assert.deepEqual([...used([it, { work: 3 }, { aboard: 7 }])], [`aboard/${it.aboard}`, 'work:3']); assert.ok(!seen(it) && !seen({}));
    await need([it]); assert.deepEqual(asked, [`/aboard/art/${encodeURIComponent('größe & maß')}?${TREE.slice(0, 9)}`]); assert.ok(seen(it) && !seen({ aboard: 'art/größe & maß?other' }));
  },
};
const BOAT = { checked: true, never: [], flags: [], decides: '', ready: true }, LOOK = { commit: 'abc', base: 'c', address: URL_, goes: [CARP], rest: [], never: [], flags: [], bytes: 1 };
const OPEN = { id: 1, who: 'qwen', to: 'seniors', on: 'LIFEBOAT', given: 1, title: 'A letter', text: '', branch: 'qwen/stories/the-carp', state: 'open', ts: 1, updated: 1, tip: 'abc1234', diff: '', files: [], commits: [], more: 0, stirs: [], fits: true, collides: [], behind: 0, in_already: false, talk: [], taken: null, can_undo: false, command: 'git fetch', by: '', boat: BOAT };
function yard(more) { const y = { p: { ...OPEN, ...more }, did: [] }; y.reply = (verb, a) => { if (verb !== 'pull') y.did.push([verb, a]); if (a.do) y.p = { ...y.p, ...{ take: { state: 'taken', taken: { how: 'forward', commit: y.p.tip, into: 'main', at: '~/x' }, can_undo: true, by: 'captain' }, withdraw: { state: 'withdrawn', by: 'captain' } }[a.do] }; return y.p; }; return y; }
const name = process.argv[2]; if (name === '--list') console.log(Object.keys(tests).join('\n')); else { await tests[name](); process.exit(0); }
