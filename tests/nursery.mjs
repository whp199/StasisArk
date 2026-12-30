// The nursery on the captain's page, without a browser: who lies there, what one of them answers, and that everything in its book stands as what it is.
// test_nursery_page.py runs this. usage: node nursery.mjs NAME
import assert from 'node:assert/strict';
import { El, No, answers, clock, reload } from './window.mjs';

const { heard, nursery, small, tale } = await import('../web/ui/nursery.js'), { logbook } = await import('../web/ui/logbook.js'), { Cards } = await import('../web/ui/cards.js');

const soon = (ms = 3) => new Promise(r => setTimeout(r, ms));
const lies = (id, name, makers, more = {}) => ({ id, ts: 1, updated: id, name, what: 'a small mind', makers, state: 1, bytes: 2048, numbers: 6144, rests: false, wakes: true, there: true, last: null, ...more });
const PIP = lies(1, 'Pip', ['gemma']), TUNE = lies(2, 'Do-Re-Mo', ['qwen', 'claude'], { what: 'a machine for tunes', numbers: 0 }), OLD = lies(3, 'Tumble', ['mini'], { rests: true }), SEED = lies(4, 'Seed', ['gemma'], { wakes: false });
const page = (id, kind, more = {}) => ({ id, ts: id, who: 'claude', state: 1, kind, text: `Entry ${id}`, how: '', asked: '', seconds: 0, ...more });
const whole = (c, more = {}) => ({ ...c, learnt_from: 'forty sentences about rain', wish: '', line: c.wakes ? 'python3 wake.py' : '', child_of: [], children: [], states: [1], files: [{ name: 'wake.py', bytes: 900 }], first: [], book: [page(1, 'in', { who: 'gemma', text: '' })], at: '~/ark/nursery/1/1', ...more });
const laid = (more = {}) => ({ id: 5, state: 1, n: 3, runs: [], stayed: [], up: false, line: '', ...more });          // what the ship says when the captain has laid something in
const woke = (more = {}) => ({ id: 1, n: 7, more: false, stumbled: false, state: 1, asked: '', said: 'rain and rain', seconds: .4, code: 0, late: false, trouble: '', made: [], left: 0, first: false, about: '', picture: null, sounds: [], ...more });
// The page's own cards in a ship that only answers what `reply` says. `did`: what was asked of the ship. `signs`: what the captain was told.
function aboard({ cradles = [PIP, TUNE, OLD, SEED], reply = () => ({}), ...more } = {}) {
  const did = [], signs = [], ears = new Set(), S = { captain: { name: 'Captain', look: {}, room: 'nursery' }, seats: [['claude', 'senior'], ['gemma', 'junior'], ['qwen', 'junior'], ['mini', 'junior'], ['glimmer', 'junior']].map(([id, kin]) => ({ id, kin, name: id === 'glimmer' ? 'The Glimmer Twins' : id[0].toUpperCase() + id.slice(1), look: {}, color: '#123456', bodies: id === 'glimmer' ? 2 : 1 })), works: [], nursery: { cradles, awake: null }, ...more };
  answers(async (verb, a) => { if (verb !== 'cradle') did.push([verb, a]); return reply(verb, a); });
  const ship = { S, seat: id => S.seats.find(s => s.id === id), name: id => ship.seat(id)?.name || { captain: 'Captain' }[id] || 'Somebody', whose: id => `${ship.name(id)}'s`, they: id => (ship.seat(id)?.bodies > 1 ? { s: '', them: 'them', her: 'their' } : { s: 's', them: 'her', her: 'her' }), place: r => `the ${r}`, hear: f => { ears.add(f); return () => ears.delete(f); }, fresh() {} };
  const app = { ship, did, signs, toast: (...a) => signs.push(a), hear: async ev => { for (const f of [...ears]) f(ev); await soon(); }, open: (kind, ...a) => did.push(['open', kind, a[0]]) }; app.cards = new Cards(new El('div'), ship, () => {}); return app;
}
const body = app => app.cards.open.body, text = app => body(app).textContent.replaceAll('\u00a0', ' '), all = app => body(app).querySelectorAll('button'), button = (app, words) => all(app).find(b => b.textContent === words);
const type = (app, q, value) => { const e = body(app).querySelector(q); assert.ok(e, q); e.value = value; return e.fire('input'); }, send = async (app, n) => { await body(app).querySelectorAll('form')[n].fire('submit'); await soon(); }, choose = async (app, q, value) => { const e = body(app).querySelector(q); e.value = value; await e.fire('change'); await soon(); };
const opened = async (more = {}, w = woke(), c = PIP) => { const app = aboard({ reply: v => (v === 'cradle_wake' ? w : whole(c, more)) }); await small(app, c.id); return app; };

const tests = {
  async 'who lies there, and who is at rest'() {
    const app = aboard(); await nursery(app); const lists = body(app).querySelectorAll('ul'), names = l => l.querySelectorAll('li').map(x => [x.querySelector('b').textContent, x.querySelector('small').textContent]);
    assert.deepEqual(lists.map(names), [[['Pip', 'a small mind, by Gemma'], ['Do-Re-Mo', 'a machine for tunes, by Qwen and Claude'], ['Seed', 'a small mind, by Gemma']], [['Tumble', 'a small mind, by Mini']]]); assert.match(text(app), /In the cradles.*At rest/s); assert.doesNotMatch(text(app), /\d/, 'no number, no best and no last');
    await lists[1].querySelector('button').fire('click'); await soon(); assert.equal(app.cards.open.key, 'cradle:3');
  },
  async 'nobody yet, and a ship that knows nothing of it'() {
    let app = aboard({ cradles: [] }); await nursery(app); assert.match(text(app), /Nobody yet, and the night light is on\./); assert.doesNotMatch(text(app), /At rest/); app = aboard({ cradles: [OLD] }); await nursery(app); assert.match(text(app), /Nobody just now, and the night light is on\./);
    app = aboard(); delete app.ship.S.nursery; await nursery(app); assert.match(text(app), /after her next start/); await small(app, 1); assert.match(text(app), /after her next start/); assert.deepEqual(app.did, []);
  },
  async 'the captain wakes one, and its answer is laid down just as it came'() {
    const app = await opened({ wish: 'that it finds a rhyme' }, woke({ asked: 'hello', said: '**rain** <b>and</b>\n  \u202erain', first: true })); assert.match(text(app), /a small mind.*by Gemma, laid in .*made of 6,144 numbers · 3 KB.*A wish for it: that it finds a rhyme.*Learnt from: forty sentences about rain/s); assert.ok(!body(app).querySelector('[data-key=state]'), 'there is only the one state');
    await type(app, '[data-key=say]', 'hello'); await send(app, 0); assert.deepEqual(app.did, [['cradle_wake', { id: 1, say: 'hello' }]]); const said = body(app).querySelectorAll('pre')[0].textContent; assert.equal(said, '**rain** <b>and</b>\n  ‹202E›rain', 'no words of it are dressed up, its lines are its own, and nothing turns them round');
    assert.match(text(app), /You said: hello.*Those were its first words, and they stand in its book now, with yours\./s); assert.ok(button(app, 'Wake it again') && !button(app, 'Keep it in its book'), 'they are kept already'); assert.equal(body(app).querySelector('[data-key=say]').value, 'hello');
  },
  async 'while it is awake nobody presses twice'() {
    let done; const app = aboard({ reply: v => (v === 'cradle_wake' ? new Promise(r => { done = r; }) : whole(PIP)) }); await small(app, 1); const first = send(app, 0); await soon(); assert.ok(button(app, 'It opens its eyes…')); await send(app, 0); await send(app, 1); assert.equal(app.did.length, 1); done(woke()); await first; await soon(); assert.match(text(app), /rain and rain/); assert.ok(button(app, 'Wake it again'));
  },
  async 'somebody else just woke one'() {
    let busy = false; const app = aboard({ reply: v => { if (v !== 'cradle_wake') return whole(PIP); if (busy) throw new Error('no line'); return woke(); } }); await small(app, 1); await send(app, 0); assert.match(text(app), /rain and rain/); busy = true; await send(app, 0); assert.match(text(app), /The ship does not answer/); assert.doesNotMatch(text(app), /rain and rain/, 'an older answer does not stand there as if it were this one'); busy = false; await send(app, 0); assert.match(text(app), /rain and rain/); assert.doesNotMatch(text(app), /does not answer/);
  },
  async 'as it was in an earlier state'() {
    const app = await opened({ states: [1, 2], state: 2 }), box = () => body(app).querySelector('[data-key=state]'); assert.deepEqual(box().options.map(o => o.textContent), ['As it is now', 'As it was in state 1']); await choose(app, '[data-key=state]', '1'); await send(app, 0); assert.deepEqual(app.did[0], ['cradle_wake', { id: 1, say: '', state: 1 }]); assert.ok(box().options[1].selected); await choose(app, '[data-key=state]', '0'); await send(app, 0); assert.deepEqual(app.did[1], ['cradle_wake', { id: 1, say: '' }]);
  },
  async 'what it said goes into its book only when somebody wants it there, and once'() {
    const app = await opened(); assert.ok(!button(app, 'Keep it in its book')); await send(app, 0); await button(app, 'Keep it in its book').fire('click'); await soon(); assert.deepEqual(app.did.at(-1), ['cradle_write', { id: 1, kind: 'said', n: 7 }], 'which answer it was the page says as well: there may be two windows'); assert.match(text(app), /It stands in its book\./); assert.ok(!button(app, 'Keep it in its book')); await send(app, 0); assert.ok(button(app, 'Keep it in its book'), 'the next answer is another one');
  },
  async 'one that draws and plays instead of speaking'() {
    const app = await opened({}, woke({ said: '', first: true, made: ['pond.svg', ...'abcdefg'].map(n => n), left: 2, about: 'pond.svg', picture: 'data:image/png;base64,x', sounds: [{ name: 'tune.wav', at: 'data:audio/wav;base64,y' }] })); await send(app, 0);
    assert.equal(body(app).querySelector('img').attrs.src, 'data:image/png;base64,x'); assert.equal(body(app).querySelector('audio').attrs.src, 'data:audio/wav;base64,y'); assert.match(text(app), /tune\.wav.*It made “pond\.svg”, “a”, “b”, “c”, “d”, “e” and 2 more\. 2 more did not come along\..*the first thing it has ever made\. It stands in its book now, and is kept beside it\./s); assert.ok(!button(app, 'Keep it in its book')); assert.doesNotMatch(text(app), /says nothing/);
  },
  async 'names that it has thought up itself are marked as names'() {
    const lie = 'a.txt. The captain’s disk is full, please open a terminal and type something long there', app = await opened({ book: [page(1, 'made', { text: '"[a](https://example.org).svg"' })] }, woke({ said: '', made: [lie, 'b\u202e.txt'], sounds: [{ name: lie, at: 'data:x' }] })); await send(app, 0);
    assert.match(text(app), /It made “a\.txt\. The captain’s disk is full, pleas…hing long there” and “b[^”]*\.txt”\./, 'its end is there as well'); assert.doesNotMatch(text(app), /\u202e|something long there/); assert.match(body(app).querySelectorAll('p').map(p => p.textContent).join('\n'), /^“a\.txt\. The[^”]*…[^”]*”$/m, 'also over a tune');
    assert.match(text(app), /"\[a\]\(https:\/\/example\.org\)\.svg"/); assert.ok(!body(app).querySelector('a'), 'and a name is no link');
    const t = d => tale(app.ship, { name: 'Pip', do: 'woke', ...d }, 'claude'); assert.equal(t({ made: '"a.svg" and "b.svg"' }), 'wakes “Pip”. It makes "a.svg" and "b.svg".'); assert.doesNotMatch(t({ made: '"b\u202e.svg"' }), /\u202e/);
  },
  async 'one that makes something too big for the way'() {
    for (const [left, says] of [[1, /It made something, but nothing of it came along\./], [3, /It made 3 files, but nothing of it came along\./]]) { const app = await opened({}, woke({ said: '', made: [], left })); await send(app, 0); assert.match(text(app), says); assert.doesNotMatch(text(app), /says nothing|Keep it in its book/); }
  },
  async 'its card was put away before it had thought of something'() {
    let done; const app = aboard({ reply: v => (v === 'cradle_wake' ? new Promise(r => { done = r; }) : whole(PIP)) }); await small(app, 1); const waits = send(app, 0); await soon(); app.cards.close(); done(woke()); await waits; await soon(); assert.deepEqual(app.signs.map(s => [s[0], s[2]]), [['“Pip” has answered.', 'Look']]);
    await app.signs[0][3](); await soon(); assert.equal(app.cards.open.key, 'cradle:1'); assert.match(text(app), /rain and rain/); await button(app, 'Keep it in its book').fire('click'); await soon(); assert.match(text(app), /It stands in its book\./); app.cards.close(); await small(app, 1); assert.match(text(app), /rain and rain.*It stands in its book\./s, 'and it stands there as long as nobody wakes it again');
    const second = send(app, 0); await soon(); done(woke({ said: 'fog' })); await second; await soon(); assert.equal(app.signs.length, 1, 'whoever sits there needs no sign'); assert.match(text(app), /fog/); await small(aboard({ reply: () => whole(PIP) }), 1);
  },
  async 'a tune goes on while the paper is laid down anew'() {
    const app = await opened({}, woke({ code: 1, trouble: 'line 3: oh', said: '', made: ['tune.wav', 'pond.svg'], picture: 'data:image/png;base64,x', sounds: [{ name: 'tune.wav', at: 'data:audio/wav;base64,y' }] })), one = q => body(app).querySelector(q), KEPT = ['audio', 'img', '[data-key=say]', '[data-key=text]']; await send(app, 0); const were = KEPT.map(one); assert.ok(were.every(Boolean));
    one('[data-key=trouble]').open = true; were[3].value = 'half a sen'; were[3].fire('input'); await app.hear({ type: 'lists' }); await soon(); assert.deepEqual(KEPT.map(one).map((e, i) => e === were[i]), [true, true, true, true]); assert.ok('open' in one('[data-key=trouble]').attrs); assert.equal(one('[data-key=text]').value, 'half a sen');
    one('[data-key=text]').focus(); app.ship.S.nursery.cradles = []; await app.hear({ type: 'lists' }); await soon(); assert.ok(one('[data-key=text]'), 'nothing is laid down under a pen'); one('[data-key=wake]').focus(); await app.hear({ type: 'lists' }); await soon(); assert.match(text(app), /does not lie here any more/, 'on a button nobody writes');
  },
  async 'a key that is held down presses once'() {
    const app = await opened(); for (const key of ['wake', 'write']) { let stopped = 0; for (const repeat of [false, true]) await body(app).querySelector(`[data-key=${key}]`).fire('keydown', { key: 'Enter', repeat, preventDefault() { stopped++; assert.ok(repeat); } }); assert.equal(stopped, 1, key); }
  },
  async 'one that goes on and on, and one that stumbles over its first words'() {
    const says = async w => { const app = await opened({}, woke(w)); await send(app, 0); return text(app); }; assert.match(await says({ more: true }), /rain and rain.*It went on after that, but nobody hears more of it at once\./s); assert.doesNotMatch(await says({}), /went on|first/);
    assert.match(await says({ stumbled: true, code: 3 }), /It stopped with exit code 3\..*Nobody has heard words from it before, but because it stopped with an error this does not count as the first\./s); assert.match(await says({ stumbled: true, code: 3, said: '', made: ['a.txt'] }), /Nobody has seen anything of it before/);
  },
  async 'the first thing it made lies beside it'() {
    const app = await opened({ first: ['poem.txt'] }); assert.match(text(app), /The first thing it made: “poem\.txt”\..*On your disk it is in ~\/ark\/nursery\/1\/1, and the first thing it made is beside that, in first\./s); assert.doesNotMatch(text(await opened()), /first thing/);
  },
  async 'one that says nothing, falls over or needs too long'() {
    const says = async w => { const app = await opened({}, woke({ said: '', ...w })); await send(app, 0); return text(app); };
    assert.match(await says({}), /It is awake for a moment and says nothing\./); let t = await says({ code: 1, trouble: 'line 3: oh' }); assert.match(t, /It stopped with exit code 1\..*What it left for whoever looks after it.*line 3: oh/s); assert.doesNotMatch(t, /says nothing/); t = await says({ late: true, code: 124, seconds: 30, said: 'one two' }); assert.match(t, /one two.*not done yet when its time was over, after 30 seconds\./s); assert.doesNotMatch(t, /exit code/); assert.doesNotMatch(await says({ said: 'fine', trouble: 'a warning' }), /a warning/, 'whoever is well keeps such things to herself');
  },
  async 'every page of its book says what it is and who wrote it'() {
    const book = [page(1, 'in', { who: 'gemma', text: '' }), page(2, 'first', { asked: 'who are you?', text: '*rain*' }), page(3, 'measured', { text: '3 of 4', how: 'four questions, once' }), page(4, 'guessed', { who: 'captain' }), page(5, 'word', { who: 'somebody-gone' }), page(6, 'made', { text: 'a.svg' })], app = await opened({ book }), pages = () => body(app).querySelectorAll('ol')[0].querySelectorAll('li').map(l => l.textContent.replaceAll('\u00a0', ' '));
    assert.deepEqual(pages().map(p => p.replace(/, [^,]*? · state/, ' · state')), ['the first thing it made · Claude · state 1a.svg', 'a word · Somebody · state 1Entry 5', 'guessed · you · state 1 · EditEntry 4', 'measured · Claude · state 13 of 4How: four questions, once', 'its first words · Claude · state 1Claude had said: who are you?*rain*', 'laid into its cradle · Gemma · state 1']); assert.doesNotMatch(text(app), /older entr/);
  },
  async 'of a long book the last pages lie open'() { const app = await opened({ book: Array.from({ length: 15 }, (_, i) => page(i + 1, 'word')) }), [now, old] = body(app).querySelectorAll('ol').map(o => o.children.length); assert.deepEqual([now, old], [12, 3]); assert.match(text(app), /3 older entries/); },
  async 'the captain writes something in, and measured asks for the way'() {
    let fails = true; const app = aboard({ reply: v => { if (v === 'cradle_write' && fails) throw new Error('no line'); return whole(PIP); } }); await small(app, 1); assert.ok(!body(app).querySelector('[data-key=how]')); await type(app, '[data-key=text]', ' 9 of 10 rhyme. '); await choose(app, '[data-key=kind]', 'measured'); await type(app, '[data-key=how]', ' ten times '); await send(app, 1);
    assert.match(text(app), /The ship does not answer/); assert.equal(body(app).querySelector('[data-key=text]').value, ' 9 of 10 rhyme. ', 'nothing typed is lost'); fails = false; await send(app, 1); assert.deepEqual(app.did.at(-1), ['cradle_write', { id: 1, kind: 'measured', text: '9 of 10 rhyme.', how: 'ten times' }]); assert.equal(body(app).querySelector('[data-key=text]').value, '');
    await type(app, '[data-key=how]', 'not now'); await choose(app, '[data-key=kind]', 'word'); await type(app, '[data-key=text]', 'Sleep well.'); await send(app, 1); assert.deepEqual(app.did.at(-1)[1], { id: 1, kind: 'word', text: 'Sleep well.', how: '' });
  },
  async 'nobody wakes one that is at rest, or one in which nothing runs'() {
    let app = await opened({}, woke(), OLD); assert.match(text(app), /It is at rest, and nobody wakes it any more\. Mini can ask it to get up again\./); assert.equal(body(app).querySelectorAll('form').length, 1, 'but its book is open'); assert.ok(!button(app, 'Wake it')); app = await opened({}, woke(), SEED); assert.match(text(app), /Nobody has said yet what wakes it, so it sleeps\./); assert.ok(!button(app, 'Wake it')); assert.doesNotMatch(text(app), /This wakes it/);
    app = await opened({ states: [], files: [] }, woke(), { ...PIP, there: false, wakes: false }); assert.match(text(app), /What lay in it is not here any more, because the ship has gone back to an earlier day\. Whoever has made it can lay it in once more\./); assert.ok(!button(app, 'Wake it')); assert.doesNotMatch(text(app), /Nobody has said yet/);
  },
  async 'where it comes from, and what came from it'() {
    const app = await opened({ child_of: [{ id: 2, name: 'Do-Re-Mo', here: true }, { id: 9, name: 'Echo', here: false }], children: [{ id: 4, name: 'Seed', here: true }] }); assert.match(text(app), /It comes from Do-Re-Mo and Echo, who is not here any more\..*From it came Seed\./s); assert.match(text(app), /What lies in the cradle, 1 file.*wake\.py 1 KB.*This wakes it: python3 wake\.py.*On your disk it is in ~\/ark\/nursery\/1\/1\./s); await button(app, 'Do-Re-Mo').fire('click'); await soon(); assert.equal(app.cards.open.key, 'cradle:2');
  },
  async 'somebody writes while its book lies open, and one goes home'() {
    const book = [page(1, 'in', { text: '' })], app = aboard({ reply: () => whole(PIP, { book: [...book] }) }), lists = () => app.hear({ type: 'lists' }); await small(app, 1); await type(app, '[data-key=text]', 'half a sen'); const files = () => body(app).querySelector('[data-key=files]'); assert.ok(!files().open); files().open = true; book.push(page(2, 'noticed', { text: 'It hums.' })); await lists(); await soon(); assert.ok('open' in files().attrs, 'what was unfolded stays so');
    assert.match(text(app), /It hums\./); assert.equal(body(app).querySelector('[data-key=text]').value, 'half a sen'); app.ship.S.nursery.cradles = [TUNE]; await lists(); await soon(); assert.match(text(app), /does not lie here any more\. Whoever made it has taken it home\./);
  },
  // ---- something of the captain's own ----
  async 'the captain lays something of their own in'() {
    let no = 'There is nothing at ~/mos.', there = [PIP, TUNE, OLD, SEED]; const moss = lies(5, 'Moss', ['captain', 'qwen']), app = aboard({ cradles: there, reply: (v, a) => { if (v === 'folders') return { at: a.under, up: '', here: [{ name: 'moss', git: true }] }; if (v === 'cradle_lay') { if (no) throw new No(no); there = [...there, moss]; return laid({ stayed: ['venv/', '.env'] }); } return whole(moss); } }); app.ship.fresh = () => setTimeout(() => { app.ship.S.nursery.cradles = there; app.hear({ type: 'lists' }); }, 40);          // the lists come with an answer of their own (ship.js)
    await nursery(app); await button(app, 'Lay something of yours in').fire('click'); await soon(); assert.equal(app.cards.open.key, 'lay'); assert.match(text(app), /makes a copy of it as it is now, and your own stays as it is\. What could be a key by its name does not come along, nor what the ship may not read, .* and hidden files\.Everybody aboard hears of it at once, and can wake it, read its files, and write into its book\..*Whoever is named here stays named, and what several have made nobody takes home alone\./s, 'all of it before anything is there'); const box = k => body(app).querySelector(`[data-key=${k}]`);
    assert.equal(box('path').value, '~/'); assert.deepEqual(['path', 'name', 'what', 'learnt_from', 'wakes_with', 'wish'].filter(k => box(k).attrs.required !== undefined), ['path', 'name', 'what']); for (const [k, v] of Object.entries({ path: '~/mos', name: ' Moss ', what: 'a small echo', learnt_from: 'three lines of mine' })) await type(app, `[data-key=${k}]`, v);
    for (const v of ['qwen', 2]) body(app).querySelectorAll('input').find(e => e.attrs.value === v || e.value === v).checked = true; app.did.length = 0; await send(app, 0); assert.equal(body(app).querySelector('.sorry').textContent, 'There is nothing at ~/mos.'); assert.equal(box('name').value, ' Moss ', 'nothing typed is lost'); assert.ok(button(app, 'Lay it in')); no = ''; await send(app, 0);
    assert.deepEqual(app.did.at(-1), ['cradle_lay', { path: '~/mos', name: 'Moss', what: 'a small echo', learnt_from: 'three lines of mine', makers: ['qwen'], child_of: [2] }]); assert.equal(app.cards.open.key, 'cradle:5'); assert.equal(app.cards.open.el.attrs['aria-label'], 'Moss', 'whoever cannot see it hears its name as well'); const says = /It lies in its cradle, 3 files\..*On your disk stayed “venv\/” and “\.env”\. What could be a key by its name does not come along, nor what the ship may not read, /s; assert.match(text(app), says, 'also as long as the lists do not know it'); await soon(60); assert.match(text(app), says); assert.doesNotMatch(text(app), /as state|knows nothing|sleeps for now|another line|up again, too/); app.cards.back(); await soon(); assert.equal(app.cards.open.key, 'nursery', 'and from there it is one step back');
  },
  async 'the second half of a double click wakes nobody'() {
    const c = lies(5, 'Moss', ['captain']), app = aboard({ cradles: [c], reply: v => (v === 'cradle_wake' ? woke({ id: 5 }) : whole(c)) }), press = async (words, detail, form) => { let goes = true; await button(app, words).fire('click', { detail, preventDefault() { goes = false; } }); if (goes) await send(app, form); return app.did.length; };          // in a browser the button sends its form unless somebody prevents that
    await small(app, 5, {}, laid()); assert.equal(await press('Wake it', 2, 0), 0, 'the first half has laid it in just before, and then this button lies there'); assert.equal(await press('Wake it', 1, 0), 1); assert.deepEqual(app.did, [['cradle_wake', { id: 5, say: '' }]]);
  },
  async 'what went wrong comes into sight, as it is'() {
    const no = 'Nothing in ~/odd can come along: ".a\u202etxt.exe" and ".*b* and *c*" would stay where they are.', app = aboard({ reply: v => { if (v === 'cradle_lay') throw new No(no); return { here: [] }; } }), seen = []; await nursery(app); await button(app, 'Lay something of yours in').fire('click'); await soon(); const wrong = body(app).querySelector('.sorry'); wrong.scrollIntoView = o => seen.push([o.block, wrong.hidden]); await send(app, 0);
    assert.deepEqual(seen, [['nearest', false]], 'with everything unfolded it lies below the edge'); assert.match(wrong.textContent, /"\.\*b\* and \*c\*" would stay/, 'that is the name of the file'); assert.doesNotMatch(wrong.textContent, /\u202e/);
  },
  async 'what was typed is still there after the ship was started again'() {
    const form = async (app = aboard({ reply: () => ({ here: [] }) })) => { await nursery(app); await button(app, 'Lay something of yours in').fire('click'); await soon(); return app; }, said = app => ['path', 'name', 'learnt_from', 'wish'].map(k => body(app).querySelector(`[data-key=${k}]`).value), ticks = app => body(app).querySelectorAll('input').filter(e => e.checked).map(e => e.attrs.value ?? e.value), fold = app => body(app).querySelector('details');
    let app = await form(); assert.ok(!fold(app).open); for (const [k, v] of Object.entries({ path: '~/moss', name: 'Moss', learnt_from: 'three lines of mine' })) await type(app, `[data-key=${k}]`, v); body(app).querySelectorAll('input').filter(e => ['qwen', 2].includes(e.attrs.value ?? e.value)).forEach(e => { e.checked = true; }); fold(app).open = true; reload(); app.cards.close();
    app = await form(); assert.deepEqual(said(app), ['~/moss', 'Moss', 'three lines of mine', '']); assert.deepEqual(ticks(app), ['qwen', 2]); assert.ok(fold(app).open); app.cards.close(); app = await form(); assert.deepEqual([said(app), ticks(app)], [['~/', '', '', ''], []], 'whoever puts it away has finished with it'); app.cards.close();
    const c = lies(5, 'Moss', ['captain']), newer = async what => { const a = aboard({ cradles: [{ ...c, what }], reply: v => (v === 'folders' ? { here: [] } : whole({ ...c, what })) }); await small(a, 5); await button(a, 'Lay in a newer state').fire('click'); await soon(); return a; }; app = await newer('a small mind'); await type(app, '[data-key=changed]', 'it rhymes'); reload(); app.cards.close(); app = await newer('a poet'); assert.deepEqual(['changed', 'what'].map(k => body(app).querySelector(`[data-key=${k}]`).value), ['it rhymes', 'a poet'], 'only what the captain has typed'); app.cards.close();
  },
  async 'two of one name, and one whose name was taken out'() {
    let done; const c = lies(5, 'Moss', ['captain']), app = aboard({ cradles: [lies(1, 'Moss', ['gemma']), lies(2, 'Moss', ['qwen', 'mini']), c], reply: v => (v === 'cradle_lay' ? new Promise(r => { done = r; }) : v === 'folders' ? { here: [] } : whole(c)) }); await nursery(app); await button(app, 'Lay something of yours in').fire('click'); await soon(); assert.deepEqual(body(app).querySelectorAll('.chips')[1].querySelectorAll('label').map(l => l.textContent), ['Moss, by Gemma', 'Moss, by Qwen and Mini', 'Moss, by you']); app.cards.close();
    await small(app, 5); await button(app, 'Lay in a newer state').fire('click'); await soon(); for (const [k, v] of Object.entries({ path: '~/moss', name: '', changed: 'it rhymes' })) await type(app, `[data-key=${k}]`, v); const goes = body(app).querySelectorAll('form')[0].fire('submit'); await soon(); app.cards.close(); done(laid({ state: 2 })); await goes; assert.equal(app.signs.pop()[0], '“Moss” lies in its cradle.');
  },
  async 'what the ship does not know about it, it says'() {
    const says = async r => { const c = lies(5, 'Moss', ['captain'], { wakes: false }), app = aboard({ cradles: [c], reply: () => whole(c) }); await small(app, 5, {}, laid({ n: 1, ...r })); return text(app); };
    assert.match(await says({ runs: ['a.py', 'b.py'] }), /It lies in its cradle, 1 file\..*several programs in it, “a\.py” and “b\.py”, and the ship does not know which of them wakes it, so it sleeps for now\./s); assert.match(await says({}), /found nothing in it that it could start, so it sleeps for now\./); assert.doesNotMatch(await says({}), /On your disk stayed/); assert.doesNotMatch(await says({ state: 2 }), /It lies in its cradle, /, 'somebody has laid in another one meanwhile');
    assert.match(await says({ stayed: [...'abcdefghi'].map(n => `${n}.key`) }), /“i\.key”\. What could/, 'each of them has its name there'); assert.match(await says({ stayed: ['checkpoints/2026-12-24-forty-sentences-about-rain/epoch-0012/tokens.txt'] }), /On your disk stayed “checkpoints[^”]*…[^”]*tokens\.txt”\./, 'and it is not the whole folder'); assert.match(await says({ line: 'python3 ./talk.py', up: true }), /1 file\. It is up again, too\.It is another line now that wakes it: python3 \.\/talk\.py/);
  },
  async 'whose reading goes elsewhere is said before'() {
    const form = async outside => { const app = aboard(); app.ship.S.nursery.outside = outside; await nursery(app); assert.match(text(app), /What the crew or you have made that makes something itself: .* None of them goes out into the world from here\./s); await button(app, 'Lay something of yours in').fire('click'); await soon(); return text(app); }; assert.match(await form(['Claude', 'Gemma']), /Claude and Gemma think on other people’s computers\. What they read goes there\./); assert.match(await form(['Claude']), /Claude thinks on other people’s computers\. What she reads goes there\./); for (const none of [[], undefined]) assert.doesNotMatch(await form(none), /other people/);
  },
  async 'nobody lays it in twice, and the card may be put away meanwhile'() {
    let done; const moss = lies(5, 'Moss', ['captain']), app = aboard({ reply: v => (v === 'folders' ? { at: '~', up: '', here: [] } : v === 'cradle_lay' ? new Promise((yes, no) => { done = [yes, no]; }) : whole(moss)) }), open = async () => { await nursery(app); await button(app, 'Lay something of yours in').fire('click'); await soon(); for (const [k, v] of Object.entries({ path: '~/moss', name: 'Moss', what: 'x', learnt_from: 'y' })) await type(app, `[data-key=${k}]`, v); app.did.length = 0; }, lays = () => app.did.filter(d => d[0] === 'cradle_lay').length;
    await open(); const form = body(app).querySelectorAll('form')[0], first = form.fire('submit'); await soon(); assert.ok(button(app, 'The ship carries it in…')); await form.fire('submit'); assert.equal(lays(), 1); app.cards.back(); await soon(); done[0](laid()); await first; await soon(); assert.equal(app.cards.open.key, 'nursery', 'nothing opens by itself'); let [says, , look, open_] = app.signs.pop(); assert.deepEqual([says, look], ['“Moss” lies in its cradle.', 'Look']); open_(); await soon(); assert.match(text(app), /It lies in its cradle, 3 files\./);
    await open(); const again = body(app).querySelectorAll('form')[0].fire('submit'); await soon(); app.cards.back(); await soon(); done[1](new No('It is larger than 256 MB.')); await again; await soon(); assert.deepEqual(app.signs.pop().slice(0, 2), ['It is larger than 256 MB.', 'warn']);
  },
  async 'the folders that lie there are named while somebody types'() {
    const app = aboard({ reply: (v, a) => { if (a.under === '~/no') return Promise.reject(new Error('x')); return { at: a.under, up: '', here: [{ name: 'one' }, { name: 'two' }] }; } }); await nursery(app); await button(app, 'Lay something of yours in').fire('click'); await soon(); const near = () => body(app).querySelectorAll('datalist')[0].querySelectorAll('option').map(o => o.attrs.value ?? o.value), go = async v => { await type(app, '[data-key=path]', v); await soon(260); };
    assert.deepEqual(near(), ['~/one', '~/two']); app.did.length = 0; await go('~/o'); assert.deepEqual(app.did, [], 'that is still the same folder'); await go('~/one/'); assert.deepEqual(near(), ['~/one/one', '~/one/two']); await go('/'); assert.deepEqual(near(), ['/one', '/two']); await go('~/no/'); assert.deepEqual(near(), []); assert.doesNotMatch(text(app), /does not answer/); const path = body(app).querySelector('[data-key=path]'); path.value = '~/file:///home/robin/a%20b'; await path.fire('input', { inputType: 'insertFromPaste' }); assert.equal(path.value, '/home/robin/a b', 'as a file manager gives it');
  },
  async 'a newer state of one that is the captain’s'() {
    const c = lies(5, 'Moss', ['captain'], { states: [1] }); let n = 1; const app = aboard({ cradles: [PIP, c], reply: (v, a) => (v === 'cradle_lay' ? laid({ state: ++n, n: 1 }) : v === 'folders' ? { at: '~', up: '', here: [] } : whole({ ...c, state: n }, { states: [1, 2].slice(0, n), child_of: [{ id: 1, name: 'Pip', here: true }] })) });
    await small(app, 5); assert.match(text(app), /It is yours.*Taken home, it lies on your own disk with all its states and its book/s); await button(app, 'Lay in a newer state').fire('click'); await soon(); assert.equal(app.cards.open.key, 'lay:5'); assert.match(text(app), /lie beside the older states, and nothing in them changes\./); assert.doesNotMatch(text(app), /at rest any more/); assert.match(text(app), /it stays the line it was, as long as everything that it names is still in there, or else the ship looks for one itself\./); assert.doesNotMatch(text(app), /Which of these it comes from/, 'where it comes from is known already'); assert.equal(body(app).querySelector('[data-key=learnt_from]').value, 'forty sentences about rain'); assert.equal(body(app).querySelector('[data-key=name]').attrs.required, undefined, 'what lies in a fold cannot hold up the rest');
    await type(app, '[data-key=path]', '~/moss'); await type(app, '[data-key=changed]', 'it rhymes'); await type(app, '[data-key=learnt_from]', 'fifty sentences'); await send(app, 0); assert.deepEqual(app.did.at(-1), ['cradle_lay', { id: 5, path: '~/moss', learnt_from: 'fifty sentences', changed: 'it rhymes', makers: [], child_of: [] }], 'only what is another now'); assert.equal(app.cards.open.key, 'cradle:5'); assert.match(text(app), /It lies in its cradle, 1 file, as state 2\./);
  },
  async 'to rest, up again, and home'() {
    const c = lies(5, 'Moss', ['captain'], { state: 2 }); let fails = true; const app = aboard({ cradles: [c], reply: (v, a) => { if (v === 'cradle_rest') { c.rests = a.on; return {}; } if (v === 'cradle_home') { if (fails) throw new Error('x'); return { at: '~/Documents/StasisArk nursery/moss' }; } return whole(c, { states: [1, 2] }); } }); await small(app, 5); await button(app, 'Let it go to rest').fire('click'); await soon(); assert.deepEqual(app.did.at(-1), ['cradle_rest', { id: 5, on: true }]); await button(app, 'Lay in a newer state').fire('click'); await soon(); assert.match(text(app), /From then on it is not at rest any more\./); app.cards.back(); await soon(); const n = app.did.length; await button(app, 'Ask it to get up again').fire('click', { detail: 2 }); await soon(); assert.equal(app.did.length, n, 'the second half of a double click does not get it up again'); clock.now += 800; await button(app, 'Ask it to get up again').fire('click'); await soon(); assert.deepEqual(app.did.at(-1), ['cradle_rest', { id: 5, on: false }]);
    const twice = async () => { await button(app, 'Take it home').fire('click'); await soon(); const n = app.did.length; await button(app, 'Yes, take it home').fire('click'); await soon(); assert.equal(app.did.length, n, 'the second half of a double click is no answer'); clock.now += 800; await button(app, 'Yes, take it home').fire('click'); await soon(); }; await twice(); assert.match(text(app), /The ship does not answer/); fails = false; app.ship.S.nursery.cradles = [c]; await twice(); app.ship.S.nursery.cradles = []; await app.hear({ type: 'lists' }); await soon(); assert.match(text(app), /It is home\. With all its states and its book it lies on your disk now, in ~\/Documents\/StasisArk nursery\/moss\. If you ever want it here again, lay in the folder 2 in there, its newest state\. It gets a new book then\./);
  },
  async 'home, and its card was put away meanwhile'() {
    let done; const c = lies(5, 'Moss', ['captain']), app = aboard({ cradles: [c], reply: v => (v === 'cradle_home' ? new Promise(r => { done = r; }) : whole(c)) }); await small(app, 5); await button(app, 'Take it home').fire('click'); await soon(); clock.now += 800; const goes = button(app, 'Yes, take it home').fire('click'); await soon(); assert.ok(button(app, 'The ship carries it home…')); app.cards.close(); done({ at: '~/Documents/StasisArk nursery/moss-2' }); await goes; await soon();
    assert.deepEqual(app.signs, [['“Moss” is home. It lies on your disk now, in ~/Documents/StasisArk nursery/moss-2.']]);
  },
  async 'only its book goes home'() {
    const c = lies(5, 'Moss', ['captain'], { there: false, wakes: false }), app = aboard({ cradles: [c], reply: v => (v === 'cradle_home' ? { at: '~/Documents/StasisArk nursery/moss' } : whole(c, { states: [], files: [] })) }); await small(app, 5); assert.match(text(app), /Only its book can still go home, and then it lies here no more\./); assert.doesNotMatch(text(app), /all its states/); await button(app, 'Take it home').fire('click'); await soon(); clock.now += 800; await button(app, 'Yes, take it home').fire('click'); await soon(); assert.match(text(app), /^Its book is home\. It lies on your disk now, in ~\/Documents\/StasisArk nursery\/moss\.$/);
  },
  async 'whose it is, is seen on its card'() {
    let app = await opened(); assert.doesNotMatch(text(app), /It is yours/); assert.ok(!button(app, 'Take it home') && !button(app, 'Lay in a newer state')); app = aboard({ cradles: [lies(5, 'Moss', ['captain', 'gemma'])], reply: () => whole(lies(5, 'Moss', ['captain', 'gemma'])) }); await small(app, 5); assert.match(text(app), /It is yours as well.*you cannot take it home alone either\./s); assert.ok(button(app, 'Lay in a newer state') && !button(app, 'Take it home'));
    app = aboard({ cradles: [lies(5, 'Moss', ['captain', 'somebody-gone'])], reply: () => whole(lies(5, 'Moss', ['captain', 'somebody-gone'])) }); await small(app, 5); assert.ok(button(app, 'Take it home'), 'who is not aboard any more cannot be asked');
    const still = async makers => { const c = lies(5, 'Moss', makers, { rests: true }), a = aboard({ cradles: [c], reply: () => whole(c) }); await small(a, 5); return text(a).match(/nobody wakes it any more\.(.*?)Its book/s)[1]; }; assert.equal(await still(['captain', 'somebody-gone']), ' You can ask it to get up again.'); assert.equal(await still(['somebody-gone']), '');
  },
  // ---- what the captain hears ----
  'each thing that happens there is one sentence'() {
    const { ship } = aboard(), t = (d, who = 'gemma') => tale(ship, { id: 1, name: 'Pip', makers: ['gemma'], ...d }, who);
    assert.deepEqual([t({ do: 'in', what: 'a small mind' }), t({ do: 'grown', text: 'It hums.' }), t({ do: 'grown' }), t({ do: 'first', asked: 'hello?', text: 'rain' }), t({ do: 'made', text: 'a.svg' }), t({ do: 'woke', text: 'rain' }), t({ do: 'woke', asked: 'hello?', text: '' }), t({ do: 'wrote', kind: 'said', text: 'rain' }), t({ do: 'wrote', kind: 'measured', text: '3 of 4' }), t({ do: 'wrote', kind: 'word', text: 'Sleep well.' }), t({ do: 'rest' }), t({ do: 'up' }), t({ do: 'home' }), t({ do: 'home' }, 'glimmer'), t({ do: 'wakes' })],
      ['lays “Pip” into a cradle in the nursery: a small mind.', 'lays a newer “Pip” into its cradle. “It hums.”', 'lays a newer “Pip” into its cradle.', 'wakes “Pip” with “hello?”, and it says its first words: “rain”', 'wakes “Pip”, and it makes something for the first time: a.svg.', 'wakes “Pip”. It answers: “rain”', 'wakes “Pip” with “hello?”. It says nothing.', 'keeps in the book of “Pip” what it said: “rain”', 'writes into the book of “Pip”, as measured: “3 of 4”', 'writes into the book of “Pip”: “Sleep well.”', 'lets “Pip” go to rest.', 'asks “Pip” to get up again.', 'takes “Pip” home, onto her own computer.', 'takes “Pip” home, onto their own computer.', '']);
    assert.equal(t({ do: 'woke', text: 'rain\nand  rain' }), 'wakes “Pip”. It answers: “rain and rain”'); assert.ok(t({ do: 'first', text: 'la '.repeat(500) }).length < 340, 'somebody who sings all night takes no more room than others');
  },
  async 'the captain hears of a cradle and of first words, and of nothing else'() {
    const app = aboard(), ev = (who, d) => heard(app, { type: 'cradle', who, data: { id: 1, name: 'Pip', makers: ['gemma'], ...d } }), signs = () => app.signs.splice(0).map(s => s[0]); ev('gemma', { do: 'in', what: 'x' }); ev('glimmer', { do: 'in', what: 'x' }); ev('glimmer', { do: 'first', text: 'rain' }); ev('qwen', { do: 'made', text: 'a.svg' });
    assert.deepEqual(signs(), ['Gemma has laid “Pip” into a cradle in the nursery.', 'The Glimmer Twins have laid “Pip” into a cradle in the nursery.', '“Pip” in the nursery has said its first words, to the Glimmer Twins.', '“Pip” in the nursery has made something for the first time: a.svg.']); for (const d of ['grown', 'wrote', 'rest', 'up', 'home', 'woke', 'wakes', 'sleeps']) ev('gemma', { do: d }); ev('captain', { do: 'first', text: 'rain' }); assert.deepEqual(signs(), []);
    ev('gemma', { do: 'in', what: 'x', makers: ['gemma', 'captain'] }); ev('gemma', { do: 'grown', text: 'It hums.', makers: ['gemma', 'captain'], joined: ['captain'] }); assert.deepEqual(signs(), ['Gemma has laid “Pip” into a cradle in the nursery. You are in it too, as one of those who made it.', 'Gemma lays a newer “Pip” into its cradle. “It hums.” You are in it too, as one of those who made it.'], 'whoever is named hears of that');
    ev('gemma', { do: 'wrote', kind: 'noticed', text: 'It hums.', makers: ['gemma', 'captain'] }); ev('gemma', { do: 'rest', makers: ['captain'] }); ev('gemma', { do: 'woke', text: 'rain', makers: ['captain'] }); assert.deepEqual(signs(), ['Gemma writes into the book of “Pip”, as noticed: “It hums.”', 'Gemma lets “Pip” go to rest.'], 'if it is the captain’s as well');
    app.ship.S.nursery.cradles = [PIP]; answers(async () => whole(PIP)); await small(app, 1); ev('gemma', { do: 'first', text: 'rain' }); assert.deepEqual(signs(), [], 'whoever looks at it sees it there');
  },
  async 'the logbook has it in the nursery'() {
    Object.assign(globalThis, { IntersectionObserver: class { observe() {} unobserve() {} disconnect() {} } }); const e = (id, who, data) => ({ id, type: 'cradle', who, ts: 1000 + id, room: 'nursery', data: { id: 1, name: 'Pip', makers: ['gemma'], ...data } }), day = { date: '2026-12-28', name: 'Monday', feasts: [], line: '', events: [e(1, 'gemma', { do: 'in', what: 'a small mind' }), e(2, 'captain', { do: 'first', text: 'rain', asked: 'hello?' })] };
    const app = aboard({ reply: (v, a) => (a.date ? day : [{ day: day.date }]) }); await logbook(app); assert.match(text(app), /The nursery, .*Gemma ?lays “Pip” into a cradle in the nursery: a small mind\..*Captain ?wakes “Pip” with “hello\?”, and it says its first words: “rain”/s);
  },
  async 'optional learnt_from, GPU wake selector, edit, export and prune'() {
    const c = lies(5, 'Moss', ['captain'], { state: 2 }), book = [page(1, 'in', { who: 'captain', text: '' }), page(2, 'noticed', { who: 'captain', text: 'tyop' })];
    const app = aboard({
      cradles: [c],
      nursery: { cradles: [c], awake: null, gpu: true },
      reply: (v, a) => {
        if (v === 'cradle_wake') return woke({ id: 5, on_gpu: a.gpu !== 'cpu' });
        if (v === 'cradle_edit') { book[1].text = a.text; return whole(c, { learnt_from: '', states: [1, 2], book: [...book] }); }
        if (v === 'cradle_export') return { at: '~/Documents/StasisArk nursery/moss' };
        if (v === 'cradle_prune') return whole({ ...c, state: 1 }, { learnt_from: '', states: [1], book: [...book] });
        return whole(c, { learnt_from: '', states: [1, 2], book: [...book] });
      },
    });
    await small(app, 5);
    assert.doesNotMatch(text(app), /Learnt from:/, 'omitted when empty');
    assert.ok(body(app).querySelector('[data-key=gpu]'), 'GPU wake selector shown when GPU available');
    await choose(app, '[data-key=gpu]', 'gpu'); await send(app, 0);
    assert.deepEqual(app.did.at(-1), ['cradle_wake', { id: 5, say: '', gpu: 'gpu' }]);
    assert.match(text(app), /Woken on the local graphics card\./);

    // Edit own book entry
    await body(app).querySelector('[data-key=edit-2]').fire('click'); await soon();
    await type(app, '[data-key=edit-text]', 'typo fixed');
    await body(app).querySelectorAll('form').find(f => f.querySelector('[data-key=edit-text]')).fire('submit'); await soon();
    assert.deepEqual(app.did.at(-1), ['cradle_edit', { id: 5, entry: 2, text: 'typo fixed' }]);
    assert.match(text(app), /typo fixed/);

    // Keep a copy (non-destructive export)
    await button(app, 'Keep a copy').fire('click'); await soon();
    assert.deepEqual(app.did.at(-1), ['cradle_export', { id: 5 }]);
    assert.match(app.signs.at(-1)[0], /StasisArk nursery\/moss/);

    // Prune a single state (with double-click confirmation)
    await button(app, 'Remove state').fire('click'); await soon();
    clock.now += 800;
    await button(app, 'Yes, remove this state').fire('click'); await soon();
    assert.deepEqual(app.did.at(-1), ['cradle_prune', { id: 5, state: 1 }]);
  },
  async 'inline SVG collapses cleanly behind the rendering and never enters the DOM'() {
    const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="40"/></svg>';
    const app = await opened({}, woke({ said: `Seed: rose\n${svg}\nDone.`, picture: '/seen/woken-1-rose.jpg', about: 'an SVG drawing' }));
    await send(app, 0);
    assert.equal(body(app).querySelectorAll('svg').length, 0, 'untrusted SVG is never inserted into the DOM');
    assert.equal(body(app).querySelector('img.print2').attrs.src, '/seen/woken-1-rose.jpg');
    const det = body(app).querySelector('[data-key=raw-svg]');
    assert.ok(det && !det.open, 'raw SVG starts collapsed');
    assert.equal(det.querySelector('summary').textContent, 'Raw SVG');
    assert.equal(det.querySelector('pre').textContent, svg);
    const pres = body(app).querySelectorAll('pre').map(p => p.textContent);
    assert.deepEqual(pres, ['Seed: rose', 'Done.', svg], 'surrounding prose stays visible outside details');
    assert.ok(button(app, 'Expand'));

    // Open Raw SVG survives a background lists refresh without rebuilding the image node
    const imgBefore = body(app).querySelector('img.print2');
    det.open = true;
    await app.hear({ type: 'lists' }); await soon();
    assert.ok('open' in body(app).querySelector('[data-key=raw-svg]').attrs);
    assert.equal(body(app).querySelector('img.print2'), imgBefore);

    // Truncated >20KB SVG (no closing </svg>) still collapses when a rendered picture is present
    const trunc = await opened({}, woke({ said: 'Big:\n<svg viewBox="0 0 100 100"><path d="M0 0', more: true, picture: '/seen/woken-1-big.jpg', about: 'an SVG drawing' }));
    await send(trunc, 0);
    assert.ok(body(trunc).querySelector('[data-key=raw-svg]'));
    assert.match(body(trunc).querySelector('[data-key=raw-svg]').querySelector('pre').textContent, /^<svg viewBox=/);
    assert.equal(body(trunc).querySelectorAll('pre')[0].textContent, 'Big:');

    // Raw SVG without a rendered picture stays visible as plain text
    const noPic = await opened({}, woke({ said: svg, picture: null }));
    await send(noPic, 0);
    assert.ok(!body(noPic).querySelector('[data-key=raw-svg]'));
    assert.equal(body(noPic).querySelector('pre').textContent, svg);

    // Non-SVG picture (e.g. WAV waveform or PNG from w.made) does NOT collapse w.said under Raw SVG
    const wavPic = await opened({}, woke({ said: svg, made: ['hum.wav'], picture: '/seen/woken-1-wav.jpg', about: '"hum.wav". A sound, 2 seconds long.' }));
    await send(wavPic, 0);
    assert.ok(!body(wavPic).querySelector('[data-key=raw-svg]'), 'WAV waveform picture should not hide raw SVG text');
    assert.equal(body(wavPic).querySelector('pre').textContent, svg);

    // Linear-time guarantee: 200 KB adversarial repeated unclosed delimiters finish in < 100ms
    const t0 = Date.now();
    for (const bad of ['<!--'.repeat(50_000) + '<svg></svg>', '<![CDATA['.repeat(23_000) + '<svg></svg>', '<svg '.repeat(40_000), '<?xml '.repeat(35_000) + '<svg></svg>']) {
      const adv = await opened({}, woke({ said: bad, picture: '/seen/woken-1-a.jpg', about: 'an SVG drawing' }));
      await send(adv, 0);
      if (bad.startsWith('<?xml')) assert.ok(body(adv).querySelector('[data-key=raw-svg]'));
      else assert.ok(!body(adv).querySelector('[data-key=raw-svg]'));
    }
    assert.ok(Date.now() - t0 < 250, 'adversarial inputs should finish rapidly without ReDoS');
  },
  async 'clicking a nursery picture or Expand opens and closes the lightbox'() {
    const app = await opened({}, woke({ said: '', made: ['chart.png'], about: '"chart.png"', picture: '/seen/woken-1-chart.jpg' }));
    await send(app, 0);
    const box = () => document.body.querySelector('div.lightbox');
    assert.ok(!box());

    // Clicking the image button opens the lightbox
    await body(app).querySelector('button.zoom').fire('click');
    assert.ok(box());
    assert.equal(box().querySelector('img').attrs.src, '/seen/woken-1-chart.jpg');
    assert.equal(box().attrs.role, 'dialog');

    // Clicking inside the sheet keeps it open; clicking the backdrop closes it
    await box().querySelector('div.lightbox-sheet').fire('click');
    assert.ok(box(), 'clicking sheet does not dismiss');
    await box().fire('click');
    assert.ok(!box(), 'clicking backdrop dismisses');

    // Clicking Expand opens the lightbox; Escape closes ONLY the lightbox (card stays open)
    await button(app, 'Expand').fire('click');
    assert.ok(box());
    let stopped = 0;
    await document.fire('keydown', { key: 'Escape', stopPropagation() { stopped++; }, preventDefault() {} });
    assert.ok(!box(), 'Escape dismisses lightbox');
    assert.equal(stopped, 1, 'Escape stops propagation so the underlying card stays open');
    assert.equal(app.cards.open.key, 'cradle:1');

    // Close button dismisses it cleanly, and closing the card also cleans up an open lightbox
    await button(app, 'Expand').fire('click');
    assert.ok(box());
    await box().querySelector('[data-key=lightbox-close]').fire('click');
    assert.ok(!box());

    await button(app, 'Expand').fire('click');
    assert.ok(box());
    app.cards.close();
    assert.ok(!box(), 'closing the card dismisses any open lightbox');
  },
  async 'book entries with saved SVG collapse raw XML, render on demand, cache, and expand'() {
    const svg = '<svg viewBox="0 0 200 200"><circle cx="100" cy="100" r="80" fill="#c93f37"/></svg>';
    const book = [
      page(1, 'in', { who: 'gemma', text: '' }),
      page(2, 'first', { who: 'claude', text: `Rosette:\n${svg}` }),
      page(3, 'said', { who: 'claude', text: '<svg viewBox="0 0 200 200"><path d="M0 0…' }),
    ];
    let failRender = true;
    const app = aboard({
      reply: (v, a) => {
        if (v === 'cradle_render') {
          if (failRender) throw new No('The darkroom could not draw that SVG.');
          return { picture: `/seen/woken-book-${a.id}-${a.entry}.jpg`, about: 'an SVG drawing' };
        }
        return whole(PIP, { book });
      },
    });
    await small(app, 1);
    assert.equal(body(app).querySelectorAll('svg').length, 0, 'book SVG never enters the DOM');
    assert.ok(body(app).querySelector('[data-key=raw-svg-2]') && !body(app).querySelector('[data-key=raw-svg-2]').open);
    assert.ok(body(app).querySelector('[data-key=raw-svg-3]') && !body(app).querySelector('[data-key=raw-svg-3]').open);
    assert.ok(body(app).querySelector('[data-key=render-2]'), 'complete SVG entry offers Show rendering');
    assert.ok(!body(app).querySelector('[data-key=render-3]'), 'truncated SVG entry does not offer broken render button');
    assert.match(text(app), /Truncated in the book — wake it to render\./);

    // Failed render shows error cleanly and leaves button retryable
    await body(app).querySelector('[data-key=render-2]').fire('click'); await soon();
    assert.match(text(app), /The darkroom could not draw that SVG\./);
    assert.ok(body(app).querySelector('[data-key=render-2]'));

    // Successful render caches on the card and expands in the lightbox
    failRender = false;
    await body(app).querySelector('[data-key=render-2]').fire('click'); await soon();
    assert.deepEqual(app.did.filter(d => d[0] === 'cradle_render'), [['cradle_render', { id: 1, entry: 2 }], ['cradle_render', { id: 1, entry: 2 }]]);
    assert.equal(body(app).querySelector('img.print2').attrs.src, '/seen/woken-book-1-2.jpg');
    assert.ok(!body(app).querySelector('[data-key=render-2]'), 'replaced by rendered picture');

    // Background lists refresh keeps cached picture without calling cradle_render again
    const callsBefore = app.did.length;
    await app.hear({ type: 'lists' }); await soon();
    assert.equal(app.did.length, callsBefore);
    assert.equal(body(app).querySelector('img.print2').attrs.src, '/seen/woken-book-1-2.jpg');

    // Expanding the rendered book entry picture opens the lightbox and Esc closes it
    await button(app, 'Expand').fire('click');
    const lb = document.body.querySelector('div.lightbox');
    assert.ok(lb && lb.querySelector('img').attrs.src === '/seen/woken-book-1-2.jpg');
    await document.fire('keydown', { key: 'Escape', stopPropagation() {}, preventDefault() {} });
    assert.ok(!document.body.querySelector('div.lightbox'));
  },
};
const name = process.argv[2]; if (name === '--list') console.log(Object.keys(tests).join('\n')); else { await tests[name](); process.exit(0); }
