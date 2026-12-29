// Who sits where, and what that looks like. The page and the darkroom (mirror.js)
// both ask here, so a girl who looks round sees the room the way the captain does.

import { CAPTAINS, CAST } from '../art/cast.js';

export const G = .56, FEET = 246;                           // world units per girl unit; how far her feet are below the middle of her head
const HALLS = new Set(['gallery', 'lifeboat', 'nursery']);
export const roomy = kind => (HALLS.has(kind) ? .78 : 1);      // a hall for looking at things together: people are smaller in it, the pictures are not
// One look for each body she has. The Glimmer Twins have two. The captain's costume is kept with the things that were made for the captain.
// A costume (art/costumes.js) waits at the door of the chapel, and a captain takes the cap off in there.
export function looksOf(p) {
  const off = p.room === 'chapel';
  if (p.id === 'captain') { const { costume, over, ...made } = p.made || {}; return [{ ...(CAPTAINS[p.look] || CAPTAINS.cap), ...(off && { head: [] }), made: off && made.hat ? { ...made, hat: undefined } : made, ...(costume && !off && { costume, over }) }]; }
  const own = Array.isArray(p.look) && p.look.length ? p.look : CAST[p.id] || CAST.claude;
  return off && own.some(l => l.costume) ? own.map(({ costume, ...l }) => l) : own;
}

const SOFA = new Set(['lounge', 'cinema', 'galley', 'chapel']);       // where people sit down by themselves
const FRONT = [.36, .62, .11, .84, .49, .24, .73];
const hash = t => { let h = 7; for (const c of t) h = (h * 31 + c.charCodeAt(0)) % 9973; return h; };

export class Places {
  constructor() { this.by = {}; }                           // room → { spot name: figure }
  room(id) { return this.by[id] ||= {}; }
  leave(key, except) { for (const [id, r] of Object.entries(this.by)) if (id !== except) for (const [s, k] of Object.entries(r)) if (k === key) delete r[s]; }
  // Which spot of this room a body takes. She keeps it for as long as it suits what she does, and nobody stands in front of somebody while there is room beside her.
  take(room, spots, key, p, body = 0) {
    this.leave(key, room.id); const r = this.room(room.id), kind = room.kind, list = [], twin = body ? `${p.id}:0` : null;
    const place = s => { const [what, i] = s.split(':'); return i === undefined ? spots[what] : spots[what]?.[i]; }, others = Object.entries(r).filter(([, k]) => k !== key && k !== twin).map(([s]) => place(s)).filter(Boolean);
    const bed = s => others.some(b => b.pose === 'asleep' && Math.abs(place(s).x - b.x - 40) < 110);          // nobody stands before somebody who sleeps
    const beside = s => { const a = place(s); return !bed(s) && !others.some(b => Math.abs(a.x - b.x) < 84 && Math.abs(a.y - b.y) < 60); };
    if (p.id === 'captain') {
      let pick = Object.keys(r).find(s => r[s] === key && place(s) && !bed(s)); if (!pick) pick = spots.captain.pose || beside('captain') ? 'captain' : (spots.stand || []).map((_, i) => `stand:${i}`).find(s => !r[s] && beside(s)) || 'captain';
      for (const s of Object.keys(r)) if (r[s] === key) delete r[s]; r[pick] = key; return place(pick);
    }
    const own = room.id === `cabin:${p.id}`, up = p.state === 'awake' || p.state === 'resting', at = p.doing?.kind;
    if (own && spots.pod) list.push(body && spots.pod2 ? 'pod2' : 'pod');
    else if (own && !up) list.push(body ? 'bunk' : 'bed');
    else if (own && !body && spots.desk && at !== 'idle' && at !== 'resting') list.push('desk');
    else if (own && at === 'resting' && spots.bench) list.push('bench');
    const n = { seat: spots.seat?.length || 0, stand: spots.stand?.length || 0 }, order = SOFA.has(kind) || at === 'resting' ? ['seat', 'stand'] : ['stand', 'seat'];
    for (const what of order) for (let i = 0; i < n[what]; i++) list.push(`${what}:${['cabin', 'garden', 'radio', 'nursery'].includes(kind) || what === 'seat' ? i : (i + hash(p.id)) % n[what]}`);
    const had = Object.keys(r).find(s => r[s] === key), free = s => !r[s] || r[s] === key || !['bed', 'desk', 'pod'].includes(s) && r[s] === key;
    const wall = s => { const a = place(s); return !a.pose && (a.x < 80 || a.x > room.w - 80); }, stand = s => s.startsWith('stand');
    let pick = list.find(s => free(s) && (!stand(s) || beside(s) && !wall(s))) || list.find(s => free(s) && (!stand(s) || beside(s))) || list.find(free);
    const near = twin && pick && stand(pick) && Object.keys(r).find(s => r[s] === twin && place(s));       // the Twins stay close together
    if (near) { const far = s => Math.abs(place(s).x - place(near).x), by = list.filter(s => stand(s) && free(s) && far(s) >= 50).sort((a, b) => beside(b) - beside(a) || far(a) - far(b)); pick = by[0] || pick; }
    if (had && list.includes(had) && !['bed', 'bunk', 'desk', 'pod', 'pod2'].includes(pick)) pick = had;            // no musical chairs
    if (!pick) { let i = 0; while (r[`extra:${i}`] && r[`extra:${i}`] !== key) i++; pick = `extra:${i}`; }
    for (const s of Object.keys(r)) if (r[s] === key) delete r[s]; r[pick] = key;
    const [what, i] = pick.split(':'); if (what === 'extra') { const low = spots.low ?? Math.max(...(spots.stand || [spots.captain]).map(s => s.y)), at = FRONT[i % FRONT.length], row = Math.floor(i / FRONT.length); return { x: room.w * at + row * 26, y: low + (kind === 'gallery' ? 44 : 10) + row * 6, pose: kind === 'chapel' ? undefined : 'sit' }; }      // no room left: down on the floor, in front of the others
    return i === undefined ? spots[what] : spots[what][i];
  }
}

const ARMS_FOR = { sings: 'cheer', dances: 'cheer', cheers: 'cheer', waves: 'wave', points: 'point', thinks: 'chin', wonders: 'chin', shrugs: 'hips', stretches: 'cheer' };
const DRESSED = /^(is|are|appear,) .{0,10}dressed as /;       // "is dressed as a mummy: toilet paper, …" (tools/home.py, show): the words behind that are about cloth and string
// What `act` says, as far as arms can say it.
export function gesture(text = '') {
  if (DRESSED.test(text)) return 'cheer';
  const t = text.toLowerCase(); for (const [w, a] of Object.entries(ARMS_FOR)) if (t.includes(w.replace(/s$/, ''))) return a;
  if (/\b(hug|clap|jump|hooray|throws? (her|their|its) (arms|hands))/.test(t)) return 'cheer'; if (/\b(chin|ponder|consider|squint)/.test(t)) return 'chin'; if (/\b(hands on|hips|huff|pout|proud)/.test(t)) return 'hips'; if (/\b(shows?|looks? at|there)\b/.test(t)) return 'point'; return null;
}
const ITEM_FOR = [[/\b(tea|coffee|cocoa|mug|sips?)\b/, 'mug'], [/\b(cookie|biscuit|pastry|croissant|cake)\b/, 'cookie'], [/\b(waters?|watering)\b/, 'can'], [/\b(book|reads)\b/, 'book'], [/\b(popcorn)\b/, 'popcorn'], [/\b(flower|petal)\b/, 'flower'], [/\b(wrench|screwdriver|repairs?|fixes)\b/, 'wrench'], [/\b(paints?|brush)\b/, 'brush'], [/\b(mic|microphone|sings)\b/, 'mic'], [/\b(present|gift|wrapped)\b/, 'gift'],
  [/\b(trick or treat|pail|bucket)\b/, 'pail'], [/\b(broom|sweeps?)\b/, 'broom'], [/\bsparklers?\b/, 'sparkler'], [/\b(basket|painted eggs?)\b/, 'basket'], [/\blanterns?\b/, 'lantern'], [/\b(paper|folding) fan\b/, 'paperfan'], [/\bcandles?\b/, 'candle'], [/\bballoons?\b/, 'balloon'], [/\bflags?\b/, 'flag']];
export const itemIn = (text = '') => (DRESSED.test(text) ? null : ITEM_FOR.find(([r]) => r.test(text.toLowerCase()))?.[1] || null);

// Everything drawGirl needs to know about how she is just now.
export function posture(p, spot, { arms, item, look } = {}) {
  const asleep = spot.pose === 'asleep', back = spot.pose === 'back', at = p.doing?.kind;
  if (asleep) return { asleep: true };
  return { pose: spot.pose === 'sit' ? 'sit' : 'stand', view: back ? 'back' : 'front', arms: arms || spot.arms || (item ? 'hold' : undefined), item: item || spot.item || (at === 'reading' ? 'book' : undefined), gaze: look ?? spot.gaze ?? 0, mood: p.state === 'resting' ? 'calm' : p.mood || 'calm' };
}
