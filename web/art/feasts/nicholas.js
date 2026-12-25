// Saint Nicholas: everybody has put out what she wears on her feet, and in the night somebody has put an orange,
// nuts and a chocolate coin into every one. He was a bishop, so where he can be seen at all he has a mitre and a crook.

import { WHITE, box, circle, star, petals, dice, write } from '../sketch.js';
import { FLOOR } from '../parts.js';

const INK_ = '#1b1a22', RED = '#d8434a', GOLD = '#ffcb45', ORANGE = '#ff9a2e', NUT = '#c98a4e', CREAM = '#fff3d6', WOOD = '#b97b45', LEAF = '#3f9e5a', SILVER = '#c9ccd8', BLUE = '#2f62c4';

// ---- what he brings --------------------------------------------------------------------------
function orange(s, x, y, r) { s.shape(circle(x, y, r), ORANGE, { ink: r > 12 ? .9 : .5 }); s.flat(circle(x - r * .34, y - r * .36, r * .24), '#ffd08a'); s.shape(`M${x + r * .1} ${y - r * .86}q${r * .1} ${-r * .62} ${r * .86} ${-r * .5}q${-r * .16} ${r * .6} ${-r * .86} ${r * .5}Z`, LEAF, { ink: r > 12 ? .6 : .3 }); }
function coin(s, x, y, r) { s.shape(circle(x, y, r), GOLD, { ink: r > 12 ? .9 : .5 }); s.shape(star(x, y, r * .58, .48), '#e09a24', { ink: 0 }); }
function walnut(s, x, y, r) { s.shape(circle(x, y, r), NUT, { ink: r > 12 ? .8 : .45 }); s.mark(`M${x} ${y - r}Q${x + r * .5} ${y} ${x} ${y + r}M${x - r * .5} ${y - r * .4}q${r * .2} ${r * .4} 0 ${r * .8}`, '#8a5426', r > 12 ? .9 : .34); }
const treat = (s, x, y, i) => { const q = i % 2 ? 1 : -1; walnut(s, x + q * 1.5, y - 7.5, 4.6); coin(s, x + q * 7.5, y - 4, 5.6); orange(s, x - q * 5, y - 4.6, 7.4); };

// ---- shoes -------------------------------------------------------------------------------------
// One for the taste of each of them, toe to the right, about 42 wide; the sole stands on y = 0. `at` is where the foot goes in.
const lace = (s, x, y, c, n = 3, k = 5) => { let d = ''; for (let i = 0; i < n; i++) d += `M${x - i * 1.4} ${y - i * k}l7 -1.6`; s.mark(d, c, .62); };
const SHOES = [
  { at: [-8, -14], draw(s) { s.shape('M-20 0C-24 -8 -23 -18 -18 -19C-12 -13 -3 -12 3 -18C10 -23 15 -15 20 -12C24 -10 28 -16 28 -9C27 -2 22 1 14 0Z', '#f0c26c', { ink: .8 }); s.mark('M-14 -5Q0 -2 14 -6', '#d99c46', .5); s.shape(petals(9, -11, 5.6, 2.6, 7, 0, 1.2), '#e2662c', { ink: .34 }); } },                     // a wooden clog with a sun on it
  { at: [-7, -33], draw(s) { s.shape('M-17 0L-18 -33L4 -33L4 -16C10 -12 21 -12 21 -4L21 0Z', '#d6cbf2', { ink: .8 }); s.shape('M-22 -37Q-19 -42 -14 -39Q-8 -43 -3 -39Q4 -43 8 -37Q10 -30 4 -30Q-2 -27 -7 -30Q-14 -27 -19 -30Q-24 -31 -22 -37Z', '#fffdf8', { ink: .7 }); s.shape(circle(-7, -17, 3.6), '#8f7cc8', { ink: .4 }); s.mark('M-16 -2.6L20 -2.6', '#8f88a6', .9); } },     // lined with fur
  { at: [-11, -13], draw(s) { s.shape('M-20 0L-22 -14Q-19 -17 -15 -14Q-7 -6 3 -11Q18 -15 23 -4L23 0Z', '#7cc8fb', { ink: .8 }); s.shape('M2 -13L7 -18L14 -18L18 -13L10 -5Z', '#3f7fe0', { ink: .5 }); s.mark('M7 -17L10 -7L14 -17', '#d6ecff', .4); } },                                          // for dancing, with a blue stone
  { at: [-7, -34], draw(s) { s.shape('M-17 -4L-17 -35L4 -35L5 -18C11 -14 22 -15 22 -4Z', '#8aa35e', { ink: .8 }); s.shape(box(-20, -6, 44, 7, 2), '#e8b878', { ink: .6 }); lace(s, 0, -16, '#e8502a', 4); s.shape(box(-20, -39, 7, 9, 2), '#e8502a', { ink: .4 }); } },                                 // for work
  { at: [-9, -15], draw(s) { s.tube('M8 -4C20 -2 31 -9 28 -18C26 -23 19 -22 20 -17', 6, '#a184e6', { ink: .7 }); s.shape('M-20 0L-22 -17L0 -16C6 -8 14 -6 18 -4L16 0Z', '#a184e6', { ink: .8 }); s.shape('M-23 -19L1 -18L-1 -11L-6 -15L-10 -10L-14 -15L-21 -11Z', '#ffd65c', { ink: .5 }); s.shape(circle(20, -16, 3.6), '#ffd65c', { ink: .5 }); } },   // from a fairy tale
  { at: [-9, -26], draw(s) { s.shape('M-18 -4L-20 -28L2 -26L6 -16C12 -13 21 -13 21 -4Z', '#5558c4', { ink: .8 }); s.shape(box(-20, -6, 43, 7, 3), '#7ff3ff', { ink: .6 }); lace(s, 3, -13, '#ff8ad0'); s.shape(circle(-10, -15, 4.2), '#ff8ad0', { ink: .4 }); } },                                         // that shine in the dark
  { at: [-3, -9], draw(s) { s.at(0, 0, .62, 0, 1, () => { s.shape('M-19 -4L-20 -19L-3 -18C4 -10 20 -12 21 -4Z', '#fbf9ff', { ink: 1 }); s.shape(box(-21, -6, 43, 7, 3), '#2fc9b8', { ink: .8 }); lace(s, 1, -11, '#2fc9b8', 2, 5); }); } },                                                       // so small that the orange is bigger
  { at: [-7, -37], draw(s) { s.shape('M-17 0L-18 -38L5 -38L5 -16C13 -14 21 -12 21 -3L21 0Z', '#4a86f0', { ink: .8 }); s.shape(box(-20, -40, 27, 7, 2), '#fdfbf5', { ink: .6 }); s.shape('M-15 -20C-14 -27 -3 -27 0 -20L4 -24L4 -16C0 -12 -14 -11 -15 -20Z', '#fdfbf5', { ink: .4 }); s.flat(circle(-10, -20, 1.2), INK_); s.mark('M-16 -2.6L20 -2.6', '#fdfbf5', .9); } },   // for rain, with a whale
  { at: [-13, -15], draw(s) { s.shape('M3 -17L4 -28L11 -20ZM14 -20L21 -27L21 -15Z', '#f2702a', { ink: .7 }); s.shape('M-20 0Q-26 -16 -16 -18Q-6 -13 -1 -17Q23 -24 25 -7Q25 0 18 0Z', '#f98b3c', { ink: .8 }); s.flat(circle(8, -11, 1.5) + circle(18, -11, 1.5), INK_); s.line('M11 -8Q13 -6 13.4 -8.4Q14 -6 16 -8M3 -8L-3 -9M3 -6L-3 -4', .34); } },              // that purr
  { at: [-7, -37], draw(s) { s.line('M-20 -1L22 -1Q27 -2 26 -6M-9 -1L-9 -8M12 -1L12 -8', .95, SILVER); s.shape('M-17 -8L-18 -38L5 -38L5 -23C11 -19 21 -20 21 -11L21 -8Z', '#fdfbff', { ink: .8 }); lace(s, 0, -21, '#5aa6e8', 4, 4.4); } },                                                                  // for the ice
  { at: [0, -11], draw(s) { for (const x of [-11, 12]) s.at(x, 0, .62, 0, 1, () => { s.shape('M-17 0L-18 -14Q-8 -10 -1 -14Q16 -16 18 -5L18 0Z', '#3f8ae8', { ink: 1 }); s.tube('M-6 -14Q-4 -20 2 -14', 3.4, '#3f8ae8', { ink: .7 }); }); s.shape('M0 -11L-10 -16L-9 -6ZM0 -11L10 -16L9 -6Z', '#ff8a9a', { ink: .45 }); s.shape(circle(0, -11, 2), '#ff8a9a', { ink: .4 }); } },   // two that are always together
  { at: [-7, -33], draw(s) { s.shape('M-17 -5L-18 -34L4 -34L6 -20C12 -15 22 -16 22 -5Z', '#8fa2dc', { ink: .8 }); s.shape('M-20 -7L24 -7L24 0L18 0L16 -2L11 -2L9 0L3 0L1 -2L-4 -2L-6 0L-12 0L-14 -2L-20 0Z', '#4a5580', { ink: .6 }); lace(s, 1, -17, RED, 4, 4.6); s.shape(box(-20, -38, 26, 7, 3), '#d9dff4', { ink: .5 }); } },    // for mountains
  { at: [0, -25], draw(s) { s.shape('M-16 0L-18 -13Q-18 -19 -8 -20L-8 -26L8 -26L8 -20Q18 -19 18 -13L16 0Z', '#6a5aa8', { ink: .8 }); s.shape(box(-12, -13, 24, 9, 1), CREAM, { ink: .4 }); s.flat('M0 -12Q4 -7 0 -5Q-4 -7 0 -12Z', INK_); s.mark('M-13 -16Q-14 -8 -12 -2', '#b8acf0', .6); } },                                                      // and one who has no feet to speak of put out her ink bottle
];
const shoe = (s, i, x, y, k = 1, a = 0) => s.at(x, y, k, a, 1, () => { const q = SHOES[i % SHOES.length]; treat(s, q.at[0], q.at[1], i); q.draw(s); });

// ---- the man himself ------------------------------------------------------------------------------
// Seen from far off and from behind, on his way to the next door: a mitre, a red cloak, a sack and a crook held
// well away from him, so that one knows him by his shadow alone. (0,0) is the ground, he is a good 80 high.
function bishop(s, x, y, k, ink = .8) {
  s.at(x, y, k, 0, 1, () => {
    s.tube('M34 2L34 -58C34 -76 14 -76 16 -62C17 -54 27 -56 25 -63', 4.4, GOLD, { ink: ink * .55 }); s.tube('M8 -30L33 -33', 9, RED, { ink: ink * .8 }); s.shape(circle(34, -33, 4.6), '#f6d6b8', { ink: ink * .6 });
    s.shape('M-21 0Q-21 -28 -8 -40L8 -40Q21 -28 20 0Q0 5 -21 0Z', RED, { ink }); s.mark('M-19 -5Q0 0 18 -5', GOLD, 1.6); s.mark('M0 -34L0 -8M-7 -26L7 -26', GOLD, 1.3);
    s.shape('M-11 -42Q-14 -58 0 -58Q14 -58 11 -42Q0 -34 -11 -42Z', WHITE, { ink: ink * .9 }); s.shape('M-12 -53L-16 -72L0 -90L16 -72L12 -53Q0 -48 -12 -53Z', '#fffdf4', { ink }); s.mark('M0 -84L0 -53M-9 -69L9 -69', GOLD, 1.7);
    s.shape('M-14 -36C-36 -44 -44 -18 -34 -8C-24 0 -12 -8 -11 -22Z', NUT, { ink }); s.mark('M-18 -35q4 7 9 7', '#7a4a1a', .8);
  });
}
// A lantern with a handle, as one takes it into a stable.
function lantern(s, x, y, night, flames) { s.line(`M${x - 9} ${y - 33}Q${x} ${y - 50} ${x + 9} ${y - 33}`, .6); s.shape(box(x - 11, y - 30, 22, 26, 2), night ? '#ffe9a8' : '#e8f4fa', { ink: .7 }); s.shape(`M${x - 14} ${y - 29}L${x - 6} ${y - 37}L${x + 6} ${y - 37}L${x + 14} ${y - 29}Z`, '#5b6478', { ink: .65 }); s.shape(box(x - 14, y - 5, 28, 6, 1), '#5b6478', { ink: .65 }); s.flat(box(x - 3, y - 14, 6, 9, 1), WHITE); s.flat(`M${x} ${y - 26}Q${x + 5} ${y - 18} ${x} ${y - 14}Q${x - 5} ${y - 18} ${x} ${y - 26}Z`, '#ffb52e'); flames.push([x, y - 19, night ? 62 : 26, '255,190,90']); }

export const nicholas = {
  lounge(s, w, h, o) {
    // If the Christmas cards have the wall, everything moves up a little to the right.
    const f = h - FLOOR, y = 114, cards = o.cards?.length, [x0, step, k] = cards ? [275, 40.4, .93] : [190, 49, 1.1];
    // a long board on four ropes, and the whole crew's shoes on it. The banner of a birthday hides the upper ends.
    for (const x of [x0 - 25, x0 + step * 3.5, x0 + step * 8.5, x0 + step * 12.5]) { const top = o.looks?.includes('birthday') && x > 240 && x < 785 ? 42 : 30; s.line(`M${x} ${top}L${x} ${y + 9}`, .95, '#f0dcae'); s.line(`M${x} ${top}L${x} ${y + 9}`, .3, '#a8804a'); }
    for (let i = 0; i < 13; i++) shoe(s, i, x0 + i * step, y, k, ((i * 7) % 5 - 2) * .012);
    s.shape(box(x0 - 30 * k, y - .5, step * 12 + 58 * k, 10, 3), WOOD, { ink: .9 }); s.mark(`M${x0 - 20} ${y + 5}L${x0 + 180} ${y + 4}M${x0 + 240} ${y + 6}L${x0 + 460} ${y + 4}`, '#8f5a2c', .4);
    // The captain has put out one, too. It would not fit on the board.
    s.at(...(cards ? [781, 2, .75] : [0, 0, 1]), 0, 1, () => {
      s.shape(circle(58, 53, 4.5), SILVER, { ink: .7 }); s.line('M58 55Q48 66 50 80M58 55Q66 66 64 80', .8, '#8a5a3a'); walnut(s, 34, 83, 9); walnut(s, 84, 84, 9); coin(s, 74, 74, 11); orange(s, 44, 76, 13); orange(s, 62, 80, 13);
      s.shape('M24 88L22 160Q20 184 26 187L140 187Q150 184 147 168Q142 150 112 146Q94 143 92 128L92 88Q58 96 24 88Z', '#4468b8', { ink: 1.05 }); s.flat('M78 92L92 90L92 128Q94 143 112 146Q142 150 147 168L146 178Q120 152 98 156Q78 152 78 120Z', '#34529a'); s.shape('M18 82Q58 92 98 82L98 101Q58 111 18 101Z', '#fdf6e6', { ink: .8 }); s.shape('M20 180L149 180Q152 190 146 192L24 192Q18 190 20 180Z', '#33303a', { ink: .8 });
      s.shape(star(54, 136, 16, .47), GOLD, { ink: .65 }); s.mark('M73 118L90 112M76 129L92 122M83 140L98 131', '#fdf6e6', 1); write(s, 'captain', 58, 95.5, cards ? 10.2 : 9, '#2a3f78', .5);
    });
    orange(s, 166, f - 105, 7.6);                                                                                                                       // and one for the radio
    // far out, on the way to the next ship
    s.shape(`M578 ${f - 124}C566 ${f - 140} 590 ${f - 146} 612 ${f - 145}C638 ${f - 146} 652 ${f - 136} 642 ${f - 124}Z`, '#a9a3b8', { ink: .6 }); s.shape(circle(596, f - 134, 3) + circle(628, f - 132, 2.2), '#8f89a0', { ink: .3 }); bishop(s, 610, f - 143, .52, 1.1);
    return {};
  },
  galley(s, w, h, o) {
    const f = h - FLOOR, y = f - 196;
    // a bowl for whoever has eaten hers already, and he himself in gingerbread
    for (const [a, b, r] of [[-25, -22, 7], [22, -23, 7]]) walnut(s, 418 + a, y + b, r); coin(s, 418 - 14, y - 34, 8); coin(s, 418 + 29, y - 30, 8); for (const [a, b, r] of [[-15, -25, 10], [12, -26, 10], [-1, -38, 10]]) orange(s, 418 + a, y + b, r); s.shape(`M384 ${y - 23}Q418 ${y - 15} 452 ${y - 23}Q449 ${y - 3} 432 ${y}L404 ${y}Q387 ${y - 3} 384 ${y - 23}Z`, WHITE, { ink: .8 }); s.mark(`M391 ${y - 14}Q418 ${y - 7} 445 ${y - 14}`, BLUE, .8); for (const a of [-20, 0, 20]) s.flat(petals(418 + a, y - 5.5 - Math.abs(a) * .1, 3.8, 1.6, 6), BLUE);
    s.at(476, y, 1, .03, 1, () => { const b = '#b8743a', ice = '#fff6e4'; s.tube('M15 0L15 -44C15 -56 4 -56 5 -48', 5, b, { ink: .7 }); s.shape('M-15 0Q-17 -26 -9 -36Q-12 -44 -8 -49L-9 -60L0 -72L9 -60L8 -49Q12 -44 9 -36Q14 -26 13 0Q-1 4 -15 0Z', b, { ink: .85 }); s.mark('M-8 -49Q0 -46 8 -49M0 -68L0 -52M-5 -59L5 -59M0 -30L0 -3M-12 -4Q0 -1 11 -4M-9 -33Q0 -26 9 -33', ice, .6); s.flat(circle(-3.4, -43, 1.2) + circle(3.4, -43, 1.2), INK_); s.mark('M-6 -39Q0 -30 6 -39', ice, 1.1); for (const [a, b_] of [[-7, -18], [7, -18], [-8, -10], [8, -10]]) s.flat(circle(a, b_, 1.4), ice); });
    // a sack of nuts on the coffee machine, unless a birthday cake stands there
    if (!o.looks?.some(k => k === 'birthday' || k === 'ark')) { for (const [a, b, r] of [[-10, -29, 5.6], [2, -32, 6], [12, -28, 5.4]]) walnut(s, 77 + a, f - 150 + b, r); s.shape(`M58 ${f - 150}Q50 ${f - 168} 60 ${f - 176}Q77 ${f - 169} 94 ${f - 176}Q104 ${f - 168} 96 ${f - 150}Z`, '#dcbd88', { ink: .75 }); s.shape(`M56 ${f - 174}Q77 ${f - 164} 98 ${f - 174}L99 ${f - 180}Q77 ${f - 170} 55 ${f - 180}Z`, '#ecd4a6', { ink: .6 }); s.shape(petals(77, f - 159, 5, 2, 6), RED, { ink: .4 }); }
    // biscuits in the shape of a mill
    s.at(128, f - 90, 1, 0, 1, () => { const b = '#c98444'; s.at(0, -31, 1, .5, 1, () => { for (let i = 0; i < 4; i++) s.at(0, 0, 1, i * 1.571, 1, () => { s.shape(box(-3.4, -21, 6.8, 19, 1), b, { ink: .5 }); s.mark('M-2.6 -17L2.6 -17M-2.6 -12L2.6 -12M-2.6 -7L2.6 -7', '#8f5426', .3); }); }); s.shape('M-10 0L-6 -29Q0 -37 6 -29L10 0Z', b, { ink: .7 }); s.shape(box(-3.4, -9, 6.8, 9, 2), '#8f5426', { ink: .4 }); s.shape(circle(0, -31, 2.4), '#8f5426', { ink: .4 }); });
    return {};
  },
  garden(s, w, h, o) {
    const c = w / 2, flames = [], y = h - 8, r = dice(66);
    // shoes hang by their laces in the trees
    [[446, 206, 5, -.1], [638, 196, 9, .12], [831, 212, 0, -.06], [1248, 212, 7, .1], [1388, 214, 3, -.12], [1602, 200, 11, .08], [253, 206, 2, .1]].forEach(([x, b, i, a]) => { s.line(`M${x - 16} ${b - 44}L${x - 8} ${b + 12}M${x + 20} ${b - 48}L${x + 6} ${b + 12}`, .5, i % 2 ? '#fdf6e6' : RED); shoe(s, i, x, b + 46, 1.12, a); });
    for (const x of [c - 520, c - 318, c - 168, c + 172, c + 262]) lantern(s, x, y, o.night, flames);
    // there must have been a hole in his sack
    for (let i = 0, x = 330; x < 1820; i++, x += 74 + r() * 46) if (x < 1420 || x > 1580) { const a = y + 2 + r() * 3; if (i % 3 === 0) orange(s, x, a - 8, 8); else if (i % 3 === 1) walnut(s, x, a - 5, 5.6); else coin(s, x, a - 6, 6.6); }
    // The snowman has boots of his own. Somebody knew what he likes to have in reserve.
    const X = w * .72; for (const q of [-1, 1]) s.at(X + q * 27, y + 4, 1.22, 0, q, () => { for (const [p, b, t] of [[-13, -44, -.3], [-1, -46, .22], [-7, -49, -.04]]) s.at(p, b, 1, t, 1, () => { s.shape('M-4.4 16L-5 -2Q0 -7 5 -2L4.4 16Z', ORANGE, { ink: .5 }); s.mark('M-3 3L1 3M0 8L3.4 8', '#d8701a', .34); s.shape('M0 -4C-7 -9 -8 -16 -5 -19C-3 -15 -2 -13 0 -12C0 -17 2 -21 4 -21C6 -15 4 -9 0 -4Z', LEAF, { ink: .4 }); }); s.shape('M-17 0L-18 -36L5 -36L5 -16C13 -14 21 -12 21 -3L21 0Z', '#f2c84a', { ink: .8 }); s.shape(box(-20, -38, 27, 7, 2), '#fdfbf5', { ink: .6 }); s.mark('M-16 -2.6L20 -2.6', '#b98a1e', .9); });
    return { flames, taken: [[1400, 1520]] };
  },
  bridge(s, w, h) {
    const f = h - FLOOR; for (const [x, a] of [[298, 0], [262, -.04]]) s.at(x, f + 34, 1.45, a, 1, () => { treat(s, -7, -36, x === 262 ? 0 : 1); s.shape('M-17 -4L-18 -37L4 -37L5 -18C11 -14 22 -15 22 -4Z', '#4a4a5c', { ink: .8 }); s.shape(box(-20, -5, 43, 6, 2), '#26242e', { ink: .5 }); lace(s, 0, -16, '#c9ccd8', 4); }); orange(s, w * .4 - 2, f - 108, 9); return {};
  },
  // The robot has put out his skate. It is full of nuts, too.
  workshop(s, w, h) {
    const f = h - FLOOR, y = f - 88; for (const [c, k] of [[INK_, 2.75], ['#8a5230', 1.6], ['#c07e4c', .45]]) write(s, 'nicholas', 164, y - 19 - (k < 1 ? 1.4 : 0), 30, c, k * 4 / s.lineWidth);
    s.at(326, y, 1.12, 0, 1, () => { for (const [a, b, r] of [[-14, -30, 6], [-2, -31, 6], [-8, -38, 6.6]]) { s.shape(Array.from({ length: 6 }, (_, i) => `${i ? 'L' : 'M'}${a + Math.cos(i * 1.047 + a) * r} ${b + Math.sin(i * 1.047 + a) * r}`).join('') + 'Z', SILVER, { ink: .55 }); s.flat(circle(a, b, r * .42), '#6d7288'); } s.shape('M-17 -8L-19 -29L2 -29L4 -20C10 -16 22 -17 22 -8Z', '#e8554a', { ink: .85 }); s.shape(box(-20, -10, 44, 5, 2), SILVER, { ink: .6 }); lace(s, 1, -16, WHITE, 2); for (const a of [-12, 15]) { s.shape(circle(a, -3.4, 4.4), '#5aa6e8', { ink: .6 }); s.flat(circle(a, -3.4, 1.4), WHITE); } });
    return {};
  },
  // An old picture of him, with the three gifts he threw in at a window by night.
  gallery(s, w, h) {
    s.at(192, 201, 1, 0, 1, () => {
      s.shape(box(-44, -51, 88, 102, 2), '#c98a2e', { ink: .95 }); s.shape(box(-37, -44, 74, 88, 1), '#f3c65a', { ink: .6 }); s.shape(circle(0, -14, 21), '#ffe59a', { ink: .55, inkColor: '#a8651e' });
      s.clip(box(-37, -44, 74, 88, 1), () => { s.shape('M-34 50Q-34 12 -13 4L13 4Q34 12 34 50Z', '#b4363a', { ink: .7 }); s.shape('M-9 3L9 3L7 50L-7 50Z', '#fdf6e6', { ink: .5 }); s.mark('M0 9L0 18M-4 13L4 13M0 36L0 44M-4 40L4 40', '#b4363a', .6); s.tube('M27 48L27 -20C27 -34 13 -34 15 -25C16 -20 22 -21 21 -26', 3.4, '#a8651e', { ink: .5 }); });
      s.shape('M-10 -14C-12 4 -6 12 0 13C6 12 12 4 10 -14Z', WHITE, { ink: .55 }); s.shape('M-8 -18C-9 -6 -4 -2 0 -2C4 -2 9 -6 8 -18Z', '#f6d6b8', { ink: .4 }); s.shape('M-10 -17L-11 -29L0 -41L11 -29L10 -17Q0 -14 -10 -17Z', '#fdf6e6', { ink: .65 }); s.mark('M0 -37L0 -19M-6 -27L6 -27', '#b4363a', .8);
      s.flat(circle(-3.4, -11, 1.2) + circle(3.4, -11, 1.2), INK_); s.mark('M-4 -5Q0 -2.6 4 -5', '#c9784e', .5); s.shape(box(-25, 17, 24, 17, 1), '#2f4a8a', { ink: .55 }); for (const [a, b] of [[-19, 15], [-7, 15], [-13, 10]]) s.shape(circle(a, b, 4.2), '#ffe07a', { ink: .5 }); s.shape(circle(-13, 29, 4), '#f6d6b8', { ink: .4 });
    }); return {};
  },
  // The Ark has put out a shoe as well, and far behind her somebody is walking on.
  hull(s, P) {
    const G = P.by.garden, c = G.x + G.w / 2 - 60, y = G.y + 12, ink = 1.7;
    const nut = (x, b, r) => { s.shape(circle(x, b, r), NUT, { ink }); s.mark(`M${x} ${b - r}Q${x + r * .5} ${b} ${x} ${b + r}M${x - r * .55} ${b - r * .4}q${r * .2} ${r * .4} 0 ${r * .8}`, '#8a5426', 1.6); }, ball = (x, b, r) => { s.shape(circle(x, b, r), ORANGE, { ink }); s.flat(circle(x - r * .34, b - r * .36, r * .22), '#ffd08a'); s.shape(`M${x + r * .1} ${b - r * .88}q${r * .1} ${-r * .6} ${r * .84} ${-r * .48}q${-r * .16} ${r * .58} ${-r * .84} ${r * .48}Z`, LEAF, { ink: 1.1 }); };
    nut(c - 196, y - 224, 38); nut(c + 4, y - 220, 36); s.shape(circle(c - 40, y - 250, 46), GOLD, { ink }); s.shape(star(c - 40, y - 252, 25, .48), '#e09a24', { ink: 0 }); ball(c - 124, y - 252, 50);
    s.shape(`M${c - 226} ${y - 26}L${c - 240} ${y - 224}Q${c - 90} ${y - 200} ${c + 44} ${y - 224}L${c + 60} ${y - 152}C${c + 112} ${y - 120} ${c + 236} ${y - 134} ${c + 256} ${y - 26}Z`, RED, { ink }); s.flat(`M${c + 44} ${y - 218}L${c + 60} ${y - 152}C${c + 112} ${y - 120} ${c + 236} ${y - 134} ${c + 250} ${y - 32}L${c + 150} ${y - 32}Q${c + 110} ${y - 92} ${c + 30} ${y - 104}Q${c - 4} ${y - 130} ${c + 4} ${y - 212}Z`, '#b4303a');
    s.shape(`M${c - 252} ${y - 236}Q${c - 90} ${y - 206} ${c + 56} ${y - 236}L${c + 58} ${y - 196}Q${c - 90} ${y - 168} ${c - 250} ${y - 196}Z`, CREAM, { ink: 1.4 }); s.shape(`M${c - 246} ${y - 44}L${c + 262} ${y - 44}Q${c + 276} ${y - 16} ${c + 254} ${y - 8}Q${c} ${y - 26} ${c - 236} ${y - 2}Q${c - 256} ${y - 16} ${c - 246} ${y - 44}Z`, CREAM, { ink }); for (let i = 0; i < 4; i++) s.mark(`M${c + 4 + i * 23} ${y - 158 + i * 19}l${30 + i * 2} -15`, GOLD, 3); s.shape(star(c - 120, y - 112, 44, .48), GOLD, { ink: 1.4 });
    const x = c + 640, m = G.y - 58; s.shape(circle(x, m, 78), '#b9b3c8', { ink: 1.5 }); s.shape(circle(x - 30, m + 14, 17) + circle(x + 32, m - 14, 12) + circle(x + 14, m + 42, 10), '#9a94ac', { ink: .9 }); bishop(s, x - 4, m - 74, 1.85, .75);
    return { lamps: [[c - 40, y - 250, '#ffd65c', 5], [c - 120, y - 112, '#ffd65c', 5]] };
  },
};
