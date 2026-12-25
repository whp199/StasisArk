// Candle light: a soft warm spot laid over the picture. `rgb` is "255,196,96", `a` how strong.
const spots = new Map(); document.addEventListener('crayon', () => spots.clear());
export function glow(ctx, x, y, r, rgb, a) {
  let c = spots.get(rgb); if (!c) { c = document.createElement('canvas'); c.width = c.height = 128; const p = c.getContext('2d'), g = p.createRadialGradient(64, 64, 2, 64, 64, 64); g.addColorStop(0, `rgba(${rgb},.95)`); g.addColorStop(.22, `rgba(${rgb},.42)`); g.addColorStop(.55, `rgba(${rgb},.13)`); g.addColorStop(1, `rgba(${rgb},0)`); p.fillStyle = g; p.fillRect(0, 0, 128, 128); spots.set(rgb, c); }
  ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = Math.max(0, Math.min(1, a)); ctx.drawImage(c, x - r, y - r, r * 2, r * 2); ctx.restore();
}
// Small coloured lamps, each with a rhythm of its own. Far away only every other one is worth the trouble.
const RGB = new Map(), rgb = c => { if (!RGB.has(c)) RGB.set(c, [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)).join(',')); return RGB.get(c); };
export function lamps(ctx, list, x, y, k, now) { const step = k < .35 && list.length > 60 ? 2 : 1; for (let i = 0; i < list.length; i += step) { const [a, b, c, z = 1] = list[i]; glow(ctx, x + a * k, y + b * k, Math.max(3, 15 * z * k), rgb(c), .34 + .3 * Math.sin(now * (1.1 + (i % 5) * .17) + i * 2.4)); } }
// A slow waver and a faint quick shimmer, never a strobe.
export const waver = (now, i) => .8 + .13 * Math.sin(now * 1.7 + i * 2.1) * Math.sin(now * .9 + i) + .05 * Math.sin(now * 11 + i * 5.3);
