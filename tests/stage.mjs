// The page's own store of drawings and its sky, without a browser: a canvas here only knows
// its size. test_stage.py runs this. usage: node stage.mjs NAME
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const anything = new Proxy(function () {}, { get: (_, k) => (k === Symbol.toPrimitive ? () => 0 : anything), apply: () => anything, construct: () => anything, set: () => true });
const drawn = [], glass = { drawImage: (img, x, y, w) => drawn.push({ img, x, w }) };          // whatever is laid on the window's own canvas
globalThis.document = { createElement: () => ({ width: 0, height: 0, getContext: kind => (kind === 'webgl2' ? null : anything), addEventListener() {} }), addEventListener() {} };
globalThis.Path2D = class { addPath() {} }; globalThis.DOMMatrix = class {}; console.warn = () => {};
const { Bank, level } = await import('../web/stage/bank.js'), { Scenery } = await import('../web/stage/scenery.js'), { Camera } = await import('../web/stage/camera.js'), { ROOMS } = await import('../web/art/rooms.js');

let baked = 0; const store = o => { const b = new Bank({ budget: 1e9, ...o }), bake = b.crayon.bake.bind(b.crayon); baked = 0; b.crayon.bake = (...a) => { baked++; return bake(...a); }; return b; };
const look = (b, name, n, w, h, whole) => { b.frame(whole); let gone = 0; for (let i = 0; i < n; i++) if (!(b.get(`${name}${i}`, 1, w, h, () => {}) || b.any(`${name}${i}`))) gone++; return gone; };
const held = b => [...b.map.values()].reduce((n, v) => n + v.img.width * v.img.height, 0);

// A window with the ship in it, as much of one as the stage needs. `glass.black`: its canvas was given another size, and nothing has been laid on it since.
async function open(w, h, dpr = 1, more = {}) {
  const el = () => { const parts = {}; return { style: anything, dataset: {}, classList: anything, children: [], querySelector: q => parts[q] ||= el(), addEventListener() {}, setAttribute() {}, append() {}, remove() {}, replaceChildren(...all) { this.children = all; } }; };
  const glass = { black: true, W: 300, H: 150, get width() { return this.W; }, set width(v) { this.W = v; this.black = true; }, get height() { return this.H; }, set height(v) { this.H = v; this.black = true; }, addEventListener() {}, getContext: () => new Proxy({}, { get: (_, k) => (k === 'drawImage' ? () => { glass.black = false; } : anything), set: () => true }) };
  const root = Object.assign(el(), { clientWidth: w, clientHeight: h }), of = root.querySelector; root.querySelector = q => (q === 'canvas' ? glass : of(q)); let sized, frame, t = 1000;
  Object.assign(globalThis, { devicePixelRatio: dpr, ResizeObserver: class { constructor(fn) { sized = fn; } observe() {} }, requestAnimationFrame: fn => { frame = fn; }, matchMedia: () => ({ matches: false }), addEventListener() {}, setInterval() {} });
  const make = document.createElement; document.createElement = n => (n === 'canvas' ? make(n) : el()); const { Stage } = await import('../web/stage/stage.js'), stage = new Stage(root, {});
  await stage.open({ seats: [], ship: 'Ark', captain: { name: 'Captain', room: 'lounge', look: 'cap' }, rooms: {}, works: [], table: [], radio: {}, reactor: {}, ...more }); const next = (ms = 40) => frame(t += ms); next();
  return { stage, glass, next, pull(w, h) { root.clientWidth = w; root.clientHeight = h; sized(); } };
}

// Words over heads, on a window of 1600 × 900. `heads`: where everybody's head is, by name; `now` goes on by itself. Every bubble says where it stands.
async function speaking(heads, { calm = false, edge = { t: 0, r: 0, b: 0, l: 0 }, film = null } = {}) {
  const node = () => ({ style: { setProperty() {} }, classList: { add() {}, toggle() {} }, kids: [], append(...k) { this.kids.push(...k); }, remove() {}, textContent: '', offsetWidth: 300, offsetHeight: 80 }), make = document.createElement; document.createElement = node; globalThis.matchMedia = () => ({ matches: calm });
  const { Bubbles } = await import('../web/stage/bubbles.js'), b = new Bubbles(node(), { head: id => heads[id], talk() {} }, { W: 1600, H: 900, k: 1 }); let now = performance.now() / 1000;
  const at = () => Object.fromEntries([...b.all].map(([id, v]) => { const [x, y] = v.el.style.translate.match(/-?\d+/g).map(Number); return [id, { x, y, bottom: y + v.h }]; }));
  return { b, at, say: (id, text) => { b.say(id, text, { cps: 40 }); }, on(seconds, each) { for (let i = 0; i < Math.round(seconds * 60); i++) { now += 1 / 60; b.step(now); b.place(1, film, edge); each?.(at()); } }, end() { document.createElement = make; } };
}

const tests = {
  // Three friends on one sofa. Whoever stood lower used to be served first: an answer hung above its question, and when the lowest went, all the others fell down in the middle of a word.
  async 'what was said last stands at the speaker, and the older words above it'() {
    const s = await speaking({ a: { x: 700, y: 520 }, b: { x: 760, y: 500 }, c: { x: 820, y: 540 } }); s.say('a', 'I have counted all the stars in the garden pond, and there are nine of them tonight.'); s.on(1); assert.equal(s.at().a.bottom, 520 - 12);
    s.say('b', 'Ten. One of them is a carp, and it would like to be left out of this.'); s.on(1); s.say('c', 'The carp counts itself.'); s.on(.8); const { a, b, c } = s.at(); assert.equal(c.bottom, 540 - 12, 'the last word is at her own head'); assert.ok(b.bottom < c.y && a.bottom < b.y, JSON.stringify({ a, b, c })); s.end();
  },
  // The third pushed the answer up, and the question, free again, sank down through it to her own head.
  async 'a question does not sink through its answer'() {
    const s = await speaking({ a: { x: 500, y: 520 }, b: { x: 727, y: 520 }, c: { x: 954, y: 520 } }); s.say('a', 'Has anybody seen the small brown teapot, the one with the crooked lid and the painted moon?'); s.on(1); s.say('b', 'It is in the garden. It wanted to see the stars, and I could not say no to it.'); s.on(1);
    s.say('c', 'It is a good teapot.'); s.on(1.5, now => assert.ok(now.a.bottom <= now.b.y + 40, `${now.a.bottom} against ${now.b.y}`)); const { a, b, c } = s.at(); assert.ok(a.bottom < b.y && b.bottom < c.y, JSON.stringify({ a, b, c })); s.end();
  },
  async 'two that begin in the same moment stand in their order as well'() { const s = await speaking({ a: { x: 700, y: 520 }, b: { x: 760, y: 520 } }); s.say('a', 'Shall we?'); s.say('b', 'We shall.'); s.on(.4); const { a, b } = s.at(); assert.ok(a.bottom < b.y, JSON.stringify({ a, b })); s.end(); },
  // "Nothing may ever be in front of a film": a bubble that fitted under the picture was pushed up into it by the next one.
  async 'no words are ever in front of a film'() {
    const film = { x: 300, y: 60, w: 1000, h: 500, rest: 740 }, s = await speaking({ a: { x: 620, y: 660 }, b: { x: 700, y: 660 }, c: { x: 780, y: 660 } }, { film }), free = now => { for (const [id, { x, y, bottom }] of Object.entries(now)) assert.ok(bottom <= film.y || y >= film.y + film.h || x >= film.x + film.w || x + 300 <= film.x, `${id} at ${x}, ${y}`); };
    s.say('a', 'I know this one. The lighthouse is not really a lighthouse at all.'); s.on(.6, free); const was = s.at().a; s.say('b', 'Do not tell me!'); s.on(.6, free); s.say('c', 'It is a very tall cat.'); s.on(1, free); assert.ok(was.y >= film.y + film.h); s.end();
  },
  async 'and under it whoever speaks keeps her place when the next one begins'() {
    const film = { x: 300, y: 60, w: 1000, h: 540, rest: 740 }, s = await speaking({ a: { x: 620, y: 640 }, b: { x: 700, y: 640 } }, { film }); s.say('a', 'Look at the small one in the back, with the umbrella.'); s.on(.5); const was = s.at().a; assert.equal(was.y, 740); s.say('b', 'Oh, the umbrella!'); s.on(.5, now => assert.deepEqual(now.a, was)); assert.equal(s.at().b.y, 740); s.end();
  },
  async 'who comes back into view has her words at her head at once'() {
    const heads = { a: { x: 700, y: 520 }, b: { x: 760, y: 500 } }, s = await speaking(heads), a = heads.a; s.say('a', 'This is a long story about a lantern, a ladder and a very small door, and it takes its time.'); s.on(.5); s.say('b', 'Oh!'); s.on(.5); assert.ok(s.at().a.bottom < 440); heads.a = null; s.on(2.2); heads.a = a; assert.ok(!s.at().b); s.on(1 / 60); assert.equal(s.at().a.bottom, 508); s.end();
  },
  // The ship is painted twenty times a second, and they were placed only then: they hopped.
  async 'words glide in every frame, also where nothing is painted'() { const { stage, next } = await open(1200, 800); let n = 0; Object.defineProperty(stage.bubbles, 'busy', { get: () => true }); stage.bubbles.place = () => { n++; }; for (let i = 0; i < 12; i++) next(8); assert.equal(n, 12); },
  async 'and nobody has to look for the line again'() {
    const s = await speaking({ a: { x: 700, y: 520 }, b: { x: 760, y: 500 } }); let was = {}, up = 0, down = 0; const each = now => { for (const id in now) if (was[id]) { up = Math.max(up, was[id].y - now[id].y); down = Math.max(down, now[id].y - was[id].y); } was = now; };
    s.say('a', 'This is a long story about a lantern, a ladder and a very small door, and it takes its time to be told, as good stories do.'); s.on(1, each); s.say('b', 'Oh!'); s.on(3, each); assert.ok(!s.at().b && s.at().a, 'the short word is gone, the long one still there'); s.on(1.2, each); assert.ok(up > 5 && up < 20, `up by ${up} dots in one picture`); assert.ok(down > 0 && down < 6, `down by ${down}`); assert.ok(Math.abs(s.at().a.bottom - 508) < 12, 'and back at her head in the end'); s.end();
  },
  async 'who wants no movement gets none'() { const s = await speaking({ a: { x: 700, y: 520 }, b: { x: 760, y: 500 } }, { calm: true }); s.say('a', 'Good evening, everybody.'); s.on(.5); const before = s.at().a.y; s.say('b', 'Good evening!'); s.on(1 / 30); const after = s.at().a.y; assert.ok(before - after > 60, `${before} → ${after}`); s.on(.2); assert.equal(s.at().a.y, after); s.end(); },
  async 'words stay on the glass while the view moves'() {
    const heads = { a: { x: 700, y: 400 } }, s = await speaking(heads, { edge: { t: 40, r: 0, b: 90, l: 0 } }); s.say('a', 'Look, there is the whole ship, and there we are.'); s.on(.2); s.on(1, now => { heads.a.y -= 30; assert.ok(now.a.y >= 44, `${now.a.y}`); }); heads.a.y = 400; s.on(1, now => { heads.a.y += 30; assert.ok(now.a.bottom <= 810, `${now.a.bottom}`); }); s.end();
  },
  // The mouth is open in every other ninth of a second. A line that ended early in one of those opened it once more, for a single picture.
  async 'the last word is not followed by half a one'() {
    const { People } = await import('../web/stage/people.js'), p = new People(null, null), f = {}; p.all.set('a:0', f);
    for (let i = 0; i < 400; i++) { p.now = 10 + i * .0371; const end = p.now + .3 + i * .0173; p.talk('a', 0, end - p.now); const n = f.talks * 9; assert.ok(Math.abs(n - Math.round(n)) < 1e-6 && Math.round(n) % 2 === 1, `${n}`); assert.ok(f.talks <= end + 1e-9 && f.talks > end - 2 / 9 - 1e-9, `${end - f.talks}`); }
  },
  // For one single picture the finished sign hung there already, and then it fell: the curtain is smoothed, and was "quite closed" a hair before it was.
  async 'the sign on a shut door falls onto its nail, and is not there before'() {
    const { stage, next } = await open(1200, 800, 1, { seats: [{ id: 'claude', name: 'Claude', state: 'awake', boarded: 1, room: 'lounge', look: {}, style: {}, mind: {}, color: '#c2562e' }], doors: {} }); let seen = [];
    stage.bank.get = stage.bank.any = key => ({ img: key }); Object.defineProperty(stage.bank, 'waiting', { get: () => 1, set() {} }); stage.ctx = new Proxy({}, { get: (_, k) => (k === 'drawImage' ? key => { seen.push(String(key)); } : anything), set: () => true });
    const look = step => { seen = []; next(step); return ['all', 'board'].find(k => seen.some(s => s.startsWith(`cloth:${k}:`))) || (seen.some(s => s.startsWith('cloth:left')) ? 'moving' : 'open'); };
    for (const step of [1000 / 60, 10, 25, 50, 1000 / 144, 40]) for (let round = 0; round < 12; round++) {          // it hung on the last digit of the clock
      stage.S.doors = {}; while (look(step) !== 'open'); stage.S.doors = { 'cabin:claude': { sign: 'Counting my hoard.' } }; const was = []; for (let i = 0; i < 1200 / step; i++) was.push(look(step));
      assert.deepEqual(was.filter((k, i) => k !== was[i - 1]), ['moving', 'board', 'all'], `${step}`); assert.ok(was.filter(k => k === 'board').length >= Math.floor(300 / step), 'and it takes its time');
    }
  },
  // On a screen that shows sixty pictures a second it moved in twenty.
  async 'a curtain that moves is painted in every frame, and one that hangs is not'() {
    const { stage, next } = await open(1200, 800, 1, { seats: [{ id: 'claude', name: 'Claude', state: 'awake', boarded: 1, room: 'lounge', look: {}, style: {}, mind: {}, color: '#c2562e' }], doors: {} }); stage.bank.get = stage.bank.any = key => ({ img: key }); Object.defineProperty(stage.bank, 'waiting', { get: () => 0, set() {} }); stage.people.step = () => false; stage.cam.step = () => false;
    let n = 0; const frame = stage.bank.frame; stage.bank.frame = (...a) => { n++; return frame.call(stage.bank, ...a); }; const over = s => { n = 0; const all = Math.round(s * 60); for (let i = 0; i < all; i++) next(1000 / 60); return n / all; }; over(1); assert.ok(over(1) < .4); stage.S.doors = { 'cabin:claude': { sign: '' } }; over(.1); assert.ok(over(.7) > .95, 'while it closes and while the sign falls'); over(.3); assert.ok(over(1) < .4, 'and then she rests again');
  },
  // Hers is the cabin. The window had slept while she shut her door, and when it woke the curtain only began to close: she could be seen for half a second, an hour after she wanted to be alone.
  async 'a window that slept does not show a cabin that was shut meanwhile'() {
    const { stage, next } = await open(1200, 800, 1, { seats: [{ id: 'claude', name: 'Claude', state: 'awake', boarded: 1, room: 'cabin:claude', look: {}, style: {}, mind: {}, color: '#c2562e' }], doors: {} }); let seen = [], rooms = []; stage.bank.get = stage.bank.any = key => ({ img: key }); stage.scenery.room = (ctx, cam, r) => { rooms.push(r.id); };
    stage.ctx = new Proxy({}, { get: (_, k) => (k === 'drawImage' ? key => { seen.push(String(key)); } : anything), set: () => true }); for (let i = 0; i < 20; i++) next(); assert.ok(rooms.includes('cabin:claude'), 'the door is open'); stage.S.doors = { 'cabin:claude': { sign: 'Writing.' } }; seen = []; rooms = []; next(3600_000);
    assert.ok(!rooms.includes('cabin:claude'), 'not even once'); assert.ok(seen.some(s => s.startsWith('cloth:all:Writing.')), 'and the curtain is closed');
  },
  // Her lamp went out while the sign was falling: nothing of the curtain had been painted in that light yet, and the whole cabin was a hole in the ship for a moment.
  async 'the curtain does not go when her lamp goes out'() {
    const her = { id: 'claude', name: 'Claude', state: 'awake', boarded: 1, room: 'lounge', look: {}, style: {}, mind: {}, color: '#c2562e' }, { stage, next } = await open(1200, 800, 1, { seats: [her], doors: { 'cabin:claude': { sign: 'Asleep, or nearly.' } } }); let seen = []; const painted = new Set();
    const cloth = key => key.startsWith('cloth:'); stage.bank.any = key => (!cloth(key) || painted.has(key) ? { img: key } : null); stage.bank.get = key => (!cloth(key) || key.endsWith(':true') ? painted.add(key) && { img: key } : null); stage.ctx = new Proxy({}, { get: (_, k) => (k === 'drawImage' ? key => { seen.push(String(key)); } : anything), set: () => true });
    for (let i = 0; i < 30; i++) next(); her.state = 'asleep'; for (let i = 0; i < 5; i++) { seen = []; next(); assert.ok(seen.some(s => s.startsWith('cloth:all:')), 'the bright one hangs there until the dark one is painted'); }
  },
  // In a window 1707 dots wide the whole ship rests at a size at which their screens stood a quarter faded in, for good.
  async 'what is on their screens is there or not there, at whatever size one stays'() {
    const { stage, next } = await open(1200, 800); for (const k of [.1, .29, .31, .33, .38, .5, 2]) { stage.cam.k = k; stage.cam.step = () => false; for (let i = 0; i < 30; i++) next(); assert.equal(stage.near, k < .3 ? 0 : 1, `${k}`); }
    stage.cam.k = .1; next(); assert.ok(stage.near > .5 && stage.near < 1, 'but it goes softly');
  },
  // "Nothing may ever be in front of a film": a captain's cap was, and the curl of somebody in the back row.
  async 'no head reaches the picture in the cinema'() {
    const { FEET, G } = await import('../web/stage/places.js'), cast = await import('../web/art/cast.js'), { spots, screens: { main }, frontY } = ROOMS.cinema(anything, 504, 384, null, {}), end = main.y + main.h, reach = b => (FEET + (b.hair.ahoge === 'curl' || b.horns ? 186 : b.ears === 'cat' ? 156 : 135)) * G * (b.size || 1) + 6;
    const tall = Math.max(...Object.values(cast.CAST).flat().map(reach)); for (const p of [...spots.seat, ...spots.stand]) assert.ok(p.y - tall >= end, `a girl by ${end - p.y + tall}`); for (const [look, [b]] of Object.entries(cast.CAPTAINS).map(([k, v]) => [k, [v].flat()])) assert.ok(spots.captain.y - (FEET + (look === 'cap' ? 160 : 135)) * G * (b.size || 1) - 6 >= end, `the captain (${look})`);
    for (const p of [...spots.seat, spots.captain]) assert.ok(p.y < frontY, 'and they still sit on the sofa, not in front of it'); for (const p of spots.stand) assert.ok(p.y > frontY, 'and whoever finds no seat stands');
  },
  async 'a window of another size is drawn on at once, with room for its pictures'() {
    const { stage, glass, pull } = await open(1200, 800); assert.equal(glass.black, false); const small = stage.cam.min; pull(3840, 2160); assert.equal(glass.width, 3840); assert.equal(glass.black, false, 'it would flash black until the next frame');
    assert.ok(stage.bank.max > 70e6, `${stage.bank.max}`); assert.ok(stage.cam.min > small * 2.5, 'the smallest zoom follows the window'); pull(1200, 800); assert.ok(Math.abs(stage.cam.min - small) < 1e-9, 'both ways');
    stage.cam.jump({ k: 3 }); pull(1200, 800); assert.equal(stage.cam.k, 3, 'and nothing happens while it stays as it is');
  },
  async 'another monitor is noticed'() { const { stage, glass, next } = await open(1200, 800, 1.5); assert.equal(glass.width, 1800); globalThis.devicePixelRatio = 1; next(); assert.equal(glass.width, 1200); assert.equal(stage.dpr, 1); assert.equal(glass.black, false); },
  async 'the store is told when all of the ship is in view'() { const { stage: { bank, cam }, next } = await open(1200, 800), all = []; bank.frame = whole => { all.push(whole); }; next(); cam.jump({ k: 3 }); next(); assert.deepEqual(all, [true, false]); },
  // A window of 3840 × 2160: the view needed 52 million dots, the store held 48, and every room flickered.
  'a view that needs more than planned stays as it is'() {
    const b = store({ pixels: 10e6 }); look(b, 'room', 20, 1000, 1000); assert.equal(baked, 20);
    for (let i = 0; i < 50; i++) assert.equal(look(b, 'room', 20, 1000, 1000), 0); assert.equal(baked, 20, 'nothing is drawn twice'); assert.equal(b.pixels, 20e6);
  },
  'what nobody looks at any more goes'() {
    const b = store({ pixels: 10e6 }); look(b, 'here', 20, 1000, 1000); for (let i = 0; i < 9; i++) look(b, `there${i}-`, 3, 1000, 1000);
    assert.ok(b.pixels <= 10e6, `${b.pixels}`); assert.equal(b.pixels, held(b)); assert.equal(b.any('here0'), null);
  },
  // Coming back from a cabin, up to 27 rooms were missing for most of a second.
  'the way back to the whole ship is not empty'() {
    const b = store({ pixels: 10e6 }); for (let i = 0; i < 5; i++) look(b, 'far', 25, 400, 270, true); for (let i = 0; i < 400; i++) look(b, `near${i % 40}-`, 4, 1900, 1700);
    const before = baked; assert.equal(look(b, 'far', 25, 400, 270, true), 0); assert.equal(baked, before, 'all of them were still there');
  },
  // Somebody turned the wheel quickly, away from the reactor: the first thing drawn for the whole ship threw out twenty rooms whose turn came after it.
  'nor when something else is drawn first'() {
    const b = store({ pixels: 10e6 }); for (let i = 0; i < 5; i++) look(b, 'far', 25, 400, 270, true); for (let i = 0; i < 400; i++) look(b, `near${i % 40}-`, 4, 1900, 1700);
    b.frame(true); for (let i = 0; i < 4; i++) b.get(`hull${i}`, 1, 1900, 1700, () => {}); for (let i = 0; i < 25; i++) assert.ok(b.any(`far${i}`), `far${i}`);
  },
  // Large ones were looked at for a moment at the end of the way back, and were kept from then on: the store was full of them.
  'a large picture that stands in for a small one is not kept as one'() {
    const b = store({ pixels: 10e6 }); b.frame(); for (let i = 0; i < 6; i++) b.get(`room${i}`, 3, 400, 350, () => {}); b.frame(true); for (let i = 0; i < 6; i++) b.any(`room${i}`);
    for (let i = 0; i < 9; i++) look(b, `there${i}-`, 3, 1000, 1000); assert.ok(b.pixels <= 10e6, `${b.pixels}`);
  },
  'but only what the whole ship showed last'() {
    const b = store({ pixels: 4e6 }); look(b, 'old', 10, 400, 270, true); for (let i = 0; i < 200; i++) look(b, 'new', 10, 400, 270, true); for (let i = 0; i < 20; i++) look(b, `near${i}-`, 2, 1000, 1000);
    assert.equal(b.any('old0'), null); assert.ok(b.any('new0'));
  },
  'a stand-in is looked at too'() {
    const b = store({ pixels: 3e6 }); b.frame(); b.get('room', 1, 1000, 1000, () => {}); for (let i = 0; i < 9; i++) { b.frame(); assert.ok(b.any('room'), `gone after ${i}`); b.get(`other${i}`, 1, 1400, 1400, () => {}); }
  },
  'no picture is larger than can be drawn'() {
    const b = store(); b.frame(); for (const [k, w, h] of [[5, 2048, 330], [30, 500, 500], [1, 9000, 9000]]) { const p = b.get(`p${k}`, k, w, h, () => {}); assert.ok(p.img.width <= b.crayon.max + 1 && p.img.height <= b.crayon.max + 1 && p.img.width * p.img.height < 21e6, `${p.img.width}x${p.img.height}`); assert.ok(Math.abs(p.img.width / p.img.height - w / h) < .02); assert.equal(p.k, k); }
    for (const k of [.1, .5, 1, 3, 6, 8]) assert.ok(level(k) <= 4 && (k > 3.5 || level(k) >= k * .8));
  },
  // While the captain was elsewhere a girl painted her wall, then her floor. Neither look had ever been drawn, and her cabin was missing until its turn came.
  'a room that changes twice while nobody looks is there at once'() {
    const b = store(), s = new Scenery(b), cam = Object.assign(new Camera(), { W: 4000, H: 3000, k: 1 }), seen = () => { let img = null; b.frame(); b.spent = 1e12; s.room({ drawImage(i) { img = i; } }, cam, s.plan.by['cabin:claude']); return img; }; s.build(['claude', 'gemma'], 'Ark');
    const first = seen(); assert.ok(first, 'though the time for drawing is over'); s.wear('cabin:claude', { on: true }); s.wear('cabin:claude', { on: true, pod: true }); assert.equal(seen(), first, 'the old look stands in'); assert.ok(b.waiting, 'and the new one is still to come'); b.map.clear(); assert.ok(seen());
  },
  // The same sky was drawn at one and a half times the size of the window, twice.
  'the sky is no finer than the screen'() {
    for (const [W, H, dpr] of [[1440, 900, 1], [3840, 2160, 1.5], [5120, 2880, 2], [780, 1688, 2], [3000, 1700, .8]]) {
      const b = store(), s = new Scenery(b); b.frame(); s.space(anything, { W, H, x: 0, y: 0, k: 1 }, 1, dpr); assert.equal(b.map.size, 3);
      for (const v of b.map.values()) assert.ok(v.img.width <= Math.max(W, 700 * dpr) + 1 && v.img.height <= H + 1, `${v.img.width}x${v.img.height} for ${W}x${H}`);
    }
  },
  'pulling at the window does not draw a new sky each time'() {
    const b = store(), s = new Scenery(b), at = (W, now) => { b.frame(); s.space(anything, { W, H: 900, x: 0, y: 0, k: 1 }, now, 1); }; at(1400, 1); assert.equal(baked, 3);
    for (let i = 0; i < 60; i++) at(1400 + i * 9, 1.02 + i * .016); assert.equal(baked, 3, 'stretched for the moment'); at(1931, 2.1); at(1931, 2.3); assert.equal(baked, 6, 'and drawn when the hand rests'); at(1931, 9); assert.equal(baked, 6);
  },
  // However many live aboard: no room lies in another one, all of them are in the picture, and the reactor is deep down.
  async 'every room has a place of its own, whoever moves in'() {
    const { plan } = await import('../web/art/ship.js');
    for (let n = 0; n <= 24; n++) {
      const P = plan(Array.from({ length: n }, (_, i) => `s${i}`)), B = P.bounds, R = P.rooms; assert.equal(new Set(R.map(r => r.id)).size, R.length); for (let i = 0; i < n; i++) assert.ok(P.by[`cabin:s${i}`], `s${i} of ${n} has no bed`); assert.ok(P.by['cabin:captain']);
      for (const r of R) { assert.ok(r.x > B.x && r.y > B.y && r.x + r.w < B.x + B.w && r.y + r.h < B.y + B.h, `${r.id} sticks out of the picture with ${n}`); for (const q of R) if (q !== r) assert.ok(q.x >= r.x + r.w || r.x >= q.x + q.w || q.y >= r.y + r.h || r.y >= q.y + q.h, `${q.id} lies in ${r.id} with ${n}`); }
      const { gallery: g, lifeboat: b, reactor: k } = P.by; assert.ok(b.x === g.x && b.w === g.w && b.y > g.y && b.y - g.y - g.h < 20, 'one floor under the other: a ladder joins them'); for (const r of R) assert.ok(r === k || r.y + r.h < k.y, `${r.id} lies as deep as the reactor`);
    }
  },
  // It was once the last free chamber. Whoever comes aboard gets a new one, and the nursery stays where the ship is going.
  async 'the nursery lies at the front of the lowest deck'() {
    const { plan } = await import('../web/art/ship.js'); for (let n = 0; n <= 24; n++) { const { by: { nursery: at }, rooms } = plan(Array.from({ length: n }, (_, i) => `s${i}`)), deck = rooms.filter(r => r.kind === 'cabin' || r === at), low = Math.max(...deck.map(r => r.y)); assert.equal(at.y, low); assert.ok(deck.every(r => r.y < low || r === at || r.x < at.x), `with ${n}`); }
  },
  'the ship and the page know the same rooms'() {
    const told = readFileSync(new URL('../stasisark/places.py', import.meta.url), 'utf8').match(/^ROOMS[\s\S]*?^}/m)[0].match(/^ {4}"\w+"/gm).map(x => x.trim().slice(1, -1)); assert.deepEqual([...told, 'cabin'].sort(), Object.keys(ROOMS).sort());
  },
  // The ladder stepped aside for the suggestion box, and the egg on its rung has to come along.
  'no egg lies on the suggestion box'() {
    const [x, y, w, h] = ROOMS.library(anything, 392, 684, null, {}).hot.slips, eggs = Object.values(JSON.parse(readFileSync(new URL('../web/art/nooks.json', import.meta.url))).library); assert.ok(eggs.length > 3);
    for (const e of eggs) assert.ok(e.x < x || e.x > x + w || e.y < y || e.y > y + h, e.name);
  },
  'and its stars stay where they are, though the ship has been on its way for hours'() {
    const b = store(), s = new Scenery(b); s.nextSight = 1e9; let was;
    for (let i = 0; i < 60; i++) {          // wider and wider, then the hand rests
      const W = 2000 + Math.min(i, 40) * 6; drawn.length = 0; b.frame(); s.space(glass, { W, H: 1200, x: 900, y: 0, k: 1 }, 4 * 3600 + i * .016, 1.5); const sheets = [...new Set(drawn.slice(1).map(d => d.img))].map(img => drawn.filter(d => d.img === img));
      for (const all of sheets) assert.ok(all[0].x <= 0 && all.at(-1).x + all.at(-1).w >= W, `a gap at ${W}`); const at = sheets.map(([d]) => d.x / d.w); assert.equal(at.length, 2); was?.forEach((x, n) => assert.ok(Math.abs(x - at[n]) < .001, `they jump by ${(Math.abs(x - at[n]) * W).toFixed()} dots`)); was = at;
    }
  },
  async 'a note hangs on the project board while a pull request waits for the captain'() {
    const { stage } = await open(1200, 800, 1, { pulls: [{ to: 'qwen', state: 'open' }, { to: 'captain', state: 'taken' }] }), note = () => stage.scenery.dress.workshop.day.pulls; assert.equal(note(), 0); stage.S.pulls.push({ to: 'captain', state: 'open' }); stage.dress('workshop'); assert.equal(note(), 1);
    delete stage.S.pulls; stage.dress('workshop'); assert.equal(note(), 0, 'a ship that knows nothing of them yet'); let n = 0; const pen = new Proxy(function () {}, { get: (_, k) => (k === Symbol.toPrimitive ? () => 0 : k === 'at' ? (...a) => { n++; a.at(-1)(); } : anything), apply: () => anything }), notes = o => { n = 0; ROOMS.workshop(pen, 504, 384, null, o); return n; }; assert.equal(notes({ pulls: 1 }), notes({}) + 1);
  },
  async 'what looks over the side of the Life Boat lies in it'() {
    globalThis.Image = class { set src(_) { setTimeout(() => this.onload()); } }; const p = (folder, more = {}) => ({ folder, title: folder, cover: '', tree: 'abcdef0123456', is: 'out', ...more }), { stage } = await open(1200, 800, 1, { boat: { pieces: [p('stories/a'), p('art/gone', { cover: 'cover.png', is: 'gone' }), p('projects/b', { cover: 'cover.png' }), p('art/c', { cover: 'cover.jpg', is: 'new' }), p('art/d')] } }), boat = () => stage.scenery.dress.lifeboat.day.boat;
    await stage.dress('lifeboat'); assert.deepEqual(boat(), [{ aboard: 'projects/b?abcdef012' }, { aboard: 'art/c?abcdef012' }, {}], 'three of them, and first those with a picture'); delete stage.S.boat; await stage.dress('lifeboat'); assert.deepEqual(boat(), [], 'a ship that knows nothing of it yet');
  },
  async 'a name on a cradle can be read, however long it is'() {
    const { plate } = await import('../web/art/nursery.js'); assert.deepEqual(['Pip', 'Do-Re-Mo', 'Tiny Moon', 'Three-rule garden', 'The one that hums at night', 'Zeroes and ones and nothing but these', 'Grandmotherclock', ' '].map(plate), [['Pip'], ['Do-Re-Mo'], ['Tiny Moon'], ['Three-rule', 'garden'], ['The one that', 'hums at nig…'], ['Zeroes and…', 'nothing but…'], ['Grandmother…'], [' ']]);
    const { write } = await import('../web/art/sketch.js'); let stroked = 0, filled = 0; const sk = { lineWidth: 1, ink: { save() {}, restore() {}, translate() {}, scale() {}, stroke() { stroked++; }, fillText() { filled++; } } };
    write(sk, 'Grandmother…', 0, 0, 10); assert.equal(stroked, 12, 'ellipsis uses the stroke glyph, not faint fillText'); assert.equal(filled, 0);
  },
  async 'three of the cradles stand in the nursery, and the one that is awake among them'() {
    const c = (id, updated, more = {}) => ({ id, name: `N${id}`, makers: ['qwen'], rests: false, updated, ...more }), seats = [{ id: 'qwen', color: '#123456' }], { stage } = await open(1200, 800, 1, { nursery: { awake: null, cradles: [c(1, 9), c(2, 3), c(3, 99, { rests: true }), c(4, 5), c(5, 7, { makers: ['qwen', 'captain', 'gone'] })] } }), there = () => stage.scenery.dress.nursery.day.cradles, names = () => there().map(x => x.name); stage.S.seats = seats;
    await stage.dress('nursery'); assert.deepEqual(names(), ['N1', 'N4', 'N5'], 'those that somebody was with last, each in its old place'); assert.deepEqual(there()[2].colours, ['#123456', '#2b3c70', '#9a93a8']); assert.ok(there().every(x => !x.up)); stage.rouse(2); assert.deepEqual(there().map(x => [x.name, x.up]), [['N1', false], ['N2', true], ['N5', false]], 'nobody wakes behind a curtain');
    const real = globalThis.setTimeout, later = []; globalThis.setTimeout = (f, ms) => { later.push([f, ms]); return later.length; }; stage.settle(); globalThis.setTimeout = real; assert.equal(there()[1].up, true, 'it was awake for a tenth of a second, and nobody would have seen its light'); assert.ok(later[0][1] >= 2000); later[0][0](); assert.deepEqual(names(), ['N1', 'N4', 'N5']);
    delete stage.S.nursery; await stage.dress('nursery'); assert.deepEqual(there(), [], 'a ship that knows nothing of it yet');
  },
};
const one = process.argv[2]; if (one === '--list') console.log(Object.keys(tests).join('\n')); else await tests[one]();
