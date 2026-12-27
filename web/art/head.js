// Hair, faces, and everything worn above the chin.

import { WHITE, circle, box, star, petals, mix } from './sketch.js';

export const SKIN = '#ffe9dc';
const BLUSH = '#f4888c', LIP = '#e87f86', TONGUE = '#f9b3b4', AMBER = '#f0a030';
export const both = draw => { draw(-1); draw(1); };

// ---- hair -------------------------------------------------------------------
// back: behind everything. front: fringe and side locks. lines: strands. end: how
// far down it falls.
const LONG_BACK = 'M-92 -20C-128 40-112 100-138 150C-150 172-152 182-160 196C-142 196-130 190-122 184C-122 200-128 212-134 222C-112 218-98 206-92 194C-84 206-76 212-66 216C-66 200-62 190-58 180L58 180C62 194 68 204 78 212C84 206 90 198 94 188C104 204 118 212 136 214C128 204 124 194 122 182C134 190 148 192 162 188C150 178 146 166 140 150C114 100 128 40 92 -20C84 -118-84 -118-92 -20Z';
const WAVY_BACK = 'M-92 -20C-130 14-112 52-134 84C-150 106-134 130-148 152C-156 166-168 172-176 170C-166 184-148 184-138 178C-138 196-148 208-158 212C-138 220-118 210-110 198C-104 212-92 218-78 216C-86 206-86 194-80 186L80 186C86 194 86 206 78 216C92 218 104 212 110 198C118 210 138 220 158 212C148 208 138 196 138 178C148 184 166 184 176 170C168 172 156 166 148 152C134 130 150 106 134 84C112 52 130 14 92 -20C84 -118-84 -118-92 -20Z';
const HAIR = {
  bob: { end: 104,
    back: 'M-96 -10C-118 40-112 78-118 104C-104 104-96 98-90 92C-88 104-78 110-70 112C-66 104-62 98-58 92L58 92C62 100 70 108 82 110C86 104 90 98 90 92C100 100 110 102 120 100C110 74 116 34 96 -10C90 -118-90 -118-96 -10Z',
    front: 'M-92 66C-118 -6-98 -114 0 -116C98 -114 118 -6 92 66C84 52 82 40 80 22C78 4 74 -10 66 -24C62 -6 52 8 40 18C42 0 38 -18 30 -34C14 -8-18 8-52 12C-44 2-40 -8-40 -20C-56 -8-66 4-72 20C-78 38-84 52-92 66Z',
    lines: [[[-8, -112], [4, -78], [28, -38]], [[6, -112], [40, -76], [62, -30]], [[-22, -108], [-40, -70], [-44, -26]], [[-88, 10], [-92, 34], [-90, 58]], [[90, 12], [94, 36], [90, 58]]] },
  straight: { end: 206, back: LONG_BACK,       // blunt fringe
    front: 'M-88 84C-120 0-100 -114 0 -116C100 -114 120 0 88 84C82 60 84 34 78 10C76 -6 72 -16 66 -26C66 -8 62 2 58 10C50 12 44 10 40 8C38 -4 34 -12 28 -20C28 -6 26 4 22 10C8 14-14 14-26 10C-28 0-32 -8-36 -16C-38 -4-42 4-46 10C-54 10-60 8-64 4C-66 -6-68 -12-70 -18C-76 -4-80 12-80 30C-80 50-82 68-88 84Z',
    lines: [[[-10, -20], [-8, -4], [-10, 8]], [[10, -24], [12, -6], [8, 10]], [[52, -24], [52, -8], [48, 8]], [[-56, -26], [-56, -10], [-54, 6]], [[-92, 16], [-96, 40], [-90, 70]], [[94, 16], [96, 42], [90, 72]]] },
  wild: { end: 200,
    back: 'M-92 -20C-132 10-120 60-146 96C-156 110-166 114-176 116C-164 126-148 126-138 122C-140 146-152 164-166 176C-146 180-128 174-118 166C-118 184-126 200-138 210C-112 212-94 200-86 186L86 186C94 202 112 212 138 208C126 198 118 184 118 166C130 174 148 178 168 172C152 162 140 146 138 122C150 126 166 124 178 112C166 112 156 108 146 96C120 60 132 10 92 -20C84 -118-84 -118-92 -20Z',
    front: 'M-94 78C-120 0-100 -114 0 -116C100 -114 120 0 94 78C80 58 86 30 76 6C72 -8 66 -16 60 -24C56 -6 44 6 26 14C28 2 26 -10 20 -22C14 -4 6 10-4 24C-10 8-16 -6-20 -20C-30 -4-44 6-62 10C-58 0-58 -10-60 -20C-72 -6-80 14-80 34C-80 52-86 66-94 78Z',
    lines: [[[-4, -112], [-4, -60], [-2, -14]], [[8, -112], [30, -74], [44, -22]], [[-16, -110], [-38, -72], [-46, -18]], [[-94, 20], [-98, 44], [-94, 66]], [[94, 20], [98, 44], [94, 66]]] },
  wavy: { end: 204, back: WAVY_BACK,            // parted fringe, long curls in front
    front: 'M-88 132C-112 100-84 74-100 40C-116 -40-86 -114 0 -116C86 -114 116 -40 100 40C84 74 112 100 88 132C92 104 70 84 80 52C84 30 78 8 68 -26C58 -2 44 8 30 12C34 -4 28 -22 14 -40C4 -12-22 8-56 10C-50 2-48 -8-50 -20C-66 -6-78 14-80 40C-74 78-94 104-88 132Z',
    lines: [[[2, -114], [8, -78], [14, -44]], [[10, -112], [40, -74], [62, -30]], [[-8, -112], [-36, -74], [-52, -24]], [[-94, 50], [-92, 84], [-90, 120]], [[94, 50], [92, 84], [90, 120]]] },
  flowing: { end: 208, back: WAVY_BACK,         // centre fringe, for a dragon
    front: 'M-90 104C-116 20-100 -114 0 -116C100 -114 116 20 90 104C80 74 88 40 76 6C72 -8 66 -18 60 -28C58 -8 48 4 34 10C34 -2 30 -14 24 -24C20 -4 10 14 0 28C-10 14-20 -4-24 -24C-30 -14-34 -2-34 10C-48 4-58 -8-60 -28C-66 -18-72 -8-76 6C-88 40-80 74-90 104Z',
    lines: [[[0, -114], [0, -70], [0, -10]], [[8, -112], [32, -72], [46, -22]], [[-8, -112], [-32, -72], [-46, -22]], [[-94, 30], [-98, 60], [-92, 90]], [[94, 30], [98, 60], [92, 90]]] },
  buns: { end: 104, buns: true,
    back: 'M-90 -10C-104 30-100 60-98 88C-90 92-82 90-76 86L76 86C82 90 90 92 98 88C100 60 104 30 90 -10C84 -112-84 -112-90 -10Z',
    front: 'M-90 104C-104 60-112 -108 0 -112C112 -108 104 60 90 104C82 74 86 40 78 10C74 -8 70 -18 64 -28C60 -8 50 4 38 12C40 0 36 -14 30 -26C20 -6 4 8-14 14C-12 2-14 -12-18 -22C-26 -6-40 6-58 10C-54 0-56 -14-60 -26C-72 -10-80 10-82 36C-84 64-84 84-90 104Z',
    lines: [[[-2, -110], [0, -70], [4, -20]], [[10, -108], [36, -70], [48, -20]], [[-14, -108], [-36, -70], [-42, -18]]] },
  short: { end: 90,
    back: 'M-92 -10C-112 24-108 56-112 78C-102 80-98 78-92 74C-90 86-82 92-74 92L74 92C82 92 90 86 92 74C98 78 104 80 112 78C108 56 112 24 92 -10C86 -114-86 -114-92 -10Z',
    front: 'M-92 54C-114 -10-98 -112 0 -114C98 -112 114 -10 92 54C84 40 84 24 78 8C72 -8 66 -20 58 -30C40 -6 6 4-30 4C-24 -4-22 -12-24 -20C-44 -6-62 0-74 6C-80 24-86 40-92 54Z',
    lines: [[[18, -112], [36, -76], [54, -34]], [[4, -112], [-4, -70], [-22, -24]], [[-12, -110], [-40, -70], [-62, -14]]] },
  ponytail: { end: 104, tail: true,
    back: 'M-90 -10C-104 24-98 52-96 76C-88 80-82 78-76 74L76 74C82 78 88 80 96 76C98 52 104 24 90 -10C84 -112-84 -112-90 -10Z',
    front: 'M-90 62C-114 -10-98 -112 0 -114C98 -112 114 -10 90 62C82 44 84 26 78 8C74 -8 66 -20 56 -34C52 -8 34 4 12 10C16 -2 16 -14 10 -26C-4 -4-32 6-62 8C-56 -2-56 -12-58 -22C-72 -6-80 12-80 32C-80 44-84 54-90 62Z',
    lines: [[[22, -112], [40, -76], [54, -38]], [[8, -112], [8, -72], [10, -30]], [[-10, -110], [-38, -72], [-56, -26]]] },
};
HAIR.hime = { end: 206,                              // long and dead straight, cut with a ruler
  back: 'M-94 -20C-116 40-118 120-122 206C-84 214-60 210-56 204L56 204C60 210 84 214 122 206C118 120 116 40 94 -20C86 -118-86 -118-94 -20Z',
  front: 'M-92 118C-110 10-100 -114 0 -116C100 -114 110 10 92 118L66 116C70 70 72 36 68 6L-68 6C-72 36-70 70-66 116Z',
  lines: [[[0, -114], [0, -60], [0, 2]], [[14, -112], [30, -60], [32, 2]], [[-14, -112], [-30, -60], [-32, 2]], [[-80, 20], [-82, 70], [-80, 112]], [[80, 20], [82, 70], [80, 112]]] };
HAIR.braid = { ...HAIR.wild, end: 120, back: HAIR.bob.back, braid: true };       // windblown, one braid over the shoulder
HAIR.twintails = { ...HAIR.ponytail, tail: false, tails: true, end: 104,          // two of them, high on both sides, with a fringe and a long lock before each ear
  back: 'M-90 -10C-104 30-100 60-98 88C-90 95-82 96-76 95L76 95C82 96 90 95 98 88C100 60 104 30 90 -10C84 -112-84 -112-90 -10Z',
  front: 'M-88 116C-104 84-112 40-104 -4C-98 -84-60 -114 0 -114C60 -114 98 -84 104 -4C112 40 104 84 88 116C78 92 82 56 78 22C76 2 72 -12 66 -24C64 -8 60 0 54 8C46 8 40 4 36 -2C34 -10 32 -16 28 -22C26 -8 22 0 16 8C4 10-10 10-20 6C-24 -2-28 -10-30 -20C-34 -8-40 2-48 8C-56 8-62 4-64 -4L-68 -22C-74 -8-78 4-79 22C-82 56-78 92-88 116Z',
  lines: [[[0, -112], [2, -62], [-2, -6]], [[14, -112], [34, -74], [44, -14]], [[-14, -112], [-36, -74], [-44, -12]], [[-90, 24], [-94, 62], [-87, 102]], [[90, 24], [94, 62], [87, 102]]] };
export const HAIR_STYLES = Object.keys(HAIR), longHair = L => (HAIR[L.hair.style] || HAIR.bob).end > 150;
const CAP = 'M-97 40C-114 -20-98 -114 0 -116C98 -114 114 -20 97 40C60 92-60 92-97 40Z';

const RIGHT = 'M0 -240L320 -240L320 420L0 420Z';
const half = (sk, L, d) => { if (L.hair.split) sk.clip(RIGHT, () => sk.flat(d, L.hair.split)); };       // two colours, parted in the middle

// High on one side of the head. From behind it is on the other side, and one sees the band that holds it.
function ponytail(sk, L, back) {
  sk.save().move(0, 0, 1, 0, back ? -1 : 1);
  sk.shape('M40 -84C96 -120 164 -84 162 -10C160 50 176 84 190 100C160 108 130 90 122 60C116 96 124 116 134 128C100 124 88 84 96 34C102 -8 84 -46 40 -60Z', L.hair.color); sk.pen([[60, -78], [118, -62], [130, 20], [150, 80]], .6, .2);
  if (back) { sk.scribble(132, 46, 22, 34, L.hair.shade, { n: 5, width: .95 }); sk.shape('M34 -88C46 -96 58 -92 60 -80L56 -58C50 -50 38 -52 32 -60C28 -70 28 -80 34 -88Z', L.hair.shade, { ink: .9 }); }
  sk.restore();
}
// The same on both sides. `back`: from behind they fall over the shoulders, and one sees what they are tied with. If she wears no bows there is a band.
const TAIL = 'M66 -92C98 -128 146 -112 156 -62C166 -12 160 40 172 88C178 118 186 134 196 148C178 152 162 146 152 136C152 156 156 170 164 182C140 180 124 164 118 140C112 152 106 160 98 166C100 128 104 92 102 56C100 14 96 -26 74 -62Z';
function twintails(sk, L, back) {
  both(s => sk.at(0, 0, 1, 0, s, () => {
    sk.shape(TAIL, L.hair.color, { ink: 1.02 }); if (L.hair.split && (s > 0) !== !!back) sk.flat(TAIL, L.hair.split); if (L.hair.inner) sk.flat('M102 56C104 92 100 128 98 166C106 160 112 152 118 140C116 108 114 78 102 56Z', L.hair.inner);
    sk.clip(TAIL, () => { sk.scribble(112, 116, 44, 44, L.hair.shade, { n: 7, width: .95 }); sk.scribble(104, -84, 26, 14, L.hair.shine || WHITE, { n: 5, lean: 1, width: 1 }); });
    sk.pen([[92, -98], [132, -66], [138, 0], [146, 70], [160, 118]], .6, .15); sk.pen([[86, -84], [116, -46], [120, 24], [124, 92]], .55, .15);
  }));
}
const bands = (sk, L) => { if (!(L.head || []).some(i => i.item === 'ribbons')) both(s => sk.at(s * 84, -84, 1, s * .85, 1, () => sk.shape('M-17 -8L17 -8L17 7L-17 7Z', L.hair.shade, { ink: .8 }))); };
export function hairBehind(sk, L) {
  const { color, shade, inner } = L.hair, H = HAIR[L.hair.style] || HAIR.bob;
  if (H.tail) ponytail(sk, L); if (H.tails) twintails(sk, L);
  sk.shape(H.back, color, { ink: 1.05 }); half(sk, L, H.back);
  sk.clip(H.back, () => {
    if (H.end > 150) both(s => {
      if (inner) sk.flat(`M${s * 88} 50C${s * 116} 96 ${s * 104} 140 ${s * 126} 200L${s * 96} 206C${s * 86} 160 ${s * 92} 120 ${s * 78} 84Z`, inner);
      sk.scribble(s * 104 - 24, H.end - 48, 46, 40, shade, { n: 7, width: .95 });
      sk.scribble(s * 80 - 20, 112, 38, 42, shade, { n: 6, width: .95 });
      sk.pen([[s * 104, 60], [s * 112, 110], [s * 118, 152]], .6, .2); sk.pen([[s * 86, 120], [s * 92, 160], [s * 88, 192]], .6, .2);
    });
    else both(s => sk.scribble(s * 88 - 12, 76, 24, 28, shade, { n: 5, width: .95 }));
  });
}
function buns(sk, c) {
  both(s => {
    sk.shape(`M${s * 62} -128C${s * 92} -150 ${s * 126} -122 ${s * 114} -92C${s * 104} -68 ${s * 66} -72 ${s * 56} -94C${s * 50} -108 ${s * 52} -120 ${s * 62} -128Z`, c);
    sk.pen([[s * 66, -112], [s * 86, -126], [s * 104, -110], [s * 92, -92], [s * 78, -100]], .6, .25);
  });
}
function ahoge(sk, L, flip = 1) {
  const c = L.hair.color, k = L.hair.ahoge;
  sk.save().move(0, 0, 1, 0, flip);
  if (k === 'curl') sk.shape('M-8 -106C-4 -134-20 -158-44 -162C-62 -164-78 -154-84 -138C-96 -166-66 -186-36 -182C-4 -176 16 -146 8 -104Z', c);
  if (k === 'tuft') sk.shape('M-6 -108C-14 -126-8 -144 22 -146C34 -146 42 -140 46 -134C26 -136 12 -128 8 -108Z', c, { ink: .95 });
  if (k === 'loop') sk.tube('M2 -108C22 -150-8 -190-52 -172C-84 -158-88 -122-66 -108', 9, c, { ink: .8 });
  if (k === 'twin') { sk.tube('M-4 -108C-10 -136-30 -146-46 -138', 8, c, { ink: .8 }); sk.tube('M4 -108C10 -136 30 -146 46 -138', 8, c, { ink: .8 }); }
  sk.restore();
}

// ---- faces ------------------------------------------------------------------
export const MOODS = {
  smug:   { lid: 'half', mouth: 'open', tilt: -.09, gaze: 4 },
  calm:   { lid: 'half', mouth: 'smile' },
  glee:   { lid: 'happy', mouth: 'open', tilt: .06 },
  bright: { lid: 'open', mouth: 'open', brow: [0, 0], tilt: -.04 },
  wow:    { lid: 'open', mouth: 'o', brow: [-3, -3] },
  think:  { lid: 'half', mouth: 'flat', brow: [4, -3], gaze: -6, tilt: .08 },
  focus:  { lid: 'half', mouth: 'flat', brow: [4, 2] },
  tease:  { lid: 'half', mouth: 'cat', tilt: .08, gaze: 5 },
  grin:   { lid: 'half', mouth: 'grin', tilt: -.06 },
  worry:  { lid: 'half', mouth: 'wave', brow: [-7, 3], tilt: .05 },
  sad:    { lid: 'open', mouth: 'wave', brow: [-9, 4], tilt: .06 },
  cross:  { lid: 'half', mouth: 'pout', brow: [7, -4], blush: 1.3 },
  shy:    { lid: 'half', mouth: 'wave', brow: [-4, 1], gaze: -8, tilt: .1, blush: 1.8 },
  sleep:  { lid: 'closed', mouth: 'smile', tilt: .12 },
};
export const MOOD_NAMES = Object.keys(MOODS);

function eye(sk, x, y, side, E, L) {
  const { color, deep } = L.eyes, g = side, gx = (E.gaze || 0) * g, lid = E.blink ? 'closed' : E.lid;
  sk.save().move(x, y, 1, 0, side);
  if (lid === 'half') {
    sk.flat('M-24 -4L25 -6C27 12 15 24 0 24C-15 24-25 13-24 -4Z', WHITE);
    sk.save().move(gx, 0);
    sk.flat('M-14 -5L14 -6L13 14C12 22-11 22-13 14Z', color); sk.flat('M-14 -5L14 -6L13 5L-13 6Z', deep);
    sk.pen([[-14, 0], [-13.5, 10], [-10, 18]], .42, .3); sk.pen([[14, -3], [13.5, 8], [10, 17]], .42, .3);
    sk.dab(7 * g, 3, 5, 5.4, WHITE); sk.restore();
    sk.pen([[30, -4], [14, -5], [-8, -5], [-26, -1]], 1.45, .8); sk.pen([[-15, -14], [0, -17], [15, -17]], .4, .25);
  } else if (lid === 'open') {
    sk.flat('M-23 -6C-16 -22 14 -24 23 -10C28 10 16 28 0 28C-16 28-26 12-23 -6Z', WHITE);
    sk.save().move(gx, 0);
    sk.flat('M0 -18C14 -18 17 -4 16 6C15 20 8 26 0 26C-8 26-15 20-16 6C-17 -4-14 -18 0 -18Z', color);
    sk.flat('M0 -18C14 -18 17 -4 16 4C6 -2-6 -2-16 4C-17 -4-14 -18 0 -18Z', deep);
    sk.pen([[-15, -6], [-15.5, 8], [-8, 23], [0, 26]], .42, .36); sk.pen([[15, -6], [15.5, 8], [8, 23], [0, 26]], .42, .36);
    sk.dab(6 * g, -5, 6, 7, WHITE); sk.dab(-6 * g, 14, 2.8, 3, WHITE); sk.restore();
    sk.pen([[29, -12], [16, -20], [-2, -23], [-18, -15], [-27, -3]], 1.4, .8);
  } else if (lid === 'happy') sk.pen([[-24, 10], [-12, -5], [0, -9], [13, -6], [25, 8]], 1.2, .8);
  else { sk.pen([[-24, 2], [-12, 10], [0, 13], [13, 10], [26, 0]], 1.15, .8); sk.pen([[21, 5], [27, 10]], .6, .3); sk.pen([[13, 10], [17, 16]], .6, .3); }
  if (E.brow) { const [a, b] = E.brow; sk.pen([[-15, -26 + a], [2, -31 + (a + b) / 2], [19, -30 + b]], .5, .3); }
  sk.restore();
}
const MOUTH = {
  smile: sk => sk.pen([[-12, 57], [-2, 62], [13, 56]], .6, .4),
  open: sk => { sk.shape('M-14 58C-4 60 8 56 16 51C18 66 8 75 0 74C-8 73-13 66-14 58Z', LIP, { ink: .62 }); sk.flat('M-6 71C0 64 8 63 12 66C9 72 4 75-6 71Z', TONGUE); },
  grin: sk => { sk.shape('M-17 55C-4 59 8 57 19 50C18 63 8 68-2 67C-10 66-16 62-17 55Z', WHITE, { ink: .6 }); sk.pen([[-13, 61], [2, 62], [16, 57]], .3, .25); },
  o: sk => sk.shape('M0 55C7 55 8 68 0 68C-8 68-7 55 0 55Z', LIP, { ink: .55 }),
  flat: sk => sk.pen([[-10, 60], [10, 59]], .55, .45),
  wave: sk => sk.pen([[-15, 59], [-8, 56], [-1, 61], [7, 56], [14, 60]], .55, .45),
  cat: sk => sk.pen([[-15, 55], [-8, 62], [0, 56], [8, 62], [15, 55]], .55, .45),
  pout: sk => sk.pen([[-9, 62], [0, 57], [10, 62]], .6, .45),
  talk: sk => { sk.shape('M-12 56C-3 54 7 54 13 55C14 69 5 73 0 73C-7 73-12 67-12 56Z', LIP, { ink: .6 }); sk.flat('M-6 70C0 65 6 65 9 67C6 72 0 74-6 70Z', TONGUE); },
};

// ---- things worn on the head -----------------------------------------------
const FOLD = '#77738a', dark = c => [1, 3, 5].reduce((n, i) => n + parseInt(c.slice(i, i + 2), 16), 0) < 210;          // on black cloth no black line can be seen
export function ribbon(sk, x, y, s, c, r = .12) {
  sk.at(x, y, s, r, 1, () => {
    both(k => { sk.shape(`M0 0C${k * 20} -30 ${k * 52} -34 ${k * 58} -26C${k * 62} -8 ${k * 58} 12 ${k * 50} 18C${k * 34} 18 ${k * 14} 10 0 0Z`, c); sk.pen([[k * 12, -4], [k * 30, -14]], .4, .2); });
    if (dark(c)) both(k => sk.mark(`M${k * 16} -9C${k * 28} -20 ${k * 40} -23 ${k * 49} -21M${k * 18} 5C${k * 28} 11 ${k * 36} 12 ${k * 43} 11`, FOLD, .75));
    sk.shape('M-9 -10L9 -10L9 9L-9 9Z', c); if (dark(c)) sk.mark('M-4 -5L4 -5', FOLD, .6);
  });
}
export function whale(sk, x, y, s = 1, f = 1, color = '#4b8df8') {
  sk.at(x, y, s, 0, f, () => {
    sk.shape('M-20 0C-20 -16 8 -20 16 -4C20 0 24 -4 26 -10C32 -6 30 4 22 8C14 16-18 16-20 0Z', color, { ink: .65 });
    sk.flat('M-19 3C-10 8 4 8 12 5C6 13-14 13-19 3Z', '#f3f8ff'); sk.dab(-9, -1, 2.4, 2.4, '#1b1a22');
  });
}
export function knot(sk, x, y, r, c = '#e9e6f0') {          // Astra's rosette
  sk.shape(petals(x, y, r, r * .62, 6, .36, 1.12), c, { ink: .55 }); sk.shape(circle(x, y, r * .3), c, { ink: .45 });
  for (let i = 0; i < 6; i++) { const a = i / 6 * 6.283 + .5; sk.line(`M${x + Math.cos(a) * r * .32} ${y + Math.sin(a) * r * .32}L${x + Math.cos(a + .55) * r * .78} ${y + Math.sin(a + .55) * r * .78}`, .3); }
}
const HEADWEAR = {
  beret(sk, it, back) {
    const c = it.color || '#28396b';
    if (back) { sk.shape('M-104 -34C-130 -58-122 -112-66 -138C-8 -160 70 -150 108 -106C128 -80 122 -50 104 -42C72 -24 40 -18 0 -18C-42 -18-76 -22-104 -34Z', c, { ink: 1.15 }); sk.scribble(-30, -110, 40, 16, WHITE, { n: 5, lean: 1.4 }); return; }
    sk.shape('M-104 -34C-130 -58-122 -112-66 -138C-8 -160 70 -150 108 -106C128 -80 122 -50 104 -42C72 -66 40 -72 0 -72C-42 -72-76 -58-104 -34Z', c, { ink: 1.15 });
    sk.mark('M-92 -50C-60 -74-30 -84 4 -84C40 -84 72 -76 96 -58', WHITE, .55); sk.scribble(-44, -124, 34, 16, WHITE, { n: 5, lean: 1.4 });
    if (it.badge) sk.at(-78, -66, .92, 0, 1, () => {          // a cut gem, for Gemma
      sk.shape(circle(0, 0, 27), WHITE, { ink: .9 });
      for (const [d, c] of [['M-17 -3L-9 -13L0 -13L0 -3Z', '#e8584c'], ['M0 -13L9 -13L17 -3L0 -3Z', '#f4bd3c'], ['M-17 -3L0 -3L0 16Z', '#4a90ee'], ['M0 -3L17 -3L0 16Z', '#4bad68']]) sk.flat(d, c);
      sk.line('M-17 -3L-9 -13L9 -13L17 -3L0 16Z', .34); sk.line('M-17 -3L17 -3', .2);
    });
  },
  bow(sk, it) { ribbon(sk, it.x || 0, it.y || -112, it.scale || 1.05, it.color || WHITE); },
  headphones(sk, it) {
    const c = it.color || '#f4efe2';
    sk.tube('M-104 -4C-116 -170 116 -170 104 -4', 14, c, { cap: 'butt' });
    both(s => sk.at(102 * s, 4, 1, 0, s, () => { sk.shape('M-8 -28C20 -32 26 26-6 28C-16 26-18 -26-8 -28Z', it.pad || '#3a4456'); sk.shape('M2 -24C24 -22 24 20 4 22C-2 10-2 -12 2 -24Z', c); }));
  },
  santa(sk, it, back) {
    sk.shape('M-86 -72C-70 -150 10 -178 92 -146C118 -134 132 -112 138 -92C112 -104 96 -100 84 -72Z', it.color || '#d8434a', { ink: 1.1 });
    sk.pen([[60, -128], [92, -120], [112, -108]], .6, .3); sk.shape(circle(140, -82, 17), WHITE); sk.shape(box(-104, -92, 206, 32, 16), WHITE, { ink: 1.05 });
    if (!back) sk.scribble(-52, -128, 30, 18, WHITE, { n: 4, lean: 1.2 });
  },
  nightcap(sk, it) {
    const c = it.color || '#8fb4ea';
    sk.shape('M-88 -70C-76 -140-10 -170 60 -150C120 -132 150 -84 152 -30C130 -60 104 -76 86 -70Z', c, { ink: 1.1 }); sk.shape(box(-102, -88, 200, 26, 13), WHITE); sk.shape(star(152, -18, 20), '#ffd65c', { ink: .8 });
    for (const [x, y] of [[-30, -120], [20, -130], [68, -112]]) sk.flat(star(x, y, 9), '#fff3b0');
  },
  witch(sk, it) {
    const c = it.color || '#3b3358';
    sk.shape('M-64 -92C-40 -150-10 -190 48 -214C40 -190 60 -170 74 -92Z', c, { ink: 1.1 }); sk.shape('M-134 -76C-90 -104 90 -108 136 -80C96 -56-92 -52-134 -76Z', c, { ink: 1.1 }); sk.shape('M-62 -98C-30 -84 40 -86 74 -98L76 -84C40 -70-36 -70-66 -84Z', it.accent || '#ee7c33', { ink: .8 });
  },
  flowers(sk, it) { const cs = [it.color || '#ff9db0', '#ffd65c', WHITE, '#a9d8ff', '#ffb46b']; for (let i = 0; i < 7; i++) { const a = -2.55 + i * .325; sk.shape(petals(Math.cos(a) * 104, -8 + Math.sin(a) * 102, 17, 7, 5, .3), cs[i % 5], { ink: .6 }); sk.flat(circle(Math.cos(a) * 104, -8 + Math.sin(a) * 102, 5), i % 5 === 1 ? '#c9722a' : '#ffd65c'); } },
  starburst(sk, it, back) { if (!back) sk.shape(petals(-72, -34, 30, 10, 9), it.color || '#d9682a', { ink: .42, inkColor: mix(it.color || '#d9682a', '#3a1206', .6) }); },
  hexstar(sk, it, back) { if (back) return; sk.at(70, -44, 1, .2, 1, () => { sk.shape(star(0, 0, 27, .56, 6), WHITE, { ink: .8, inkColor: '#4b3596' }); sk.line('M-10 -7L11 -7M0 12L10 -6M0 12L-11 -5', .6, '#6d4fc4'); }); },
  starpin(sk, it, back) { if (!back) sk.at(-70, -44, 1, -.15, 1, () => sk.shape(star(0, 0, 23), it.color || '#ffd65c', { ink: .75 })); },
  whales(sk) { whale(sk, -96, -84, .85, 1); whale(sk, 96, -84, .85, -1); both(s => { sk.pen([[s * 108, -66], [s * 110, -46]], .6, .5, '#c9922e'); sk.shape(`M${s * 104} -46L${s * 117} -46L${s * 118} -24L${s * 102} -24Z`, '#e6b34a', { ink: .55 }); }); },
  flowerbow(sk, it, back) {                              // gold flower, brown bow, lace
    const x = back ? 0 : 78, y = back ? -40 : -54;
    sk.shape(`M${x} ${y + 6}L${x + 26} ${y + 74}L${x + 14} ${y + 70}L${x + 6} ${y + 80}L${x - 8} ${y + 70}Z`, WHITE, { ink: .6 });
    sk.shape(`M${x} ${y}C${x + 14} ${y - 24} ${x + 48} ${y - 20} ${x + 50} ${y}C${x + 48} ${y + 16} ${x + 18} ${y + 14} ${x} ${y}Z`, '#5a3a2c', { ink: .7 });
    sk.shape(`M${x} ${y}L${x + 34} ${y + 54}L${x + 14} ${y + 58}Z`, '#5a3a2c', { ink: .7 });
    if (!back) { sk.shape(petals(x - 6, y - 4, 27, 11, 8, .2), '#f3b95a', { ink: .5, inkColor: '#7a3f12' }); sk.shape(circle(x - 6, y - 4, 8), AMBER, { ink: .45, inkColor: '#7a3f12' }); }
  },
  knot(sk, it, back) { if (back) return; knot(sk, 92, -34, 17); sk.pen([[96, -18], [98, 6]], .5, .5, '#9a94a8'); sk.shape('M92 6L104 6L106 30L90 30Z', '#e9e6f0', { ink: .5 }); },
  ribbons(sk, it, back, L) {
    const tied = !!L && !!(HAIR[L.hair.style] || HAIR.bob).tails, of = s => (s > 0 && it.color2) || it.color || '#e2584f'; if (!tied) return both(s => ribbon(sk, s * 88, -70, .5, of(s), s * .5));
    both(s => {          // round the twintails they are larger, and their ends hang down
      const c = of(s); sk.at(s * 84, -86, 1, 0, s, () => { for (const d of ['M-3 4C-2 36 8 62 2 98L13 91L22 101C28 64 16 34 10 2Z', 'M2 4C16 26 32 42 34 74L43 65L54 70C54 38 34 18 14 0Z']) sk.shape(d, c, { ink: .7 }); if (dark(c)) sk.mark('M6 20C10 44 15 62 12 84M18 20C30 34 40 46 43 60', FOLD, .4); }); ribbon(sk, s * 84, -88, .74, c, s * .62); });
  },
  captain(sk, it, back) {
    sk.shape('M-96 -66C-130 -104-92 -160 0 -160C92 -160 130 -104 96 -66Z', WHITE, { ink: 1.1 }); sk.pen([[-70, -100], [-30, -118], [30, -118], [70, -100]], .5, .3, '#c9c4b4');
    sk.shape('M-97 -76C-60 -60 60 -60 97 -76L92 -46C60 -34-60 -34-92 -46Z', it.color || '#28396b', { ink: 1.05 }); if (back) return;
    sk.shape('M-76 -44C-40 -32 40 -32 76 -44C74 -20 40 -10 0 -10C-40 -10-74 -20-76 -44Z', '#26242e', { ink: 1 }); sk.mark('M-46 -26C-20 -20 10 -20 34 -24', WHITE, .5);
    sk.shape(circle(0, -78, 17), '#ffd65c', { ink: .7 }); sk.flat(star(0, -78, 10), it.color || '#28396b');
  },
  goggles(sk, it, back) { sk.tube('M-96 -46C-50 -66 50 -66 96 -46', 13, it.color || '#6b4a35', { ink: .8, cap: 'butt' }); if (!back) both(s => { sk.shape(circle(s * 27, -62, 22), '#d9a441', { ink: .8 }); sk.shape(circle(s * 27, -62, 14), '#a8dcff', { ink: .5 }); sk.mark(`M${s * 27 - 7} -65l6 -6`, WHITE, .6); }); },
  crown(sk, it) { sk.shape('M-46 -98L-56 -146L-26 -122L0 -156L26 -122L56 -146L46 -98C20 -90-20 -90-46 -98Z', it.color || '#ffd65c', { ink: .95 }); sk.flat(circle(0, -112, 6), '#e2584f'); both(s => sk.flat(circle(s * 24, -108, 4), '#5aa6e8')); },
  // for feasts
  partyhat(sk, it) {
    const c = it.color || '#5aa6e8', d = 'M-48 -96L14 -194L60 -90Q8 -74-48 -96Z';
    sk.shape(d, c, { ink: 1.05 }); sk.clip(d, () => { for (const y of [-170, -138, -106]) sk.flat(`M-70 ${y + 14}L80 ${y - 14}L80 ${y + 1}L-70 ${y + 29}Z`, it.accent || '#ffd65c'); }); sk.shape(d, null, { ink: 1.05, cover: false }); sk.shape(petals(14, -196, 18, 11, 9), '#ff9db0', { ink: .65 });
  },
  papercrown(sk, it) {                                   // cut with scissors, closed with tape
    const c = it.color || '#ffd65c'; sk.shape('M-94 -70L-104 -122L-68 -100L-50 -142L-24 -106L0 -152L24 -106L50 -142L68 -100L104 -122L94 -70C52 -50-52 -50-94 -70Z', c, { ink: 1.05 }); sk.mark('M-88 -74C-48 -57 48 -57 88 -74', mix(c, '#7a4a10', .35), .8);
    [[-62, -86], [-32, -80], [0, -88], [32, -80], [62, -86]].forEach(([x, y], i) => sk.shape(i % 2 ? circle(x, y, 7) : star(x, y, i === 2 ? 15 : 10), ['#5aa6e8', '#e2584f', '#e2584f', '#7cc7a4', '#5aa6e8'][i], { ink: .4 }));
  },
  bunnyears(sk, it, back) {
    const c = it.color || '#f6f1ee', p = '#ffb9bd'; hairband(sk, mix(c, '#5a4a5a', .25));
    sk.shape('M-52 -106C-72 -156-64 -210-40 -216C-16 -212-8 -160-14 -112Z', c, { ink: 1 }); if (!back) sk.flat('M-43 -120C-52 -160-48 -196-39 -200C-27 -194-23 -158-26 -122Z', p);
    sk.shape('M14 -112C10 -150 16 -192 38 -210C62 -216 92 -190 98 -152C82 -160 70 -166 60 -168C62 -146 58 -124 52 -106Z', c, { ink: 1 }); if (!back) sk.flat('M27 -122C24 -150 30 -180 42 -192C48 -180 50 -146 44 -118Z', p); sk.pen([[44, -204], [54, -186], [60, -168]], .6, .4);        // one of them never stood up properly
  },
  catears(sk, it, back) { const c = it.color || '#34313f'; hairband(sk, c); both(s => { sk.shape(`M${s * 32} -110L${s * 76} -166L${s * 94} -84Q${s * 66} -106 ${s * 32} -110Z`, c, { ink: 1 }); if (!back) sk.flat(`M${s * 50} -114L${s * 73} -145L${s * 82} -99Z`, '#ffb9bd'); }); },
  clover(sk, it, back) {                                 // a green hat for the seventeenth of March
    const c = it.color || '#4aa365', d = mix(c, '#12301c', .45); sk.save().move(-10, -92, 1, -.1).move(0, 92);
    sk.shape('M-50 -98L-56 -164C-30 -180 30 -180 56 -164L50 -98Z', c, { ink: 1.05 }); sk.shape('M-51 -118Q0 -104 51 -118L50 -98Q0 -84-50 -98Z', d, { ink: .7 }); sk.shape('M-98 -92C-70 -112-52 -104 0 -98C52 -104 70 -112 98 -92C70 -70-70 -70-98 -92Z', c, { ink: 1.05 });
    if (!back) sk.at(24, -128, 1, .15, 1, () => { sk.pen([[0, 2], [3, 20]], .8, .6, '#2f7d45'); for (const a of [-1.57, .5, 2.64]) sk.at(Math.cos(a) * 3, Math.sin(a) * 3, 1, a + 1.57, 1, () => sk.shape('M0 0C-6 -5-13 -9-12 -16C-11 -23-3 -24 0 -18C3 -24 11 -23 12 -16C13 -9 6 -5 0 0Z', '#8fdc8a', { ink: .5 })); });
    sk.restore();
  },
  wreath(sk, it) {                                       // leaves, one over the other, from ear to ear
    const cs = it.color ? [it.color, mix(it.color, '#ffffff', .25), mix(it.color, '#1b2a1a', .25)] : ['#7f9f4c', '#e6a93a', '#cf5a2c', '#9fb85a', '#d9822b'];
    for (let k = 0; k < 7; k++) both(s => { const a = -1.571 + s * (1.24 - k * .175); sk.at(Math.cos(a) * 103, -6 + Math.sin(a) * 104, 1, a + 1.571 - s * (2.2 - (k % 2) * .75), 1, () => { sk.shape('M0 12C-13 2-13 -18 0 -32C13 -18 13 2 0 12Z', cs[(k * 2 + (s > 0 ? 1 : 0)) % cs.length], { ink: .65 }); sk.line('M0 8L0 -20', .3, '#5a4a20'); }); });
    for (const [x, y] of [[-6, -110], [6, -106], [1, -116]]) sk.shape(circle(x, y, 6), '#c8323c', { ink: .45 });
  },
  antlers(sk, it) {
    const c = it.color || '#9a6b43'; hairband(sk, '#d8434a');
    both(s => { sk.tube(`M${s * 38} -110C${s * 38} -142 ${s * 58} -158 ${s * 72} -206M${s * 46} -142C${s * 62} -148 ${s * 88} -150 ${s * 100} -176M${s * 60} -170C${s * 52} -180 ${s * 44} -188 ${s * 40} -204`, 12, c, { ink: .85 }); sk.shape(circle(s * 40, -106, 8), '#ffd65c', { ink: .6 }); sk.line(`M${s * 40 - 4} -105l8 0`, .35); });
  },
  candles(sk, it) {                                      // Saint Lucy's crown: seven lights, with the wicks trimmed
    const g = it.color || '#3f8a55';
    [[-74, -92], [-52, -84], [-27, -79], [0, -77], [27, -79], [52, -84], [74, -92]].forEach(([x, y], i) => { const t = y - 34 - (i % 2) * 5; sk.shape(box(x - 5, t, 10, y - t, 3), '#fffaf0', { ink: .65 }); sk.shape(`M${x} ${t - 25}C${x + 9} ${t - 13} ${x + 8} ${t - 2} ${x} ${t - 2}C${x - 8} ${t - 2} ${x - 9} ${t - 13} ${x} ${t - 25}Z`, '#ffc84a', { ink: .5, inkColor: '#b8621c' }); sk.flat(circle(x, t - 7, 3), '#fff6cf'); });
    sk.tube('M-92 -88C-50 -62 50 -62 92 -88', 15, g, { ink: .8 }); for (let i = 0; i < 12; i++) { const t = i / 11, x = -88 + 176 * t, y = -86 + 62 * t * (1 - t); sk.at(x, y, 1, i % 2 ? .5 : 2.5, 1, () => sk.shape('M0 0C-7 -4-8 -12 0 -20C8 -12 7 -4 0 0Z', i % 3 ? g : mix(g, '#ffffff', .2), { ink: .45 })); } for (const x of [-58, -20, 22, 60]) sk.shape(circle(x, -72 - Math.abs(x) * .13, 5.5), '#d8434a', { ink: .4 });
  },
};
const hairband = (sk, c) => sk.tube('M-101 -22C-106 -152 106 -152 101 -22', 8, c, { ink: .7, cap: 'butt' });
export const HEADWEAR_NAMES = Object.keys(HEADWEAR);
// What the wardrobe calls the ones for feasts. They come off in bed, and under a hat she made.
export const FEAST_NAMES = { partyhat: 'a pointed party hat', papercrown: 'a crown of coloured paper', bunnyears: 'bunny ears on a band', catears: 'cat ears on a band', clover: 'a green hat with a clover', wreath: 'a wreath of leaves', antlers: 'reindeer antlers', candles: 'a crown of candles for Saint Lucy' };
export const FEAST_HATS = Object.keys(FEAST_NAMES);

// ---- the head ---------------------------------------------------------------
function horns(sk, c) {
  both(s => {
    sk.shape(`M${s * 44} -96C${s * 54} -128 ${s * 88} -128 ${s * 80} -164C${s * 80} -176 ${s * 90} -184 ${s * 98} -186C${s * 116} -150 ${s * 112} -104 ${s * 82} -78Z`, c, { ink: .95 });
    for (const [a, b] of [[[58, -108], [88, -94]], [[72, -122], [101, -112]], [[80, -138], [107, -132]], [[82, -154], [107, -152]]]) sk.pen([[s * a[0], a[1]], [s * (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 4], [s * b[0], b[1]]], .45, .3);
  });
}
function ears(sk, L) {                                  // under a wig a cat's ears keep the colour of her own hair
  if (L.ears === 'elf') both(s => { sk.shape(`M${s * 74} 4C${s * 98} -10 ${s * 124} -18 ${s * 142} -18C${s * 130} 8 ${s * 108} 34 ${s * 78} 38Z`, SKIN, { ink: .85 }); sk.pen([[s * 90, 12], [s * 112, 0], [s * 126, -8]], .4, .2, '#d98f82'); });
  else if (L.ears === 'cat') both(s => { sk.shape(`M${s * 34} -100L${s * 78} -156L${s * 96} -72Z`, L.earColor || L.hair.color, { ink: 1 }); sk.flat(`M${s * 52} -104L${s * 76} -136L${s * 84} -88Z`, '#ffc9c4'); });
  else both(s => sk.shape(`M${s * 76} 6C${s * 96} -4 ${s * 100} 26 ${s * 80} 38Z`, SKIN, { ink: .8 }));
}
export const tilted = (sk, t, draw) => { sk.save().move(0, 20, 1, t || 0).move(0, -20); draw(); sk.restore(); };

// What no hood can hide comes out through it: horns, a cat's ears, two buns, a stray tuft, and at the back a ponytail.
export function through(sk, L, back) { const H = HAIR[L.hair.style] || HAIR.bob; if (H.buns) buns(sk, L.hair.color); if (L.ears === 'cat') ears(sk, L); if (L.horns) horns(sk, L.horns); ahoge(sk, L, back ? -1 : 1); if (H.tail && back) ponytail(sk, L, true); if (H.tails) { if (back) twintails(sk, L, true); bands(sk, L); } }
export function specs(sk, L) {
  if (L.glasses === 'shades') { both(s => sk.shape(`M${s * 8} 12L${s * 72} 10C${s * 74} 34 ${s * 62} 46 ${s * 42} 46C${s * 20} 46 ${s * 8} 34 ${s * 8} 12Z`, '#26242e', { ink: .8 })); sk.line('M-10 16Q0 12 10 16', .9); both(s => sk.mark(`M${s * 40 - 16} 22l12 -7`, WHITE, .7)); }
  else if (L.glasses) { both(s => { sk.line(`M${38 * s - 31} 30A31 28 0 1 0 ${38 * s + 31} 30A31 28 0 1 0 ${38 * s - 31} 30Z`, .62, '#3a3340'); }); sk.line('M-8 26Q0 22 8 26', .6, '#3a3340'); }
}

// `C`: a costume (see costumes.js), which may paint her face and put something over her hair.
export function headFront(sk, L, E, C = {}, v) {
  const H = HAIR[L.hair.style] || HAIR.bob, c = L.hair.color, items = L.head || [];
  if (H.buns) buns(sk, c);
  if (L.ears === 'cat') ears(sk, L);
  if (L.ears !== 'cat') ears(sk, L);
  sk.shape('M-80 -14C-86 18-86 40-72 60C-56 82-26 91 0 91C26 91 56 82 72 60C86 40 86 18 80 -14C70 -76-70 -76-80 -14Z', L.skin || SKIN, { ink: .95 });
  both(s => { for (let i = -1; i < 2; i++) sk.mark(`M${s * 58 + i * 9 + 3} 43L${s * 58 + i * 9 - 3} ${50 + 5 * (E.blush || 1)}`, BLUSH, .62 * Math.min(1.5, E.blush || 1)); });
  eye(sk, -38, 30, -1, E, L); eye(sk, 38, 30, 1, E, L);
  (MOUTH[E.talk ? 'talk' : E.mouth] || MOUTH.smile)(sk);
  if (E.lid === 'half' && E.mouth === 'open' && L.fang) sk.flat('M5 56L12 54L9 62Z', WHITE);
  specs(sk, L); C.face?.(sk, v);
  if (L.horns) horns(sk, L.horns);
  ahoge(sk, L);
  sk.shape(H.front, c); half(sk, L, H.front);
  if (L.hair.inner && H === HAIR.wild) both(s => sk.flat(`M${s * 80} 12C${s * 78} 34 ${s * 82} 52 ${s * 92} 70C${s * 96} 52 ${s * 92} 30 ${s * 88} 14Z`, L.hair.inner));
  for (const l of H.lines) sk.pen(l, .62, .16);
  if (H.tails) bands(sk, L);
  if (items.some(i => i.item === 'beret')) { sk.scribble(-30, -44, 22, 20, WHITE, { n: 5, lean: 1 }); sk.scribble(44, -34, 12, 12, WHITE, { n: 3, lean: 1 }); }
  else { sk.scribble(-40, -78, 30, 22, L.hair.shine || WHITE, { n: 6, lean: 1, width: 1.1 }); sk.mark('M34 -88l8 -9M50 -80l7 -8', L.hair.shine || WHITE, 1.2); }
  C.hood?.(sk, v); for (const it of items) HEADWEAR[it.item]?.(sk, it, false, L);
}
export function headBack(sk, L, C = {}, v) {
  const H = HAIR[L.hair.style] || HAIR.bob, c = L.hair.color, items = L.head || [];
  if (H.buns) buns(sk, c);
  ears(sk, L); if (L.horns) horns(sk, L.horns); ahoge(sk, L, -1);
  // One silhouette for skull and fall of hair, so there is no seam between them.
  const all = new Path2D(H.back); all.addPath(new Path2D(CAP));
  sk.shape(H.back, c, { ink: 1.05 }); sk.line(CAP, 1.05); sk.flat(all, c); if (L.hair.split) sk.clip('M0 -240L-320 -240L-320 420L0 420Z', () => sk.flat(H.back, L.hair.split).flat(CAP, L.hair.split));
  sk.clip(H.back, () => { const k = sk.ink; k.save(); k.globalCompositeOperation = 'destination-out'; k.lineWidth = sk.lineWidth * 1.4; k.stroke(new Path2D(CAP)); k.fill(new Path2D(CAP)); k.restore(); sk.line(H.back, 1.05); });
  sk.clip(CAP, () => { const k = sk.ink; k.save(); k.globalCompositeOperation = 'destination-out'; k.fill(new Path2D(CAP)); k.restore(); });
  sk.pen([[-97, 40], [-106, -20], [-78, -92], [0, -116]], 1, 1); sk.pen([[97, 40], [106, -20], [78, -92], [0, -116]], 1, 1);
  for (const [a, b] of [[-6, -14], [8, 16], [-34, -52], [36, 54], [-62, -80], [62, 80]]) sk.pen([[a * .5, -106], [a * 1.2, -50], [b * 1.15, 20], [b * 1.1, H.end * .62]], .55, .15);
  sk.scribble(H.tail ? 12 : -46, -74, 34, 22, L.hair.shine || WHITE, { n: 6, lean: 1, width: 1.1 });
  sk.clip(H.back, () => both(s => sk.scribble(s * 52 - 18, H.end * .55, 36, 34, L.hair.shade, { n: 6, width: .95 })));
  if (H.tail) ponytail(sk, L, true); if (H.tails) { twintails(sk, L, true); bands(sk, L); }
  C.hood?.(sk, v); for (const it of items) HEADWEAR[it.item]?.(sk, it, true, L);
}
