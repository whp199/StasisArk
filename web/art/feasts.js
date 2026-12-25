// What the ship wears on a feast. The ship's calendar (stasisark/holidays.py) says which
// looks are on; each look is one file in feasts/ with a function per room:
//
//   lounge(s, w, h, o) draws over the finished room, in the room's own units, before the people
//   come in. f = h - FLOOR is where the floor begins. It may return
//     { lamps: [[x, y, '#ffd65c'], …],    small coloured lights that twinkle
//       flames: [[x, y, r, 'r,g,b'], …],  candle light, r units wide
//       hot: { name: [x, y, w, h] },      something that can be clicked
//       taken: [[x0, x1], …] }            stretches of floor where nobody should stand now
//   hull(s, P, o) draws on the outside of the ship, in ship units; P is the floor plan.
//
// `o` is what the calendar knows about the day (Feasts.dress in stasisark/feasts.py), as far
// as this room needs it, plus the usual night and seed.

import { box } from './sketch.js';
import { drawMade, known } from './made.js';

// They are fetched one by one on purpose: a file with a slip in it costs that one look, never the
// window through which one sees the ship.
const NAMES = ['christmas', 'newyear', 'kings', 'nicholas', 'lucy', 'martin', 'lunar', 'moon', 'hearts', 'carnival', 'shamrock', 'easter', 'fool', 'blossom', 'stars', 'midsummer', 'fireworks', 'meteors', 'pirate', 'ark', 'halloween', 'harvest', 'birthday'];
const fetched = await Promise.all(NAMES.map(async n => { try { return [n, (await import(`./feasts/${n}.js`))[n]]; } catch (e) { console.error(`the look "${n}" stays in its box:`, e); return [n, null]; } }));
export const LOOKS = Object.fromEntries(fetched.filter(([, look]) => look));

// A slip in a decoration costs that decoration, never the room it hangs in.
function tried(s, draw) { s.save(); try { return draw(); } catch (e) { console.error('a feast slipped:', e); } finally { s.restore(); } }
// Several feasts can meet. The most important look comes first in the list and is drawn last.
const worn = o => [...(o?.looks || [])].reverse().map(k => LOOKS[k]).filter(Boolean);
export function trim(s, kind, w, h, o, out = {}) {
  for (const look of worn(o)) {
    if (!look[kind]) continue; const more = tried(s, () => look[kind](s, w, h, o)) || {};
    for (const k of ['lamps', 'flames']) if (more[k]) out[k] = [...(out[k] || []), ...more[k]];
    if (more.hot) out.hot = { ...out.hot, ...more.hot };
    if (more.taken) out.taken = [...(out.taken || []), ...more.taken];
  }
  return clear(out);
}
// Nobody stands where something of the feast stands. The garden calls this again, because its look is drawn before its places are known.
export function clear(out) {
  if (!out.taken || !out.spots?.stand) return out; const free = out.spots.stand.filter(p => !out.taken.some(([a, b]) => p.x > a && p.x < b));
  if (free.length) out.spots = { ...out.spots, stand: free }; return out;
}
export const trimHull = (s, P, o) => worn(o).flatMap(look => (look.hull && tried(s, () => look.hull(s, P, o))?.lamps) || []);

// Only what this room's drawing depends on, so that a new bauble does not repaint the whole ship.
const COMMON = ['name', 'year', 'animal', 'colours'], NEEDS = { lounge: ['date', 'tree', 'cards', 'box', 'pumpkins', 'words', 'thanks', 'basket'], galley: ['wraps', 'cake', 'blown'], garden: ['pumpkins', 'lantern'] }, ALWAYS = { garden: ['season', 'snow'], galley: ['date'] };
export function forRoom(feast, kind) {
  if (!feast) return {}; const looks = (feast.looks || []).filter(k => LOOKS[k]?.[kind]), out = looks.length ? { looks } : {}, has = k => feast[k] !== undefined && feast[k] !== null;
  for (const k of [...(looks.length ? [...COMMON, ...(NEEDS[kind] || [])] : []), ...(ALWAYS[kind] || [])]) if (has(k)) out[k] = feast[k]; if (feast.magi === kind && looks.length) out.magi = true; return out;
}

// An egg where somebody hid it, or as much of it as peeps out.
export function egg(s, e) {
  const m = known(e.made); if (!m) return; const draw = () => s.at(e.x, e.y, e.k || .42, (e.a || 0) * 6.283, 1, () => { s.lineWidth *= 1.7; drawMade(s, m, 'egg'); s.lineWidth /= 1.7; });
  if (e.shows) s.clip(box(...e.shows, 0), draw); else draw();
}
