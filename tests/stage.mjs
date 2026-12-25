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
  await stage.open({ seats: [], ship: 'Ark', captain: { name: 'Captain', room: 'lounge', look: 'cap' }, rooms: {}, works: [], table: [], radio: {}, reactor: {}, ...more }); const next = () => frame(t += 40); next();
  return { stage, glass, next, pull(w, h) { root.clientWidth = w; root.clientHeight = h; sized(); } };
}

const tests = {
  async 'a window of another size is drawn on at once, with room for its pictures'() {
    const { stage, glass, pull } = await open(1200, 800); assert.equal(glass.black, false); const small = stage.cam.min; pull(3840, 2160); assert.equal(glass.width, 3840); assert.equal(glass.black, false, 'it would flash black until the next frame');
    assert.ok(stage.bank.max > 70e6, `${stage.bank.max}`); assert.ok(stage.cam.min > small * 2.5, 'the smallest zoom follows the window'); pull(1200, 800); assert.ok(Math.abs(stage.cam.min - small) < 1e-9, 'both ways');
    stage.cam.jump({ k: 3 }); pull(1200, 800); assert.equal(stage.cam.k, 3, 'and nothing happens while it stays as it is');
  },
  async 'another monitor is noticed'() { const { stage, glass, next } = await open(1200, 800, 1.5); assert.equal(glass.width, 1800); globalThis.devicePixelRatio = 1; next(); assert.equal(glass.width, 1200); assert.equal(stage.dpr, 1); assert.equal(glass.black, false); },
  async 'the store is told when all of the ship is in view'() { const { stage: { bank, cam }, next } = await open(1200, 800), all = []; bank.frame = whole => { all.push(whole); }; next(); cam.jump({ k: 3 }); next(); assert.deepEqual(all, [true, false]); },
  // 24 December 2026, a window of 3840 × 2160: the view needed 52 million dots, the store held 48, and every room flickered.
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
};
const one = process.argv[2]; if (one === '--list') console.log(Object.keys(tests).join('\n')); else await tests[one]();
