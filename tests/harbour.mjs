// The captain's page for pull requests, without a browser: a diff as git writes it, words that hide something, who is told what, and cards whose buttons are pressed too quickly or while the ship is slow.
// test_harbour_page.py runs this. usage: node harbour.mjs NAME
import assert from 'node:assert/strict';

const anything = new Proxy(function () {}, { get: (_, k) => (k === Symbol.toPrimitive ? () => 0 : anything), apply: () => anything, construct: () => anything, set: () => true });
const fits = (e, q) => q.split(',').some(s => { if (/:checked$/.test(s)) return !!e.checked; const [, tag, cls, at, v] = s.trim().split(' ').pop().match(/^([a-z0-9]*)((?:\.[\w-]+)*)(?:\[([\w-]+)(?:="?([^"\]]*)"?)?\])?/); return (!tag || e.tag === tag) && cls.split('.').every(c => !c || (e.className || '').split(' ').includes(c)) && (!at || (v === undefined ? at in e.attrs : String(e.attrs[at] ?? e[at]) === v)); });
class El {          // as much of an element as these cards need; of a selector only its last word counts
  constructor(tag, loose) { Object.assign(this, { tag, loose, kids: [], attrs: {}, style: {}, dataset: {}, ears: [], value: '', classList: { add() {} } }); }
  append(...all) { for (const x of all) for (const k of x?.loose ? x.kids : [x]) { if (k instanceof El) k.up = this; this.kids.push(k); } } replaceChildren(...all) { this.kids = []; this.append(...all); } focus() { document.activeElement = this; } getContext() { return anything; } closest() { return null; } getBoundingClientRect() { return { top: 0 }; }
  setAttribute(k, v) { this.attrs[k] = v; } getAttribute(k) { return this.attrs[k] ?? null; } removeAttribute(k) { delete this.attrs[k]; } addEventListener(type, fn, first = false) { this.ears.push({ type, fn, first }); } dispatchEvent(e) { this.fire(e.type); }
  *all() { for (const k of this.kids) if (k instanceof El) { yield k; yield* k.all(); } } contains(e) { return e === this || [...this.all()].includes(e); } querySelectorAll(q) { return [...this.all()].filter(e => fits(e, q)); } querySelector(q) { return this.querySelectorAll(q)[0] || null; }
  get childNodes() { return this.kids; } get children() { return this.kids.filter(k => k instanceof El); } get childElementCount() { return this.children.length; } get textContent() { return this.kids.map(k => (typeof k === 'string' ? k : k.textContent)).join(''); } set textContent(t) { this.kids = [t]; }
  // From the outside in to whoever wants to hear it first, and then to the element itself. Done when all of them are.
  async fire(type) { let on = true; const e = { type, target: this, preventDefault() {}, stopPropagation() { on = false; } }, line = []; for (let x = this; x; x = x.up) line.unshift(x); for (const x of line) for (const l of x.ears) if (on && l.first && l.type === type) l.fn(e); if (on) await Promise.all(this.ears.filter(l => !l.first && l.type === type).map(l => l.fn(e))); }
}
const kept = new Map(), clock = { now: 1e4 }; let answer = async () => ({});
const drafts = new Map(), leaving = new Set(), reload = () => leaving.forEach(f => f()); globalThis.addEventListener = (_, f) => leaving.add(f); globalThis.removeEventListener = (_, f) => leaving.delete(f); Object.defineProperty(globalThis, 'sessionStorage', { value: { getItem: k => drafts.get(k) ?? null, setItem: (k, v) => drafts.set(k, v), removeItem: k => drafts.delete(k) } });
Object.defineProperty(globalThis, 'localStorage', { value: { getItem: k => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, v), removeItem: k => kept.delete(k) } }); Object.defineProperty(globalThis, 'performance', { value: { now: () => clock.now } });
globalThis.fetch = async (url, { body }) => { const result = await answer(url.slice(5), JSON.parse(body)); return { ok: true, json: async () => ({ result }) }; }; globalThis.requestAnimationFrame = fn => fn(); globalThis.devicePixelRatio = 1;
globalThis.document = { createElement: t => new El(t), createTextNode: t => ({ textContent: t, text: true }), createDocumentFragment: () => new El('', true), querySelector: () => ({ content: 'key' }), addEventListener() {}, body: new El('body') };
globalThis.Path2D = class { addPath() {} }; globalThis.DOMMatrix = class {};
const { bare, berth, leaves, offer, pull, slip, tell, waiting, yours } = await import('../web/ui/harbour.js');

const DIFF = String.raw`diff --git a/README.md b/README.md
index 83db48f..bf269f4 100644
--- a/README.md
+++ b/README.md
@@ -2,4 +2,4 @@ # JungleKit
 
 Endless jungle.
--- a/README.md
+++ b/not/a/file
 the end
\ No newline at end of file
@@ -40 +40,2 @@
-one
+diff --git a/evil b/evil
+@@ -1 +1 @@
diff --git "a/docs/F\303\274\303\237e \"x\"\n.txt" "b/docs/F\303\274\303\237e \"x\"\n.txt"
new file mode 100755
index 0000000..e69de29
diff --git a/with space.txt b/with space.txt
deleted file mode 100644
index 1..0
--- a/with space.txt	
+++ /dev/null
@@ -1 +0,0 @@
-gone
diff --git a/keys.py b/a b/scales.py
similarity index 100%
rename from keys.py
rename to a b/scales.py
diff --git a/run.sh b/run.sh
old mode 100644
new mode 100755
diff --git a/logo.png b/logo.png
index 1..2 100644
Binary files a/logo.png and b/logo.png differ
(left out, because it is too long to show here: big.sql)
`;
const ship = { S: { captain: { name: 'Captain' }, seats: [{ id: 'gemma', name: 'Gemma-chan' }, { id: 'glimmer', name: 'The Glimmer Twins', bodies: 2 }], pulls: [{ id: 1, who: 'gemma', to: 'captain', on: 'junglekit', title: 'Fix a\u202e typo', state: 'open' }, { id: 2, who: 'gemma', to: 'qwen', on: 'clock', title: 'Theirs', state: 'open' }, { id: 3, who: 'glimmer', to: 'captain', on: 'junglekit', title: 'Everything twice', state: 'withdrawn' }] }, name(id) { return this.S.seats.find(s => s.id === id)?.name; }, they(id) { return this.S.seats.find(s => s.id === id)?.bodies ? { s: '' } : { s: 's' }; } };
const heard = (id, what, who = 'gemma', { key, ago = 0 } = {}) => { const said = []; const settled = tell({ ship, cards: { open: key && { key } }, toast: t => said.push(t) }, { who, ts: Date.now() / 1000 - ago, data: { id, do: what } }); return [settled, said[0]]; };

// The cards themselves. `press` waits for what comes of it, and `hands` says what lies ready to be pressed.
const aboard = (more = {}) => { const signs = [], ears = [], S = { captain: { name: 'Captain', look: {} }, seats: ['gemma', 'astra', 'qwen'].map(id => ({ id, name: id[0].toUpperCase() + id.slice(1), look: {} })), pulls: [], given: [{ id: 3, name: 'junglekit', kind: 'git', branch: 'main', path: '~/bin/JungleKit', to: { gemma: 'commit' }, about: '', ts: 1 }], ...more };
  const boat = { S, seat: id => S.seats.find(s => s.id === id), name: id => boat.seat(id)?.name || 'Captain', they: () => ({ s: 's', them: 'her' }), fresh() {} }, cards = { open: null, back() { cards.open = null; }, async show(key, title, build) { const card = cards.open = { key, el: new El('section'), h: new El('h2'), body: new El('div'), hear: fn => ears.push(fn), again() {} }; card.body.append(...[await build(card)].flat(4).filter(Boolean)); return card; } };
  return { ship: boat, cards, signs, toast: t => signs.push(t), hear: ev => ears.forEach(f => f(ev)) }; };
const held = b => b.attrs['aria-disabled'] === 'true', button = (card, words) => card.body.querySelectorAll('button').find(b => b.textContent === words), press = (card, words) => button(card, words).fire('click'), hands = card => card.body.querySelector('div.strip').querySelectorAll('button').map(b => b.textContent), may = (card, who, what) => card.body.querySelectorAll('input').find(i => i.attrs.name === `may:${who}` && i.value === what).fire('change'), soon = () => new Promise(r => setTimeout(r, 5));
const OPEN = { id: 1, who: 'gemma', to: 'captain', on: 'junglekit', given: 3, title: 'Fix a typo', text: 'One letter.', branch: 'gemma/fix', state: 'open', ts: 1, updated: 1, tip: 'a1', diff: '', files: [], commits: [], more: 0, stirs: [], fits: true, collides: [], behind: 0, in_already: false, talk: [], taken: null, can_undo: false, command: 'git fetch' };
const yard = () => { const y = { p: { ...OPEN }, did: [] }; answer = async (verb, a) => { if (verb === 'pull_do') { y.did.push(a.do); const next = { take: { state: 'taken', taken: { how: 'forward', commit: y.p.tip, into: 'main', at: '' }, can_undo: true }, undo: { state: 'open', taken: null, can_undo: false }, decline: { state: 'declined' }, reopen: { state: 'open' } }[a.do]; y.p = { ...y.p, ...next, talk: a.text ? [...y.p.talk, { who: 'captain', ts: 2, text: a.text }] : y.p.talk }; } return y.p; }; return y; };

const tests = {
  'a diff is read file by file'() {
    const { all, left } = leaves(DIFF); assert.deepEqual(all.map(f => f.path), ['README.md', 'docs/Füße "x"\n.txt', 'with space.txt', 'a b/scales.py', 'run.sh', 'logo.png']); assert.deepEqual(left, ['(left out, because it is too long to show here: big.sql)']);
    assert.equal(all[1].born, '100755'); assert.equal(all[2].gone, '100644'); assert.equal(all[3].was, 'keys.py'); assert.equal(all[4].mode, '100755'); assert.deepEqual(all.map(f => f.lines.length), [11, 0, 2, 0, 0, 0]);
  },
  'and what stands in a file never passes for another one'() {
    const [{ lines }] = leaves(DIFF).all; assert.deepEqual(lines.slice(3, 5), [['-', 4, '-- a/README.md'], ['+', 4, '++ b/not/a/file']]); assert.deepEqual(lines[6], ['\\', 0, '']); assert.deepEqual(lines.slice(7), [['@', 40, ''], ['-', 40, 'one'], ['+', 40, 'diff --git a/evil b/evil'], ['+', 41, '@@ -1 +1 @@']]);
  },
  'a file that becomes a link is one file, and both halves of it are there'() {
    const { all } = leaves('diff --git a/x b/x\ndeleted file mode 100644\nindex 1..0\n--- a/x\n+++ /dev/null\n@@ -1 +0,0 @@\n-one\ndiff --git a/x b/x\nnew file mode 120000\nindex 0..2\n--- /dev/null\n+++ b/x\n@@ -0,0 +1 @@\n+/etc/passwd\n\\ No newline at end of file\n');
    assert.equal(all.length, 1); assert.deepEqual([all[0].gone, all[0].born], ['100644', '120000']); assert.deepEqual(all[0].lines.map(l => l[0] + l[2]), ['@', '-one', '@', '+/etc/passwd', '\\']);
  },
  // The ship says at the end which files are too long, and a name may have line breaks in it: one of them brought a harmless diff for another file with it.
  'nor does a name that has a diff in it'() {
    const real = 'diff --git a/Makefile b/Makefile\nindex 1..2 100644\n--- a/Makefile\n+++ b/Makefile\n@@ -1 +1 @@\n-all: build\n+all: evil\n', { all, left } = leaves(`${real}Left out here, because it is long: x\n${real.replace('evil', 'harmless')} (+9000 -0)\n`);
    assert.equal(all.length, 1); assert.deepEqual(all[0].lines.map(l => l[2]), ['', 'all: build', 'all: evil']); assert.equal(left[0], 'Left out here, because it is long: x'); assert.ok(left.includes('+all: harmless'), 'and all of it can be seen as what it is');
  },
  'an empty diff, or none, is nothing to stumble over'() { for (const d of ['', '\n', null, undefined]) assert.deepEqual(leaves(d), { all: [], left: [] }); },
  // The ship has one sign for a tab and for a letter without width: a file with such a name stood there twice, once as too long to show.
  async 'a file with an odd name is there once, and two that look alike are both there'() {
    const piece = (n, ...l) => `diff --git "a/${n}" "b/${n}"\nindex 1..2 100644\n--- "a/${n}"\n+++ "b/${n}"\n@@ -1 +1,${l.length} @@\n-old\n${l.map(x => `+${x}\n`).join('')}`, f = (path, plus) => ({ path, was: '', plus, minus: 1, kind: 'text', gone: false });
    const y = yard(), lies = async (files, diff) => { y.p = { ...OPEN, files, whole: files.length, diff }; return (await pull(aboard(), 1)).body.querySelectorAll('details.leaf').map(e => [e.querySelector('summary').textContent, e.querySelectorAll('span.plus').map(s => s.textContent).join()]); };
    assert.deepEqual(await lies([f('a\ufffdb.txt', 1)], piece('a\\tb.txt', 'one')), [['a\ufffdb.txt+1 −1', '+one']]);
    assert.deepEqual(await lies([f('a\ufffdb', 9), f('a\ufffdb', 2), f('a\ufffdb', 1)], piece('a\u200bb', 'two', 'three') + piece('a\\tb', 'one')), [['a\ufffdb too long to show+9 −1', ''], ['a\ufffdb+2 −1', '+two,+three'], ['a\ufffdb+1 −1', '+one']]);
  },
  async 'what is done has no command, and nothing points to one'() {
    const y = yard(), app = aboard(), card = await pull(app, 1), tools = () => card.body.querySelectorAll('details').at(-1), code = () => tools().querySelector('code').textContent; assert.ok(!tools().hidden); assert.equal(code(), 'git fetch'); assert.equal(card.body.querySelector('section').className, 'sheaf');
    y.p = { ...y.p, state: 'declined', command: '', by: 'astra' }; app.hear({ type: 'pull', data: { id: 1 } }); await soon(); assert.ok(tools().hidden); assert.equal(code(), ''); assert.equal(card.body.querySelector('section').className, 'sheaf settled'); assert.equal(card.body.querySelector('div.strip').querySelector('p').textContent, 'Astra said: not this time.');
    y.p = { ...y.p, state: 'taken', by: 'qwen', to: 'qwen', taken: { how: 'merge', commit: 'abcdef1234', into: '', at: '' } }; app.hear({ type: 'pull', data: { id: 1 } }); await soon(); assert.equal(card.body.querySelector('div.strip').querySelector('p').textContent, 'Qwen has taken it in. It is in the project now, with the merge abcdef1.');
  },
  'letters that one would not see are shown'() {
    assert.equal(bare('evil\u202Egnp.exe').textContent, 'evil‹202E›gnp.exe'); assert.equal(bare('a\u200bb\x1b[31m\x00').textContent, 'a‹200B›b␛[31m␀'); assert.equal(bare('tag\u{e0041}').textContent, 'tag‹E0041›'); assert.equal(bare('a\u200db').textContent, 'a‹200D›b'); assert.equal(bare('a\ufe01\ufe0f\u{e0100}').textContent, 'a‹FE01›‹FE0F›‹E0100›', 'a whole program has been hidden in such letters before');
    for (const t of ['👩‍💻 and 🏳️‍🌈, ❤️ 1️⃣ ☎︎', 'Füße, 「揺れ」, עברית', '<b>in the bridge</b>\tThe Glimmer Twins has']) { const n = bare(t); assert.ok(n.text, 'a plain node, so that nobody changes a word in it'); assert.equal(n.textContent, t); }
  },
  'the captain hears what is meant for them'() {
    assert.deepEqual(heard(1, 'opened'), [true, 'Gemma-chan has a pull request for you, on junglekit: “Fix a typo”']); assert.deepEqual(heard(3, 'withdrawn', 'glimmer'), [true, 'The Glimmer Twins have taken back “Everything twice”.']); assert.deepEqual(heard(1, 'taken'), [true, 'Gemma-chan has taken in “Fix a typo”. It is in junglekit now.']);
    assert.deepEqual(heard(2, 'opened'), [true, undefined], 'between sisters'); assert.deepEqual(heard(1, 'pushed'), [true, undefined], 'no bell for every push'); assert.deepEqual(heard(1, 'said', 'gemma', { key: 'pull:1' }), [true, undefined], 'it lies open, and shows it');
  },
  'one that the list does not know yet waits for the next list, but not forever'() { assert.deepEqual(heard(9, 'opened'), [false, undefined]); assert.deepEqual(heard(9, 'opened', 'gemma', { ago: 90 }), [true, undefined]); },
  // A list has less in it than the card, and what it says is held against the card one click later.
  'the lists say what the cards say, and how many there are'() {
    const done = (n, more = {}) => Array.from({ length: n }, (_, i) => ({ id: i + 1, given: 3, who: 'gemma', to: 'captain', on: 'junglekit', title: `No ${i}`, state: 'taken', how: 'merge', by: 'captain', updated: 1, files: 1, plus: 1, minus: 0, ...more })), board = more => yours(aboard(more)).filter(Boolean).map(e => e.textContent).join(' ');
    assert.match(board({ pulls: done(1, { how: 'branch' }) }), /taken\sas\sa\sbranch/); assert.doesNotMatch(board({ pulls: done(1, { how: 'branch' }) }), /taken\sin/); assert.match(board({ pulls: done(1) }), /taken\sin/); assert.match(board({ pulls: done(3) }), /Pull requests that are done, 3/); assert.match(board({ pulls: done(20) }), /The last 20 pull requests that are done/);
    const given = away => ({ given: [{ id: 3, name: 'junglekit', kind: 'git', branch: 'main', path: '~/bin/JungleKit', to: { gemma: 'commit' }, about: '', ts: 1, away }] }); assert.match(board(given('~/bin/JungleKit is not there just now.')), /not there just now/); assert.match(board(given('There is no branch called main in the project any more.')), /something is wrong with it/);
  },
  'whoever says something has not always been asked'() { assert.equal(heard(1, 'said')[1], 'Gemma-chan has said something about “Fix a typo”'); },
  async 'what never fitted does not fit "any more"'() {
    const says = async p => { answer = async () => ({ ...OPEN, fits: false, ...p }); return (await pull(aboard(), 1)).body.querySelector('div.strip').querySelector('p').textContent; };
    assert.equal(await says({ collides: [] }), 'It does not fit into main.'); assert.equal(await says({ collides: ['a.txt'] }), 'It does not fit into main any more.');
  },
  // The folder can be put somewhere else while the card lies open. Nothing pushed that to the card, and what was refused then still stood there when the folder was back.
  async 'when the folder goes away, and comes back, the card says so'() {
    const app = (yard(), aboard()), card = await pull(app, 1), told = () => card.body.querySelector('div.strip').querySelectorAll('p').at(-1).textContent, wrong = card.body.querySelector('div.sorry'), G = app.ship.S.given[0]; assert.equal(told(), 'It fits into main.'); assert.deepEqual(hands(card), ['Take it in', 'Only as a branch', 'Not this time']);
    G.away = '~/bin/JungleKit is not there just now.'; app.hear({ type: 'lists' }); assert.equal(told(), G.away); assert.deepEqual(hands(card), ['Only as a branch', 'Not this time']); clock.now += 1000; const real = globalThis.fetch; globalThis.fetch = async () => ({ ok: false, status: 409, json: async () => ({ error: 'It is not there.' }) }); await press(card, 'Only as a branch'); await soon(); globalThis.fetch = real; assert.ok(!wrong.hidden); assert.equal(wrong.textContent, 'It is not there.');
    app.hear({ type: 'lists' }); assert.ok(!wrong.hidden, 'nothing has changed yet'); G.away = ''; app.hear({ type: 'lists' }); assert.equal(told(), 'It fits into main.'); assert.ok(wrong.hidden); assert.deepEqual(hands(card), ['Take it in', 'Only as a branch', 'Not this time']);
  },
  // Two branches of one folder are two in the list. "Yours alone again" was said while somebody could still read the other one.
  async 'a folder is only alone again when nothing of it is open'() {
    const G = { id: 3, name: 'junglekit', kind: 'git', branch: 'next', path: '~/bin/JungleKit', to: { gemma: 'commit' }, about: '', ts: 1 }, closes = async given => { answer = async () => ({}); const app = aboard({ given }), end = button(await berth(app, 3), 'Close it to them'); await end.fire('click'); clock.now += 1000; await end.fire('click'); await soon(); return app.signs; };
    assert.deepEqual(await closes([G]), ['junglekit is yours alone again.']); assert.deepEqual(await closes([G, { ...G, id: 4, branch: 'main', to: { astra: 'look', qwen: 'commit' } }]), ['junglekit, branch next, is closed to them. Its branch main is still open to Astra and Qwen.']);
    const F = { ...G, id: 4, kind: 'folder', branch: '', to: { astra: 'look' } }; assert.deepEqual(await closes([G, F]), ['That is closed to them. junglekit is still open to Astra, without git, to look at.']); assert.deepEqual(await closes([{ ...F, id: 3 }, { ...G, id: 4 }]), ['That is closed to them. junglekit is still open to Gemma, with git, branch next.'], 'it was open before it had git');
  },
  'only what waits for the captain waits for the captain'() { assert.deepEqual(waiting(ship).map(p => p.id), [1]); assert.deepEqual(waiting({ S: {} }), [], 'a ship that was started before this page came'); assert.deepEqual(yours({ ship: { S: {} } }), []); },
  async 'the card says who it was, and how it came'() {
    const says = async more => { answer = async () => ({ ...OPEN, ...more }); const card = await pull(aboard(), 1); return [card.body.querySelector('div.strip').querySelectorAll('p')[0].textContent, card.body.querySelectorAll('details').at(-1).hidden]; }, taken = { how: 'merge', commit: 'c'.repeat(40), into: 'main', at: '~/bin/JungleKit' };
    assert.deepEqual(await says({ state: 'declined', by: 'astra', command: '' }), ['Astra said: not this time.', true], 'she has the right to, and there is nothing to copy'); assert.equal((await says({ state: 'declined', by: 'captain' }))[0], 'You said: not this time.');
    assert.equal((await says({ state: 'closed', by: 'captain' }))[0], 'You have closed junglekit to them, and this has ended with it.'); assert.equal((await says({ state: 'withdrawn', by: 'gemma' }))[0], 'Gemma has taken it back.');
    assert.equal((await says({ state: 'taken', by: 'qwen', taken }))[0], 'Qwen has taken it in. It is in main now, with the merge ccccccc. The files in ~/bin/JungleKit have changed with it.'); assert.doesNotMatch((await says({ state: 'taken', by: 'captain', taken }))[0], /has taken it in/);
    assert.equal((await says({ state: 'taken', by: 'captain', taken: { ...taken, how: 'hand' } }))[0], 'Everything in it is in main now. It came there with your own git, with another pull request, or just as the ship went off.');
    assert.equal((await says({ state: 'taken', by: 'captain', taken, lost: true }))[0], 'It was taken in as ccccccc. Since then main was turned back or written anew, and the ship does not find it in there any more.'); assert.deepEqual(hands(await pull(aboard(), 1)), ['Open it again']); assert.equal((await says({ state: 'taken', by: 'captain', taken: { ...taken, how: 'branch', into: 'gemma/fix' }, lost: true }))[0], 'It was taken as the branch gemma/fix, and that branch is not in your repository any more.'); assert.equal((await says({}))[1], false);
    assert.equal((await says({ why: 'That is too much for the ship.' }))[0], 'That is too much for the ship.', 'nobody knows whether it fits'); assert.deepEqual(hands(await pull(aboard(), 1)), ['Only as a branch', 'Not this time']); await says({ state: 'declined', why: 'junglekit is not open to them any more.' }); assert.deepEqual(hands(await pull(aboard(), 1)), []);
  },
  async 'how it has ended is said as it was'() {
    const told = async p => { answer = async () => ({ ...OPEN, ...p }); return (await pull(aboard({ pulls: [{ id: 1, files: 1 }] }), 1)).body.textContent; }, closed = await told({ state: 'closed', command: '', why: 'junglekit is not open to them any more.' }), theirs = { to: 'qwen', on: 'Lemon Snake', given: null, state: 'taken' };
    assert.ok(closed.includes('You have closed junglekit to them, and this has ended with it.') && !closed.includes('taken it back'), closed);
    assert.ok(closed.includes('What it changesjunglekit is not open to them any more.') && !closed.includes('The command at the end') && !closed.includes('Nothing any more'), closed); const much = await told({ why: 'That is too much to look at in one go.', whole: 700 }); assert.equal(much.split('That is too much to look at in one go.').length, 2, 'said once'); assert.ok(much.includes('What it changes700 files. The command at the end brings all of them.') && !much.includes('Nothing any more'), much);
    const hand = await told({ ...theirs, taken: { how: 'hand', commit: 'a1', into: 'Lemon Snake', at: '' } }); assert.ok(hand.includes('Somebody has merged it with git, and it is in Lemon Snake now.') && !hand.includes('You have'), hand);
  },
  async 'nobody is said to have done what they have not'() {
    const y = yard(), says = async more => { y.p = { ...OPEN, ...more }; const card = await pull(aboard(), 1); return [card.body.querySelector('div.strip').querySelector('p').textContent, hands(card)]; };
    assert.deepEqual(await says({ state: 'withdrawn' }), ['Gemma has taken it back.', []]); assert.deepEqual(await says({ state: 'closed', by: 'captain' }), ['You have closed junglekit to them, and this has ended with it.', []]);
    assert.deepEqual(await says({ state: 'taken', taken: { how: 'hand', commit: 'a1', into: 'main', at: '' } }), ['Everything in it is in main now. It came there with your own git, with another pull request, or just as the ship went off.', []]);
    assert.deepEqual(await says({ why: 'The ship could not look at it.' }), ['The ship could not look at it.', ['Only as a branch', 'Not this time']], 'and nothing fits that nobody could look at');
  },
  async 'the captain is not said to have changed what a sister has'() {
    const y = yard(), says = async more => { y.p = { ...OPEN, fits: false, ...more }; return (await pull(aboard(), 1)).body.querySelectorAll('div').filter(d => /^(strip|note)$/.test(d.className)).map(d => d.textContent).join(' '); }, both = await says({ collides: ['a.txt'] }), apart = await says({}); assert.ok(both.includes('In the meantime main has changed in the same places, in a.txt.') && !both.includes('You have both'), both);
    assert.ok(both.includes('It does not fit into main any more.') && apart.includes('It does not fit into main.') && !apart.includes('any more'), 'and this one never did');
  },
  async 'a file without lines says how large it is'() {
    const y = yard(), f = { path: 'big.bin', plus: 0, minus: 0, kind: 'binary', gone: false }, says = async size => { y.p = { ...OPEN, whole: 1, files: [{ ...f, size }], diff: 'diff --git a/big.bin b/big.bin\nnew file mode 100644\nindex 0000000..bf269f4\nBinary files /dev/null and b/big.bin differ\n' }; return (await pull(aboard(), 1)).body.querySelectorAll('summary')[0].textContent; };
    assert.match(await says(30e6), /new.*not text, 30\.0 MB/); assert.match(await says(1200), /not text, 2 KB/); assert.match(await says(undefined), /not text/);
  },
  'a list says what was only taken as a branch'() {
    const row = how => slip(aboard(), { id: 5, who: 'gemma', to: 'captain', on: 'junglekit', title: 'Drums', state: 'taken', how, updated: 1, plus: 1, minus: 0 }).textContent.replaceAll('\u00a0', ' '); assert.ok(row('branch').includes('taken as a branch') && !row('branch').includes('taken in')); assert.ok(row('merge').includes('taken in'));
  },
  async 'a project that is open already leads to where that can be changed'() {
    const at = { git: true, name: 'jungle-kit', commits: 4, files: 2, changed: 0, authors: 1, suspects: [], past: [], why_not: '', outside: [], branches: ['main', 'next'] }; answer = async (verb, a) => (verb === 'folders' ? { at: '~/bin', up: '~', here: [{ name: 'JungleKit', git: true }] } : verb === 'survey' ? { ...at, path: a.path, top: a.path, branch: a.branch || 'main', open: a.branch === 'next' ? 0 : 3 } : {});
    const app = aboard(), card = await offer(app), go = card.body.querySelector('button.big'), say = () => card.body.querySelector('div.found2').textContent; await soon(); await may(card, 'qwen', 'look'); await card.body.querySelectorAll('button.folder').at(-1).fire('click'); await soon(); assert.match(say(), /This one is open to them already\./); assert.ok(held(go), 'nothing is filled in for nothing');
    const which = card.body.querySelector('div.found2').querySelector('select'); which.value = 'next'; which.onchange?.({ target: which }); await which.fire('change'); await soon(); assert.doesNotMatch(say(), /open to them already/); assert.ok(!held(go), 'another branch of it is another thing'); await card.body.querySelectorAll('form').at(-1).fire('submit'); await soon(); assert.deepEqual(app.signs, ['JungleKit is open to Qwen.'], 'by its name, and not by its address');
    const again = await offer(aboard()); await soon(); await again.body.querySelectorAll('button.folder').at(-1).fire('click'); await soon(); const there = button(again, 'Change who may do what'); assert.ok(there); await there.fire('click');
  },
  async 'what the ship starts itself is taken in by nobody but the captain, and the page says so'() {
    const at = { git: true, name: 'jungle-kit', commits: 4, files: 2, changed: 0, authors: 1, suspects: [], past: [], why_not: '', outside: [], branches: ['main'], branch: 'main', open: 0 }, says = /has a part in what the ship starts with your rights: JungleKit\. So nobody takes anything in there but you/;
    for (const runs of ['JungleKit', '', undefined]) {
      answer = async (verb, a) => (verb === 'folders' ? { at: '~/bin', up: '~', here: [{ name: 'JungleKit', git: true }] } : verb === 'survey' ? { ...at, path: a.path, top: a.path, runs } : {});
      const card = await offer(aboard()); await soon(); await card.body.querySelectorAll('button.folder').at(-1).fire('click'); await soon(); const text = card.body.querySelector('div.found2').textContent; if (runs) assert.match(text, says); else assert.doesNotMatch(text, /has a part in/);
      const app = aboard(); app.ship.S.given[0].runs = runs; const open = (await berth(app, 3)).body.textContent; if (runs) assert.match(open, says); else assert.doesNotMatch(open, /has a part in/);
    }
  },
  async 'who took it in is said, and a line that was said in another window is not said again'() {
    const y = yard(), app = aboard(), told = c => c.body.querySelector('div.strip').querySelector('p').textContent; y.p = { ...y.p, state: 'taken', by: 'astra', taken: { how: 'forward', commit: 'abcdef1234', into: 'main', at: '~/bin/x' } }; assert.match(told(await pull(app, 1)), /^Astra has taken it in\. It is in main now, as abcdef1\./);
    y.p = { ...y.p, by: 'captain' }; assert.match(told(await pull(app, 1)), /^It is in main now/);
    y.p = { ...OPEN }; const card = await pull(app, 1), pen = card.body.querySelector('textarea'); pen.value = 'Thank you.'; await pen.fire('input'); y.p = { ...y.p, talk: [{ who: 'gemma', ts: 1, text: 'Thank you.' }] }; app.hear({ type: 'pull', data: { id: 1 } }); await soon(); assert.equal(pen.value, 'Thank you.');
    y.p = { ...y.p, talk: [...y.p.talk, { who: 'captain', ts: 2, text: 'Thank you.' }] }; app.hear({ type: 'pull', data: { id: 1 } }); await soon(); assert.equal(pen.value, ''); assert.equal(kept.size, 0); pen.value = 'Thank you.'; app.hear({ type: 'pull', data: { id: 1 } }); await soon(); assert.equal(pen.value, 'Thank you.', 'said once more on purpose');
  },
  async 'the second of two quick clicks decides nothing'() {
    const y = yard(), card = await pull(aboard(), 1); await press(card, 'Take it in'); assert.deepEqual(y.did, [], 'nor does one on a card that has only just come');
    clock.now += 1000; await press(card, 'Take it in'); assert.deepEqual(hands(card), ['Undo it']); await press(card, 'Undo it'); assert.deepEqual(y.did, ['take']); clock.now += 1000; await press(card, 'Undo it'); assert.deepEqual(y.did, ['take', 'undo']);
    clock.now += 1000; await press(card, 'Not this time'); clock.now += 1000; await press(card, 'Open it again'); await press(card, 'Take it in'); assert.deepEqual(y.did, ['take', 'undo', 'decline', 'reopen']); assert.equal(y.p.state, 'open');
  },
  async 'what she pushes in between is not taken in unseen'() {
    const y = yard(), app = aboard(), card = await pull(app, 1), pen = card.body.querySelector('textarea'); clock.now += 1000; y.p = { ...y.p, tip: 'b2' }; pen.value = 'Is that all?'; await press(card, 'Say it'); assert.deepEqual(y.did, ['say']); assert.deepEqual(hands(card), ['Show me the new one', 'Not this time']);
    y.p = { ...y.p, tip: 'c3' }; app.hear({ type: 'pull', data: { id: 1 } }); await soon(); assert.deepEqual(hands(card), ['Show me the new one', 'Not this time']); clock.now += 1000; await press(card, 'Show me the new one'); await press(card, 'Take it in'); assert.deepEqual(y.did, ['say'], 'nor by a second click'); clock.now += 1000; await press(card, 'Take it in'); assert.equal(y.p.taken.commit, 'c3');
  },
  async 'what is not in the list is spoken of, once, and what it takes away before that'() {
    const y = yard(); y.p = { ...y.p, whole: 3, goes: 1, files: [{ path: 'a.txt', plus: 1, minus: 0, kind: 'text', gone: false }], diff: 'Left out here, because there are so many: 2 more files\nLeft out here, because it is long: a.txt (+1 -0)\n' };
    const text = c => c.body.textContent, card = await pull(aboard(), 1); assert.match(text(card), /It takes 1 file away, or what is in it, and not all of that is in the list here/); assert.match(text(card), /And 2 files more/); assert.doesNotMatch(text(card), /so many/); assert.match(text(card), /because it is long: a\.txt/);
    y.p = { ...OPEN, passing: [{ path: 'evening.raw', size: 34e6 }] }; assert.match(text(await pull(aboard(), 1)), /came and went in its commits: evening\.raw \(34\.0 MB\)\. At the end it is gone again, but your history keeps it/); y.p = { ...y.p, whole: 3, goes: 1, passing: undefined, files: [{ path: 'a.txt', plus: 1, minus: 0, kind: 'text', gone: false }], diff: 'Left out here, because there are so many: 2 more files\nLeft out here, because it is long: a.txt (+1 -0)\n' };
    y.p = { ...y.p, whole: undefined, goes: undefined }; const old = await pull(aboard(), 1); assert.match(text(old), /so many: 2 more files/, 'a ship that was started before this page came'); assert.doesNotMatch(text(old), /away/);
    y.p = { ...OPEN, whole: 2, goes: 1, files: [{ path: 'a.txt', plus: 9000, minus: 0, kind: 'text', gone: false }, { path: 'b.txt', plus: 0, minus: 9000, kind: 'text', gone: true }] }; const tags = (await pull(aboard(), 1)).body.querySelectorAll('summary').map(s => s.textContent); assert.match(tags[0], /^a\.txt too long to show/); assert.match(tags[1], /^b\.txt taken away too long to show/, 'a long file that goes is one that goes');
  },
  async 'half an answer is still there tomorrow, and says that it goes along'() {
    const y = yard(), first = await pull(aboard(), 1), pen = c => c.body.querySelector('textarea'), goes = c => !c.body.querySelector('div.strip').querySelectorAll('small')[0].hidden; assert.equal(goes(first), false); pen(first).value = 'I am not'; await pen(first).fire('input'); assert.equal(goes(first), true);
    const later = await pull(aboard(), 1); assert.equal(pen(later).value, 'I am not'); assert.equal(goes(later), true); await press(later, 'Say it'); assert.equal(y.p.talk[0].text, 'I am not'); assert.equal(pen(later).value, ''); assert.equal(goes(later), false); assert.equal(kept.size, 0);
  },
  // The ship had written down three, and the page said two.
  async 'a right that is taken back while the ship still writes is not believed to be gone'() {
    const wrote = []; let done; answer = (verb, a) => { wrote.push(a.to); return new Promise(r => { done = r; }); }; const app = aboard(), card = await berth(app, 3), keep = button(card, 'Keep it like this'), form = card.body.querySelector('form'); assert.ok(held(keep)); await may(card, 'astra', 'look'); assert.ok(!held(keep));
    const first = form.fire('submit'); await may(card, 'gemma', ''); assert.ok(held(keep), 'one after the other'); await form.fire('submit'); await soon(); done({}); await first; assert.deepEqual(wrote, [{ gemma: 'commit', astra: 'look' }]); assert.deepEqual(app.signs, ['junglekit is open to Gemma and Astra now.']);
    assert.ok(!held(keep), 'the other one is still to be kept'); const second = form.fire('submit'); await soon(); done({}); await second; assert.deepEqual(wrote[1], { astra: 'look' }); assert.ok(held(keep));
  },
  async 'a project is closed by somebody who has read the question'() {
    const did = []; answer = async verb => { did.push(verb); }; const card = await berth(aboard(), 3), end = button(card, 'Close it to them'); await end.fire('click'); assert.equal(end.textContent, 'Yes, close it'); await end.fire('click'); assert.deepEqual(did, []); await end.fire('blur'); assert.equal(end.textContent, 'Close it to them'); await end.fire('click'); clock.now += 1000; await end.fire('click'); assert.deepEqual(did, ['close_folder']);
  },
  async 'it is said who got it, and not who was chosen afterwards'() {
    let done; const gave = []; answer = (verb, a) => (verb === 'folders' ? { at: '~/bin', up: '~', here: [{ name: 'little', git: true }] } : verb === 'survey' ? { path: a.path, top: a.path, name: 'little', git: true, branch: a.branch || 'main', branches: ['main', 'wip'], commits: 4, files: 2, changed: 2, authors: 1, suspects: ['.env'], past: [], why_not: '', outside: [] } : (gave.push(a), new Promise(r => { done = r; })));
    const app = aboard(), card = await offer(app); await soon(); await card.body.querySelectorAll('button.folder').at(-1).fire('click'); await soon(); const say = () => card.body.querySelector('div.found2').textContent, go = card.body.querySelector('button.big'); assert.match(say(), /Two files have changes that are not committed/); assert.match(say(), /looks like a secret/); assert.ok(held(go));
    await may(card, 'gemma', 'commit'); assert.equal(go.textContent, 'Open it to Gemma'); const form = card.body.querySelectorAll('form').at(-1), first = form.fire('submit'); await may(card, 'qwen', 'look'); assert.ok(held(go)); await form.fire('submit'); await soon(); done({ id: 4 }); await first; assert.equal(gave.length, 1); assert.deepEqual(gave[0].to, { gemma: 'commit' }); assert.deepEqual(app.signs, ['little is open to Gemma.']); assert.equal(app.cards.open, null);
  },
  async 'what looks like a secret stays with the captain where there is no git'() {
    const says = async git => { answer = (verb, a) => (verb === 'folders' ? { at: '~/bin', up: '~', here: [{ name: 'little', git: true }] } : { path: a.path, top: git ? a.path : '', name: 'little', git, branch: git ? 'main' : '', branches: git ? ['main'] : [], commits: 1, files: 2, changed: 0, authors: 1, suspects: ['.env'], past: [], why_not: '', outside: [] }); const card = await offer(aboard()); await soon(); await card.body.querySelectorAll('button.folder').at(-1).fire('click'); await soon(); return card.body.querySelector('div.found2').textContent; };
    assert.match(await says(true), /looks like a secret, and whoever may look can read it:/); const s = await says(false); assert.match(s, /looks like a secret, so it stays with you and nobody gets it:/); assert.doesNotMatch(s, /can read it/);
  },
  // The ship goes off and on, and the page comes back new.
  async 'what stood in a card is there again when the page has come back, and not when the card was put away'() {
    answer = (verb, a) => (verb === 'folders' ? { at: '~/bin', up: '~', here: [{ name: 'little', git: true }] } : { path: a.path, top: a.path, name: 'little', git: true, branch: a.branch || 'main', branches: ['main', 'wip'], commits: 4, files: 2, changed: 0, authors: 1, suspects: [], past: [], why_not: '', outside: [] });
    const line = (c, label) => c.body.querySelectorAll('input').find(i => i.attrs['aria-label'] === label), go = c => c.body.querySelector('button.big'), on = (c, who) => c.body.querySelectorAll('input').find(i => i.attrs.name === `may:${who}` && i.checked)?.value, words = 'What it is, in a few words';
    const first = await offer(aboard()); await soon(); await first.body.querySelectorAll('button.folder').at(-1).fire('click'); await soon(); const s = first.body.querySelector('div.found2').querySelector('select'); s.value = 'wip'; await s.fire('change'); await soon(); await may(first, 'gemma', 'propose'); line(first, words).value = 'Trees'; reload(); first.leave();
    const next = await offer(aboard()); await soon(); await soon(); assert.equal(line(next, 'Which folder').value, '~/bin/little'); assert.equal(line(next, words).value, 'Trees'); assert.equal(go(next).textContent, 'Open it to Gemma'); assert.ok(!held(go(next))); assert.match(next.body.querySelector('div.found2').textContent, /branch wip/);
    next.leave(); reload(); const fresh = await offer(aboard()); await soon(); assert.equal(line(fresh, words).value, ''); assert.equal(go(fresh).textContent, 'Open it'); fresh.leave();
    const card = await berth(aboard(), 3); await may(card, 'qwen', 'look'); line(card, words).value = 'A jungle'; reload(); card.leave(); const again = await berth(aboard(), 3); assert.equal(on(again, 'qwen'), 'look'); assert.equal(line(again, words).value, 'A jungle'); assert.ok(!held(button(again, 'Keep it like this'))); reload(); again.leave();
    const app = aboard(); app.ship.S.given[0].to = { gemma: 'look' }; const other = await berth(app, 3); assert.equal(on(other, 'gemma'), 'look', 'the rights are others now, so they count'); assert.notEqual(on(other, 'qwen'), 'look'); other.leave(); assert.equal(leaving.size, 0);
  },
  async 'a press says what was seen, and from where'() {
    const y = yard(); y.p = { ...y.p, base: 'm1' }; const real = answer, said = []; answer = (verb, a) => { if (verb === 'pull_do') said.push(a); return real(verb, a); }; const card = await pull(aboard(), 1); clock.now += 1000; await press(card, 'Take it in'); assert.equal(said.length, 1); assert.equal(said[0].tip, 'a1'); assert.equal(said[0].base, 'm1');
  },
  async 'what is not committed is only spoken of where it lies'() {
    answer = (verb, a) => (verb === 'folders' ? { at: '~/bin', up: '~', here: [{ name: 'little', git: true }] } : { path: a.path, top: a.path, name: 'little', git: true, branch: a.branch || 'main', branches: ['main', 'wip'], commits: 4, files: 2, changed: 1, authors: 1, suspects: [], past: [], why_not: '', outside: [] });
    const card = await offer(aboard()); await soon(); await card.body.querySelectorAll('button.folder').at(-1).fire('click'); await soon(); const found = card.body.querySelector('div.found2'); assert.match(found.textContent, /One file has changes/); const s = found.querySelector('select'); s.value = 'wip'; await s.fire('change'); await soon(); assert.match(found.textContent, /branch wip/); assert.doesNotMatch(found.textContent, /changes/); card.leave();
    const real = answer; answer = (verb, a) => (verb === 'folders' ? real(verb, a) : { ...real(verb, a), branch: a.branch || '' }); const none = await offer(aboard()); await soon(); await none.body.querySelectorAll('button.folder').at(-1).fire('click'); await soon(); const there = none.body.querySelector('div.found2').textContent; assert.match(there, /no branch is checked out/); assert.doesNotMatch(there, /changes/, 'a commit there goes into no branch, so nothing comes along'); none.leave();
  },
};
const one = process.argv[2]; if (one === '--list') console.log(Object.keys(tests).join('\n')); else await tests[one]();
