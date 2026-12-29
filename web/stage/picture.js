// One picture of something aboard: a girl before her mirror, a thing she made, a room
// with everybody in it. The darkroom photographs these for the crew (mirror.html), and
// the page puts the same pictures on its cards and in the album.

import { Crayon } from '../art/crayon.js';
import { Sketch, box } from '../art/sketch.js';
import { drawAsleep, drawGirl } from '../art/girl.js';
import { DEFAULT_ROOMS, EMPTY_ROOM, frost } from '../art/cabin.js';
import { DOME, FRONT, OPEN, ROOMS } from '../art/rooms.js';
import { plan } from '../art/ship.js';
import { clear, egg, forRoom, trim } from '../art/feasts.js';
import { sky } from './sky.js';
import { drawMade, keep, need, wallpaper } from '../art/made.js';
import { FEET, G, Places, looksOf, posture, roomy } from './places.js';
import { roomStyle } from './style.js';

// How high a photograph is for its width: as the room is.
export const SHAPE = { lounge: .4, garden: .39, library: 1.35, cinema: .79, radio: .69, chapel: .79 }, shape = (w, room) => ({ width: w, height: Math.round(w * (SHAPE[room] || .7)) });

// scene: { scene: 'girl' | 'made' | 'room' | 'sheet', ... } as stasisark/mirror.py and albums.py write it.
export async function draw(canvas, scene, crayon = new Crayon()) {
  await keep(scene.made || {}); await need(scene); const W = canvas.width, H = canvas.height, ctx = canvas.getContext('2d');
  const paint = (draw, line, o = {}) => { const s = new Sketch(W, H, line); draw(s); ctx.drawImage(crayon.bake(s, { seed: 2, wobble: .8, ...o }), 0, 0); };
  const girl = (x, y, g, look, o) => paint(s => { s.move(x, y - FEET * g, g); drawGirl(s, look, o); }, 5 + 2.8 * (1 - Math.min(1, g)), { grain: Math.max(.75, g * 1.5), halo: Math.max(1.5, 5 * g) });

  function mirror({ look, id, mood }) {
    const bodies = looksOf({ id, look }), n = bodies.length;
    paint(s => { s.flat(`M0 0L${W} 0L${W} ${H}L0 ${H}Z`, '#f3ead6'); s.flat(`M0 ${H - 60}L${W} ${H - 60}L${W} ${H}L0 ${H}Z`, '#c79a6c'); s.line(`M0 ${H - 60}L${W} ${H - 60}`, .8); s.shape(box(W * .04, 22, W * .56, H - 60, 90), '#d9a441', { ink: 1.2 }); s.shape(box(W * .04 + 14, 36, W * .56 - 28, H - 88, 78), '#dfeef6', { ink: .8 }); s.mark(`M${W * .09} 150L${W * .17} 70M${W * .1} 190L${W * .2} 86`, '#ffffff', 2.4); }, 4);
    if (n > 1) { girl(W * .2, H - 40, .92, bodies[0], { mood }); girl(W * .44, H - 40, .92, bodies[1], { mood }); } else girl(W * .32, H - 40, 1, bodies[0], { mood });
    girl(W * .8, H - 40, .9, bodies[0], { view: 'back' });                                             // and from behind
  }

  function thing({ thing: n, made, id, look }) {
    const t = made[n], wall = '#e6eef2', f = H - 90;
    paint(s => {
      s.flat(`M0 0L${W} 0L${W} ${H}L0 ${H}Z`, wall); s.flat(`M0 ${f}L${W} ${f}L${W} ${H}L0 ${H}Z`, '#b98a5c'); s.line(`M0 ${f}L${W} ${f}`, .8);
      if (t.kind === 'motif') { s.save().move(0, 0, 2); wallpaper(s, t, W / 2, f / 2 - 6, wall); s.restore(); s.at(W * .5, H * .4, 6, 0, 1, () => { s.shape(box(-21, -21, 42, 42, 4), '#fffefa', { ink: .16 }); drawMade(s, t); }); return; }
      const k = { wall: 2.4, ornament: 2.8, egg: 3, pumpkin: 1.7, floor: 2.1, desk: 3.4, ceiling: 1.25 }[t.kind] || 2.2, mid = ['wall', 'ornament', 'card', 'egg'].includes(t.kind);          // these have their middle at (0, 0), the others their foot
      if (t.kind === 'ornament') { const [, , w, h] = t.bounds || [0, 0, 92, 92], top = H * .4 - Math.min(92 / Math.max(w, 1), 92 / Math.max(h, 1), 12) * h * k / 2; s.line(`M${W * .42} 0L${W * .42} ${top + 4}`, .6); }
      if (t.kind === 'desk') { s.shape(box(W * .18, f - 96, W * .5, 20, 5), '#c98b52'); s.at(W * .42, f - 96, k, 0, 1, () => drawMade(s, t)); } else s.at(W * .42, mid ? H * .4 : t.kind === 'ceiling' ? 0 : f + 40, k, 0, 1, () => drawMade(s, t));
    }, 4);
    if (id && t.kind !== 'motif') girl(W * .86, H - 24, .62, looksOf({ id, look })[0], { mood: 'think', arms: 'chin', gaze: -6 });
  }

  function room({ room: id, style, people, hour, crew, day, feast }) {
    const P = plan(crew), r = P.by[id] || P.rooms.find(x => x.kind === id) || P.by.lounge, k = Math.min(W / (r.w + 24), H / (r.h + 24)), ox = (W - r.w * k) / 2, oy = (H - r.h * k) / 2, night = feast?.night ?? (hour >= 21 || hour < 6), base = DEFAULT_ROOMS[r.owner] || EMPTY_ROOM;
    const wide = r.kind === 'garden' ? Math.min(W, H * 2.2) / 1000 : k, K = r.kind === 'garden' ? wide : k, OX = r.kind === 'garden' ? W / 2 - r.w / 2 * K : ox, OY = r.kind === 'garden' ? H - 60 - r.h * K : oy;
    const line = Math.max(3.1, 4.6 / Math.sqrt(K) * .62 + 1.6), unborn = r.kind === 'cabin' && people.find(p => p.id === r.owner && !p.boarded);
    let info; paint(s => { s.flat(`M0 0L${W} 0L${W} ${H}L0 ${H}Z`, '#1c2656'); s.move(OX, OY, K); const o = { ...forRoom(feast, r.kind), ...day, seed: r.seed, on: people.some(p => p.state === 'awake'), night, hour, pod: !!unborn || !r.owner }, more = {}; if (r.kind === 'garden') o.inside = s => trim(s, 'garden', r.w, r.h, o, more); const all = () => { info = ROOMS[r.kind](s, r.w, r.h, r.kind === 'cabin' ? roomStyle(style, base) : null, o); if (r.kind === 'garden') clear(Object.assign(info, more)); else trim(s, r.kind, r.w, r.h, o, info); for (const e of feast?.eggs || []) if (e.room === id) egg(s, e); }; if (OPEN.has(r.kind)) all(); else { s.clip(box(0, 0, r.w, r.h, 10), all); s.line(box(2, 2, r.w - 4, r.h - 4, 10), 1.3); } }, line, { grain: Math.max(.75, K * 1.45) });
    if (r.kind === 'garden' && feast?.sky && night) { ctx.save(); ctx.translate(OX, OY); ctx.scale(K, K); ctx.clip(new Path2D(DOME(r.w, r.h))); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.beginPath(); ctx.rect(0, 0, W, OY + r.h * K * .62); ctx.clip(); sky(ctx, { x: W * .06, y: Math.max(6, OY + r.h * K * .08), w: W * .88, h: H * .42, sx: .3, sy: .22 }, feast.sky, 1003.1, { colours: feast.colours, z: 1.1 }); ctx.restore(); }
    const places = new Places(), all = people.map(p => ({ ...p, room: id })).flatMap(p => looksOf(p).map((look, i) => { const spot = places.take(r, info.spots, `${p.id}:${i}`, p, i); return spot && { p, look, spot }; })).filter(Boolean).sort((a, b) => a.spot.y - b.spot.y);
    const blanket = roomStyle(style, base).blanket, draw = ({ p, look, spot }) => {
      const x = OX + spot.x * K, y = OY + spot.y * K, g = G * (look.size || 1) * roomy(r.kind) * K, o = { ...posture(p, spot), fish: !!feast?.fish?.includes(p.id) };
      if (o.asleep) return paint(s => { s.move(x, y, K); drawAsleep(s, look, { blanket }); }, line, { grain: Math.max(.75, K * 1.4) });
      if ([info.spots.pod, info.spots.pod2].includes(spot)) { girl(x, y - 6 * K, g * .82, look, { mood: 'sleep' }); return paint(s => { s.move(x, y + 14 * K, K); frost(s, 0, 0); }, line, { grain: K * 1.4 }); }
      ctx.save(); if (spot.clip) { ctx.beginPath(); ctx.rect(OX, OY, r.w * K, r.h * K); ctx.clip(); } girl(x, y, g, look, o); ctx.restore();
    };
    const line2 = info.frontY ?? 1e9; all.filter(a => a.spot.y <= line2).forEach(draw); if (info.front) paint(s => { s.move(OX, OY, K); FRONT[info.front](s, r.w, r.h, info.laid || 0); }, line, { grain: Math.max(.75, K * 1.45) }); all.filter(a => a.spot.y > line2).forEach(draw);
  }

  // A page of the album: some photographs glued side by side, each with its number and what somebody wrote underneath.
  async function sheet({ title, prints }) {
    const hand = '"Mali", "Comic Neue", "Noto Sans CJK JP", cursive', n = prints.length, cols = n < 2 ? 1 : n === 2 || n === 4 ? 2 : 3, rows = Math.ceil(n / cols), top = title ? 74 : 16, cw = (W - 28) / cols, ch = (H - top - 14) / rows, under = 66;
    await Promise.all([`700 21px ${hand}`, `500 21px ${hand}`, '600 34px Fredoka'].map(f => document.fonts.load(f).catch(() => {})));
    ctx.fillStyle = '#ead9b8'; ctx.fillRect(0, 0, W, H); ctx.fillStyle = '#1b1a22'; ctx.textAlign = 'center'; ctx.font = '600 34px Fredoka, sans-serif'; if (title) ctx.fillText(fit(title, W - 80), W / 2, 50);
    for (const [i, p] of prints.entries()) {
      const k = SHAPE[p.of.room] || .7, w = Math.round(Math.min(cw - 44, (ch - under - 34) / k)), h = Math.round(w * k), last = i >= n - (n % cols || cols), row = Math.floor(i / cols), left = last && n % cols ? (W - (n % cols) * cw) / 2 : 14, x = left + cw * (i % cols + .5), y = top + ch * (row + .5), wide = Math.max(w, 250);
      const c = Object.assign(document.createElement('canvas'), { width: w, height: h }); await draw(c, p.of, crayon);
      ctx.save(); ctx.translate(x, y); ctx.rotate(((p.n * 53) % 5 - 2) * .006); ctx.shadowColor = 'rgba(27, 26, 34, .35)'; ctx.shadowBlur = 9; ctx.shadowOffsetY = 3; ctx.fillStyle = '#fffefa'; ctx.fillRect(-wide / 2 - 10, -(h + under) / 2 - 10, wide + 20, h + under + 18); ctx.shadowColor = 'transparent'; ctx.drawImage(c, -w / 2, -(h + under) / 2, w, h);
      ctx.textAlign = 'left'; ctx.fillStyle = '#1b1a22'; ctx.font = `700 21px ${hand}`; const no = `${p.n}`, off = ctx.measureText(no).width + 10; let yy = (h + under) / 2 - under + 27; ctx.fillText(no, -wide / 2, yy); ctx.font = `500 20px ${hand}`;
      const words = String(p.words || '').split(/\s+/).filter(Boolean), one = []; while (words.length && ctx.measureText([...one, words[0]].join(' ')).width < wide - off) one.push(words.shift()); if (!one.length && words.length) one.push(fit(words.shift(), wide - off)); ctx.fillText(one.join(' '), -wide / 2 + off, yy); if (words.length) ctx.fillText(fit(words.join(' '), wide), -wide / 2, yy + 26); ctx.restore();
    }
  }
  function fit(text, most) { if (ctx.measureText(text).width <= most) return text; let t = text; while (t && ctx.measureText(`${t}…`).width > most) t = t.slice(0, -1); return `${t.trimEnd()}…`; }

  await ({ girl: mirror, made: thing, room, sheet })[scene.scene](scene); return canvas;
}

// Only her face, for beside her name. `size` in pixels.
export function face(canvas, look, crayon, mood = 'calm') {
  const n = canvas.width, g = n / 262, s = new Sketch(n, n, 5 + 2.8 * (1 - Math.min(1, g))); s.move(n / 2, n * .56, g); drawGirl(s, look, { mood }); canvas.getContext('2d').drawImage(crayon.bake(s, { grain: Math.max(.6, g * 1.4), seed: 2, wobble: .6 }), 0, 0); return canvas;
}
