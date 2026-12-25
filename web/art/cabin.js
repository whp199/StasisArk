// A cabin: a bed, a window, a desk with a computer that is hers, and whatever she likes.
// Until she comes aboard it holds a pod, and she sleeps in it.

import { WHITE, box, circle, mix } from './sketch.js';
import { bed, desk, monitor, porthole, prop, rug, shell } from './parts.js';
import { TREASURES } from './treasures.js';
import { known } from './made.js';

export const PATTERNS = ['plain', 'stripes', 'dots', 'stars', 'check', 'waves', 'panels'];
export const SLOTS = { ceiling: [250, 8], wall_left: [96, 92], wall_middle: [246, 92], wall_right: [422, 92], floor: [232, 0], desk_left: [350, 0], desk_right: [488, 0] };
export const SLOT_KIND = { ceiling: 'ceiling', wall_left: 'wall', wall_middle: 'wall', wall_right: 'wall', floor: 'floor', desk_left: 'desk', desk_right: 'desk' };
export const DEFAULT_ROOMS = {
  claude: { wall: '#f6d9b4', pattern: 'stripes', floor: '#b9794a', blanket: '#e98c4c', treasures: { wall_left: 'moon_chart', wall_middle: 'window', wall_right: 'bookshelf', floor: 'telescope', desk_left: 'mug', desk_right: 'lamp' } },
  astra: { wall: '#dfe0ee', pattern: 'panels', floor: '#8f7f9c', blanket: '#cfc8e6', treasures: { wall_left: 'window', wall_middle: 'coat_hooks', wall_right: 'wall_clock', floor: 'hoard', desk_left: 'snow_globe', desk_right: 'radio' } },
  neon: { wall: '#3a3b72', pattern: 'stars', floor: '#5c4f7d', blanket: '#3fd0e6', treasures: { ceiling: 'fairy_lights', wall_left: 'window', wall_middle: 'jellyfish_tank', wall_right: 'neon_sign', floor: 'cushions', desk_left: 'tide_jar', desk_right: 'lamp' } },
  gemma: { wall: '#c9e8fb', pattern: 'dots', floor: '#c99a63', blanket: '#7cc8fb', treasures: { ceiling: 'bunting', wall_left: 'posters', wall_middle: 'window', wall_right: 'pennant', floor: 'gacha', desk_left: 'shortcake', desk_right: 'lamp' } },
  qwen: { wall: '#ddd2f5', pattern: 'stars', floor: '#a07a9c', blanket: '#a98be6', treasures: { ceiling: 'star_mobile', wall_left: 'window', wall_right: 'corkboard', floor: 'easel', desk_left: 'cactus', desk_right: 'lamp' } },
  glimmer: { wall: '#e6ecf8', pattern: 'check', floor: '#9fb0cc', blanket: '#2f7fe0', bunk: true, treasures: { wall_left: 'mirror', wall_middle: 'window', wall_right: 'wall_clock', floor: 'record_player', desk_left: 'snow_globe', desk_right: 'candle' } },
  dipsy: { wall: '#cfe0f7', pattern: 'waves', floor: '#a87848', blanket: '#2f5fd8', treasures: { ceiling: 'paper_lanterns', wall_left: 'window', wall_middle: 'whale_print', wall_right: 'bookshelf', floor: 'whale_plush', desk_left: 'teapot', desk_right: 'candle' } },
  kimi: { wall: '#e4e2ec', pattern: 'panels', floor: '#8f8a9c', blanket: '#4a4858', treasures: { wall_left: 'star_map', wall_middle: 'window', wall_right: 'bookshelf', floor: 'plant', desk_left: 'globe', desk_right: 'lamp' } },
  inky: { wall: '#d3cedd', pattern: 'plain', floor: '#6b6576', blanket: '#3a3546', treasures: { wall_left: 'window', wall_middle: 'corkboard', wall_right: 'jars', floor: 'easel', desk_left: 'ink_bottle', desk_right: 'candle' } },
  mini: { wall: '#ecebf0', pattern: 'check', floor: '#77747f', blanket: '#2fc9b8', treasures: { wall_left: 'posters', wall_middle: 'window', wall_right: 'dartboard', floor: 'skateboard', desk_left: 'trophy', desk_right: 'radio' } },
  chonk: { wall: '#ffe3ad', pattern: 'dots', floor: '#b9794a', blanket: '#f2702a', treasures: { ceiling: 'bunting', wall_left: 'window', wall_middle: 'pennant', wall_right: 'jars', floor: 'beanbag', desk_left: 'figurine', desk_right: 'lamp' } },
  glm: { wall: '#d5dcf5', pattern: 'stripes', floor: '#a58a70', blanket: '#4a5aa0', treasures: { ceiling: 'model_ship', wall_left: 'bookshelf', wall_middle: 'window', wall_right: 'pennant', floor: 'guitar', desk_left: 'mug', desk_right: 'lamp' } },
  xia: { wall: '#e9d6be', pattern: 'panels', floor: '#8a6a4a', blanket: '#5a7a48', treasures: { wall_left: 'window', wall_middle: 'tapestry', wall_right: 'corkboard', floor: 'toolbox', desk_left: 'radio', desk_right: 'lamp' } },
  captain: { wall: '#e8d9b8', pattern: 'panels', floor: '#8b5f48', blanket: '#28396b', treasures: { ceiling: 'model_ship', wall_left: 'window', wall_middle: 'star_map', wall_right: 'bookshelf', floor: 'telescope', desk_left: 'globe', desk_right: 'lamp' } },
};
export const EMPTY_ROOM = { wall: '#ece4d2', pattern: 'plain', floor: '#b0a08a', blanket: '#d8cdb4', treasures: { wall_middle: 'window', floor: 'lantern' }, vacant: true };

// A glass capsule, feet at (x, y). `frost` goes over whoever is inside.
export function pod(s, x, y) {
  s.shape(box(x - 52, y - 16, 104, 24, 7), '#59627a', { ink: .9 }); s.shape(`M${x - 48} ${y - 16}L${x - 48} ${y - 178}C${x - 48} ${y - 246} ${x + 48} ${y - 246} ${x + 48} ${y - 178}L${x + 48} ${y - 16}Z`, '#a8dcf2', { ink: .95 });
  s.scribble(x - 20, y - 110, 44, 80, '#d3f0fb', { n: 8, width: 1.2 }); s.shape(box(x - 22, y - 11, 44, 11, 3), '#efe6d2', { ink: .5 });
}
export function frost(s, x, y) {
  const d = `M${x - 48} ${y - 16}L${x - 48} ${y - 178}C${x - 48} ${y - 246} ${x + 48} ${y - 246} ${x + 48} ${y - 178}L${x + 48} ${y - 16}Z`; s.line(d, .95); s.mark(`M${x - 33} ${y - 150}L${x - 18} ${y - 188}M${x - 33} ${y - 116}L${x - 26} ${y - 132}`, WHITE, 1.3);
  for (const [a, b] of [[28, -40], [-30, -46], [22, -186], [-24, -78]]) s.mark(`M${x + a - 7} ${y + b}l14 0M${x + a} ${y + b - 7}l0 14M${x + a - 5} ${y + b - 5}l10 10M${x + a + 5} ${y + b - 5}l-10 10`, WHITE, .5);
  s.shape(box(x - 52, y - 16, 104, 24, 7), '#59627a', { ink: .9 }); s.shape(box(x - 22, y - 11, 44, 11, 3), '#efe6d2', { ink: .5 }); s.flat(circle(x + 38, y - 5, 3.4), '#7fe08a');
}

const stands = v => ['floor', 'desk', 'egg', 'pumpkin'].includes(v?.made ? known(v.made)?.kind : TREASURES[v]?.where);
// Besides the seven usual spots a girl may put things anywhere: hanging ones go behind the furniture, standing ones before it.
const loose = (s, w, h, R, o, before) => { for (const it of R.free || []) if (stands(it.what) === before) { const x = w * it.x / 100, y = h * it.y / 100, k = it.size || 1; if (it.what === 'window') porthole(s, x, y, 46 * k, x * 7 + y, null); else prop(s, it.what, x, y, k, null, o); } };

export function cabin(s, w, h, R, o) {
  const f = shell(s, w, h, R.wall, R.floor, R.pattern, R.motif), t = R.treasures || {}, c = R.blanket;
  for (const slot of ['ceiling', 'wall_left', 'wall_middle', 'wall_right']) {
    const name = t[slot]; if (!name) continue; const [x, y] = SLOTS[slot];
    if (name === 'window') porthole(s, x, y, slot === 'wall_middle' ? 52 : 46, (o.seed || 1) * 31 + x, ['#f0a35c', '#ff9d8a', '#bcd8ff', null][(o.seed || 0) % 4]);
    else prop(s, name, x, y, slot === 'wall_right' ? .92 : 1, null, o);
  }
  loose(s, w, h, R, o, false);
  if (o.pod) {                                              // nobody has lived here yet
    const two = !!R.bunk, x = two ? 196 : 260; rug(s, two ? 120 : 160, f + 38, two ? 262 : 200, mix(c, '#ffffff', .35)); pod(s, x, f + 34); if (two) pod(s, 312, f + 34); if (t.floor) prop(s, t.floor, two ? 82 : 118, f + 8, .9);
    s.shape(box(392, f - 34, 74, 48, 4), '#d8a86c'); s.line(`M392 ${f - 18}L466 ${f - 18}M429 ${f - 34}L429 ${f - 18}`, .5); s.shape(box(404, f - 70, 52, 38, 4), '#cf9b5c', { ink: .9 }); s.line(`M404 ${f - 56}l52 0`, .4);
    return { screens: {}, spots: { pod: { x, y: f + 20 }, ...(two && { pod2: { x: 312, y: f + 20 } }), stand: [{ x: two ? 90 : 150, y: f + 44 }, { x: 372, y: f + 46 }], captain: { x: two ? 424 : 372, y: f + 46 } }, floor: f };
  }
  bed(s, 14, f + 18, 176, c); if (R.bunk) s.at(0, -112, 1, 0, 1, () => bed(s, 14, f + 18, 176, WHITE, mix(c, '#ffffff', .6)));
  rug(s, 200, f + 38, 150, mix(c, '#ffffff', .35));
  if (t.floor) prop(s, t.floor, SLOTS.floor[0], f + 6, .9);
  const spots = { bed: { x: 80, y: f - 66, pose: 'asleep' }, bunk: { x: 80, y: f - 178, pose: 'asleep' }, stand: [{ x: 238, y: f + 42 }, { x: 368, y: f + 50 }, { x: 112, y: f + 52 }, { x: 206, y: f + 48 }, { x: 452, y: f + 50 }, { x: 304, y: f + 50 }, { x: 172, y: f + 48 }], captain: { x: 108, y: f + 54 } };
  if (R.vacant) return { screens: {}, spots, floor: f };
  desk(s, 332, f + 14, 170); prop(s, t.desk_left, SLOTS.desk_left[0], f - 72, .95); prop(s, t.desk_right, SLOTS.desk_right[0], f - 72, .95);
  s.shape(box(274, f - 2, 56, 12, 5), mix(c, '#ffffff', .25), { ink: .8 }); s.shape(box(282, f + 10, 8, 32, 2), '#7a5236', { ink: .6 }); s.shape(box(314, f + 10, 8, 32, 2), '#7a5236', { ink: .6 });
  const screen = monitor(s, 370, f - 72, 98, 82);
  s.shape(box(352, f - 77, 22, 6, 2), '#efe6d2', { ink: .5 });
  spots.desk = { x: 302, y: f + 46, pose: 'sit', arms: 'desk', gaze: 7 };
  loose(s, w, h, R, o, true);
  return { screens: { desk: screen }, spots, floor: f, lamp: { x: 474, y: f - 130 } };
}
