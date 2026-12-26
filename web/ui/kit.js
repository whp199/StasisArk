// Small tools for making paper: elements, words, icons, faces and times.

import { Crayon } from '../art/crayon.js';
import { ICONS, EMOTES } from '../art/icons.js';
import { Sketch } from '../art/sketch.js';
import { drawMade, need, known, paint } from '../art/made.js';
import { face as drawFace } from '../stage/picture.js';
import { looksOf } from '../stage/places.js';

let pen = null; export const crayon = () => (pen ||= new Crayon()); export const lend = c => { pen = c; };       // one crayon for the whole page
const dpr = () => Math.min(2, devicePixelRatio || 1);

// h('button.big', { onclick }, 'Go') makes an element. Strings become text, never markup.
export const voices = t => t.split(/\s+\/\s+(?:[—–-]\s+)?/);          // the Twins put " / " where the other one takes over
// Two girls with one name: a small t in the middle of a sentence, and they do things together. words.py has the same.
const DO = { is: 'are', was: 'were', has: 'have', does: 'do', goes: 'go', finishes: 'finish', watches: 'watch', ...Object.fromEntries('answer ask begin come draw get give hang hear keep knock leave light look make open play put say show shut sigh sit start take think turn unwrap visit wake want wear write'.split(' ').map(v => [`${v}s`, v])) }, TWO = new RegExp(`\\b(Glimmer Twins) (${Object.keys(DO).join('|')})\\b`, 'g');
export const flow = t => t.replaceAll('in the bridge', 'on the bridge').replace(/(?<=[a-z,;]) The (?=Glimmer Twins\b)/g, ' the ').replace(TWO, (_, n, v) => `${n} ${DO[v]}`);
export function h(tag, props, ...kids) {
  const [name, ...cls] = tag.split('.'), e = document.createElement(name || 'div'); if (cls.length) e.className = cls.join(' ');
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'style') for (const [p, x] of Object.entries(v)) p.startsWith('--') ? e.style.setProperty(p, x) : (e.style[p] = x);
    else if (k === 'value' || k === 'checked' || k === 'disabled' || k === 'hidden') e[k] = v; else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...kids.flat(4).filter(x => x != null && x !== false).map(x => (typeof x === 'string' ? flow(x) : x))); return e;
}

// Words as somebody wrote them. Only a little of Markdown means something here, and nothing is ever read as HTML.
const INLINE = /(`[^`\n]+`)|(\*\*[^*\n]+\*\*)|(\*[^*\s][^*\n]*\*)|(https?:\/\/[^\s<>"'`]+[^\s<>"'`).,!?;:\]])/g;
export const link = (url, text = url) => h('a', { href: /^https?:\/\//.test(url) ? url : null, target: '_blank', rel: 'noopener noreferrer' }, text);
const brief = s => s.length > 60 ? `${s.slice(0, 59)}…` : s;          // without the dots a false address could pass for the one it begins with
function inline(line) {
  const out = []; let at = 0;
  for (const m of line.matchAll(INLINE)) { if (m.index > at) out.push(line.slice(at, m.index)); at = m.index + m[0].length; out.push(m[1] ? h('code', null, m[1].slice(1, -1)) : m[2] ? h('strong', null, m[2].slice(2, -2)) : m[3] ? h('em', null, m[3].slice(1, -1)) : link(m[4], brief(m[4].replace(/^https?:\/\/(www\.)?/, '')))); }
  if (at < line.length) out.push(line.slice(at)); return out;
}
const RUNS = /^(python3?|py|javascript|js|node|typescript|ts|bash|sh|shell|lua|perl|ruby|fortran|f90|c|cpp|c\+\+|rust|go|java)$/i;          // play.py knows how
const piece = code => { const text = code.join('\n'); return [h(code.tag, null, text), RUNS.test(code.lang) && text.trim() ? h('button.plain2.run', { type: 'button', onclick: e => e.target.dispatchEvent(new CustomEvent('run', { bubbles: true, detail: { code: text, lang: code.lang } })) }, 'Run it') : null].filter(Boolean); };
export function rich(text) {
  const out = []; let list = null, code = null, gap = false;          // gap: there was an empty line before this one
  for (const line of String(text ?? '').replace(/\r/g, '').split('\n')) {
    const apart = gap; gap = !line.trim();
    if (/^\s*```/.test(line)) { if (code) { out.push(...piece(code)); code = null; } else code = Object.assign([], { tag: apart ? 'pre.gap' : 'pre', lang: line.trim().slice(3).trim().split(/\s/)[0] }); list = null; continue; }
    if (code) { code.push(line); continue; } const item = line.match(/^\s*([-*•]|\d+[.)])\s+(.*)/), head = line.match(/^#{1,6}\s+(.*)/);
    if (item) { if (!list) out.push(list = h(apart ? 'ul.gap' : 'ul')); list.append(h('li', /\d/.test(item[1]) ? { 'data-n': item[1] } : null, inline(item[2]))); continue; } list = null; if (head) out.push(h(apart ? 'h4.gap' : 'h4', null, inline(head[1]))); else if (line.trim()) out.push(h(apart ? 'p.gap' : 'p', null, inline(line)));
  }
  if (code) out.push(...piece(code)); return out;
}

// ---- drawings that sit between words -------------------------------------------
const canvas = (w, h2, cls, label) => { const d = dpr(), c = h(`canvas.${cls}`, label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': 'true' }); c.width = w * d; c.height = h2 * d; c.style.width = `${w}px`; c.style.height = `${h2}px`; return c; };
const sheets = new Map();
function small(set, name, px, halo = 0) {
  const real = Math.round(px * dpr()), n = real < 26 ? real * 3 : real, key = `${name}:${real}:${halo}`, c = canvas(px, px, 'icon'), x = c.getContext('2d');
  c.paint = () => { if (!sheets.has(key)) { const g = n / (halo ? 108 : 98), tiny = n < 44, s = new Sketch(n, n, 7.4 * Math.max(.36, g * .9) * (n > real ? 1.35 : 1)); s.move(n / 2, n / 2, g); set[name](s); sheets.set(key, crayon().bake(s, { grain: Math.max(.5, g * 1.3), seed: 4, wobble: tiny ? .15 : .5, dry: tiny ? .25 : 1, scratch: tiny ? .4 : 1, halo: halo * dpr() * n / real })); } x.clearRect(0, 0, c.width, c.height); x.imageSmoothingQuality = 'high'; x.drawImage(sheets.get(key), 0, 0, c.width, c.height); };
  c.paint(); return c;
}
export const icon = (name, px = 30, halo) => small(ICONS, name, px, halo);
export const emote = (name, px = 30) => small(EMOTES, name, px);
// When the graphics card has been away, every canvas is empty: the small ones between the words draw themselves again.
const faces = new Map(); document.addEventListener('crayon', () => { sheets.clear(); faces.clear(); for (const c of document.querySelectorAll('canvas')) c.paint?.(); }); document.addEventListener('contextrestored', e => e.target.paint?.(), true);
// Her face as she looks now. Drawn once for every look and mood.
export function portrait(p, px = 40, body = 0) {
  const c = canvas(px, px, 'face'), look = looksOf(p)[body] || looksOf(p)[0], n = c.width, key = `${JSON.stringify(look)}:${p.mood}:${n}`, show = c.paint = () => { if (!faces.has(key)) { const k = document.createElement('canvas'); k.width = k.height = n; faces.set(key, drawFace(k, look, crayon(), p.mood || 'calm')); } const x = c.getContext('2d'); x.clearRect(0, 0, n, n); x.drawImage(faces.get(key), 0, 0); };
  if (look.made && Object.keys(look.made).length) need(look).then(show); else show(); if (faces.size > 160) faces.delete(faces.keys().next().value); return c;
}
// How large a thing is when it is drawn as what it is, and where its middle lies: an egg as an egg, a card as a card.
const WHOLE = { ornament: [104, 104, 0], egg: [82, 102, 0], card: [128, 158, 0], pumpkin: [240, 190, -84] };
// `t`: a drawing as the ship keeps it, made or only planned (see art/made.js).
export function paintThing(c, t) {
  c.paint = () => paintThing(c, t);
  const n = Math.min(c.width, c.height), all = WHOLE[t.kind], [x, y, w, hh] = t.bounds || [0, 0, 150, 110], k = all ? Math.min(c.width / all[0], c.height / all[1]) : Math.min(c.width * .86 / Math.max(w, 1), c.height * .86 / Math.max(hh, 1)), s = new Sketch(c.width, c.height, 3.4 * dpr() * Math.min(1.5, Math.max(.8, n / dpr() / 110)));
  if (all) { s.move(c.width / 2, c.height / 2 - all[2] * k, k); s.lineWidth /= Math.max(.5, k); drawMade(s, t, t.kind); } else if (t.ops) { s.move(c.width / 2 - (x + w / 2) * k, c.height / 2 - (y + hh / 2) * k, k); paint(s, t.ops, { k }); } else { s.move(c.width / 2, c.height / 2, n / 170); drawMade(s, t, 'wall'); }
  const g = c.getContext('2d'); g.clearRect(0, 0, c.width, c.height); g.drawImage(crayon().bake(s, { grain: .9, seed: 3, wobble: .6 }), 0, 0);
}
// Somebody's face, the captain's too. Nobody's: a card without a name.
export const face = (ship, who, px = 34) => (who === 'ark' ? icon('ship', px) : !who ? icon('valentine', px) : portrait(ship.seat(who) || { id: 'captain', look: ship.S.captain.look, made: ship.S.captain.wears || {}, mood: 'calm' }, px));
export function madeThing(id, px = 76, label = '', high = px) { const c = canvas(px, high, 'handmade', label); need({ made: id }).then(() => { const t = known(id); if (t) paintThing(c, t); }); return c; }
export const sheetOf = (w, h2, label) => canvas(w, h2, 'handmade', label);

// ---- time ------------------------------------------------------------------------
const day = t => new Date(t * 1000).toDateString(), two = n => String(n).padStart(2, '0');
export const clock = t => { const d = new Date(t * 1000); return `${d.getHours()}:${two(d.getMinutes())}`; };
export function when(t) {
  if (!t) return ''; const now = Date.now() / 1000, d = new Date(t * 1000); if (Math.abs(now - t) < 50) return 'just now'; if (now - t > 0 && now - t < 3600) return `${Math.round((now - t) / 60)} min ago`;
  if (day(t) === day(now)) return `at ${clock(t)}`; if (day(t) === day(now - 86400)) return `yesterday at ${clock(t)}`; if (day(t) === day(now + 86400)) return `tomorrow at ${clock(t)}`; return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', ...(d.getFullYear() !== new Date().getFullYear() && { year: 'numeric' }) });
}
// Until when, for somebody who waits: the hour if it is today, or the day.
export const till = t => day(t) === day(Date.now() / 1000) ? `about ${clock(t)}` : when(t);
export const minutes = s => `${Math.floor(s / 60)}:${two(Math.floor(s % 60))}`;
// The second half of a double click: by then something else may lie under the mouse.
export const once = fn => e => { if (e.detail > 1) e.preventDefault(); else return fn?.(e); };
export const listed = a => (a.length < 2 ? a[0] || '' : `${a.slice(0, -1).join(', ')} and ${a.at(-1)}`);
