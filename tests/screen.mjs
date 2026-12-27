// Her computer on the captain's page, without a browser: what lies in front, what the captain's mouse and keys send, and in which order.
// test_screen_page.py runs this. usage: node screen.mjs NAME
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { El, answers } from './window.mjs';

Object.assign(globalThis, { ResizeObserver: class { observe() {} }, location: { hash: '' } });
El.prototype.getBoundingClientRect = () => ({ x: 100, y: 50, width: 1280, height: 1000, left: 100, top: 50 }); El.prototype.setPointerCapture = El.prototype.scrollIntoView = () => {}; El.prototype.remove = function () { const k = this.up?.kids, i = k ? k.indexOf(this) : -1; if (i >= 0) k.splice(i, 1); };          // 100 of air above and below a picture of 1280 × 800
const { shoulder } = await import('../web/ui/people.js'), { Cards } = await import('../web/ui/cards.js'), { ford, kiss, rootTwo, touch, upTo } = await import('../web/art/ford.js');
const soon = (ms = 5) => new Promise(r => setTimeout(r, ms)), PAGE = { kind: 'image', title: '~/flower.html', image: '/glass/gemma/1', moves: true }, WINDOW = { kind: 'image', title: 'the screen', image: '/glass/gemma/2', window: true };
async function aboard({ screen = PAGE, hands = true, browser = !!screen.moves, away = false, reply = () => ({}) } = {}) {
  const did = [], ears = new Set(), S = { captain: { name: 'Captain', look: {}, room: 'lounge' }, seats: [{ id: 'gemma', name: 'Gemma', look: {}, state: 'awake', boarded: 1, bodies: 1, shows: {} }] }, now = { away, screen, hands, browser, always: false, recent: [], visits: [] };
  answers(async (verb, a) => { did.push([verb, a]); return verb === 'screen' ? now : reply(verb, a); });
  const ship = { S, seat: () => S.seats[0], name: () => 'Gemma', whose: () => 'Gemma’s', they: () => ({ s: 's', she: 'she', her: 'her', them: 'her' }), hear: f => { ears.add(f); return () => ears.delete(f); }, fresh() {} }, app = { ship, toast() {} };
  app.cards = new Cards(new El('div'), ship, () => {}); await shoulder(app, 'gemma'); await soon(); const el = app.cards.open.body;
  return { did, now, el, sent: verb => did.filter(d => d[0] === verb).map(d => { const { who, ...o } = d[1]; return o; }), hear: (type, data) => [...ears].forEach(f => f({ type, who: 'gemma', data, ts: 1 }, S.seats[0])), get live() { return el.querySelector('.live'); }, get glass() { return el.querySelector('.glass'); }, get says() { return el.querySelector('.reply').textContent; }, under: () => el.querySelectorAll('p.quiet').map(p => p.textContent).join('|') };
}
const at = (x, y, more) => ({ button: 0, pointerId: 1, clientX: 100 + x * 1280, clientY: 50 + 100 + y * 800, ...more }), press = async (e, ...keys) => { for (const key of keys) await e.fire('keydown', { key }); };

const tests = {
  async 'a page she has opened is there live, and a click lands where it was made'() {
    const a = await aboard(); assert.ok(a.live && !a.live.hidden && a.glass.hidden, 'the page itself, and not its photograph');
    await a.live.fire('pointerdown', at(.5, .25)); await a.live.fire('pointerup', at(.5, .25)); await soon();
    assert.deepEqual(a.sent('hand'), [{ kind: 'down', x: .5, y: .25 }, { kind: 'up', x: .5, y: .25 }]); await a.live.fire('pointerdown', at(.5, -.1)); await soon(); assert.equal(a.sent('hand').length, 2, 'beside the picture there is nothing to click on');
  },
  async 'letters arrive in the order they were typed'() {
    let n = 0; const got = [], a = await aboard({ reply: async (verb, o) => { if (verb === 'hand') { await soon(n++ ? 1 : 25); got.push(o.key); } } }); await press(a.live, ...'Rose', 'Enter', 'Tab', 'Escape', 'Shift'); await soon(60);
    assert.deepEqual(got, [...'Rose', 'Enter'], 'the first one was slow and is still the first. Tab and Escape lead out again');
  },
  async 'of many small moves only the last one counts, and down and up are never lost'() {
    const a = await aboard({ reply: () => soon(8) }); await a.live.fire('pointerdown', at(0, 0)); for (let i = 1; i < 30; i++) await a.live.fire('pointermove', at(i / 30, .5)); await a.live.fire('pointerup', at(1, 1)); await soon(60); const k = a.sent('hand').map(o => o.kind);
    assert.equal(k[0], 'down'); assert.equal(k.at(-1), 'up'); assert.ok(k.length < 6, k.join()); assert.ok(Math.abs(a.sent('hand').at(-2).x - 29 / 30) < 1e-9);
  },
  async 'what does not work is said, and the next click is a new try'() {
    let no = true; const a = await aboard({ reply: verb => { if (verb === 'hand' && no) throw new Error('gone'); } }); await press(a.live, 'a'); await soon(); assert.match(a.says, /The ship does not answer/); no = false; await press(a.live, 'b'); await soon(); assert.deepEqual(a.sent('hand').map(o => o.key), ['a', 'b']);
  },
  async 'whoever may only look sends nothing'() {
    const a = await aboard({ hands: false }); await a.live.fire('pointerdown', at(.5, .5)); await press(a.live, 'a'); await soon(); assert.deepEqual(a.sent('hand'), []); assert.match(a.el.textContent, /May I use her keyboard/);
  },
  async 'a page that she opens later is live as well'() {
    const a = await aboard({ screen: { kind: 'file', title: 'x.txt', text: 'la' } }); assert.ok(!a.live && !a.glass.hidden); assert.match(a.el.textContent, /Nothing here takes clicks just now/); a.hear('screen', PAGE); assert.ok(a.live && !a.live.hidden && a.glass.hidden);
    a.hear('screen', { kind: 'term', title: '~', text: '$ ls' }); assert.ok(a.live.hidden && !a.glass.hidden, 'and what she does next lies in front again'); const [, page] = a.el.querySelectorAll('button').filter(b => b.attrs['data-side']); await page.fire('click'); assert.ok(!a.live.hidden && a.glass.hidden, 'unless the captain wants the page');
  },
  async 'a page of her diary makes the screen dark, and afterwards it is a new view'() {
    const a = await aboard(), before = a.live; a.hear('screen', { kind: 'blank', title: 'something private' }); assert.ok(!a.live && !a.glass.hidden && before.src === '', 'nothing of the old picture stays behind the dark one'); assert.match(a.glass.textContent, /only hers/); a.hear('screen', PAGE); assert.ok(a.live && a.live !== before && !a.live.hidden);
  },
  async 'a ship from before the last restart'() {
    const { moves, ...old } = PAGE, a = await aboard({ screen: old, browser: false }); assert.ok(!a.live && !a.glass.hidden, 'only the photograph, and nothing breaks'); a.hear('screen', { kind: 'page', title: 'news', url: 'https://example.org' }); assert.ok(a.live && !a.live.hidden);
  },
  async 'a window of a program: a click, a drag, a word, and another look when it had time to answer'() {
    const a = await aboard({ screen: WINDOW, reply: () => soon(8) }); assert.ok(!a.live); await a.glass.fire('pointerdown', at(.5, .5)); await a.glass.fire('pointerup', at(.501, .5)); await a.glass.fire('pointerdown', at(0, 0)); await a.glass.fire('pointerup', at(1, 1)); await press(a.glass, 'a', 'ArrowLeft', ' ', 'Dead'); await soon(80);
    assert.deepEqual(a.sent('her_window').map(o => o.do), [[['click', .5, .5]], [['drag', 0, 0, 1, 1]], [['keys', 'a', 'left', 'space']]], 'letters that wait go together'); await soon(1000); assert.deepEqual(a.sent('her_window').at(-1), { do: [] }); assert.deepEqual(a.sent('hand'), []);
    a.hear('screen', { kind: 'file', title: 'x', text: 'y' }); await press(a.glass, 'b'); await soon(20); assert.equal(a.sent('her_window').length, 4, 'a file takes no keys');
  },
  // On every fraction p/q stands a circle of the size 1/2q². Two of them touch if their fractions are neighbours. In whole numbers, so that nothing is rounded.
  'Ford circles touch and never cross'() {
    const all = upTo(2, 12); assert.equal(new Set(all.map(c => c.p / c.q)).size, all.length, 'every fraction once'); assert.ok(all.some(c => c.p === 3 && c.q === 2) && !all.some(c => c.p === 2 && c.q === 4));
    for (const a of all) { assert.equal(a.x, a.p / a.q); assert.equal(a.r, 1 / (2 * a.q * a.q)); for (const b of all) if (a !== b) { const n = Math.abs(a.p * b.q - b.p * a.q); assert.ok(n >= 1); assert.equal(touch(a, b), n === 1); assert.ok(Math.hypot(a.x - b.x, a.r - b.r) > a.r + b.r - 1e-12); } }
  },
  'on the way to the root of two all of them kiss on one arc'() {
    const row = rootTwo(12); assert.deepEqual(row.slice(0, 6).map(c => `${c.p}/${c.q}`), ['1/1', '3/2', '7/5', '17/12', '41/29', '99/70']);
    for (let i = 1; i < row.length; i++) {
      const [a, b] = [row[i - 1], row[i]], [p, q, r, s] = [a.p, a.q, b.p, b.q].map(BigInt), n = q * q + s * s, x = p * q + r * s; assert.ok(touch(a, b)); assert.equal(x * x + 1n, 2n * n * n, 'x² + y² = 2, exactly');          // they touch at ((pq + rs) / (q² + s²), 1 / (q² + s²))
      const k = kiss(a, b), [kx, ky] = Array.isArray(k) ? k : [k.x, k.y]; assert.ok(Math.abs(kx - Number(x) / Number(n)) < 1e-12 && Math.abs(ky - 1 / Number(n)) < 1e-12); assert.ok(Math.abs(kx * kx + ky * ky - 2) < 1e-12);
    }
  },
  'both pictures and the new hair are in the list that the ship reads'() {
    const t = JSON.parse(readFileSync(new URL('../web/art/things.json', import.meta.url))); for (const k of ['ford_circles', 'root_two']) assert.equal(t.treasures[k].where, 'wall'); assert.ok(t.hair.includes('twintails') && t.headwear.ribbons !== undefined | t.headwear.includes?.('ribbons'));
  },
};

const name = process.argv[2]; if (name === '--list') console.log(Object.keys(tests).join('\n')); else { await tests[name](); process.exit(0); }
