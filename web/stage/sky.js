// What there is to see outside on certain nights: the star over Christmas, fireworks, and
// shooting stars. Nothing is kept from one frame to the next: where a spark is follows from
// the time alone, so a photograph of the same second shows the same sky.

import { dice } from '../art/sketch.js';
import { glow } from './glow.js';

const COLOURS = ['#ffd65c', '#ff8f7a', '#8fd8ff', '#a7f0b0', '#ffb3e0', '#fffdf5'], TAU = Math.PI * 2, still = () => globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)).join(',');

// `at`: { x, y, w, h } in pixels, the part of the glass that is sky. `z`: how large things are.
export function sky(ctx, at, kind, now, { colours, z = 1 } = {}) {
  if (kind === 'star') star(ctx, at.x + at.w * (at.sx ?? .6), at.y + at.h * (at.sy ?? .13), 26 * z, now); else if (kind === 'fireworks') fireworks(ctx, at, still() ? 7.4 : now, colours || COLOURS, z); else if (kind === 'meteors') meteors(ctx, at, still() ? 3.2 : now, z);
}
// Eight rays, the lowest one long. It gets a little brighter and a little fainter, slowly.
function star(ctx, x, y, r, now) {
  const k = 1 + .06 * Math.sin(now * .9), ray = (a, l, w) => { ctx.beginPath(); ctx.moveTo(x + Math.cos(a) * l, y + Math.sin(a) * l); ctx.lineTo(x + Math.cos(a + 1.571) * w, y + Math.sin(a + 1.571) * w); ctx.lineTo(x - Math.cos(a) * w, y - Math.sin(a) * w); ctx.lineTo(x + Math.cos(a - 1.571) * w, y + Math.sin(a - 1.571) * w); ctx.closePath(); ctx.fill(); };
  glow(ctx, x, y, r * 5.2 * k, '255,226,150', .8); ctx.save(); ctx.fillStyle = '#fff3c4'; for (let i = 0; i < 4; i++) ray(i / 4 * TAU + .785, r * .62 * k, r * .13); for (const a of [0, Math.PI, -Math.PI / 2]) ray(a, r * 1.05 * k, r * .15); ray(Math.PI / 2, r * 2.7 * k, r * .16); ctx.fillStyle = '#fffdf5'; ctx.beginPath(); ctx.arc(x, y, r * .27, 0, TAU); ctx.fill(); ctx.restore();
}
function fireworks(ctx, at, now, colours, z) {
  const gap = .62, life = 2.7; ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
  for (let i = Math.floor(now / gap); i > (now - life) / gap; i--) {
    const r = dice(i * 7919 + 17), born = i * gap + r() * .3, t = now - born, x = at.x + at.w * (.06 + r() * .88), y = at.y + at.h * (.08 + r() * .62), R = (62 + r() * 74) * z, c = colours[Math.floor(r() * colours.length)], c2 = colours[Math.floor(r() * colours.length)], n = 22 + Math.floor(r() * 16), ring = r() < .3; if (t < 0) continue;
    if (t < .42) { const q = t / .42, y0 = at.y + at.h; ctx.strokeStyle = `rgba(255,236,190,${.55 * (1 - q * .4)})`; ctx.lineWidth = 1.8 * z; ctx.beginPath(); ctx.moveTo(x, y0 + (y - y0) * Math.max(0, q - .16)); ctx.lineTo(x, y0 + (y - y0) * q); ctx.stroke(); continue; }
    const u = (t - .42) / (life - .42); if (u > 1) continue; const out = 1 - (1 - u) ** 3, fade = u < .55 ? 1 : 1 - (u - .55) / .45; if (u < .14) glow(ctx, x, y, R * 1.3, rgb(c), .7 * (1 - u / .14));
    for (let k = 0; k < n; k++) { const a = k / n * TAU + r() * .2, v = ring ? 1 : .45 + r() * .55, fall = 26 * z * u * u, px = x + Math.cos(a) * R * v * out, py = y + Math.sin(a) * R * v * out + fall, q = Math.max(0, out - .13), qx = x + Math.cos(a) * R * v * q, qy = y + Math.sin(a) * R * v * q + fall * .8; ctx.strokeStyle = `rgba(${rgb(k % 3 ? c : c2)},${fade * (.65 + .35 * Math.sin(now * 14 + k * 2.3))})`; ctx.lineWidth = (2.6 - 1.5 * u) * z; ctx.beginPath(); ctx.moveTo(qx, qy); ctx.lineTo(px, py); ctx.stroke(); }
  }
  ctx.restore();
}
function meteors(ctx, at, now, z) {
  const gap = 1.35; ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
  for (let i = Math.floor(now / gap); i > now / gap - 2; i--) {
    const r = dice(i * 6151 + 5), t = now - i * gap - r() * .6, life = .5 + r() * .7, x = at.x + at.w * (.1 + r() * .95), y = at.y + at.h * r() * .55, l = (150 + r() * 260) * z, a = 2.45 + r() * .16; if (t < 0 || t > life || r() < .2) continue;
    const q = t / life, hx = x + Math.cos(a) * l * q, hy = y + Math.sin(a) * l * q, tail = l * .42 * Math.min(1, q * 3), tx = hx - Math.cos(a) * tail, ty = hy - Math.sin(a) * tail, g = ctx.createLinearGradient(tx, ty, hx, hy), f = Math.min(1, (1 - q) * 3); g.addColorStop(0, 'rgba(190,220,255,0)'); g.addColorStop(1, `rgba(255,252,235,${.95 * f})`); ctx.strokeStyle = g; ctx.lineWidth = 2.4 * z; ctx.beginPath(); ctx.moveTo(tx, ty); ctx.lineTo(hx, hy); ctx.stroke(); glow(ctx, hx, hy, 11 * z, '255,250,225', .8 * f);
  }
  ctx.restore();
}
