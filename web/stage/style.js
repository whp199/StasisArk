// A cabin's style comes from a girl by way of the server. Draw only what can be drawn.
import { PATTERNS } from '../art/cabin.js';

const HEX = /^#[0-9a-f]{6}$/i, ok = v => typeof v === 'string' || Number.isInteger(v?.made) || Number.isInteger(v?.work);
export function roomStyle(R, d) {
  if (!R) return d; const hue = k => (HEX.test(R[k]) ? R[k] : d[k]);
  return { wall: hue('wall'), floor: hue('floor'), blanket: hue('blanket'), pattern: PATTERNS.includes(R.pattern) ? R.pattern : 'plain', motif: Number.isInteger(R.motif?.made) ? R.motif : null, bunk: d.bunk,
    treasures: Object.fromEntries(Object.entries(R.treasures || {}).filter(([, v]) => ok(v))), free: (Array.isArray(R.free) ? R.free : []).filter(f => ok(f?.what) && [f.x, f.y].every(Number.isFinite)).slice(0, 24) };
}
