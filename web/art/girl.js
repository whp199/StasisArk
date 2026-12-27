// How to draw a girl: puts head and clothes together in a pose.
//
// Units: the head is about 200 wide and centred on (0,0); the chin is at y=90 and
// the feet at y=246. A look is data (see cast.js), so any of this can change
// while she is wearing it.

import { mix } from './sketch.js';
import { FEAST_HATS, MOODS, SKIN, both, hairBehind, headBack, headFront, longHair, tilted } from './head.js';
import { ASIDE, HELD, NECK, TOPS, bottoms, braid, catTail, dragonTail, legs, pack, qipao, sleeveArm, waistKnot, wings } from './clothes.js';
import { disguise } from './costumes.js';
import { dressed, worn } from './made.js';
import { box, circle } from './sketch.js';

export const ARMS = {
  rest: [[-60, 126], [-54, 158], [60, 126], [54, 158]],
  lap: [[-62, 132], [-22, 162], [62, 132], [22, 162]],
  hold: [[-62, 136], [-15, 141], [62, 136], [15, 141]],
  desk: [[-4, 152], [82, 143], [58, 120], [98, 136]],
  wave: [[-60, 126], [-54, 158], [74, 118], [84, 74]],
  cheer: [[-76, 112], [-84, 64], [76, 112], [84, 64]],
  point: [[-60, 126], [-54, 158], [70, 104], [114, 100]],
  chin: [[-52, 138], [18, 148], [60, 142], [26, 96]],
  hips: [[-78, 122], [-44, 150], [78, 122], [44, 150]],
  aside: [[-60, 126], [-54, 158], [74, 122], [98, 140]],
};
export const POSES = ['stand', 'walk', 'sit'];

const FREE = [undefined, 'rest', 'wave', 'point', 'cheer', 'hips'], turned = a => [[-a[2][0], a[2][1]], [-a[3][0], a[3][1]], [-a[0][0], a[0][1]], [-a[1][0], a[1][1]]];           // her left arm is on the other side from behind
const tail = (sk, L, phase) => { if (L.tail) (L.tailKind === 'cat' ? catTail : dragonTail)(sk, L.tail, Math.sin(phase * .5)); };

// How far she can reach to either side, in her own units, for whoever cuts the paper: long hair, wings, a costume, something in her hand.
export function reach(look, item) { const [L] = disguise(look); return L.wings ? 215 : L.tail || longHair(L) || ['ponytail', 'twintails'].includes(L.hair.style) || ASIDE.includes(item || L.wear.held) ? 205 : look.costume ? 175 : 150; }

// pose: stand walk sit   arms: any key of ARMS   phase: animation clock in radians
export function drawGirl(sk, L0, { pose = 'stand', arms, mood = 'calm', phase = 0, view = 'front', blink = false, talk = false, gaze, tilt, item, fish = false } = {}) {
  const [L1, C] = disguise(L0), skin = L1.skin || SKIN, own = dressed(L1, skin), L = { ...L1, wear: own.wear, head: own.hat ? own.head.filter(i => !FEAST_HATS.includes(i.item)) : own.head }, W = L.wear, T = TOPS[W.top] || TOPS.sweater, E = { ...(MOODS[mood] || MOODS.calm), blink, talk }; if (gaze != null) E.gaze = gaze; if (tilt != null) E.tilt = tilt; if (C.still) E.tilt = 0;
  const back = view === 'back', sit = pose === 'sit', step = pose === 'walk' ? Math.sin(phase) : 0, bob = pose === 'walk' ? -Math.abs(Math.cos(phase)) * 5 : 0;
  const still = [undefined, 'hold', 'rest', 'lap'].includes(arms), thing = item || (!own.held && (still || (FREE.includes(arms) && ASIDE.includes(W.held))) ? W.held : undefined), aside = ASIDE.includes(thing), holds = !item && (aside || (still && !back && !!(own.held || W.held)));
  const P = { ...ARMS, ...C.pose }, A = (P[!aside ? (holds ? 'hold' : arms) : still ? 'aside' : arms] || (item ? P.hold : sit ? P.lap : P.rest)).map(p => [...p]);
  if (C.pose?.rest && (aside || arms === 'wave' || arms === 'point')) [A[0], A[1]] = C.pose.rest.map(p => [...p]);
  if (pose === 'walk' && !arms && !item) { A[1][0] += step * 12; A[3][0] += step * 12; }
  if (arms === 'desk') { A[1][1] += Math.sin(phase * 2) * 4; A[3][1] -= Math.sin(phase * 2) * 4; }
  if (arms === 'wave') { A[3][0] += Math.sin(phase * 2) * 12; }
  if (arms === 'cheer') { A[1][1] += Math.sin(phase * 2) * 7; A[3][1] -= Math.sin(phase * 2) * 7; }

  if (aside && back) A.splice(0, 4, ...turned(A));

  const v = { L, W, E, A, back, sit, step, phase, skin, item, arms, busy: !!(item || holds) || !FREE.includes(arms) }, side = draw => { if (!draw) return; if (!back) return draw(sk, v, ...A[1]); const B = turned(A); sk.save().move(0, 0, 1, 0, -1); draw(sk, { ...v, A: B }, ...B[1]); sk.restore(); };

  sk.save().move(0, bob);
  if (fish && !back) paperFish(sk, 66, 128, 1.15);                                                   // everybody can see it but her
  if (!back) { tail(sk, L, phase); if (L.wings) wings(sk, L.wings, Math.sin(phase * .5)); if (W.pack) pack(sk, W.pack); tilted(sk, E.tilt, () => hairBehind(sk, L)); C.behind?.(sk, v); }
  legs(sk, L, { sit, step, phase }); C.legs?.(sk, v);
  if (T.onePiece && !own.top && !own.bottom) { qipao(sk, W, sit ? 184 : 194); C.low?.(sk, v); }
  else {
    const low = () => { if (C.low) return C.low(sk, v); if (own.dress && !own.bottom) return; if (own.bottom) worn(sk, own.bottom, sit); else bottoms(sk, W, sit); };
    if (own.top) { low(); worn(sk, own.top, sit); } else { if (!T.loose) T.body(sk, W); low(); if (T.loose) T.body(sk, W); }
  }
  if (!back) { if (!own.top) T.detail(sk, W); if (W.waist) waistKnot(sk, W.waist); if (own.neck) worn(sk, own.neck); else if (W.neck) NECK[W.neck]?.draw(sk, W.neckColor || '#e2584f'); }
  C.body?.(sk, v); if (!back) { if (own.held && holds) worn(sk, own.held); else if (!aside) HELD[thing]?.(sk, W.heldColor); }
  if (!v.busy) side(C.hand); sleeveArm(sk, W, [A[0], A[1]], -1, skin); sleeveArm(sk, W, [A[2], A[3]], 1, skin); side(C.sleeves);
  if (W.pack && !back) both(s => sk.shape(`M${s * 24} 92L${s * 35} 93L${s * 39} 140L${s * 29} 142Z`, W.pack, { ink: .75 }));
  if (back) { C.behind?.(sk, v); if (L.wings) wings(sk, L.wings, Math.sin(phase * .5)); tail(sk, L, phase); if (W.pack) { sk.shape(box(-44, 104, 88, 78, 14), W.pack); sk.pen([[-42, 138], [42, 138]], .7, .7); } }
  if (fish && back) paperFish(sk, 4, 118, 1.5);
  tilted(sk, E.tilt, () => { if (back) headBack(sk, L, C, v); else headFront(sk, L, E, C, v); C.hat?.(sk, v); worn(sk, own.hat); });
  if (L.hair.style === 'braid' && !back) braid(sk, L);
  if (aside) { const [x, y] = back ? A[1] : A[3]; sk.at(x, y, 1, 0, back ? -1 : 1, () => HELD[thing](sk, item ? undefined : W.heldColor)); sk.shape(circle(x, y, 9.5), W.hand || skin, { ink: .75 }); }
  C.last?.(sk, v);
  sk.restore();
}

// Cut out of paper and stuck on, on the first of April.
function paperFish(sk, x, y, a) { sk.at(x, y, 1, a, 1, () => { sk.shape('M-34 0C-24 -21 14 -22 30 -3L50 -17L46 1L51 19L30 6C14 24 -24 21 -34 0Z', '#fffdf5', { ink: .8 }); sk.mark('M-14 -13q8 13 0 26M0 -15q8 15 0 30M14 -12q7 12 0 24', '#5aa6e8', .9); sk.flat(circle(-24, -4, 2.8), '#1b1a22'); sk.line('M-33 3q6 4 11 1', .5); sk.flat('M-8 -21L10 -23L11 -13L-7 -11Z', '#ffe9a0cc'); }); }

// Tucked in: head on the pillow, blanket to the chin. Origin at the pillow. A costume stays off in bed.
export function drawAsleep(sk, L, { blanket = '#8fb4ea', phase = 0 } = {}) {
  const breathe = Math.sin(phase) * 3, bare = { ...L, head: (L.head || []).filter(i => !['beret', 'captain', 'santa', 'witch', 'crown', 'headphones', 'goggles', ...FEAST_HATS].includes(i.item)), glasses: null };
  sk.save().move(0, 0, .5, -1.32);
  hairBehind(sk, bare); headFront(sk, bare, { ...MOODS.sleep, tilt: 0 });
  sk.restore();
  const d = `M32 4C42 ${-24 - breathe} 72 ${-30 - breathe} 97 ${-8 - breathe * .5}C106 8 107 40 104 62L26 62C22 42 24 20 32 4Z`;           // a small hill, as long as the bed
  sk.shape(d, blanket); sk.shape(`M32 4C38 ${-12 - breathe * .5} 48 ${-19 - breathe * .5} 60 ${-23 - breathe * .7}L55 62L26 62C22 42 24 20 32 4Z`, mix(blanket, '#ffffff', .6), { ink: .75 });
  sk.clip(d, () => sk.scribble(66, 22, 34, 24, mix(blanket, '#1b1a3a', .28), { n: 6, width: .9 }));
}
